"""Children's crayon drawings, paint splats and the garden behind the windows. They are textures for backdrops_room.py.

python3 drawings_room.py writes them all to drawings/room. Everything is measured in tenths of a sheet: a square sheet is
10 wide and 10 high, the origin is at the bottom left and y goes up. The seed comes from the name, so a rerun gives the
same pictures.
"""
import math
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent / "drawings/room"
RED, ORANGE, YELLOW, GREEN, BLUE = (206, 62, 56), (232, 136, 58), (242, 196, 70), (108, 166, 78), (72, 122, 190)
PURPLE, PINK, SKY, BROWN, TEAL = (138, 96, 178), (228, 122, 150), (140, 186, 222), (146, 96, 62), (78, 164, 158)
INK, CREAM, GOLD = (74, 62, 62), (244, 210, 126), (226, 160, 48)
PAPER = (250, 245, 233)


def ell(cx, cy, rx, ry=None, a0=0, a1=360, n=48):
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + rx * np.cos(a), cy + (rx if ry is None else ry) * np.sin(a)], 1)


def star(cx, cy, r, inner=0.48, turn=90, points=5):
    a = np.radians(turn + np.arange(points * 2) * 180 / points)
    k = np.where(np.arange(points * 2) % 2 == 0, r, r * inner)
    return np.stack([cx + k * np.cos(a), cy + k * np.sin(a)], 1)


