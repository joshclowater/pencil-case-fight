"""Draws the effects of level 2 into Assets/_Project/Art/Effects: the ring of the whistle, a loose stroke of crayon, the shimmer of a
magnet and a puff of chalk dust.

    python3 Tools/Art/draw_effects.py            or with another folder behind it

Needs Python 3 with numpy and Pillow.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "Assets/_Project/Art/Effects")
rng = np.random.default_rng(11)  # The same grain every run.


def noise(h, w, cell, seed=0):
    """Soft random values from 0 to 1 with spots about this many pixels wide."""
    r = np.random.default_rng(seed + cell)
    small = Image.fromarray((r.random((h // cell + 3, w // cell + 3)) * 255).astype(np.uint8))
    return np.asarray(small.resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC), float)[:h, :w] / 255


def grain(h, w, seed=0):
    """How wax crayon sits on paper: thick in most places, with small bare specks."""
    return np.clip((0.55 * noise(h, w, 3, seed) + 0.3 * noise(h, w, 7, seed) + 0.25 * noise(h, w, 2, seed) - 0.30) * 5, 0, 1)


def over(under, color, a):
    """Lays one stroke on top of what is there. Straight alpha."""
    a = np.clip(a, 0, 1)[..., None]; below = under[..., 3:]
    both = a + below * (1 - a)
    under[..., :3] = (np.array(color, float) * a + under[..., :3] * below * (1 - a)) / np.maximum(both, 1e-6)
    under[..., 3:] = both


def save(name, rgba, soft=0.6):
    rgba = rgba.copy()
    empty = rgba[..., 3] < 0.002
    if (~empty).any():
        rgba[empty, :3] = rgba[~empty][:, :3].mean(0)  # No dark fringe where smaller copies blend in clear pixels.
    im = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8))
    im.filter(ImageFilter.GaussianBlur(soft)).save(OUT / (name + ".png"))


def whistle_ring(size=1024):
    """Many quick strokes around one middle, like in the mockup. The middle of the band is at 0.88 of the half width, where InkRing has it."""
    yy, xx = np.mgrid[0:size, 0:size]
    x, y = (xx + 0.5) / size * 2 - 1, 1 - (yy + 0.5) / size * 2
    r, a = np.hypot(x, y), np.arctan2(y, x)
    out = np.zeros((size, size, 4)); g = grain(size, size, 3)
    deep, mid, gold, pale = (0.80, 0.27, 0.04), (0.95, 0.47, 0.07), (1.0, 0.68, 0.16), (1.0, 0.88, 0.50)

    def stroke(at, wide, color, start, length, strength=1.0, wobble=0.004):
        p = rng.random(3) * 6.28
        path = at + wobble * (np.sin(a * 3 + p[0]) + 0.6 * np.sin(a * 7 + p[1]) + 0.3 * np.sin(a * 17 + p[2]))
        along = np.mod(a - start, 2 * np.pi) / length
        ends = np.clip(np.minimum(along, 1 - along) * length * 9, 0, 1) if length < 6.2 else 1.0
        thick = wide * (0.35 + 0.65 * ends) * (0.9 + 0.2 * noise(size, size, 40, int(p[0] * 100)))
        over(out, color, np.clip((thick - np.abs(r - path)) * size * 0.35, 0, 1) * (along <= 1) * np.minimum(ends * 3, 1) * (0.45 + 0.55 * g) * np.clip(g * 2.2, 0, 1) * strength)

    stroke(0.882, 0.050, deep, 0, 6.2832, 0.95); stroke(0.880, 0.036, mid, 0, 6.2832)
    for i in range(26):  # The band itself: long strokes that overlap.
        stroke(0.88 + rng.uniform(-0.042, 0.042), rng.uniform(0.007, 0.013), [mid, gold, deep, gold][i % 4], rng.uniform(0, 6.28), rng.uniform(0.7, 2.0))
    for i in range(9):
        stroke(0.885 + rng.uniform(-0.018, 0.018), rng.uniform(0.004, 0.007), pale, rng.uniform(0, 6.28), rng.uniform(0.35, 0.9))
    for i in range(15):  # Echoes inside it and a few outside.
        stroke(rng.uniform(0.74, 0.825), rng.uniform(0.004, 0.0075), [mid, gold][i % 2], rng.uniform(0, 6.28), rng.uniform(0.3, 1.1), 0.85)
    for i in range(9):
        stroke(rng.uniform(0.935, 0.965), rng.uniform(0.004, 0.006), [mid, gold][i % 2], rng.uniform(0, 6.28), rng.uniform(0.2, 0.6), 0.9)
    save("WhistleRing", out)


def crayon_stroke(w=256, h=64):
    yy, xx = np.mgrid[0:h, 0:w]
    x, y = (xx + 0.5) / w, (yy + 0.5) / h * 2 - 1
    out = np.zeros((h, w, 4)); g = grain(h, w, 5)
    bow = 0.16 * np.sin(x * 3.0 + 0.2) - 0.1
    thick = 0.62 * np.clip(np.minimum(x * 7, (1 - x) * 2.6), 0, 1) ** 0.6 * (0.9 + 0.2 * noise(h, w, 18, 2))
    over(out, (1, 1, 1), np.clip((thick - np.abs(y - bow)) * 9, 0, 1) * np.clip(g * 2.4, 0, 1) * (0.6 + 0.4 * g))
    save("CrayonStroke", out, 0.5)


def magnet_arc(w=512, h=128):
    """A piece of a ring around the magnet, seen from above: it reaches from one side of the picture to the other and bulges away
    from the magnet, which is below the picture. Bright like polished metal, with a dark edge so that it shows on a pale floor."""
    yy, xx = np.mgrid[0:h, 0:w]
    x, v = (xx + 0.5) / w * 2 - 1, 1 - (yy + 0.5) / h
    path = 0.80 - 0.56 * x * x
    d = np.abs(v - path) / np.sqrt(1 + (1.12 * x * h * 2 / w) ** 2)
    ends = np.clip((1 - np.abs(x)) * 9, 0, 1) ** 0.7
    out = np.zeros((h, w, 4))
    over(out, (0.75, 0.86, 1.0), np.exp(-(d / 0.085) ** 2) * 0.35 * ends)
    over(out, (0.20, 0.27, 0.38), np.clip((0.100 * ends - d) * 34, 0, 1) * 0.75 * ends)
    over(out, (0.80, 0.87, 0.95), np.clip((0.068 * ends - d) * 40, 0, 1) * ends)
    glint = 0.35 + 0.65 * np.clip(np.sin(x * 9 + 1) * 0.5 + np.sin(x * 23) * 0.3 + 0.5, 0, 1)
    over(out, (1, 1, 1), np.clip((0.036 * ends - d) * 60, 0, 1) * glint * ends)
    save("MagnetArc", out, 0.4)


def chalk_dust(size=256):
    """Soft and powdery, a little darker below, so that it still shows against pale metal."""
    yy, xx = np.mgrid[0:size, 0:size]
    x, y = (xx + 0.5) / size * 2 - 1, 1 - (yy + 0.5) / size * 2
    a = np.zeros((size, size))
    for cx, cy, r in ((0, -0.05, 0.62), (-0.38, -0.15, 0.42), (0.40, -0.12, 0.40), (-0.14, 0.30, 0.42), (0.24, 0.24, 0.38)):
        a = np.maximum(a, np.clip(1.25 - np.hypot(x - cx, y - cy) / r, 0, 1))
    cloud = 0.6 * noise(size, size, 34, 4) + 0.4 * noise(size, size, 15, 4)
    a = np.clip(a * 1.5 - 0.5 * cloud, 0, 1) * (0.82 + 0.18 * noise(size, size, 2, 4)) * np.clip((1 - np.maximum(np.abs(x), np.abs(y))) * 8, 0, 1)
    light = np.clip(0.90 + 0.22 * y + 0.16 * (cloud - 0.5), 0.70, 1)
    out = np.dstack([light, light * 0.99, light * 0.97, a * 0.95])
    save("ChalkDust", out, 0.8)


whistle_ring(); crayon_stroke(); magnet_arc(); chalk_dust()
