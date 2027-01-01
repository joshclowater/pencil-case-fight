"""Draws the chalkboard of level 2 and the dust on its chalk rail, for hall_tray.py, with Pillow. Run: python3 drawings_hall_tray.py

board.jpg is the slate with everything that was ever wiped off it, WIDE x HIGH units, as it looks (a colour picture).
dust.jpg is the top of the rail seen from above, and only says how much there is of something: red is chalk dust, green
scratches, blue finger marks and smears.
face.jpg is the lip and the front of the rail, unrolled into one strip: red is where the metal is scratched bare, green how deep
it is dented, blue chalk that stuck to it.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from drawings_books import Page, circle, noise, smooth, straight

OUT = Path(__file__).resolve().parent / "drawings/hall"
WIDE, HIGH = 43.0, 6.9  # The slate, in units. hall_tray.py hangs it up at this size.
LONG, DEEP = 46.0, 4.6  # The rail.
FACE = (-0.9, 1.1)  # The strip of face.jpg, along the metal: from so far below the upper front edge to so far behind it.
SLATE, CHALK = (58, 84, 69), (226, 226, 214)
YELLOW, PINK = (229, 212, 140), (224, 164, 168)


def stripes(n, rng, fine=(3, 9, 40)):
    """One row of uneven strength, as the felt of an eraser leaves it across its width."""
    t = np.linspace(0, 1, n)
    out = sum(np.interp(t, np.linspace(0, 1, k * 3), rng.random(k * 3)) * w for k, w in zip(fine, (0.45, 0.3, 0.25)))
    return out


class Wipe:
    """A layer that an eraser, a hand or a wet sponge has been dragged over. 1 is thick chalk."""

    def __init__(self, wide, high, k, seed):
        self.k, self.h, self.w = k, int(high * k), int(wide * k)
        self.a = np.zeros((self.h, self.w), np.float32)
        self.rng = np.random.default_rng(seed)
        self.grain = noise(self.w, self.h, 2.2, seed) * 0.5 + noise(self.w, self.h, 9, seed + 1) * 0.5
        self.cloud = noise(self.w, self.h, 0.9 * k, seed + 2) * 0.6 + noise(self.w, self.h, 0.3 * k, seed + 3) * 0.4

    def arc(self, x, y, r, a0, a1, width, strength, ragged=0.5):
        """One pull along a part of a circle around x, y (units, y up), from one angle to the other. It fades where it ends."""
        k = self.k
        a = np.radians(np.linspace(a0, a1, 24))
        px, py = x + np.cos(a) * r, y + np.sin(a) * r
        x0, x1 = [int(np.clip(v * k, 0, self.w)) for v in (px.min() - width, px.max() + width)]
        y0, y1 = [int(np.clip(self.h - v * k, 0, self.h)) for v in (py.max() + width, py.min() - width)]
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        gx, gy = np.meshgrid((np.arange(x0, x1) + 0.5) / k - x, (self.h - np.arange(y0, y1) - 0.5) / k - y)
        t = (np.hypot(gx, gy) - r) / width + 0.5
        mid = math.radians((a0 + a1) / 2)
        s = ((np.arctan2(gy, gx) - mid + math.pi) % math.tau - math.pi) / math.radians(a1 - a0) + 0.5
        n = max(64, int(width * k * 2))
        rows = np.stack([stripes(n, self.rng) for _ in range(5)])  # The stripes change a little along the way.
        i, j = np.clip(t, 0, 0.9999) * (n - 1), np.clip(s, 0, 0.9999) * 4
        j0 = j.astype(int)
        line = rows[j0, i.astype(int)] * (1 - j % 1) + rows[j0 + 1, i.astype(int)] * (j % 1)
        edge = np.clip(np.minimum(t, 1 - t) / 0.10, 0, 1) * np.clip(np.minimum(s / 0.07, (1 - s) / 0.55), 0, 1)
        c, g = self.cloud[y0:y1, x0:x1], self.grain[y0:y1, x0:x1]
        v = edge * np.clip((line - 0.30) * 1.9, 0, 1) * np.clip(1 + (c - 0.5) * 4 * ragged, 0, 2) * (0.55 + 0.9 * g) * strength
        b = self.a[y0:y1, x0:x1]
        self.a[y0:y1, x0:x1] = 1 - (1 - b) * (1 - np.clip(v, 0, 0.95))

    def haze(self, amount, cell, seed):
        n = noise(self.w, self.h, cell * self.k, seed) * 0.6 + noise(self.w, self.h, cell * 0.35 * self.k, seed + 1) * 0.4
        self.a = 1 - (1 - self.a) * (1 - np.clip((n - 0.42) * 2.2, 0, 1) * (0.6 + 0.8 * self.grain) * amount)


# ---- what the children drew --------------------------------------------------------------------------------------------

# A stick of chalk is a centimetre thick, and so are its lines, however big the picture is. Writing that the last row can read is
# about nine centimetres high, and what children draw is as big as their arms reach.
LINE = 0.145


def say(p, words, x, y, high, turn=0):
    """Numbers and signs in a teacher's hand."""
    shapes = {"1": ([(0.05, 0.75), (0.3, 1), (0.3, 0)],), "2": ("s", (0.02, 0.74), (0.14, 0.97), (0.42, 0.98), (0.52, 0.72), (0.34, 0.38), (0.0, 0.02)), "3": ("s", (0.05, 0.86), (0.25, 1.0), (0.5, 0.82), (0.36, 0.58), (0.2, 0.53), (0.38, 0.5), (0.54, 0.26), (0.3, 0.0), (0.02, 0.12)),
              "4": ([(0.34, 1.0), (0.0, 0.36), (0.62, 0.40)], [(0.45, 0.72), (0.40, -0.04)]), "+": ([(0.0, 0.48), (0.46, 0.5)], [(0.24, 0.74), (0.22, 0.24)]), "=": ([(0.0, 0.60), (0.44, 0.63)], [(0.0, 0.36), (0.45, 0.38)])}
    p.place(x, y, turn, high)
    at = 0.0
    for c in words:
        if c == " ":
            at += 0.5
            continue
        s = shapes[c]
        if s[0] == "s":
            q = [(a + at, b) for a, b in s[1:]]
            p.line(smooth(q, step=0.03), LINE, 0.95, 2, 0.012)
            if c == "2":
                p.line(straight([q[-1], (at + 0.56, 0.05)], step=0.03), LINE, 0.95, 2, 0.012)
        else:
            for l in s:
                p.line(straight([(a + at, b) for a, b in l], step=0.03), LINE, 0.95, 2, 0.012)
        at += {"1": 0.52, "+": 0.68, "=": 0.68}.get(c, 0.78)


