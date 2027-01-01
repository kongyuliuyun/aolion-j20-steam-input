"""Offline verification for the two AL-D1 descriptor reads. Python 3.9+."""
from pathlib import Path
from collections import Counter
import json,struct
root=Path(__file__).resolve().parent
def read(path): return (root/path).read_text(encoding='utf-8-sig')
def hx(path): return bytes.fromhex(read(path))
def check(ok,what):
    if not ok: raise ValueError(what)
def unpack(data,off=0): return int.from_bytes(data[off:off+2],'little')
def split_config(data):
    check(unpack(data,2)==len(data),'configuration length')
    ret=[]
    while data:
        n=data[0]
        check(2<=n<=len(data),'descriptor boundary')
        ret.append(data[:n])
        data=data[n:]
    return ret
def report(data):
    # Short-item parser restricted to the four descriptors in this package.
    page=usage=bits=count=None
    rid=i=depth=0
    fields=Counter()
    top=[]
    while i<len(data):
        tag=data[i];i+=1
        n=(0,1,2,4)[tag&3]
        check(tag!=254 and i+n<=len(data),'truncated or long item')
        v=int.from_bytes(data[i:i+n],'little')
        i+=n
        code=tag&252
        if code==0x04:page=v
        elif code==0x08:usage=v
        elif code==0x74:bits=v
        elif code==0x94:count=v
        elif code==0x84:rid=v
        elif code==0xa0:
            if depth==0:top.append((page,usage,v))
            depth+=1
        elif code==0xc0:depth-=1
        elif code in (0x80,0x90,0xb0):
            check(depth and count and bits,'report fields')
            fields[({0x80:'in',0x90:'out',0xb0:'feature'}[code],rid)]+=bits*count
        elif code in (0xa4,0xb4): raise ValueError('unhandled global stack')
    check(depth==0,'collection balance')
    return top,dict(fields)
for p in (root/'capture').glob('*.hex'):
    check(hx(p)==hx('repeat/capture/'+p.name),'second read '+p.name)
d=hx('capture/device.hex')
check(d==hx('capture/device-get.hex') and len(d)==18,'device read')
check((unpack(d,8),unpack(d,10),d[17])==(0x1a34,0xf517,1),'identity')
check(d[14:17]==bytes([0,2,0]),'string indexes')
check(hx('capture/languages.hex')==bytes.fromhex('04 03 09 04'),'language')
prod=hx('capture/string-0409-2.hex')
check(prod[0]==len(prod) and prod[1]==3 and prod[2:].decode('utf-16-le')=='Receiver Update','product')
cfg,iface,hid,ep1,ep2=split_config(hx('capture/config-0.hex'))
check(cfg[4]==1 and iface==bytes.fromhex('09 04 00 00 02 03 00 00 00'),'single HID interface')
check(hid==hx('capture/hid-0-0-0.hex') and hid[5:7]==bytes([1,34]),'HID class')
check({x[2] for x in (ep1,ep2)}=={0x81,1} and all(x[1]==5 and x[3:]==bytes.fromhex('03 40 00 01') for x in (ep1,ep2)),'endpoints')
raw=hx('capture/hid-0-0-0-report-usb.hex')
check(len(raw)==unpack(hid,7)==29,'raw HID length')
expected=([(0xff00,1,1)],{('in',0):512,('out',0):512})
check(report(raw)==report(hx('capture/collection-0-hidapi.hex'))==expected,'HID fields')
caps,=json.loads(read('capture/caps-f517.json'))
check((caps['input'],caps['output'],caps['feature'])==(65,65,0),'HidP caps')
check(len(json.loads(read('capture/collections.json')))==1,'single top-level collection')
active=hx('wake/restored-device.hex')
check((unpack(active,8),unpack(active,10))==(0x79,0x181c),'return to Gamepad')
pad=split_config(hx('wake/restored-config.hex'))
check(len(pad)==5 and pad[0][4]==1 and pad[1][5]==3,'one Gamepad interface')
check(hx('wake/restored-config.hex')==hx('baseline-pad.hex'),'configuration restored')
pr=hx('wake/restored-report.hex')
check(len(pr)==unpack(pad[2],7)==124 and report(pr)==([(1,5,1)],{('in',0):72,('out',0):32}),'Gamepad reports')
log=read('wake/events.log')
check("('1A34:F517', 0)" in log and "('0079:181C', 1)" in log and 'F517 input lengths {}' in log,'monitor log')
print('PASS: two matching USB captures, 1 HID interface, FF00:0001, 64 B IN and OUT, 0 Feature, no report IDs.')
print('PASS: Gamepad restored, 9 B IN and 4 B OUT, no second F517 collection observed.')
