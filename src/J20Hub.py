from art import *
import engine as E
import steamcfg as S
import asyncio,sys,os,queue,threading,ctypes as C,time
from pathlib import Path
STYLE="""
QWidget {font:14px 'Microsoft YaHei UI';color:#172d42;}
QWidget#root {background:#f1f5f9;}
QFrame#rail {background:#102036;}
QFrame#card {background:white;border:1px solid #dfe7ef;border-radius:14px;}
QFrame#hero {background:#172d44;border-radius:15px;}
QLabel {background:transparent;}
QPushButton,QComboBox {background:white;border:1px solid #d6e1e9;border-radius:7px;padding:7px 13px;min-height:19px;font-weight:500;}
QPushButton:hover,QComboBox:hover{border-color:#1c9687;background:#effbf8;}
QPushButton:pressed{background:#daf5ee;}
QPushButton#main{background:#087b70;border-color:#087b70;color:white;font-weight:600;}
QPushButton#main:hover{background:#08645c;}
QPushButton:disabled,QPushButton#main:disabled,QComboBox:disabled{color:#8797aa;background:#edf1f5;border-color:#e1e7ef;}
QPushButton#nav{background:transparent;text-align:left;color:#bed0e1;border:0;padding:11px 12px;font-weight:500;}
QPushButton#nav:hover{background:#1e354f;color:white;}
QPushButton#nav:checked{background:#234554;color:#6ff0cc;font-weight:600;}
QComboBox{padding-right:6px;}
QComboBox::drop-down {border:0;width:24px;} QComboBox QAbstractItemView {background:white;selection-background-color:#d7f4ed;selection-color:#103941;outline:none;}
QTableWidget{border:0;background:white;outline:none;selection-background-color:#dcf5ee;selection-color:#09594e;alternate-background-color:#f6f9fc;}
QTableWidget::item {border:0;padding-left:8px;}
QHeaderView::section{background:#edf3f8;color:#566c82;border:0;font-size:12px;font-weight:600;padding:8px;}
QScrollBar:vertical{width:9px;background:#f4f7fa;}
QScrollBar::handle:vertical{background:#b6c7d4;border-radius:4px;min-height:28px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QMenu{background:white;padding:6px;border:1px solid #cbd8e3;}
QMenu::item{padding:8px 24px;border-radius:5px;}
QMenu::item:selected{background:#dff6ed;}
QMenu::separator{height:1px;background:#e4eaf1;margin:4px;}
QPlainTextEdit{background:#f4f7fa;border:0;border-radius:8px;padding:6px;}
"""
def lab(s='',size=14,color='#172d42',bold=False,wrap=False):
    a=QLabel(s);a.setStyleSheet(f'font-size:{size}px;color:{color};font-weight:{600 if bold else 400};')
    a.setWordWrap(wrap);a.setTextFormat(Qt.PlainText);return a
def btn(s,fn,kind=''):
    b=QPushButton(s);b.setObjectName(kind);b.clicked.connect(fn);b.setCursor(Qt.PointingHandCursor);return b
def combo(items):
    c=QComboBox();c.addItems(items);c.setMaxVisibleItems(13);return c
def box(parent=None,vert=False,margin=0,spacing=10):
    L=(QVBoxLayout if vert else QHBoxLayout)(parent)
    L.setContentsMargins(*([margin]*4 if isinstance(margin,int) else margin));L.setSpacing(spacing);return L
def add(l,*items):
    for a in items:
        if a is None:l.addStretch()
        elif isinstance(a,int):l.addSpacing(a)
        elif isinstance(a,QLayout):l.addLayout(a)
        else:l.addWidget(a)
    return l
def row(*a):return add(box(),*a)
def card(parent,kind='card',margin=18,spacing=10):
    f=QFrame();f.setObjectName(kind);parent.addWidget(f);return box(f,True,margin,spacing)
