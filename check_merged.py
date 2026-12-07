import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from daily_routine import current_slot,hours_valid,HOUR_KEYS
import lanlan_desktop as m
app=m.QApplication([]);w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
w.timer.stop();w.ambient_timer.stop();w.reminder_timer.stop();w.media.stop.set();w.follow_cursor=False
assert hours_valid([w.preferences[k] for k in HOUR_KEYS])
assert current_slot(datetime(2026,12,7,10),w.preferences).name=='study'
assert current_slot(datetime(2026,12,7,15),w.preferences).name=='afternoon'
assert current_slot(datetime(2026,12,7,23,30),w.preferences).name=='night'
now=datetime(2026,12,7,10)
with patch('lifestyle.datetime') as clock:
    clock.now.return_value=now
    w.auto_action(local=now)
    assert w.routine_owned and w.routine_slot.name=='study'
    assert w.state=='working'
    clock.now.return_value=datetime(2026,12,7,12,1)
    w._next_schedule_check=0;w.check_schedule(10000)
    assert w.routine_slot.name=='noon'
    w.focus(25);w._next_schedule_check=0;clock.now.return_value=datetime(2026,12,7,14,1);w.check_schedule(10001)
    assert w.focus_until and w.state=='working' and not w.routine_owned
w.resume_life();w.pending=None;w.state='idle';w.show();w.preferences['fullscreen']=False
assert w.scene_allowed()
w.open_hub();assert not w.scene_allowed();w.hub.hide()
w.open_chat();assert not w.scene_allowed();w.chat_window.hide()
w.micro_director.active=None;w.micro_director.event_ready=0
w.preview_scene();assert w.scenes.active
for kind in ('hide','hug','bubble','wings','heart'):
    w.scenes.active=kind;w.scenes.started=1000
    with patch('time.monotonic',return_value=1001.5):w.render()
    assert not w.display_pixmap.isNull()
w.scenes.active=None;w.apply_mouse_passthrough(True,save=False)
from PySide6.QtCore import Qt
assert w.windowFlags()&Qt.WindowType.WindowTransparentForInput
assert not w.game_active
from micro_actions import MicroDirector
from little_scenes import QuietScenes
import random
w.quiet_until=w.focus_until=0;w.pending=None;w.state='idle';w.observed_game=False
w.micro_director=MicroDirector(0,rng=random.Random(7));w.scenes=QuietScenes.start(0,random.Random(17));events=[]
random.seed(102)
for step in range(14400):
    now=step*.5;old_scene=w.scenes.active;old_micro=w.micro_director.active
    with patch('time.monotonic',return_value=now):
        w.update_scenes(now);w.micro_director.poll(now,'idle',blocked=bool(w.scenes.active))
    if w.scenes.active and not old_scene:events.append((now,'scene'))
    if w.micro_director.active and w.micro_director.active is not old_micro:events.append((now,'micro'))
assert any(kind=='scene' for _,kind in events) and any(kind=='micro' for _,kind in events)
assert all(b[0]-a[0]>=179.5 for a,b in zip(events,events[1:])),events
w.hub.close();w.chat_window.hide();w.micro_timer.stop();w.close();w.cloud_widget.close();w.bubble.close()
print('PASS merged wall-clock schedule, focus override, Today hub, all scene renders, two-hour shared cooldown; independent passthrough retained')
