import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
from pathlib import Path
import storage
from PySide6.QtCore import Qt

temporary=tempfile.TemporaryDirectory();storage.DATA=storage.DataStore(Path(temporary.name)/'data')
storage.DATA.write_json('settings.json',{'scale':1.25,'life':{'mouse_passthrough':True,'fullscreen':False}})
import lanlan_desktop as m
app=m.QApplication([])
def create():
    w=m.PetWindow(m.resource_path('spritesheet.png'));w.timer.stop();w.ambient_timer.stop();w.media.stop.set();return w
w=create()
assert w.windowFlags() & Qt.WindowType.WindowTransparentForInput
assert w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
assert w.bubble.windowFlags() & Qt.WindowType.WindowTransparentForInput
assert w.cloud_widget.windowFlags() & Qt.WindowType.WindowTransparentForInput
assert w.passthrough_action.isChecked() and not w.game_active
assert w.scale==1.25
w.state='idle';w.show();w.passthrough_action.setChecked(False)
assert not (w.windowFlags() & Qt.WindowType.WindowTransparentForInput)
assert w.isVisible() and storage.DATA.read_json('settings.json')['life']['mouse_passthrough'] is False
w.passthrough_action.setChecked(True)
assert w.windowFlags() & Qt.WindowType.WindowTransparentForInput
assert not w.game_active and storage.DATA.read_json('settings.json')['life']['mouse_passthrough'] is True
assert w.rhythm.take('greeting')
w.save_config()
assert storage.DATA.read_json('settings.json')['conversation_rhythm']['count']==1
w.close();w.cloud_widget.close();w.bubble.close()
again=create()
assert again.windowFlags() & Qt.WindowType.WindowTransparentForInput
assert again.passthrough_action.isChecked() and again.preferences['fullscreen'] is False
assert again.rhythm.count==1 and not again.rhythm.take('greeting')
again.close();again.cloud_widget.close();again.bubble.close();temporary.cleanup()
print('PASS persistent independent mouse passthrough, tray on/off, topmost/scale preserved and restart restore')
