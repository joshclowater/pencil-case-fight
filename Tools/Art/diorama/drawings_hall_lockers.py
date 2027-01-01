"""Draws what is stuck and scratched into the lockers of level 2, with Pillow. Run: python3 drawings_hall_lockers.py

lockers_wear    how used the paint is, 16 x 16 units, and it repeats. Red: scratches down to the metal. Green: chips that have
                begun to rust. Blue: hands, shoes and dust that only make it dull.
lockers_photo1  to 4: instant photographs of a lake, a snowman, a birthday cake and a bus
lockers_mirror  the hallway and its window in the mirror, out of focus
lockers_week    a timetable on a sheet of A4
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "drawings/hall"
SIDE = 3072


def noise(w, h, cell, seed):
    """Smooth noise from 0 to 1 that repeats, with spots of about cell pixels."""
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((h, w)))
    y, x = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    a = np.fft.irfft2(f * np.exp(-2 * (math.pi * cell * 0.4) ** 2 * (x ** 2 + y ** 2)), (h, w))
    return np.clip(0.5 + a / a.std() * 0.18, 0, 1).astype(np.float32)


def line(d, points, wide, value):
    """Drawn nine times, so that what leaves the picture on one side comes back on the other."""
    lo = [min(p[i] for p in points) for i in (0, 1)]
    hi = [max(p[i] for p in points) for i in (0, 1)]
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if hi[0] + i * SIDE > -9 and lo[0] + i * SIDE < SIDE + 9 and hi[1] + j * SIDE > -9 and lo[1] + j * SIDE < SIDE + 9:
                d.line([(x + i * SIDE, y + j * SIDE) for x, y in points], fill=value, width=wide)


def scratch(rng, x, y, turn, long, bend):
    out = []
    for i in range(13):
        out.append((x, y))
        x, y = x + math.cos(turn) * long / 12, y + math.sin(turn) * long / 12
        turn += bend / 12 + rng.gauss(0, 0.012)
    return out


def wear():
    rng = random.Random(4)
    deep, dull = Image.new("L", (SIDE, SIDE)), Image.new("L", (SIDE, SIDE))
    a, b = ImageDraw.Draw(deep), ImageDraw.Draw(dull)
    spot = lambda: (rng.random() * SIDE, rng.random() * SIDE)
    # Hair-thin marks everywhere, most of them only in the gloss of the paint.
    for _ in range(1500):
        line(b, scratch(rng, *spot(), rng.uniform(0, math.pi), rng.expovariate(1 / 150) + 20, rng.gauss(0, 0.5)), 1, rng.randint(50, 170))
    for _ in range(170):
        line(a, scratch(rng, *spot(), rng.uniform(0, math.pi), rng.expovariate(1 / 90) + 12, rng.gauss(0, 0.4)), 1, rng.randint(70, 190))
    # Where something was pushed about: bundles of nearly parallel lines.
    for _ in range(26):
        x, y = spot()
        turn, bend, long = rng.uniform(0, math.pi), rng.gauss(0, 0.7), rng.uniform(80, 420)
        for _ in range(rng.randint(3, 13)):
            p = scratch(rng, x + rng.gauss(0, 14), y + rng.gauss(0, 14), turn + rng.gauss(0, 0.05), long * rng.uniform(0.3, 1), bend)
            line(b, p, rng.choice((1, 2, 3)), rng.randint(70, 200))
            if rng.random() < 0.28:
                line(a, p[2:9], 1, rng.randint(110, 230))
    for _ in range(16):
        line(a, scratch(rng, *spot(), rng.uniform(0, math.pi), rng.uniform(60, 260), rng.gauss(0, 0.3)), rng.choice((2, 2, 3)), rng.randint(150, 240))
    skip = 0.35 + 0.65 * np.clip((noise(SIDE, SIDE, 9, 1) - 0.42) * 6, 0, 1)  # A scratch is not equally deep everywhere.
    r = np.asarray(deep.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255 * skip * 1.35
    few, fine = noise(SIDE, SIDE, 260, 2), noise(SIDE, SIDE, 7, 3)
    g = np.clip((noise(SIDE, SIDE, 22, 5) * 0.75 + fine * 0.25 + (few - 0.5) * 0.45 - 0.985) * 30, 0, 1)
    smear = np.clip((noise(SIDE, SIDE, 300, 6) * 0.55 + noise(SIDE, SIDE, 90, 7) * 0.3 + noise(SIDE, SIDE, 5, 9) * 0.15 - 0.45) * 1.6, 0, 1)
    b = np.clip(np.asarray(dull.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255 * 0.8 + smear * 0.5, 0, 1)
    save(np.stack([np.clip(r, 0, 1), g, b], 2) * 255, "lockers_wear", 88)


def save(a, name, quality=92):
    OUT.mkdir(parents=True, exist_ok=True)
    (a if isinstance(a, Image.Image) else Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))).save(OUT / (name + ".jpg"), quality=quality)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(c):
    return np.float32([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])


class Scene:
    """A small picture made of soft light and shapes. X and Y go from 0 to 1, Y downwards."""

    def __init__(self, stops, seed, n=480):
        """stops: (Y, colour) of the background from top to bottom."""
        self.n, self.seed = n, seed
        self.y, self.x = np.mgrid[0:1:n * 1j, 0:1:n * 1j].astype(np.float32)
        ys = [q[0] for q in stops]
        self.a = np.stack([np.interp(self.y, ys, [rgb(q[1])[k] for q in stops]) for k in range(3)], 2)

    def lay(self, color, k):
        color = rgb(color) if isinstance(color, str) else color
        self.a = self.a * (1 - k[..., None]) + color * k[..., None]

    def spot(self, x, y, r, color, k=1.0, soft=0.25, flat=1.0):
        d = np.hypot(self.x - x, (self.y - y) / flat) / r
        self.lay(color, k * (1 - smooth(1 - soft, 1 + soft, d)))

    def ball(self, x, y, r, color, dark, flat=1.0, rough=0.05):
        """A round thing with the light from the upper left."""
        u, v = (self.x - x) / r, (self.y - y) / r / flat
        d = np.hypot(u, v)
        h = np.sqrt(np.clip(1 - d * d, 0, 1))
        light = np.clip(-0.55 * u - 0.5 * v + 0.67 * h, 0, 1) + rough * (noise(self.n, self.n, 5, self.seed + int(x * 99 + y * 77)) - 0.5) * 4
        c = rgb(dark) + (rgb(color) - rgb(dark)) * np.clip(light, 0, 1.15)[..., None]
        self.lay(c, 1 - smooth(1 - 0.012 / r, 1 + 0.012 / r, d))

    def shape(self, points, color, blur=1.2, shade=0.0):
        im = Image.new("L", (self.n * 2, self.n * 2))
        ImageDraw.Draw(im).polygon([(x * self.n * 2, y * self.n * 2) for x, y in points], fill=255)
        k = np.asarray(im.resize((self.n, self.n), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur)), np.float32) / 255
        xs = [q[0] for q in points]
        c = rgb(color) * (1 + shade * (0.5 - (self.x - min(xs)) / (max(xs) - min(xs))))[..., None] if shade else color
        self.lay(c, k)

    def bokeh(self, n, colors, high, k=0.35, big=0.06):
        r = random.Random(self.seed)
        for _ in range(n):
            self.spot(r.random(), r.uniform(0, high), r.uniform(0.3, 1) * big, r.choice(colors), k * r.uniform(0.4, 1), 0.10)


def lake():
    """Two friends on a jetty against the sunset."""
    s = Scene([(0, "#3f4d73"), (0.25, "#a06a72"), (0.45, "#f09a55"), (0.56, "#ffd58a"), (0.565, "#8a5a4a"), (0.7, "#a5664f"), (1, "#27304a")], 21)
    s.spot(0.64, 0.50, 0.30, "#ffdf9a", 0.6, 0.9)
    s.spot(0.64, 0.50, 0.050, "#fffbe6", 1, 0.3)
    far = 0.545 - 0.05 * noise(480, 480, 45, 3)[200][None] * np.ones((480, 1), np.float32)
    s.lay("#3a2d3c", smooth(far - 0.006, far + 0.006, s.y) * (1 - smooth(0.560, 0.566, s.y)))
    shine = np.exp(-((s.x - 0.64) / (0.03 + 0.16 * (s.y - 0.56))) ** 2) * (s.y > 0.565) * smooth(0.45, 0.62, noise(480, 480, 4, 5)[:, :1] * 0.6 + noise(480, 480, 7, 6) * 0.4)
    s.lay("#ffe0a0", np.clip(shine, 0, 1) * 0.9)
    black = "#17141d"
    s.shape([(0.0, 0.86), (0.60, 0.80), (0.60, 0.825), (0.0, 0.905)], black)
    for x in (0.12, 0.33, 0.55):
        s.shape([(x, 0.8), (x + 0.02, 0.8), (x + 0.02, 1), (x, 1)], black)
    for x, h, e in ((0.26, 0.90, 1), (0.42, 1.0, -1)):
        y = 0.83 - (x - 0.26) * 0.12
        s.spot(x, y - 0.325 * h, 0.033, black, 1, 0.08, 1.15)
        s.shape([(x - 0.045, y - 0.27 * h), (x + 0.045, y - 0.27 * h), (x + 0.04, y - 0.12 * h), (x + 0.045, y), (x + 0.012, y), (x, y - 0.11 * h), (x - 0.012, y), (x - 0.045, y), (x - 0.04, y - 0.12 * h)], black)
        s.shape([(x + e * 0.03, y - 0.27 * h), (x + e * 0.055, y - 0.26 * h), (x + e * 0.095, y - 0.345 * h), (x + e * 0.08, y - 0.355 * h)], black)
        s.shape([(x - e * 0.03, y - 0.27 * h), (x - e * 0.055, y - 0.26 * h), (x - e * 0.06, y - 0.13 * h), (x - e * 0.042, y - 0.13 * h)], black)
    return s


def snow():
    """A snowman with a red scarf."""
    s = Scene([(0, "#9db4cc"), (0.45, "#c9d3da"), (0.60, "#dfe2e2"), (0.62, "#d9e0e8"), (1, "#f2f4f6")], 22)
    r = random.Random(4)
    for i in range(26):
        x, h = r.random(), r.uniform(0.18, 0.42)
        s.shape([(x, 0.62 - h), (x + h * 0.23, 0.63), (x - h * 0.23, 0.63)], ("#54685f", "#6d8079", "#45584f")[i % 3], 7)
    s.lay("#a9bace", smooth(0.5, 0.9, noise(480, 480, 40, 9)) * smooth(0.62, 0.7, s.y) * 0.5)
    s.spot(0.62, 0.90, 0.24, "#8ba0bd", 0.75, 0.5, 0.22)
    for y, k in ((0.765, 0.175), (0.535, 0.125), (0.355, 0.088)):
        s.ball(0.45, y, k, "#fdfcf8", "#8596b4", 0.94, 0.02)
    s.shape([(0.36, 0.425), (0.54, 0.425), (0.55, 0.465), (0.35, 0.465)], "#b8242a", 1.5, 0.5)
    s.shape([(0.49, 0.45), (0.545, 0.45), (0.575, 0.63), (0.515, 0.64)], "#a81f26", 1.5, 0.4)
    s.shape([(0.44, 0.35), (0.44, 0.372), (0.345, 0.378)], "#d9762a", 1)
    for x, y, k in ((0.415, 0.325, 0.011), (0.475, 0.322, 0.011), (0.44, 0.52, 0.013), (0.445, 0.58, 0.013)):
        s.spot(x, y, k, "#22222a", 1, 0.2)
    s.shape([(0.385, 0.16), (0.515, 0.155), (0.52, 0.28), (0.39, 0.285)], "#2b2b35", 1.2, 0.5)
    s.shape([(0.34, 0.275), (0.565, 0.268), (0.565, 0.292), (0.34, 0.299)], "#2b2b35", 1.2, 0.5)
    for e, x in ((-1, 0.335), (1, 0.565)):
        for (a, b), (c, d) in ((((0, 0), (0.16, -0.12))), ((0.10, -0.075), (0.115, -0.155)), ((0.10, -0.075), (0.18, -0.07))):
            s.shape([(x + e * a, 0.52 + b), (x + e * c, 0.52 + d), (x + e * c, 0.527 + d), (x + e * a, 0.533 + b)], "#4a3830", 0.9)
    s.bokeh(70, ("#ffffff",), 1, 0.8, 0.010)
    return s


def cake():
    """A birthday cake in a dark room, lit by its candles."""
    s = Scene([(0, "#1e1420"), (0.5, "#3a2226"), (0.72, "#5a3424"), (1, "#3a2016")], 23)
    s.bokeh(16, ("#e8a24a", "#c05a48", "#5d86b8", "#d9c06a"), 0.5, 0.35)
    s.spot(0.5, 0.45, 0.5, "#c8742c", 0.55, 0.9)
    s.spot(0.5, 0.86, 0.40, "#e8ddc8", 1, 0.04, 0.24)
    side = np.clip(1.05 - ((s.x - 0.5) / 0.30) ** 2 * 0.55, 0, 1)[..., None]
    inside = ((np.abs(s.x - 0.5) < 0.29) & (s.y > 0.56) & (s.y < 0.85)).astype(np.float32)
    s.lay(rgb("#f0c9a0") * side, inside)
    s.spot(0.5, 0.85, 0.29, rgb("#f0c9a0") * side, 1, 0.02, 0.24)
    s.lay(rgb("#c9506a") * side, inside * (np.abs(s.y - 0.72 - 0.06 * (1 - ((s.x - 0.5) / 0.29) ** 2)) < 0.014))
    s.spot(0.5, 0.56, 0.29, "#ffe6bf", 1, 0.02, 0.24)
    for i in range(15):
        q = i / 15 * math.tau
        s.ball(0.5 + math.cos(q) * 0.262, 0.56 + math.sin(q) * 0.060, 0.021, "#ff9aa6", "#a33f55")
    for i, x in enumerate((0.33, 0.41, 0.50, 0.59, 0.67)):
        y = 0.56 + (0.035, -0.02, 0.04, -0.02, 0.03)[i]
        s.shape([(x - 0.009, y - 0.17), (x + 0.009, y - 0.17), (x + 0.009, y), (x - 0.009, y)], ("#7fb4d8", "#f4e08a", "#ef8f9a", "#a7d39a", "#f4e08a")[i], 0.8, 0.5)
        s.spot(x, y - 0.205, 0.085, "#ffb04a", 0.5, 0.95)
        s.spot(x, y - 0.205, 0.014, "#fff3c0", 1, 0.4, 2.0)
    return s


def bus():
    """The yellow bus of the field trip."""
    s = Scene([(0, "#9cc4de"), (0.45, "#dfe9e6"), (0.60, "#8fa070"), (0.74, "#7f8b62"), (0.76, "#77757a"), (1, "#5f5d62")], 24)
    s.bokeh(40, ("#5d7f45", "#7a9a55", "#48683a", "#8fae62"), 0.55, 0.9, 0.12)
    s.lay("#bcd6e2", 0.6 * (1 - smooth(0, 0.42, s.y)))
    s.spot(0.52, 0.845, 0.44, "#2f2d33", 0.8, 0.4, 0.09)
    s.shape([(0.10, 0.32), (0.13, 0.285), (0.74, 0.285), (0.77, 0.33), (0.78, 0.52), (0.91, 0.545), (0.935, 0.60), (0.935, 0.78), (0.09, 0.78)], "#eab02a", 1.2, 0.35)
    s.shape([(0.13, 0.285), (0.74, 0.285), (0.755, 0.305), (0.115, 0.305)], "#f8dc8a", 1.5)
    for i in range(6):
        x = 0.135 + i * 0.088
        s.shape([(x, 0.36), (x + 0.07, 0.36), (x + 0.07, 0.475), (x, 0.475)], "#33434e", 0.9, -0.5)
        s.shape([(x, 0.36), (x + 0.045, 0.36), (x + 0.01, 0.475), (x, 0.475)], "#86a3b2", 1.5)
    s.shape([(0.675, 0.35), (0.755, 0.35), (0.765, 0.51), (0.675, 0.51)], "#7f9cab", 0.9, 0.6)
    for y in (0.555, 0.645):
        s.shape([(0.09, y), (0.78, y), (0.78, y + 0.013), (0.09, y + 0.013)], "#2b292b", 0.8)
    s.shape([(0.09, 0.755), (0.945, 0.755), (0.945, 0.785), (0.09, 0.785)], "#2b292b", 1)
    s.spot(0.925, 0.64, 0.020, "#fff4cf", 1, 0.3)
    for x in (0.235, 0.80):
        s.ball(x, 0.785, 0.068, "#3c3a3f", "#131216", rough=0.02)
        s.ball(x, 0.785, 0.030, "#d8d2c4", "#6f6a62", rough=0.02)
    return s


def photo(n, scene, words):
    """An instant photograph: a white card, its picture a little faded and warm."""
    a = np.asarray(Image.fromarray(np.clip(scene.a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9)), np.float32) / 255
    a = a * (1 - 0.35 * ((scene.x - 0.5) ** 2 + (scene.y - 0.5) ** 2) * 2)[..., None]
    a = 0.07 + a * 0.90 * np.float32([1.02, 0.97, 0.88]) + np.random.default_rng(n).normal(0, 0.016, (480, 480, 1))
    card = np.full((660, 540, 3), (241, 238, 229), np.float32) + noise(540, 660, 60, n)[..., None] * 10 - 5
    card[36:516, 30:510] = a * 255
    card = Image.fromarray(np.clip(card, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(card)
    d.text((270, 580), words, font=ImageFont.truetype("/System/Library/Fonts/Noteworthy.ttc", 62), fill="#3b3a44", anchor="mm")
    save(card, "lockers_photo%d" % n)


def mirror():
    """What one would see over one's shoulder: the other side of the hallway with the low sun in its window."""
    w, h = 720, 1040
    im = Image.new("RGB", (w, h), "#bfae92")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 700, w, h), fill="#8b8069")
    d.rectangle((0, 690, w, 722), fill="#75695a")
    d.rectangle((-20, 90, 150, 740), fill="#5b7080")
    d.rectangle((150, 90, 158, 740), fill="#33424c")
    d.rectangle((250, 60, 690, 600), fill="#e9dcc0")
    for i in range(3):
        for j in range(3):
            d.rectangle((274 + i * 138, 84 + j * 172, 388 + i * 138, 236 + j * 172), fill=("#fff8e2", "#fdf0cc", "#f6e7ba")[j])
    d.polygon([(220, h), (420, 745), (700, 745), (w, h)], fill="#d9c49c")
    im = im.filter(ImageFilter.GaussianBlur(8))
    a = np.asarray(im, np.float32)
    a = a * (0.80 + 0.2 * np.linspace(0, 1, w)[None, :, None])
    save(a, "lockers_mirror")


