"""Children's crayon drawings, paint splats and the garden behind the windows. They are textures for backdrops_room.py.

python3 drawings_room.py writes them to drawings/room. HouseBlue, Boat, TreeAutumn, Butterfly and FlowerPink there are older
and simpler, and hang in the hallway of level 2.

The drawings are measured in centimetres on real sheets of construction paper, 30 x 23 or 23 x 30, with crayon lines 0.42 to
0.5 wide, which is what a worn crayon draws; faces and small details have finer ones. The origin is at the bottom left and y
goes up. The seed comes from the name, so a rerun gives the same pictures.
"""
import math
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent / "drawings/room"
RED, ORANGE, YELLOW, GREEN, BLUE = (206, 62, 56), (232, 136, 58), (242, 196, 70), (108, 166, 78), (72, 122, 190)
PURPLE, PINK, SKY, BROWN, TEAL = (138, 96, 178), (228, 122, 150), (140, 186, 222), (146, 96, 62), (78, 164, 158)
INK, CREAM, GOLD, LEAF = (74, 62, 62), (244, 210, 126), (226, 160, 48), (70, 124, 58)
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
    """A sheet of drawing paper, in centimetres. Wax only sticks to the high parts of the paper, so the grain shows through."""

    def __init__(self, name, w=30.0, h=23.0, paper=PAPER, px=40):
        self.name, self.w, self.h, self.px = name, w, h, px
        self.W, self.H = int(w * px), int(h * px)
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        n = self.noise(1.5) * 0.6 + self.noise(3.4) * 0.5
        self.tooth, self.tone = np.clip(0.5 + n * 0.22, 0, 1), self.noise(7)
        self.rgb = np.array(paper, np.float32) * (1 + 0.012 * self.noise(60) + 0.01 * n)[..., None]

    def noise(self, blur):
        a = self.rng.standard_normal((self.H, self.W)).astype(np.float32)
        q = 1 if blur < 4 else 4  # Wide noise is made small and blown up, which is much quicker.
        for axis in (0, 1):
            f = np.fft.rfftfreq(a[::q, ::q].shape[axis]).reshape((-1, 1) if axis == 0 else (1, -1))
            small = a[::q, ::q] if axis == 0 else small
            small = np.fft.irfft(np.fft.rfft(small, axis=axis) * np.exp(-2 * (math.pi * f * blur / q) ** 2), small.shape[axis], axis=axis)
        a = np.asarray(Image.fromarray(small.astype(np.float32)).resize((self.W, self.H), Image.BICUBIC))
        return (a - a.mean()) / a.std()

    def shaky(self, p, amount=0.07, closed=False):
        """Walks along a line with a small child's hand."""
        p = np.asarray(p, float)
        p = np.vstack([p, p[:1]]) if closed else p
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        n = max(4, int(d[-1] / 0.15))
        t = np.linspace(0, d[-1], n)
        out = np.stack([np.interp(t, d, p[:, i]) for i in (0, 1)], 1)
        for i in (0, 1):
            for wave, power in ((4.1, 1.0), (1.5, 0.5)):
                out[:, i] += amount * power * np.sin(t / wave * math.tau + self.rng.uniform(0, 7))
        return out

    def wax(self, draw, points, color, press, soft=0.8):
        """Rubs a colour on. Only the part of the sheet around the points is worked on."""
        p = np.asarray(points) * self.px
        x0, x1 = (int(np.clip(v, 0, self.W)) for v in (p[:, 0].min() - 24, p[:, 0].max() + 24))
        y0, y1 = (int(np.clip(v, 0, self.H)) for v in (self.H - p[:, 1].max() - 24, self.H - p[:, 1].min() + 24))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        im = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2))
        draw(ImageDraw.Draw(im), lambda q: [((x * self.px - x0) * 2, ((self.h - y) * self.px - y0) * 2) for x, y in q], self.px * 2)
        m, here = np.asarray(im.reduce(2).filter(ImageFilter.GaussianBlur(soft))).astype(np.float32) / 255, np.s_[y0:y1, x0:x1]
        a = np.clip((m * (0.5 + press) - self.tooth[here]) * 3.0, 0, 1) * np.clip(m * 1.6, 0, 1)
        a = (np.maximum(a, m * 0.42) * 0.94)[..., None]
        c, old = np.array(color, np.float32) * (1 + 0.05 * self.tone[here])[..., None], self.rgb[here]
        self.rgb[here] = old * (1 - a) + (c * 0.86 + np.minimum(c, old) * 0.14) * a

    def line(self, p, color=INK, width=0.45, press=0.75, closed=False, shake=0.06):
        q = self.shaky(p, shake, closed)

        def draw(d, f, k):
            for i, (x, y) in enumerate(f(q)):
                r = width * k / 2 * (1 + 0.16 * math.sin(i * 0.23) + 0.1 * math.sin(i * 0.61))
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
            d.line(f(q), fill=255, width=max(1, int(width * k * 0.9)))
        self.wax(draw, q, color, press)

    def fill(self, p, color, angle=35, gap=0.46, press=0.5, over=0.16):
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
                runs.append((np.array([(x0 - e[0], y), ((x0 + x1) / 2, y + self.rng.uniform(-0.2, 0.2) * gap), (x1 + e[1], y + self.rng.uniform(-0.4, 0.4) * gap)]) @ r.T + mid, self.rng.uniform(0.8, 1.25)))
            y += gap * self.rng.uniform(0.75, 1.2)

        def draw(d, f, k):
            for run, w in runs:
                d.line(f(run), fill=255, width=max(1, int(gap * k * w)))
        self.wax(draw, p, color, press)

    def shape(self, p, color, edge=None, angle=35, width=0.42, press=0.55):
        """Coloured in, with a darker line of the same crayon box around it."""
        self.fill(p, color, angle, press=press)
        self.line(p, edge or tuple(int(v * 0.68) for v in color), width, closed=True)

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.clip(self.rgb, 0, 255).astype(np.uint8)).save(OUT / (self.name + ".jpg"), quality=86)

    # ---- small things that stand on the grass, all measured in centimetres from their foot
    def ground(self, y=1.3, color=GREEN):
        top = curve([(-0.5, y), (self.w * 0.3, y + 0.4), (self.w * 0.7, y - 0.15), (self.w + 0.5, y + 0.3)])
        self.fill(np.vstack([top, [(self.w + 0.5, -0.5), (-0.5, -0.5)]]), color, 76, 0.5, 0.55, 0.35)

    def sky(self, low=2.6):
        """A strip along the top: that is where the sky is."""
        under = curve([(self.w + 0.4, self.h - low), (self.w * 0.7, self.h - low * 0.8), (self.w * 0.35, self.h - low * 1.1), (-0.4, self.h - low * 0.9)])
        self.fill(np.vstack([[(-0.4, self.h + 0.3), (self.w + 0.4, self.h + 0.3)], under]), SKY, 5, 0.56, 0.42, 0.3)

    def sun(self, x, y, r=2.0, rays=11):
        self.shape(ell(x, y, r), YELLOW, GOLD)
        for a in np.arange(rays) / rays * math.tau + 0.2:
            c, s, far = math.cos(a), math.sin(a), self.rng.uniform(1.65, 1.95)
            self.line([(x + c * r * 1.25, y + s * r * 1.25), (x + c * r * far, y + s * r * far)], GOLD, 0.42)

    def cloud(self, x, y, s=1.0):
        p = np.vstack([ell(x - 1.5 * s, y, 1.0 * s, a0=100, a1=270), ell(x + 1.6 * s, y - 0.05 * s, 0.95 * s, a0=-90, a1=70), ell(x + 0.5 * s, y + 0.75 * s, 1.1 * s, a0=10, a1=120), ell(x - 0.75 * s, y + 0.65 * s, 0.9 * s, a0=60, a1=180)])
        self.fill(p, (208, 226, 240), 10, 0.5, 0.35)
        self.line(p, (128, 160, 194), 0.4, closed=True)

    def bird(self, x, y, s=1.0):
        self.line(curve([(x - 1.2 * s, y + 0.5 * s), (x - 0.5 * s, y + 0.75 * s), (x, y), (x + 0.55 * s, y + 0.8 * s), (x + 1.3 * s, y + 0.4 * s)]), INK, 0.34)

    def bloom(self, x, y, h, color, petals=6, r=0.62, middle=YELLOW):
        """A flower of the height h."""
        lean = self.rng.uniform(-0.4, 0.4)
        self.line(curve([(x, y), (x + lean * 0.3, y + h * 0.5), (x + lean, y + h)]), LEAF, 0.4, 0.85)
        for k in (-1, 1):
            self.line(curve([(x, y + h * 0.18), (x + k * 0.55, y + h * 0.42), (x + k * 1.0, y + h * 0.44)]), LEAF, 0.45)
        for a in np.arange(petals) / petals * math.tau + 0.3:
            self.shape(ell(x + lean + r * 1.25 * math.cos(a), y + h + r * 1.25 * math.sin(a), r * 0.72, n=16), color, width=0.3)
        self.line(ell(x + lean, y + h, r * 0.3, n=12), middle, 0.55, 0.9)

    def heart(self, x, y, s, color=RED):
        a = np.linspace(0, math.tau, 40)
        self.shape(np.stack([x + s * np.sin(a) ** 3, y + s / 16 * (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a))], 1), color)

    def face(self, x, y, s=1.0):
        """Two dots, a smile and red cheeks."""
        for k in (-1, 1):
            self.line(ell(x + k * 0.42 * s, y + 0.18 * s, 0.05, n=8), INK, 0.3, 1)
            self.fill(ell(x + k * 0.72 * s, y - 0.2 * s, 0.24 * s, n=14), PINK, 20, 0.3, 0.3)
        self.line(ell(x, y - 0.1 * s, 0.42 * s, 0.38 * s, 205, 335, 14), RED, 0.28, 0.9)

    def person(self, x, y, h, color, hair=BROWN, dress=True, legs=BLUE, up=(0, 0), skin=(240, 200, 160)):
        """As children draw them: a big round head, arms like sticks and shoes that look the same way. up: how high each arm goes."""
        r, hip, neck = h * 0.18, y + h * 0.30, y + h * 0.66
        for k in (-1, 1):
            self.line([(x + k * h * 0.075, hip), (x + k * h * 0.085, y + 0.25)], skin if dress else legs, 0.5 if dress else 0.75, 0.9)
            self.line([(x + k * h * 0.085 - 0.05, y + 0.15), (x + k * h * 0.085 + 0.5, y + 0.15)], INK, 0.5, 0.9)
            hand = (x + k * h * 0.27, y + h * (0.40 + 0.30 * up[k > 0]))
            self.line([(x + k * h * 0.07, neck - h * 0.06), hand], color, 0.55, 0.85)
            self.line(ell(*hand, 0.12, n=10), skin, 0.4, 0.95)
        wide = (0.17, 0.05) if dress else (0.105, 0.10)
        self.shape([(x - h * wide[0], hip - h * 0.04), (x + h * wide[0], hip - h * 0.04), (x + h * wide[1], neck), (x - h * wide[1], neck)], color, angle=80)
        cy = neck + r * 0.9
        if dress:
            for k in (-1, 1):
                self.line(curve([(x + k * r * 0.7, cy + r * 0.7), (x + k * r * 1.25, cy), (x + k * r * 1.2, cy - r * 1.05)]), hair, 0.6, 0.85)
        self.shape(ell(x, cy, r), skin, (196, 146, 104), width=0.34)
        for a in np.radians(np.linspace(20, 160, 9)):
            self.line([(x + r * 0.72 * math.cos(a), cy + r * 0.72 * math.sin(a)), (x + r * 1.18 * math.cos(a), cy + r * 1.18 * math.sin(a))], hair, 0.5, 0.85)
        self.face(x, cy - r * 0.1, r * 0.95)

    def dog(self, x, y, s=1.0, color=BROWN):
        for dx in (-1.35, -0.75, 0.75, 1.35):
            self.line([(x + dx * s, y + 1.4 * s), (x + dx * s, y + 0.2)], color, 0.5, 0.85)
        self.line(curve([(x - 1.7 * s, y + 2.1 * s), (x - 2.4 * s, y + 2.5 * s), (x - 2.4 * s, y + 3.3 * s)]), color, 0.5, 0.85)
        self.shape(ell(x, y + 1.8 * s, 1.8 * s, 0.75 * s), color, angle=12)
        self.shape(ell(x + 2.0 * s, y + 2.9 * s, 0.95 * s, 0.85 * s), color, angle=50)
        self.line(curve([(x + 1.5 * s, y + 3.5 * s), (x + 1.0 * s, y + 3.0 * s), (x + 1.2 * s, y + 2.4 * s)]), tuple(int(v * 0.6) for v in color), 0.6, 0.9)
        self.line(ell(x + 2.2 * s, y + 3.1 * s, 0.05, n=8), INK, 0.3, 1)
        self.line(ell(x + 2.9 * s, y + 2.8 * s, 0.1, n=8), INK, 0.4, 1)

    def toadstool(self, x, y, s=1.0):
        self.shape([(x - 0.35 * s, y), (x + 0.35 * s, y), (x + 0.28 * s, y + 1.4 * s), (x - 0.28 * s, y + 1.4 * s)], CREAM, BROWN, width=0.3)
        self.shape(np.vstack([ell(x, y + 1.3 * s, 1.25 * s, 1.15 * s, 0, 180, 24)]), RED)
        for dx, dy in ((-0.55, 1.75), (0.15, 2.0), (0.65, 1.65)):
            self.line(ell(x + dx * s, y + dy * s, 0.08, n=8), (250, 240, 226), 0.36, 1)

    def write(self, words, x, y, high=1.7, color=BLUE, width=0.42):
        """Capital letters, as good as one can at six."""
        for c in words:
            wide, strokes = LETTERS[c]
            turn, up = self.rng.uniform(-0.1, 0.1), self.rng.uniform(-0.12, 0.12)
            for q in strokes:
                self.line([(x + (a * wide - b * turn) * high, y + up + (b + a * turn) * high) for a, b in q], color, width, 0.85, shake=0.04)
            x += (wide + 0.28) * high


