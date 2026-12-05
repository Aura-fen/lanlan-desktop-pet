import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QApplication,QDialog,QTabWidget,QPushButton
from PySide6.QtTest import QTest
import lanlan_desktop as m

app=QApplication([])
pet=m.PetWindow(m.resource_path('spritesheet.png'),smoke_output=Path('unused'))
pet.timer.stop();pet.ambient_timer.stop();pet.media.stop.set()
def capture():
    for dialog in QApplication.topLevelWidgets():
        if isinstance(dialog,QDialog) and dialog.isVisible():
            tabs=dialog.findChild(QTabWidget)
            assert tabs.count()==4
            for i in range(4):
                tabs.setCurrentIndex(i);app.processEvents()
                dialog.grab().save(f'../设置_{i}.png')
            tabs.setCurrentIndex(0)
            from PySide6.QtWidgets import QSpinBox
            for spin in dialog.findChildren(QSpinBox):
                if spin.minimum()==20 and spin.maximum()==120:spin.setValue(55)
            for button in dialog.findChildren(QPushButton):
                if button.text()=='保存':button.click();return
QTimer.singleShot(120,capture)
pet.control_center()
assert pet.preferences['rest_minutes']==55
pet.open_chat();pet.chat_window.transcript=['澜澜：嗯，我在呀。','你：今天有点累。','澜澜：那就先歇一会儿吧，我陪你待着。']
pet.chat_window.show_text();app.processEvents();pet.chat_window.grab().save('../朋友聊天预览.png')
pet.chat_window.input.setPlainText('安静半小时')
QTest.keyClick(pet.chat_window.input,Qt.Key.Key_Return)
assert pet.quiet_until and pet.chat_window.input.toPlainText()==''
assert not pet.chat_window.status.isVisible()
print('PASS unified tabs, friend bubbles, enter-to-send, hidden routine status')
pet.close();pet.chat_window.hide();pet.cloud_widget.close();pet.bubble.close()
