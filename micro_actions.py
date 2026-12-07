"""Quiet secondary animation: an independent scheduler and localized sprite layers."""
import math
import random
from PySide6.QtCore import QPointF,QRectF,Qt
from PySide6.QtGui import QColor,QPainter,QPixmap,QPolygonF,QTransform,QRadialGradient,QFont

def ease(x):
    x=max(0.,min(1.,x));return x*x*x*(x*(x*6-15)+10)

class MicroDirector:
    DURATIONS={'curious':4.2,'tail':5.5,'cuddle':4.8,'settle':3.8,'reading':4.4,'hum':5.,'listen':3.6,'acknowledge':3.4}
    def __init__(self,now,minutes=3,rng=None):
        self.rng=rng or random.Random();self.minutes=max(2,minutes);self.active=None;self.last_kind=''
        self.next_blink=now+self.rng.uniform(20,45);self.blink_start=-1e9
        self.next_gesture=now+self.gap();self.event_ready=now;self.last_state=None;self.blocked=False;self.last_poll=now
    def gap(self):return self.rng.uniform(.95,1.6)*self.minutes*60
    def configure(self,minutes,now):
        self.minutes=max(2,minutes);self.next_gesture=now+self.gap()
    def blink(self,now):
        t=now-self.blink_start
        if not 0<=t<.32:return 0.
        return ease(t/.09) if t<.09 else 1. if t<.14 else 1-ease((t-.14)/.18)
    def animating(self,now):return self.active is not None or 0<=now-self.blink_start<.32
    def request(self,kind,now,state,enabled=True,blocked=False,focused=False):
        if kind not in self.DURATIONS or not enabled or blocked or focused or state not in ('idle','working','sit','music') or self.active or now<self.event_ready:return False
        self.begin(kind,now,state);return True
    def begin(self,kind,now,state):
        self.active={'kind':kind,'start':now,'end':now+self.DURATIONS[kind],'state':state,'direction':self.rng.choice((-1,1))}
        self.last_kind=kind;self.event_ready=now+max(180,self.minutes*60);self.next_gesture=self.active['end']+self.gap()
    def poll(self,now,state,enabled=True,blocked=False,focused=False,busy=False,gaze=False):
        resumed=now-self.last_poll>10;self.last_poll=now
        if resumed:
            self.active=None;self.blink_start=-1e9;self.next_blink=now+self.rng.uniform(20,45);self.next_gesture=now+self.gap();return
        blocked=blocked or not enabled or state not in ('idle','working','sit','music')
        if blocked:
            self.active=None;self.blink_start=-1e9;self.next_blink=now+self.rng.uniform(20,45);self.next_gesture=now+self.gap();self.blocked=True;self.last_state=state;return
        self.blocked=False
        if self.active and (state!=self.active['state'] or now>=self.active['end'] or focused):self.active=None
        if now>=self.next_blink:
            if gaze:self.next_blink=now+1
            else:
                self.blink_start=now;self.next_blink=now+self.rng.uniform(28,55) if focused else now+self.rng.uniform(20,45)
        if focused or busy:
            self.next_gesture=now+self.gap();return
        if self.active or now<self.next_gesture or now<self.event_ready:return
        if self.rng.random()<.18:self.next_gesture=now+self.gap();return
        options=('reading','curious','cuddle') if state=='working' else ('hum','tail','cuddle','curious') if state=='music' else ('tail','cuddle','settle','curious')
        options=[k for k in options if k!=self.last_kind]
        self.begin(self.rng.choice(options),now,state)

