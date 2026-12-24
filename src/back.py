import asyncio,json,os,sys,time,hashlib
from pathlib import Path
from j20.controller import scan,ControllerConnection
from j20 import protocol as proto
from j20.reports import decode_key_rle
base=Path(os.environ['LOCALAPPDATA'])/'J20Mapper'/'backups'
slots={'L':6,'R':7}
names=['Down','Up','Right','Left','A','B','X','Y','LB','RB','LT','RT','LS','RS','Minus','Plus']
codes=[13,14,15,16,1,2,3,4,5,6,7,8,11,12,93,94]
def make(target):
    if not target:return b'\0'
    mask=8
    for n in target: mask|=1<<(4+names.index(n))
    return bytes([12,100,0])+mask.to_bytes(3,'little')+bytes([5,0,8,0,0,5,0])
def describe(data):
    if data==b'\0':return 'Empty'
    mask=int.from_bytes(data[3:6],'little')
    buttons=[n for i,n in enumerate(names) if mask&(16<<i)]
    return '+'.join(buttons) if make(buttons)==data else 'Custom '+data.hex(' ')
async def get(c):
    v=await c.read(0xb5,(0,slots[c.side]))
    if not v or len(v)!=1+v[0] or len(v) not in (1,8,13): raise ValueError('Unsupported macro length. No write.')
    return v
async def write(c,v,log):
    # J20 uses the KeyLinker one-chunk packed macro record. Only change slot tag.
    seq=c.seq.next()&0x87
    frame=bytearray(proto.build(0x35,v,seq))
    frame[1]|=slots[c.side]<<5
    frame[-1]=proto.crc8(frame[:-1])
    await c._write_plain(bytes(frame))
    await asyncio.sleep(0.8)
    check=await get(c)
    log(c.side+' readback: '+describe(check))
    if v!=check:raise RuntimeError(c.side+' readback mismatch: '+check.hex(' '))
async def run(plan=None,log=print,only=None,expected=None):
    sides=list(plan or only or 'LR')
    devices=await scan(4)
    found={}
    for s in sides:
        matches=[x for x in devices if x.name=='AL-J20-'+s]
        if len(matches)!=1:raise RuntimeError('Need one active AL-J20-'+s)
        found[s]=matches[0]
    conns={}
    pending={}
    try:
        for s,x in found.items():
            c=ControllerConnection(x.address,x.name,s)
            conns[s]=c
            await asyncio.wait_for(c.connect(),20)
            info=await c.read_info()
            cap=await c.read_capabilities()
            layout=await c.read(0xb0,(0,5))
            if (info.vid,info.pid,info.version)!=('1025','2009','2.01') or cap.macro_slots!=[slots[s]] or decode_key_rle(layout[2:])!=[18+(s=='R')]+codes:
                raise ValueError('Incompatible device or firmware')
            old=await get(c)
            log(s+'   '+describe(old)+'   ['+old.hex(' ')+']')
            if expected and old!=expected[s]:raise ValueError('Unexpected record '+s)
            folder=base/hashlib.sha256(x.address.encode()).hexdigest()[:12]
            folder.mkdir(parents=True,exist_ok=True)
            original=folder/(s+'-original.bin')
            if not original.exists():
                with original.open('xb') as f:f.write(old)
            if plan:
                new=original.read_bytes() if plan[s] is None else make(plan[s])
                if len(new) not in (1,8,13) or new[0]!=len(new)-1:raise ValueError('Invalid backup')
                if old!=new:
                    (folder/(s+'-'+str(time.time_ns())+'.bin')).write_bytes(old)
                    pending[s]=new
        for s,v in pending.items():
            log(s+' -> '+describe(v))
            await write(conns[s],v,log)
        log('OK')
    finally:
        for c in conns.values():
            await c.disconnect()
