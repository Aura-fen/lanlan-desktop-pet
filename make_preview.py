"""Render a silent, clean-background preview of the real Qt opening animation."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import imageio.v2 as imageio
from PIL import Image, ImageDraw
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from desktop_pet import PetWindow, resource_path
from intro import BootOverlay


def to_pil(pixmap):
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    return Image.frombuffer("RGBA", (image.width(), image.height()),
                            bytes(image.bits()), "raw", "BGRA", image.bytesPerLine(), 1).copy()


def main() -> None:
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("preview")
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    pet = PetWindow(resource_path("spritesheet.png"), smoke_output=output / "test.png")
    pet.timer.stop()
    pet.move(1690, 835)
    overlay = BootOverlay(pet)
    overlay.timer.stop()
    overlay.setGeometry(0, 0, 1920, 1080)
    background = Image.new("RGB", (1280, 720), (9, 13, 28))
    draw = ImageDraw.Draw(background)
    for x in range(0, 1280, 80):
        draw.line((x, 0, x, 720), fill=(17, 23, 42), width=1)
    for y in range(0, 720, 80):
        draw.line((0, y, 1280, y), fill=(17, 23, 42), width=1)
    video = imageio.get_writer(str(output / "演示视频_无声.mp4"), fps=24,
                               codec="libx264", quality=8, pixelformat="yuv420p")
    gif_frames = []
    try:
        for frame in range(168):
            t = frame / 24
            overlay.started = time.monotonic() - min(t, 6.28)
            overlay.repaint()
            image = to_pil(overlay.grab()).resize((1280, 720), Image.Resampling.LANCZOS)
            composed = background.copy()
            composed.paste(image, (0, 0), image)
            if t >= 6.28:
                pet.state = "wave"
                pet.render()
                pet_image = to_pil(pet.grab())
                pet_image = pet_image.resize((round(pet_image.width * 2 / 3),
                                              round(pet_image.height * 2 / 3)), Image.Resampling.LANCZOS)
                composed.paste(pet_image, (1125, 550), pet_image)
            video.append_data(__import__("numpy").asarray(composed))
            if frame % 4 == 0:
                gif_frames.append(composed.resize((960, 540), Image.Resampling.LANCZOS))
    finally:
        video.close()
        overlay.close()
        pet.tray.hide()
        pet.close()
        app.quit()
    gif_frames[0].save(output / "预览.gif", save_all=True,
                       append_images=gif_frames[1:], duration=167, loop=0,
                       optimize=True)


if __name__ == "__main__":
    main()