# Each letter: how wide it is for its height, and its strokes in a square of 1.
LETTERS = {" ": (0.3, []), "A": (0.7, [[(0, 0), (0.5, 1), (1, 0)], [(0.2, 0.38), (0.8, 0.38)]]), "C": (0.65, [[(1, 0.8), (0.6, 1), (0.15, 0.8), (0, 0.45), (0.2, 0.1), (0.65, 0), (1, 0.18)]]),
           "I": (0.05, [[(0.5, 0), (0.5, 1)]]), "M": (0.8, [[(0, 0), (0.1, 1), (0.5, 0.3), (0.9, 1), (1, 0)]]),
           "T": (0.65, [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]]), "Y": (0.65, [[(0, 1), (0.5, 0.5), (1, 1)], [(0.5, 0.5), (0.5, 0)]])}


# ---- what children draw ------------------------------------------------------------------------------------------------
# A child's sheet has several things on it, and most of them stand in a row along its lower edge. In the game that is the part
# one sees: what hangs above it disappears behind the players' panels.

def house():
    s = Sheet("HouseRed")
    s.sky(2.4)
    s.sun(3.6, 17.6, 1.7)
    s.cloud(22.5, 18.3, 1.15)
    for x, y, k in ((9.5, 17.6, 0.9), (12.2, 18.6, 0.7), (27.2, 15.4, 0.8)):
        s.bird(x, y, k)
    s.ground(1.3)
    s.shape([(18.4, 11.3), (20.0, 10.5), (20.0, 14.6), (18.4, 14.6)], ORANGE)
    s.line(curve([(19.2, 15.2), (18.6, 16.0), (19.8, 16.6), (19.2, 17.5), (20.4, 18.0)]), (150, 146, 158), 0.45)
    s.shape([(10.6, 1.4), (20.8, 1.3), (20.6, 8.2), (10.8, 8.0)], CREAM, BROWN)
    s.shape([(9.3, 7.8), (22.2, 8.0), (16.0, 14.2)], RED, angle=14)
    for y, a, b in ((9.4, 11.6, 20.1), (10.9, 13.2, 18.6), (12.4, 14.7, 17.2)):
        s.line([(a, y), (b, y + 0.1)], (150, 42, 40), 0.36)
    s.shape(np.vstack([[(14.4, 1.4)], ell(15.7, 4.9, 1.3, 1.2, 180, 0, 16), [(17.0, 1.4)]]), BLUE, angle=86)
    s.line(ell(16.5, 3.4, 0.1, n=8), YELLOW, 0.42, 1)
    for x in (12.5, 18.9):
        s.shape([(x - 1.0, 4.0), (x + 1.0, 4.0), (x + 1.0, 6.3), (x - 1.0, 6.3)], SKY, BROWN, 60, 0.36)
        s.line([(x, 4.1), (x, 6.2)], BROWN, 0.3), s.line([(x - 0.9, 5.15), (x + 0.9, 5.15)], BROWN, 0.3)
        s.line([(x - 1.1, 3.6), (x + 1.1, 3.6)], ORANGE, 0.5)
    s.shape([(4.3, 1.3), (5.7, 1.3), (5.5, 6.0), (4.5, 6.0)], BROWN, angle=84)
    s.shape([(5 + (2.9 + 0.3 * math.sin(a * 8)) * math.cos(a), 8.1 + (2.7 + 0.3 * math.sin(a * 8)) * math.sin(a)) for a in np.linspace(0, math.tau, 70)], GREEN, angle=48)
    for x, y in ((3.6, 7.0), (5.4, 9.3), (6.6, 7.5), (4.4, 8.6), (5.5, 6.5)):
        s.shape(ell(x, y, 0.34, n=14), RED, width=0.3)
    s.person(26.0, 1.4, 7.4, PINK, (196, 120, 50), up=(1.1, 0.2))
    s.dog(22.5, 1.0, 0.62)
    for x, h, c in ((1.5, 2.9, PURPLE), (8.5, 2.5, YELLOW), (28.9, 2.8, RED)):
        s.bloom(x, 1.3, h, c, 5, 0.5, ORANGE)
    return s


