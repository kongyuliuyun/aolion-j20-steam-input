from PySide6.QtCore import *
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer
import math
MINT='#52e6c0'
def glyph(i,color='#adbbd1'):
    paths=['<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h1m4 0h1m4 0h1M6 12h1m4 0h1m4 0h1M9 15h6"/>',
    '<path d="M5 6l14 11-7 5V2l7 5L5 18"/>',
    '<path d="M3 6h4m4 0h10M3 18h10m4 0h4M3 12h11m4 0h3"/><circle cx="9" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="15" cy="18" r="2"/>',
    '<path d="M12 2v10m5-7a9 9 0 1 1-10 0"/>',
    '<path d="M5 4v13h13m-6-6 6 6-6 6"/>',
    '<path d="M3 15Q4 6 7 6h10q3 0 4 9c1 6-3 4-6 1H9c-3 3-7 5-6-1ZM6 11h4m-2-2v4m7-1h.1m2-2h.1"/>',
    '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2M9 2h6"/>']
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{paths[i]}</svg>'
    pix=QPixmap(48,48);pix.fill(Qt.transparent)
    p=QPainter(pix);QSvgRenderer(svg.encode()).render(p);p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)
def logo():
    pix=QPixmap(256,256);pix.fill(Qt.transparent)
    p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen);p.setBrush(QColor('#102039'));p.drawRoundedRect(0,0,256,256,60,60)
    p.scale(256/24,256/24)
    p.setBrush(QColor(MINT));path=QPainterPath(QPointF(2.3,15))
    path.cubicTo(3,9,4,6,7,6);path.lineTo(17,6);path.cubicTo(20,6,21,9,21.7,15)
    path.cubicTo(22.6,21,19,20,15,16);path.lineTo(9,16);path.cubicTo(5,20,1.4,21,2.3,15)
    p.drawPath(path);p.setPen(QPen(QColor('#102039'),1.6,Qt.SolidLine,Qt.RoundCap))
    for x,y,u,v in [(6,11,10,11),(8,9,8,13),(15,12,15.15,12),(17,10,17.15,10)]:p.drawLine(QLineF(x,y,u,v))
    p.end();return pix
def battery_icon(bars,charging):
    pix=QPixmap(72,40)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2,2)
    color=QColor('#8497aa' if not bars else '#bd462c' if bars==1 and not charging else '#098674')
    p.setPen(QPen(color,1.4))
    p.drawRoundedRect(QRectF(1,2.5,30,15),3,3)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(32.5,7,2.5,6),1,1)
    for index in range(4):
        p.setBrush(color if index<bars else QColor('#e5edf2'))
        p.drawRoundedRect(QRectF(4+6.4*index,5.5,4.8,9),1,1)
    p.end()
    pix.setDevicePixelRatio(2)
    return pix


class Rear(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(500,152)
        self.flash=[False,False]
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        p.translate(w/2,h/2)
        z=min(w/650,h/190,1.48)
        p.scale(z,z)
        p.setPen(Qt.NoPen)
        glow=QRadialGradient(0,0,205);glow.setColorAt(0,QColor('#30566a'));glow.setColorAt(1,QColor(40,85,100,0))
        p.setBrush(glow);p.drawEllipse(QPointF(0,0),205,205)
        for x in range(-380,381,16):
            for y in range(-120,121,16):
                p.setBrush(QColor(184,214,228,29));p.drawEllipse(QPointF(x,y),.85,.85)
        def rr(x,y,w,h,r,col,border=None):
            p.setPen(QPen(QColor(border),1) if border else Qt.NoPen)
            p.setBrush(QColor(col) if isinstance(col,str) else col)
            p.drawRoundedRect(QRectF(x,y,w,h),r,r)
        def grad(c1,c2):
            g=QLinearGradient(0,-72,0,78);g.setColorAt(0,QColor(c1));g.setColorAt(1,QColor(c2));return g
        for sign in [1,-1]:
            p.save();p.scale(sign,1)
            rr(61,-82,59,30,12,'#0b1725','#60758c');rr(69,-78,43,8,4,'#34475d')
            p.restore()
        body=QPainterPath(QPointF(-62,-65))
        body.cubicTo(-28,-60,28,-60,62,-65)
        body.cubicTo(98,-76,127,-71,136,-41)
        body.cubicTo(149,-5,168,74,141,82)
        body.cubicTo(119,92,95,48,78,30)
        body.cubicTo(65,15,-65,15,-78,30)
        body.cubicTo(-95,48,-119,92,-141,82)
        body.cubicTo(-168,74,-149,-5,-136,-41)
        body.cubicTo(-127,-71,-98,-76,-62,-65)
        p.setBrush(grad('#55687d','#162338'));p.setPen(QPen(QColor('#8196a8'),1.4));p.drawPath(body)
        rr(-54,-51,108,53,9,grad('#1c3045','#465b6f'),'#132133')
        rr(-49,-46,98,44,7,'#27394f','#455970')
        p.setFont(QFont('Segoe UI',12,QFont.Bold));p.setPen(QColor('#8297ad'));p.drawText(QRectF(-45,-46,90,44),Qt.AlignCenter,'J20')
        for i in (0,1):
            sign=i*2-1;lit=self.flash[i]
            p.save();p.scale(sign,1)
            path=QPainterPath(QPointF(105,-54))
            path.cubicTo(131,-58,135,-17,143,24);path.cubicTo(154,97,125,85,100,48)
            path.cubicTo(75,15,120,-7,105,-54)
            p.setBrush(grad('#2e435b','#0b1728'));p.setPen(QPen(QColor('#132033'),1));p.drawPath(path)
            for j in range(8):
                for k in range(3):
                    p.setPen(Qt.NoPen);p.setBrush(QColor('#42556c'));p.drawEllipse(QPointF(113+k*6+j*1.6,9+j*6),1.05,1.05)
            p.save();p.translate(82,-13);p.rotate(17)
            rr(-15,-32,30,64,11,'#101e30','#658397')
            rr(-11,-28,22,56,8,MINT if lit else '#147e76',MINT)
            for j in range(-1,2):rr(-6,j*5+10,12,1.5,.7,'#103d48' if lit else '#49bcb0')
            p.restore()
            p.setPen(QPen(QColor(MINT),1.5));p.drawPolyline([QPointF(83,-14),QPointF(147,-14),QPointF(166,-33),QPointF(191,-33)])
            p.setBrush(QColor(MINT));p.drawEllipse(QPointF(83,-14),3,3)
            p.restore()
            x=sign*228
            rr(x-32,-51,64,36,9,MINT if lit else '#193c49',MINT)
            p.setPen(QColor('#102039' if lit else MINT));p.setFont(QFont('Segoe UI',13,QFont.Bold))
            p.drawText(QRectF(x-32,-51,64,36),Qt.AlignCenter,['L5','R5'][i])
            p.setPen(QColor('#d0ddeb'));p.setFont(QFont('Microsoft YaHei UI',10))
            p.drawText(QRectF(x-52,-8,104,31),Qt.AlignCenter,['左背键  ML','右背键  MR'][i])
        p.end()
