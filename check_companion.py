import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import time
import threading
import lanlan_desktop as m
app=m.QApplication([])
media=SimpleNamespace(playing=False,available=True,error='',browser=False,stop=threading.Event())
# This UI test supplies observations explicitly; no asynchronous OS/COM session is needed.
with patch('context_modes.MediaMonitor',return_value=media):
    w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
w.timer.stop();w.ambient_timer.stop();w.media.stop.set()
w.preferences['fullscreen']=False;w.pending=None;w.state='idle';w.show()
normal=(w.scale,w.windowOpacity());w.last_tip=time.monotonic()-1000
with patch('context_modes.foreground_executable',return_value='c:/steam/steamapps/common/example/game.exe'):
    w.update_context()
    assert w.observed_game and not w.game_active and w.context_state is None
    assert (w.scale,w.windowOpacity())==normal
    assert not w.bubble.isVisible()
with patch('context_modes.foreground_executable',return_value='c:/windows/notepad.exe'):
    w.update_context();w.last_tip=time.monotonic()-1000;w.activity_pending=None
    previous_message=w.bubble.text()
    w.media.playing=True;w.update_context()
    assert w.observed_music and w.state=='idle' and w.context_state is None
    assert w.bubble.text()==previous_message and w.activity_pending
    w.quiet_until=time.monotonic()+100;w.last_tip=0;w.activity_pending=('测试提示',time.monotonic()+300)
    w.update_context();assert w.activity_pending
w.quiet_until=0;w.state='sit';w.render()
assert w.display_pixmap.devicePixelRatioF()==w.devicePixelRatioF()
assert w.display_pixmap.width()==round(w.width()*w.devicePixelRatioF())
w.display_pixmap.save('../清晰侧躺预览.png')
w.open_chat();app.processEvents()
w.chat_window.transcript=['澜澜：嗯，我在呀。','你：今天想听点音乐。','澜澜：好呀，我陪你待着。'];w.chat_window.show_text();app.processEvents()
shot=w.chat_window.grab();shot.save('../圆润陪伴聊天预览.png')
assert shot.toImage().pixelColor(0,0).alpha()==0
print('PASS companion reactions, no auto dim/scale/mode changes, quiet priority, high-DPI sprite, transparent rounded window')
w.close();w.chat_window.hide();w.cloud_widget.close();w.bubble.close()