def flower():
    s = Sheet("FlowerRed", 23, 30)
    s.shape(np.vstack([[(-0.4, 30.4)], ell(0, 30, 4.4, a0=-90, a1=0, n=20)]), YELLOW, GOLD)
    for a in (-80, -60, -40, -20, -5):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
        s.line([(c * 5.3, 30 + d * 5.3), (c * 7.0, 30 + d * 7.0)], GOLD)
    s.cloud(17.8, 27.2, 1.0)
    s.fill(np.vstack([curve([(-0.5, 1.2), (6, 1.9), (11.5, 2.2), (17, 1.8), (23.5, 1.3)]), [(23.5, -0.5), (-0.5, -0.5)]]), BROWN, 8, 0.5, 0.55, 0.3)
    s.line(curve([(14.0, 0.8), (14.8, 1.2), (15.6, 0.7), (16.4, 1.1), (17.2, 0.8)]), PINK, 0.5, 0.95)  # A worm.
    s.line(curve([(11.6, 1.4), (11.2, 6), (11.9, 11), (11.6, 17)]), LEAF, 1.0, 0.8)
    for k, y in ((1, 3.4), (-1, 5.6)):
        leaf = curve([(11.5, y), (11.5 + k * 2.2, y + 2.6), (11.5 + k * 6.2, y + 3.0), (11.5 + k * 4.2, y + 0.4), (11.5, y)])
        s.shape(leaf, GREEN, LEAF, 30 * k)
        s.line(curve([(11.5, y), (11.5 + k * 2.8, y + 1.5), (11.5 + k * 5.4, y + 2.6)]), LEAF, 0.36)
    for a in range(0, 360, 45):
        c, d = math.cos(math.radians(a + 8)), math.sin(math.radians(a + 8))
        s.shape([(11.6 + 4.2 * c + 2.5 * math.cos(t) * c - 1.55 * math.sin(t) * d, 19.5 + 4.2 * d + 2.5 * math.cos(t) * d + 1.55 * math.sin(t) * c) for t in np.linspace(0, math.tau, 30, endpoint=False)], RED, angle=a)
    s.shape(ell(11.6, 19.5, 2.4), YELLOW, GOLD)
    s.face(11.6, 19.5, 1.7)
    s.shape(ell(15.6, 6.0, 0.75, 0.6), RED, INK, width=0.3)  # A ladybird on the leaf.
    s.line([(15.6, 5.5), (15.6, 6.5)], INK, 0.26), s.line(ell(16.45, 6.1, 0.12, n=8), INK, 0.4, 1)
    for x, h, c in ((2.4, 5.4, ORANGE), (5.5, 3.2, PINK), (20.8, 4.6, PURPLE)):
        s.bloom(x, 1.4, h, c, 6, 0.72)
    s.shape(curve([(6.6, 1.5), (7.0, 2.4), (9.4, 2.2), (10.2, 3.5), (10.6, 2.6), (10.0, 1.4), (6.6, 1.5)]), CREAM, BROWN, width=0.34)
    s.shape(ell(8.3, 3.2, 1.25), TEAL, angle=15, width=0.36)
    s.line([(8.3 + a * 0.075 * math.cos(a), 3.2 + a * 0.075 * math.sin(a)) for a in np.linspace(0, 12, 50)], (40, 96, 92), 0.3)
    for dx in (-0.05, 0.5):
        s.line([(10.3, 3.4), (10.3 + dx, 4.5)], BROWN, 0.26)
    for k in (-1, 1):  # A bee above.
        s.shape(ell(19.2 + k * 0.55, 13.6, 0.5, 0.8), (214, 230, 240), (128, 160, 194), width=0.28)
    s.shape(ell(19.2, 12.6, 1.3, 0.8), YELLOW, INK, 80, 0.32)
    for dx in (-0.4, 0.3):
        s.line([(19.2 + dx, 11.9), (19.2 + dx, 13.3)], INK, 0.4)
    s.write("MIA", 15.6, 8.6, 1.6, PURPLE)
    return s


