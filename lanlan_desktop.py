"""澜澜 desktop pet for Windows, using the approved 11-row sprite sheet."""

from __future__ import annotations
from storage import DATA

import argparse
import ctypes
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QLockFile, QPoint, QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget


CELL_W, CELL_H = 192, 208
# (action, duration in seconds); each action is separated by quiet idle.
DAILY_ROUTINE = {
    "morning": (("sit", 8*60), ("music", 12*60), ("working", 20*60)),
    "study": (("working", 35*60), ("sit", 5*60), ("music", 10*60)),
    "noon": (("sit", 10*60), ("music", 15*60), ("sleep", 25*60)),
    "evening": (("music", 20*60), ("fish", 15*60), ("sit", 10*60)),
    "late": (("sit", 10*60), ("music", 15*60), ("sleep", 30*60)),
}
ROWS = {
    "idle": (0, 6),
    "walk-right": (1, 8),
    "walk-left": (2, 8),
    "wave": (3, 4),
    "jump": (4, 5),
    "failed": (5, 8),
    "waiting": (6, 6),
    "working": (7, 6),
    "review": (8, 6),
}


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


def config_path() -> Path:
    return DATA.path('settings.json')


def load_config() -> dict:
    try:
        data = DATA.read_json('settings.json')
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class PetWindow(QWidget):
    def __init__(self, atlas_path: Path, *, smoke_output: Path | None = None):
        super().__init__()
        atlas = QPixmap(str(atlas_path))
        if atlas.isNull() or atlas.size().width() != 1536 or atlas.size().height() != 2288:
            raise RuntimeError(f"精灵图尺寸或文件无效：{atlas_path}")
        self.frames = {
            name: [atlas.copy(i * CELL_W, row * CELL_H, CELL_W, CELL_H)
                   for i in range(count)]
            for name, (row, count) in ROWS.items()
        }
        extras = QPixmap(str(resource_path("desktop_extras.png")))
        if extras.isNull() or extras.width() != 1536:
            raise RuntimeError("新增动作精灵图无效")
        for name, (row, count) in json.loads(resource_path("desktop_extras.json").read_text(encoding="utf-8")).items():
            self.frames[name] = [extras.copy(i * CELL_W, row * CELL_H, CELL_W, CELL_H)
                                 for i in range(count)]
        self.look_frames = [
            atlas.copy(i * CELL_W, row * CELL_H, CELL_W, CELL_H)
            for row in (9, 10) for i in range(8)
        ]
        self.config = load_config() if smoke_output is None else {}
        self.scale = float(self.config.get("scale", 1.0))
        if self.scale not in (0.75, 1.0, 1.25, 1.5):
            self.scale = 1.0
        self.roaming = bool(self.config.get("roaming", True))
        self.follow_cursor = bool(self.config.get("follow_cursor", True))
        self.state = "boot"
        self.frame_index = 0
        self.frame_time = time.monotonic()
        self.action_until = 0.0
        self.sleep_until = 0.0
        self.routine_index = 0
        self.next_auto_at = self.frame_time + random.uniform(18, 26)
        self.dragging = False
        self.pressing = False
        self.press_pos = QPoint()
        self.drag_offset = QPoint()
        self.gaze_active = False
        self.gaze_started = 0.;self.gaze_rest_until = 0.
        self.closing = False
        self.display_pixmap = self.frames["boot"][0]
        self.smoke_output = smoke_output

        self.setWindowTitle("澜澜桌宠")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.resize(round(CELL_W * self.scale), round(CELL_H * self.scale))
        self.position_initially()
        self.menu = self.make_menu()
        self.tray = QSystemTrayIcon(QIcon(str(resource_path("lanlan.ico"))), self)
        self.tray.setToolTip("澜澜桌宠")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()
        self.timer = QTimer(self)
        self.timer.setInterval(160)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.render()

    def position_initially(self) -> None:
        screen = QApplication.primaryScreen()
        area = screen.availableGeometry()
        x = self.config.get("x")
        y = self.config.get("y")
        if isinstance(x, int) and isinstance(y, int) and QApplication.screenAt(QPoint(x, y)):
            self.move(self.clamp_position(QPoint(x, y)))
        else:
            self.move(area.right() - self.width() - 36,
                      area.bottom() - self.height() + 1)

    def current_area(self):
        center = self.frameGeometry().center()
        screen = QApplication.screenAt(center) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def clamp_position(self, p: QPoint) -> QPoint:
        target_center = p + QPoint(self.width() // 2, self.height() // 2)
        screen = (QApplication.screenAt(target_center)
                  or QApplication.screenAt(self.frameGeometry().center())
                  or QApplication.primaryScreen())
        area = screen.availableGeometry()
        return QPoint(
            max(area.left(), min(p.x(), area.right() - self.width() + 1)),
            max(area.top(), min(p.y(), area.bottom() - self.height() + 1)),
        )

    def make_menu(self) -> QMenu:
        menu = QMenu(self)
        for label, state in (("挥挥手", "wave"), ("摸摸头", "pat"),
                             ("侧躺休息", "sit"), ("侧躺睡觉", "sleep"),
                             ("认真干活", "working"), ("听音乐", "music"),
                             ("摸鱼", "fish"), ("伸懒腰", "stretch")):
            menu.addAction(label, lambda checked=False, s=state: self.start_action(s, manual=True))
        menu.addSeparator()
        roam = menu.addAction("偶尔散步")
        roam.setCheckable(True)
        roam.setChecked(self.roaming)
        roam.toggled.connect(self.set_roaming)
        gaze = menu.addAction("近距离看鼠标")
        gaze.setCheckable(True)
        gaze.setChecked(self.follow_cursor)
        gaze.toggled.connect(self.set_follow_cursor)
        scale_menu = menu.addMenu("大小")
        for value, label in ((0.75, "75%"), (1.0, "100%"), (1.25, "125%"), (1.5, "150%")):
            action = QAction(label, scale_menu)
            action.setCheckable(True)
            action.setChecked(self.scale == value)
            action.triggered.connect(lambda _checked=False, v=value: self.set_scale(v))
            scale_menu.addAction(action)
        menu.addAction("回到屏幕右下角", self.move_home)
        menu.addSeparator()
        menu.addAction("挥手告别并退出", self.begin_goodbye)
        return menu

    def set_roaming(self, enabled: bool) -> None:
        self.roaming = enabled
        if not enabled and self.state in ("walk-left", "walk-right"):
            self.finish_action()

    def set_follow_cursor(self, enabled: bool) -> None:
        self.follow_cursor = enabled
        self.gaze_active = False
        self.render()

    def set_scale(self, value: float) -> None:
        self.scale = value
        self.resize(round(CELL_W * value), round(CELL_H * value))
        self.move(self.clamp_position(self.pos()))
        for action in self.menu.findChildren(QAction):
            if action.text() in ("75%", "100%", "125%", "150%"):
                action.setChecked(action.text() == f"{round(value * 100)}%")
        self.render()

    def move_home(self) -> None:
        area = self.current_area()
        self.move(area.right() - self.width() - 36,
                  area.bottom() - self.height() + 1)

    def on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.raise_()

    def start_action(self, name: str, *, duration: float | None = None, manual: bool = False) -> None:
        if self.closing:
            return
        self.state = name
        self.frame_index = 0
        self.frame_time = time.monotonic()
        if duration is None:
            if name.startswith("walk"):
                duration = random.uniform(2.5, 4.5)
            elif manual and name in ("fish", "music", "sit", "working"):
                duration = 10 * 60.0
            else:
                duration = 0.0
        self.action_until = self.frame_time + duration if duration else 0.0
        self.sleep_until = 0.0
        if name == "sleep":
            self.sleep_until = self.action_until or self.frame_time + 25 * 60
            self.action_until = 0.0
        self.render()

    def finish_action(self) -> None:
        self.state = "idle"
        self.frame_index = 0
        self.frame_time = time.monotonic()
        self.next_auto_at = self.frame_time + random.uniform(60, 120)

    @staticmethod
    def day_period(hour: int) -> str:
        if hour < 7:
            return "night"
        if hour < 9:
            return "morning"
        if hour < 12:
            return "study"
        if hour < 14:
            return "noon"
        if hour < 18:
            return "study"
        if hour < 22:
            return "evening"
        return "late"

    def auto_action(self) -> None:
        local = datetime.now()
        period = self.day_period(local.hour)
        if getattr(self, "last_period", None) != period:
            self.routine_index = 0
            self.last_period = period
        if period == "night":
            wake = local.replace(hour=7, minute=0, second=0, microsecond=0)
            self.start_action("sleep", duration=max(60, (wake - local).total_seconds()))
            return
        routine = DAILY_ROUTINE[period]
        name, duration = routine[self.routine_index % len(routine)]
        self.routine_index = (self.routine_index + 1) % len(routine)
        # End at the next day-period boundary so a long action follows the clock.
        boundary_hour = next(h for h in (7, 9, 12, 14, 18, 22, 24) if h > local.hour)
        boundary = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0) if boundary_hour == 24 else local.replace(hour=boundary_hour, minute=0, second=0, microsecond=0)
        self.start_action(name, duration=min(duration, max(1, (boundary-local).total_seconds())))

    def begin_goodbye(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.state = "goodbye"
        self.frame_index = 0
        self.frame_time = time.monotonic()
        self.render()

    def tick(self) -> None:
        now = time.monotonic()
        if self.dragging:
            self.frame_index = (self.frame_index + 1) % len(self.frames["drag"])
            self.render()
            return
        if self.state == "goodbye":
            self.frame_index += 1
            if self.frame_index >= len(self.frames["goodbye"]):
                QApplication.quit()
                return
        elif self.state == "boot":
            self.frame_index += 1
            if self.frame_index >= len(self.frames["boot"]):
                self.start_action("wave")
                return
        elif self.state == "sleep":
            if now >= self.sleep_until and self.action_until == 0:
                self.action_until = now
                self.frame_index = 6
            elif self.action_until:
                self.frame_index += 1
                if self.frame_index >= 8:
                    self.finish_action()
            elif self.frame_index < 3:
                self.frame_index += 1
            elif now - self.frame_time >= 0.8:
                self.frame_index = 3 + (self.frame_index - 2) % 3
                self.frame_time = now
        elif self.state == "idle":
            # Hold the neutral pose so idle has no repeating head bob.
            self.frame_index = 0
            if now >= self.next_auto_at and not self.pressing and not self.menu.isVisible():
                self.auto_action()
        elif self.state.startswith("walk"):
            direction = 1 if self.state == "walk-right" else -1
            area = self.current_area()
            step = max(1, round(2 * self.scale)) * direction
            candidate = self.x() + step
            if candidate < area.left() or candidate + self.width() > area.right() + 1:
                self.finish_action()
            elif now >= self.action_until:
                self.finish_action()
            else:
                self.move(candidate, self.y())
                self.frame_index = (self.frame_index + 1) % len(self.frames[self.state])
        elif self.state in ("sit", "music", "working"):
            if self.action_until and now >= self.action_until:
                self.finish_action()
            else:
                self.frame_index = 0
        else:
            self.frame_index += 1
            if self.frame_index >= len(self.frames[self.state]):
                if self.action_until and now < self.action_until:
                    self.frame_index = 1 if self.state == "sit" else 0
                else:
                    self.finish_action()
        self.render()

    def chosen_frame(self) -> QPixmap:
        if self.state != "idle":
            return self.frames[self.state][self.frame_index]
        if self.follow_cursor:
            cursor = QCursor.pos()
            face = self.mapToGlobal(QPoint(round(self.width() * 0.5), round(self.height() * 0.38)))
            dx, dy = cursor.x() - face.x(), cursor.y() - face.y()
            distance = math.hypot(dx, dy)
            limit = (220 if self.gaze_active else 180) * self.scale
            now=time.monotonic();nearby=20*self.scale<distance<=limit
            if nearby and now>=self.gaze_rest_until:
                if not self.gaze_active:self.gaze_started=now
                self.gaze_active=now-self.gaze_started<2.8
                if not self.gaze_active:self.gaze_rest_until=now+random.uniform(45,90)
            else:
                if self.gaze_active:self.gaze_rest_until=now+random.uniform(45,90)
                self.gaze_active=False
            if self.gaze_active:
                dy = max(dy, -55 * self.scale)
                angle = math.degrees(math.atan2(dx, -dy)) % 360
                return self.look_frames[round(angle / 22.5) % 16]
        return self.frames["idle"][self.frame_index]

    def render(self) -> None:
        frame = self.chosen_frame()
        ratio=self.devicePixelRatioF()
        if self.state in ("sit", "sleep", "music"):
            if not hasattr(self, "reclining_sheet"):
                self.reclining_sheet = QPixmap(str(resource_path("reclining.png")))
            sheet = self.reclining_sheet
            half = sheet.width() // 2
            resting = sheet.copy(half if self.state == "sleep" else 0, 0, half, sheet.height())
            resting = resting.scaled(round(CELL_W*ratio), round(150*ratio), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
            resting.setDevicePixelRatio(ratio)
            canvas = QPixmap(round(CELL_W*ratio), round(CELL_H*ratio));canvas.setDevicePixelRatio(ratio)
            canvas.fill(Qt.GlobalColor.transparent)
            painter = QPainter(canvas)
            # A tiny, slow breathing motion stays anchored to the desktop.
            breath = math.sin(time.monotonic() * math.tau / 5.5) * 0.35
            painter.drawPixmap(QPointF((CELL_W - resting.width()/ratio) / 2,
                               CELL_H - resting.height()/ratio - 3 + breath), resting)
            if self.state == "music":
                painter.setPen(QPen(QColor("#9574be"), 2))
                painter.drawText(QPoint(156, 100), "♪")
            painter.end()
            frame = canvas
        elif self.state == "working":
            canvas = frame.copy()
            painter = QPainter(canvas)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#b79fac"), 1))
            painter.setBrush(QColor("#e8d9cf"))
            painter.drawRoundedRect(QRectF(26, 145, 140, 10), 4, 4)
            painter.setBrush(QColor("#fffaf0"))
            painter.drawRoundedRect(QRectF(65, 135, 63, 12), 2, 2)
            painter.drawLine(QPoint(96, 135), QPoint(96, 147))
            painter.end()
            frame = canvas
        self.display_pixmap = frame.scaled(round(self.width()*ratio),round(self.height()*ratio), Qt.AspectRatioMode.IgnoreAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation)
        self.display_pixmap.setDevicePixelRatio(ratio)
        mask=self.display_pixmap.scaled(self.size());mask.setDevicePixelRatio(1)
        self.setMask(mask.mask())
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.display_pixmap)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.menu.popup(event.globalPosition().toPoint())
        elif event.button() == Qt.MouseButton.LeftButton:
            self.pressing = True
            self.press_pos = event.globalPosition().toPoint()
            self.drag_offset = self.press_pos - self.pos()

    def mouseMoveEvent(self, event) -> None:
        if self.pressing and event.buttons() & Qt.MouseButton.LeftButton:
            point = event.globalPosition().toPoint()
            if not self.dragging and (point - self.press_pos).manhattanLength() > 7:
                self.dragging = True
                self.start_action("drag")
            if self.dragging:
                self.move(self.clamp_position(point - self.drag_offset))

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            was_dragging = self.dragging
            self.pressing = False
            self.dragging = False
            if was_dragging:
                self.start_action("stretch")
            elif event.position().y() < self.height() * .56:
                self.start_action("pat")
            else:
                self.start_action("wave")

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.pressing = False
            self.dragging = False
            self.start_action("wave")

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32":
            try:
                from ctypes import wintypes
                class MSG(ctypes.Structure):
                    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                                ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
                                ("time", wintypes.DWORD), ("pt", wintypes.POINT)]
                msg = MSG.from_address(int(message))
                if msg.message == 0x0011:  # WM_QUERYENDSESSION
                    self.begin_goodbye()
                    return True, 1
                if msg.message == 0x0016 and msg.wParam:  # WM_ENDSESSION
                    self.begin_goodbye()
                    return True, 0
            except (TypeError, ValueError):
                pass
        return super().nativeEvent(event_type, message)

    def save_config(self) -> None:
        if self.smoke_output is not None:
            return
        DATA.write_json('settings.json',{"x": self.x(), "y": self.y(), "scale": self.scale,
                                    "roaming": self.roaming, "follow_cursor": self.follow_cursor})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-check',action='store_true',help='Check startup and save a pet-only image inside the data folder')
    parser.add_argument('--no-opening',action='store_true',help='Start quietly when applying desktop preferences')
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("澜澜桌宠")
    app.setQuitOnLastWindowClosed(False)
    try:DATA.ensure(create=True)
    except (OSError,ValueError):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(None,'数据目录需要检查','请将程序放在可写的普通文件夹中。“数据”子文件夹应使用实际目录，请检查链接、目录联接或文件权限。')
        return 1
    lock = None
    smoke_path = DATA.path('startup-check.png') if args.self_check else None
    if smoke_path is None:
        DATA.ensure(create=True)
        lock = QLockFile(str(DATA.path('instance.lock')))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            return 0
    window = PetWindow(resource_path("spritesheet.png"), smoke_output=smoke_path)
    app.aboutToQuit.connect(window.save_config)
    from construction_intro import ConstructionOpening
    if args.no_opening:
        window.suppress_startup_greeting=True;window.last_tip=time.monotonic()
        window.state='idle';window.render();window.show()
    else:
        window.opening_overlay=ConstructionOpening(window)
        window.opening_overlay.show()
    if args.self_check:
        def capture_final():
            from PySide6.QtCore import QBuffer,QIODevice
            buffer=QBuffer();buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            window.grab().save(buffer,'PNG')
            DATA.write_bytes('startup-check.png',bytes(buffer.data()))
            QApplication.quit()
        QTimer.singleShot(round((ConstructionOpening.DURATION+.25)*1000), capture_final)
    return app.exec()


from lifestyle import install
PetWindow = install(PetWindow)
from context_modes import install as install_context
PetWindow = install_context(PetWindow)
from pet_chat import install as install_chat
PetWindow = install_chat(PetWindow)
from steward import install as install_steward
PetWindow = install_steward(PetWindow)

if __name__ == "__main__":
    raise SystemExit(main())
