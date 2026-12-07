from storage import DATA
"""Daily-life features for the standalone Lanlan desktop companion."""
import ctypes
import json
import math
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QPoint, QTimer, Qt
from micro_actions import MicroDirector,SecondaryPainter
from daily_routine import HOUR_KEYS,PLANS,current_slot,hours_valid
from little_scenes import QuietScenes,SCENES,ELIGIBLE_STATES,face_for,draw_scene
from PySide6.QtGui import QPainter, QPixmap, QColor, QPen, QFont, QFontDatabase
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QFormLayout, QLabel, QMenu, QSlider, QSpinBox, QVBoxLayout)

VERSION = '4.4.0 统一管家版'
DEFAULTS = dict(wake=7, study=9, lunch=12, afternoon=14, evening=18, bedtime=23,
                weekend=True, late=False, bubbles=True, cloud=True, micro=True,
                fullscreen=True, opacity=100, frequency=3, startup=False, proactive=True, rest_minutes=40)


def install(base):
    class LifePet(base):
        def __init__(self, *args, **kwargs):
            # Base constructor calls overridable render/menu methods.
            self.life_ready = False
            self.preferences = dict(DEFAULTS)
            self.positions = {}
            self.pending = None
            self.quiet_until = 0
            self.focus_until = 0
            self.full_hidden = False
            self.last_period = None
            self.routine_slot=None;self.routine_owned=self._selecting_auto=False
            self._clock_sample=None;self._next_schedule_check=0
            super().__init__(*args, **kwargs)
            font_path = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts/msyh.ttc'
            font_id = QFontDatabase.addApplicationFont(str(font_path))
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                QApplication.instance().setFont(QFont(families[0], 10))
            self.preferences.update(self.config.get('life', {}))
            self.positions = self.config.get('positions', {})
            self.bubble = QLabel('', None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
            self.bubble.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.bubble.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.bubble.setStyleSheet('QLabel {background:#f2eafa;color:#59466a;border:1px solid #c6afd8;border-radius:10px;padding:9px;font-size:13px;}')
            self.cloud_widget = QLabel(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
            self.cloud_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.cloud_widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.cloud_widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.cloud_pixmap = QPixmap(str(self.asset('cloud_companion.png')))
            self.bubble_until = 0
            self.cloud_until = 0
            self.next_cloud = time.monotonic() + random.uniform(300,600)
            self.micro_director=MicroDirector(time.monotonic(),self.preferences['frequency'])
            self.secondary_painter=SecondaryPainter()
            self.micro_timer=QTimer(self);self.micro_timer.setTimerType(Qt.TimerType.PreciseTimer);self.micro_timer.setInterval(33);self.micro_timer.timeout.connect(self.refresh_micro)
            self.scenes=QuietScenes.start(time.monotonic())
            self.last_probe = 0
            self.life_ready = True
            self.setWindowTitle('澜澜生活版 · ' + VERSION)
            self.setWindowOpacity(self.preferences['opacity'] / 100)
            self.ambient_timer = QTimer(self)
            self.ambient_timer.setInterval(100)
            self.ambient_timer.timeout.connect(self.ambient)
            self.ambient_timer.start()
            QTimer.singleShot(1200, lambda: self.startup_greeting() if hasattr(self,'startup_greeting') and not getattr(self,'opening_active',False) else None)

        @staticmethod
        def asset(name):
            return Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets' / name

        def posture(self, state=None):
            return 'lying' if (state or self.state) in ('sit', 'sleep', 'music') else 'standing'

        def remember_position(self):
            self.positions[self.posture()] = [self.x(), self.y()]

        def restore_position(self):
            point = self.positions.get(self.posture())
            if point:
                self.move(self.clamp_position(QPoint(*point)))
            else:
                self.move(self.clamp_position(self.pos()))

        def say(self, message, seconds=6):
            if not self.life_ready or not self.preferences['bubbles'] or self.full_hidden:
                return
            self.bubble.setText(message)
            self.bubble.adjustSize()
            self.bubble_until = time.monotonic() + seconds
            self.bubble.show()

        def make_menu(self):
            menu = super().make_menu()
            menu.insertAction(menu.actions()[0], menu.addAction('设置与作息…', self.settings))
            focus = menu.addMenu('专注陪伴')
            for minutes in (25, 50):
                focus.addAction(f'专注 {minutes} 分钟', lambda checked=False, m=minutes: self.focus(m))
            focus.addAction('结束专注', self.end_focus)
            quiet = menu.addMenu('临时安静')
            for minutes in (30, 60):
                quiet.addAction(f'安静 {minutes} 分钟', lambda checked=False, m=minutes: self.quiet(m))
            quiet.addAction('安静到手动恢复', lambda: self.quiet(None))
            quiet.addAction('恢复日常作息', self.resume_life)
            menu.addAction('版本 ' + VERSION).setEnabled(False)
            return menu


        def focus(self, minutes):
            self.pending = None
            self.quiet_until = 0
            self.focus_until = time.monotonic() + minutes * 60
            self.start_action('working', duration=minutes * 60)
            self.say(f'陪你专注 {minutes} 分钟。')


        def end_focus(self):
            self.pending = None
            self.focus_until = 0
            self.finish_action()


        def quiet(self, minutes):
            self.pending = None
            self.bubble.hide()
            self.cloud_widget.hide()
            self.focus_until = 0
            self.quiet_until = time.monotonic() + minutes * 60 if minutes else float('inf')
            self.start_action('sit', duration=365*86400)


        def resume_life(self):
            self.quiet_until = self.focus_until = 0
            self.pending = None
            self.finish_action()
            self.next_auto_at = time.monotonic() + 3

        def start_action(self, name, *, duration=None, manual=False):
            if not self.life_ready:
                return super().start_action(name, duration=duration, manual=manual)
            self.routine_owned = self._selecting_auto
            if manual:
                self.pending = None
                self.focus_until = self.quiet_until = 0
            self.remember_position()
            now = time.monotonic()
            old_state = self.state
            # A brief stretch before lying down or after waking, then a soft blend.
            if self.pending is None and ((name in ('sit','sleep','music') and self.posture() == 'standing') or (old_state == 'sleep' and name not in ('sleep','goodbye'))):
                self.pending = (name, duration, manual, now + 1.4)
                self.transition_from = self.display_pixmap.copy()
                self.transition_at = now
                super().start_action('stretch')
                return
            self.pending = None
            self.transition_from = self.display_pixmap.copy()
            self.transition_at = now
            super().start_action(name, duration=duration, manual=manual)
            self.restore_position()


        def tick(self):
            if self.life_ready and not self.closing:
                now = time.monotonic()
                self.check_schedule(now)
                if self.pending:
                    name, duration, manual, deadline = self.pending
                    if now < deadline:
                        self.render()
                        return
                    self.transition_from = self.display_pixmap.copy()
                    self.transition_at = now
                    self.pending = None
                    super().start_action(name, duration=duration, manual=manual)
                    self.restore_position()
                if self.focus_until and now >= self.focus_until:
                    self.focus_until = 0
                    self.finish_action()
                    self.say('这一段完成啦，起来喝点水吧。', 10)
                    if self.preferences['bubbles']:
                        self.tray.showMessage('专注完成', '澜澜：歇一会儿，喝点水吧。')
                if self.quiet_until:
                    if now < self.quiet_until:
                        self.render()
                        return
                    self.quiet_until = 0
                    self.finish_action()
                    self.next_auto_at = now + 1
            super().tick()


        def finish_action(self):
            if self.life_ready and self.pending:
                return
            waking = self.life_ready and self.state == 'sleep'
            super().finish_action()
            if self.life_ready:
                now = time.monotonic()
                self.next_auto_at = now + random.uniform(60, 120)
                if self.routine_owned and self.routine_slot:
                    seconds_left = (self.routine_slot.ends_at - datetime.now()).total_seconds()
                    self.next_auto_at = min(self.next_auto_at, now + max(0, seconds_left))
                self.restore_position()
                if waking:
                    was_automatic = self.routine_owned
                    self.start_action('stretch')
                    self.routine_owned = was_automatic


        def period(self, local):
            name = current_slot(local, self.preferences).name
            return 'study' if name == 'afternoon' else name


        def auto_action(self, *, local=None):
            local = local or datetime.now()
            slot = current_slot(local, self.preferences)
            if self.routine_slot != slot:
                self.routine_index = 0
                self.routine_slot = slot
            left = (slot.ends_at - local).total_seconds()
            if slot.name == 'night':
                name, duration = 'sleep', left
            else:
                plan = PLANS[slot.name]
                name, duration = plan[self.routine_index % len(plan)]
                self.routine_index += 1
                if name == 'stroll':
                    if not self.roaming or self.full_hidden or getattr(self, 'game_active', False):
                        name, duration = 'sit', 45
                    else:
                        name = 'walk-right' if self.geometry().center().x() < self.current_area().center().x() else 'walk-left'
                if duration:
                    duration = min(duration, left)
            self._selecting_auto = True
            try:
                self.start_action(name, duration=max(.01, duration) if duration else None)
            finally:
                self._selecting_auto = False


        def render(self):
            if not self.life_ready:
                return super().render()
            now = time.monotonic()
            original = self.state
            super().render()
            frame = self.display_pixmap.copy()
            if self.preferences['micro'] and original in ('idle','working','sit','music'):
                frame=self.secondary_painter.apply(self,frame,original,self.micro_director,now)
            if hasattr(self,'transition_from'):
                alpha = min(1, (now-self.transition_at)/.8)
                if alpha < 1:
                    result = QPixmap(frame.size())
                    result.setDevicePixelRatio(frame.devicePixelRatioF())
                    result.fill(Qt.GlobalColor.transparent)
                    painter = QPainter(result)
                    painter.setOpacity(1-alpha)
                    painter.drawPixmap(0,0,self.transition_from)
                    painter.setOpacity(alpha)
                    painter.drawPixmap(0,0,frame)
                    painter.end()
                    frame = result
            if self.scenes.active and self.scene_allowed():
                painter=QPainter(frame);painter.scale(self.width()/192,self.height()/208)
                draw_scene(painter,self.cloud_pixmap,self.scenes.active,now-self.scenes.started,self.posture()=='lying');painter.end()
            self.display_pixmap = frame
            mask=frame.scaled(self.size());mask.setDevicePixelRatio(1)
            self.setMask(mask.mask())
            self.update()

        def scene_allowed(self):
            chat=getattr(self,'chat_window',None);hub=getattr(self,'hub',None)
            return (self.life_ready and self.isVisible() and self.preferences['micro'] and self.state in ELIGIBLE_STATES
                and not (self.closing or self.quiet_until or self.focus_until or self.full_hidden or self.dragging or self.pressing or self.pending
                    or getattr(self,'opening_active',False) or getattr(self,'game_active',False) or getattr(self,'observed_game',False))
                and not self.menu.isVisible() and not (chat and chat.isVisible()) and not (hub and hub.isVisible())
                and not any(dialog.isVisible() for dialog in self.findChildren(QDialog,options=Qt.FindChildOption.FindDirectChildrenOnly)))

        def update_scenes(self,now):
            allowed=self.scene_allowed();before=self.scenes.active
            if not allowed:self.scenes.next_at=max(self.scenes.next_at,now+300)
            budget=bool(before or (not self.micro_director.active and now>=self.micro_director.event_ready))
            self.scenes.update(now,allowed and budget,self.preferences['cloud'],max(4,self.preferences['frequency']),wings_ok=self.posture()=='standing')
            if self.scenes.active and not before:
                self.micro_director.active=None;self.micro_director.event_ready=now+max(180,self.preferences['frequency']*60)
                self.micro_director.next_gesture=max(self.micro_director.next_gesture,self.micro_director.event_ready)
            elif before and not self.scenes.active:
                self.micro_director.next_gesture=max(self.micro_director.next_gesture,now+180)

        def preview_scene(self):
            if self.scene_allowed():
                now=time.monotonic();self.micro_director.active=None
                self.micro_director.blink_start=-1e9
                self.scenes.update(now,True,self.preferences['cloud'],max(4,self.preferences['frequency']),manual=True,wings_ok=self.posture()=='standing')
                self.micro_director.event_ready=now+180;self.micro_director.next_gesture=now+180;self.micro_timer.start();self.render()

        def chosen_frame(self):
            if self.life_ready and self.scenes.active and self.state in ('idle','working') and self.scene_allowed():
                face=face_for(self.scenes.active,time.monotonic()-self.scenes.started)
                if face:
                    row,index=face;return self.look_frames[index] if row=='look' else self.frames[row][index]
            return super().chosen_frame()

        def refresh_micro(self):
            self.render()
            if not self.micro_director.animating(time.monotonic()) and not self.scenes.active:self.micro_timer.stop()

        def reset_micro_schedule(self):
            now=time.monotonic();self.micro_director.next_blink=now+random.uniform(20,45);self.micro_director.configure(self.preferences['frequency'],now)

        def companion_cue(self,kind):
            now=time.monotonic()
            blocked=bool(self.quiet_until or self.full_hidden or self.closing or getattr(self,'opening_active',False) or self.dragging or self.pending)
            if self.micro_director.request(kind,now,self.state,enabled=self.preferences['micro'],blocked=blocked,focused=bool(self.focus_until or getattr(self,'observed_game',False) or getattr(self,'game_active',False))):self.micro_timer.start()

        def is_fullscreen(self):
            if sys.platform != 'win32': return False
            from ctypes import wintypes
            user = ctypes.windll.user32
            user.GetForegroundWindow.restype = wintypes.HWND
            user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            handle = user.GetForegroundWindow()
            pid = wintypes.DWORD()
            user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value == os.getpid(): return False
            name = ctypes.create_unicode_buffer(256)
            user.GetClassNameW(handle, name, 256)
            if name.value in ('Progman','WorkerW','Shell_TrayWnd'): return False
            rect = wintypes.RECT()
            if not user.GetWindowRect(handle, ctypes.byref(rect)): return False
            class MonitorInfo(ctypes.Structure):
                _fields_ = [('cbSize', wintypes.DWORD), ('monitor', wintypes.RECT), ('work', wintypes.RECT), ('flags', wintypes.DWORD)]
            user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            user.MonitorFromWindow.restype = ctypes.c_void_p
            user.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MonitorInfo)]
            info = MonitorInfo(); info.cbSize = ctypes.sizeof(info)
            if not user.GetMonitorInfoW(user.MonitorFromWindow(handle,2), ctypes.byref(info)): return False
            area = info.monitor
            return all(abs(a-b)<=2 for a,b in ((rect.left,area.left),(rect.top,area.top),(rect.right,area.right),(rect.bottom,area.bottom)))

        def ambient(self):
            if self.closing or not self.life_ready: return
            if getattr(self,'opening_active',False): return
            now = time.monotonic()
            if now-self.last_probe >= 1:
                self.last_probe = now
                hidden = self.preferences['fullscreen'] and self.is_fullscreen()
                if hidden != self.full_hidden:
                    self.full_hidden = hidden
                    if hidden:
                        self.hide(); self.bubble.hide(); self.cloud_widget.hide()
                    else:
                        self.show(); self.restore_position()
            self.update_scenes(now)
            chat=getattr(self,'chat_window',None)
            busy=bool(chat and chat.isVisible())
            blocked=bool(self.quiet_until or self.full_hidden or not self.isVisible() or self.dragging or self.pending or self.menu.isVisible() or bool(self.scenes.active))
            self.micro_director.poll(now,self.state,enabled=self.preferences['micro'],blocked=blocked,focused=bool(self.focus_until or getattr(self,'observed_game',False) or getattr(self,'game_active',False)),busy=busy,gaze=getattr(self,'gaze_active',False))
            if (self.micro_director.animating(now) or self.scenes.active) and not self.micro_timer.isActive():self.micro_timer.start()
            if self.preferences['cloud'] and not (blocked or self.focus_until or busy or self.state=='sleep' or getattr(self,'observed_game',False)) and now >= self.next_cloud:
                self.cloud_until = now+6
                self.next_cloud = now+random.uniform(600,1200)
            if self.full_hidden or not self.isVisible():
                self.cloud_widget.hide(); self.bubble.hide()
                return
            if self.preferences['cloud'] and now < self.cloud_until and self.state != 'sleep' and not (blocked or self.focus_until or busy or getattr(self,'observed_game',False)):
                size = max(24,round(38*self.scale))
                self.cloud_widget.setPixmap(self.cloud_pixmap.scaled(size,size,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                self.cloud_widget.adjustSize()
                area = self.current_area()
                x = self.x()+self.width()//2+round(math.sin(now/2)*28*self.scale)
                y = self.y()+round(35*self.scale)+round(math.sin(now)*4)
                self.cloud_widget.move(max(area.left(),min(x,area.right()-size)),max(area.top(),y))
                self.cloud_widget.show()
            else: self.cloud_widget.hide()
            if now >= self.bubble_until or not self.preferences['bubbles']: self.bubble.hide()
            elif self.bubble.isVisible():
                area = self.current_area()
                anchor=self.head_anchor() if hasattr(self,'head_anchor') else self.pos()
                self.bubble.move(max(area.left(),min(anchor.x()-self.bubble.width()//2,area.right()-self.bubble.width())),max(area.top(),anchor.y()-self.bubble.height()-5))

        def mouseReleaseEvent(self, event):
            super().mouseReleaseEvent(event)
            self.remember_position()
            self.save_config()

        def save_config(self):
            if self.smoke_output is not None: return
            super().save_config()
            if self.life_ready:
                from lanlan_desktop import config_path
                path = config_path()
                data = DATA.read_json('settings.json')
                data.update(life=self.preferences, positions=self.positions)
                DATA.write_json('settings.json',data)


        def settings(self):
            dialog = QDialog(self)
            dialog.setFont(QFont('Microsoft YaHei', 10))
            dialog.setWindowTitle('澜澜 · 设置与作息 · ' + VERSION)
            layout = QFormLayout(dialog)
            layout.addRow(QLabel('作息使用电脑本地时间；所有动作可通过右键菜单随时调整。'))
            fields = {}
            for key,label in [('wake','起床'),('study','上午学习'),('lunch','午休'),('afternoon','下午学习'),('evening','晚间休息'),('bedtime','睡觉')]:
                spin = QSpinBox(); spin.setRange(0,23); spin.setSuffix(' 点'); spin.setValue(self.preferences[key])
                layout.addRow(label,spin); fields[key]=spin
            for key,label in [('weekend','周末晚起（最早9点）'),('late','晚睡模式（延后1小时）'),('bubbles','简短气泡提醒'),('proactive','开机问候、作息与休息提醒'),('micro','侧躺眨眼与轻摆尾巴'),('cloud','小云偶尔独立飘动'),('fullscreen','全屏时自动隐藏'),('startup','登录 Windows 后启动生活版')]:
                box = QCheckBox(); box.setChecked(self.preferences[key]); layout.addRow(label,box); fields[key]=box
            opacity = QSpinBox(); opacity.setRange(30,100); opacity.setSuffix('%'); opacity.setValue(self.preferences['opacity']); layout.addRow('透明度',opacity)
            frequency = QSpinBox(); frequency.setRange(2,30); frequency.setSuffix(' 分钟'); frequency.setValue(self.preferences['frequency']); layout.addRow('小动作间隔',frequency)
            rest = QSpinBox();rest.setRange(20,120);rest.setSuffix(' 分钟');rest.setValue(self.preferences['rest_minutes']);layout.addRow('累计学习后提醒休息',rest)
            scale = QComboBox(); scale.addItems(['75%','100%','125%','150%']); scale.setCurrentIndex((.75,1,1.25,1.5).index(self.scale)); layout.addRow('角色大小',scale)
            error = QLabel(''); error.setStyleSheet('color:#b44'); layout.addRow(error)
            buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
            def accept():
                hours = [fields[k].value() for k in ('wake','study','lunch','afternoon','evening','bedtime')]
                if hours != sorted(set(hours)):
                    error.setText('请按起床、学习、午休、下午、晚间、睡觉的顺序设置时间。'); return
                try:
                    new_startup = fields['startup'].isChecked()
                    if new_startup != self.preferences['startup']: self.set_startup(new_startup)
                except Exception as exc:
                    error.setText('开机启动设置失败：'+str(exc)); return
                for key,widget in fields.items(): self.preferences[key] = widget.isChecked() if isinstance(widget,QCheckBox) else widget.value()
                self.preferences.update(opacity=opacity.value(),frequency=frequency.value(),rest_minutes=rest.value())
                self.setWindowOpacity(opacity.value()/100)
                self.set_scale((.75,1,1.25,1.5)[scale.currentIndex()])
                self.micro_director.configure(frequency.value(),time.monotonic())
                self.save_config(); dialog.accept()
            buttons.accepted.connect(accept); buttons.rejected.connect(dialog.reject); layout.addRow(buttons)
            dialog.exec()

        def set_startup(self, enabled):
            startup = Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup/GPT桌宠.lnk'
            if enabled:
                target = Path(sys.executable) if getattr(sys,'frozen',False) else Path(__file__).with_name('lanlan_desktop.py')
                # Literal PowerShell strings keep paths safe, including apostrophes.
                quote = lambda value: "'"+str(value).replace("'","''")+"'"
                script = '$s=(New-Object -ComObject WScript.Shell).CreateShortcut('+quote(startup)+');$s.TargetPath='+quote(target)+';$s.WorkingDirectory='+quote(target.parent)+';$s.Save()'
                subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],check=True,creationflags=0x08000000)
            elif startup.exists(): startup.unlink()

        def begin_goodbye(self):
            if getattr(self,'opening_active',False):self.opening_overlay.finish()
            self.pending = None
            if self.life_ready:
                self.cloud_widget.hide(); self.bubble.hide()
            super().begin_goodbye()

        def apply_schedule(self):
            """Changing the saved clock must not cut off a manual or focus action."""
            self.routine_slot = None
            self._next_schedule_check = 0
            if self.state == 'idle':
                self.next_auto_at = time.monotonic()


        def check_schedule(self, now):
            if now < self._next_schedule_check or self.focus_until or self.quiet_until:
                return
            if self.dragging or self.pressing or self.menu.isVisible() or getattr(self, 'opening_active', False):
                return
            self._next_schedule_check = now + 1
            local = datetime.now()
            sample = self._clock_sample
            self._clock_sample = (local, now)
            clock_changed = sample is not None and abs((local - sample[0]).total_seconds() - (now - sample[1])) > 3
            if self.routine_owned and (clock_changed or self.routine_slot != current_slot(local, self.preferences)):
                self.pending = None
                self.routine_slot = None
                self.auto_action(local=local)


    return LifePet