def week():
    """A timetable, printed and filled in by hand."""
    w, h = 840, 1188
    im = Image.fromarray((np.full((h, w, 3), (243, 239, 226), np.float32) + noise(w, h, 90, 8)[..., None] * 12 - 6).astype(np.uint8))
    d = ImageDraw.Draw(im)
    bold, hand = (ImageFont.truetype(p, s) for p, s in (("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", 58), ("/System/Library/Fonts/Noteworthy.ttc", 38)))
    d.text((w / 2, 88), "MY WEEK", font=bold, fill="#33506b", anchor="mm")
    # Every subject has its colour, everybody eats at the same time, and no day is like the other.
    color = {"math": "#c3d2e2", "art": "#e8bfb2", "gym": "#bcd3c0", "music": "#dccbe0", "read": "#f0d9a0", "lab": "#c9dcd8", "choir": "#dccbe0", "write": "#f0d9a0", "lunch": "#f6f1e4", "home": "#f6f1e4"}
    days = (("math", "read", "art", "art", "lunch", "gym", "write", "choir"), ("write", "math", "lab", "read", "lunch", "music", "math", "home"), ("gym", "gym", "read", "math", "lunch", "write", "lab", "lab"),
            ("read", "music", "math", "write", "lunch", "art", "read", "gym"), ("math", "write", "choir", "read", "lunch", "lab", "art", "home"))
    for i, day in enumerate(days):
        x = 60 + i * 146
        d.rectangle((x, 160, x + 136, 220), fill="#33506b")
        d.text((x + 68, 189), "MTWTF"[i], font=hand, fill="#f6f1e2", anchor="mm")
        for j, word in enumerate(day):
            y = 232 + j * 112
            d.rectangle((x, y, x + 136, y + 102), fill=color[word], outline="#8d9298", width=2)
            d.text((x + 68, y + 48), word, font=hand, fill="#40414c", anchor="mm")
    save(im, "lockers_week")


if __name__ == "__main__":
    wear()
    for i, (scene, words) in enumerate(((lake, "the lake"), (snow, "snow day"), (cake, "I am 9 !"), (bus, "field trip!"))):
        photo(i + 1, scene(), words)
    mirror()
    week()
