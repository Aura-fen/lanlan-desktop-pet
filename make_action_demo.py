from __future__ import annotations

import subprocess
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "GitHub源码"
OUT = ROOT / "GPT卓宠_动作简要展示.mp4"
W, H, FPS = 1280, 720, 24
CELL_W, CELL_H = 192, 208
FONT = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 42)
SMALL = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)

atlas = Image.open(SRC / "assets/spritesheet.png").convert("RGBA")
extras = Image.open(SRC / "assets/desktop_extras.png").convert("RGBA")
actions = [
    ("挥手", atlas, 3, 4),
    ("认真干活", atlas, 7, 6),
    ("听音乐", extras, 4, 6),
    ("摸鱼", extras, 3, 6),
    ("睡觉", extras, 2, 8),
]


def frame(t: float) -> bytes:
    idx = min(len(actions) - 1, int(t // 2.4))
    label, sheet, row, count = actions[idx]
    n = int(t * 5) % count
    sprite = sheet.crop((n * CELL_W, row * CELL_H, (n + 1) * CELL_W, (row + 1) * CELL_H))
    sprite = sprite.resize((384, 416), Image.Resampling.LANCZOS)
    image = Image.new("RGB", (W, H), "#11182d")
    draw = ImageDraw.Draw(image)
    draw.line((80, 120, W - 80, 120), fill="#33466f", width=2)
    draw.text((80, 55), "GPT卓宠 · 动作展示", font=FONT, fill="#f1efff")
    draw.text((W - 270, 70), "Windows 桌面精灵", font=SMALL, fill="#a6b6dc")
    x, y = (W - sprite.width) // 2, 175
    image.paste(sprite, (x, y), sprite)
    box = (W // 2 - 170, 620, W // 2 + 170, 678)
    draw.rounded_rectangle(box, radius=12, fill="#293c68", outline="#8ca9e4", width=2)
    text_box = draw.textbbox((0, 0), label, font=FONT)
    draw.text((W // 2 - (text_box[2] - text_box[0]) // 2, 625), label, font=FONT, fill="#ffffff")
    return image.tobytes()


def main() -> None:
    ffmpeg = get_ffmpeg_exe()
    proc = subprocess.Popen([
        ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(OUT)], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(12 * FPS):
        proc.stdin.write(frame(i / FPS))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Video encoding failed")
    print(OUT)


if __name__ == "__main__":
    main()