def curve(points, n=14):
    """A smooth line through the points."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2
                  + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)]
    return np.vstack(out + [p[-1:]])


class Sheet:
    """A sheet of drawing paper. Wax only sticks to the high parts of the paper, so the grain shows through."""

    def __init__(self, name, w=10.0, h=10.0, paper=PAPER, px=56):
        self.name, self.w, self.h, self.px = name, w, h, px
        self.W, self.H = int(w * px), int(h * px)
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        n = self.noise(1.0) * 0.6 + self.noise(2.2) * 0.5
        self.tooth = np.clip(0.5 + n * 0.22, 0, 1)
        self.rgb = np.array(paper, np.float32) * (1 + 0.012 * self.noise(40) + 0.01 * n)[..., None]

    def noise(self, blur):
        a = self.rng.standard_normal((self.H, self.W)).astype(np.float32)
        q = 1 if blur < 4 else 4  # Wide noise is made small and blown up, which is much quicker.
        for axis in (0, 1):
            f = np.fft.rfftfreq(a[::q, ::q].shape[axis]).reshape((-1, 1) if axis == 0 else (1, -1))
            small = a[::q, ::q] if axis == 0 else small
            small = np.fft.irfft(np.fft.rfft(small, axis=axis) * np.exp(-2 * (math.pi * f * blur / q) ** 2), small.shape[axis], axis=axis)
        a = np.asarray(Image.fromarray(small.astype(np.float32)).resize((self.W, self.H), Image.BICUBIC))
        return (a - a.mean()) / a.std()

    def shaky(self, p, amount=0.05, closed=False):
        """Walks along a line with a small child's hand."""
        p = np.asarray(p, float)
        p = np.vstack([p, p[:1]]) if closed else p
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        n = max(4, int(d[-1] / 0.12))
        t = np.linspace(0, d[-1], n)
        out = np.stack([np.interp(t, d, p[:, i]) for i in (0, 1)], 1)
        for i in (0, 1):
            for wave, power in ((1.7, 1.0), (0.6, 0.5)):
                out[:, i] += amount * power * np.sin(t / wave * math.tau + self.rng.uniform(0, 7))
        return out

    def wax(self, draw, color, press, soft=0.7):
        im = Image.new("L", (self.W * 2, self.H * 2))
        draw(ImageDraw.Draw(im), lambda p: [(x * self.px * 2, (self.h - y) * self.px * 2) for x, y in p], self.px * 2)
        m = np.asarray(im.reduce(2).filter(ImageFilter.GaussianBlur(soft))).astype(np.float32) / 255
        a = np.clip((m * (0.5 + press) - self.tooth) * 3.0, 0, 1) * np.clip(m * 1.6, 0, 1)
        a = (np.maximum(a, m * 0.42) * 0.94)[..., None]
        c = np.array(color, np.float32) * (1 + 0.05 * self.noise(5))[..., None]
        self.rgb = self.rgb * (1 - a) + (c * 0.86 + np.minimum(c, self.rgb) * 0.14) * a

    def line(self, p, color=INK, width=0.22, press=0.75, closed=False, shake=0.04):
        q = self.shaky(p, shake, closed)

        def draw(d, f, k):
            for i, (x, y) in enumerate(f(q)):
                r = width * k / 2 * (1 + 0.16 * math.sin(i * 0.23) + 0.1 * math.sin(i * 0.61))
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
            d.line(f(q), fill=255, width=max(1, int(width * k * 0.9)))
        self.wax(draw, color, press)

    def fill(self, p, color, angle=35, gap=0.24, press=0.5, over=0.08):
        """Scribbles to and fro inside a shape, and a little over its edge."""
        p = np.asarray(p, float)
        mid = p.mean(0)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        r = np.array([[c, -s], [s, c]])
        q = (p - mid) @ r
        ring = np.vstack([q, q[:1]])
        runs = []
        y = q[:, 1].min() + gap * 0.4
        while y < q[:, 1].max():
            a, b = ring[:-1], ring[1:]
            hit = (a[:, 1] > y) != (b[:, 1] > y)
            xs = np.sort(a[hit, 0] + (y - a[hit, 1]) / (b[hit, 1] - a[hit, 1]) * (b[hit, 0] - a[hit, 0]))
            for x0, x1 in zip(xs[::2], xs[1::2]):
                e = self.rng.uniform(-0.6, 1, 2) * over
                runs.append((np.array([(x0 - e[0], y), ((x0 + x1) / 2, y + self.rng.uniform(-0.2, 0.2) * gap), (x1 + e[1], y + self.rng.uniform(-0.4, 0.4) * gap)]) @ r.T + mid, self.rng.uniform(0.85, 1.35)))
            y += gap * self.rng.uniform(0.75, 1.2)

        def draw(d, f, k):
            for run, w in runs:
                d.line(f(run), fill=255, width=max(1, int(gap * k * w)))
        self.wax(draw, color, press)

    def shape(self, p, color, edge=None, angle=35, width=0.2, press=0.55):
        """Coloured in, with a darker line of the same crayon box around it."""
        self.fill(p, color, angle, press=press)
        self.line(p, edge or tuple(int(v * 0.68) for v in color), width, closed=True)

    def ground(self, y=1.6, color=GREEN):
        top = curve([(-0.3, y), (self.w * 0.3, y + 0.35), (self.w * 0.7, y - 0.1), (self.w + 0.3, y + 0.2)])
        self.fill(np.vstack([top, [(self.w + 0.3, -0.3), (-0.3, -0.3)]]), color, 70, 0.3)

    def sun(self, x, y, r=0.9, color=YELLOW):
        self.shape(ell(x, y, r), color, GOLD)
        for a in np.arange(0, 360, 45) + 12:
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            self.line([(x + c * r * 1.35, y + s * r * 1.35), (x + c * r * 1.9, y + s * r * 1.9)], GOLD, 0.16)

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.clip(self.rgb, 0, 255).astype(np.uint8)).save(OUT / (self.name + ".jpg"), quality=88)


# ---- what children draw ------------------------------------------------------------------------------------------------

def big_star(name, color=ORANGE, back=PURPLE):
    s = Sheet(name, 9, 10)
    s.fill([(0.5, 0.6), (8.5, 0.5), (8.4, 9.4), (0.6, 9.5)], back, 62, 0.42, 0.35)
    s.shape(star(4.5, 4.9, 3.6, turn=96), color, width=0.26)
    return s


