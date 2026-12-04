"""Cyber emblem gathering into the human desktop companion."""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget


def asset_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


class BootOverlay(QWidget):
    DURATION = 6.3

    def __init__(self, pet: QWidget):
        super().__init__()
        self.pet = pet
        self.sigil = QPixmap(str(asset_path("cyber_icon.png")))
        self.wire_dashed = QPixmap(str(asset_path("sigil_wire_dashed.png")))
        self.wire_solid = QPixmap(str(asset_path("sigil_wire_solid.png")))
        self.wire_glow = QPixmap(str(asset_path("sigil_wire_glow.png")))
        self.full = QPixmap(str(asset_path("boot_full.png")))
        self.fragments = json.loads(asset_path("intro_particles.json").read_text(encoding="utf-8"))
        if any(image.isNull() for image in
               (self.sigil, self.wire_dashed, self.wire_solid, self.wire_glow, self.full)):
            raise RuntimeError("开场素材缺失或损坏")
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.started = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.advance)
        self.timer.start()

    @staticmethod
    def ease(value: float) -> float:
        value = max(0.0, min(1.0, value))
        return value * value * (3 - 2 * value)

    def advance(self) -> None:
        if time.monotonic() - self.started >= self.DURATION:
            self.timer.stop()
            self.pet.state = "idle"
            self.pet.frame_index = 0
            self.pet.start_action("wave")
            self.pet.show()
            self.pet.raise_()
            self.pet.timer.start()
            self.hide()
            self.deleteLater()
        else:
            self.update()

    @staticmethod
    def draw_image(painter: QPainter, image: QPixmap,
                   x: float, y: float, height: float, opacity: float = 1.0) -> None:
        width = height * image.width() / image.height()
        painter.setOpacity(opacity)
        painter.drawPixmap(QRectF(x - width / 2, y - height / 2,
                                  width, height), image, QRectF(image.rect()))

    def draw_wire(self, painter: QPainter, image: QPixmap,
                  x: float, y: float, height: float, reveal: float, opacity: float) -> None:
        painter.save()
        width = height * image.width() / image.height()
        painter.setClipRect(QRectF(x - width / 2, y - height / 2,
                                   width, height * reveal))
        self.draw_image(painter, image, x, y, height, opacity)
        painter.restore()

    def draw_hud(self, painter: QPainter, x: float, y: float,
                 screen_h: float, t: float, opacity: float) -> None:
        painter.save()
        painter.setOpacity(opacity)
        outer = screen_h * .37
        inner = screen_h * .30
        painter.setPen(QPen(QColor(111, 226, 255, 150), 2, Qt.PenStyle.DashLine))
        painter.drawArc(QRectF(x - outer, y - outer, outer * 2, outer * 2),
                        int((95 - t * 25) * 16), 225 * 16)
        painter.setPen(QPen(QColor(177, 139, 255, 125), 1.5, Qt.PenStyle.DotLine))
        painter.drawArc(QRectF(x - inner, y - inner, inner * 2, inner * 2),
                        int((-60 + t * 38) * 16), 190 * 16)
        painter.restore()

    def draw_fragments(self, painter: QPainter, x: float, y: float,
                       screen_h: float, icon_h: float, t: float) -> None:
        human_h = screen_h * .72
        human_w = human_h * self.full.width() / self.full.height()
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for index, (sx, sy, tx, ty, delay, size, phase) in enumerate(self.fragments):
            local = self.ease((t - 2.6 - delay) / 1.45)
            if not 0 < local < 1:
                continue
            x0, y0 = x + sx * icon_h, y + sy * icon_h
            x1, y1 = x + tx * human_w, y + ty * human_h
            swirl = screen_h * .13 * math.sin(local * math.pi)
            angle = phase + local * 3.4
            px = x0 + (x1 - x0) * local + swirl * math.cos(angle)
            py = y0 + (y1 - y0) * local + swirl * math.sin(angle)
            opacity = self.ease((t - 2.6 - delay) / .18)
            opacity *= 1 - self.ease((local - .76) / .24)
            painter.setOpacity(opacity * .95)
            painter.setBrush(QColor(146, 233, 255) if index % 3 else QColor(202, 165, 255))
            radius = size * screen_h / 960
            painter.drawEllipse(QRectF(px - radius, py - radius,
                                       radius * 2, radius * 2))
        painter.restore()

    def paintEvent(self, _event) -> None:
        t = time.monotonic() - self.started
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        x, y = self.width() / 2, self.height() / 2
        screen_h = self.height()
        if t < 4.9:
            halo_alpha = int(115 * min(1.0, t / .45)
                             * (1 - self.ease((t - 4.45) / .45)))
            radius = screen_h * .46
            halo = QRadialGradient(x, y, radius)
            halo.setColorAt(0, QColor(12, 18, 42, halo_alpha))
            halo.setColorAt(1, QColor(12, 18, 42, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(QRectF(x - radius, y - radius,
                                       radius * 2, radius * 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
        icon_h = screen_h * .68
        if t < 3.1:
            self.draw_hud(painter, x, y, screen_h, t,
                          min(1.0, t / .35) * (1 - self.ease((t - 2.7) / .4)))
        if t < .2:
            self.draw_image(painter, self.wire_glow, x, y,
                            icon_h, t / .2 * .5)
        elif t < 1.55:
            progress = self.ease((t - .2) / 1.35)
            self.draw_wire(painter, self.wire_glow, x, y,
                           icon_h, progress, .65)
            self.draw_wire(painter, self.wire_dashed, x, y,
                           icon_h, progress, 1.0)
            if .03 < progress < .98:
                scan_y = y - icon_h / 2 + icon_h * progress
                painter.setOpacity(.55)
                painter.setPen(QPen(QColor(129, 237, 255), 2))
                painter.drawLine(int(x - icon_h * .24), int(scan_y),
                                 int(x + icon_h * .24), int(scan_y))
                painter.setOpacity(1)
        elif t < 2.3:
            progress = self.ease((t - 1.55) / .75)
            self.draw_image(painter, self.wire_glow, x, y,
                            icon_h, .55 + .2 * math.sin(t * 15))
            self.draw_image(painter, self.wire_dashed, x, y,
                            icon_h, 1 - progress)
            self.draw_image(painter, self.wire_solid, x, y,
                            icon_h, .45 + .55 * progress)
            self.draw_image(painter, self.sigil, x, y,
                            icon_h, self.ease((progress - .45) / .55))
        elif t < 2.6:
            self.draw_image(painter, self.wire_glow, x, y, icon_h, .65)
            self.draw_image(painter, self.sigil, x, y,
                            icon_h * (1 + .02 * math.sin((t - 2.3) * 12)))
        elif t < 4.7:
            fade = 1 - self.ease((t - 2.6) / 1.05)
            self.draw_image(painter, self.wire_glow, x, y,
                            icon_h, .5 * fade)
            self.draw_image(painter, self.wire_solid, x, y,
                            icon_h, .55 * fade)
            self.draw_image(painter, self.sigil, x, y,
                            icon_h * (1 + .09 * self.ease((t - 2.6) / 2.1)), fade)
            self.draw_image(painter, self.full, x, y,
                            screen_h * .72, self.ease((t - 3.35) / 1.1))
            self.draw_fragments(painter, x, y, screen_h, icon_h, t)
        elif t < 5.0:
            bob = screen_h * .008 * math.sin((t - 4.7) / .3 * math.pi)
            self.draw_image(painter, self.full, x, y - bob, screen_h * .72)
        else:
            progress = self.ease((t - 5.0) / 1.3)
            target = self.pet.frameGeometry().center() - self.geometry().topLeft()
            px = x + (target.x() - x) * progress
            py = y + (target.y() - y) * progress
            height = screen_h * .72 + (self.pet.height() * .94 - screen_h * .72) * progress
            self.draw_image(painter, self.full, px, py, height)