class SecondaryPainter:
    def __init__(self):self.templates={};self.eye_layers={}
    def closed_template(self,pet,frame,state):
        key=(frame.width(),frame.height(),frame.devicePixelRatioF(),state)
        if key in self.templates:return self.templates[key]
        dpr=frame.devicePixelRatioF();scale=frame.width()/dpr/192
        if state in ('sit','music'):
            sheet=pet.reclining_sheet;half=sheet.width()//2;rest=sheet.copy(half,0,half,sheet.height())
            rest=rest.scaled(round(192*scale*dpr),round(150*scale*dpr),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation);rest.setDevicePixelRatio(dpr)
            result=QPixmap(frame.size());result.setDevicePixelRatio(dpr);result.fill(Qt.GlobalColor.transparent)
            p=QPainter(result);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(7.34*scale,-4.3*scale);p.scale(.88,1)
            p.drawPixmap(QPointF((192*scale-rest.width()/dpr)/2,208*scale-rest.height()/dpr-3*scale),rest);p.end()
        else:
            source=pet.frames['working' if state=='working' else 'idle'][3]
            result=source.scaled(frame.size(),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation);result.setDevicePixelRatio(dpr)
        self.templates[key]=result;return result
    def eyes(self,pet,frame,state,strength,now):
        if strength<=.001:return frame
        dpr=frame.devicePixelRatioF();scale=frame.width()/dpr/192
        key=(frame.width(),frame.height(),dpr,state)
        if key not in self.eye_layers:
            closed=self.closed_template(pet,frame,state)
            layer=QPixmap(frame.size());layer.setDevicePixelRatio(dpr);layer.fill(Qt.GlobalColor.transparent)
            p=QPainter(layer)
            spots=((61,157,11.2,9.4),(83,149,11.2,9.4)) if state in ('sit','music') else ((80,86,15,12),(110,85,15,12))
            for cx,cy,rx,ry in spots:
                patch=QPixmap(round(rx*2*scale*dpr),round(ry*2*scale*dpr));patch.setDevicePixelRatio(dpr);patch.fill(Qt.GlobalColor.transparent)
                q=QPainter(patch);q.drawPixmap(QRectF(0,0,rx*2*scale,ry*2*scale),closed,QRectF((cx-rx)*scale*dpr,(cy-ry)*scale*dpr,rx*2*scale*dpr,ry*2*scale*dpr))
                q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                q.translate(rx*scale,ry*scale);q.scale(rx*scale,ry*scale)
                mask=QRadialGradient(0,0,1);mask.setColorAt(0,QColor(0,0,0,255));mask.setColorAt(.82,QColor(0,0,0,255));mask.setColorAt(1,QColor(0,0,0,0));q.fillRect(QRectF(-1,-1,2,2),mask);q.end()
                p.drawPixmap(QPointF((cx-rx)*scale,(cy-ry)*scale),patch)
            p.end();self.eye_layers[key]=layer
        result=frame.copy();p=QPainter(result);p.setOpacity(strength)
        if state in ('sit','music'):p.translate(0,math.sin(now*math.tau/5.5)*.35*scale)
        p.drawPixmap(0,0,self.eye_layers[key]);p.end();return result
    @staticmethod
    def warp(x,y,kind,amount,direction,lying):
        head=(1-ease((y-(162 if lying else 105))/(26 if lying else 24)))
        if lying:head*=1-ease((x-110)/30)
        angle=(.9 if lying else 1.5)*direction if kind=='curious' else (-.8 if kind in ('reading','listen') else 0)
        theta=math.radians(angle)*amount*head;px,py=((77,171) if lying else (96,118))
        dx,dy=x-px,y-py
        ox=px+dx*math.cos(theta)-dy*math.sin(theta);oy=py+dx*math.sin(theta)+dy*math.cos(theta)
        if kind in ('tail','hum','settle'):
            tail=ease((x-(124 if lying else 110))/(36 if lying else 35))*ease((y-(112 if lying else 145))/25)
            oy+=amount*1.15*direction*tail;ox+=amount*.28*tail
        if kind in ('cuddle','acknowledge'):
            cx,cy=((80,187) if lying else (96,129));weight=math.exp(-((x-cx)/25)**2-((y-cy)/17)**2)
            oy-=.8*amount*weight;ox+=(cx-x)*.012*amount*weight
        if kind=='settle':oy+=.4*amount*math.exp(-((y-180)/28)**2)
        return ox,oy
    def mesh(self,frame,state,action,now):
        progress=max(0,min(1,(now-action['start'])/(action['end']-action['start'])))
        amount=math.sin(math.pi*ease(progress))**2
        if action['kind'] in ('tail','hum'):amount*=math.sin(progress*math.tau)
        if abs(amount)<.0001:return frame
        dpr=frame.devicePixelRatioF();scale=frame.width()/dpr/192;lying=state in ('sit','music')
        result=QPixmap(frame.size());result.setDevicePixelRatio(dpr);result.fill(Qt.GlobalColor.transparent)
        p=QPainter(result);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for y in range(0,208,8):
            for x in range(0,192,16):
                corners=((x,y),(x+16,y),(x+16,y+8),(x,y+8))
                source=QPolygonF([QPointF(px*scale,py*scale) for px,py in corners])
                destination=QPolygonF([QPointF(wx*scale,wy*scale) for wx,wy in [self.warp(px,py,action['kind'],amount,action['direction'],lying) for px,py in corners]])
                transform=QTransform.quadToQuad(source,destination);p.setTransform(transform)
                p.drawPixmap(QRectF(x*scale,y*scale,16*scale+.025,8*scale+.025),frame,QRectF(x*scale*dpr,y*scale*dpr,(16*scale+.025)*dpr,(8*scale+.025)*dpr))
        p.end();return result
    def apply(self,pet,frame,state,director,now):
        if not getattr(pet,'gaze_active',False):frame=self.eyes(pet,frame,state,director.blink(now),now)
        if director.active and director.active['state']==state:frame=self.mesh(frame,state,director.active,now)
        return frame
