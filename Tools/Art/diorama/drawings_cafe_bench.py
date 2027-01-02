"""Draws what is printed and written on the things of Lunchbox Row in level 3, for cafe_bench.py, with Pillow. Run: python3 drawings_cafe_bench.py

bench_juice_apple, orange, berry   juice boxes as they were printed, before they were folded. From the left: front 5.2 cm, side 3.9, back
                                   5.2 and side 3.9, all 10.5 high, and then the top and the bottom above each other, 5.2 x 3.9 each
bench_crackers                     the cracker box: four strips of 12.5 cm below each other (top 7 cm, front 6.75, bottom 7, back 6.75), and
                                   its closed end right of the first strip, 7 x 6.75
bench_deli                         a sheet of waxed deli paper with red squares, 30 x 38 cm, with the grease of somebody's lunch
bench_napkin                       a paper napkin of 16.5 x 16.5 cm with a note from a mother
bench_trade                        a sticky note, 7.6 x 7.6 cm
bench_tin_rocket, bench_tin_dino   the pictures on two lunchboxes, 18 x 13.5 cm
bench_sticker                      the sticker on a banana, 2.4 x 1.9 cm
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from drawings_hall_hooks import blob, font, noise, ring, write

OUT = Path(__file__).resolve().parent / "drawings/cafe"
HAND, ROUND, PLAIN, BLACK, COMIC = "Bradley Hand Bold.ttf", "Arial Rounded Bold.ttf", "Arial Narrow Bold.ttf", "Arial Black.ttf", "Chalkboard.ttc"
INK = (40, 36, 40)


class Sheet:
    """A piece of paper measured in centimetres from its top left corner. It is drawn twice as big as it is kept."""

    def __init__(self, w, h, dense, color):
        self.w, self.h, self.k = w, h, dense * 2
        self.im = Image.new("RGB", (round(w * self.k), round(h * self.k)), color)
        self.d = ImageDraw.Draw(self.im)

    def part(self, w, h, color):
        return Sheet(w, h, self.k / 2, color)

    def paste(self, other, x, y, turn=0):
        im = other.im.rotate(turn, expand=True) if turn else other.im
        self.im.paste(im, (round(x * self.k), round(y * self.k)))

    def bar(self, x0, y0, x1, y1, color, r=0.0, line=None, wide=0.0):
        self.d.rounded_rectangle([q * self.k for q in (x0, y0, x1, y1)], r * self.k, fill=color, outline=line, width=int(wide * self.k))

    def words(self, text, x, y, high, color, name=ROUND, rim=None, thick=0.0, anchor="mm", turn=0.0, squeeze=None):
        """high: of a capital letter, in centimetres. squeeze: no wider than this."""
        f = font(name, high * self.k * 1.4)
        if squeeze:
            long = f.getlength(text) / self.k + 2 * thick
            if long > squeeze:
                f = font(name, high * self.k * 1.4 * squeeze / long)
        if not turn:
            self.d.text((x * self.k, y * self.k), text, font=f, fill=color, anchor=anchor, stroke_width=int(thick * self.k), stroke_fill=rim)
            return
        size = int(f.getlength(text) + high * self.k * 3)
        mask, both = Image.new("L", (size, size), 0), Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).text((size / 2, size / 2), text, font=f, fill=255, anchor=anchor)
        ImageDraw.Draw(both).text((size / 2, size / 2), text, font=f, fill=255, anchor=anchor, stroke_width=int(thick * self.k))
        for m, c in ((both, rim), (mask, color)):
            if c:
                m = m.rotate(turn, Image.BICUBIC)
                self.im.paste(Image.new("RGB", (size, size), c), (int(x * self.k - size / 2), int(y * self.k - size / 2)), m)

    def shape(self, points, color, line=None, wide=0.04, **k):
        """Shaded like printed fruit: lighter towards the sun."""
        blob(self.im, [(x * self.k, y * self.k) for x, y in points], color, line or color, int(wide * self.k) if line else 0, **k)

    def flat(self, points, color):
        self.d.polygon([(x * self.k, y * self.k) for x, y in points], fill=color)

    def line(self, points, color, wide):
        p = [(x * self.k, y * self.k) for x, y in points]
        self.d.line(p, fill=color, width=max(1, int(wide * self.k)), joint="curve")
        r = wide * self.k / 2
        for x, y in (p[0], p[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    def done(self):
        return self.im.resize((self.im.width // 2, self.im.height // 2), Image.LANCZOS)


def save(im, name, quality=92):
    OUT.mkdir(parents=True, exist_ok=True)
    (im if isinstance(im, Image.Image) else Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))).save(OUT / (name + ".jpg"), quality=quality)


def handled(im, rubs=(), cloud=0.05, k=60, seed=1):
    """Ink on board that was carried to school: a little cloudy, and rubbed white along its folds. rubs: (axis, where, from, to) in centimetres."""
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.5)), np.float32)
    h, w = a.shape[:2]
    a *= (1 - cloud / 2 + cloud * noise(w, h, 90, seed) + 0.02 * (noise(w, h, 2, seed + 1) - 0.5))[..., None]
    rub = np.clip((noise(w, h, 5, seed + 2) * 0.5 + noise(w, h, 24, seed + 3) * 0.5 - 0.84) * 7, 0, 1) * 0.4
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) / k
    worn = np.clip(noise(w, h, 7, seed + 4) * 1.7 - 0.45, 0, 1)
    for axis, where, lo, hi in rubs:
        u, v = (x, y) if axis == "x" else (y, x)
        rub = np.maximum(rub, np.clip(1 - np.abs(u - where) / 0.06, 0, 1) * ((v > lo) & (v < hi)) * worn)
    return a + (np.float32((244, 240, 230)) - a) * rub[..., None]


def facts(s, x, y, w, h, rows, serving):
    """The small table that nobody reads."""
    s.bar(x, y, x + w, y + h, (250, 249, 244), 0, INK, 0.03)
    s.words("Nutrition Facts", x + w / 2, y + 0.30, 0.27, INK, PLAIN, squeeze=w - 0.2)
    s.bar(x + 0.1, y + 0.53, x + w - 0.1, y + 0.60, INK)
    step = (h - 0.8) / len(rows)
    for i, (a, b) in enumerate([serving] + rows):
        q = y + 0.78 + i * step * len(rows) / (len(rows) + 1)
        s.words(a, x + 0.12, q, 0.15, INK, PLAIN, anchor="lm", squeeze=w * 0.68)
        s.words(b, x + w - 0.12, q, 0.15, INK, PLAIN, anchor="rm")
        s.bar(x + 0.1, q + 0.13, x + w - 0.1, q + 0.14, (120, 116, 116))


def barcode(s, x, y, w, h, seed=3):
    rng, q = random.Random(seed), x + 0.12
    s.bar(x, y, x + w, y + h, (250, 249, 244))
    while q < x + w - 0.16:
        t = rng.choice((0.025, 0.05, 0.075))
        s.bar(q, y + 0.08, q + t, y + h - 0.24, INK)
        q += t + rng.choice((0.03, 0.05, 0.07))
    s.words("0 52714 %05d 3" % rng.randrange(99999), x + w / 2, y + h - 0.12, 0.12, INK, PLAIN)


# ---- juice -------------------------------------------------------------------------------------------------------------

def leaf(s, x, y, long, turn, color="#4f9a35"):
    c, q = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    half = [(t * long, 0.24 * long * math.sin(math.pi * t) ** 0.8) for t in np.linspace(0, 1, 14)]
    p = half + [(a, -b) for a, b in half[::-1]]
    s.shape([(x + a * c - b * q, y + a * q + b * c) for a, b in p], color, "#2d6a24", 0.03)
    s.line([(x + c * long * 0.08, y + q * long * 0.08), (x + c * long * 0.8, y + q * long * 0.8)], (190, 220, 150), 0.03)


def fruit(s, kind, x, y, r):
    """One piece of fruit, or a few berries, with r as half its width."""
    if kind == "apple":
        s.shape(ring(x, y, r, r * 0.95, 90, lambda t: 1 + 0.055 * math.cos(2 * t) - 0.16 * math.exp(-((t - 4.712) / 0.33) ** 2) - 0.06 * math.exp(-((t - 1.571) / 0.25) ** 2)), "#d3271f", "#8e1512", 0.05)
        s.line([(x, y - r * 0.74), (x + r * 0.05, y - r * 1.0), (x + r * 0.18, y - r * 1.25)], (96, 62, 34), 0.10)
        leaf(s, x + r * 0.12, y - r * 1.02, r * 0.85, -24)
        s.flat(ring(x - r * 0.48, y - r * 0.36, r * 0.12, r * 0.22), (250, 214, 200))
    elif kind == "orange":
        s.shape(ring(x, y, r), "#f08a1c", "#b95a0c", 0.05)
        rng = random.Random(2)
        for _ in range(90):
            a, q = rng.uniform(0, math.tau), r * 0.9 * math.sqrt(rng.random())
            s.flat(ring(x + math.cos(a) * q, y + math.sin(a) * q, 0.022, None, 8), (214, 112, 20))
        s.flat(ring(x - r * 0.42, y - r * 0.45, r * 0.15, r * 0.20), (255, 222, 160))
        leaf(s, x + r * 0.02, y - r * 0.92, r * 0.95, -18)
        # Half an orange in front of it.
        u, v, q = x + r * 0.85, y + r * 0.62, r * 0.66
        s.shape(ring(u, v, q), "#f08a1c", "#b95a0c", 0.05)
        s.flat(ring(u, v, q * 0.88), (255, 244, 214))
        for i in range(9):
            a = i * math.tau / 9
            s.flat([(u + math.cos(a + d) * q * p, v + math.sin(a + d) * q * p) for d, p in ((0, 0.12), (-0.28, 0.72), (-0.14, 0.80), (0.14, 0.80), (0.28, 0.72))], (250, 164, 40))
    else:
        for i, (dx, dy, q, c, l) in enumerate(((-0.52, 0.30, 0.52, "#3b4fa8", "#232e6e"), (0.50, 0.34, 0.52, "#4a3f9c", "#2a2466"), (0.02, -0.34, 0.54, "#7d2f8e", "#4c1a5a"), (0.02, 0.66, 0.44, "#3b4fa8", "#232e6e"))):
            u, v = x + dx * r, y + dy * r
            s.shape(ring(u, v, q * r), c, l, 0.04)
            s.flat(ring(u + 0.05 * r, v - 0.06 * r, q * r * 0.36, None, 40, lambda t: 0.72 + 0.28 * math.cos(5 * t)), l)
            s.flat(ring(u - q * r * 0.45, v - q * r * 0.45, q * r * 0.13), (214, 210, 244))
        leaf(s, x - r * 0.05, y - r * 0.72, r * 0.8, -50)
        leaf(s, x + r * 0.05, y - r * 0.72, r * 0.7, -140)


FLAVOURS = {"apple": ("APPLE", (74, 152, 52), (36, 98, 34), (226, 241, 196)), "orange": ("ORANGE", (240, 148, 30), (190, 84, 12), (255, 240, 200)),
            "berry": ("BERRY", (118, 62, 150), (70, 30, 100), (236, 222, 244))}


def juice(kind):
    name, color, deep, pale = FLAVOURS[kind]
    s = Sheet(23.4, 10.5, 60, color)
    white = (252, 250, 243)

    def front():
        p = s.part(5.2, 10.5, white)
        xs = np.linspace(0, 5.2, 60)
        p.flat([(x, 4.35 + 0.28 * math.sin(x / 5.2 * math.tau + 0.6)) for x in xs] + [(5.2, 0), (0, 0)], pale)
        p.flat([(x, 4.05 + 0.28 * math.sin(x / 5.2 * math.tau + 0.6)) for x in xs] + [(5.2, 0), (0, 0)], color)
        p.flat([(x, 9.15 + 0.16 * math.sin(x / 5.2 * math.tau * 1.5)) for x in xs] + [(5.2, 10.5), (0, 10.5)], color)
        p.words("TIPPY", 2.45, 1.30, 0.86, white, ROUND, deep, 0.10, turn=6)
        p.words("SIP", 2.95, 2.45, 0.98, (255, 226, 92), ROUND, deep, 0.10, turn=6)
        p.words(name, 2.6, 3.50, 0.46, white, ROUND)
        fruit(p, kind, 2.35 if kind == "orange" else 2.6, 6.55, 1.55 if kind != "berry" else 1.75)
        for x, y, r in ((0.55, 5.1, 0.13), (4.7, 5.35, 0.17), (4.45, 4.9, 0.09), (0.62, 8.5, 0.16), (0.95, 8.15, 0.08), (4.75, 8.55, 0.10)):  # Drops.
            p.flat(ring(x, y, r), color)
            p.flat(ring(x - r * 0.3, y - r * 0.3, r * 0.3), white)
        p.words("JUICE DRINK", 1.75, 9.85, 0.25, white, ROUND)
        p.words("200 mL", 4.35, 9.85, 0.25, white, ROUND)
        return p

    def side(n):
        p = s.part(3.9, 10.5, color)
        p.bar(0.25, 0.45, 3.65, 10.05, pale, 0.25)
        if n == 0:
            facts(p, 0.45, 0.75, 3.0, 4.3, [("Calories", "90"), ("Total Fat 0 g", "0%"), ("Sodium 10 mg", "1%"), ("Sugars 21 g", ""), ("Protein 0 g", ""), ("Vitamin C", "60%")], ("Serving", "1 box"))
            p.words("Water, %s juice," % kind, 1.95, 5.45, 0.16, INK, PLAIN)
            p.words("sugar, vitamin C.", 1.95, 5.75, 0.16, INK, PLAIN)
            p.words("SHAKE WELL", 1.95, 6.40, 0.27, deep, ROUND)
            p.words("KEEP COLD", 1.95, 6.85, 0.27, deep, ROUND)
            barcode(p, 0.65, 7.45, 2.6, 1.9, len(kind))
        else:
            p.words("3 STEPS", 1.95, 1.05, 0.36, deep, ROUND)
            for i, (a, b) in enumerate((("POKE", "the straw"), ("SIP", "the juice"), ("FOLD", "the box"))):
                y = 2.35 + i * 1.75
                p.flat(ring(0.95, y, 0.46), color)
                p.words(str(i + 1), 0.95, y, 0.46, white, ROUND)
                p.words(a, 1.62, y - 0.22, 0.32, deep, ROUND, anchor="lm")
                p.words(b, 1.62, y + 0.24, 0.20, INK, PLAIN, anchor="lm")
            fruit(p, kind, 1.9, 8.2, 0.85)
            p.words("Please recycle", 1.95, 9.70, 0.17, deep, PLAIN)
        return p
    s.paste(front(), 0, 0); s.paste(side(0), 5.2, 0); s.paste(front(), 9.1, 0); s.paste(side(1), 14.3, 0)
    top = s.part(5.2, 3.9, color)
    top.bar(0.3, 0.3, 4.9, 3.6, shade(color, -0.10), 0.3)
    top.flat(ring(1.15, 2.75, 0.52), (226, 228, 230)); top.flat(ring(1.15, 2.75, 0.40), (176, 180, 184)); top.flat(ring(1.08, 2.68, 0.28), (214, 217, 220))
    top.words("POKE HERE", 3.35, 2.75, 0.26, white, ROUND)
    top.line([(1.80, 2.75), (2.10, 2.75)], white, 0.06)
    top.words("TIPPY SIP", 2.6, 1.1, 0.45, white, ROUND)
    s.paste(top, 18.2, 0)
    low = s.part(5.2, 3.9, color)
    low.words("BEST BEFORE", 2.6, 1.5, 0.24, white, PLAIN)
    low.words("SEP 30  L4 08:51", 2.6, 2.1, 0.26, INK, PLAIN)
    s.paste(low, 18.2, 3.9)
    rubs = [("x", x, 0, 10.5) for x in (0.04, 5.2, 9.1, 14.3, 18.16)] + [("y", 0.04, 0, 18.2), ("y", 10.46, 0, 18.2)]
    save(handled(s.done(), rubs, seed=len(kind) * 7), "bench_juice_" + kind)


def shade(c, k):
    return tuple(int(q + (255 - q) * k if k > 0 else q * (1 + k)) for q in c)


# ---- crackers ----------------------------------------------------------------------------------------------------------

def cracker(s, x, y, w, turn, seed=1):
    """A square cheese cracker, as its box shows it."""
    c, q = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    put = lambda a, b: (x + (a * c - b * q) * w, y + (a * q + b * c) * w)
    line = []
    for i in range(4):
        for t in np.linspace(-0.5, 0.5, 37)[:-1]:
            a, b = t, -0.5 - 0.025 * math.cos(t * math.tau * 9)
            for _ in range(i):
                a, b = -b, a
            line.append((a, b))
    s.flat([put(a * 1.0 + 0.03, b * 1.0 + 0.05) for a, b in line], (176, 92, 18))
    s.shape([put(a, b) for a, b in line], "#eb9a2e", "#b0640f", 0.04, seed=seed)
    for i in range(3):
        for j in range(3):
            s.flat([(u, v) for u, v in ring(*put((i - 1) * 0.28, (j - 1) * 0.28), 0.045 * w, None, 14)], (150, 78, 16))
    rng = random.Random(seed)
    for _ in range(26):
        u, v = put(rng.uniform(-0.42, 0.42), rng.uniform(-0.42, 0.42))
        s.bar(u - 0.025, v - 0.025, u + 0.025, v + 0.025, (255, 246, 222))


def crackers():
    orange, deep, blue, white, gold = (228, 100, 26), (168, 58, 14), (30, 74, 150), (252, 248, 236), (250, 196, 60)
    s = Sheet(19.6, 27.5, 56, orange)

    def main(h):
        p = s.part(12.5, h, orange)
        for i in range(26):  # Rays behind everything.
            a, b = i * math.tau / 26, (i + 0.5) * math.tau / 26
            p.flat([(4.9, h * 0.47)] + [(4.9 + math.cos(t) * 14, h * 0.47 + math.sin(t) * 14) for t in (a, b)], (238, 124, 34))
        p.bar(0, h - 0.62, 12.5, h, blue)
        p.flat(ring(4.85, h * 0.36, 4.5, 1.72), white); p.flat(ring(4.85, h * 0.36, 4.36, 1.58), blue)
        p.words("CAPTAIN", 4.85, h * 0.36 - 0.72, 0.56, gold, ROUND)
        p.words("CRUMB", 4.85, h * 0.36 + 0.34, 1.16, white, ROUND, (16, 40, 90), 0.06)
        p.words("CHEESE CRACKERS", 4.25, h * 0.73, 0.62, white, ROUND, deep, 0.08, squeeze=7.4)
        p.words("crunchy little squares", 2.7, h - 0.31, 0.20, white, PLAIN)
        p.words("NET WT 8 OZ (227 g)", 10.6, h - 0.31, 0.20, white, PLAIN)
        for x, y, w, t, n in ((10.7, h * 0.30, 2.5, 14, 1), (11.3, h * 0.66, 2.3, -24, 3), (9.75, h * 0.70, 2.1, 8, 2)):
            cracker(p, x, y, w, t, n)
        return p

    def plain(h):
        p = s.part(12.5, h, orange)
        p.bar(0, 0, 12.5, 0.5, blue); p.bar(0, h - 0.5, 12.5, h, blue)
        facts(p, 0.5, 0.95, 3.6, h - 1.9, [("Calories", "150"), ("Total Fat 8 g", "10%"), ("Sodium 230 mg", "10%"), ("Total Carb 17 g", "6%"), ("Sugars 0 g", ""), ("Protein 3 g", "")], ("Serving", "6 crackers"))
        p.words("CAPTAIN CRUMB", 7.9, 1.55, 0.56, white, ROUND, deep, 0.06, squeeze=6.6)
        for i, t in enumerate(("Baked with real cheese, and never", "fried. Once the bag is open, please", "fold it shut so they stay crunchy.")):
            p.words(t, 4.65, 2.5 + i * 0.42, 0.21, white, PLAIN, anchor="lm")
        barcode(p, 9.0, h - 2.35, 2.9, 1.5, 8)
        for x, t in ((5.3, 10), (7.2, -14)):
            cracker(p, x, h - 1.55, 1.45, t, int(x))
        return p
    s.paste(main(7), 0, 0); s.paste(plain(6.75), 0, 7); s.paste(plain(7), 0, 13.75); s.paste(main(6.75), 0, 20.75)
    e = s.part(7.0, 6.75, blue)
    e.words("CAPTAIN", 3.5, 2.0, 0.60, gold, ROUND); e.words("CRUMB", 3.5, 3.2, 1.05, white, ROUND)
    e.words("CHEESE CRACKERS", 3.5, 4.6, 0.36, white, ROUND)
    s.paste(e, 12.6, 0)
    rubs = [("y", y, 0, 12.5) for y in (0.04, 7, 13.75, 20.75, 27.46)] + [("x", x, 0, 27.5) for x in (0.04, 12.46)]
    save(handled(s.done(), rubs, k=56, seed=31), "bench_crackers")


# ---- paper -------------------------------------------------------------------------------------------------------------

def deli(w=30.0, h=38.0, k=44, cell=1.5):
    """Red and white squares printed on waxed paper: where two red stripes cross it is twice as red. With grease, which makes paper dark and clear."""
    wide, high = int(w * k), int(h * k)
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32) / k
    x, y = x + 0.02 * (noise(wide, high, 60, 1) - 0.5), y + 0.02 * (noise(wide, high, 60, 2) - 0.5)
    soft = lambda q: np.clip((np.abs((q / cell) % 2 - 1) - 0.5) * cell * k * 1.0 + 0.5, 0, 1)
    red = (soft(x) + soft(y)) / 2
    red = np.where(red > 0.75, 1.0, red * 1.04) * (0.93 + 0.07 * noise(wide, high, 3, 3))
    paper, ink = np.float32((247, 243, 232)), np.float32((196, 36, 34))
    a = paper + (ink - paper) * np.clip(red, 0, 1)[..., None] ** 0.9
    rng, grease = np.random.default_rng(4), np.zeros((high, wide), np.float32)
    for cx, cy, r in [(20, 25, 2.6), (12.0, 29.5, 1.5), (23.5, 15.0, 1.2), (8.0, 9.5, 1.8)] + [(rng.uniform(1, 29), rng.uniform(1, 37), rng.uniform(0.12, 0.6)) for _ in range(46)]:
        far = np.hypot(x - cx, y - cy) / r + 0.55 * (noise(wide, high, 46, int(cx * 9)) - 0.5) + 0.25 * (noise(wide, high, 14, int(cy * 9)) - 0.5)
        grease = np.maximum(grease, np.clip((1 - far) * 9, 0, 1) * (0.55 + 0.45 * np.clip(far * 1.2, 0, 1) ** 4))
    a *= (1 - 0.17 * grease[..., None] * np.float32((0.7, 1.0, 1.5)))
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), "bench_deli")


def handwritten(s, lines, color, wide, seed=1):
    """Lines of writing that do not stay quite straight. lines: (words, x, y, high, turn)."""
    for words, x, y, high, turn in lines:
        s.words(words, x, y, high, color, HAND, color, wide, turn=turn or 0.01)


def napkin():
    """Two-ply paper with a pressed edge, folded twice, and blue ballpoint on it."""
    w = 16.5
    s = Sheet(w, w, 50, (247, 244, 236))
    blue, red = (38, 62, 140), (200, 44, 52)
    handwritten(s, [("Have a great", 7.9, 3.9, 1.15, 3), ("day, Max!", 7.5, 6.35, 1.25, 2), ("Eat the apple too.", 7.9, 9.0, 0.82, 1.5), ("Love, Mom", 9.1, 12.3, 1.12, 4)], blue, 0.022)
    heart = [(14.5 + 0.062 * 16 * math.sin(t) ** 3, 12.0 - 0.062 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))) for t in np.linspace(0, math.tau, 60)]
    s.line(heart, red, 0.10)
    s.line([(x + 0.12 * math.sin(i * 2.1), y) for i, (x, y) in enumerate((13.8 + 0.10 * j, 11.55 + 0.9 * (j % 2) * 0.5 + 0.05 * j) for j in range(14))], red, 0.05)
    face = (3.9, 12.3)
    s.line([(face[0] + math.cos(t) * 1.15, face[1] + math.sin(t) * 1.12) for t in np.linspace(0.2, 6.6, 60)], blue, 0.07)
    for dx in (-0.38, 0.40):
        s.line([(face[0] + dx, face[1] - 0.48), (face[0] + dx + 0.02, face[1] - 0.16)], blue, 0.10)
    s.line([(face[0] + math.cos(t) * 0.62, face[1] + 0.10 + math.sin(t) * 0.56) for t in np.linspace(0.25, 2.9, 24)], blue, 0.07)
    a = np.asarray(s.done(), np.float32)
    h = a.shape[0]
    y, x = np.mgrid[0:h, 0:h].astype(np.float32) / 50
    edge = np.minimum.reduce((x, y, w - x, w - y))
    dots = (np.sin(x * math.tau / 0.26) * np.sin(y * math.tau / 0.26) > 0.35) & (edge > 0.35) & (edge < 1.35)
    a *= 1 - 0.055 * dots[..., None]
    a *= (0.985 + 0.03 * (noise(h, h, 4, 5) - 0.5) + 0.02 * noise(h, h, 50, 6))[..., None]
    for cx, cy, r in ((13.9, 3.2, 0.9), (14.6, 4.6, 0.35), (2.2, 15.2, 0.5)):  # Apple juice.
        far = np.hypot(x - cx, y - cy) / r + 0.35 * (noise(h, h, 20, 7) - 0.5)
        a *= 1 - (np.clip((1 - far) * 8, 0, 1) * (0.05 + 0.13 * np.clip(far, 0, 1) ** 6))[..., None] * np.float32((0.6, 1.0, 2.0))
    save(a, "bench_napkin")


def trade():
    s = Sheet(7.6, 7.6, 84, (244, 224, 120))
    handwritten(s, [("Trade?", 3.5, 1.75, 0.92, 4), ("my cookie", 3.8, 3.35, 0.66, 2), ("for your chips", 3.8, 4.65, 0.62, 3), ("- Zoe", 5.3, 6.35, 0.66, 2)], (70, 66, 74), 0.016)
    a = np.asarray(s.done(), np.float32)
    h = a.shape[0]
    save(a * (0.97 + 0.05 * noise(h, h, 120, 3))[..., None], "bench_trade")


# ---- lunchbox pictures -------------------------------------------------------------------------------------------------

def old_print(im, seed):
    """Printed on tin long ago: a fine raster, faded, with scratches."""
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.6)), np.float32)
    h, w = a.shape[:2]
    a *= (0.95 + 0.08 * noise(w, h, 130, seed) + 0.03 * (noise(w, h, 2, seed + 1) - 0.5))[..., None]
    grey = a.mean(-1, keepdims=True)
    return a + (grey - a) * 0.10 + 6


def rocket():
    s = Sheet(18, 13.5, 44, (24, 48, 104))
    rng, white = random.Random(5), (250, 244, 226)
    for _ in range(90):
        x, y, r = rng.uniform(0, 18), rng.uniform(0, 13.5), rng.choice((0.03, 0.05, 0.08))
        s.flat(ring(x, y, r, None, 10), (236, 226, 190))
    s.shape(ring(14.6, 3.6, 2.1), "#e0983a", "#8a4c16", 0.07)
    for dy in (-0.9, -0.2, 0.6):
        s.line([(14.6 - math.sqrt(4.2 - dy * dy) * 0.96, 3.6 + dy), (14.6, 3.75 + dy), (14.6 + math.sqrt(4.2 - dy * dy) * 0.96, 3.55 + dy)], (196, 112, 38), 0.16)
    s.line([(14.6 + math.cos(t) * 3.3, 3.6 + math.sin(t) * 0.8 - math.cos(t) * 0.6) for t in np.linspace(-0.25, 3.4, 50)], (244, 220, 150), 0.22)
    s.shape([(x, 12.0 + 0.5 * math.sin(x * 0.5)) for x in np.linspace(-0.5, 18.5, 40)] + [(18.5, 14), (-0.5, 14)], "#b9b4c4", "#6d6880", 0.07)
    for x, y, r in ((3, 13.0, 0.7), (8.6, 13.1, 0.5), (13.4, 12.8, 0.9)):
        s.flat(ring(x, y, r, r * 0.35), (142, 136, 156))
    turn = math.radians(38)
    at = lambda a, b: (7.4 + a * math.cos(turn) + b * math.sin(turn), 6.9 + a * math.sin(turn) * 1.0 - b * math.cos(turn))
    for k, c in ((1.0, "#e2622a"), (0.62, "#f7cf4a")):
        s.shape([at(a * k, -3.1 - b * k) for a, b in ((-0.8, 0), (-1.0, 1.0), (-0.45, 1.5), (-0.25, 2.5), (0.15, 1.6), (0.5, 2.1), (0.95, 0.9), (0.8, 0))], c)
    for m in (-1, 1):
        s.shape([at(m * a, b) for a, b in ((0.9, -0.6), (2.2, -2.2), (2.2, -3.6), (0.9, -2.7))], "#c8322a", "#6e1612", 0.07)
    hull = [(1.25 * (1 - abs(q) ** 2.4) ** 0.8, q * 4.2 + 0.6) for q in np.linspace(-0.86, 1, 40)]
    s.shape([at(a, b) for a, b in hull] + [at(-a, b) for a, b in hull[::-1]], "#efe9da", "#6d6a70", 0.07)
    nose = [(a, b) for a, b in hull if b > 2.9]
    s.shape([at(a, b) for a, b in nose] + [at(-a, b) for a, b in nose[::-1]], "#c8322a", "#6e1612", 0.07)
    s.flat([at(a, b) for a, b in ring(0, 1.3, 0.78)], (110, 64, 40)); s.shape([at(a, b) for a, b in ring(0, 1.3, 0.60)], "#7fc0dc", "#2b5a78", 0.05)
    s.words("ROCKET", 12.9, 7.6, 1.35, (250, 204, 74), ROUND, (140, 36, 24), 0.14, turn=6)
    s.words("LUNCH", 13.4, 9.6, 1.35, white, ROUND, (140, 36, 24), 0.14, turn=6)
    save(old_print(s.done(), 3), "bench_tin_rocket")


def dino():
    s = Sheet(18, 13.5, 44, (250, 214, 116))
    s.flat(ring(14.3, 3.4, 1.7), (246, 150, 62))
    for i in range(16):
        a = i * math.tau / 16
        s.line([(14.3 + math.cos(a) * 2.05, 3.4 + math.sin(a) * 2.05), (14.3 + math.cos(a) * 2.6, 3.4 + math.sin(a) * 2.6)], (246, 150, 62), 0.2)
    s.shape([(-0.5, 9.6), (2.4, 7.4), (5.0, 9.3), (8.4, 6.6), (12.0, 9.4), (15.3, 7.7), (18.5, 9.6), (18.5, 14), (-0.5, 14)], "#d98f4c", "#a5622c", 0.05)
    s.shape([(x, 10.9 + 0.35 * math.sin(x * 0.7 + 1)) for x in np.linspace(-0.5, 18.5, 40)] + [(18.5, 14), (-0.5, 14)], "#6fa04a", "#42692c", 0.07)
    green, line = "#4c9a6a", "#1f5238"
    back = [(1.0, 9.9), (2.4, 9.3), (3.7, 8.3), (4.9, 7.1), (6.6, 6.5), (8.3, 6.9), (9.2, 6.4), (9.5, 4.8), (9.6, 3.3), (10.2, 2.3), (11.4, 2.05), (12.6, 2.6), (12.9, 3.3), (12.3, 3.9), (11.2, 4.0), (11.0, 5.2), (10.9, 7.0), (10.2, 8.6), (9.9, 9.3), (10.0, 11.5), (8.9, 11.5), (8.7, 9.9), (6.2, 10.0), (6.1, 11.5), (4.9, 11.5), (4.8, 9.8), (3.2, 10.1), (1.1, 10.3)]
    from drawings_books import smooth
    s.shape(smooth(back, True, 0.15), green, line, 0.09)
    for x, y, r in ((5.6, 7.8, 0.42), (7.0, 7.5, 0.5), (8.3, 8.1, 0.36), (6.3, 8.7, 0.3), (10.2, 5.4, 0.26), (10.4, 6.6, 0.3), (3.9, 9.0, 0.26)):
        s.flat(ring(x, y, r, r * 0.8), (62, 126, 84))
    s.flat(ring(11.3, 2.85, 0.30), (252, 250, 240)); s.flat(ring(11.38, 2.88, 0.15), (24, 28, 28))
    s.line([(11.5, 3.55), (12.1, 3.55), (12.6, 3.3)], (24, 66, 44), 0.08)
    s.words("DINO", 4.3, 2.3, 1.65, (200, 52, 40), ROUND, (252, 246, 224), 0.16, turn=5)
    s.words("MUNCH!", 4.9, 4.5, 1.30, (200, 52, 40), ROUND, (252, 246, 224), 0.16, turn=5)
    save(old_print(s.done(), 9), "bench_tin_dino")


def sticker():
    s = Sheet(2.4, 1.9, 150, (232, 196, 60))
    s.flat(ring(1.2, 0.95, 1.16, 0.91), (26, 72, 150)); s.flat(ring(1.2, 0.95, 1.06, 0.81), (246, 206, 60)); s.flat(ring(1.2, 0.95, 1.0, 0.75), (26, 72, 150))
    s.words("BONGO", 1.2, 0.75, 0.34, (252, 248, 236), ROUND); s.words("BANANAS", 1.2, 1.18, 0.21, (246, 206, 60), ROUND)
    save(s.done(), "bench_sticker")


if __name__ == "__main__":
    for kind in FLAVOURS:
        juice(kind)
    crackers(); deli(); napkin(); trade(); rocket(); dino(); sticker()