def sun(p, x, y, r):
    p.place(x, y)
    p.line(circle(0, 0, r, r * 1.04, 95, 462), LINE, 0.95, 2, 0.02)
    for i in range(12):
        a = math.radians(i * 30 + p.r.uniform(-5, 5) + 8)
        b = r * p.r.uniform(1.9, 2.15)
        p.line(straight([(math.cos(a) * r * 1.42, math.sin(a) * r * 1.42), (math.cos(a) * b, math.sin(a) * b)]), LINE, 0.95, 2, 0.01)


def notes(p, x, y, big):
    def head(a, b, r=0.15):
        for k in (1, 0.7, 0.4, 0.15):
            p.line(circle(a, b, r * 1.25 * k, r * k, 0, 370, 20), LINE, 0.9, 1, 0.004)
    p.place(x, y, 0, big)
    head(0, 0); head(0.72, 0.14)
    p.line(straight([(0.17, 0.04), (0.20, 0.98), (0.93, 1.10), (0.89, 0.18)]), LINE, 0.95, 2, 0.01)
    p.line(straight([(0.20, 0.80), (0.92, 0.92)]), LINE, 0.95, 2, 0.01)
    head(1.55, -0.05)
    p.line(straight([(1.72, 0.0), (1.75, 0.92)]) + smooth([(1.75, 0.92), (1.86, 0.70), (2.04, 0.58), (2.02, 0.34)]), LINE, 0.95, 2, 0.01)


def star(p, x, y, r, turn=8):
    p.place(x, y, turn)
    q = [(math.cos(math.radians(90 + 144 * i)) * r, math.sin(math.radians(90 + 144 * i)) * r) for i in range(5)]
    p.line(straight(q, True, 0.04), LINE, 0.95, 2, 0.02)