def house(name, wall=CREAM, roof=RED, w=11.5):
    s = Sheet(name, w, 9.5)
    m = w / 2
    s.ground(1.5)
    s.shape([(m - 2.6, 1.6), (m + 2.6, 1.5), (m + 2.5, 5.1), (m - 2.5, 5.0)], wall, BROWN)
    s.shape([(m + 1.2, 6.2), (m + 1.9, 6.0), (m + 1.9, 8.1), (m + 1.2, 8.1)], ORANGE)
    s.shape([(m - 3.3, 4.9), (m + 3.3, 5.0), (m + 0.1, 8.2)], roof, angle=20, width=0.24)
    s.shape([(m - 0.7, 1.6), (m + 0.7, 1.6), (m + 0.7, 3.8), (m - 0.7, 3.8)], BLUE)
    for x in (-1.8, 1.7):
        s.shape(ell(m + x, 3.6, 0.55), SKY, BLUE)
    s.sun(1.4, 7.9, 0.75)
    s.line(curve([(m + 2.0, 8.4), (m + 2.6, 8.9), (m + 2.9, 8.4), (m + 3.6, 8.9)]), SKY, 0.18)
    return s


def flower(name, petals=RED, middle=YELLOW, w=7.8, stem=GREEN):
    s = Sheet(name, w, 10)
    m = w / 2
    s.line(curve([(m, 5.4), (m - 0.2, 3), (m + 0.1, 0.9)]), stem, 0.36, 0.9)
    s.shape(curve([(m, 2.2), (m + 1.0, 3.2), (m + 2.2, 3.0), (m + 1.3, 2.1), (m, 2.2)]), stem, angle=10)
    for a in range(0, 360, 60):
        s.shape(ell(m + 1.75 * math.cos(math.radians(a + 8)), 6.4 + 1.75 * math.sin(math.radians(a + 8)), 1.02), petals, angle=a)
    s.shape(ell(m, 6.4, 0.95), middle, GOLD)
    return s


def rainbow(name):
    s = Sheet(name, 13, 9)
    for i, c in enumerate((RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE)):
        s.line(ell(6.5, 2.0, 5.3 - i * 0.58, 5.6 - i * 0.6, 4, 176), c, 0.6, 0.62, shake=0.06)
    for x in (1.9, 11.0):
        for dx, dy, r in ((-0.9, 0, 0.8), (0.1, 0.45, 1.0), (1.0, 0, 0.75)):
            s.shape(ell(x + dx, 1.8 + dy, r), (214, 230, 240), (128, 160, 194), width=0.16)
    return s


def cat(name, color=ORANGE, back=None):
    s = Sheet(name, 9, 10, back or PAPER)
    s.line(curve([(6.4, 1.8), (8.0, 2.4), (7.7, 4.4), (8.3, 5.2)]), color, 0.7, 0.8)
    s.shape(ell(4.5, 2.7, 2.2, 2.1), color, angle=70)
    for k in (-1, 1):
        s.shape([(4.5 + k * 2.4, 7.0), (4.5 + k * 2.2, 9.3), (4.5 + k * 0.7, 8.3)], color)
    s.shape(ell(4.5, 6.4, 2.6, 2.2), color, angle=20, width=0.24)
    for k in (-1, 1):
        s.line(ell(4.5 + k, 6.8, 0.16), INK, 0.3, 1)
        s.line([(4.5 + k * 1.2, 5.9), (4.5 + k * 3.3, 6.2)], INK, 0.13)
        s.line([(4.5 + k * 1.2, 5.6), (4.5 + k * 3.2, 5.3)], INK, 0.13)
        s.line(ell(4.5 + k * 0.4, 5.7, 0.4, 0.4, 180, 360), INK, 0.16)
        s.line(ell(4.5 + k * 0.9, 1.0, 0.6, 0.4), INK, 0.15)
    s.shape(ell(4.5, 6.05, 0.3, 0.2), PINK)
    return s


