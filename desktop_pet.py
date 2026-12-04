"""澜澜 desktop pet for Windows, using the approved 11-row sprite sheet."""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QSystemTrayIcon, QWidget


CELL_W, CELL_H = 192, 208
APP_TITLE = "GPT卓宠"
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


def seconds_since_input() -> float:
    if sys.platform != "win32":
        return 0.0
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    ticks = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
    return ((ticks - info.dwTime) & 0xFFFFFFFF) / 1000.0


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


def config_path() -> Path:
    local = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    return local / "IconGatherDesktopPet" / "settings.json"


def load_config() -> dict:
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


from intro import BootOverlay


class PetWindow(QWidget):
    def __init__(self, atlas_path: Path, *, smoke_output: Path | None = None,
                 name_override: str | None = None):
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
        self.pet_name = (name_override or self.config.get("name") or "澜澜").strip()[:24] or "澜澜"
        self.scale = float(self.config.get("scale", 1.0))
        if self.scale not in (0.75, 1.0, 1.25, 1.5):
            self.scale = 1.0
        self.roaming = bool(self.config.get("roaming", True))
        self.follow_cursor = bool(self.config.get("follow_cursor", True))
        self.state = "boot"
        self.frame_index = 0
        self.frame_time = time.monotonic()
        self.action_until = 0.0
        self.sleep_min_until = 0.0
        self.next_auto_at = time.monotonic() + random.uniform(20, 35)
        self.dragging = False
        self.pressing = False
        self.press_pos = QPoint()
        self.drag_offset = QPoint()
        self.gaze_active = False
        self.closing = False
        self.display_pixmap = self.frames["boot"][0]
        self.smoke_output = smoke_output

        self.setWindowTitle(f"{APP_TITLE} · {self.pet_name}")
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
        self.tray = QSystemTrayIcon(QIcon(str(resource_path("cyber_icon.ico"))), self)
        self.tray.setToolTip(f"{APP_TITLE} · {self.pet_name}")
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
        menu.addAction("修改名字…", self.rename_pet)
        menu.addSeparator()
        for label, state in (("挥挥手", "wave"), ("摸摸头", "pat"),
                             ("坐一会儿", "sit"), ("睡一会儿", "sleep"),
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

    def rename_pet(self) -> None:
        name, accepted = QInputDialog.getText(self, "修改桌宠名字", "名字：", text=self.pet_name)
        if accepted and name.strip():
            self.pet_name = name.strip()[:24]
            self.setWindowTitle(f"{APP_TITLE} · {self.pet_name}")
            self.tray.setToolTip(f"{APP_TITLE} · {self.pet_name}")
            self.save_config()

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
                duration = 12.0
            elif name == "sleep":
                duration = 20.0 if manual else 30.0
            else:
                duration = 0.0
        self.action_until = self.frame_time + duration if duration else 0.0
        self.sleep_min_until = self.frame_time + 20 if name == "sleep" and manual else self.frame_time
        self.render()

    def finish_action(self) -> None:
        self.state = "idle"
        self.frame_index = 0
        self.frame_time = time.monotonic()
        self.next_auto_at = self.frame_time + random.uniform(18, 35)

    @staticmethod
    def time_block() -> str:
        """Return a simple daily routine block; automatic actions follow this clock."""
        hour = datetime.now().hour
        if 0 <= hour < 7:
            return "night"
        if 7 <= hour < 9:
            return "morning"
        if 9 <= hour < 12 or 14 <= hour < 18:
            return "work"
        if 12 <= hour < 14:
            return "noon"
        if 18 <= hour < 22:
            return "evening"
        return "late"

    def routine_choices(self) -> list[str]:
        """Choose actions from the time of day, independent of keyboard or mouse input."""
        routines = {
            "night": ["sleep"] * 5 + ["sit"],
            "morning": ["wave"] * 3 + ["stretch"] * 2 + ["sit", "walk-left", "walk-right"],
            "work": ["working"] * 4 + ["review"] * 2 + ["stretch", "sit"],
            "noon": ["music"] * 3 + ["sit"] * 2 + ["fish", "stretch"],
            "evening": ["fish"] * 3 + ["music"] * 2 + ["wave", "walk-left", "walk-right"],
            "late": ["sleep"] * 3 + ["fish", "music", "sit"],
        }
        choices = list(routines[self.time_block()])
        if not self.roaming:
            choices = [name for name in choices if not name.startswith("walk")] or ["sit"]
        return choices

    def auto_action(self) -> None:
        name = random.choice(self.routine_choices())
        duration = random.uniform(8, 14) if name in ("fish", "working", "music", "sit", "review") else None
        if name == "sleep":
            duration = random.uniform(24, 40)
        self.start_action(name, duration=duration)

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
            if self.action_until and now >= self.action_until:
                self.finish_action()
            elif self.frame_index < 3:
                self.frame_index += 1
            elif now - self.frame_time >= 0.8:
                self.frame_index = 3 + (self.frame_index - 2) % 3
                self.frame_time = now
        elif self.state == "idle":
            # Keep a quiet standing pose; only change expression occasionally.
            if now - self.frame_time >= 1.4:
                self.frame_index = 1 if self.frame_index == 0 else 0
                self.frame_time = now
            if now >= self.next_auto_at:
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
            self.gaze_active = 20 * self.scale < distance <= limit
            if self.gaze_active:
                dy = max(dy, -55 * self.scale)
                angle = math.degrees(math.atan2(dx, -dy)) % 360
                return self.look_frames[round(angle / 22.5) % 16]
        return self.frames["idle"][self.frame_index]

    def render(self) -> None:
        frame = self.chosen_frame()
        character = frame.scaled(self.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        if self.state == "sit":
            # A small, quiet reading-chair silhouette sits behind the character.
            composite = QPixmap(self.size())
            composite.fill(Qt.GlobalColor.transparent)
            chair = QPainter(composite)
            s = self.scale
            chair.setPen(QPen(QColor("#8b72c6"), max(1, round(2 * s))) )
            chair.setBrush(QColor(95, 75, 145, 225))
            chair.drawRoundedRect(round(22 * s), round(72 * s), round(148 * s), round(100 * s),
                                  round(18 * s), round(18 * s))
            chair.setBrush(QColor(130, 105, 185, 235))
            chair.drawRoundedRect(round(15 * s), round(132 * s), round(162 * s), round(42 * s),
                                  round(16 * s), round(16 * s))
            chair.setPen(QPen(QColor("#6d579f"), max(1, round(3 * s))))
            chair.drawLine(round(35 * s), round(170 * s), round(28 * s), round(202 * s))
            chair.drawLine(round(157 * s), round(170 * s), round(164 * s), round(202 * s))
            chair.end()
            painter = QPainter(composite)
            painter.drawPixmap(0, 0, character)
            painter.end()
            self.display_pixmap = composite
        else:
            self.display_pixmap = character
        self.setMask(self.display_pixmap.mask())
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
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"x": self.x(), "y": self.y(), "scale": self.scale,
                                    "roaming": self.roaming, "follow_cursor": self.follow_cursor,
                                    "name": self.pet_name},
                                   ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", help="桌宠显示名称；也可从右键菜单修改")
    parser.add_argument("--smoke-output", type=Path, help="Capture the large opening frame")
    parser.add_argument("--smoke-final-output", type=Path, help="Capture the pet after the opening")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_TITLE)
    app.setQuitOnLastWindowClosed(False)
    lock = None
    smoke_path = args.smoke_output or args.smoke_final_output
    if smoke_path is None:
        path = config_path().parent
        path.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(path / "instance.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            return 0
    window = PetWindow(resource_path("spritesheet.png"), smoke_output=smoke_path,
                       name_override=args.name)
    app.aboutToQuit.connect(window.save_config)
    window.timer.stop()
    overlay = BootOverlay(window)
    window.boot_overlay = overlay
    overlay.show()
    if args.smoke_output:
        def capture_intro():
            args.smoke_output.parent.mkdir(parents=True, exist_ok=True)
            overlay.grab().save(str(args.smoke_output))
            if not args.smoke_final_output:
                QApplication.quit()
        QTimer.singleShot(3700, capture_intro)
    if args.smoke_final_output:
        def capture_final():
            args.smoke_final_output.parent.mkdir(parents=True, exist_ok=True)
            window.grab().save(str(args.smoke_final_output))
            QApplication.quit()
        QTimer.singleShot(7200, capture_final)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

