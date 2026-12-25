from J20Hub import *
from PySide6.QtTest import QTest
app=QApplication([]);app.setStyle('Fusion');app.setQuitOnLastWindowClosed(False)
w=Hub(True)
w.show()
QTest.qWait(80)
def check(i):
    assert w.stack.currentIndex()==i and w.stack.currentWidget().isVisible()
    assert w.heading.text()==w.nav[i].text().strip()
    assert [j for j,b in enumerate(w.nav) if b.isChecked()]==[i]
def press(b,i):
    QTest.mouseClick(b,Qt.LeftButton,Qt.NoModifier,b.rect().center())
    QTest.qWait(15)
    print('target',i,'actual',w.stack.currentIndex(),[x.isChecked() for x in w.nav])
    check(i)
try:
    for i in (1,2,3,4,5,5,4,0,0,2,1,1,3,2,0):press(w.nav[i],i)
    for i in (1,3):
        b=next(b for b in w.stack.widget(0).findChildren(QPushButton) if ('Steam' if i==3 else '编辑') in b.text())
        press(b,i);press(w.nav[0],0)
    press(w.nav[1],1);w.learnbtn.click();assert w.learning
    press(w.nav[2],2);assert not w.learning
    print('PASS')
finally:w.shutdown()