def rocket(p, x, y, big, turn=-24):
    p.place(x, y, turn, big)
    for s in (1, -1):
        p.line(smooth([(0, 1.35), (0.36 * s, 0.85), (0.42 * s, 0.1), (0.30 * s, -0.55)]), LINE, 0.95)
        p.line(smooth([(0.40 * s, 0.05), (0.72 * s, -0.25), (0.74 * s, -0.78)]) + straight([(0.74 * s, -0.78), (0.32 * s, -0.42)]), LINE, 0.95)
    p.line(straight([(-0.30, -0.55), (0.30, -0.55)]), LINE, 0.95)
    p.line(circle(0, 0.42, 0.18, None, 20, 400), LINE, 0.95)
    p.line(straight([(-0.33, 0.86), (0.33, 0.86)]), LINE, 0.8, 1)


def flame(p, x, y, big, turn=-24):
    p.place(x, y, turn, big)
    p.line(smooth([(-0.20, -0.64), (-0.26, -0.95), (0.0, -1.36), (0.24, -0.96), (0.20, -0.64)]), LINE, 0.9)
    p.line(smooth([(-0.07, -0.68), (0.0, -1.02), (0.08, -0.68)]), LINE, 0.8, 1)


def flower(p, x, y, big):
    p.place(x, y, 0, big)
    p.line(smooth([(0.02, -0.66), (0.08, -0.9), (0.0, -1.65)]), LINE, 0.95)
    for s, b in ((1, -1.20), (-1, -1.02)):
        p.line(smooth([(0.05, b - 0.1), (0.25 * s, b + 0.18), (0.52 * s, b + 0.20), (0.34 * s, b - 0.05), (0.05, b - 0.1)]), LINE, 0.9, 1)


def petals(p, x, y, big):
    p.place(x, y, 0, big)
    for i in range(6):
        a = math.radians(60 * i + 12)
        p.line(circle(math.cos(a) * 0.40, math.sin(a) * 0.40, 0.23, None, 60 * i - 130, 60 * i + 155), LINE, 0.95, 2, 0.016)


def snail(p, x, y, big):
    p.place(x, y, 0, big)
    p.line(smooth([(0.06 * (1 + i * 0.30) * math.cos(i * 0.5), 0.12 + 0.06 * (1 + i * 0.30) * math.sin(i * 0.5)) for i in range(34)]), LINE, 0.95, 2, 0.014)
    p.line(smooth([(-1.0, -0.56), (-0.3, -0.54), (0.5, -0.56), (0.98, -0.42), (1.08, 0.0), (1.02, 0.30), (0.84, 0.18), (0.78, -0.12), (0.62, -0.20)]), LINE, 0.95)
    for a in ([(1.0, 0.30), (1.16, 0.62)], [(0.90, 0.28), (0.88, 0.62)]):
        p.line(straight(a), LINE, 0.9)


def crosses(p, x, y, big):
    p.place(x, y, 3, big)
    for a in (0.62, 1.24):
        p.line(straight([(a, 0), (a + 0.02, 1.86)]), LINE, 0.95)
        p.line(straight([(0, a), (1.86, a - 0.02)]), LINE, 0.95)
    for i, j in ((0, 2), (1, 1), (2, 1)):
        c, d = 0.31 + i * 0.62, 0.31 + j * 0.62
        p.line(straight([(c - 0.16, d - 0.17), (c + 0.17, d + 0.17)]), LINE, 0.95); p.line(straight([(c - 0.16, d + 0.16), (c + 0.16, d - 0.17)]), LINE, 0.95)
    for i, j in ((2, 2), (0, 1), (1, 0), (2, 0)):
        p.line(circle(0.31 + i * 0.62, 0.31 + j * 0.62, 0.17, None, 70, 440), LINE, 0.95)


def heart(p, x, y, big):
    p.place(x, y, 6, big)
    p.line(smooth([(0, -0.5), (-0.52, 0.10), (-0.36, 0.46), (-0.06, 0.34), (0, 0.16)]) + smooth([(0, 0.16), (0.08, 0.36), (0.40, 0.44), (0.52, 0.08), (0, -0.5)]), LINE, 0.95)