def tree():
    s = Sheet("Tree", 23, 30)
    s.sky(2.8)
    s.sun(19.4, 23.8, 1.6)
    s.bird(3.4, 25.4), s.bird(6.2, 26.3, 0.8)
    s.ground(1.4)
    s.shape(curve([(5.0, 1.2), (6.6, 2.6), (7.0, 8.0), (6.4, 15), (10.6, 15), (10.0, 8.0), (10.4, 2.6), (12.0, 1.2), (5.0, 1.2)]), BROWN, angle=86)
    s.shape(ell(8.5, 6.6, 0.95, 1.25), (70, 48, 40), width=0.4)
    for k in (-1, 1):  # Somebody lives in there.
        s.line(ell(8.5 + k * 0.36, 6.8, 0.1, n=8), YELLOW, 0.4, 1)
    s.line(curve([(10.2, 12.6), (13.4, 13.9), (18.8, 13.6)]), BROWN, 1.0, 0.85)
    for x in (14.7, 18.1):
        s.line([(x, 13.5), (x + 0.1, 4.0)], ORANGE, 0.34)
    s.line([(14.2, 3.7), (18.8, 3.8)], RED, 0.7, 0.9)
    s.person(16.4, 2.2, 6.6, YELLOW, (96, 62, 44), up=(0.5, 0.5))
    s.shape([(8.7 + (6.6 + 0.55 * math.sin(a * 9)) * math.cos(a), 19.2 + (5.3 + 0.55 * math.sin(a * 9)) * math.sin(a)) for a in np.linspace(0, math.tau, 110)], GREEN, LEAF, 48)
    for x, y in ((4.2, 18.0), (6.3, 21.6), (9.2, 19.2), (12.6, 20.8), (11.6, 16.6), (7.0, 16.2), (9.8, 22.6)):
        s.shape(ell(x, y, 0.62), RED, width=0.36)
        s.line([(x, y + 0.6), (x + 0.3, y + 1.1)], BROWN, 0.28)
    s.shape(ell(12.6, 1.8, 0.55), RED, width=0.34)
    s.toadstool(2.6, 1.4, 1.35), s.toadstool(4.3, 1.1, 0.8)
    s.bloom(20.9, 1.4, 3.6, PINK, 6, 0.6)
    return s


