import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import time
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint,Qt
import lanlan_desktop as m

app=m.QApplication([])
w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
w.timer.stop();w.ambient_timer.stop();w.media.stop.set()
w.preferences['fullscreen']=False;w.preferences['auto_game']=False
w.state='idle';w.pending=None;w.render();w.show()
w.next_context_probe=time.monotonic()+10000
QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=QPoint(w.width()//2,w.height()//2))
assert w.chat_window.isVisible()
area=w.current_area()
assert area.contains(w.chat_window.geometry())
QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=QPoint(w.width()//2,w.height()//2))
assert not w.chat_window.isVisible()
w.state='working';w.pending=None
w.last_tip=time.monotonic()-1000;w.study_seconds=40*60
w.ambient()
assert '喝口水' in w.bubble.text() and w.study_seconds==0
w.game_active=True;w.last_tip=0;w.study_seconds=40*60
w.ambient();assert w.study_seconds>=40*60
w.game_active=False
w.startup_greeting();assert w.bubble.text()
w.state='sit';w.render();w.open_chat();w.anchor_chat()
assert area.contains(w.chat_window.geometry())
w.chat_window.grab().save('../头顶聊天框预览.png')
print('PASS click toggle, head anchoring, screen bounds, break reminder, game suppression, greeting')
w.close();w.cloud_widget.close();w.bubble.close();w.chat_window.hide()