class Switch(QAbstractButton):
    def __init__(self,fn):
        super().__init__();self.setFixedSize(42,24);self.setCheckable(True);self.toggled.connect(fn);self.setCursor(Qt.PointingHandCursor)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.setPen(Qt.NoPen)
        p.setBrush(QColor('#098674' if self.isChecked() else '#bccad6'));p.drawRoundedRect(0,0,42,24,12,12)
        p.setBrush(Qt.white);p.drawEllipse(21 if self.isChecked() else 3,3,18,18);p.end()

class Hub(QWidget):
    def __init__(self,testing=False):
        super().__init__()
        self.testing=testing
        self.e=E.Engine();self.busy=False;self.learning=False;self.peak=set()
        self.link=self.pad=self.configured=False
        self.count=[0,0];self.active=set();self.until=[0.,0.]
        self.setObjectName('root');self.setWindowTitle('J20 控制台');self.setWindowIcon(QIcon(logo()))
        self.resize(986,586)
        self.setMinimumSize(900,540)
        self.setStyleSheet(STYLE)
        try:self.kb,self.game=E.load()
        except Exception:self.kb,self.game={},{};QMessageBox.warning(self,'配置','无法读取保存的按键映射。')
        main=box(self,spacing=0)
        rail=QFrame();rail.setObjectName('rail');rail.setFixedWidth(184);main.addWidget(rail)
        left=box(rail,True,(14,20,14,16),6)
        mark=QLabel();mark.setPixmap(logo().scaled(40,40,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        add(left,row(mark,lab('J20 控制台',18,'white',True),None),18)
        content=box(None,True,(24,20,24,17),14);main.addLayout(content,1)
        self.heading=lab('',22,'#142b42',True)
        self.badge=lab('等待接收器',12)
        add(content,row(self.heading,None,self.badge))
        self.stack=QStackedWidget();content.addWidget(self.stack,1)
        self.nav=[]
        self.navgroup=QButtonGroup(self)
        self.navgroup.idClicked.connect(self.goto)
        for i,(name,build) in enumerate(zip(['设备概览','按键映射','蓝牙背键','Steam 设置'],[self.home,self.mapping,self.hw,self.steam])):
            b=QPushButton('   '+name)
            b.setObjectName('nav')
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QSize(19,19))
            b.setCheckable(True)
            self.navgroup.addButton(b,i)
            left.addWidget(b)
            self.nav.append(b)
            page=QWidget();self.stack.addWidget(page);build(box(page,True,0,12))
        self.side=lab('  等待连接',12,MINT,True)
        add(left,None,self.side,lab('   J20    /    版本 4.0.1',11,'#91aac0'),7)
        for name,fn,idx in [('收至托盘',self.tuck,5),('退出程序',self.quit,4)]:
            b=btn('   '+name,fn,'nav');b.setIcon(glyph(idx));left.addWidget(b)
        self.foot=lab('启动中',12,'#607689')
        add(content,row(self.foot,None,lab('最小化或关闭窗口可收至托盘',12,'#71869a')))
        self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.menu=QMenu(self);self.menu.setStyleSheet(STYLE)
        self.menu.addAction('打开 J20 控制台',self.restore)
        self.menu.addAction('编辑按键映射',self.traymap)
        self.menu.addSeparator()
        self.ta=self.menu.addAction('键盘输出');self.ta.setCheckable(True);self.ta.triggered.connect(lambda:self.ks.setChecked(self.ta.isChecked()))
        self.tb=self.menu.addAction('Steam 桥接');self.tb.setCheckable(True);self.tb.triggered.connect(lambda:self.bs.setChecked(self.tb.isChecked()))
        self.menu.addSeparator();self.menu.addAction('退出程序',self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.activation)
        self.tray.show()
        self.goto(0);self.refresh();self.bs.setChecked(self.configured);self.sync()
        self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(20)
        if not testing:self.e.thread.start()
    def goto(self,i):
        if self.learning and i!=1:self.learn()
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.nav):
            b.setChecked(i==j);b.setIcon(glyph(j,MINT if i==j else '#a7bbce'))
        self.heading.setText(self.nav[i].text().strip())
        if i==3:self.refresh()
    def home(self,L):
        hero=card(L,'hero',(20,14,20,14),3);L.setStretch(0,3)
        self.counter=lab('L5   0 次      /      R5   0 次',13,'#9eb8cc')
        add(hero,row(lab('背键监测',15,'white',True),None,self.counter))
        self.pic=Rear();hero.addWidget(self.pic,1)
        self.recent=lab('按下手柄按键，在此查看输入',13,'#b7cfdf')
        self.recent.setAlignment(Qt.AlignCenter);hero.addWidget(self.recent)
        pair=box();L.addLayout(pair)
        c=card(pair,margin=(18,14,18,14),spacing=9)
        self.bs=Switch(self.sync);self.bs.setAccessibleName('Steam 桥接')
        self.bridgeText=lab('',13,'#60748b')
        add(c,row(lab('Steam 背键桥接',16,bold=True),None,self.bs),self.bridgeText,row(btn('管理 Steam 设置',lambda:self.goto(3)),None))
        c=card(pair,margin=(18,14,18,14),spacing=9)
        self.ks=Switch(self.sync);self.ks.setAccessibleName('键盘输出')
        self.keyText=lab('',13,'#60748b')
        add(c,row(lab('键盘输出',16,bold=True),None,self.ks),self.keyText,row(btn('编辑按键映射',lambda:self.goto(1)),None))
        pair.setStretch(0,1);pair.setStretch(1,1)
    def mapping(self,L):
        self.learnbtn=btn('学习按键',self.learn,'main');self.listen=lab('选择下方按键，或点击学习后按下并松开手柄键。',13,'#536b80')
        add(L,row(self.learnbtn,self.listen,None))
        group=box();L.addLayout(group,1)
        pane=card(group,margin=9)
        self.table=t=QTableWidget(0,3);pane.addWidget(t)
        t.setHorizontalHeaderLabels(['手柄输入','虚拟手柄','键盘'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);t.verticalHeader().hide()
        t.setShowGrid(False);t.setAlternatingRowColors(True);t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.verticalHeader().setDefaultSectionSize(32);t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setSelectionMode(QTableWidget.SingleSelection);t.currentCellChanged.connect(self.select)
        editor=card(group,margin=16,spacing=8);editor.parentWidget().setFixedWidth(254)
        self.chosen=lab('',17,'#0a756a',True)
        self.out=combo(['默认','禁用']+list(E.defaults.values()))
        self.key=combo(['未绑定']+list(E.keys))
        self.kcheck=QCheckBox('启用键盘输出');self.kcheck.toggled.connect(self.ks.setChecked);self.ks.toggled.connect(self.kcheck.setChecked)
        self.hint=lab('虚拟手柄输出仅在桥接开启时生效。',12,'#5e7489',wrap=True)
        add(editor,self.chosen,lab('虚拟手柄输出',12,'#54697d'),self.out,lab('键盘输出',12,'#54697d'),self.key,self.kcheck,self.hint,None,
            row(btn('恢复默认',lambda:self.commit(True)),btn('保存映射',lambda:self.commit(False),'main')))
        self.rows('ML')
    def rows(self,select):
        self.sources=list(E.names)+sorted((set(self.kb)|set(self.game)|{select})-set(E.names))
        t=self.table;t.blockSignals(True);t.setRowCount(len(self.sources))
        for i,k in enumerate(self.sources):
            for j,s in enumerate([E.title(k),self.game.get(k,E.defaults.get(k,'—')),self.kb.get(k,'—')]):
                v=QTableWidgetItem(s);v.setTextAlignment(Qt.AlignCenter);v.setToolTip(E.title(k)+'   /   '+k)
                if j and (k in (self.game if j==1 else self.kb)):v.setForeground(QColor('#087b70'))
                t.setItem(i,j,v)
        t.setCurrentCell(self.sources.index(select),0);t.blockSignals(False);self.select()
    def select(self,*a):
        i=self.table.currentRow()
        if i<0:return
        k=self.sources[i];name=E.title(k)
        self.chosen.setText(self.chosen.fontMetrics().elidedText(name,Qt.ElideRight,205));self.chosen.setToolTip(name)
        self.out.setCurrentText(self.game.get(k,'默认'));self.key.setCurrentText(self.kb.get(k,'未绑定'))
        self.hint.setText('键盘和手柄可同时输出。只想发送键盘时，请将虚拟手柄输出设为禁用。')
    def commit(self,reset):
        k=self.sources[self.table.currentRow()]
        kb,g=self.kb.copy(),self.game.copy()
        for d,c in [(kb,self.key),(g,self.out)]:
            if reset or c.currentIndex()==0:d.pop(k,None)
            else:d[k]=c.currentText()
        try:E.save(kb,g)
        except Exception as e:return self.notice(str(e))
        self.kb,self.game=kb,g;self.rows(k);self.sync()
        self.hint.setText('已恢复默认映射。' if reset else '已保存。'+('请启用键盘输出后使用。' if k in kb and not self.ks.isChecked() else ''))
    def learn(self):
        self.learning=not self.learning;self.peak=set()
        self.learnbtn.setText('取消学习' if self.learning else '学习按键')
        self.listen.setText('等待输入… 按下并松开一个按键或组合键。' if self.learning else '选择下方按键，或点击学习后按下并松开手柄键。')
        self.sync()
    def hw(self,L):
        c=card(L,margin=16)
        self.sidebox=combo(['左背键 ML','右背键 MR']);self.sidebox.currentIndexChanged.connect(self.preset)
        import back
        self.one=combo(['禁用']+back.names);self.two=combo(['无']+back.names)
        self.preset()
        add(c,row(lab('硬件宏',16,bold=True),None,btn('填入桥接组合',self.preset)),
            lab('保持手柄唤醒并断开手机应用。下方为待写入值，实际配置请查看读取结果。',13,'#527088',wrap=True),
            row(self.sidebox,lab('主键',13),self.one,lab('第二键',13),self.two),
            row(btn('读取配置',lambda:self.bluetooth('read')),btn('写入并回读',lambda:self.bluetooth('write'),'main'),None,btn('还原首次备份',lambda:self.bluetooth('restore'))))
        c=card(L,margin=16);L.setStretch(1,1)
        self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMinimumHeight(56);self.log.setMaximumBlockCount(100)
        self.log.setPlaceholderText('尚未读取手柄配置')
        add(c,lab('操作记录',15,bold=True),self.log,lab('桥接所需组合为左侧 LS + LB、右侧 RS + RB。改成其他组合后，背键可能无法识别。',12,'#627588',wrap=True))
    def preset(self,*a):
        i=self.sidebox.currentIndex();self.one.setCurrentText(['LS','RS'][i]);self.two.setCurrentText(['LB','RB'][i])
    def steam(self,L):
        c=card(L)
        self.status=lab('',16,bold=True)
        self.activate=btn('启用 Steam 映射',lambda:self.apply(True),'main')
        self.remove=btn('还原 Steam 设置',lambda:self.apply(False))
        add(c,self.status,lab('Steam 将识别 J20 Paddle Bridge，并忽略原接收器。修改配置时会正常重启正在运行的 Steam。',13,'#546c82',wrap=True),
            row(self.activate,self.remove,None))
        c=card(L)
        add(c,lab('在游戏中分配背键',16,bold=True),
          lab('打开游戏的控制器布局，依次选择「编辑布局 → 按键 → 扩展按键」，为 L5 和 R5 分别添加指令。',13,'#526c83',wrap=True),
          lab('硬件宏只会发送短按。同时按下 LS 与 LB 或 RS 与 RB 也可能触发背键。已按住其中一键时，桥接会保留普通组合。',13,'#526c83',wrap=True),
          row(btn('打开 Steam 控制器设置',self.opensteam),btn('查看本地配置',lambda:os.startfile(E.ROOT)),None))
        add(L,None)
    def opensteam(self):
        try:os.startfile('steam://open/settings/controller')
        except Exception as e:self.notice(str(e))
    def notice(self,text):QMessageBox.information(self,'J20 控制台',text)
    def confirm(self,text):return QMessageBox.question(self,'J20 控制台',text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def bluetooth(self,op):
        if self.busy:return self.notice('请等待当前操作完成。')
        s='LR'[self.sidebox.currentIndex()]
        dest=[c.currentText() for c in (self.one,self.two) if c.currentIndex()]
        plan=None
        if op!='read':
            if op=='write' and ((not self.one.currentIndex() and self.two.currentIndex()) or len(set(dest))!=len(dest) or set(dest) in [{'Up','Down'},{'Left','Right'}]):
                return self.notice('请选择有效的主键和第二键。')
            name='首次备份' if op=='restore' else ' + '.join(dest) or '禁用'
            if not self.confirm('将'+self.sidebox.currentText()+'设置为 '+name+'？\n将备份并替换手柄当前背键宏。'):return
            plan={s:None if op=='restore' else dest}
        self.log.appendPlainText('正在连接 AL-J20-'+s+' …')
        import back
        self.job(lambda:asyncio.run(back.run(plan,lambda t:self.e.events.put(('log',t)),only=s)),True)
    def job(self,func,bt):
        self.busy=True;self.sync()
        def worker():
            try:func();err=''
            except Exception as e:err=str(e) or type(e).__name__
            self.e.events.put(('done',bt,err))
        threading.Thread(target=worker,daemon=True).start()
    def refresh(self):
        try:
            m,b=S.fields(S.cfg.read_bytes())
            self.configured=bool(b and b'79/181c' in b[1].lower() and b'J20 Paddle Bridge' in m[1])
            self.status.setText('Steam 映射已启用' if self.configured else 'Steam 映射未启用')
            self.activate.setEnabled(not self.configured)
            self.remove.setEnabled(b'J20 Paddle Bridge' in m[1])
        except Exception as e:self.status.setText('无法读取 Steam 配置');self.status.setToolTip(str(e))
    def apply(self,on):
        if self.busy:return self.notice('请等待当前操作完成。')
        if not self.confirm(('启用背键桥接映射并忽略原接收器？' if on else '移除背键桥接映射，重新使用原接收器？')+'\n运行中的 Steam 会退出并重新启动。'):return
        self.job(lambda:S.restart(on),False)
    def sync(self,*a):
        if not hasattr(self,'ta'):return
        on=self.ks.isChecked()
        self.ta.setChecked(on);self.tb.setChecked(self.bs.isChecked())
        self.e.configure(self.bs.isChecked(),on and not self.learning and not self.busy,self.kb,self.game)
        self.update_status()
    def update_status(self):
        key='暂停' if self.busy or self.learning else '开启' if self.ks.isChecked() else '关闭'
        bridge='已连接' if self.pad else '等待连接' if self.bs.isChecked() else '未开启'
        self.side.setText('  ●  2.4G 已连接' if self.link else '  ○  未连接接收器')
        self.badge.setText('  ●   2.4G 接收器在线  ' if self.link else '  等待手柄连接  ')
        self.badge.setStyleSheet('background:#dcf4ed;color:#0c7566;border-radius:12px;padding:5px;font-size:12px;' if self.link else 'color:#906300;')
        self.keyText.setText(f'已设置 {len(self.kb)} 项映射   ·   输出{key}')
        self.bridgeText.setText(('虚拟手柄'+bridge+'   ·   '+('映射已启用' if self.configured else '未配置 Steam')) if self.bs.isChecked() else '桥接已暂停，键盘映射仍可用')
        status='桥接'+bridge+'     /     键盘输出'+key
        self.foot.setText('操作进行中，请稍候…' if self.busy else status)
        self.tray.setToolTip('J20 控制台\n'+status)
    def tick(self):
        redraw=False
        while not self.e.events.empty():
            kind,*args=self.e.events.get()
            if kind in ('hid','pad'):
                if kind=='hid':self.link=args[0]
                else:self.pad=args[0]
                self.update_status()
                if args[1]:self.recent.setText(args[1][:54])
                elif kind=='pad' and self.pad:self.recent.setText('按下手柄按键，在此查看输入')
            elif kind=='input':
                active=args[0]
                for i,n in enumerate(('ML','MR')):
                    if n in active and n not in self.active:
                        self.count[i]+=1;self.until[i]=time.monotonic()+.22;redraw=True
                self.active=active
                if active:
                    self.recent.setText('最近输入    '+E.title('+'.join(sorted(active)))[:48])
                if self.learning:
                    if len(active)>len(self.peak):self.peak=active
                    if self.peak and not active:
                        if self.link:self.rows('+'.join(sorted(self.peak)))
                        self.learn()
            elif kind=='log':
                self.log.appendPlainText(args[0].replace('Empty','空').replace('readback','回读').replace('OK','完成'))
            elif kind=='done':
                bt,err=args;self.busy=False;self.refresh()
                if not bt and not err:self.bs.setChecked(self.configured)
                self.sync()
                if err:
                    if bt:self.log.appendPlainText('未确认操作，请重新读取。'+err)
                    if self.isVisible():self.notice(err)
                    else:self.tray.showMessage('J20',err)
        flash=[time.monotonic()<self.until[i] or name in self.active for i,name in enumerate(('ML','MR'))]
        if redraw or self.pic.flash!=flash:
            self.pic.flash=flash;self.pic.update()
            self.counter.setText(f'L5   {self.count[0]} 次      /      R5   {self.count[1]} 次')
    def traymap(self):self.restore();self.goto(1)
    def activation(self,reason):
        if reason in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick):self.restore()
    def restore(self):
        if self.isVisible():self.hide()
        self.showNormal();self.raise_();self.activateWindow()
        self.refresh();self.update_status()
    def tuck(self):
        if self.learning:self.learn()
        if QSystemTrayIcon.isSystemTrayAvailable() and self.tray.isVisible():self.hide()
        elif not self.isMinimized():self.showMinimized()
    def changeEvent(self,e):
        super().changeEvent(e)
        if e.type()==QEvent.WindowStateChange and self.isMinimized():QTimer.singleShot(0,self.tuck)
    def closeEvent(self,e):
        e.ignore();self.tuck()
    def shutdown(self):
        self.timer.stop();self.tray.hide();self.e.close()
    def quit(self):
        if self.busy:self.restore();return self.notice('请等待当前操作完成。')
        if self.configured and not self.confirm('退出后将停止键盘输出和背键桥接。Steam 仍会忽略原手柄，重新打开控制台即可恢复。\n确定退出吗？'):return
        QApplication.quit()

def main():
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(logo()))
    zh=QTranslator()
    if zh.load('qtbase_zh_CN',QLibraryInfo.path(QLibraryInfo.TranslationsPath)):app.installTranslator(zh)
    kernel=C.windll.kernel32
    kernel.CreateEventW.restype=C.c_void_p
    event=kernel.CreateEventW(None,False,False,'Local\\J20HubShow4')
    if kernel.GetLastError()==183:
        kernel.SetEvent(C.c_void_p(event));return
    kernel.CreateMutexW.restype=C.c_void_p
    for name in ('Local\\J20MapperOne','Local\\J20PaddleBridge'):
        kernel.CreateMutexW(None,False,name)
        if kernel.GetLastError()==183:
            QMessageBox.information(None,'J20 控制台','请先退出旧版 J20 映射助手和背键桥接，然后重新打开控制台。');return
    w=Hub();app.aboutToQuit.connect(w.shutdown)
    poll=QTimer();poll.timeout.connect(lambda:w.restore() if kernel.WaitForSingleObject(C.c_void_p(event),0)==0 else None);poll.start(350)
    if '--tray' not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        w.show()
        QTimer.singleShot(160,lambda: w.restore() if w.isVisible() and not C.windll.user32.IsWindowVisible(C.c_void_p(int(w.winId()))) else None)
    app.exec()
if __name__=='__main__':main()
