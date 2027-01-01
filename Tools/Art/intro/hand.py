#!/usr/bin/env python3
"""The hand of the opening scene, cut out of a real photograph.

    python3 Tools/Art/intro/hand.py        writes its pictures into Art/Intro
    (first: blender -b --factory-startup -P Tools/Art/intro/sleeve.py, which makes the sleeve)

Hand.jpg is a part of https://unsplash.com/photos/V4EOZj7g1gw by Neven Krcmarek, free to use under the Unsplash licence. The dark table
is taken away, the pencil becomes the magic one (gold paint, graphite, a pink rubber) with the fingers' real shadows still on it, and a
sleeve goes over the arm where the photograph ends. For letting go there is the hand without its thumb and index finger, and the two of them
by themselves, so that they can open. Needs Python 3 with numpy and Pillow.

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
    body = np.stack([1.06 * shine ** 0.74, 0.88 * shine ** 0.90, 0.17 * shine ** 1.5], 2) * 1.12 + np.clip(shine - 0.80, 0, 1)[..., None] * 1.4
    wood = rgb * np.float32((1.03, 0.97, 0.86)); lead = np.clip(rgb.mean(2, keepdims=True) * 0.75, 0, 1) * np.float32((0.62, 0.60, 0.66))
    cap = rgb.mean(2); pink = np.stack([0.52 + 0.95 * cap, 0.20 + 0.95 * cap, 0.24 + 0.95 * cap], 2)
    ring = (0.55 + 0.9 * np.clip(cap, 0, 1)) * (0.86 + 0.14 * np.cos((s - 990) * 2 * np.pi / 13)) * (1.05 - 0.55 * np.abs(t + 7) / HALF); steel = np.repeat(ring[..., None], 3, 2) * np.float32((0.92, 0.91, 0.88))
    edge = s + 5 * np.cos(t * 2 * np.pi / 21)  # Paint ends in little arches where the sharpener stopped.
    out = lead + (wood - lead) * ramp(s, -163, -157)[..., None]; out = out + (body - out) * ramp(edge, -106, -101)[..., None]
    out = out + (steel - out) * ramp(s, 966, 969)[..., None]; out = out + (pink - out) * ramp(s, 1024, 1027)[..., None]
    return np.clip(out, 0, 1)


# The two fingers that hold the pencil, as outlines in the photograph, the joint each of them turns around, and a spot near its tip.
THUMB = ([(336, 403), (362, 407), (398, 428), (440, 456), (472, 492), (498, 528), (540, 558), (575, 592), (606, 616), (634, 640), (680, 700), (640, 800), (540, 800), (470, 738), (428, 692), (402, 668), (378, 642), (357, 612), (342, 582), (327, 552), (302, 522), (284, 492), (276, 456), (284, 424), (306, 408)], (596, 742), (330, 450))
INDEX = ([(292, 329), (352, 301), (400, 282), (440, 262), (480, 234), (520, 196), (560, 176), (610, 160), (690, 170), (720, 260), (640, 330), (604, 334), (572, 352), (520, 363), (480, 378), (440, 389), (400, 394), (350, 394), (312, 388), (288, 374), (277, 356), (280, 338)], (640, 236), (300, 350))
# Between the fingertips and the middle finger one can see through, once they are apart.
AIR = [(150, 250), (300, 300), (470, 330), (462, 392), (452, 436), (405, 452), (340, 462), (282, 470), (252, 486), (150, 560)]


def spread(a, known):
    """Lets the colours around a hole run into it, from coarse to fine, so that it becomes as soft as the shadow it lies in."""
    if min(known.shape) < 6: return a * 0 + (a * known[..., None]).sum((0, 1)) / max(known.sum(), 1e-3)
    h, w = known.shape; b = np.pad(a * known[..., None], ((0, h % 2), (0, w % 2), (0, 0))); k = np.pad(known, ((0, h % 2), (0, w % 2)))
    def half(x): return (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4
    kk = half(k); bb = half(b) / np.maximum(kk, 1e-3)[..., None]; low = spread(bb, np.minimum(1, kk * 4)); up = np.repeat(np.repeat(low, 2, 0), 2, 1)[:h, :w]
    up = np.dstack([blur(up[..., c], 1) for c in range(a.shape[2])]); return a * known[..., None] + up * (1 - known[..., None])


def mirrored(a):
    """What the pencil covers on the back of the hand: the skin above and below it, folded in and carried on towards the middle."""
    s, t = along(a.shape[:2]); d = (B - A) / np.hypot(*(B - A)); wide = HALF + 9; k = ramp(t, -wide, wide)[..., None]; yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(np.float32); up, down = (t + wide) * 1.5, (wide - t) * 1.5
    return sample(a, xx + d[1] * up, yy - d[0] * up) * (1 - k) + sample(a, xx - d[1] * down, yy + d[0] * down) * k


def finger(shape, which):
    """How much every pixel belongs to this finger: all of it at the tip, and less and less towards the joint."""
    points, joint, tip = which; m = blur(inside(shape, points), 2); y, x = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32); d = np.float32(tip) - np.float32(joint); long = np.hypot(*d); d /= long
    return m * ramp((x - joint[0]) * d[0] + (y - joint[1]) * d[1], 30, 0.42 * long)


def sheet(name, pixels, m, which):
    """A finger by itself, at twice the size it has in the hand, and where it goes: for the constants in IntroView.cs."""
    xs, ys = [q[0] for q in which[0]], [q[1] for q in which[0]]; x0, y0, x1, y1 = min(xs) - 12, min(ys) - 12, max(xs) + 12, max(ys) + 12
    a = np.dstack([pixels[..., :3], pixels[..., 3] * m])[y0:y1, x0:x1]; k = 0.72; im = [Image.fromarray(a[..., c] * (a[..., 3] if c < 3 else 1)).resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.LANCZOS) for c in range(4)]
    save(name, np.dstack([np.asarray(c) for c in im])); u = lambda x, y: "%.3f, %.3f" % ((x - POINT[0]) / SCALE, (POINT[1] - y) / SCALE)
    print("   foot", u((x0 + x1) / 2, y1), " size %.3f, %.3f" % ((x1 - x0) / SCALE, (y1 - y0) / SCALE), " joint", u(*which[1]))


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
    sleeve = np.asarray(Image.open(HERE / "Sleeve.png")).astype(np.float32) / 255; sleeve[..., :3] *= sleeve[..., 3:]
    # Where the cuff lies on the arm it takes away some light.
    dark = np.roll(sleeve[..., 3], (-7, -5), (0, 1)); dark = blur(dark, 9)[..., None] * 0.55
    # Under the sleeve there is nothing to see, and it must not look out below the cuff either.
    u = (np.mgrid[0:SIZE, 0:SIZE][1] * WIDE / SIZE - TIP[0]) - 2.80; v = (TIP[1] - np.mgrid[0:SIZE, 0:SIZE][0] * WIDE / SIZE) + 2.36; under = ramp(u * 0.66 - v * 0.751, 0.10, 0.16)[..., None]
    def whole(skin): arm = lay(skin, *POINT) * (1 - under); arm[..., :3] *= 1 - dark; return over(arm, sleeve)

    # Holding the pencil, exactly as in the photograph.
    m = pencil[..., 0]; held = whole(np.dstack([warm(clean) * (1 - pencil) + warm(gold(rgb)) * pencil, np.maximum(a * (1 - m), m)])); save("Hand", held)
    n = 512; f = np.asarray(Image.fromarray(held[..., 3]).resize((n, n), Image.BOX)); far = blur(f, 20); k = ramp(np.mgrid[0:n, 0:n][0], 60, 330).astype(np.float32)
    shade = np.zeros((n, n, 4), np.float32); shade[..., 3] = (blur(f, 4) * (1 - k) + far * k) * (1 - 0.4 * k); shade[..., :3] = np.float32((0.20, 0.14, 0.19)) * shade[..., 3:]; save("HandShadow", shade)

    # Letting go: the palm by itself, with everything behind the pencil and the two fingers filled in, and the fingers on sheets of their own.
    grown = ramp(blur(m, 5), 0.02, 0.15); thumb, index = finger(rgb.shape, THUMB), finger(rgb.shape, INDEX); skin = np.dstack([warm(clean), a]); part = np.s_[100:900, 150:1450]
    away = lambda f: ramp(blur(ramp(f, 0.9, 1.0), 4), 0.02, 0.2)  # Near the joints the palm keeps its skin, and the finger melts into it.
    gone = np.maximum(grown, np.maximum(away(thumb), away(index))); known = ((gone < 0.02) & (a > 0.95)).astype(np.float32)
    filled = skin.copy(); filled[part][..., :3] = spread(skin[part][..., :3], known[part]); filled[..., :3] = skin[..., :3] * (1 - gone[..., None]) + filled[..., :3] * gone[..., None]
    hole = np.pad(spread(np.where(known + (a < 0.05) > 0, a, 0)[part][..., None], ((gone < 0.02).astype(np.float32))[part]), ((100, rgb.shape[0] - 900), (150, rgb.shape[1] - 1450), (0, 0)), mode="edge")[..., 0]
    filled[..., 3] = (a * (1 - gone) + ramp(hole, 0.35, 0.65) * gone) * (1 - blur(inside(rgb.shape[:2], AIR), 3))
    back = mirrored(skin); back[..., 3] = ramp(back[..., 3], 0.4, 0.6); on = (ramp(xx, 700, 790) * grown)[..., None]; filled = filled * (1 - on) + back * on
    filled[..., 3] *= 1 - blur(inside(rgb.shape[:2], [(1040, 470), (1046, 520), (1058, 640), (1400, 760), (1400, 470)]), 2) * grown  # The stump of the pencil beyond the hand.
    save("HandPalm", whole(filled))
    # What the pencil covers of a finger is the skin next to it.
    bare = skin.copy(); known = ((grown < 0.02) & (a > 0.95)).astype(np.float32); bare[part][..., :3] = spread(skin[part][..., :3], known[part]); bare[..., 3] = np.maximum(a, grown)
    for name, mask, which in (("HandThumb", thumb, THUMB), ("HandIndex", index, INDEX)): sheet(name, bare, mask, which)


if __name__ == "__main__":
    main()