def fish():
    s = Sheet("Fish")
    s.fill([(0.3, 0.3), (29.7, 0.3), (29.7, 18.2), (22, 18.6), (14, 18.0), (6, 18.7), (0.3, 18.2)], SKY, 8, 0.72, 0.3)
    s.line(curve([(0.3 + i * 1.84, 18.3 + 0.45 * (i % 2)) for i in range(17)]), BLUE, 0.5, 0.8)
    s.shape([(18.6, 20.3), (25.6, 20.4), (24.2, 18.5), (19.8, 18.4)], RED, angle=10)
    s.line([(21.8, 20.4), (21.8, 22.6)], BROWN, 0.45)
    s.shape([(22.1, 20.9), (24.4, 21.0), (22.1, 22.6)], YELLOW, GOLD)
    s.fill(np.vstack([curve([(-0.4, 1.5), (8, 2.2), (17, 1.3), (25, 2.0), (30.4, 1.5)]), [(30.4, -0.4), (-0.4, -0.4)]]), (232, 200, 120), 12, 0.5, 0.6, 0.3)
    for x, y, h in ((1.6, 1.3, 7.5), (2.9, 1.2, 5.0), (19.4, 1.1, 5.6), (28.6, 1.2, 8.4)):
        s.line(curve([(x + 0.45 * math.sin(t * 1.6 + x), y + t) for t in np.linspace(0, h, 9)]), LEAF, 0.6, 0.85)
    s.shape([(18.6, 10.6), (22.6, 13.6), (21.8, 10.4), (22.8, 7.3)], ORANGE, angle=8)  # The big one.
    s.shape(curve([(10.8, 12.9), (14.0, 15.4), (16.6, 12.8)]), ORANGE, angle=70)
    s.shape(ell(13.4, 10.2, 6.0, 3.5), ORANGE, angle=24)
    for x in (12.6, 15.0, 17.1):
        s.line(ell(x - 1.5, 10.2, 1.7, 2.7, -55, 55), (196, 84, 40), 0.42)
    s.shape(ell(9.4, 11.1, 0.75), (252, 248, 240), INK, width=0.34)
    s.line(ell(9.3, 11.0, 0.1, n=8), INK, 0.5, 1)
    s.line(ell(8.4, 9.3, 1.1, 0.8, 200, 320), RED, 0.4, 0.9)
    for x, y, r in ((5.8, 12.2, 0.45), (5.0, 13.8, 0.65), (5.9, 15.5, 0.4), (25.4, 9.4, 0.4), (26.0, 10.8, 0.55)):
        s.line(ell(x, y, r, n=20), BLUE, 0.32)
    for x, y, k, c in ((6.6, 5.0, 1, YELLOW), (17.0, 4.4, -1, PURPLE), (5.4, 7.6, 1, PINK)):  # Little ones.
        s.shape([(x + k * 1.0, y), (x + k * 2.1, y + 0.8), (x + k * 2.1, y - 0.8)], c, width=0.34)
        s.shape(ell(x, y, 1.35, 0.85), c, angle=20, width=0.36)
        s.line(ell(x - k * 0.65, y + 0.2, 0.05, n=8), INK, 0.3, 1)
    s.shape(star(11.4, 2.4, 1.5, 0.45, 80), RED, width=0.38)
    s.face(11.4, 2.5, 0.62)
    for i in range(6):  # An octopus that waves.
        a = -150 + i * 24
        s.line(curve([(24.0 + 1.2 * math.cos(math.radians(a)), 4.9 + 1.0 * math.sin(math.radians(a))), (24.0 + 2.4 * math.cos(math.radians(a)), 3.3 + 1.1 * math.sin(math.radians(a))), (24.0 + 3.3 * math.cos(math.radians(a)), 2.9 + 1.2 * math.sin(math.radians(a + 20)))]), PURPLE, 0.72, 0.85)
    s.shape(ell(24.0, 6.4, 1.9, 2.0), PURPLE, angle=60)
    s.face(24.0, 6.3, 1.25)
    return s


