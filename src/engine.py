"""Shared input pipeline. One worker owns both the HID and ViGEm handles."""
import ctypes as C
import os,queue,threading,time,json
from pathlib import Path
import hid
from pad import Pad,VID,PID,DS
from translate import Translator,NEUTRAL,LT_OFFSET,RT_OFFSET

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
        self.pad=None
        self.last_frame=None
        self.reopen=threading.Event()
        self.activity=(0.,0.)
        self.thread=threading.Thread(target=self.loop,daemon=True)
    def configure(self,bridge,enable,kb,game):
        self.settings=(bridge,enable,kb.copy(),game.copy())
    def emit(self,want):
        for code in self.held^want:
            C.windll.user32.keybd_event(code,C.windll.user32.MapVirtualKeyW(code,0),int(37<=code<=40)+(2 if code in self.held else 0),0)
        self.held=want
    def _reset(self, reason):
        self.activity = (0., 0.)
        self.emit(set())
        self.events.put(('hid', False, reason))
        self.events.put(('input', set()))
        if self.pad:
            try:
                self.pad.send(Translator().convert(NEUTRAL))
            except Exception:
                self._detach()

    def _detach(self):
        p, self.pad = self.pad, None
        if p:
            try:
                p.close()
            except Exception:
                pass
            self.events.put(('pad', False, ''))

    def loop(self):
        try:
            while not self.stop.is_set():
                self.reopen.clear()
                d = None
                try:
                    a = [x for x in hid.enumerate(0x79, 0x181c) if x['usage'] == 5]
                    if len(a) != 1:
                        raise OSError('请连接一个 2.4G 接收器')
                    d = hid.device()
                    d.open_path(a[0]['path'])
                    self._read(d)
                    self._reset('正在重新打开接收器…')
                except Exception as ex:
                    self._reset(str(ex))
                finally:
                    if d:
                        try:
                            d.close()
                        except Exception:
                            pass
                for _ in range(10):
                    if self.reopen.is_set() or self.stop.wait(.1):
                        break
                    self._expire_pad(time.monotonic())
        finally:
            self._detach()
            self.emit(set())

    def _expire_pad(self, now):
        if self.pad and (not self.settings[0] or
                         (self.last_frame is not None and now-self.last_frame >= 10)):
            self._detach()

    def _read(self, d):
        notify = self.events.put
        t = Translator()
        last = opts = None
        active = set()
        retry = 0
        stamp = time.monotonic()
        while not self.stop.is_set() and not self.reopen.is_set():
            b = bytes(d.read(64, 60))
            if self.stop.is_set() or self.reopen.is_set():
                return
            now = time.monotonic()
            new = self.settings
            bridge, enable, kb, game = new
            if not bridge or not b:
                self._expire_pad(now)
            if not b and self.held and new is not opts:
                self.emit(set())
                opts = None
            if last is not None and now - stamp >= .6:
                self._reset('接收器数据中断，已释放所有输出')
                t = Translator()
                last = opts = None
            if not b:
                if now - stamp >= 3:
                    raise OSError('未收到接收器数据，正在重试…')
                continue
            if len(b) != 9:
                raise OSError('手柄模式不匹配')
            self.last_frame = stamp = now
            if last is None:
                notify(('hid', True, ''))
            created = False
            if bridge and not self.pad and now >= retry:
                try:
                    if hid.enumerate(VID,PID):
                        raise RuntimeError('请先退出旧版桥接')
                    self.pad = Pad()
                    created = True
                    notify(('pad', True, ''))
                except Exception as ex:
                    retry = time.monotonic() + 3
                    notify(('pad', False, str(ex)))
            if b == last and new is opts and not created:
                continue
            if last is not None and b != last:
                self.track(last, b, now)
            r = t.convert(b)
            changed = last is None or b[:3] != last[:3]
            if changed:
                active = decode(b, t.paddles)
                notify(('input', active))
            if changed or new is not opts:
                self.emit(keyboard(active,kb) if enable and kb else set())
            if self.pad:
                try:
                    self.pad.send(remap(r, active, game))
                except Exception:
                    self._detach()
                    retry = now + 1
                    notify(('pad', False, '正在恢复虚拟手柄…'))
            opts = new
            last = b

    def track(self, old, b, now):
        # Count new edges, never repeated idle frames or an unchanged held button.
        down = int.from_bytes(b[:2], 'little') & ~int.from_bytes(old[:2], 'little')
        left = down & 0x2540 or ((b[2]&15) < 8 and (b[2]&15) != (old[2]&15))
        right = down & 0x4a9b
        def moved(x, trigger):
            return (b[trigger] > 24 and b[trigger] > old[trigger]) or any(
                abs(b[i]-128) > 32 and abs(b[i]-128) > abs(old[i]-128) for i in (x, x+1))
        l, r = self.activity
        self.activity = (now if left or moved(3,LT_OFFSET) else l, now if right or moved(5,RT_OFFSET) else r)


    def close(self):
        self.stop.set()
        if self.thread.is_alive():self.thread.join(2)
        self.emit(set())