def tree(name, leaves=GREEN, fruit=RED):
    s = Sheet(name, 8.6, 10)
    s.ground(1.3)
    s.shape([(3.6, 1.2), (5.0, 1.2), (4.8, 4.6), (3.8, 4.6)], BROWN, angle=85)
    blob = [(4.3 + (2.9 + 0.35 * math.sin(a * 7)) * math.cos(a), 6.5 + (2.6 + 0.35 * math.sin(a * 7)) * math.sin(a)) for a in np.linspace(0, math.tau, 80)]
    s.shape(blob, leaves, angle=48, width=0.26)
    for x, y in ((3, 6), (4.6, 7.8), (5.8, 6.2), (4.2, 5.2), (2.9, 7.7)):
        s.shape(ell(x, y, 0.38), fruit)
    return s


def family(name):
    s = Sheet(name, 12, 9.5)
    s.ground(1.4)
    s.sun(10.6, 8.1, 0.8)
    for x, h, c in ((2.4, 0.85, PINK), (5.2, 1.15, BLUE), (7.7, 0.7, ORANGE), (9.6, 0.5, TEAL)):
        for k in (-1, 1):
            s.line([(x + k * 0.35 * h, 2.6), (x + k * 0.4 * h, 1.3)], INK, 0.17)
            s.line([(x + k * 0.3 * h, 4.0 * h + 0.9), (x + k * 1.3 * h, 3.2 * h + 0.9)], INK, 0.17)
        s.shape([(x - 0.95 * h, 2.2), (x + 0.95 * h, 2.2), (x + 0.3 * h, 2.2 + 2.7 * h), (x - 0.3 * h, 2.2 + 2.7 * h)], c)
        s.shape(ell(x, 2.2 + 3.55 * h, 0.85 * h), (240, 200, 160), BROWN, width=0.16)
        s.line(ell(x, 2.2 + 3.5 * h, 0.4 * h, 0.35 * h, 200, 340), INK, 0.12)
    return s


def fish(name, color=ORANGE):
    s = Sheet(name, 12, 9)
    s.fill([(0.4, 0.5), (11.6, 0.4), (11.6, 8.5), (0.4, 8.6)], SKY, 12, 0.4, 0.3)
    s.shape([(8.0, 4.6), (10.8, 6.5), (10.4, 4.6), (10.8, 2.7)], color)
    s.shape(ell(5.4, 4.6, 3.3, 2.1), color, angle=24, width=0.26)
    s.line(ell(4.6, 4.6, 0.8, 1.6, -70, 70), RED, 0.2)
    s.line(ell(3.4, 5.1, 0.2), INK, 0.3, 1)
    for x, y, r in ((1.5, 6.4, 0.3), (2.0, 7.5, 0.4), (1.3, 8.0, 0.2)):
        s.line(ell(x, y, r), BLUE, 0.15)
    s.line(curve([(9.4, 0.7), (9.1, 1.8), (9.6, 2.6)]), GREEN, 0.3)
    s.line(curve([(10.4, 0.7), (10.7, 1.6), (10.3, 2.3)]), GREEN, 0.3)
    return s


def garden_bed(name):
    s = Sheet(name, 11, 9)
    s.ground(1.7)
    for x, y, c in ((2.4, 5.4, ORANGE), (5.4, 4.2, BLUE), (8.4, 5.2, RED)):
        s.line([(x, y), (x, 1.6)], GREEN, 0.26)
        s.shape(star(x, y, 1.35, 0.5, points=6), c)
        s.shape(ell(x, y, 0.4), YELLOW, GOLD, width=0.12)
    s.line(star(7.2, 7.7, 0.7), TEAL, 0.18, closed=True)
    s.sun(1.5, 7.8, 0.6)
    return s