def board(k=130):
    p = Page(WIDE, HIGH, k, 7)
    w, h = p.size[0] // 2, p.size[1] // 2
    layer = Wipe(WIDE, HIGH, k, 5)
    layer.haze(0.15, 2.6, 31); layer.haze(0.08, 7.0, 51)
    r = random.Random(12)
    # A teacher wipes in wide arcs around her own shoulder, from left to right and back, and never quite to the corners. The eraser is
    # 12.5 centimetres long and 5 wide.
    for i in range(44):
        x, wide = r.uniform(-1, WIDE + 1), r.choice((1.0, 1.6, 2.4, 2.4))
        big, up = r.uniform(6, 14), r.uniform(0.4, HIGH - 0.3)
        a = r.choice((90, 90, 90, 0, 180)) + r.uniform(-25, 25)
        long = r.uniform(3.5, 10.0) / big * 57
        flip = r.choice((-1, 1))
        layer.arc(x - math.cos(math.radians(a)) * big, up - math.sin(math.radians(a)) * big, big, a - long / 2 * flip, a + long / 2 * flip, wide, r.uniform(0.08, 0.28), 0.55)
    for i in range(46):  # Knuckles, sleeves and the corner of the eraser.
        big = r.uniform(1.5, 5)
        a, long = r.uniform(0, 360), r.uniform(0.5, 2.4) / big * 57
        layer.arc(r.uniform(0, WIDE), r.uniform(0, HIGH), big, a, a + long, r.uniform(0.12, 0.45), r.uniform(0.15, 0.40), 0.8)
    low = (np.arange(h)[::-1] / k)[:, None]  # What falls down stays along the bottom.
    layer.a = 1 - (1 - layer.a) * (1 - 0.20 * np.exp(-low / 0.35) * (0.4 + layer.cloud))
    smear = np.asarray(Image.fromarray((np.clip(layer.a, 0, 1) * 255).astype(np.uint8)).resize(p.size, Image.BICUBIC), np.float32)[..., None] / 255
    tone = 0.90 + 0.16 * noise(*p.size, 420, 77)[..., None] + 0.05 * noise(*p.size, 5, 78)[..., None]
    p.a = np.array(SLATE, np.float32) * tone
    p.a = p.a * (1 - smear * 0.72) + np.array((178, 190, 172), np.float32) * smear * 0.72
    # Older things that were only half wiped away.
    sun(p, 6.0, 4.2, 1.2); star(p, 36.0, 4.0, 1.5); petals(p, 11.4, 2.2, 2.0); crosses(p, 23.4, 2.6, 2.1)
    say(p, "3+1=4", 15.6, 0.9, 1.7, 4); say(p, "1+1=2", 29.6, 0.5, 1.6, -3)
    p.press(CHALK, 0.16, 0.5, 2.5)
    # And today's. Left to right, where the level begins is at 20. What is above 4.5 is mostly out of sight.
    say(p, "1 2 3", 0.8, 1.4, 1.9, 2)
    notes(p, 7.7, 1.9, 1.75)
    rocket(p, 13.6, 3.0, 2.1)
    sun(p, 18.6, 4.7, 1.15); say(p, "2+2=4", 20.5, 1.45, 1.75, 5)
    flower(p, 29.0, 3.55, 1.85)
    crosses(p, 31.9, 0.55, 2.05)
    snail(p, 38.0, 1.75, 1.75)
    p.press(CHALK, 1.0, 0.62, 1.1)
    flame(p, 13.6, 3.0, 2.1); p.place(29.0, 3.55); p.line(circle(0, 0, 0.30, None, 0, 380), LINE, 0.95)
    p.press(YELLOW, 1.0, 0.62, 1.1)
    petals(p, 29.0, 3.55, 1.85); heart(p, 41.2, 3.9, 1.6)
    p.press(PINK, 1.0, 0.62, 1.1)
    # Hair lines and scratches in the paint.
    m = Image.new("L", p.size, 0)
    d = ImageDraw.Draw(m)
    for i in range(150):
        x, y, a, l = r.uniform(0, p.size[0]), r.uniform(0, p.size[1]), r.gauss(0.2, 0.7), r.uniform(0.1, 1.4) * p.k
        d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=r.randint(30, 150), width=r.choice((1, 2, 2, 3)))
    p.blend(m.filter(ImageFilter.GaussianBlur(0.8)), (186, 198, 180), 0.5)
    im = Image.fromarray(np.clip(p.a, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    im.save(OUT / "tray_board.jpg", quality=92)
    print("board", im.size)


def dust(k=160):
    """Rail from above; the top of the picture is the back of the rail, where the board stands."""
    red, blue = Wipe(LONG, DEEP, k, 3), Wipe(LONG, DEEP, k, 9)
    r = random.Random(4)
    h, w = red.h, red.w
    back = (np.arange(h) / k)[:, None]  # How far from the board.
    c = red.cloud + 0.25 * (red.grain - 0.5)
    red.a = np.clip((c - 0.66 + 0.42 * np.exp(-back / 0.5)) * 3.0, 0, 1) * (0.35 + 0.65 * np.exp(-back / 1.3))
    red.a = np.maximum(red.a, np.clip((c - 0.60) * 2.5, 0, 0.5) * np.exp(-np.abs(back - 4.0) / 0.25))  # A little along the front lip.
    for i in range(34):  # Heaps of powder where somebody knocked out the eraser.
        x, y, s = r.uniform(0, LONG), r.uniform(0.2, DEEP - 0.4), r.uniform(0.3, 1.1)
        gx, gy = np.meshgrid(np.arange(w) / k - x, (h - np.arange(h)) / k - y)
        d = np.hypot(gx / (s * r.uniform(1.0, 2.2)), gy / (s * 0.5))
        red.a = np.maximum(red.a, np.clip((1.15 - d + (c - 0.5) * 2.6) * 1.2, 0, 1) * np.clip(1.3 - d, 0, 1) * r.uniform(0.25, 0.8) * (0.5 + red.grain))
    for i in range(40):  # Fingers and sleeves drag it along.
        a = r.choice((90, 270)) + r.uniform(-14, 14)
        big = r.uniform(5, 16)
        red.arc(r.uniform(0, LONG) - math.cos(math.radians(a)) * big, r.uniform(0.3, DEEP - 0.3) - math.sin(math.radians(a)) * big, big, a, a + r.uniform(0.8, 3.5) / big * 57 * r.choice((-1, 1)), r.uniform(0.12, 0.6), r.uniform(0.12, 0.42), 0.8)
        a = r.choice((90, 270)) + r.uniform(-25, 25)
        big = r.uniform(2, 9)
        blue.arc(r.uniform(0, LONG) - math.cos(math.radians(a)) * big, r.uniform(0.3, DEEP - 0.3) - math.sin(math.radians(a)) * big, big, a, a + r.uniform(0.6, 3.0) / big * 57, r.uniform(0.2, 0.8), r.uniform(0.3, 0.8), 0.6)
    blue.haze(0.5, 1.6, 61)
    speck = np.random.default_rng(8).random((h, w)) * (0.4 + c) > 0.965  # Crumbs.
    crumbs = np.asarray(Image.fromarray((speck * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255
    red.a = np.maximum(red.a, np.clip(crumbs * 1.8, 0, 1) * np.clip(red.a * 4 + 0.10, 0, 1))
    m = Image.new("L", (w * 2, h * 2), 0)
    d = ImageDraw.Draw(m)
    for i in range(620):
        x, y, a, l = r.uniform(0, w * 2), r.uniform(0, h * 2), r.gauss(0, 0.10 if i % 4 else 0.9), r.expovariate(1.1) * k * 2
        bend = r.uniform(-0.06, 0.06)
        pts = [(x + math.cos(a + bend * t) * l * t, y + math.sin(a + bend * t) * l * t) for t in np.linspace(0, 1, 8)]
        d.line(pts, fill=r.randint(40, 230), width=r.choice((2, 2, 2, 3, 5)))
    green = np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255
    out = np.stack([red.a, green, blue.a], -1)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(OUT / "tray_dust.jpg", quality=92, subsampling=0)
    print("dust", w, h)


def face(k=180):
    """What bags, belt buckles and chair backs did to the edge of the rail. The top of the picture is the bed, the bottom the lower edge.

    The smallest marks are three pixels wide, or the photographs would lose them together with their noise.
    """
    r, low, high = random.Random(17), *FACE
    w, h, s = int(LONG * k), int((high - low) * k), 2
    layers = [Image.new("L", (w * s, h * s), 0) for _ in range(3)]
    bare, dent, white = (ImageDraw.Draw(i) for i in layers)
    px = lambda x, y: (x * k * s, (high - y) * k * s)

    def scratch(d, x, y, turn, long, wide, strength, bend=0.0, ends=True):
        """A cut that begins thin, gets wide and ends thin again."""
        n = max(4, int(long * 14))
        q = [px(x + math.cos(turn + bend * t) * long * t, y + math.sin(turn + bend * t) * long * t) for t in np.linspace(0, 1, n)]
        for i, (a, b) in enumerate(zip(q, q[1:])):
            fade = math.sin(math.pi * (i + 0.7) / (n + 0.4)) ** 0.5 if ends else 1
            d.line([a, b], fill=int(255 * strength * fade), width=max(2, round(wide * k * s * (0.55 + 0.45 * fade))))
    # Hair lines along the rail, from sleeves and dusters. They are short, and lie in bundles.
    for i in range(420):
        x, y, lean = r.uniform(0, LONG), r.choice((r.uniform(low, high), r.gauss(-0.02, 0.10))), r.gauss(0, 0.05)
        for j in range(r.choice((1, 2, 3, 5))):
            scratch(bare, x + r.uniform(-0.3, 0.3), y + r.uniform(-0.10, 0.10), lean + r.gauss(0, 0.02), 0.15 + r.expovariate(2.2), r.choice((0.011, 0.014, 0.018)), r.uniform(0.25, 0.75))
    # Knocks that slid over the edge, steep ones.
    for i in range(150):
        scratch(bare, r.uniform(0, LONG), r.uniform(low, 0.25), math.pi / 2 + r.gauss(0, 0.5), r.uniform(0.06, 0.42), r.choice((0.014, 0.018, 0.026)), r.uniform(0.45, 1.0), r.gauss(0, 0.2))
    # Little dents of one to four millimetres, most of them along the edge, some with a bright rim.
    for i in range(330):
        x, y, a, b = r.uniform(0, LONG), r.choice((r.uniform(low, high), r.gauss(0.0, 0.07), r.gauss(0.0, 0.07))), 0.5 * min(0.08, 0.018 + r.expovariate(45)), r.uniform(0.5, 1)
        (x0, y0), (x1, y1) = px(x - a, y + a * b), px(x + a, y - a * b)
        if r.random() < 0.55:
            bare.arc([x0 - 3, y0 - 3, x1 + 3, y1 + 3], r.uniform(0, 120), r.uniform(200, 330), fill=r.randint(140, 255), width=5)
        dent.ellipse([x0, y0, x1, y1], fill=r.randint(120, 255))
    # Chalk: a few strokes of children who tried a stick on the metal, and grains that lie on the lip or stick below it.
    for i in range(26):
        x, y = r.uniform(0, LONG), r.uniform(low + 0.25, -0.1)
        scratch(white, x, y, r.gauss(0.2, 0.5), r.uniform(0.12, 0.7), r.uniform(0.05, 0.11), r.uniform(0.35, 0.8), r.gauss(0, 1.2))
    grains = np.asarray(layers[2].resize((w, h), Image.LANCZOS), np.float32) / 255
    rng = np.random.default_rng(23)
    up = (high - (np.arange(h) + 0.5) / k)[:, None]
    cloud = noise(w, h, 0.9 * k, 24) * 0.6 + noise(w, h, 0.25 * k, 25) * 0.4
    fine = (rng.random((h, w)).astype(np.float32) + np.roll(rng.random((h, w)), 1, 1)) * 0.16 + noise(w, h, 2.6, 26) * 0.38 + noise(w, h, 7, 27) * 0.18 + noise(w, h, 24, 28) * 0.12
    grains = grains * np.clip((fine - 0.40) * 5, 0, 1)  # Chalk only catches on what is rough.
    lies = np.clip((cloud - 0.53) * 2.8, 0, 1) * np.clip(1 - np.abs(up - 0.25) / 0.55, 0, 1)
    grains = np.maximum(grains, np.clip((fine - 0.58 + 0.16 * lies) * 9, 0, 1) * (0.12 + 0.88 * lies))
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    for i in range(1200):
        (x, y), q = px(r.uniform(0, LONG), min(high, max(low, r.choice((r.uniform(low, high), r.gauss(0.2, 0.15)))))), r.choice((1.4, 1.4, 2.0, 2.0, 3.0)) * s
        d.ellipse([x - q, y - q * r.uniform(0.6, 1), x + q, y + q], fill=r.randint(110, 255))
    grains = np.maximum(grains, np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255)
    a, b = (np.asarray(i.resize((w, h), Image.LANCZOS), np.float32) / 255 for i in layers[:2])
    out = np.stack([a * (0.55 + 0.75 * fine), b, grains * (0.94 + 0.06 * rng.random((h, w)))], -1)
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(OUT / "tray_face.jpg", quality=93, subsampling=0)
    print("face", w, h)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    board()
    dust()
    face()