def cat():
    s = Sheet("CatOrange", 23, 30)
    s.sun(4.2, 25.4, 1.9)
    s.cloud(17.4, 26.2, 1.25), s.cloud(11.2, 23.4, 0.8)
    s.write("MY CAT", 3.6, 17.4, 2.5, BLUE, 0.48)
    s.heart(19.0, 14.6, 1.3), s.heart(21.0, 16.8, 0.75, PINK)
    for k in (-1, 1):  # What it is looking at.
        s.shape(ell(15.2 + k * 0.95, 13.1, 0.85, 1.0), PURPLE, width=0.32), s.shape(ell(15.2 + k * 0.75, 11.7, 0.62, 0.6), YELLOW, GOLD, width=0.3)
        s.line(curve([(15.2, 13.3), (15.2 + k * 0.4, 14.3), (15.2 + k * 0.9, 14.6)]), INK, 0.26)
    s.line([(15.2, 11.4), (15.2, 13.4)], INK, 0.45)
    s.shape([(2.6, 1.9), (21.4, 2.0), (22.4, 0.5), (1.4, 0.4)], PINK, PURPLE, 4)  # It stands on its rug.
    for i in range(7):
        s.line([(4.6 + i * 2.3, 1.7), (4.4 + i * 2.5, 0.7)], PURPLE, 0.5)
    for k in (0, 1):
        for i in range(4):
            s.line([(1.9 - i * 0.2 + k * 20.0 + k * i * 0.4, 1.8 - i * 0.4), (1.0 - i * 0.2 + k * 21.8 + k * i * 0.4, 1.9 - i * 0.45)], PURPLE, 0.3)
    s.line(curve([(17.0, 5.2), (19.6, 5.4), (19.4, 8.0), (20.8, 9.2)]), ORANGE, 1.1, 0.85)
    for x in (8.0, 9.9, 14.4, 16.3):
        s.shape([(x - 0.55, 1.2), (x + 0.75, 1.2), (x + 0.6, 4.0), (x - 0.6, 4.0)], ORANGE, angle=84)
    s.shape(ell(12.3, 5.0, 5.2, 2.15), ORANGE, angle=18)
    for x in (11.4, 13.1, 14.8, 16.2):
        s.line(curve([(x, 6.9 - (x - 12.3) ** 2 * 0.05), (x + 0.3, 5.9), (x, 5.1)]), (186, 84, 36), 0.5)
    for k in (-1, 1):
        s.shape([(6.6 + k * 2.6, 7.6), (6.6 + k * 2.5, 10.7), (6.6 + k * 0.6, 9.4)], ORANGE)
        s.fill([(6.6 + k * 2.2, 8.4), (6.6 + k * 2.1, 9.8), (6.6 + k * 1.2, 9.1)], PINK, 60, 0.36)
    s.shape(ell(6.6, 7.0, 2.9, 2.5), ORANGE, angle=20)
    for k in (-1, 1):
        s.shape(ell(6.6 + k * 1.1, 7.6, 0.55, 0.6), (190, 214, 120), INK, width=0.28), s.line([(6.6 + k * 1.1, 7.25), (6.6 + k * 1.1, 7.95)], INK, 0.32, 1)
        for d in (0.35, -0.35):
            s.line([(6.6 + k * 1.5, 6.3 + d * 0.5), (6.6 + k * 4.0, 6.3 + d * 1.6)], INK, 0.26)
        s.line(ell(6.6 + k * 0.4, 5.9, 0.4, 0.45, 180, 360, 12), INK, 0.3)
    s.shape(ell(6.6, 6.35, 0.38, 0.26), PINK, width=0.3)
    s.shape(ell(20.2, 2.5, 1.5), TEAL, angle=30)  # Its wool.
    for a in (20, 75, 130):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
        s.line([(20.2 + 1.3 * u * c - v * d, 2.5 + 1.3 * u * d + v * c) for u, v in ell(0, 0, 1, 0.5, 0, 180, 24)], (40, 96, 92), 0.3)
    return s