def butterfly(name):
    s = Sheet(name, 10.5, 9)
    for k in (-1, 1):
        s.shape(ell(5.25 + k * 2.2, 5.7, 1.9, 1.7), PINK, PURPLE, 35 * k)
        s.shape(ell(5.25 + k * 1.7, 2.9, 1.4, 1.3), YELLOW, ORANGE, -35 * k)
        s.shape(ell(5.25 + k * 2.3, 5.8, 0.7), TEAL)
        s.line(curve([(5.25, 6.6), (5.25 + k * 0.6, 7.7), (5.25 + k * 1.3, 8.1)]), INK, 0.16)
    s.shape(ell(5.25, 4.4, 0.42, 2.4), PURPLE, INK)
    return s


def boat(name):
    s = Sheet(name, 10.5, 9.5)
    s.fill([(0, 0), (10.5, 0), (10.5, 2.4), (0, 2.6)], BLUE, 8, 0.32, 0.4)
    s.line([(5.1, 3.2), (5.1, 8.6)], BROWN, 0.28)
    s.shape([(5.4, 4.0), (8.4, 4.2), (5.4, 8.4)], YELLOW, GOLD)
    s.shape([(4.8, 4.0), (2.6, 4.2), (4.8, 7.4)], RED)
    s.shape([(1.9, 3.5), (8.8, 3.6), (7.5, 1.7), (3.1, 1.6)], BROWN, angle=10)
    s.line(curve([(0.3, 1.2), (1.8, 1.7), (3.2, 1.1), (4.8, 1.6), (6.3, 1.1), (8, 1.6), (10, 1.1)]), (50, 92, 150), 0.22)
    return s


def heart(name, color=PINK):
    s = Sheet(name, 8.5, 8.5)
    a = np.linspace(0, math.tau, 60)
    p = np.stack([4.25 + 0.2 * 16 * np.sin(a) ** 3, 4.5 + 0.2 * (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a))], 1)
    s.shape(p, color, RED, width=0.28)
    return s


def snail(name):
    s = Sheet(name, 11, 8.5)
    s.ground(1.2)
    s.shape(curve([(1.2, 1.4), (1.3, 5.0), (2.4, 5.4), (3.0, 3.0), (9.6, 2.4), (10.2, 1.4), (1.2, 1.4)]), CREAM, BROWN)
    s.shape(ell(6.2, 4.4, 2.7), PURPLE, angle=15)
    a = np.linspace(0, 4.6 * math.pi, 120)
    s.line(np.stack([6.2 + a * 0.16 * np.cos(a), 4.4 + a * 0.16 * np.sin(a)], 1), YELLOW, 0.3, 0.9)
    s.line(ell(1.8, 4.6, 0.1), INK, 0.24)
    for dx in (-0.4, 0.5):
        s.line([(1.8, 5.2), (1.8 + dx, 6.8)], BROWN, 0.2)
    return s


# ---- paint and garden ---------------------------------------------------------------------------------------------------

