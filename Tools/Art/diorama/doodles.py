"""Doodles in the hand that drew the heroes: a thick, slightly ragged charcoal outline, solid crayon colour, and small faces.

drawings_walls.py puts them on the big pages of zone 1, around the heroes and the cat of the opening scene. The width and the tone of the
outline are measured on Art/Heroes, the grain of the colouring is taken from Potato, and like the heroes the finished doodles darken the
paper, so that its lines show through. Everything is in units from the lower left corner of a page, with y up.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import drawings_books as B
from drawings_books import circle, smooth, straight

POTATO = Path(__file__).resolve().parents[3] / "Assets/_Project/Art/Heroes/Potato.png"
LINE, INK, STRENGTH = 0.098, 0.335, 0.9  # Width of the outline, its grey, and how much it covers the paper (the same as PaintPage in IntroView.cs).
YELLOW, GOLD, ORANGE, RED, ROSE, GREEN, LIME, LEAF, BLUE, SKY, VIOLET, BROWN, BARK, CREAM, WHITE = (
    (255, 217, 50), (250, 184, 60), (250, 146, 62), (244, 92, 92), (250, 128, 150), (120, 192, 84), (176, 214, 120), (84, 160, 66), (78, 148, 232), (186, 216, 240), (160, 106, 214), (178, 112, 66), (142, 84, 48), (253, 240, 204), (253, 253, 252))


def grain(w, h, px):
    """The strokes of the crayon, as light and dark around 1. px: pixels for one pixel of Potato."""
    a = np.asarray(Image.open(POTATO).convert("RGB").crop((236, 108, 316, 166))).astype(np.float32).mean(2)
    a = np.concatenate([a, a[::-1]], 0); a = np.concatenate([a, a[:, ::-1]], 1)
    im = Image.fromarray(np.uint8(np.clip(a / a.mean() * 128, 0, 255))); im = im.resize((round(im.width * px), round(im.height * px)), Image.BICUBIC); t = np.asarray(im).astype(np.float32) / 128
    def tiled(dy, dx, t): return np.roll(np.tile(t, (h // t.shape[0] + 2, w // t.shape[1] + 2)), (dy, dx), (0, 1))[:h, :w]
    # Two layers that never line up, or the repeat shows on the meadows.
    return 1 + 0.8 * (tiled(0, 0, t) - 1) + 0.8 * (tiled(37, 61, np.asarray(im.resize((round(im.width * 1.37), round(im.height * 1.23)), Image.BICUBIC)).astype(np.float32) / 128) - 1)


class Doodles:
    def __init__(self, page):
        self.p, self.k, (self.w, self.h) = page, page.k, page.size
        self.rgb, self.a = np.ones((self.h, self.w, 3), np.float32), np.zeros((self.h, self.w), np.float32)
        self.wax, self.rough = grain(self.w, self.h, self.k / 267), B.noise(self.w, self.h, 0.016 * self.k, 77) - 0.5
        self.place()

    def place(self, x=0.0, y=0.0, scale=1.0, turn=0.0, flip=False):
        c, s, f = math.cos(math.radians(turn)) * scale, math.sin(math.radians(turn)) * scale, -1 if flip else 1
        self.at = lambda q: ((x + f * q[0] * c - q[1] * s) * self.k, self.h - (y + f * q[0] * s + q[1] * c) * self.k)
        return self

    def _lay(self, draw, points, room, color, alpha):
        """Draws a mask around the points and puts one colour through it."""
        xs, ys = [q[0] for q in points], [q[1] for q in points]; r = int(room * self.k) + 4
        x0, y0, x1, y1 = max(0, int(min(xs)) - r), max(0, int(min(ys)) - r), min(self.w, int(max(xs)) + r), min(self.h, int(max(ys)) + r)
        if x1 <= x0 or y1 <= y0: return
        m = Image.new("L", (x1 - x0, y1 - y0)); draw(ImageDraw.Draw(m), [(a - x0, b - y0) for a, b in points])
        m = np.asarray(m.filter(ImageFilter.GaussianBlur(0.012 * self.k))).astype(np.float32) / 255; here = np.s_[y0:y1, x0:x1]
        a = np.clip((m - 0.5 + self.rough[here] * 0.55) * 2.6 + 0.5, 0, 1) * alpha; tone = color(here, a)
        old = self.a[here]; out = a + old * (1 - a); self.rgb[here] = (tone * a[..., None] + self.rgb[here] * (old * (1 - a))[..., None]) / np.maximum(out, 1e-4)[..., None]; self.a[here] = out

    def fill(self, points, color, alpha=1.0):
        c = np.float32(color) / 255
        def tone(here, a):
            g = self.wax[here][..., None]
            return np.clip(c * g ** (0.9 if sum(color) < 700 else 0.25), 0, 1)
        self._lay(lambda d, q: d.polygon(q, fill=255), [self.at(q) for q in points], 0.03, tone, alpha)
        return self

    def line(self, points, width=LINE, closed=False):
        q = [self.at(a) for a in points]; q = q + [q[0]] if closed else q; r = width * self.k / 2
        def draw(d, q):
            d.line(q, fill=255, width=round(2 * r), joint="curve")
            for x, y in (q[0], q[-1]): d.ellipse([x - r, y - r, x + r, y + r], fill=255)
        self._lay(draw, q, width, lambda here, a: np.repeat(np.clip(INK + self.rough[here] * 0.16 + (self.wax[here] - 1) * 0.25, 0, 1)[..., None], 3, 2), 1.0)
        return self

    def shape(self, points, color, width=LINE, inner=()):
        """A coloured shape with its outline on top. inner: more (points, colour) inside it, without one of their own."""
        self.fill(points, color)
        for q, c in inner: self.fill(q, c)
        return self.line(points, width, True)

    def face(self, x, y, s=1.0, smile=0.11, shut=False, blush=ROSE):
        """Two oval eyes and a smile, like the heroes have."""
        for e in (-1, 1):
            if shut: self.line(smooth([(x + e * 0.2 * s - 0.07 * s, y), (x + e * 0.2 * s, y - 0.05 * s), (x + e * 0.2 * s + 0.07 * s, y)], step=0.02), 0.055 * s)
            else: self.line(circle(x + e * 0.2 * s, y, 0.022 * s, 0.045 * s), 0.10 * s)
            if blush: self.fill(circle(x + e * 0.36 * s, y - 0.13 * s, 0.085 * s, 0.055 * s), blush, 0.75)
        self.line(smooth([(x - smile * s, y - 0.10 * s), (x, y - 0.19 * s), (x + smile * s, y - 0.10 * s)], step=0.02), 0.06 * s)
        return self

    def press(self):
        self.p.a *= 1 + (self.rgb - 1) * (self.a * STRENGTH)[..., None]


# ---- Things ------------------------------------------------------------------------------------------------------------

def sun(d, x, y, r=0.72):
    d.place(x, y, 1, 6)
    for i in range(12):
        a = i / 12 * math.tau; tip, half = r * (1.78 if i % 2 == 0 else 1.52), 0.20
        ray = [(r * 1.02 * math.cos(a - half), r * 1.02 * math.sin(a - half)), (tip * math.cos(a), tip * math.sin(a)), (r * 1.02 * math.cos(a + half), r * 1.02 * math.sin(a + half))]
        d.shape(ray, GOLD if i % 2 == 0 else ORANGE, 0.085)
    d.shape(circle(0, 0, r), YELLOW, LINE, [(smooth([(-r * 0.9, -r * 0.35), (-r * 0.3, -r * 0.94), (r * 0.5, -r * 0.84), (r * 0.94, -r * 0.2), (r * 0.5, -r * 0.62), (-r * 0.2, -r * 0.72)], True), GOLD)])
    d.place(x, y).face(0, 0.08, r * 1.5, 0.15)


def cloud(d, x, y, s=1.0, face=None, flip=False, tint=SKY):
    """Flat below and five puffs above. face: open, shut or None."""
    d.place(x, y, s, 0, flip)
    top = [(-1.15, 0.02), (-1.32, 0.30), (-1.10, 0.58), (-0.82, 0.60), (-0.74, 0.95), (-0.36, 1.10), (-0.05, 0.93), (0.14, 1.20), (0.55, 1.22), (0.74, 0.86), (1.04, 0.80), (1.28, 0.48), (1.16, 0.12), (1.0, 0.0), (0.1, -0.04)]
    q = smooth(top, True); low = smooth([(-1.2, 0.08), (-0.6, 0.24), (0.1, 0.15), (0.7, 0.28), (1.2, 0.12), (1.0, 0.0), (0.1, -0.03), (-1.12, 0.03)], True)
    d.shape(q, WHITE, LINE, [(low, tint)])
    d.line(smooth([(-0.72, 0.60), (-0.52, 0.62), (-0.42, 0.74)]), 0.06); d.line(smooth([(0.68, 0.84), (0.5, 0.80), (0.42, 0.68)]), 0.06)
    if face: d.place(x, y, s).face(0.0, 0.46, 1.0, shut=face == "shut")


def flower(d, x, y, h=1.0, color=RED, heart=YELLOW, lean=0.06, s=1.0, n=6, face=False):
    d.place(x, y)
    d.line(smooth([(0, 0), (lean * 0.3, h * 0.5), (lean, h)]), 0.15); d.line(smooth([(0, 0.02), (lean * 0.3, h * 0.5), (lean, h)]), 0.001)
    for side in (-1, 1):
        leaf = smooth([(0, h * 0.16), (side * 0.18, h * 0.16 + 0.20), (side * 0.38, h * 0.16 + 0.22), (side * 0.25, h * 0.16 + 0.03)], True); d.shape(leaf, GREEN, 0.07)
    d.place(x + lean, y + h, s)
    for i in range(n):
        a = i / n * math.tau + 0.3; d.shape(circle(0.25 * math.cos(a), 0.25 * math.sin(a), 0.17, 0.13, turn=math.degrees(a)), color, 0.07)
    d.shape(circle(0, 0, 0.16), heart, 0.07)
    if face: d.face(0, 0.03, 0.42, blush=None)


def tuft(d, x, y, s=1.0):
    d.place(x, y, s); d.line(smooth([(-0.13, 0.20), (-0.05, 0.10), (-0.03, 0)]), 0.06); d.line([(0, 0), (0.01, 0.27)], 0.06); d.line(smooth([(0.15, 0.19), (0.06, 0.10), (0.04, 0)]), 0.06)


def heart(d, x, y, s=0.3, turn=0.0):
    d.place(x, y, s, turn)
    q = smooth([(0, -1), (-0.95, -0.05), (-0.82, 0.62), (-0.32, 0.70), (0, 0.28)]) + smooth([(0, 0.28), (0.32, 0.72), (0.84, 0.62), (0.95, -0.05), (0, -1)])
    d.shape(q, ROSE, 0.08, [(circle(-0.45, 0.3, 0.16, 0.12, turn=40), (255, 196, 206))])


def star(d, x, y, r=0.34, turn=8):
    d.place(x, y, r, turn)
    q = [(math.sin(i * math.pi / 5) * (1 if i % 2 == 0 else 0.5), math.cos(i * math.pi / 5) * (1 if i % 2 == 0 else 0.5)) for i in range(10)]
    d.shape(straight(q, True, 0.1), YELLOW, 0.08)


def rainbow(d, x, y, r=1.45, band=0.155):
    colours = (RED, ORANGE, YELLOW, GREEN, BLUE, VIOLET); d.place(x, y)
    def arc(q): return circle(0, 0, q, a0=0, a1=180)
    for i, c in enumerate(colours): d.fill(arc(r - band * i) + arc(r - band * (i + 1))[::-1], c)
    d.line(arc(r)); d.line(arc(r - band * 6))
    cloud(d, x - r + 0.40, y - 0.16, 0.40); cloud(d, x + r - 0.38, y - 0.12, 0.37, flip=True)


def butterfly(d, x, y, s=1.0, turn=-12):
    d.place(x, y, s, turn)
    for e in (-1, 1):
        d.shape(smooth([(0, 0.02), (e * 0.16, 0.34), (e * 0.48, 0.42), (e * 0.52, 0.12), (e * 0.24, -0.02)], True), VIOLET, 0.08, [(circle(e * 0.34, 0.22, 0.09), (236, 196, 250))])
        d.shape(smooth([(0, -0.02), (e * 0.24, -0.04), (e * 0.40, -0.22), (e * 0.24, -0.38), (e * 0.05, -0.20)], True), ROSE, 0.08)
        d.line(smooth([(0, 0.26), (e * 0.07, 0.42), (e * 0.17, 0.46)]), 0.045)
    d.line([(0, -0.24), (0, 0.24)], 0.12)


def dashes(d, points):
    d.place(); a = smooth(points, step=0.04)
    for i in range(0, len(a) - 3, 8): d.line(a[i:i + 4], 0.06)


def bird(d, x, y, s=1.0, flip=False, color=BLUE):
    d.place(x, y, s, 8 if not flip else -8, flip)
    d.shape([(0.34, 0.06), (0.56, 0.0), (0.34, -0.06)], ORANGE, 0.07)
    d.shape(smooth([(-0.62, 0.14), (-0.3, 0.02), (-0.02, 0.24), (0.26, 0.22), (0.37, 0.0), (0.2, -0.22), (-0.14, -0.24), (-0.42, -0.06), (-0.66, -0.02)], True), color, 0.08, [(smooth([(0.3, -0.08), (0.14, -0.2), (-0.1, -0.2), (0.08, -0.06)], True), CREAM)])
    d.shape(smooth([(-0.16, 0.06), (-0.34, 0.36), (-0.06, 0.34), (0.06, 0.06)], True), (54, 112, 196), 0.065); d.line(circle(0.2, 0.06, 0.012), 0.065)


def mushroom(d, x, y, s=1.0, turn=0):
    d.place(x, y, s, turn)
    d.shape(smooth([(-0.15, 0), (-0.13, 0.25), (-0.17, 0.42), (0.17, 0.42), (0.13, 0.25), (0.15, 0)], True), CREAM, 0.08)
    d.shape(smooth([(-0.42, 0.40), (-0.34, 0.68), (0, 0.84), (0.34, 0.68), (0.42, 0.40), (0, 0.34)], True), RED, 0.08, [(circle(-0.17, 0.58, 0.08), WHITE), (circle(0.12, 0.68, 0.07), WHITE), (circle(0.24, 0.49, 0.06), WHITE)])


def tree(d, x, y, s=1.0):
    d.place(x, y, s)
    d.shape(smooth([(-0.40, 0.0), (-0.24, 0.30), (-0.22, 1.5), (0.24, 1.5), (0.24, 0.30), (0.42, 0.0), (0, 0.04)], True), BROWN, LINE, [(smooth([(0.06, 0.1), (0.08, 1.4), (0.2, 1.4), (0.2, 0.3)], True), BARK)])
    d.line(circle(-0.04, 0.72, 0.05, 0.08), 0.05)
    crown = [(-0.35, 1.25), (-0.98, 1.38), (-1.16, 1.92), (-0.86, 2.34), (-0.74, 2.80), (-0.14, 3.08), (0.48, 2.96), (0.80, 2.54), (1.14, 2.18), (1.10, 1.62), (0.66, 1.26), (0.14, 1.34)]
    low = smooth([(-1.1, 1.75), (-0.6, 1.62), (0.0, 1.78), (0.5, 1.64), (1.1, 1.85), (1.02, 1.55), (0.62, 1.30), (0.14, 1.38), (-0.38, 1.30), (-0.9, 1.42)], True)
    d.shape(smooth(crown, True), GREEN, LINE, [(low, LEAF)])
    for a, b in ((-0.6, 2.35), (0.42, 2.62), (0.62, 1.86), (-0.66, 1.74)):
        d.shape(circle(a, b, 0.14), RED, 0.07); d.line([(a + 0.02, b + 0.14), (a + 0.06, b + 0.24)], 0.05)
    d.face(-0.02, 2.14, 0.95)


def balloon(d, x, y, s=1.0):
    d.place(x, y, s, -6)
    d.line(smooth([(0, -0.66), (0.10, -1.0), (-0.12, -1.35), (0.10, -1.72), (-0.02, -2.05)]), 0.06)
    d.shape([(-0.09, -0.74), (0.09, -0.74), (0, -0.58)], RED, 0.07)
    d.shape(smooth([(0, -0.62), (-0.44, -0.20), (-0.50, 0.24), (-0.24, 0.60), (0.22, 0.60), (0.50, 0.24), (0.44, -0.20)], True), RED, LINE, [(circle(-0.22, 0.28, 0.08, 0.15, turn=-25), (255, 190, 186))])


def wool(d, x, y, r=0.36):
    d.place(x, y); d.line(smooth([(-0.25, -r * 0.8), (-0.42, -r * 0.55), (-0.5, -r * 1.02), (-0.66, -r * 0.9), (-0.72, -r * 0.55)]), 0.07)
    d.shape(circle(0, 0, r), ROSE)
    for a, b in ((-0.20, 30), (0.0, 30), (0.20, 30), (-0.12, -55), (0.12, -55)):
        d.place(x, y, 1, b); q = math.sqrt(max(0.01, (r * 0.86) ** 2 - a * a)); d.line(smooth([(a, -q), (a * 1.5, 0), (a, q)]), 0.045)


def house(d, x, y, s=1.0):
    d.place(x, y, s)
    d.shape([(0.34, 1.30), (0.34, 1.86), (0.60, 1.86), (0.60, 1.20)], ORANGE, 0.085)
    d.shape(straight([(-0.74, 0), (-0.72, 1.05), (0.74, 1.08), (0.72, 0)], True, 0.1), CREAM)
    d.shape(straight([(-1.0, 0.98), (-0.02, 1.84), (1.0, 1.0)], True, 0.1), RED)
    d.shape(smooth([(-0.46, 0.0), (-0.46, 0.5), (-0.28, 0.66), (-0.10, 0.5), (-0.10, 0.0)]), BROWN, 0.08); d.line(circle(-0.19, 0.28, 0.01), 0.055)
    d.shape([(0.18, 0.40), (0.18, 0.80), (0.54, 0.80), (0.54, 0.40)], SKY, 0.08); d.line([(0.36, 0.42), (0.36, 0.78)], 0.05); d.line([(0.2, 0.6), (0.52, 0.6)], 0.05)


def land(d, top, color, low, shade=LEAF):
    """Ground with an outline only along its top. low: how far down the darker strip under the edge goes."""
    a = smooth(top, step=0.05); d.place(); d.fill(a + [(a[-1][0], -0.3), (a[0][0], -0.3)], color); d.fill(a + [(x, y - low) for x, y in a[::-1]], shade, 0.55); d.line(a)


# ---- The pages ---------------------------------------------------------------------------------------------------------

def meadow(p):
    """The left page. The dragon stands on the hill, the unicorn in the dip, Potato on its mound of earth and the kiwi on the low cloud."""
    d = Doodles(p)
    sun(d, 1.85, 8.65); star(d, 8.85, 8.35, 0.32, 12); star(d, 5.35, 7.35, 0.24, -10)
    cloud(d, 4.35, 8.85, 0.80, flip=True); cloud(d, 7.25, 8.95, 0.66)
    rainbow(d, 4.20, 4.55, 1.22, 0.13); cloud(d, 7.15, 4.72, 1.02, "open")
    butterfly(d, 3.25, 7.05, 0.95); dashes(d, [(2.82, 6.75), (2.3, 6.65), (2.2, 7.05), (2.55, 7.1), (2.45, 6.5), (2.0, 6.25)])
    land(d, [(-0.2, 3.1), (0.6, 3.44), (1.5, 3.54), (2.2, 3.20), (2.55, 2.2), (2.9, 1.15), (3.5, 0.92), (4.6, 0.92), (5.9, 1.02), (9.8, 1.3)], LIME, 0.34)
    land(d, [(5.05, -0.2), (5.2, 1.3), (5.5, 2.20), (6.2, 2.44), (6.9, 2.40), (7.5, 2.1), (7.85, 1.2), (8.1, -0.2)], BROWN, 0.22, GREEN)
    for x, y in ((5.85, 1.45), (6.7, 1.75), (6.35, 0.85), (7.25, 1.2), (5.6, 0.75)): d.place(x, y).shape(circle(0, 0, 0.13, 0.09, turn=x * 40), BARK, 0.055)
    flower(d, 0.50, 2.0, 0.95, ROSE, YELLOW, -0.05, 1.0); flower(d, 1.55, 1.35, 1.1, ORANGE, BROWN, 0.07, 1.15, 7); flower(d, 2.25, 0.45, 0.80, VIOLET, YELLOW, 0.05, 0.9); mushroom(d, 0.75, 0.60, 0.95, 5)
    for x, y, s in ((1.0, 3.0, 0.9), (3.2, 0.45, 1), (4.5, 0.42, 1), (1.45, 0.55, 0.9), (8.4, 1.2, 1)): tuft(d, x, y, s)
    heart(d, 8.05, 3.55, 0.27, 14); heart(d, 8.55, 4.10, 0.18, -12)
    d.press()


def playground(p):
    """The right page. Its left half stays empty for the wizard; the cat plays between the wool and the tree."""
    d = Doodles(p)
    cloud(d, 1.75, 8.55, 0.95, "shut"); cloud(d, 8.0, 7.15, 0.78, flip=True); star(d, 7.0, 8.75, 0.34, 10); star(d, 6.55, 4.55, 0.22, -12); star(d, 0.75, 6.75, 0.24, 14)
    balloon(d, 5.05, 6.55, 1.05); bird(d, 3.75, 7.75, 0.85, True); bird(d, 6.35, 7.35, 0.62, True, GOLD)
    land(d, [(3.95, -0.2), (4.15, 0.75), (4.7, 1.14), (5.7, 1.24), (6.8, 1.20), (7.9, 1.30), (9.9, 1.12)], LIME, 0.32)
    tree(d, 8.25, 1.25, 1.0); flower(d, 4.38, 1.02, 0.75, RED, YELLOW, -0.07, 0.95)
    for x, y, s in ((5.2, 0.5, 1), (6.3, 0.65, 0.9), (7.4, 0.55, 1)): tuft(d, x, y, s)
    wool(d, 7.28, 1.60, 0.33)
    d.press()
