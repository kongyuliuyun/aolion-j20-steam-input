from art import *
import engine as E
import idle
import startup as A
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
        for i,(name,build) in enumerate(zip(['设备概览','按键映射','蓝牙背键','Steam 设置','双柄连接','应用设置'],[self.home,self.mapping,self.hw,self.steam,self.connections,self.preferences])):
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
        add(left,None,self.side,lab('   J20    /    版本 4.4.1',11,'#91aac0'),7)
        for name,fn,idx in [('收至托盘',self.tuck,5),('退出程序',self.quit,4)]:
            b=btn('   '+name,fn,'nav');b.setIcon(glyph(idx));left.addWidget(b)
        self.foot=lab('启动中',12,'#607689')
        add(content,row(self.foot,None,lab('最小化或关闭窗口可收至托盘',12,'#71869a')))
        self.tray=QSystemTrayIcon(self.windowIcon(),self)
        self.menu=QMenu(self);self.menu.setStyleSheet(STYLE)
        self.menu.addAction('打开 J20 控制台',self.restore)
        self.menu.addAction('编辑按键映射',self.traymap)
        self.menu.addAction('检测双柄连接',self.trayduo)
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
            b.setChecked(i==j);b.setIcon(glyph({4:6,5:7}.get(j,j),MINT if i==j else '#a7bbce'))
        self.heading.setText(self.nav[i].text().strip())
        if i==3:self.refresh()
        if i==4:self.connection_tick()
        if i==5:
            self.auto_status()
            self.idle_buttons()
            if self.auto.isChecked() and not self.testing:self.check_auto()
    def home(self,L):
        self.power_reading=False
        self.power_reopen=True
        self.power_due=0.
        self.power_expiry={}
        self.power_fields={}
        strip=card(L,margin=(17,9,13,9))
        line=box(spacing=8)
        for side,title in zip('LR',('左手柄','右手柄')):
            icon=QLabel()
            icon.setFixedSize(36,20)
            value=lab('',13,'#536b80',True)
            value.setMinimumWidth(88)
            self.power_fields[side]=(icon,value)
            self.display_power(side,'待读取')
            add(line,lab(title,14,bold=True),icon,value,None)
        self.power_time=lab('蓝牙电量',12,'#60748b')
        self.power_button=btn('刷新电量',lambda:self.refresh_power(True))
        self.power_button.setToolTip('通过蓝牙分别读取左右手柄。请唤醒两侧，并断开手机上的 KeyLinker。')
        add(line,self.power_time,4,self.power_button)
        strip.addLayout(line)
        hero=card(L,'hero',(20,12,20,12),3);L.setStretch(1,3)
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
    def display_power(self,side,message,bars=0,charging=False):
        icon,label=self.power_fields[side]
        icon.setPixmap(battery_icon(bars,charging))
        label.setText(f'{bars} 格' + (' · 充电中' if charging else '') if bars else message)
        label.setAccessibleName(('左' if side=='L' else '右')+'手柄电量 '+label.text())
        tip='手柄上报四档电量，充电时档位可能变化。' if bars else {
            '未检测到':'请唤醒该侧手柄并断开手机蓝牙连接，然后刷新。',
            '请手动刷新':'自动读取仅匹配已备份的手柄。确认附近没有其他同名手柄后点刷新电量。',
            '多个设备':'发现多个同名手柄，请关闭多余设备后刷新。',
            '蓝牙不可用':'请检查电脑蓝牙是否已开启。2.4G 接收器无法单独提供电量。',
        }.get(message,'通过蓝牙读取。请保持手柄开机。')
        for widget in (label,icon):widget.setToolTip(tip)
        if bars:self.power_expiry[side]=time.monotonic()+300
        else:self.power_expiry.pop(side,None)

    def refresh_power(self,manual):
        if self.busy or self.scanning or self.duo.running:return
        self.power_reopen=False
        self.power_reading=self.scanning=True
        self.power_time.setText('蓝牙读取中')
        for side in 'LR':self.display_power(side,'读取中…')
        self.power_button.setEnabled(False)
        self.power_button.setText('读取中…')
        self.guard.setEnabled(False)
        self.scan_button.setEnabled(False)
        self.idle_buttons()
        def worker():
            from duolink import batteries,Battery
            pending=set('LR')
            def report(side,value):
                pending.discard(side)
                self.e.events.put(('battery',side,value))
            try:asyncio.run(batteries(report,manual))
            except Exception:
                for side in list(pending):report(side,Battery(message='读取失败'))
            finally:self.e.events.put(('battery_done',))
        threading.Thread(target=worker,daemon=True).start()

    def power_tick(self,now):
        running=self.duo.running
        self.power_button.setEnabled(not (self.busy or self.scanning or running))
        self.power_button.setText('读取中…' if self.power_reading else '保活同步' if running else '刷新电量')
        for side,deadline in list(self.power_expiry.items()):
            if now>=deadline:self.display_power(side,'已过期')
        if not self.power_expiry and not self.power_reading:
            self.power_time.setText('等待保活' if running else '蓝牙电量')
        home=self.isVisible() and not self.isMinimized() and self.stack.currentIndex()==0
        if not home:
            self.power_reopen=True
        elif (not self.testing and now>=self.power_due and self.power_button.isEnabled()
              and (self.power_reopen or now-max(self.e.activity)<60)):
            self.refresh_power(False)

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
        self.status=lab('',16,bold=True,wrap=True)
        self.steamSettings=btn('打开 Steam 控制器设置',self.opensteam)
        self.activate=btn('启用 Steam 映射',lambda:self.apply(True),'main')
        self.remove=btn('还原 Steam 设置',lambda:self.apply(False))
        add(c,self.status,lab('Steam 将识别 J20 Paddle Bridge，并忽略原接收器。修改配置时会正常重启正在运行的 Steam。',13,'#546c82',wrap=True),
            row(self.activate,self.remove,None))
        c=card(L)
        add(c,lab('在游戏中分配背键',16,bold=True),
          lab('打开游戏的控制器布局，依次选择「编辑布局 → 按键 → 扩展按键」，为 L5 和 R5 分别添加指令。',13,'#526c83',wrap=True),
          lab('硬件宏只会发送短按。同时按下 LS 与 LB 或 RS 与 RB 也可能触发背键。已按住其中一键时，桥接会保留普通组合。',13,'#526c83',wrap=True),
          row(self.steamSettings,btn('查看本地配置',self.open_config),None))
        add(L,None)
    def preferences(self,L):
        self.idle_records={}
        self.idle_request=False
        c=card(L,margin=(17,14,17,14),spacing=9)
        self.idleLeft=lab('左侧  ·  待读取',14,'#0a7669',True)
        self.idleRight=lab('右侧  ·  待读取',14,'#0a7669',True)
        self.idleTarget=combo(['左右同时','仅左侧','仅右侧'])
        self.idleTarget.setMinimumWidth(124)
        self.idleMinutes=combo([idle.label(n) for n in idle.VALUES])
        self.idleMinutes.setCurrentIndex(-1)
        self.idleMinutes.setPlaceholderText('选择时间')
        self.idleMinutes.setMinimumWidth(156)
        self.idleTarget.currentIndexChanged.connect(self.choose_idle)
        self.idleRead=btn('读取手柄',lambda:self.set_idle(False))
        self.idleWrite=btn('应用并回读',lambda:self.set_idle(True),'main')
        self.idleMinutes.currentIndexChanged.connect(self.idle_buttons)
        self.idleStatus=lab('请先唤醒所选手柄并断开手机应用，再读取当前设置。',13,'#536b80',wrap=True)
        add(c,row(lab('无操作自动关机',16,bold=True),None,self.idleLeft,10,self.idleRight),
            lab('时长保存在手柄内。两侧分别计时，选择相同的时长也可能先后关机。',13,'#536b80',wrap=True),
            row(self.idleTarget,self.idleMinutes,None,self.idleRead,self.idleWrite),self.idleStatus)
        c=card(L,margin=(17,14,17,14),spacing=9)
        self.checking_startup=False
        self.auto=Switch(self.toggle_auto)
        self.auto.setAccessibleName('登录 Windows 时启动')
        self.versionLabel=lab('',13,'#0a7669',True)
        self.autoInfo=lab('',13,'#536b80',wrap=True)
        self.autoHistory=lab('',12,'#536b80',wrap=True)
        self.pathLabel=lab('',12,'#536b80')
        self.pathLabel.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.openFolder=btn('安装目录',lambda:os.startfile(self.app_folder))
        self.checkAuto=btn('检测自启',self.check_auto)
        self.repairAuto=btn('修复自启',self.repair_auto)
        add(c,row(lab('开机自启',16,bold=True),None,lab('登录后收至托盘',13,'#536b80'),self.auto),
            self.autoInfo,self.autoHistory,self.pathLabel,
            row(self.versionLabel,None,self.openFolder,self.checkAuto,self.repairAuto))
        add(L,None)
        self.idle_buttons()
        self.auto_status()

    def selected_sides(self):
        return ('LR','L','R')[self.idleTarget.currentIndex()]

    def idle_buttons(self,*_):
        free=not (self.busy or self.duo.running or self.scanning)
        self.idleRead.setEnabled(free)
        self.idleTarget.setEnabled(not self.idle_request)
        self.idleMinutes.setEnabled(not self.idle_request)
        self.idleWrite.setEnabled(free and self.idleMinutes.currentIndex()>=0 and
            all(side in self.idle_records for side in self.selected_sides()))
        if not free and not self.idle_request and (self.duo.running or self.scanning):
            self.idleStatus.setText('请先在「双柄连接」关闭蓝牙保活。' if self.duo.running else '请等待蓝牙操作完成。')
        elif free and self.idleStatus.text().startswith(('请先在「双柄连接」','请等待蓝牙操作')):
            self.idleStatus.setText('请先读取当前设置。')

    def choose_idle(self,*_):
        for side,field in zip('LR',(self.idleLeft,self.idleRight)):
            value=idle.label(idle.decode(self.idle_records[side][1])) if side in self.idle_records else '待读取'
            field.setText(idle.SIDES[side]+'  ·  '+value)
        sides=self.selected_sides()
        values={idle.decode(self.idle_records[s][1]) for s in sides if s in self.idle_records}
        complete=all(s in self.idle_records for s in sides)
        self.idleMinutes.setCurrentIndex(idle.VALUES.index(values.pop()) if complete and len(values)==1 else -1)
        if not self.idle_request:
            self.idleStatus.setText('上方为上次读取结果。应用前将再核对手柄和原始记录。' if complete else '请先读取所选手柄。')
        self.idle_buttons()

    def set_idle(self,write):
        if self.busy or self.scanning or self.duo.running:return
        sides=self.selected_sides()
        expected=self.idle_records.copy()
        value=None
        if write:
            idx=self.idleMinutes.currentIndex()
            if idx<0 or not all(s in expected for s in sides):return
            value=idle.VALUES[idx]
            before='，'.join(idle.SIDES[s]+' '+idle.label(idle.decode(expected[s][1])) for s in sides)
            msg=before+'。\n将所选手柄设为「'+idle.label(value)+'」？写入前会备份并保留震动设置。'
            if value==0:msg+='\n永不自动关机会增加耗电。'
            if not self.confirm(msg):return
        self.idle_request=True
        for s in sides:self.idle_records.pop(s,None)
        self.idleStatus.setText('正在连接手柄，请保持唤醒…')
        def work():
            result=asyncio.run(idle.run(sides,value,expected,lambda s:self.e.events.put(('idle_progress',s))))
            self.e.events.put(('idle_result',result,write))
        self.job(work,True)

    def auto_status(self):
        target=A.registered()
        self.app_folder=target.parent if target else Path(sys.executable).parent
        self.openFolder.setEnabled(bool(target))
        self.versionLabel.setText('运行 '+A.text(A.VERSION)+'   /   安装 '+A.text(A.version(target) if target else None))
        path=str(target) if target else '未找到有效的 Setup 安装记录'
        self.pathLabel.setToolTip(path)
        self.pathLabel.setText(self.pathLabel.fontMetrics().elidedText(path,Qt.ElideMiddle,550))
        self.autoHistory.setText(A.history_text())
        self.autoHistory.setToolTip(self.autoHistory.text()+'\n只记录登录命令启动的控制台。若 Windows 未启动程序，应用无法记录原因。')
        editable=repair=on=False
        try:
            reg=A.read_value()
            on=bool(target and reg in (A.command(),A.command(legacy=True)))
            if not A.is_installed():
                tip='便携版或安装信息无效。请从资源管理器运行 Setup，再从开始菜单打开安装版。'
            elif reg is not None and not on:
                tip='同名启动项指向其他位置，未覆盖。请检查 Windows 启动项。'
            else:
                reason=A.restriction()
                editable=on or not reason
                repair=not reason
                tip=reason or ('启动项已写入。可点击「检测自启」核对系统记录。' if on else '开启后，登录 Windows 时自动启动安装版。')
        except (OSError,ValueError) as ex:tip=str(ex)
        self.auto.blockSignals(True)
        self.auto.setChecked(on)
        self.auto.blockSignals(False)
        self.auto.setEnabled(editable and not self.checking_startup)
        self.repairAuto.setEnabled(repair and not self.checking_startup)
        self.checkAuto.setEnabled(not self.checking_startup)
        self.autoInfo.setText('正在核对 Windows 启动列表…' if self.checking_startup else tip)

    def toggle_auto(self,on):
        try:A.set_enabled(on)
        except Exception as ex:
            self.auto_status()
            self.notice(str(ex))
            return
        self.check_auto()

    def repair_auto(self):
        if self.confirm('为当前 Windows 用户开启自启，并按安装路径重新写入 J20Hub 启动项？'):
            self.toggle_auto(True)

    def check_auto(self):
        if self.checking_startup:return
        self.checking_startup=True
        self.auto_status()
        def verify():
            try:message=A.diagnose()
            except Exception as ex:message='检测失败 · '+str(ex)
            self.e.events.put(('startup',message))
        threading.Thread(target=verify,daemon=True).start()

    def connections(self,L):
        from duolink import DuoLink
        self.duo=DuoLink(self.e)
        self.since=time.monotonic()
        self.scanning=False
        self.scanned=[]
        self.scan_until=0.
        self.scan_button=btn('扫描蓝牙',self.scan_ble)
        self.scan_button.setToolTip('仅观察蓝牙广播，结果保留 30 秒。蓝牙可见不代表 2.4G 已连接。')
        self.clocks=[]
        self.halves=[]
        c=card(L,margin=(17,14,17,14),spacing=9)
        self.warn=QCheckBox('单侧静置 4 分钟时提醒')
        self.warn.setToolTip('另一侧仍在使用时，发送一次系统托盘提醒。每次启动默认关闭。')
        self.warn.toggled.connect(self.reset_warning)
        self.reset_warning()
        self.resetCheck=btn('重新检测',self.reset_check,'main')
        add(c,row(lab('左右输入检测',16,bold=True),None,self.warn,self.scan_button,self.resetCheck),
            lab('松开按键后，依次按下 LB 和 RB。这里显示接收器收到的输入，静止时无法判断休眠。',13,'#536b80',wrap=True))
        for name,tip in [('左手柄   ·   LB','回连可试短按截图键'),('右手柄   ·   RB','回连可试短按 HOME')]:
            indicator=lab('○  等待接收器',15,'#0a7669',True)
            indicator.setMinimumWidth(126)
            recent=lab('',13,'#556f85')
            self.clocks.append(recent)
            self.halves.append(indicator)
            label=lab(name,14,bold=True)
            label.setFixedWidth(126)
            radio=lab('',12,'#536b80')
            self.scanned.append(radio)
            add(c,row(label,indicator,recent,None,radio,lab(tip,13,'#536b80')))
        c=card(L,margin=(17,14,17,14),spacing=8)
        self.guard=Switch(self.toggle_guard)
        self.guard.setAccessibleName('双侧蓝牙保活')
        self.guardInfo=lab(self.duo.status,13,'#0a7669',True,wrap=True)
        add(c,row(lab('双侧蓝牙保活',16,bold=True),lab('仅本次运行  ·  实验功能',12,'#94610b'),None,self.guard),
            lab('任一侧有输入时，尝试每 15 秒读取两侧设备信息。两侧均无新输入 60 秒后断开蓝牙。',13,'#536b80',wrap=True),
            lab('可能增加耗电并占用蓝牙。无法唤醒已休眠的手柄，能否延缓休眠取决于固件。',13,'#536b80',wrap=True),self.guardInfo)
        c=card(L,margin=(17,14,17,14),spacing=8)
        self.hidInfo=lab('等待接收器数据',13,'#536b80',wrap=True)
        self.recover=btn('重连接收器输入',self.reconnect)
        add(c,row(lab('接收器恢复',16,bold=True),None,self.recover),self.hidInfo,
            lab('只重新打开电脑端的输入通道，保留无线配对。若仅一侧无输入，请先唤醒该侧再检测。',13,'#536b80',wrap=True))
        add(L,None)
        self.pulse=QTimer(self)
        self.pulse.timeout.connect(self.connection_tick)
        self.pulse.start(300)
    def scan_ble(self):
        if self.busy or self.duo.running or self.scanning:return
        self.scanning=True
        self.scan_until=0.
        self.connection_tick()
        def worker():
            from duolink import observe
            try:result=asyncio.run(observe())
            except Exception:result=['蓝牙扫描失败']*2
            self.e.events.put(('radio',result))
        threading.Thread(target=worker,daemon=True).start()
    def reset_warning(self,*args):
        self.warning_start=time.monotonic()
        self.warned=[False,False]
    def check_warning(self,now,activity):
        if not self.warn.isChecked() or not self.link:return
        # Avoid an immediate reminder when both halves resume after a break.
        if now-max(activity)>60:
            self.reset_warning()
            return
        for i,stamp in enumerate(activity):
            if now-max(stamp,self.warning_start)<240:
                self.warned[i]=False
            elif not self.warned[i] and now-activity[1-i]<15:
                self.warned[i]=True
                self.tray.showMessage('J20  ·  '+ '左右'[i]+'侧已静置 4 分钟',
                    '如需继续使用，可轻推该侧摇杆。若已休眠，请短按'+('左侧截图键','右侧 HOME')[i]+'。')
    def reset_check(self):
        self.since=time.monotonic()
        self.connection_tick()
    def reconnect(self):
        self.recover.setEnabled(False)
        self.hidInfo.setText('正在重新打开输入通道…')
        self.reset_check()
        self.e.reopen.set()
        QTimer.singleShot(1200,lambda:self.recover.setEnabled(True))
    def toggle_guard(self,on):
        if on:
            if self.busy or self.scanning:
                self.guard.setChecked(False)
                return
            self.scan_until=0.
            self.duo.start()
        else:
            self.duo.stop()
        self.connection_tick()
    def connection_tick(self):
        now=time.monotonic()
        activity=self.e.activity
        self.check_warning(now,activity)
        for i,stamp in enumerate(activity):
            valid=self.link and stamp>self.since
            self.halves[i].setText('●  已收到输入' if valid else '○  等待输入' if self.link else '○  等待接收器')
            dt=max(0,int(now-stamp))
            self.clocks[i].setText(('刚刚' if dt<2 else f'{dt} 秒前' if dt<60 else f'{dt//60} 分钟前') if valid else '')
        running=self.duo.running
        if self.guard.isChecked() and not running:
            self.guard.blockSignals(True)
            self.guard.setChecked(False)
            self.guard.blockSignals(False)
        self.scan_button.setEnabled(not self.busy and not running and not self.scanning)
        self.scan_button.setText('扫描中…' if self.scanning and not self.power_reading else '扫描蓝牙')
        if now>=self.scan_until:
            for radio in self.scanned:radio.clear()
        self.guard.setEnabled(not self.scanning and not self.busy and (self.guard.isChecked() or not running))
        self.guardInfo.setText(self.duo.status)
        if hasattr(self,"idleWrite"):self.idle_buttons()
        self.power_tick(now)
    def trayduo(self):
        self.restore()
        self.goto(4)
        self.reset_check()


    def open_config(self):
        E.ROOT.mkdir(exist_ok=True,parents=True)
        os.startfile(E.ROOT)
    def opensteam(self):
        try:os.startfile('steam://open/settings/controller')
        except Exception as e:self.notice(str(e))
    def notice(self,text):QMessageBox.information(self,'J20 控制台',text)
    def confirm(self,text):return QMessageBox.question(self,'J20 控制台',text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def bluetooth(self,op):
        if self.scanning:return self.notice('请等待电量读取完成。' if self.power_reading else '请等待蓝牙扫描结束。')
        if self.duo.running:return self.notice('请在「双柄连接」关闭蓝牙保活，等待断开后再操作。')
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
        self.busy=True;self.sync();self.connection_tick()
        def worker():
            try:func();err=''
            except Exception as e:err=str(e) or type(e).__name__
            self.e.events.put(('done',bt,err))
        threading.Thread(target=worker,daemon=True).start()
    def refresh(self):
        try:
            steam=S.locate()
            self.steamSettings.setEnabled(bool(steam))
            m,b=S.fields(S.config_path(steam).read_bytes())
            self.status.setToolTip('')
            self.configured=bool(b and b'79/181c' in b[1].lower() and b'J20 Paddle Bridge' in m[1])
            self.status.setText('Steam 映射已启用' if self.configured else 'Steam 映射未启用')
            self.activate.setEnabled(not self.configured)
            self.remove.setEnabled(b'J20 Paddle Bridge' in m[1])
        except Exception as e:
            self.configured=False
            self.activate.setEnabled(False)
            self.remove.setEnabled(False)
            self.status.setText(str(e) if isinstance(e,RuntimeError) else '无法读取 Steam 配置，请检查文件和权限。')
            self.status.setToolTip(str(e))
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
        bridge='等待输入' if self.pad and not self.link else '已连接' if self.pad else '等待连接' if self.bs.isChecked() else '未开启'
        self.side.setText('  ●  接收器有数据' if self.link else '  ○  等待接收器')
        self.badge.setText('  ●   2.4G 接收器在线  ' if self.link else '  等待接收器数据  ')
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
                if kind=='hid':
                    self.link=args[0]
                    self.hidInfo.setText('正在接收 2.4G 数据。断流时自动释放按键，持续中断 3 秒后重试。' if self.link else args[1][:42] or '等待接收器数据')
                    if not self.link:self.reset_warning();self.reset_check()
                    elif not self.active:self.recent.setText('按下手柄按键，在此查看输入')
                else:self.pad=args[0]
                self.update_status()
                if args[1]:self.recent.setText(args[1][:54])
                elif kind=='pad' and self.pad:self.recent.setText('按下手柄按键，在此查看输入')
            elif kind=='startup':
                self.checking_startup=False
                self.auto_status()
                self.autoInfo.setText(args[0])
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
            elif kind=='battery':
                side,value=args
                self.display_power(side,value.message,value.bars,value.charging)
                if value.bars:
                    self.power_time.setText(time.strftime('%H:%M 更新'))
                    self.power_due=time.monotonic()+300
            elif kind=='battery_done':
                self.power_reading=self.scanning=False
                self.power_due=time.monotonic()+(300 if self.power_expiry else 60)
                self.connection_tick()
            elif kind=='radio':
                self.scanning=False
                self.scan_until=time.monotonic()+30.
                for label,result in zip(self.scanned,args[0]):label.setText(result)
                self.connection_tick()
            elif kind=='log':
                self.log.appendPlainText(args[0].replace('Empty','空').replace('readback','回读').replace('OK','完成'))
            elif kind=='idle_progress':
                self.idleStatus.setText(args[0])
            elif kind=='idle_result':
                result,written=args
                self.idle_records.update(result)
                self.choose_idle()
                self.idleStatus.setText('已核对所选手柄，震动参数保持不变。' if written else '已读取。请选择时间，再点击「应用并回读」。')
            elif kind=='done':
                bt,err=args;self.busy=False;self.refresh()
                if self.idle_request:
                    self.idle_request=False
                    if err:
                        self.choose_idle()
                        self.idleStatus.setText(err[:72])
                    self.idle_buttons()
                    bt=False
                elif not bt and not err:self.bs.setChecked(self.configured)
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
        if self.stack.currentIndex()==5:self.auto_status()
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
        self.timer.stop();self.pulse.stop();self.duo.stop();self.tray.hide();self.e.close()
        if self.duo.running:self.duo.thread.join(6)
    def quit(self):
        if self.power_reading:return self.notice('请等待电量读取完成。')
        if self.busy:self.restore();return self.notice('请等待当前操作完成。')
        if self.configured and not self.confirm('退出后将停止键盘输出和背键桥接。Steam 仍会忽略原手柄，重新打开控制台即可恢复。\n确定退出吗？'):return
        QApplication.quit()

def main(report=lambda result:None):
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(logo()))
    zh=QTranslator()
    if zh.load('qtbase_zh_CN',QLibraryInfo.path(QLibraryInfo.TranslationsPath)):app.installTranslator(zh)
    kernel=C.windll.kernel32
    kernel.CreateEventW.restype=C.c_void_p
    event=kernel.CreateEventW(None,False,False,'Local\\J20HubShow4')
    if kernel.GetLastError()==183:
        if '--autostart' in sys.argv:report('控制台已在运行，跳过重复启动')
        elif '--tray' not in sys.argv:kernel.SetEvent(C.c_void_p(event))
        return
    kernel.CreateMutexW.restype=C.c_void_p
    for name in ('Local\\J20MapperOne','Local\\J20PaddleBridge'):
        kernel.CreateMutexW(None,False,name)
        if kernel.GetLastError()==183:
            report('旧版映射助手或背键桥接占用')
            QMessageBox.information(None,'J20 控制台','请先退出旧版 J20 映射助手和背键桥接，然后重新打开控制台。');return
    w=Hub();app.aboutToQuit.connect(w.shutdown)
    poll=QTimer();poll.timeout.connect(lambda:w.restore() if kernel.WaitForSingleObject(C.c_void_p(event),0)==0 else None);poll.start(350)
    if '--tray' not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        w.show()
        QTimer.singleShot(160,lambda: w.restore() if w.isVisible() and not C.windll.user32.IsWindowVisible(C.c_void_p(int(w.winId()))) else None)
    QTimer.singleShot(0,lambda:report('ok'))
    app.exec()
if __name__=='__main__':main()
