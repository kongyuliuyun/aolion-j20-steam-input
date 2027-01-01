from J20Hub import *
from unittest.mock import patch
import tempfile
from translate import Translator
app=QApplication([]);app.setStyle('Fusion');app.setQuitOnLastWindowClosed(False)
def pump():
 for i in range(15):app.processEvents();time.sleep(.01)
with tempfile.TemporaryDirectory() as tmp:
 E.PROFILE=Path(tmp)/'test.json'
 E.ROOT=Path(tmp)
 w=Hub(True);w.show();pump()
 assert w.tray.isVisible()
 w.showMinimized();pump();assert not w.isVisible()
 w.activation(QSystemTrayIcon.Trigger);pump();assert w.isVisible() and not w.isMinimized()
 w.close();pump();assert not w.isVisible()
 w.traymap();pump();assert w.isVisible() and w.stack.currentIndex()==1
 w.e.events.put(('hid',True,''));w.learn()
 w.e.events.put(('input',{'MR'}));w.e.events.put(('input',set()));pump()
 assert w.sources[w.table.currentRow()]=='MR' and w.count==[0,1]
 w.key.setCurrentText('F24');w.out.setCurrentText('L5');w.commit(False)
 assert E.load()==({'MR':'F24'},{'MR':'L5'})
 w.ta.trigger();assert w.e.settings[1] and w.kcheck.isChecked()
 w.tuck();assert not w.isVisible() and w.e.settings[1]
 before=w.bs.isChecked()
 w.tb.trigger();assert w.bs.isChecked()!=before
 with patch.object(E.C.windll.user32,'keybd_event') as emit:
  w.e.emit(E.keyboard({'MR'},w.kb));w.e.emit(set())
  assert [(c.args[0],c.args[2]) for c in emit.call_args_list]==[(135,0),(135,2)]
 w.shutdown()
t=Translator()
for line in Path(__file__).with_name('physical.txt').read_text().splitlines():
 raw,which=line.split();packet=bytes.fromhex(raw)
 r=t.convert(packet);active=E.decode(packet,t.paddles)
 assert active=={'17':{'ML'},'16':{'MR'},'7':{'b13'},'8':{'b14'},'9':{'b6'},'10':{'b7'},'-':set()}[which]
 assert bytes(E.remap(r,active,{'b1':'LB'}))==bytes(r)
 if which=='17':
  assert E.remap(r,active,{'ML':'R5'}).buttons==2056
  assert E.remap(r,active,{'ML':'禁用'}).buttons==8
for h in range(8):
 b=bytes([0,0,h,128,128,128,128,0,0]);r=t.convert(b);assert E.remap(r,E.decode(b,0),{'MR':'LB'}).buttons==h
print('OK tray, mapping, learning, key release, storage, HID replay and D-pad')
