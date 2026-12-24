"""Shared input pipeline. One worker owns both the HID and ViGEm handles."""
import ctypes as C
import os,queue,threading,time,json
from pathlib import Path
import hid
from pad import Pad,VID,PID,DS
from translate import Translator,NEUTRAL

ROOT=Path(os.environ['LOCALAPPDATA'])/'J20Mapper'
PROFILE=ROOT/'console.json'
keys={chr(n):n for n in [*range(65,91),*range(48,58)]}
keys.update({'空格':32,'回车':13,'Tab':9,'Esc':27,'Shift':16,'Ctrl':17,'Alt':18,'退格':8,
             '←':37,'↑':38,'→':39,'↓':40,**{'F'+str(i):111+i for i in range(1,25)}})
names={'ML':'左背键 ML','MR':'右背键 MR','b0':'A','b1':'B','b3':'X','b4':'Y','b6':'LB','b7':'RB',
       'b8':'LT','b9':'RT','b13':'LS','b14':'RS','b10':'Back','b11':'Start','b12':'Guide',
       'h0.1':'方向 上','h0.2':'方向 右','h0.4':'方向 下','h0.8':'方向 左'}
defaults={k:v for k,v in names.items()}
defaults.update(ML='L5',MR='R5')
for i in (2,5,15):names['b'+str(i)]='扩展 b'+str(i)
aliases={'b13+b6':'ML','b14+b7':'MR'}
def load():
    if PROFILE.exists():
        data=json.loads(PROFILE.read_text(encoding='utf8'))
        return data['keyboard'],data['gamepad']
    old=ROOT/'keys.json'
    rules=json.loads(old.read_text(encoding='utf8'))[0] if old.exists() else {}
    return {aliases.get(k,k):v for k,v in rules.items() if v in keys},{}
def save(kb,game):
    ROOT.mkdir(parents=True,exist_ok=True)
    f=PROFILE.with_suffix('.tmp')
    f.write_text(json.dumps(dict(keyboard=kb,gamepad=game),ensure_ascii=False,indent=2),encoding='utf8')
    f.replace(PROFILE)
def title(key):
    return ' + '.join(names.get(k,k) for k in key.split('+'))
def decode(b,mask):
    bits=int.from_bytes(b[:2],'little')
    active={f'b{i}' for i in range(16) if bits>>i&1}
    hat=b[2]&15
    if hat<8:active.update('h0.'+str(i) for i in [(1,),(1,2),(2,),(2,4),(4,),(4,8),(8,),(8,1)][hat])
    for flag,a,z,name in [(1,'b6','b13','ML'),(2,'b7','b14','MR')]:
        if mask&flag:
            active.difference_update([a,z])
            active.add(name)
    return active
def matches(active,rules):
    found=[(set(k.split('+')),v) for k,v in rules.items() if set(k.split('+'))<=active]
    return [(s,k) for s,k in found if not any(s<t for t,_ in found)]
def keyboard(active,rules):
    return {keys[k] for s,k in matches(active,rules) if k in keys}
bits={'X':4,'A':5,'B':6,'Y':7,'LB':8,'RB':9,'L5':10,'R5':11,'Back':12,'Start':13,'LS':14,'RS':15}
hats=[1,3,2,6,4,12,8,9]
def remap(r,active,rules):
    if not rules:return r
    used=set()
    outs=set()
    for inputs,to in matches(active,rules):
        used.update(inputs)
        outs.add(to)
    outs.update(defaults.get(k) for k in active-used)
    btn=sum(1<<bits[k] for k in outs if k in bits)
    hat=sum(1<<i for i,n in enumerate(['方向 上','方向 右','方向 下','方向 左']) if n in outs)
    btn|=hats.index(hat) if hat and hat in hats else 8
    lt=r.lt if 'b8' not in used else 0
    rt=r.rt if 'b9' not in used else 0
    if 'b15' in active-used:outs.add('Guide')
    return DS(r.lx,r.ly,r.rx,r.ry,btn,int('Guide' in outs),lt or (255 if 'LT' in outs else 0),rt or (255 if 'RT' in outs else 0))

class Engine:
    def __init__(self):
        self.stop=threading.Event()
        self.events=queue.Queue()
        self.settings=(False,False,{}, {})
        self.held=set()
        self.thread=threading.Thread(target=self.loop,daemon=True)
    def configure(self,bridge,enable,kb,game):
        self.settings=(bridge,enable,kb.copy(),game.copy())
    def emit(self,want):
        for code in self.held^want:
            C.windll.user32.keybd_event(code,C.windll.user32.MapVirtualKeyW(code,0),int(37<=code<=40)+(2 if code in self.held else 0),0)
        self.held=want
    def loop(self):
        notify=self.events.put
        while not self.stop.is_set():
            d,p=None,None
            try:
                a=[x for x in hid.enumerate(0x79,0x181c) if x['usage']==5]
                if len(a)!=1:raise OSError('请连接一个 2.4G 接收器')
                d=hid.device()
                d.open_path(a[0]['path'])
                t=Translator()
                last=opts=None
                active=set()
                retry=0
                notify(('hid',True,''))
                while not self.stop.is_set():
                    b=bytes(d.read(64,60))
                    new=self.settings
                    if not b:
                        if last is None:continue
                        b=last
                    if len(b)!=9:raise OSError('手柄模式不匹配')
                    bridge,enable,kb,game=new
                    created=False
                    if not bridge and p:
                        p.close()
                        p=None
                        notify(('pad',False,''))
                    if bridge and not p and time.monotonic()>=retry:
                        try:
                            if hid.enumerate(VID,PID):raise RuntimeError('请先退出旧版桥接')
                            p=Pad()
                            created=True
                            notify(('pad',True,''))
                        except Exception as ex:
                            retry=time.monotonic()+3
                            notify(('pad',False,str(ex)))
                    if b==last and new is opts and not created:continue
                    r=t.convert(b)
                    changed=last is None or b[:3]!=last[:3]
                    if changed:
                        active=decode(b,t.paddles)
                        notify(('input',active))
                    if changed or new is not opts:
                        self.emit(keyboard(active,kb) if enable and kb else set())
                    if p:p.send(remap(r,active,game))
                    opts=new
                    last=b
            except Exception as ex:
                notify(('hid',False,str(ex)))
            finally:
                self.emit(set())
                if p:p.close()
                if d:d.close()
                notify(('input',set()))
                notify(('pad',False,''))
            self.stop.wait(1)
    def close(self):
        self.stop.set()
        if self.thread.is_alive():self.thread.join(2)
        self.emit(set())
