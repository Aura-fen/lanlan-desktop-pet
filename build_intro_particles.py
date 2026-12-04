"""Map cyber emblem fragments to the human character."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"


def sample_points(path: Path, count: int, threshold: int, seed: int):
    image = Image.open(path).convert("RGBA")
    alpha = np.asarray(image.getchannel("A"))
    yy, xx = np.nonzero(alpha > threshold)
    rng = np.random.default_rng(seed)
    chosen = rng.choice(len(xx), size=count, replace=len(xx) < count)
    return np.column_stack(((xx[chosen] + .5) / image.width - .5,
                            (yy[chosen] + .5) / image.height - .5))


def main():
    count = 260
    starts = sample_points(ASSETS / "sigil_wire_solid.png", count, 80, 310)
    ends = sample_points(ASSETS / "boot_full.png", count, 170, 311)
    rng = np.random.default_rng(312)
    order = rng.permutation(count)
    entries = []
    for i, target in enumerate(order):
        sx, sy = starts[i]
        tx, ty = ends[target]
        entries.append([round(float(v), 5) for v in
                        (sx, sy, tx, ty,
                         rng.uniform(0, .4), rng.uniform(1.4, 3.5),
                         rng.uniform(0, 2 * np.pi))])
    path = ASSETS / "intro_particles.json"
    path.write_text(json.dumps(entries, separators=(",", ":")), encoding="utf-8")
    print(path, len(entries))


if __name__ == "__main__":
    main()
