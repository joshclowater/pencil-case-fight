"""Draws the pages of the giant notebooks for backdrops_books.py, with Pillow. Run: python3 drawings_books.py

Everything is measured in game units from the lower left corner of a page, with y up. A page is drawn twice as large as it
is saved, so that lines come out smooth. Pencil and crayon only stick to the high spots of the paper: that is the grain.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent / "drawings/books"
PAPER = (240, 234, 222)
GRAPHITE = (74, 70, 70)


def noise(w, h, cell, seed):
    """Smooth noise from 0 to 1 with spots of about cell pixels."""
    r = np.random.default_rng(seed)
    small = Image.fromarray((r.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), np.float32) / 255


def smooth(points, closed=False, step=0.04):
    """A soft curve through the points."""
    p = [np.array(q, float) for q in points]
    n = len(p)
    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = (p[(i + k) % n] if closed else p[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2))
        m = max(2, int(np.linalg.norm(c - b) / step))
        for j in range(m):
            t = j / m
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(p[0] if closed else p[-1])
    return [tuple(q) for q in out]


def straight(points, closed=False, step=0.06):
    """A line with sharp corners, cut into short bits so that it can wobble."""
    p = list(points) + ([points[0]] if closed else [])
    out = []
    for a, b in zip(p, p[1:]):
        m = max(1, int(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * j / m, a[1] + (b[1] - a[1]) * j / m) for j in range(m)]
    return out + [p[-1]]


def circle(x, y, rx, ry=None, a0=0.0, a1=360.0, turn=0.0):
    ry = rx if ry is None else ry
    n = max(12, int(abs(a1 - a0) / 6))
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    e = [(rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in e]


class Page:
    def __init__(self, w, h, dpu=110, seed=1):
        self.w, self.h, self.k = w, h, dpu * 2
        self.size = (int(w * self.k), int(h * self.k))
        self.r = random.Random(seed)
        self.seed = seed
        a = noise(*self.size, 260, seed)[..., None] * 0.035 + noise(*self.size, 6, seed + 1)[..., None] * 0.02
        self.a = np.clip(np.array(PAPER, np.float32)[None, None] * (0.973 + a), 0, 255)
        self.grain = noise(*self.size, 3.2, seed + 2) * 0.6 + noise(*self.size, 7.0, seed + 3) * 0.4
        self.at = lambda q: q  # Set by place(): moves, turns and scales what is drawn next.
        self.scale = 1.0
        self.start()

    # Two sheets of darkness, laid over each other when the colour is known.
    def start(self):
        self.ink = [Image.new("L", self.size, 0) for _ in range(3)]
        self.pens = [ImageDraw.Draw(i) for i in self.ink]

    def px(self, q):
        x, y = self.at(q)
        return x * self.k, (self.h - y) * self.k

    def place(self, x=0, y=0, turn=0, scale=1.0, flip=False):
        c, s = math.cos(math.radians(turn)) * scale, math.sin(math.radians(turn)) * scale
        f = -1 if flip else 1
        self.at = lambda q: (x + f * q[0] * c - q[1] * s, y + f * q[0] * s + q[1] * c)
        self.scale = scale

    def line(self, points, width=0.045, dark=0.85, passes=2, wobble=0.016):
        """A pencil line: it goes over the same path more than once, never in quite the same place, and lifts at the ends."""
        n = len(points)
        for k in range(passes):
            f1, f2, p1, p2 = self.r.uniform(2, 4), self.r.uniform(5, 9), self.r.random() * 6, self.r.random() * 6
            last = None
            for i, (x, y) in enumerate(points):
                t = i / max(1, n - 1)
                s = n * 0.03
                dx = math.sin(s * f1 + t * n * 0.05 * f1 + p1) + 0.4 * math.sin(t * n * 0.11 * f2 + p2)
                dy = math.cos(t * n * 0.05 * f1 + p2) + 0.4 * math.sin(t * n * 0.12 * f2 + p1)
                q = self.px((x + dx * wobble / self.scale, y + dy * wobble / self.scale))
                if last:
                    press = 0.72 + 0.28 * math.sin(t * n * 0.06 + p1)
                    ends = min(1.0, 0.45 + 6 * t, 0.45 + 6 * (1 - t))
                    v = int(255 * dark * press * ends * (1 if k == 0 else 0.6))
                    w = max(1, width * 1.2 * self.k * (0.75 + 0.35 * press) * (1 if k == 0 else 0.7))
                    self.pens[k].line([last, q], fill=v, width=round(w))
                    self.pens[k].ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=v)
                last = q

    def mask(self, *shapes):
        m = Image.new("L", self.size, 0)
        d = ImageDraw.Draw(m)
        for s in shapes:
            d.polygon([self.px(q) for q in s], fill=255)
        return m

    def hatch(self, shape, angle=50, gap=0.075, width=0.035, dark=0.35, fade=None, uneven=0.35):
        """Fills a shape with quick diagonal strokes. fade: (from, to) darkness from its bottom to its top."""
        m = self.mask(*(shape if isinstance(shape[0], list) else [shape]))
        box = m.getbbox()
        if not box:
            return
        layer = Image.new("L", self.size, 0)
        d = ImageDraw.Draw(layer)
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        half = math.hypot(box[2] - box[0], box[3] - box[1]) / 2
        ux, uy = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
        s = -half
        while s < half:
            t = -half
            while t < half:  # Several strokes one after the other, so the shading has a hand's rhythm.
                n = self.r.uniform(0.7, 1.6) * self.k * max(0.5, half / self.k * 0.7)
                j, b = self.r.gauss(0, gap * 0.25 * self.k), self.r.gauss(0, 0.03) * n
                a0, a1 = (cx - uy * (s + j) + ux * t, cy + ux * (s + j) + uy * t), (cx - uy * (s + j + b) + ux * (t + n), cy + ux * (s + j + b) + uy * (t + n))
                v = dark * self.r.uniform(1 - uneven, 1 + uneven)
                d.line([a0, a1], fill=int(255 * min(1, v)), width=max(1, round(width * self.k * self.r.uniform(0.7, 1.3))))
                t += n * self.r.uniform(0.85, 1.0)
            s += gap * self.k
        layer = ImageChops.multiply(layer, m.filter(ImageFilter.GaussianBlur(self.k * 0.01)))
        if fade:
            g = np.linspace(fade[1], fade[0], max(1, box[3] - box[1]), dtype=np.float32)
            g = np.concatenate([np.full(box[1], fade[1], np.float32), g, np.full(self.size[1] - box[3], fade[0], np.float32)])[:, None]
            layer = Image.fromarray(np.clip(np.asarray(layer, np.float32) * g, 0, 255).astype(np.uint8))
        self.ink[2] = ImageChops.lighter(self.ink[2], layer)
        self.pens[2] = ImageDraw.Draw(self.ink[2])

    def clear(self, *shapes):
        """Rubs out what is under a shape, so that the thing in front hides the thing behind."""
        m = np.asarray(self.mask(*shapes), np.float32) / 255
        for i in range(3):
            self.ink[i] = Image.fromarray((np.asarray(self.ink[i], np.float32) * (1 - m)).astype(np.uint8))
            self.pens[i] = ImageDraw.Draw(self.ink[i])

    def press(self, color=GRAPHITE, strength=1.0, tooth=0.75, soft=0.7):
        """Puts everything drawn since the last press on the paper in one colour. tooth: how much paper shows through."""
        left = np.ones((self.size[1], self.size[0]), np.float32)
        for i in self.ink:
            left *= 1 - np.asarray(i.filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255
        d = (1 - left) * strength
        d *= np.clip(1 + tooth * (self.grain - 0.52) * 4.2, 0.12, 1.25) * (1 - tooth) + tooth * np.clip((self.grain - 0.62 + d * 0.62) * 5.5, 0.05, 1)
        d = np.clip(d, 0, 1)[..., None]
        self.a = self.a * (1 - d) + np.array(color, np.float32)[None, None] * d
        self.start()

    def rules(self, gap=0.62, first=0.75, color=(150, 180, 208), margin=None, upright=False, strength=0.75):
        """The printed lines, half a millimetre thick as on any school paper. 0.18 apart is 9 mm."""
        m = Image.new("L", self.size, 0)
        d = ImageDraw.Draw(m)
        t = first
        w = max(1, round(0.010 * self.k))
        while t < (self.w if upright else self.h) - 0.1:
            if upright:
                d.line([(t * self.k, 0), (t * self.k, self.size[1])], fill=255, width=w)
            else:
                d.line([(0, (self.h - t) * self.k), (self.size[0], (self.h - t) * self.k)], fill=255, width=w)
            t += gap
        self.blend(m, color, strength)
        if margin:
            m = Image.new("L", self.size, 0)
            ImageDraw.Draw(m).line([(margin * self.k, 0), (margin * self.k, self.size[1])], fill=255, width=max(1, round(0.012 * self.k)))
            self.blend(m, (214, 128, 122), 0.8)

    def blend(self, m, color, strength):
        d = np.asarray(m.filter(ImageFilter.GaussianBlur(1)), np.float32)[..., None] / 255 * strength * (0.75 + 0.4 * self.grain[..., None])
        self.a = self.a * (1 - d) + np.array(color, np.float32) * d

    def save(self, name):
        i = Image.fromarray(np.clip(self.a, 0, 255).astype(np.uint8)).resize((self.size[0] // 2, self.size[1] // 2), Image.LANCZOS)
        i.save(OUT / (name + ".jpg"), quality=93)
        print(name, i.size)


# ---- things to draw ----------------------------------------------------------------------------------------------------

PUFFS = {3: [(-0.32, 0.18, 0.18), (0.0, 0.33, 0.24), (0.32, 0.18, 0.18)],
         4: [(-0.35, 0.15, 0.15), (-0.15, 0.29, 0.19), (0.12, 0.26, 0.19), (0.34, 0.16, 0.16)],
         5: [(-0.38, 0.12, 0.12), (-0.21, 0.26, 0.16), (0.03, 0.32, 0.2), (0.25, 0.22, 0.15), (0.39, 0.11, 0.11)]}


def cloud_shape(w, h, puffs=4):
    """The outline of overlapping circles on a nearly flat base. The middle of the base is at (0, 0)."""
    c = PUFFS[puffs]
    cuts = []
    for (x0, y0, r0), (x1, y1, r1) in zip(c, c[1:]):  # The upper point where two neighbours cross.
        d = math.hypot(x1 - x0, y1 - y0)
        a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
        k = math.sqrt(r0 * r0 - a * a)
        cuts.append((x0 + a * (x1 - x0) / d - k * (y1 - y0) / d, y0 + a * (y1 - y0) / d + k * (x1 - x0) / d))
    out = []
    for i, (x, y, r) in enumerate(c):
        a0 = -90.0 if i == 0 else math.degrees(math.atan2(cuts[i - 1][1] - y, cuts[i - 1][0] - x))
        a1 = -90.0 if i == len(c) - 1 else math.degrees(math.atan2(cuts[i][1] - y, cuts[i][0] - x))
        while a1 >= a0:
            a1 -= 360
        n = max(4, int((a0 - a1) / 7))
        out += [(x + r * math.cos(math.radians(a0 + (a1 - a0) * j / n)), y + r * math.sin(math.radians(a0 + (a1 - a0) * j / n))) for j in range(n)]
    left, right = c[0][0], c[-1][0]
    out += [(right + (left - right) * j / 24, -0.012 * math.sin(math.pi * j / 24)) for j in range(25)]
    tall = h / (max(q[1] for q in out) * w)
    return [(x * w, y * w * tall) for x, y in out]


def cloud(p, x, y, w=2.6, h=1.1, shade=0.2, puffs=4):
    p.place(x, y)
    s = cloud_shape(w, h, puffs)
    p.line(s, 0.042, 0.72)
    p.hatch([q for q in s if q[1] < h * 0.5], 40, 0.09, 0.03, shade, (1.2, 0.2))


def star(p, x, y, r=0.4, turn=8, shade=0.25):
    p.place(x, y, turn)
    s = [(math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45), math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.45)) for i in range(10)]
    p.line(straight(s, True, 0.05), 0.042, 0.75)
    p.hatch(s, 55, 0.07, 0.03, shade)


def rocket(p, x, y, turn=-32, scale=1.0):
    p.place(x, y, turn, scale)
    body = smooth([(-0.34, -0.85), (-0.5, -0.2), (-0.42, 0.55), (0, 1.3), (0.42, 0.55), (0.5, -0.2), (0.34, -0.85)])
    left, right = [(-0.48, -0.1), (-0.95, -0.6), (-0.98, -1.15), (-0.38, -0.72)], [(0.48, -0.1), (0.95, -0.6), (0.98, -1.15), (0.38, -0.72)]
    for f in (left, right):
        s = smooth(f)
        p.line(s, 0.05)
        p.hatch(s, 62, 0.06, 0.035, 0.5)
    p.line(body)
    p.line(straight([(-0.34, -0.85), (0.34, -0.85)]))
    p.line(smooth([(-0.34, 0.72), (0, 0.62), (0.34, 0.72)]))
    p.hatch([q for q in body if q[1] > 0.66], 62, 0.055, 0.035, 0.45)
    p.hatch(smooth([(0.2, -0.85), (0.28, 0), (0.2, 0.6), (0.42, 0.55), (0.5, -0.2), (0.34, -0.85)]), 62, 0.07, 0.03, 0.32)
    for r in (0.27, 0.18):
        p.line(circle(0, 0.18, r))
    p.hatch(circle(0, 0.18, 0.18), 30, 0.05, 0.03, 0.4)
    p.line(straight([(-0.26, -0.85), (-0.22, -1.02), (0.22, -1.02), (0.26, -0.85)]))
    flame = smooth([(-0.24, -1.05), (-0.42, -1.45), (-0.3, -1.75)]) + smooth([(-0.3, -1.75), (-0.12, -1.55), (0.02, -2.05)]) + smooth([(0.02, -2.05), (0.14, -1.6), (0.34, -1.75)]) + smooth([(0.34, -1.75), (0.42, -1.4), (0.24, -1.05)])
    p.line(flame)
    p.line(smooth([(-0.12, -1.1), (-0.14, -1.35), (0, -1.65), (0.14, -1.35), (0.12, -1.1)]), 0.035, 0.6)


def cat(p, x, y, scale=1.0, flip=False):
    p.place(x, y, 0, scale, flip)
    tail = smooth([(0.98, 0.75), (1.4, 0.85), (1.45, 1.3), (1.32, 1.65), (1.42, 1.78), (1.6, 1.66), (1.68, 1.25), (1.55, 0.72), (1.05, 0.5)])
    p.line(tail)
    body = smooth([(-0.42, 0.85), (-0.5, 0.45), (-0.44, 0.0), (-0.2, -0.02), (-0.16, 0.3), (0.0, 0.32), (0.02, 0.02), (0.24, 0.0), (0.28, 0.3), (0.5, 0.33), (0.52, 0.02), (0.74, 0.0), (0.8, 0.3), (0.9, 0.02), (1.1, 0.03), (1.12, 0.5), (0.98, 0.92), (0.4, 1.02)])
    p.line(body)
    head = smooth([(-0.78, 1.3), (-0.72, 1.75), (-0.62, 2.12), (-0.32, 1.92), (0.0, 1.95), (0.3, 2.14), (0.42, 1.75), (0.46, 1.3), (0.2, 0.96), (-0.16, 0.88), (-0.52, 0.98)], True)
    p.clear(head)
    p.line(head)
    for ear in ([(-0.62, 1.8), (-0.57, 1.99), (-0.42, 1.87)], [(0.13, 1.88), (0.26, 2.0), (0.31, 1.8)]):
        p.hatch(ear, 60, 0.05, 0.03, 0.6)
    for ex in (-0.4, 0.1):
        p.line(circle(ex, 1.42, 0.055, 0.075), 0.07, 1.0)
    p.line(straight([(-0.2, 1.26), (-0.1, 1.26), (-0.15, 1.2)], True), 0.04)
    p.line(smooth([(-0.32, 1.14), (-0.24, 1.08), (-0.15, 1.18), (-0.06, 1.08), (0.03, 1.14)]), 0.035)
    for s in (-1, 1):
        for k in (-0.08, 0.02, 0.12):
            p.line(straight([(-0.16 + s * 0.4, 1.22 + k * 0.6), (-0.16 + s * 0.82, 1.2 + k * 1.7)]), 0.026, 0.6, 1)
    for sx in (-0.28, -0.15, -0.02):
        p.line(straight([(sx, 1.88), (sx, 1.68 + abs(sx + 0.15) * 0.5)]), 0.05, 0.6)
    for sx in (0.5, 0.7, 0.88):
        p.line(smooth([(sx, 0.98), (sx + 0.05, 0.8), (sx, 0.64)]), 0.05, 0.55)
    for a, b in (((1.4, 0.95), (1.66, 0.98)), ((1.42, 1.2), (1.68, 1.22)), ((1.35, 1.5), (1.6, 1.5))):
        p.line(straight([a, b]), 0.045, 0.55)
    p.hatch(body, 58, 0.1, 0.03, 0.22, (1.3, 0.5))


def sun(p, x, y, r=0.85):
    p.place(x, y)
    p.line(circle(0, 0, r, a0=80, a1=450))
    for i in range(12):
        a = i * 30 + 4
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if i % 2:
            p.line(straight([(c * r * 1.22, s * r * 1.22), (c * r * 1.62, s * r * 1.62)]), 0.055, 0.7)
        else:
            u, v = -s * 0.17, c * 0.17
            t = [(c * r * 1.14 + u, s * r * 1.14 + v), (c * r * 1.75, s * r * 1.75), (c * r * 1.14 - u, s * r * 1.14 - v)]
            p.line(straight(t, True))
            p.hatch(t, 45, 0.07, 0.03, 0.35)
    for s in (-1, 1):
        p.line(circle(s * 0.27, 0.16, 0.05, 0.1), 0.06, 0.95)
        p.hatch(circle(s * 0.48, -0.14, 0.15, 0.1), 45, 0.05, 0.03, 0.5)
    p.line(smooth([(-0.34, -0.14), (-0.18, -0.34), (0.05, -0.38), (0.3, -0.24), (0.36, -0.12)]), 0.05)
    p.hatch([q for q in circle(0, 0, r)], 50, 0.13, 0.03, 0.16)


def kite(p, x, y, turn=-24, scale=1.0):
    p.place(x, y, turn, scale)
    k = [(0, 1.05), (0.72, 0.25), (0, -1.1), (-0.72, 0.25)]
    p.line(straight(k, True), 0.05)
    p.line(straight([(0, 1.05), (0, -1.1)]), 0.035, 0.65)
    p.line(straight([(-0.72, 0.25), (0.72, 0.25)]), 0.035, 0.65)
    p.hatch([(0, 1.05), (0.72, 0.25), (0, 0.25)], 60, 0.06, 0.035, 0.45)
    p.hatch([(0, -1.1), (-0.72, 0.25), (0, 0.25)], 60, 0.06, 0.035, 0.45)
    tail = smooth([(0, -1.1), (0.25, -1.5), (-0.1, -1.95), (0.25, -2.4), (0.0, -2.8), (0.3, -3.2)])
    p.line(tail, 0.035, 0.7)
    for i in (0.24, 0.5, 0.76):
        bx, by = tail[int(i * len(tail))]
        for s in (-1, 1):
            b = [(bx, by), (bx + s * 0.27, by + 0.15), (bx + s * 0.27, by - 0.13)]
            p.line(straight(b, True), 0.035)
            p.hatch(b, 45, 0.05, 0.03, 0.4)


def boat(p, x, y, scale=1.0):
    p.place(x, y, 0, scale)
    hull = [(-1.45, 0.55), (-0.85, -0.2), (0.85, -0.2), (1.45, 0.55), (0.55, 0.36), (0, 0.55), (-0.55, 0.36)]
    sail = [(-0.62, 0.42), (0, 1.55), (0.62, 0.42)]
    p.line(straight(sail), 0.05)
    p.hatch([(0, 1.55), (0.62, 0.42), (0, 0.55)], 65, 0.065, 0.035, 0.45)
    p.line(straight([(0, 1.55), (0, 0.55)]), 0.035, 0.6)
    p.line(straight(hull, True), 0.05)
    p.line(straight([(-0.55, 0.36), (-0.25, -0.2)]), 0.03, 0.5)
    p.line(straight([(0.55, 0.36), (0.25, -0.2)]), 0.03, 0.5)
    p.hatch([(1.45, 0.55), (0.55, 0.36), (0.25, -0.2), (0.85, -0.2)], 65, 0.065, 0.035, 0.42)
    for k, (a, b) in enumerate(((-2.3, 2.2), (-1.7, 2.6), (-2.1, 1.3))):
        yy = -0.28 - 0.24 * k
        n = int((b - a) / 0.34)
        w = []
        for i in range(n):
            w += [(a + i * 0.34 + 0.34 * t, yy + 0.11 * math.sin(math.pi * t)) for t in (0, 0.25, 0.5, 0.75)]
        p.line(w, 0.04, 0.65)


def planet(p, x, y, r=0.95, turn=18):
    p.place(x, y, turn)
    ball = circle(0, 0, r)
    p.line(circle(0, 0, r, a0=20, a1=385), 0.05)
    for q in (0.45, 0.12, -0.52):
        e = math.sqrt(1 - q * q) * r
        p.line(smooth([(-e, q * r), (0, q * r - 0.16), (e, q * r)]), 0.035, 0.55)
    p.line(circle(-0.35, 0.02, 0.16, 0.11), 0.035, 0.6)
    p.line(circle(0.2, -0.62, 0.12, 0.08), 0.035, 0.6)
    p.hatch(ball, 52, 0.08, 0.035, 0.32, (1.3, 0.35))
    ring = circle(0, -0.05, r * 1.9, r * 0.42, 148, 392)
    inner = circle(0, -0.05, r * 1.5, r * 0.27, 143, 397)
    p.clear(ring + inner[::-1])
    p.line(ring, 0.05)
    p.line(inner, 0.04, 0.7)
    p.hatch(ring + inner[::-1], 70, 0.07, 0.03, 0.4)


def plane(p, x, y, turn=12, scale=1.0):
    """A paper plane with the dashed loop that it flew."""
    p.place(x, y, turn, scale)
    p.line(straight([(-1.1, 0.5), (1.2, 0.35), (-0.55, -0.35)], True), 0.05)
    p.line(straight([(1.2, 0.35), (-0.62, 0.08)]), 0.04)
    p.line(straight([(-0.62, 0.08), (-0.42, -0.72), (-0.05, -0.15)]), 0.045)
    p.hatch([(1.2, 0.35), (-0.62, 0.08), (-0.42, -0.72), (-0.05, -0.15)], 60, 0.06, 0.035, 0.5)
    trail = smooth([(-1.2, 0.05), (-2.0, -0.25), (-2.6, 0.25), (-2.2, 0.85), (-1.75, 0.35), (-2.3, -0.65), (-3.4, -0.95), (-4.3, -0.6)])
    for i in range(0, len(trail) - 5, 9):
        p.line(trail[i:i + 6], 0.04, 0.65, 1)


def flower(p, x, y, scale=1.0, lean=0.12):
    p.place(x, y, 0, scale)
    p.line(smooth([(0, 0), (lean, 0.7), (0, 1.35)]), 0.055)
    leaf = smooth([(0.1, 0.45), (0.45, 0.82), (0.75, 0.78), (0.5, 0.45), (0.1, 0.45)])
    p.line(leaf, 0.045)
    p.hatch(leaf, 40, 0.06, 0.03, 0.4)
    petals = [circle(math.cos(math.radians(a)) * 0.4, 1.72 + math.sin(math.radians(a)) * 0.4, 0.26, 0.2, turn=a) for a in range(20, 380, 60)]
    for q in petals:
        p.line(q, 0.042)
    p.clear(circle(0, 1.72, 0.22))
    p.line(circle(0, 1.72, 0.21), 0.05)
    p.hatch(circle(0, 1.72, 0.2), 40, 0.05, 0.03, 0.55)


def house(p, x, y, scale=1.0):
    p.place(x, y, 0, scale)
    p.line(straight([(-0.9, 0), (-0.9, 1.1), (0.9, 1.1), (0.9, 0)], True), 0.05)
    roof = [(-1.15, 1.05), (0, 2.0), (1.15, 1.05)]
    p.line(straight(roof, True), 0.05)
    p.hatch(roof, 58, 0.075, 0.035, 0.45)
    p.line(smooth([(-0.25, 0), (-0.25, 0.55), (0, 0.72), (0.25, 0.55), (0.25, 0)]), 0.045)
    p.line(circle(0.15, 0.32, 0.03), 0.04)
    for wx in (-0.6, 0.6):
        p.line(straight([(wx - 0.18, 0.48), (wx + 0.18, 0.48), (wx + 0.18, 0.84), (wx - 0.18, 0.84)], True), 0.04)
        p.line(straight([(wx, 0.48), (wx, 0.84)]), 0.03, 0.6, 1)
        p.line(straight([(wx - 0.18, 0.66), (wx + 0.18, 0.66)]), 0.03, 0.6, 1)
    p.line(straight([(0.5, 1.6), (0.5, 2.05), (0.78, 2.05), (0.78, 1.37)]), 0.045)


# ---- pages -------------------------------------------------------------------------------------------------------------

def desk_pages():
    """Three open notebooks, from left to right. The most looked-at part is between 0.5 and 6 units above the bottom."""
    size = (9.6, 11.6)

    def page(name, seed, margin, draw):
        p = Page(*size, seed=seed)
        p.rules(margin=margin)
        draw(p)
        p.place()
        p.press(strength=1.0, tooth=0.6)
        p.save(name)

    def one(p):
        rocket(p, 5.0, 3.0, -32, 1.02)
        cloud(p, 7.6, 5.7, 2.6, 1.30, puffs=4)
        cloud(p, 3.6, 8.2, 2.2, 1.10, puffs=3)
        star(p, 7.5, 2.4, 0.36)
        star(p, 3.1, 5.4, 0.3, -12)

    def two(p):
        cat(p, 6.2, 1.55, 1.0)
        cloud(p, 2.9, 4.6, 2.4, 1.20, puffs=5)
        cloud(p, 7.7, 6.5, 2.2, 1.10, puffs=5)
        star(p, 2.0, 2.1, 0.3, 14)
        star(p, 5.0, 7.6, 0.34, -6)

    def three(p):
        sun(p, 3.4, 5.6)
        kite(p, 6.9, 5.2, -26, 1.0)
        flower(p, 3.2, 0.62, 1.0)
        flower(p, 4.5, 0.62, 0.72, -0.1)
        cloud(p, 5.6, 8.6, 2.4, 1.20, puffs=5)

    def four(p):
        boat(p, 4.4, 1.75, 1.12)
        cloud(p, 2.6, 5.2, 2.5, 1.25, puffs=5)
        cloud(p, 6.9, 4.5, 2.0, 1.00, puffs=3)
        star(p, 8.3, 2.7, 0.32, 9)
        star(p, 4.9, 7.2, 0.36, -9)

    def five(p):
        planet(p, 5.4, 3.5)
        star(p, 2.7, 2.0, 0.36)
        star(p, 7.9, 5.9, 0.42, -10)
        star(p, 3.1, 5.9, 0.28, 18)
        star(p, 8.3, 1.7, 0.27, 20)
        cloud(p, 5.0, 8.2, 2.4, 1.20, puffs=5)

    def six(p):
        house(p, 2.8, 1.0, 1.0)
        plane(p, 7.0, 4.9, 14, 0.95)
        flower(p, 6.4, 0.62, 0.85)
        cloud(p, 3.3, 7.2, 2.3, 1.15, puffs=3)
        star(p, 8.0, 2.4, 0.3, 11)

    for i, (margin, draw) in enumerate(((1.35, one), (None, two), (1.35, three), (None, four), (1.35, five), (None, six))):
        page("page%d" % (i + 1), 10 + i, margin, draw)


def storm(p, x, y, w, h, dark=1.0, puffs=4):
    """A big charcoal cloud: strokes in two directions, heavier at the bottom, and a bold outline."""
    p.place(x, y)
    s = cloud_shape(w, h, puffs)
    rub = np.asarray(p.mask(s).filter(ImageFilter.GaussianBlur(4)), np.float32)[..., None] / 255
    p.a = p.a * (1 - rub * 0.35 * dark) + np.array((176, 172, 170), np.float32) * rub * 0.35 * dark  # Smudged with a finger.
    p.hatch(s, 47, 0.085, 0.07, 0.62 * dark, (1.25, 0.75), 0.4)
    p.hatch([q for q in s if q[1] < h * 0.45], 33, 0.12, 0.06, 0.8 * dark, (1.2, 0.5), 0.4)
    p.press((92, 88, 94), 0.85, 0.85)
    p.place(x, y)
    p.line(s, 0.085, 0.95 * dark, 2, 0.03)
    p.press((58, 54, 60), 0.9, 0.7)


def bolt(p, x, y, h=2.4, flip=False):
    p.place(x, y, 0, h / 2.4, flip)
    s = [(0.28, 0), (-0.42, -1.1), (0.02, -1.02), (-0.42, -2.4), (0.62, -0.72), (0.16, -0.78), (0.72, 0)]
    m = np.asarray(p.mask(s).filter(ImageFilter.GaussianBlur(2)), np.float32)[..., None] / 255
    p.a = p.a * (1 - m * 0.55) + np.array((240, 205, 104), np.float32) * m * 0.55
    p.hatch(s, 58, 0.075, 0.075, 0.9)
    p.press((228, 176, 52), 1.0, 0.8)
    p.place(x, y, 0, h / 2.4, flip)
    p.line(straight(s, True), 0.06, 0.9, 2, 0.02)
    p.press((128, 98, 52), 0.85, 0.7)


def crackle(p, x, y, n, seed):
    """Thin yellow sparks beside a bolt."""
    r = random.Random(seed)
    p.place()
    q = [(x, y)]
    for i in range(n):
        q.append((q[-1][0] + (0.28 if i % 2 else -0.3) * r.uniform(0.6, 1.3), q[-1][1] - r.uniform(0.25, 0.5)))
    p.line(straight(q), 0.05, 0.75, 1)
    p.line(straight([q[n // 2], (q[n // 2][0] + 0.4, q[n // 2][1] - 0.35)]), 0.04, 0.7, 1)
    p.press((226, 180, 76), 0.85, 0.8)


def scribble(p, x, y, r, turns, seed, squash=0.75):
    """An angry knot of purple crayon, like the boss."""
    k = random.Random(seed)
    p.place()
    c, e = k.random() * 6, k.random() * 6
    pts = []
    for i in range(turns * 26):
        t = i / 26 * math.tau
        big, thin, lean = r * (0.62 + 0.14 * math.sin(t * 0.37 + c)), 0.72 + 0.25 * math.sin(t * 0.23 + e), t * 0.13 + c
        u, v = math.cos(t) * big, math.sin(t) * big * thin
        ox, oy = 0.36 * r * math.cos(t * 0.31 + e), 0.36 * r * math.sin(t * 0.43 + c)
        pts.append((x + ox + u * math.cos(lean) - v * math.sin(lean), y + (oy + u * math.sin(lean) + v * math.cos(lean)) * squash))
    p.line(pts, 0.085, 0.8, 1, 0.02)
    p.press((126, 92, 168), 0.75, 0.85)


def throne_page():
    p = Page(28.0, 11.6, 80, 40)
    p.a = p.a * np.array((0.965, 0.972, 0.99), np.float32)
    p.rules(0.72, 0.5, (158, 160, 172), None, True, 0.6)
    r = random.Random(5)
    # Rain first: everything else is drawn over it.
    for _ in range(330):
        x, y, n = r.uniform(0.6, 27.6), r.uniform(0.4, 6.4), r.uniform(0.3, 0.75)
        p.line(straight([(x, y), (x - n * 0.22, y - n)], step=0.1), 0.034, r.uniform(0.4, 0.8), 1, 0.006)
    p.press((92, 104, 128), 0.75, 0.6)
    scribble(p, 1.9, 2.0, 1.15, 13, 1)
    scribble(p, 14.3, 5.0, 1.5, 15, 2, 0.6)
    scribble(p, 26.2, 5.9, 1.2, 13, 3)
    scribble(p, 21.2, 1.35, 0.85, 9, 7, 0.6)
    storm(p, 8.9, 7.9, 6.0, 2.2, 0.62, puffs=5)
    storm(p, 23.6, 8.3, 5.4, 2.0, 0.6)
    bolt(p, 8.6, 7.8, 2.2)
    bolt(p, 25.4, 8.2, 1.5, True)
    storm(p, 4.4, 5.5, 5.6, 2.5, 1.0)
    storm(p, 17.4, 6.3, 6.4, 2.7, 0.95, puffs=5)
    storm(p, 12.1, 4.3, 4.6, 1.8, 0.6, puffs=3)
    storm(p, 23.7, 4.9, 5.4, 2.3, 1.0, puffs=4)
    bolt(p, 5.2, 5.35, 3.0)
    bolt(p, 18.4, 6.1, 2.9, True)
    bolt(p, 24.2, 4.75, 2.9)
    bolt(p, 12.4, 4.2, 2.1, True)
    for i, (x, y, n) in enumerate(((2.9, 5.1, 5), (6.7, 5.0, 4), (15.9, 6.0, 5), (20.3, 5.9, 5), (22.2, 4.5, 4), (26.0, 4.4, 5), (10.7, 4.0, 4))):
        crackle(p, x, y, n, i)
    p.save("storm")


# ---- the blurred room behind -------------------------------------------------------------------------------------------

def room(name, w, h, draw, blur, dpu=48):
    """A picture out of focus: w by h units, from the lower left corner."""
    i = Image.new("RGB", (int(w * dpu), int(h * dpu)), "#d9c19a")
    d = ImageDraw.Draw(i)

    def box(x0, y0, x1, y1, c):
        d.rectangle([x0 * dpu, (h - y1) * dpu, x1 * dpu, (h - y0) * dpu], fill=c)
    draw(box, d, dpu)
    i = i.filter(ImageFilter.GaussianBlur(blur * dpu))
    i.save(OUT / (name + ".jpg"), quality=92)


def shelves(seed, tones, wall="#e2c9a0"):
    """Bookshelves with muted books on them."""
    def draw(box, d, k):
        r = random.Random(seed)
        box(0, 0, 8, 12, wall)
        box(0, 0, 8, 9.6, "#c59a64")
        for y in (0.0, 3.0, 5.9):
            box(0.0, y + 0.25, 8, y + 2.85, "#a27748")
            x = 0.1
            while x < 7.8:
                b = r.uniform(0.28, 0.6)
                box(x, y + 0.25, x + b, y + r.uniform(1.5, 2.3), r.choice(tones))
                x += b + (r.uniform(0.3, 0.9) if r.random() < 0.18 else 0.02)
            box(0, y, 8, y + 0.28, "#dcb27a")
    return draw


def window(box, d, k):
    """A bright window with a garden behind it, and a white sill."""
    r = random.Random(3)
    box(0, 0, 8, 12, "#d8c9b2")
    box(0, 3.2, 4.3, 12, "#f1ece0")
    box(0, 3.9, 3.55, 12, "#f3f3d8")
    for _ in range(70):
        x, y, q = r.uniform(0, 3.5), r.uniform(4.2, 12), r.uniform(0.2, 0.6)
        c = r.choice(["#c9d59a", "#dbe3b0", "#f8f5dc", "#c3cf98", "#fffbe8", "#e9ebc0"])
        d.ellipse([(x - q) * k, (12 - y - q) * k, (x + q) * k, (12 - y + q) * k], fill=c)
    box(3.55, 3.2, 4.3, 12, "#efe8da")
    box(0, 3.2, 4.3, 3.95, "#f6f1e6")
    box(0, 2.55, 4.9, 3.25, "#fbf5e8")
    box(0, 2.3, 4.9, 2.6, "#cbb99d")


def rooms():
    soft = ["#a9614f", "#c08a4e", "#7f9a83", "#6f8ca0", "#d8c08c", "#b9786a", "#8d7f9b", "#e4d6b4"]
    room("room1", 8, 12, shelves(4, soft), 0.22)
    room("room2", 8, 12, shelves(9, soft[::-1]), 0.22)
    room("window", 8, 12, window, 0.2)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    desk_pages()
    throne_page()
    rooms()
