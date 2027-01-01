"""Draws the milk carton of level 2 for hall_fountain.py, with Pillow. Run: python3 drawings_hall_fountain.py

fountain_milk.jpg is the whole carton as it was printed, before it was folded: four sides of 7 cm next to each other, and from
the bottom up 6.2 cm of body, 4.1 cm of roof and 1.1 cm of the seam that holds it shut. The cow is on the second side.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from drawings_books import noise

OUT = Path(__file__).resolve().parent / "drawings/hall"
K = 130  # Pixels for one centimetre while drawing; half of them are kept.
WIDE, BODY, ROOF, SEAM = 7.0, 6.2, 4.1, 1.1
HIGH = BODY + ROOF + SEAM
BLUE, DEEP, PALE, WHITE, RED = (37, 104, 176), (22, 58, 118), (150, 196, 226), (246, 245, 239), (204, 52, 46)
ROUND, PLAIN = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf"


class Side:
    """One side of the carton. Everything is in centimetres, from its lower left corner."""

    def __init__(self, draw, number):
        self.d, self.x = draw, number * WIDE

    def at(self, x, y):
        return (self.x + x) * K, (HIGH - y) * K

    def oval(self, x, y, rx, ry, color, turn=0.0):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        self.d.polygon([self.at(x + math.cos(t) * rx * c - math.sin(t) * ry * s, y + math.cos(t) * rx * s + math.sin(t) * ry * c) for t in np.linspace(0, math.tau, 90)], fill=color)

    def bar(self, x0, y0, x1, y1, color):
        (a, b), (c, d) = self.at(x0, y1), self.at(x1, y0)
        self.d.rectangle((a, b, c, d), fill=color)

    def shape(self, points, color):
        self.d.polygon([self.at(*p) for p in points], fill=color)

    def words(self, text, x, y, high, color, font=ROUND, rim=None, thick=0.0, anchor="mm"):
        self.d.text(self.at(x, y), text, font=ImageFont.truetype(font, int(high * K * 1.38)), fill=color, anchor=anchor, stroke_width=int(thick * K), stroke_fill=rim)


def cow(s, x, y, k):
    """Her head from the front, chewing a flower. k: how big."""
    o = lambda dx, dy, rx, ry, c, t=0: s.oval(x + dx * k, y + dy * k, rx * k, ry * k, c, t)
    dark, skin = (38, 34, 38), (238, 170, 164)
    for m in (-1, 1):
        o(m * 0.50, 0.98, 0.13, 0.30, (222, 200, 160), -m * 24)
        o(m * 1.05, 0.52, 0.46, 0.24, dark, m * 14)
        o(m * 1.05, 0.50, 0.30, 0.13, skin, m * 14)
    o(0, 0.05, 0.86, 1.05, dark)
    o(0, 0.05, 0.81, 1.00, WHITE)
    o(-0.44, 0.38, 0.36, 0.50, dark, 14)
    o(0.52, 0.72, 0.24, 0.26, dark, -30)
    o(0, -0.62, 0.84, 0.56, dark)
    o(0, -0.62, 0.79, 0.51, skin)
    for m in (-1, 1):
        o(m * 0.34, 0.26, 0.15, 0.19, WHITE)
        o(m * 0.33, 0.24, 0.10, 0.14, dark)
        o(m * 0.30, 0.30, 0.035, 0.045, WHITE)
        o(m * 0.30, -0.50, 0.10, 0.13, (150, 82, 84), m * 12)
    s.d.arc((*s.at(x - 0.36 * k, y - 0.56 * k), *s.at(x + 0.36 * k, y - 0.98 * k)), 20, 160, fill=(150, 82, 84), width=int(0.06 * k * K))


def waves(s, y, high, color, phase=0.0):
    """Everything above a wavy line, up to the top of the body."""
    xs = np.linspace(0, WIDE, 120)
    s.shape([(x, y + high * math.sin(x / WIDE * math.tau * 2 + phase)) for x in xs] + [(WIDE, BODY + ROOF), (0, BODY + ROOF)], color)


def carton():
    im = Image.new("RGB", (int(4 * WIDE * K), int(HIGH * K)), WHITE)
    d = ImageDraw.Draw(im)
    for n in range(4):
        s = Side(d, n)
        for lift, color in ((0.0, PALE), (0.28, BLUE)):  # A splash of milk runs around the foot of all four sides.
            waves(s, 1.55 + lift, 0.26, color)
        s.bar(0, BODY + ROOF, WIDE, HIGH, WHITE)
        if n % 2:  # The sides with the cow.
            s.words("MILK", 3.5, 5.05, 1.55, WHITE, rim=DEEP, thick=0.13)
            s.oval(3.5, 2.25, 1.95, 1.85, DEEP)
            s.oval(3.5, 2.25, 1.85, 1.75, (222, 236, 240))
            cow(s, 3.5, 2.30, 1.25)
            s.words("1/2 PINT", 1.2, 0.55, 0.34, DEEP)
            s.words("236 mL", 5.85, 0.55, 0.34, DEEP)
            s.words("LOW FAT", 3.5, BODY + 2.35, 0.78, WHITE)
            s.words("2%", 3.5, BODY + 1.15, 0.95, RED, rim=WHITE, thick=0.07)
            s.words("KEEP COLD", 3.5, BODY + ROOF + 0.55, 0.36, BLUE)
        else:  # Small print, for whoever is bored at lunch.
            s.bar(1.05, 2.05, 5.95, 5.85, DEEP); s.bar(1.11, 2.11, 5.89, 5.79, WHITE)
            s.words("Nutrition Facts", 3.5, 5.42, 0.46, (30, 30, 36), PLAIN)
            s.bar(1.25, 5.02, 5.75, 5.09, (30, 30, 36))
            for i, (a, b) in enumerate((("Serving size", "1 carton"), ("Calories", "120"), ("Total Fat 5g", "6%"), ("Sodium 115mg", "5%"), ("Sugars 12g", ""), ("Protein 8g", "16%"), ("Calcium", "25%"))):
                y = 4.76 - i * 0.38
                s.words(a, 1.28, y, 0.24, (30, 30, 36), PLAIN, anchor="lm"); s.words(b, 5.72, y, 0.24, (30, 30, 36), PLAIN, anchor="rm")
                s.bar(1.25, y - 0.20, 5.75, y - 0.185, (90, 90, 96))
            rng, x = np.random.default_rng(3), 1.5
            while x < 4.3:
                w = rng.choice((0.03, 0.06, 0.09))
                s.bar(x, 0.35, x + w, 1.15, (30, 30, 36))
                x += w + rng.choice((0.03, 0.06, 0.08))
            s.words("JAN 14", 5.5, 0.75, 0.30, (60, 56, 66), PLAIN)
    a = np.asarray(im.resize((im.width // 2, im.height // 2), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6)), np.float32)
    h, w = a.shape[:2]
    # Thin ink on board that was carried around: a little cloudy, with pale specks and folds rubbed white.
    a *= (0.95 + 0.08 * noise(w, h, 60, 2) + 0.03 * noise(w, h, 3, 3))[..., None]
    rub = np.clip((noise(w, h, 5, 5) * 0.5 + noise(w, h, 22, 6) * 0.5 - 0.80) * 7, 0, 1) * 0.5
    edge = np.abs((np.arange(w) / (K / 2) + WIDE / 2) % WIDE - WIDE / 2)
    rub = np.maximum(rub, np.clip(1 - edge / 0.07, 0, 1)[None] * np.clip(noise(w, h, 9, 8) * 1.6 - 0.25, 0, 1))
    a += (np.float32(WHITE) - a) * rub[..., None]
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / "fountain_milk.jpg", quality=92)


if __name__ == "__main__":
    carton()
