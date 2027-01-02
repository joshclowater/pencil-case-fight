"""Draws effects into Assets/_Project/Art/Effects. For level 2 the ring of the whistle, a loose stroke of crayon, the shimmer of a magnet
and a puff of chalk dust. For level 3 a ring of hot grease, a curl of steam, a patch of frost, a tail of flames and a warm glow.

    python3 Tools/Art/draw_effects.py                      draws all of them, or into another folder when one is given
    python3 Tools/Art/draw_effects.py Frost SteamPuff      draws only those

Needs Python 3 with numpy and Pillow.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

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


# ---- Level 3, the cafeteria. Each picture has its own random numbers, so that one can change without the others. ----

def crayon(h, w, turn, seed=0, fine=3, long=26):
    """Wax laid down in one direction, which is an angle or a picture of angles: streaks along it, bare paper between them."""
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = (xx * np.cos(turn) - yy * np.sin(turn)) / long, (xx * np.sin(turn) + yy * np.cos(turn)) / fine
    return look_up(u, v, seed)


def look_up(u, v, seed=0):
    """Soft random values from 0 to 1 at any place, one spot to a unit. Repeats every 256."""
    spots = np.random.default_rng(900 + seed).random((256, 256))
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    s, t = u - i, v - j; s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)
    at = lambda a, b: spots[(j + b) % 256, (i + a) % 256]
    return (at(0, 0) * (1 - s) + at(1, 0) * s) * (1 - t) + (at(0, 1) * (1 - s) + at(1, 1) * s) * t


def wavy(a, r, waves):
    """A line that goes up and down around a circle and meets itself again."""
    return sum(r.uniform(0.5, 1) / n ** 0.5 * np.sin(a * n + r.uniform(0, 6.28)) for n in waves) / len(waves) ** 0.5


def sizzle_ring(size=1024):
    """Hot grease and melted cheese that run over the counter. The middle of the band is at 0.88 of the half width, like in WhistleRing,
    but it is fat and lumpy, yellow, full of bubbles, and it drips."""
    r = np.random.default_rng(31)
    yy, xx = np.mgrid[0:size, 0:size]
    x, y = (xx + 0.5) / size * 2 - 1, 1 - (yy + 0.5) / size * 2
    far, a = np.hypot(x, y), np.arctan2(y, x)
    out = np.zeros((size, size, 4)); g = grain(size, size, 21)
    rub = look_up(a * 256 / (2 * np.pi), far * 120, 1) * 0.6 + look_up(a * 512 / (2 * np.pi), far * 210, 2) * 0.4  # Streaks that run round.
    brown, orange, gold, cheese, pale = (0.70, 0.24, 0.03), (0.96, 0.46, 0.04), (1.0, 0.69, 0.08), (1.0, 0.85, 0.22), (1.0, 0.96, 0.70)

    d = np.abs(far - 0.880 - 0.010 * wavy(a, r, (3, 5, 8))) - 0.054 - 0.015 * wavy(a, r, (7, 11, 16, 23))
    turn = 0.0
    while turn < 6.15:  # Drips, longer on the inside, because it runs outwards and leaves them behind.
        inside = r.random() < 0.62; wide = r.uniform(0.018, 0.034)
        end = r.uniform(0.70, 0.79) if inside else r.uniform(0.925, 0.945)
        cx, cy = np.cos(turn), np.sin(turn)
        along = np.clip(x * cx + y * cy, min(end, 0.88), max(end, 0.88))
        neck = wide * (0.80 + 0.3 * np.clip(1 - np.abs(along - end) / 0.05, 0, 1))
        drip = np.hypot(x - along * cx, y - along * cy) - neck
        k = 0.050; h = np.clip(0.5 + 0.5 * (d - drip) / k, 0, 1)
        d = d * (1 - h) + drip * h - k * h * (1 - h)  # Both grow together where they meet.
        turn += r.choice([r.uniform(0.07, 0.12), r.uniform(0.2, 0.42)])
    d = d + 0.004 * (noise(size, size, 9, 22) - 0.5)
    wax = np.clip(g * 2.4, 0, 1) * (0.55 + 0.45 * g)
    edge = lambda depth: np.clip((-d - depth) * size * 0.3, 0, 1)
    over(out, brown, edge(0) * np.clip(g * 3.5, 0, 1) * 0.96)
    over(out, orange, edge(0.0085) * np.clip(0.35 + wax, 0, 1))
    over(out, gold, edge(0.0145) * np.clip(wax * 0.8 + 0.5 * rub, 0, 1))
    over(out, cheese, edge(0.021 + 0.014 * noise(size, size, 50, 23)) * np.clip(rub * 3.4 - 0.5, 0, 1) * np.clip(g * 2.2, 0, 1))

    def stroke(at, wide, color, start, length, strength=1.0):
        along = np.mod(a - start, 2 * np.pi) / length
        ends = np.clip(np.minimum(along, 1 - along) * length * 11, 0, 1)
        over(out, color, np.clip((wide * (0.3 + 0.7 * ends) - np.abs(far - at - 0.008 * np.sin(a * 13 + start))) * size * 0.35, 0, 1) * (along <= 1) * np.minimum(ends * 3, 1) * np.clip(g * 2.4, 0, 1) * strength)

    for i in range(64):  # Strokes of the crayon that run along it.
        stroke(0.88 + r.uniform(-0.034, 0.034), r.uniform(0.003, 0.0065), (orange, gold, cheese, orange, pale)[i % 5], r.uniform(0, 6.28), r.uniform(0.12, 0.5), 0.85)
    for i in range(46):  # Bubbles, each with a dark rim and a glint.
        t, s = r.uniform(0, 6.28), r.uniform(0.009, 0.026)
        at = r.uniform(0.852, 0.912) if i < 34 else r.choice([r.uniform(0.79, 0.81), r.uniform(0.95, 0.965)]); s = s if i < 34 else s * 0.5
        b = np.hypot(x - at * np.cos(t), y - at * np.sin(t))
        over(out, brown, np.clip((s + 0.0035 - b) * size * 0.35, 0, 1) * np.clip(g * 3, 0, 1) * 0.9)
        over(out, cheese, np.clip((s - 0.0015 - b) * size * 0.35, 0, 1))
        over(out, pale, np.clip((s * 0.42 - np.hypot(x - at * np.cos(t) + s * 0.3, y - at * np.sin(t) - s * 0.3)) * size * 0.4, 0, 1))
    for i in range(70):  # Short hot strokes that spit away from it on both sides.
        t = r.uniform(0, 6.28); out_ = i % 2
        b0 = r.uniform(0.948, 0.955) if out_ else r.uniform(0.715, 0.785); b1 = b0 + (r.uniform(0.018, 0.03) if out_ else r.uniform(0.025, 0.05))
        lean = t + r.uniform(-0.02, 0.02)
        px, py, qx, qy = b0 * np.cos(t), b0 * np.sin(t), b1 * np.cos(lean), b1 * np.sin(lean)
        s = np.clip(((x - px) * (qx - px) + (y - py) * (qy - py)) / ((qx - px) ** 2 + (qy - py) ** 2), 0, 1)
        over(out, ((0.90, 0.20, 0.05), orange, gold)[i % 3], np.clip((0.0085 * (1 - 0.6 * s) - np.hypot(x - px - s * (qx - px), y - py - s * (qy - py))) * size * 0.35, 0, 1) * np.clip(g * 2.6, 0, 1))
    save("SizzleRing", out)


def steam_puff(size=256):
    """One curl of steam, rubbed in with the side of a chalk. White alone is lost on a cream wall, so its lower right side is blue-grey."""
    big = size * 2
    yy, xx = np.mgrid[0:big, 0:big]
    x, y = (xx + 0.5) / big * 2 - 1, 1 - (yy + 0.5) / big * 2
    g = grain(big, big, 32); rub = 0.6 * crayon(big, big, 0.8, 4, 7, 80) + 0.4 * crayon(big, big, 0.8, 5, 4, 50)
    x, y = x + 0.10 * (noise(big, big, 70, 31) - 0.5), y + 0.10 * (noise(big, big, 70, 35) - 0.5)  # Nothing in it is quite round.

    def cloud(dx, dy, soft):
        """Narrow below and wide above, because it unrolls as it rises. The billows melt into each other."""
        near = sum(np.exp(-9 * (np.hypot(x - dx - cx, y - dy - cy) - s)) for cx, cy, s in
                   ((-0.08, -0.62, 0.14), (0.10, -0.36, 0.26), (-0.44, 0.10, 0.27), (-0.26, 0.46, 0.27), (0.20, 0.50, 0.27), (0.46, 0.14, 0.25), (0.0, 0.10, 0.44)))
        return np.clip((np.log(near) / 9 - 0.10 * (rub - 0.5)) / soft, 0, 1)
    out = np.zeros((big, big, 4))
    over(out, (0.60, 0.71, 0.83), cloud(0.03, -0.04, 0.17) * (0.55 + 0.45 * rub))
    over(out, (1, 1, 1), cloud(-0.08, 0.10, 0.24) * np.clip(0.45 + 0.9 * rub, 0, 1) * np.clip(0.8 + g, 0, 1))

    def curl(cx, cy, s, turns, start, color, wide, strength=1.0):
        """A loose line that winds inwards, thick in the middle of its way."""
        best = np.full((big, big), 9.0)
        for t in np.linspace(0, 1, 260):
            ang, at = start + turns * 6.28 * t, s * (1 - 0.80 * t)
            best = np.minimum(best, np.hypot(x - cx - at * np.cos(ang), y - cy - at * np.sin(ang)) - wide * np.sin(np.pi * (0.04 + 0.90 * t)) ** 0.8)
        over(out, color, np.clip(-best * big * 0.035, 0, 1) * np.clip(0.35 + 0.9 * rub, 0, 1) * np.clip(g * 1.8 + 0.2, 0, 1) * strength)
    curl(0.04, 0.07, 0.56, 1.0, -1.9, (0.58, 0.69, 0.81), 0.085, 0.55); curl(-0.02, 0.15, 0.56, 1.0, -1.9, (1, 1, 1), 0.085)
    out[..., 3] *= 0.90 * np.clip(0.88 + 0.3 * g, 0, 1) * np.clip((y + 0.92) * 1.6, 0, 1)  # It fades in where it leaves the vent.
    flat = np.dstack([out[..., :3] * out[..., 3:], out[..., 3:]]).reshape(size, 2, size, 2, 4).mean((1, 3))
    flat[..., :3] /= np.maximum(flat[..., 3:], 1e-6)
    save("SteamPuff", flat, 0.5)


def frost(size=512):
    """A frozen puddle from above: an ice-blue blot, a snowflake that has grown across it, and white scribbles on top."""
    r = np.random.default_rng(33)
    yy, xx = np.mgrid[0:size, 0:size]
    x, y = (xx + 0.5) / size * 2 - 1, 1 - (yy + 0.5) / size * 2
    far, a = np.hypot(x, y), np.arctan2(y, x)
    g = grain(size, size, 41); rub = 0.5 * crayon(size, size, 0.6, 5, 4, 50) + 0.5 * crayon(size, size, -0.5, 6, 4, 60)
    rim = 0.74 + 0.07 * wavy(a, r, (2, 3, 5, 7, 9)) + 0.03 * wavy(a, r, (17, 29, 41))
    d = far - rim
    out = np.zeros((size, size, 4))
    over(out, (0.45, 0.76, 0.96), np.clip(-d / 0.16 + 0.25, 0, 1) * (0.50 + 0.5 * rub) * np.clip(0.75 + g, 0, 1))
    over(out, (0.74, 0.92, 1.0), np.clip(-(d + 0.08) / 0.3, 0, 1) * np.clip(0.25 + 0.9 * rub, 0, 1) * np.clip(0.5 + g, 0, 1))
    spikes = look_up(a * 256 / (2 * np.pi), far * 2, 8) * 0.55 + look_up(a * 512 / (2 * np.pi), far * 4, 9) * 0.45  # Rime that grows outwards along the rim.
    over(out, (0.96, 0.99, 1.0), np.clip(1 - np.abs(d + 0.05 - 0.10 * spikes) / 0.15, 0, 1) ** 0.7 * np.clip(spikes * 5 - 2.1, 0, 1) * np.clip(0.3 + g, 0, 1) * 0.85)

    def line(p, q, wide, color, strength=1.0, taper=0.65):
        s = np.clip(((x - p[0]) * (q[0] - p[0]) + (y - p[1]) * (q[1] - p[1])) / ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2), 0, 1)
        gap = np.hypot(x - p[0] - s * (q[0] - p[0]), y - p[1] - s * (q[1] - p[1]))
        over(out, color, np.clip((wide * (1 - taper * s) - gap) * size * 0.35, 0, 1) * np.clip(g * 2.4, 0, 1) * strength)

    def flake(color, wide, shift, strength=1.0):
        q = np.random.default_rng(7)
        for i in range(6):
            t = 0.25 + i * np.pi / 3 + q.uniform(-0.09, 0.09); long = q.uniform(0.76, 0.93); bend = q.uniform(-0.05, 0.05)
            at = lambda s, turn=0.0, reach=0.0: (s * np.cos(t + bend * s) + reach * np.cos(t + turn) + shift, s * np.sin(t + bend * s) + reach * np.sin(t + turn) - shift)
            for s in np.arange(0, 4): line(at(long * s / 4), at(long * (s + 1) / 4), wide * (1 - 0.17 * s), color, strength, 0.17 / (1 - 0.17 * s))
            for s in np.arange(0.12, long - 0.06, 0.088):  # Feathers, longest halfway.
                reach = 0.27 * np.sin(np.pi * (s / long) ** 0.9) ** 0.8 * q.uniform(0.7, 1.1)
                for side in (-1, 1): line(at(s), at(s, side * q.uniform(0.72, 0.9), reach), wide * 0.6, color, strength, 0.75)
    flake((0.27, 0.58, 0.87), 0.027, 0.004, 0.75); flake((1, 1, 1), 0.019, 0)
    for i in range(16):  # Scribbles, in little groups, where the sun catches it.
        t, s = r.uniform(0, 6.28), r.uniform(0.25, 0.62); px, py = s * np.cos(t), s * np.sin(t)
        for k in range(3):
            e = k * 0.035; line((px + e, py - e), (px + e + r.uniform(0.07, 0.12), py - e + r.uniform(0.07, 0.11)), 0.009, (1, 1, 1), 0.85)
    out[..., 3] *= np.clip((1 - far) * 14, 0, 1)
    save("Frost", out)


def flame_trail(w=512, h=192):
    """The tail of a meatball that has been batted. The ball is at the right edge, and the strokes run together and out to the left."""
    r = np.random.default_rng(34)
    yy, xx = np.mgrid[0:h, 0:w]
    x, y = (xx + 0.5) / w, 1 - (yy + 0.5) / h * 2
    out = np.zeros((h, w, 4)); fan = y / (0.16 + 0.84 * x ** 0.85)  # The same lane all along a stroke.
    rub = look_up(xx / 40, fan * 30 + 128, 10) * 0.55 + look_up(xx / 70, fan * 17 + 128, 11) * 0.45
    g = np.clip(0.45 * grain(h, w, 51) + 4.0 * rub - 1.2, 0, 1)  # Long streaks of bare paper, because the hand moved fast.
    red, orange, gold, yellow, pale = (0.91, 0.20, 0.10), (0.98, 0.48, 0.07), (1.0, 0.70, 0.12), (1.0, 0.87, 0.28), (1.0, 0.97, 0.74)

    def streak(lane, tip, wide, color, head=1.0, strength=1.0):
        """One stroke. Lane says where it is at the ball, from -1 to 1. All lanes draw together towards the tail."""
        s = np.clip((x - tip) / (head - tip), 0, 1)
        mid = lane * (0.16 + 0.84 * x ** 0.85) + 0.02 * np.sin(x * 9 + lane * 7)
        thick = wide * s ** 0.8 * np.clip((head - x) * 16, 0, 1) ** 0.5
        over(out, color, np.clip((thick - np.abs(y - mid)) * h * 0.22, 0, 1) * (x > tip) * np.clip(g * 1.5, 0, 1) * np.clip(s * 3, 0, 1) * strength)

    head = lambda lane: 0.985 - 0.10 * lane * lane  # Round in front, so that the corners do not stick out behind the ball.
    for lane, tip in ((-0.78, 0.42), (-0.62, 0.22), (-0.42, 0.10), (0.42, 0.13), (0.60, 0.26), (0.79, 0.37)):
        streak(lane, tip, 0.15, red, head(lane))
    for lane, tip in ((-0.58, 0.34), (-0.40, 0.18), (-0.17, 0.05), (0.13, 0.02), (0.38, 0.22), (0.58, 0.40)):
        streak(lane, tip, 0.13, orange, head(lane))
    for lane, tip in ((-0.38, 0.38), (-0.20, 0.22), (0.02, 0.12), (0.22, 0.28), (0.40, 0.46)):
        streak(lane, tip, 0.12, gold, head(lane))
    for lane, tip in ((-0.24, 0.48), (-0.06, 0.30), (0.12, 0.38), (0.27, 0.56)):
        streak(lane, tip, 0.085, yellow, head(lane))
    for i in range(30):  # Loose strokes on top.
        lane = r.uniform(-0.85, 0.85); tip = 0.15 + 0.5 * abs(lane) + r.uniform(0, 0.3)
        streak(lane, tip, r.uniform(0.02, 0.04), (pale, gold, yellow)[i % 3] if abs(lane) < 0.42 else (red, orange, gold)[i % 3], min(head(lane), tip + r.uniform(0.25, 0.6)))
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)); out[..., 3] *= np.clip(edge / 3, 0, 1)
    save("FlameTrail", out, 0.5)


def mega_glow(size=512):
    """Light around the giant meatball. It is nearly empty in the middle, so that the brown ball in front of it stands out."""
    r = np.random.default_rng(35)
    yy, xx = np.mgrid[0:size, 0:size]
    x, y = (xx + 0.5) / size * 2 - 1, 1 - (yy + 0.5) / size * 2
    far, a = np.hypot(x, y), np.arctan2(y, x)
    out = np.zeros((size, size, 4)); g = grain(size, size, 61)
    halo = np.clip((far - 0.30) / 0.20, 0, 1) ** 1.6 * np.clip((0.98 - far) / 0.46, 0, 1) ** 1.15
    heat = np.clip((far - 0.48) / 0.40, 0, 1)[..., None]
    light = np.array((1.0, 0.84, 0.30)) * (1 - heat) + np.array((1.0, 0.56, 0.10)) * heat
    out[..., :3] = light; out[..., 3] = 0.96 * halo * (0.86 + 0.14 * g)
    for i in range(72):
        t = (i + r.uniform(-0.45, 0.45)) * 2 * np.pi / 72; long = (0.95, 0.74, 0.86, 0.70, 0.80, 0.90)[i % 6] + r.uniform(-0.05, 0.03); start = r.uniform(0.44, 0.58)
        off = (np.mod(a - t + np.pi, 2 * np.pi) - np.pi) * far
        s = np.clip((far - start) / (long - start), 0, 1)
        wide = (0.021, 0.013, 0.016)[i % 3] * np.sin(np.pi * np.clip(0.12 + 0.88 * s, 0, 1)) ** 0.6
        color = ((1.0, 0.84, 0.25), (1.0, 0.60, 0.10), (1.0, 0.95, 0.62), (0.98, 0.45, 0.07))[i % 4]
        over(out, color, np.clip((wide - np.abs(off)) * size * 0.3, 0, 1) * (far > start) * (far < long) * np.clip(g * 2.2, 0, 1) * 0.9)
    save("MegaGlow", out, 0.8)


PICTURES = {"WhistleRing": whistle_ring, "CrayonStroke": crayon_stroke, "MagnetArc": magnet_arc, "ChalkDust": chalk_dust,
            "SizzleRing": sizzle_ring, "SteamPuff": steam_puff, "Frost": frost, "FlameTrail": flame_trail, "MegaGlow": mega_glow}
folders = [x for x in sys.argv[1:] if x not in PICTURES]
OUT = Path(folders[0]) if folders else Path(__file__).resolve().parents[2] / "Assets/_Project/Art/Effects"
wanted = [x for x in sys.argv[1:] if x in PICTURES] or PICTURES
for name in wanted:
    PICTURES[name]()