def family():
    s = Sheet("Family", 23, 30)
    s.sky(3.0)
    s.sun(18.8, 23.2, 2.0)
    s.cloud(6.0, 23.8, 1.2)
    s.shape([(9.6, 21.6), (13.0, 18.6), (11.0, 13.2), (7.2, 17.4)], RED)  # A kite, and its string down to the boy.
    s.line([(9.6, 21.6), (11.0, 13.2)], INK, 0.34), s.line([(7.2, 17.4), (13.0, 18.6)], INK, 0.34)
    s.line(curve([(11.0, 13.2), (12.2, 11.4), (11.0, 9.8), (12.0, 7.4)]), INK, 0.28)
    for x, y, c in ((11.9, 12.2, YELLOW), (11.5, 10.4, TEAL)):
        s.shape([(x - 0.8, y + 0.45), (x - 0.7, y - 0.5), (x + 0.8, y + 0.45), (x + 0.7, y - 0.5)], c, width=0.3)
    s.bird(15.6, 17.4), s.bird(18.4, 18.4, 0.8)
    s.heart(4.0, 11.2, 1.1), s.heart(5.8, 12.6, 0.7, PINK)
    s.ground(0.9)
    s.person(3.4, 0.9, 7.0, PURPLE, (196, 120, 50), up=(0.3, 0.1))
    s.person(7.6, 0.9, 7.4, GREEN, (70, 52, 46), False, BLUE, up=(0.1, 0.0))
    s.person(11.6, 0.9, 5.6, ORANGE, (70, 52, 46), False, TEAL, up=(0.0, 1.1))
    s.person(15.0, 0.9, 4.7, PINK, (196, 120, 50), up=(0.2, 0.3))
    s.dog(18.3, 0.7, 0.85, (150, 110, 76))
    s.bloom(21.9, 1.0, 4.9, RED, 6, 0.5)
    return s


