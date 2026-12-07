"""Original quiet vignettes drawn with Lanlan's existing cloud and sprite sheet."""
import math
import random
from dataclasses import dataclass

SCENES = {
    'hide': ('小云躲猫猫', 4.4),
    'hug': ('抱住小云', 4.8),
    'bubble': ('小云吹泡泡', 4.6),
    'wings': ('抖抖小翅膀', 3.2),
    'heart': ('悄悄比颗心', 3.4),
}
ELIGIBLE_STATES = frozenset(('idle', 'working', 'sit', 'music'))

@dataclass
class QuietScenes:
    next_at: float
    active: str | None = None
    started: float = 0
    remaining: tuple = ()
    last: str | None = None

    @classmethod
    def start(cls, now, rng=random):
        return cls(now + rng.uniform(240, 360))

    def update(self, now, allowed, cloud, minutes, *, manual=False, wings_ok=True, rng=random):
        if self.active and (not allowed or (self.active in ('hide','hug','bubble') and not cloud)
                or (self.active == 'wings' and not wings_ok) or now >= self.started + SCENES[self.active][1]):
            self.active = None
        if not allowed:
            if now >= self.next_at:
                self.next_at = now + rng.uniform(28, 50)
            return None
        if self.active or (now < self.next_at and not manual):
            return self.active
        available = [kind for kind in (SCENES if cloud else ('wings', 'heart')) if wings_ok or kind != 'wings']
        cycle = [kind for kind in self.remaining if kind in available]
        if not cycle:
            cycle = list(available)
            rng.shuffle(cycle)
        if len(cycle) > 1 and cycle[0] == self.last:
            cycle[0], cycle[1] = cycle[1], cycle[0]
        self.active = self.last = cycle.pop(0)
        self.remaining = tuple(cycle)
        self.started = now
        # The settings choose a minimum, with a hard four-minute floor and no catch-up bursts.
        minimum = max(4, min(30, minutes)) * 60
        self.next_at = now + minimum + rng.uniform(60, 180)
        return self.active

def smooth(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)

def blend(x, keys):
    if x <= keys[0][0]: return keys[0][1]
    for (a, u), (b, v) in zip(keys, keys[1:]):
        if x <= b:
            return u + (v-u)*smooth((x-a)/(b-a))
    return keys[-1][1]

def cloud_at(name, t, low=False):
    if name not in ('hide','hug','bubble'):
        return None
    if name == 'hide':
        x = blend(t, [(0,170),(1.1,151),(2,148),(2.6,159),(3.5,143),(4.4,168)])
        y = blend(t, [(0,92),(1.1,70),(2,65),(2.6,94),(3.4,79),(4.4,92)])
        size = blend(t, [(0,22),(1.2,32),(3.1,31),(4.4,21)])
    elif name == 'hug':
        x = blend(t, [(0,170),(1.2,150),(2.9,101),(3.55,101),(4.8,164)])
        y = blend(t, [(0,83),(1.2,94),(2.9,113),(3.55,113),(4.8,77)])
        size = blend(t, [(0,23),(1.2,32),(3.45,37),(4.8,24)])
    else:
        x = blend(t, [(0,167),(1.2,142),(3.45,142),(4.6,165)])
        y = blend(t, [(0,100),(1.2,92),(3.45,92),(4.6,85)])
        size = blend(t, [(0,22),(1.2,32),(3.45,32),(4.6,22)])
    if low: y += 49
    alpha = .94 * smooth(t/.64) * smooth((SCENES[name][1]-t)/.82)
    return x, y + math.sin(t*4)*1.6, size, alpha

def face_for(name, t):
    if name in ('hide','hug','bubble'):
        if t < .42 or t > SCENES[name][1]-.55: return None
        if name == 'hug' and 2.72 <= t <= 3.5: return 'idle', 3
        return 'look', 4 if t < 2.7 or name != 'hug' else 6
    if name == 'wings':
        frame = int(blend(t, [(0,0),(.75,1),(1.45,2.99),(2.4,2.99),(2.9,1),(3.2,0)]))
        return ('stretch', frame) if .35 < t < 2.95 else None
    if name == 'heart' and .8 < t < 2.65:
        return 'idle', 3 if t <= 1.8 else 4
    return None

def draw_scene(painter, pixmap, name, t, low=False):
    # Coordinates share the original 192x208 sprite, so the animation never moves the window.
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    info = cloud_at(name, t, low)
    if info and not pixmap.isNull():
        x,y,w,alpha = info
        h = w*pixmap.height()/pixmap.width()
        painter.setOpacity(alpha)
        painter.drawPixmap(QRectF(x-w/2,y-h/2,w,h),pixmap,QRectF(pixmap.rect()))
    if name == 'bubble':
        for i in range(3):
            v = (t-1.25-i*.46)/1.40
            if not 0 <= v <= 1: continue
            painter.setOpacity(.67 * math.sin(math.pi*v))
            x = 144 + 8*i + 5*math.sin(v*2.4)
            y = (124 if low else 84) - 23*v
            size = 4+2*v
            painter.setPen(QPen(QColor('#8376ac'), .9))
            painter.setBrush(QColor('#dedbff'))
            painter.drawEllipse(QRectF(x,y,size,size))
    if name == 'heart':
        for i in range(2):
            v = (t-.72-i*.48)/1.35
            if not 0 <= v <= 1: continue
            x=133+15*i; y=(128 if low else 69)-14*v
            painter.setOpacity(.72*math.sin(math.pi*v))
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor('#c48aa9'))
            heart=QPainterPath()
            heart.moveTo(x,y+7)
            heart.cubicTo(x-13,y-2,x-3,y-8,x,y-2)
            heart.cubicTo(x+3,y-8,x+13,y-2,x,y+7)
            painter.drawPath(heart)
    painter.setOpacity(1)

