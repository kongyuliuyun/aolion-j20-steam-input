"""Offline AL-D1 Windows USB report and charging comparison. No device access."""
from pathlib import Path
from collections import Counter
import sys,gzip,json
here=Path(__file__).resolve().parent
def read(p):return (here/p).read_text(encoding='utf-8-sig')
def load(p):return json.loads(read(p))
def require(cond,reason):
    if not cond:raise ValueError(reason)
def fields(d):
    require(len(d)==124,'Gamepad report descriptor length')
    pos=page=count=size=0
    bits={'in':0,'out':0}
    result=[]
    while pos<len(d):
        tag=d[pos];pos+=1
        n=(0,1,2,4)[tag&3]
        require(tag!=254 and pos+n<=len(d),'HID short item expected')
        value=int.from_bytes(d[pos:pos+n],'little')
        pos+=n
        tag &= 252
        if tag==4:page=value
        elif tag==8:usage=value
        elif tag==0x74:size=value
        elif tag==0x94:count=value
        elif tag==0x80:bits['in']+=size*count
        elif tag==0x90:
            result.append((bits['out']//8,page,usage,count,size,value))
            bits['out']+=size*count
        elif tag in (0x84,0xb0,0xa4,0xb4):raise ValueError('Unexpected report ID, feature, or global stack')
    require(bits=={'in':72,'out':32},'report sizes')
    require(result==[(i,8,0x43+i,1,8,0x82) for i in range(4)],'Output usages')
    return result
def summarize(directory):
    def data(t):
        with gzip.open(directory/(t+'.tsv.gz'),'rt') as f:
            for line in f:
                ts,frame=line.split()
                yield float(ts),bytes.fromhex(frame)
    report_lengths=Counter()
    windows=[(0,60),(75,100),(106,135),(141,240)]
    counts=[Counter() for _ in windows]
    hat_high=Counter()
    for source in ('base','power'):
        for seconds,b in data(source):
            report_lengths[str(len(b))]+=1
            hat_high[str(b[2]>>4)]+=1
            if source=='power':
                for index,(start,end) in enumerate(windows):
                    if start<=seconds<end:
                        counts[index][b.hex(' ')]+=1;break
    events=[json.loads(s) for s in (directory/'power.jsonl').read_text(encoding='utf-8-sig').splitlines()]
    rows=[]
    charged=counts[1].most_common(1)[0][0]
    for i,(a,b) in enumerate(windows):
        states=sorted(set((e['side'],e['bars'],e['charging']) for e in events if e['tag']=='battery' and a<=e['began'] and e['s']<b))
        rows.append(dict(window_s=[a,b],frames=sum(counts[i].values()),variants=len(counts[i]),most_common=counts[i].most_common(1)[0][0],charged_pattern_matches=counts[i][charged],ble_samples_unique=[list(t) for t in states]))
    return dict(lengths=dict(report_lengths),hat_high=dict(hat_high),windows=rows)
if __name__=='__main__':
    print('Output offset, page, usage, count, size, flags:',fields(bytes.fromhex(read('gamepad.hex'))))
    device,inp,out=load('get-report.json')['rows']
    require(device['transferred']==18 and bytes.fromhex(device['reply'])[8:12]==bytes.fromhex('79 00 1c 18'),'identity')
    for row,kind,length in ((inp,1,9),(out,2,4)):
        require(bytes.fromhex(row['setup'])==bytes([0xa1,1,0,kind,0,0,length,0]),'GET_REPORT request')
        require(row['transferred']==0 and row['reply']=='' and int(row['usbd_status'],16)&0xffffffff==0x80000800,'USB completion')
    require(load('get-report.json')['released'],'not returned')
    w=load('windows-input.json')
    require(w['input_0079_181C']==9 and w['input_F055_4A20']==64,'restoration')
    stats=load('frames.json')
    if len(sys.argv)>1: require(summarize(Path(sys.argv[1]))==stats,'capture summary')
    require(stats['lengths']=={'9':218587} and stats['hat_high']=={'0':218587},'input sizes and padding')
    require(stats['windows'][3]['charged_pattern_matches']==15,'false positives')
    print('PASS: captures, request metadata, transfer status and restoration checked. Raw recount:',len(sys.argv)>1)
