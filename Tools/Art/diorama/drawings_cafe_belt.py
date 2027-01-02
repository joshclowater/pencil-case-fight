"""Draws the prints of the dish-return belt of level 3 for cafe_belt.py, with Pillow. Run: python3 drawings_cafe_belt.py

belt_notice.jpg   the laminated notice beside the belt       belt_plate.jpg    the maker's plate of the conveyor
belt_gauge.jpg    the thermometer of the dishwasher          belt_sign.jpg     the steel sign over the hatch
belt_spray.jpg    the label around the spray bottle          belt_snack.jpg    the label on the film of the snack tray
belt_fingers.jpg  the sticker that warns of the belt
All names are invented.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "drawings/cafe"
FONTS = "/System/Library/Fonts/Supplemental/"
ROUND, BLACK, NARROW, DIN, BOLD = (FONTS + f for f in ("Arial Rounded Bold.ttf", "Arial Black.ttf", "Arial Narrow Bold.ttf", "DIN Alternate Bold.ttf", "Arial Bold.ttf"))
PASTELS = {"mint": (169, 211, 189), "peach": (238, 187, 166), "blue": (169, 196, 222), "pink": (236, 181, 189), "cream": (239, 227, 196)}


class Sheet:
    """A drawing measured in centimetres from its upper left corner."""

    def __init__(self, w, h, color, k=120):
        self.k, self.w, self.h = k, w, h
        self.im = Image.new("RGB", (round(w * k), round(h * k)), color)
        self.d = ImageDraw.Draw(self.im)

    def box(self, x0, y0, x1, y1, fill=None, r=0.0, line=None, thick=0.0):
        self.d.rounded_rectangle([q * self.k for q in (x0, y0, x1, y1)], r * self.k, fill=fill, outline=line, width=max(1, round(thick * self.k)) if line else 0)

    def oval(self, x, y, rx, ry, fill):
        self.d.ellipse([q * self.k for q in (x - rx, y - ry, x + rx, y + ry)], fill=fill)

    def poly(self, points, fill):
        self.d.polygon([(x * self.k, y * self.k) for x, y in points], fill=fill)

    def line(self, points, fill, thick):
        self.d.line([(x * self.k, y * self.k) for x, y in points], fill=fill, width=max(1, round(thick * self.k)), joint="curve")

    def words(self, text, x, y, high, color, font=ROUND, widest=None, anchor="mm", rim=None, thick=0.0):
        """high: of the capital letters. widest: shrinks the line until it is no wider than this."""
        size = high * self.k * 1.39
        while True:
            f = ImageFont.truetype(font, max(6, int(size)))
            if not widest or self.d.textlength(text, font=f) <= widest * self.k:
                break
            size *= 0.97
        self.d.text((x * self.k, y * self.k), text, font=f, fill=color, anchor=anchor, stroke_width=round(thick * self.k), stroke_fill=rim)

    def save(self, name, grain=3.0, seed=1):
        """A little uneven, as print is."""
        a = np.asarray(self.im.filter(ImageFilter.GaussianBlur(0.6)), np.float32)
        r = np.random.default_rng(seed)
        big = Image.fromarray(r.uniform(0, 255, (a.shape[0] // 60 + 2, a.shape[1] // 60 + 2)).astype(np.uint8)).resize((a.shape[1], a.shape[0]), Image.BICUBIC)
        a = a + r.normal(0, grain, a.shape[:2])[..., None] + (np.asarray(big, np.float32)[..., None] / 255 - 0.5) * grain * 2
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / (name + ".jpg"), quality=93)
        print(name, self.im.size)


def tray(s, x, y, w, h, color):
    """A lunch tray from above, with its five compartments."""
    dark = tuple(int(c * 0.80) for c in color)
    s.box(x, y, x + w, y + h, color, 0.35, tuple(int(c * 0.55) for c in color), 0.07)
    for a, b, c, d in ((0.06, 0.08, 0.32, 0.42), (0.37, 0.08, 0.63, 0.42), (0.68, 0.08, 0.94, 0.42), (0.06, 0.52, 0.55, 0.92), (0.61, 0.52, 0.94, 0.92)):
        s.box(x + a * w, y + b * h, x + c * w, y + d * h, dark, 0.2)


def notice():
    """A4 would be too big for the pier: 13 x 17 cm, in a plastic pouch."""
    s = Sheet(13, 17, (250, 246, 234))
    red, ink = (200, 50, 47), (58, 48, 44)
    s.box(0.45, 0.45, 12.55, 16.55, None, 0.5, red, 0.16)
    s.words("TRAYS", 6.5, 2.35, 1.9, red, ROUND, 10.8)
    s.words("HERE,", 6.5, 4.85, 1.5, ink, ROUND, 9.5)
    s.words("PLEASE!", 6.5, 7.25, 1.5, ink, ROUND, 10.8)
    tray(s, 2.2, 9.0, 6.2, 4.3, PASTELS["mint"])
    s.poly([(8.9, 10.4), (10.2, 10.4), (10.2, 9.5), (12.0, 11.15), (10.2, 12.8), (10.2, 11.9), (8.9, 11.9)], red)
    s.words("Cutlery in the tub. Paper in the bin.", 6.5, 14.35, 0.46, ink, BOLD, 10.8)
    s.words("Thank you! The Kitchen", 6.5, 15.35, 0.46, red, BOLD, 10.8)
    s.save("belt_notice")


def plate():
    s = Sheet(8, 2.0, (196, 192, 182), 260)
    ink = (44, 42, 40)
    s.box(0.12, 0.12, 7.88, 1.88, None, 0.12, ink, 0.03)
    s.words("ROLLWELL", 2.05, 0.68, 0.50, ink, BLACK, 3.3)
    s.words("DISH RETURN CONVEYORS", 2.05, 1.38, 0.19, ink, DIN, 3.3)
    s.line([(4.0, 0.3), (4.0, 1.7)], ink, 0.02)
    for i, t in enumerate(("MODEL DR-40", "SERIAL 03827", "SPEED 6 M/MIN")):
        s.words(t, 4.25, 0.50 + i * 0.5, 0.23, ink, DIN, 3.2, "lm")
    s.save("belt_plate", 2.5)


def gauge():
    s = Sheet(5, 5, (244, 241, 230), 200)
    ink, red = (40, 38, 38), (196, 44, 40)
    spot = lambda t, r: (2.5 + math.cos(t) * r, 2.5 + math.sin(t) * r)
    turn = lambda v: math.radians(135 + 270 * v / 100)
    for v in np.linspace(80, 100, 30):  # Hot enough.
        s.line([spot(turn(v), 1.98), spot(turn(v) + 0.05, 1.98)], red, 0.22)
    for v in range(0, 101, 2):
        s.line([spot(turn(v), 2.12), spot(turn(v), 1.72 if v % 20 == 0 else 1.9)], ink, 0.045 if v % 20 == 0 else 0.022)
        if v % 20 == 0:
            s.words(str(v), *spot(turn(v), 1.36), 0.27, ink, DIN)
    s.words("°C", 2.5, 3.35, 0.30, ink, DIN)
    s.words("WASH", 2.5, 3.95, 0.24, ink, DIN)
    t = turn(66)
    s.poly([spot(t, 1.75), spot(t + 1.57, 0.10), spot(t + math.pi, 0.5), spot(t - 1.57, 0.10)], red)
    s.oval(2.5, 2.5, 0.22, 0.22, ink)
    s.save("belt_gauge", 2)


def sign():
    s = Sheet(24, 3.2, (28, 78, 112), 110)
    white = (240, 238, 230)
    s.box(0.18, 0.18, 23.82, 3.02, None, 0.2, white, 0.08)
    s.words("DISH RETURN", 12, 1.62, 1.35, white, DIN, 15)
    for x in (2.6, 21.4):
        s.poly([(x - 1.0, 1.2), (x + 1.0, 1.2), (x, 2.4)], white)
    s.save("belt_sign")


def spray():
    """The label runs around the front half of the bottle."""
    s = Sheet(12, 9, (250, 250, 246), 110)
    blue, green = (32, 104, 168), (84, 168, 92)
    s.box(0, 0, 12, 2.9, blue)
    s.words("SPARKLE-UP", 6, 1.5, 1.05, (255, 255, 255), ROUND, 8.0)
    s.words("SURFACE CLEANER", 6, 3.75, 0.55, blue, BOLD, 7.4)
    for x, y, r in ((3.6, 5.7, 0.75), (8.3, 5.5, 0.95), (6.9, 6.5, 0.42), (4.9, 6.4, 0.5)):
        s.oval(x, y, r, r, (170, 212, 236))
        s.oval(x, y, r * 0.86, r * 0.86, (212, 234, 246))
        s.oval(x - r * 0.35, y - r * 0.35, r * 0.2, r * 0.2, (255, 255, 255))
    p = [(6 + math.cos(a) * (1.15 if i % 2 == 0 else 0.32), 5.5 + math.sin(a) * (1.15 if i % 2 == 0 else 0.32)) for i, a in enumerate(np.linspace(-math.pi / 2, 1.5 * math.pi, 8, endpoint=False))]
    s.poly(p, (246, 200, 62))
    s.box(0, 7.5, 12, 9, green)
    s.words("LEMON FRESH   750 ML", 6, 8.25, 0.48, (255, 255, 255), BOLD, 7.4)
    s.save("belt_spray")


def snack():
    s = Sheet(5.4, 3.6, (240, 178, 50), 220)
    red, cream = (190, 44, 40), (255, 246, 224)
    s.oval(2.7, 1.8, 2.45, 1.55, red)
    s.oval(2.7, 1.8, 2.28, 1.40, cream)
    s.words("NIBBLE", 2.7, 1.25, 0.62, red, ROUND, 3.5)
    s.words("BOX", 2.7, 2.08, 0.55, red, ROUND, 2.4)
    s.words("CHEESE & CRACKERS", 2.7, 2.72, 0.17, (70, 44, 34), BOLD, 2.4)
    s.save("belt_snack", 2)


def fingers():
    """Yellow and black, as on every machine: the outline of a hand between two rollers."""
    s = Sheet(6, 3, (244, 196, 40), 200)
    ink = (34, 32, 30)
    s.box(0.1, 0.1, 5.9, 2.9, None, 0.15, ink, 0.07)
    s.poly([(0.35, 2.55), (1.45, 0.45), (2.55, 2.55)], ink)
    s.poly([(0.62, 2.40), (1.45, 0.82), (2.28, 2.40)], (244, 196, 40))
    s.box(1.34, 1.25, 1.56, 1.90, ink, 0.1)
    s.oval(1.45, 2.14, 0.12, 0.12, ink)
    s.words("KEEP FINGERS", 4.2, 1.10, 0.36, ink, NARROW, 2.9)
    s.words("CLEAR", 4.2, 1.95, 0.56, ink, NARROW, 2.9)
    s.save("belt_fingers", 2)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (notice, plate, gauge, sign, spray, snack, fingers):
        f()
