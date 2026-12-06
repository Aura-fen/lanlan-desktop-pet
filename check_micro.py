import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import random
from pathlib import Path
from unittest.mock import patch
from micro_actions import MicroDirector

d=MicroDirector(0,rng=random.Random(1024));starts=[];blinks=[];old_blink=d.blink_start
for tick in range(36001):
    now=tick*.2;before=d.active;d.poll(now,'idle')
    if d.active and d.active is not before:starts.append(d.active['start'])
    if d.blink_start!=old_blink:blinks.append(d.blink_start);old_blink=d.blink_start
assert 12<=len(starts)<=40,(len(starts),starts)
assert all(b-a>=170 for a,b in zip(starts,starts[1:]))
assert 140<=len(blinks)<=300,len(blinks)
assert all(b-a>=19.9 for a,b in zip(blinks,blinks[1:]))
assert not d.request('listen',7200,'idle',blocked=True)
assert not d.request('shell',7200,'idle')
for mode in ('sleep','quiet','focus','disabled','busy'):
    test=MicroDirector(0,rng=random.Random(6));events=[]
    for t in range(1800):
        test.poll(t,'sleep' if mode=='sleep' else 'working',blocked=mode=='quiet',focused=mode=='focus',enabled=mode!='disabled',busy=mode=='busy')
        if test.active:events.append(test.active)
    assert not events,mode
    if mode in ('sleep','quiet','disabled'):assert test.blink_start<0
    else:assert test.blink_start>=0
d=MicroDirector(0,rng=random.Random(4));assert d.request('listen',1,'idle');assert not d.request('acknowledge',2,'idle')
d.poll(10000,'idle');assert not d.active and d.next_blink>10000 and d.next_gesture>10000

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
import lanlan_desktop as m
app=QApplication([]);w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'));w.timer.stop();w.ambient_timer.stop();w.media.stop.set();w.follow_cursor=False;w.state='idle';w.frame_index=0
if hasattr(w,'transition_from'):del w.transition_from
with patch('time.monotonic',return_value=1000.):
    w.micro_director.blink_start=-1e9;w.micro_director.active=None;w.render();neutral=w.display_pixmap.toImage()
    w.micro_director.blink_start=999.89;w.render();closed=w.display_pixmap.toImage()
ratio=w.display_pixmap.devicePixelRatioF();scale=w.width()/192
assert neutral!=closed
for y in range(neutral.height()):
    for x in range(neutral.width()):
        if 64*scale*ratio<=x<=126*scale*ratio and 72*scale*ratio<=y<=100*scale*ratio:continue
        assert neutral.pixelColor(x,y)==closed.pixelColor(x,y),(x,y)
with patch('time.monotonic',return_value=1000.):
    w.state='sit';w.micro_director.blink_start=-1e9;w.render();lying=w.display_pixmap.toImage()
    w.micro_director.blink_start=999.89;w.render();lying_closed=w.display_pixmap.toImage()
assert lying!=lying_closed
for y in range(lying.height()):
    for x in range(lying.width()):
        if 48*scale*ratio<=x<=96*scale*ratio and 138*scale*ratio<=y<=168*scale*ratio:continue
        assert lying.pixelColor(x,y)==lying_closed.pixelColor(x,y),(x,y)
for state in ('idle','sit','music','working'):
    w.state=state;w.frame_index=0;w.micro_director.blink_start=-1e9
    for kind in ('curious','tail','cuddle','settle','listen','acknowledge','reading'):
        w.micro_director.active={'kind':kind,'start':998.,'end':1002.,'state':state,'direction':1}
        with patch('time.monotonic',return_value=1000.):w.render()
        assert w.display_pixmap.devicePixelRatioF()==w.devicePixelRatioF()
        assert w.display_pixmap.width()==round(w.width()*w.devicePixelRatioF())
    w.micro_director.active=None
w.state='idle';w.show();w.companion_cue('listen');assert w.micro_timer.isActive()
w.quiet_until=2000
with patch('time.monotonic',return_value=1001.):w.ambient()
assert w.micro_director.active is None
w.micro_timer.stop();w.close();w.cloud_widget.close();w.bubble.close()
print('PASS two-hour quiet cadence:',len(starts),'gestures,',len(blinks),'blinks; sleep/quiet/focus/busy priorities, event cooldown, resume deferral, eye-only blinking, localized gestures and DPR')
