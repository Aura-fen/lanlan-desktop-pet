"""Dashed emblem -> continuous particle correspondence -> companion, with no flight."""
import math
from pathlib import Path
import random
import sys
import time
from PySide6.QtCore import QPointF,QRectF,QTimer,Qt
from PySide6.QtGui import QColor,QPainter,QPainterPath,QPen,QPixmap,QRadialGradient,QRegion
from PySide6.QtWidgets import QApplication,QWidget

def smooth(value):
    value=max(0.,min(1.,value))
    return value*value*value*(value*(value*6-15)+10)

def asset(name):return Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'assets'/name

def opaque_samples(pixmap,rows=44):
    image=pixmap.toImage();step=max(1,image.height()//rows);points=[]
    for y in range(step//2,image.height(),step):
        for x in range(step//2,image.width(),step):
            c=image.pixelColor(x,y)
            if c.alpha()>100:points.append((x/image.width()-.5,y/image.height()-.5,c))
    return sorted(points,key=lambda p:math.atan2(p[1],p[0]))

class ConstructionScene:
    DURATION=7.8
    def __init__(self,idle):
        self.sigil=QPixmap(str(asset('cyber_icon.png')))
        self.dashed=QPixmap(str(asset('sigil_wire_dashed.png')))
        self.glow=QPixmap(str(asset('sigil_wire_glow.png')))
        full=QPixmap(str(asset('boot_full.png')))
        if any(p.isNull() for p in (self.sigil,self.dashed,self.glow,full)):raise RuntimeError('构筑开场素材缺失')
        bounds=QRegion(full.mask()).boundingRect();full=full.copy(bounds)
        self.hero=QPixmap(960,1040);self.hero.fill(Qt.GlobalColor.transparent)
        p=QPainter(self.hero);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        height=1018.;width=height*full.width()/full.height()
        p.drawPixmap(QRectF((960-width)/2,11,width,height),full,QRectF(full.rect()));p.end()
        self.idle=idle;source=opaque_samples(self.sigil);target=opaque_samples(self.hero)
        rng=random.Random(413);self.particles=[]
        for i,(tx,ty,color) in enumerate(target):
            sx,sy,_=source[min(len(source)-1,int(i*len(source)/len(target)))]
            delay=.13+(ty+.5)*.30+rng.random()*.24
            self.particles.append((sx,sy,tx,ty,color,delay,rng.random()*math.tau,1+rng.random()*1.1))
        self.cache_key=None;self.cache={}

    def prepare(self,height,dpr):
        key=(round(height),round(dpr,2))
        if self.cache_key==key:return
        self.cache_key=key;self.cache={}
        for name,pixmap in [('sigil',self.sigil),('dashed',self.dashed),('glow',self.glow),('hero',self.hero),('idle',self.idle)]:
            h=height*(.64 if name in ('sigil','dashed','glow') else .74)
            w=h*pixmap.width()/pixmap.height()
            frame=pixmap.scaled(round(w*dpr),round(h*dpr),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
            frame.setDevicePixelRatio(dpr);self.cache[name]=frame

    @staticmethod
    def image(p,frame,rect,opacity=1):
        if opacity<=0:return
        p.save();p.setOpacity(opacity)
        p.drawPixmap(rect,frame,QRectF(frame.rect()));p.restore()

    @staticmethod
    def mask(frame,progress,reverse=False):
        if progress<=0 and not reverse:
            blank=QPixmap(frame.size());blank.setDevicePixelRatio(frame.devicePixelRatioF());blank.fill(Qt.GlobalColor.transparent);return blank
        if progress>=1 and not reverse:return frame
        result=frame.copy();w=frame.width()/frame.devicePixelRatioF();h=frame.height()/frame.devicePixelRatioF()
        radius=max(1,progress*h*1.25)
        gradient=QRadialGradient(w*.5,h*.39,radius)
        if reverse:
            gradient.setColorAt(0,QColor(0,0,0,0));gradient.setColorAt(.72,QColor(0,0,0,0));gradient.setColorAt(1,QColor(0,0,0,255))
        else:
            gradient.setColorAt(0,QColor(0,0,0,255));gradient.setColorAt(.66,QColor(0,0,0,255));gradient.setColorAt(1,QColor(0,0,0,0))
        painter=QPainter(result);painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        painter.fillRect(QRectF(0,0,w,h),gradient);painter.end();return result

    def geometry(self,width,height,target,t):
        q=smooth((t-5.2)/2.6);big_h=height*.74
        h=math.exp(math.log(big_h)*(1-q)+math.log(target.height())*q)
        cx=width/2*(1-q)+target.center().x()*q;cy=height/2*(1-q)+target.center().y()*q
        w=h*960/1040
        return QRectF(cx-w/2,cy-h/2,w,h)

    def paint(self,p,width,height,target,t):
        dpr=p.device().devicePixelRatioF();self.prepare(height,dpr)
        p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        x,y=width/2,height/2;icon_h=height*.64
        mark=self.cache['sigil'];icon_w=mark.width()/dpr
        icon_rect=QRectF(x-icon_w/2,y-icon_h/2,icon_w,icon_h)
        hero_rect=self.geometry(width,height,target,t)
        halo_alpha=.13*smooth(t/.6)*(1-smooth((t-4.65)/.6))
        if halo_alpha>0:
            halo=QRadialGradient(x,y,height*.49);halo.setColorAt(0,QColor(71,32,119,round(255*halo_alpha)));halo.setColorAt(1,QColor(71,32,119,0))
            p.fillRect(QRectF(0,0,width,height),halo)
        line_progress=smooth(t/1.95)
        if t<2.75:
            p.save();path=QPainterPath();path.moveTo(x,y)
            r=height*.7;path.lineTo(x,y-r);path.arcTo(QRectF(x-r,y-r,2*r,2*r),90,-max(.01,360*line_progress));path.closeSubpath();p.setClipPath(path)
            self.image(p,self.cache['glow'],icon_rect,.52*(1-smooth((t-2.05)/.7)))
            self.image(p,self.cache['dashed'],icon_rect,smooth(t/.35)*(1-smooth((t-1.95)/.8)));p.restore()
        self.image(p,mark,icon_rect,smooth((t-1.35)/.85)*(1-smooth((t-2.25)/1.5)))
        reveal=smooth((t-2.15)/2.4)
        hero=self.mask(self.cache['hero'],reveal)
        idle_blend=smooth((t-6.8)/1.)
        self.image(p,hero,hero_rect,smooth((t-2.15)/1.45)*(1-idle_blend))
        self.image(p,self.cache['idle'],hero_rect,idle_blend)
        if 2.1<t<5.1:
            p.save();p.setPen(Qt.PenStyle.NoPen)
            hero_h=height*.74;hero_w=hero_h*960/1040
            for sx,sy,tx,ty,color,delay,phase,size in self.particles:
                raw=(t-2.05-delay)/2.25
                if not 0<raw<1:continue
                q=smooth(raw);curve=math.sin(math.pi*q)*height*.045
                px=x+sx*icon_w*(1-q)+tx*hero_w*q+curve*math.cos(phase)
                py=y+sy*icon_h*(1-q)+ty*hero_h*q-curve*.65
                alpha=smooth(raw/.12)*(1-smooth((raw-.72)/.28))*.85
                mix=smooth((raw-.25)/.7)
                c=QColor(round(194*(1-mix)+color.red()*mix),round(175*(1-mix)+color.green()*mix),round(255*(1-mix)+color.blue()*mix),round(alpha*255))
                p.setBrush(c);r=size*height/900*(1-.35*q);p.drawEllipse(QPointF(px,py),r,r)
            p.restore()

class ConstructionOpening(QWidget):
    DURATION=ConstructionScene.DURATION
    def __init__(self,pet):
        super().__init__();self.pet=pet;self.done=False
        self.setWindowFlags(Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground);self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(pet.screen().geometry())
        pet.state='idle';pet.frame_index=0;pet.render()
        self.scene=ConstructionScene(pet.display_pixmap.copy())
        pet.opening_active=True;pet.timer.stop();pet.hide();pet.bubble.hide();pet.cloud_widget.hide()
        self.started=time.monotonic();self.timer=QTimer(self);self.timer.setTimerType(Qt.TimerType.PreciseTimer);self.timer.setInterval(16);self.timer.timeout.connect(self.advance);self.timer.start()
    def advance(self):
        if time.monotonic()-self.started>=self.DURATION:self.finish()
        else:self.update()
    def finish(self):
        if self.done:return
        self.done=True;self.timer.stop();pet=self.pet;pet.opening_active=False;pet.state='idle';pet.frame_index=0;pet.render();pet.show();pet.timer.start()
        self.hide();pet.reset_micro_schedule();QTimer.singleShot(450,pet.startup_greeting);self.deleteLater()
    def paintEvent(self,event):
        target=QRectF(self.pet.geometry());target.translate(-self.x(),-self.y())
        p=QPainter(self);p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source);p.fillRect(self.rect(),Qt.GlobalColor.transparent);p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        self.scene.paint(p,self.width(),self.height(),target,time.monotonic()-self.started);p.end()
