#!/usr/bin/env python3
"""The hand of the opening scene, cut out of a real photograph.

    python3 Tools/Art/intro/hand.py        writes Hand, HandEmpty and HandShadow into Art/Intro
    (first: blender -b --factory-startup -P Tools/Art/intro/sleeve.py, which makes the sleeve)

Hand.jpg is a part of https://unsplash.com/photos/V4EOZj7g1gw by Neven Krcmarek, free to use under the Unsplash licence. The dark table
is taken away, the pencil becomes the magic one (gold paint, graphite, a pink rubber) with the fingers' real shadows still on it, and a
sleeve goes over the arm where the photograph ends. HandEmpty is the same hand after it has let go. Needs Python 3 with numpy and Pillow.

The finished picture is WIDE units of the game across and high, and the point of the pencil is at TIP (see IntroView.cs).
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "Assets/_Project/Art/Intro"
WIDE, TIP, SIZE = 11.0, (1.2, 1.0), 2048  # The same as in IntroView and sleeve.py.
SCALE = 520.0                              # Pixels of the photograph for one unit. It makes the hand as small as a child's.
POINT = (107.0, 376.0)

"""The pencil in the photograph: everything of it that no finger covers, its axis, and half of its width."""
SEEN = [(104, 366), (118, 361), (138, 359), (180, 355), (286, 373), (300, 384), (320, 390), (345, 395), (386, 399), (1255, 551), (1330, 564), (1368, 571), (1386, 588), (1387, 610), (1374, 633), (1355, 642), (1240, 619),
        (440, 467), (410, 441), (385, 423), (360, 411), (335, 406), (315, 407), (295, 414), (284, 425), (278, 435), (170, 414), (145, 403), (126, 394), (106, 388)]
A, B, HALF = np.float32((286, 404.5)), np.float32((1248, 585)), 32.0


def blur(a, r):
    """Three box blurs in both directions, which is as good as a soft lens."""
    n = max(1, int(round(r * 0.95))); a = a.astype(np.float32)
    for axis in (0, 1):
        for _ in range(3):
            p = np.pad(a, [(n + 1, n) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge"); c = np.cumsum(p, axis, dtype=np.float64)
            hi, lo = [slice(None)] * a.ndim, [slice(None)] * a.ndim; hi[axis], lo[axis] = slice(2 * n + 1, None), slice(None, -2 * n - 1)
            a = ((c[tuple(hi)] - c[tuple(lo)]) / (2 * n + 1)).astype(np.float32)
    return a


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def inside(shape, points):
    k = 4; m = Image.new("L", (shape[1] * k, shape[0] * k)); ImageDraw.Draw(m).polygon([(x * k, y * k) for x, y in points], fill=255)
    return np.asarray(m.resize((shape[1], shape[0]), Image.BOX)).astype(np.float32) / 255


def reach(seed, open_):
    """Everything open that can be reached from the seeds."""
    while True:
        before = seed.sum()
        for axis in (0, 1):
            for back in (False, True):
                s = np.flip(seed, axis) if back else seed; o = np.flip(open_, axis) if back else open_
                run = np.cumsum(~o, axis); top = np.maximum.accumulate(np.where(s, run, -1), axis); s = o & (top == run) | s
                seed = np.flip(s, axis) if back else s
        if seed.sum() == before: return seed


def solid(rgb):
    """How much every pixel belongs to the hand. The table is dark and grey, and even the darkest gap between two fingers is red."""
    r, b = blur(rgb[..., 0], 2), blur(rgb[..., 2], 2); lum = blur(rgb.mean(2), 1)
    m = np.maximum(ramp(lum, 0.30, 0.46), ramp(r - b, 0.06, 0.13))
    small = m[::4, ::4]; seed = np.zeros(small.shape, bool); seed[0] = seed[:, 0] = True; seed[:, -1] = small[:, -1] < 0.3; seed[620 // 4, 660 // 4] = True
    out = reach(seed & (small < 0.55), small < 0.55); out = np.kron(out, np.ones((4, 4), bool))[:rgb.shape[0], :rgb.shape[1]]
    out = np.pad(out, [(0, rgb.shape[0] - out.shape[0]), (0, rgb.shape[1] - out.shape[1])], mode="edge")
    near = blur(out.astype(np.float32), 5) > 0.02  # Only along the edge may anything be see-through.
    sure = blur((~out & (blur((m > 0.9).astype(np.float32), 6) > 0.9)).astype(np.float32), 5) > 0.02  # Specks far from the hand are table.
    return ramp(np.where(near, m, 1.0) * sure, 0.25, 0.95)  # A hair's breadth inside, where no dark table shines through.


def along(shape):
    d = (B - A) / np.hypot(*(B - A)); y, x = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
    return (x - A[0]) * d[0] + (y - A[1]) * d[1], -(x - A[0]) * d[1] + (y - A[1]) * d[0]


def sample(a, x, y):
    x, y = np.clip(x, 0, a.shape[1] - 1.01), np.clip(y, 0, a.shape[0] - 1.01); i, j = x.astype(int), y.astype(int); u, v = (x - i)[..., None], (y - j)[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def gold(rgb):
    """The same pencil in new colours. Its print goes away because every row is smoothed along the pencil; light and shadow stay."""
    s, t = along(rgb.shape[:2]); d = (B - A) / np.hypot(*(B - A)); S, T = np.arange(-190, 1120, dtype=np.float32), np.arange(-HALF - 6, HALF + 7, dtype=np.float32)
    gs, gt = np.meshgrid(S, T, indexing="ij"); strip = sample(rgb, A[0] + gs * d[0] - gt * d[1], A[1] + gs * d[1] + gt * d[0]).mean(2)
    n = 90; pad = np.pad(strip, [(n, n), (0, 0)], mode="edge"); calm = np.stack([np.median(pad[i:i + 2 * n + 1:5], 0) for i in range(len(S))])
    # The shadows of the fingers are short, so close to the grip the print-free light is taken from a smaller stretch.
    m = 12; pad = np.pad(strip, [(m, m), (0, 0)], mode="edge"); local = np.stack([np.median(pad[i:i + 2 * m + 1], 0) for i in range(len(S))]); k = ramp(S, 60, 130)[:, None] * (1 - ramp(S, 985, 1000)[:, None])
    light = np.where(S[:, None] < 985, local * (1 - k) + np.minimum(calm, local * 1.04) * k, local); light = blur(light, 1.2)
    shine = sample(light[..., None], t + HALF + 6, s + 190)[..., 0]
    body = np.stack([1.02 * shine ** 0.80, 0.735 * shine ** 1.05, 0.13 * shine ** 1.5], 2) * 1.12 + np.clip(shine - 0.80, 0, 1)[..., None] * 1.4
    wood = rgb * np.float32((1.03, 0.97, 0.86)); lead = np.clip(rgb.mean(2, keepdims=True) * 0.75, 0, 1) * np.float32((0.62, 0.60, 0.66))
    cap = rgb.mean(2); pink = np.stack([0.52 + 0.95 * cap, 0.20 + 0.95 * cap, 0.24 + 0.95 * cap], 2)
    ring = (0.55 + 0.9 * np.clip(cap, 0, 1)) * (0.86 + 0.14 * np.cos((s - 990) * 2 * np.pi / 13)) * (1.05 - 0.55 * np.abs(t + 7) / HALF); steel = np.repeat(ring[..., None], 3, 2) * np.float32((0.92, 0.91, 0.88))
    edge = s + 5 * np.cos(t * 2 * np.pi / 21)  # Paint ends in little arches where the sharpener stopped.
    out = lead + (wood - lead) * ramp(s, -163, -157)[..., None]; out = out + (body - out) * ramp(edge, -106, -101)[..., None]
    out = out + (steel - out) * ramp(s, 966, 969)[..., None]; out = out + (pink - out) * ramp(s, 1024, 1027)[..., None]
    return np.clip(out, 0, 1)


def let_go(rgb, a):
    """Fills in what the pencil covered: what is above and below it, carried on towards the middle."""
    s, t = along(rgb.shape[:2]); d = (B - A) / np.hypot(*(B - A)); wide = HALF + 7; k = ramp(t, -wide, wide)[..., None]
    yy, xx = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]].astype(np.float32); up, down = t + wide, wide - t; all4 = np.dstack([rgb, a])
    hi = sample(all4, xx + d[1] * up * 1.6, yy - d[0] * up * 1.6); lo = sample(all4, xx - d[1] * down * 1.6, yy + d[0] * down * 1.6)
    return hi * (1 - k) + lo * k


def lay(pixels, x0, y0):
    """Puts the photograph into the finished picture, at its final size."""
    k = SIZE / WIDE / SCALE; w, h = int(round(pixels.shape[1] * k)), int(round(pixels.shape[0] * k)); out = np.zeros((SIZE, SIZE, 4), np.float32)
    flat = pixels.copy(); flat[..., :3] *= flat[..., 3:]  # Or the dark table would creep back in along the edges.
    small = np.dstack([np.asarray(Image.fromarray(flat[..., c]).resize((w, h), Image.BOX if k < 0.5 else Image.LANCZOS)) for c in range(4)])
    x, y = int(round(TIP[0] * SIZE / WIDE - x0 * k)), int(round(TIP[1] * SIZE / WIDE - y0 * k)); u, v = max(0, -x), max(0, -y)
    part = small[v:, u:][:SIZE - max(0, y), :SIZE - max(0, x)]; out[max(0, y):max(0, y) + part.shape[0], max(0, x):max(0, x) + part.shape[1]] = part
    return out


def over(a, b):
    """b on top of a, both already multiplied by how solid they are."""
    return a * (1 - b[..., 3:]) + b


def save(name, a):
    rgb = np.where(a[..., 3:] > 0.004, a[..., :3] / np.maximum(a[..., 3:], 0.004), 0); Image.fromarray(np.uint8(np.clip(np.dstack([rgb, a[..., 3]]), 0, 1) * 255)).save(OUT / (name + ".png")); print("wrote", name)


def main():
    rgb = np.asarray(Image.open(HERE / "Hand.jpg")).astype(np.float32) / 255; a = solid(rgb); pencil = inside(rgb.shape[:2], SEEN)[..., None]
    # Skin: clean edges, then the warm light of the classroom, a little more of it from the left where the sun is.
    core = (a > 0.97).astype(np.float32); near = blur(rgb * core[..., None], 3) / np.maximum(blur(core, 3), 1e-3)[..., None]; clean = np.where(a[..., None] > 0.97, rgb, near)
    yy, xx = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]].astype(np.float32); sun = 1.10 - 0.16 * ramp(xx - yy * 0.35, 100, 1500)
    def warm(c): return np.clip(c * np.float32((1.08, 0.985, 0.86)) * sun[..., None], 0, 1)
    empty = let_go(clean, a); there = ramp(inside(rgb.shape[:2], SEEN), 0, 0.2)[..., None]; grown = np.maximum(there, ramp(blur(there[..., 0], 4), 0.05, 0.3)[..., None])
    bare = np.dstack([clean, a]) * (1 - grown) + empty * grown
    sleeve = np.asarray(Image.open(OUT.parents[3] / "Tools/Art/intro/Sleeve.png")).astype(np.float32) / 255; sleeve[..., :3] *= sleeve[..., 3:]
    # Where the cuff lies on the arm it takes away some light.
    dark = np.roll(sleeve[..., 3], (-7, -5), (0, 1)); dark = blur(dark, 9)[..., None] * 0.55
    # Under the sleeve there is nothing to see, and it must not look out below the cuff either.
    u = (np.mgrid[0:SIZE, 0:SIZE][1] * WIDE / SIZE - TIP[0]) - 2.80; v = (TIP[1] - np.mgrid[0:SIZE, 0:SIZE][0] * WIDE / SIZE) + 2.36; under = ramp(u * 0.66 - v * 0.751, 0.10, 0.16)[..., None]
    for name, skin, held in (("Hand", np.dstack([warm(clean), a]), True), ("HandEmpty", np.dstack([warm(bare[..., :3]), bare[..., 3]]), False)):
        if held:
            pen = gold(rgb); m = pencil[..., 0]; skin = np.dstack([skin[..., :3] * (1 - pencil) + warm(pen) * pencil, np.maximum(skin[..., 3] * (1 - m), m)])
        arm = lay(skin, *POINT) * (1 - under); arm[..., :3] *= 1 - dark; save(name, over(arm, sleeve)); whole = over(arm, sleeve)[..., 3]
        if held:
            n = 512; f = np.asarray(Image.fromarray(whole).resize((n, n), Image.BOX)); far = blur(f, 20); k = ramp(np.mgrid[0:n, 0:n][0], 60, 330).astype(np.float32)
            shade = np.zeros((n, n, 4), np.float32); shade[..., 3] = (blur(f, 4) * (1 - k) + far * k) * (1 - 0.4 * k); shade[..., :3] = np.float32((0.20, 0.14, 0.19)) * shade[..., 3:]; save("HandShadow", shade)


if __name__ == "__main__":
    main()
