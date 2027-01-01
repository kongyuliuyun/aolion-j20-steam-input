"""Offline consistency checks for the included AL-D1 and J20 observations."""
from pathlib import Path
import csv, json

def check(condition, name):
    if not condition:
        raise ValueError(name)

root = Path(__file__).resolve().parent
def read(name):
    return (root / name).read_text(encoding='utf-8-sig')

for mode, expected, size in [('pad',124,64), ('xbox',None,32), ('pro',203,64)]:
    raw = bytes.fromhex(read('AL-D1-' + mode + '.hex'))
    check(raw[:2] == b'\x09\x02' and len(raw) == int.from_bytes(raw[2:4],'little'),mode)
    cursor, hid, endpoints, interface = 0, None, {}, None
    while cursor < len(raw):
        desc = raw[cursor:cursor + raw[cursor]]
        check(len(desc) >= 2 and len(desc) == desc[0], mode+' invalid length')
        cursor += len(desc)
        if desc[1] == 4:
            interface = desc[5:8].hex()
        if desc[1] == 0x21 and interface == '030000':
            check(desc[6] == 0x22,mode+' missing report type')
            hid = int.from_bytes(desc[7:9],'little')
        if desc[1] == 5:
            endpoints[desc[2]] = int.from_bytes(desc[4:6],'little')
    check(interface == ('ff5d01' if mode=='xbox' else '030000'),mode+' interface')
    check(hid == expected and endpoints == {129:size,1:size},mode+' endpoints or HID')
    print(mode, 'HID length',hid,'endpoints',endpoints)
summary = read('usb-summary.txt').splitlines()
check([s for s in summary if s.startswith('complete ')] == ['complete '+x for x in ('pad','xbox','pro','pad')], 'mode order')
check([s.split()[1:3] for s in summary if s.startswith('target ')] == [['0x79','0x181c'],['0x45e','0x28e'],['0x57e','0x2009'],['0x79','0x181c']], 'USB IDs')
cat=json.loads(read('keylinker-catalog.json'))['data']
check([cat[k] for k in ('vid','pid','product_name','version')] == ['1025','2009','ZXD2208 J20','2.01'],'catalog')
pkg=json.loads(read('J20-package.json'))
check(pkg['verified_md5'] in cat['file_display_name'] and pkg['source'].endswith(cat['file_name']), 'package')
headers=json.loads(read('header-comparison.json'))
for model,ver in [('J20',201),('Manba',221)]:
    h=headers[model]
    check(h['marker_at_0x5c']=='EPIC' and h['version_at_0x80']==ver and h['prefix'].startswith('46 4f 54 00'), model)
check(headers['same_bytes_0x70_0x7f'] is False, 'hardware field')
rows=list(csv.DictReader(read('voltages.csv').splitlines()))
volts=[r for r in rows if r['command']=='0x50']
check(len(volts)==17 and all(r['ACK']=='0x80' and r['data_15_16']=='0000' for r in volts),'voltage responses')
check(sum(r['command']=='0x2' and r['ACK']=='0x82' for r in rows)==4,'device info')
for side in ('L','R'):
    check({r['charging'] for r in rows if r['side']==side}=={'True','False'},'BLE '+side)
print('PASS: Gamepad restored, J20 2.01, 17 zero voltage replies, BLE charging changed on both sides.')