def rainbow():
    s = Sheet("Rainbow")
    for i, c in enumerate((RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE)):
        for half in (0, 1):
            r = 13.0 - i * 0.98 - half * 0.5
            s.line(ell(15.0, 2.4, r, r * 1.08, 3, 177), c, 0.55, 0.62, shake=0.09)
    s.sun(3.2, 19.8, 1.5), s.cloud(25.8, 19.8, 1.2)
    s.bird(8.6, 20.6, 0.9), s.bird(20.2, 20.2, 0.8)
    s.ground(1.1)
    s.cloud(4.6, 2.6, 1.45), s.cloud(25.6, 2.5, 1.45)
    s.person(12.7, 1.1, 6.2, BLUE, (196, 120, 50), up=(0.9, 0.2)), s.person(17.0, 1.1, 5.7, RED, (70, 52, 46), False, PURPLE, up=(0.2, 0.9))
    s.heart(14.9, 8.3, 0.8, PINK)
    s.bloom(9.7, 1.1, 2.7, ORANGE, 5, 0.5), s.bloom(20.0, 1.1, 3.1, PINK, 6, 0.52)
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
    im.filter(ImageFilter.GaussianBlur(6)).save(OUT / (name + ".jpg"), quality=94)  # Seen large, the spots would have thin dark rims.


def main():
    for make in (house, flower, tree, fish, cat, family, rainbow):
        make().save()
    for i in range(5):
        splat("Splat%d" % (i + 1), 40 + i, 2 + i % 3)
    garden()


if __name__ == "__main__":
    main()
