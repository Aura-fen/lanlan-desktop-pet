import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QImage,QPainter,QPixmap,QColor
from PySide6.QtWidgets import QApplication
from construction_intro import ConstructionScene,ConstructionOpening
import lanlan_desktop as m

app=QApplication([]);w=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
root=Path(__file__).parent
assert not any((root/name).exists() for name in ('dragon_animation.py','dragon_rig.py','flight_motion.py','preview_flight.py'))
assert not list((root/'assets').glob('dragon_*.png')) and not (root/'assets'/'lanlan_flying.png').exists()
w.ambient_timer.stop();w.media.stop.set();w.state='idle';w.render()
scene=ConstructionScene(w.display_pixmap.copy());target=QRectF(1030,490,192,208)
final=scene.geometry(1280,720,target,scene.DURATION)
assert abs(final.x()-target.x())<.001 and abs(final.y()-target.y())<.001 and abs(final.width()-target.width())<.001
def draw(t):
    im=QImage(1280,720,QImage.Format.Format_RGBA8888);im.fill(Qt.GlobalColor.transparent)
    p=QPainter(im);scene.paint(p,1280,720,target,t);p.end();return im
assert any(draw(t).pixelColor(640,y).alpha() for t in (1.7,2.6,3.2,4.3) for y in range(120,650,8))
for t in (1.95,2.1,2.25,3.75,4.55,5.2,6.8,7.8):
    a=scene.geometry(1280,720,target,t-.00001);b=scene.geometry(1280,720,target,t+.00001)
    assert abs(a.height()-b.height())<.1
opening=ConstructionOpening(w);w.opening_overlay=opening
assert w.opening_active and not w.timer.isActive() and not w.isVisible()
assert opening.windowFlags() & Qt.WindowType.WindowTransparentForInput
called=[]
with patch.object(w,'startup_greeting',side_effect=lambda:called.append(1)):
    opening.started=time.monotonic()-opening.DURATION-.1;opening.advance();app.processEvents()
assert not w.opening_active and w.timer.isActive() and w.isVisible()
assert w.state=='idle' and opening.done
w.opening_overlay=ConstructionOpening(w);w.open_chat()
assert not w.opening_active and w.chat_window.isVisible()
w.chat_window.hide();w.opening_overlay=ConstructionOpening(w);w.begin_goodbye()
assert not w.opening_active and w.closing and w.timer.isActive()
w.timer.stop();w.close();w.cloud_widget.close();w.bubble.close()
print('PASS dashed construction, nonempty morph, continuous shrink, exact landing, click-through, lifecycle handoff, chat skip and exit during opening')
