"""Offline comparison with the ATK AXE receiver reader. No OS HID calls.
Only the simple, short-item descriptor layout of the bundled snapshots is supported.
"""
from pathlib import Path
from collections import Counter
import json
import gzip
import sys

HERE = Path(__file__).resolve().parent
AXE = "413D:2131"
PAGE = "FF10:0001"
IN, OUT = {"81": 64}, {"80": 64}

def decode(path):
    data = bytes.fromhex(path.read_text(encoding="ascii"))
    pos = depth = rid = 0
    page = usage = size = count = None
    tops = []
    bits = {8: Counter(), 9: Counter(), 11: Counter()}
    while pos < len(data):
        tag = data[pos]
        pos += 1
        n = (0, 1, 2, 4)[tag & 3]
        if tag == 254 or pos+n > len(data):
            raise ValueError("unsupported long item or truncated descriptor")
        v = int.from_bytes(data[pos:pos+n], "little")
        pos += n
        kind, item = (tag >> 2) & 3, tag >> 4
        if kind == 1:
            if item == 0: page = v
            elif item == 7: size = v
            elif item == 8: rid = v
            elif item == 9: count = v
            elif item in (10, 11): raise ValueError("unexpected push/pop")
        elif kind == 2 and item == 0:
            usage = v
        elif kind == 0:
            if item == 10:
                if not depth: tops.append(f"{page:04X}:{usage:04X}")
                depth += 1
            elif item == 12:
                depth -= 1
                if depth < 0: raise ValueError("unexpected collection end")
            elif item in bits:
                if not depth or not size or not count: raise ValueError("missing item context")
                bits[item][rid] += size * count
            usage = None
    if depth or len(tops) != 1: raise ValueError("expected a single top-level collection")
    def lengths(kind):
        return {f"{i:02X}": (n+7)//8 + int(i != 0) for i,n in bits[kind].items()}
    return dict(usage=tops[0], input=lengths(8), output=lengths(9), feature=lengths(11))

def match(usb, reports):
    result = dict(receiver_id=usb == AXE, usage=reports['usage']==PAGE,
                  input_exact=reports.get('input') == IN if 'input' in reports else None,
                  output_exact=reports.get('output') == OUT if 'output' in reports else None)
    return dict(**result, eligible=all(result.values()))

def summarize(capture):
    counts = Counter()
    with gzip.open(capture, 'rt', encoding="ascii") as src:
        for line in src:
            b = bytes.fromhex(line.split()[1])
            if len(b)!=64: raise ValueError("unexpected Pro frame length")
            counts[b[:2 if b[0]==0x81 else 1].hex(' ').upper()] += 1
    return dict(sorted(counts.items()))

def main():
    rows = {}
    for label,usb,f in [('Gamepad','0079:181C','pad.hid'),('XInput (Windows HID)','045E:028E','xbox.hid'),
                        ('Pro','057E:2009','pro.hid'),('Receiver Update (PnP history)','1A34:F517',None)]:
        reports = decode(HERE/f) if f else {'usage':'FF00:0001'}
        rows[label] = dict(usb=usb, reports=reports, checks=match(usb,reports))
    pro = rows['Pro']['reports']
    tests = dict(reference=match(AXE,dict(usage=PAGE,input=IN,output=OUT))['eligible'],
                 pro_id_only=match(AXE,pro)['eligible'],
                 pro_id_and_usage=match(AXE,dict(pro,usage=PAGE))['eligible'])
    if tests!={'reference':True,'pro_id_only':False,'pro_id_and_usage':False} or any(r['checks']['eligible'] for r in rows.values()):
        raise RuntimeError("unexpected compatibility result")
    expected=json.loads((HERE/'pro-counts.json').read_text(encoding='utf-8-sig'))
    if len(sys.argv)>1 and summarize(Path(sys.argv[1]))!=expected:
        raise ValueError("Pro counts differ from stored summary")
    print(json.dumps(dict(devices=rows,synthetic_tests=tests,pro_headers=expected,raw_recount=len(sys.argv)>1),indent=2))

if __name__=='__main__': main()