def splat(name, seed, drips=3, px=384):
    """How thick the paint is, in grey: darker rims like dried watercolour, drops around it and a few runs."""
    rng = np.random.default_rng(seed)
    im = Image.new("L", (px * 2, px * 2))
    d = ImageDraw.Draw(im)
    k = px * 2 / 10

    def dot(x, y, r, tall=1.0):
        d.ellipse([(x - r) * k, (10 - y - r * tall) * k, (x + r) * k, (10 - y + r * tall) * k], fill=255)
    for _ in range(9):
        a, q = rng.uniform(0, math.tau), rng.uniform(0, 1.1)
        dot(5 + q * math.cos(a), 6.2 + q * math.sin(a), rng.uniform(0.7, 1.35))
    for a in np.linspace(0, math.tau, 11, endpoint=False) + rng.uniform(-0.2, 0.2, 11):
        n = rng.uniform(1.8, 3.1)
        for t in np.linspace(0.3, 1, 14):
            dot(5 + n * t * math.cos(a), 6.2 + n * t * math.sin(a), 0.42 * (1 - t) + 0.13 + (0.12 if t == 1 else 0))
        if rng.random() < 0.7:
            q = n + rng.uniform(0.5, 1.2)
            dot(5 + q * math.cos(a), 6.2 + q * math.sin(a), rng.uniform(0.08, 0.24))
    for _ in range(drips):
        x, n, r = 5 + rng.uniform(-1.4, 1.4), rng.uniform(1.8, 4.2), rng.uniform(0.13, 0.2)
        for t in np.linspace(0, 1, 50):
            dot(x + 0.05 * math.sin(t * 5), 5.6 - n * t, r * (1.05 - 0.3 * t))
        dot(x, 5.6 - n, r * 1.45, 1.3)
    im = im.filter(ImageFilter.GaussianBlur(7))  # Blurring and cutting again melts the drops together.
    a = np.asarray(im.reduce(2)).astype(np.float32) / 255
    a = np.clip((a - 0.45) * 7, 0, 1)
    soft = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))).astype(np.float32) / 255
    wash = np.asarray(Image.fromarray(rng.standard_normal((24, 24)).astype(np.float32)).resize((px, px), Image.BICUBIC))
    a = a * np.clip(0.72 + 0.3 * (1 - soft) * 1.6 + 0.09 * wash, 0, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray((a * 255).astype(np.uint8)).save(OUT / (name + ".png"), optimize=True)


def garden(name="Garden", w=1024, h=1024):
    """A sunny garden, far out of focus: pale sky, gold-green trees, a bright lawn and round spots of light."""
    rng = np.random.default_rng(77)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    v = 1 - y / h
    sky, trees, lawn = (np.array(c, np.float32) for c in ((255, 244, 208), (180, 178, 96), (208, 202, 116)))
    a = np.clip((v - 0.62) * 3.2, 0, 1)[..., None]
    b = np.clip((v - 0.16) * 6, 0, 1)[..., None]
    im = Image.fromarray(np.clip((sky * a + trees * (1 - a)) * b + lawn * (1 - b), 0, 255).astype(np.uint8))
    for blur, count, size, strong in ((34, 60, (70, 190), 120), (16, 90, (24, 80), 90), (5, 70, (12, 40), 62)):
        top = Image.new("RGBA", im.size)
        d = ImageDraw.Draw(top)
        for _ in range(count):
            cx, cy, r = rng.uniform(0, w), h * (1 - rng.uniform(0.02, 0.95) ** 1.1), rng.uniform(*size)
            high = 1 - cy / h
            c = [(255, 242, 178), (236, 206, 120), (160, 170, 84), (118, 140, 72), (246, 208, 122)][rng.choice(5, p=[0.16, 0.2, 0.26, 0.24, 0.14] if high < 0.6 else [0.55, 0.15, 0.08, 0.02, 0.2])]
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*c, int(strong * rng.uniform(0.5, 1))))
        a = np.asarray(top.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32)
        im = Image.composite(Image.fromarray(np.clip(a[..., :3] / np.maximum(a[..., 3:] / 255, 0.02) * (a[..., 3:] > 2), 0, 255).astype(np.uint8)), im, Image.fromarray(a[..., 3].astype(np.uint8)))
    im.save(OUT / (name + ".jpg"), quality=90)


def main():
    for s in (big_star("StarOrange"), big_star("StarYellow", YELLOW, SKY), big_star("StarPink", PINK, CREAM), house("HouseRed"), house("HouseBlue", (238, 190, 170), BLUE, 10),
              flower("FlowerRed"), flower("FlowerPurple", PURPLE, ORANGE), flower("FlowerPink", PINK, YELLOW, 8.6), rainbow("Rainbow"), cat("CatOrange"), cat("CatGrey", (150, 146, 158), (236, 226, 240)),
              tree("Tree"), tree("TreeAutumn", ORANGE, YELLOW), family("Family"), fish("Fish"), garden_bed("Flowerbed"), butterfly("Butterfly"), boat("Boat"), heart("Heart"), snail("Snail")):
        s.save()
    for i in range(5):
        splat("Splat%d" % (i + 1), 40 + i, 2 + i % 3)
    garden()


if __name__ == "__main__":
    main()
