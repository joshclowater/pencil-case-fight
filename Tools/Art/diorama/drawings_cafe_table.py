"""Draws the small prints of the cafeteria table in level 3 for cafe_table.py, with Pillow. Run: python3 drawings_cafe_table.py

Everything is written in the size it really has, K pixels for one centimetre. The brands are made up.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from drawings_books import noise

OUT = Path(__file__).resolve().parent / "drawings/cafe"
K = 160
FONTS = "/System/Library/Fonts/Supplemental/"
ROUND, NARROW, HAND = FONTS + "Arial Rounded Bold.ttf", FONTS + "Arial Narrow Bold.ttf", FONTS + "Bradley Hand Bold.ttf"
RED, BLUE, INK, CREAM = (190, 32, 28), (36, 84, 150), (38, 36, 44), (244, 240, 228)


def words(im, text, x, y, high, color, font=ROUND, turn=0.0, anchor="mm", stroke=0.0):
    """high: how tall a capital is, in centimetres. x and y from the upper left corner."""
    f = ImageFont.truetype(font, int(high * K * 1.38))
    n = int(f.getlength(text) + 2 * high * K)
    layer = Image.new("L", (n, n), 0)
    ImageDraw.Draw(layer).text((n / 2, n / 2), text, font=f, fill=255, anchor=anchor, stroke_width=int(stroke * K))
    layer = layer.rotate(turn, Image.BICUBIC)
    im.paste(color, (int(x * K - n / 2), int(y * K - n / 2)), layer)


def finish(im, name, wear=0.5, seed=1, paper=CREAM):
    """Ink that was rubbed a little, and no colour that is quite even."""
    im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.5))
    a = np.asarray(im, np.float32)
    h, w = a.shape[:2]
    rub = np.clip((noise(w, h, 4, seed) * 0.5 + noise(w, h, 18, seed + 1) * 0.5 - 0.74) * 7, 0, 1) * wear
    a = a + (np.float32(paper) - a) * rub[..., None]
    a *= (0.95 + 0.08 * noise(w, h, 50, seed + 2) + 0.02 * noise(w, h, 2, seed + 3))[..., None]
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / (name + ".jpg"), quality=92)


def page(w, h, color):
    im = Image.new("RGB", (int(w * K), int(h * K)), color)
    return im, ImageDraw.Draw(im)


def sachets():
    """Ketchup and salt in little bags of 7.5 x 3.8 and 4.6 x 2.6 cm."""
    im, d = page(7.5, 3.8, CREAM)
    d.rectangle((0.75 * K, 0, 6.75 * K, 3.8 * K), fill=RED)
    d.ellipse((1.35 * K, 0.55 * K, 6.15 * K, 3.25 * K), fill=CREAM)
    words(im, "TILLY'S", 3.75, 1.12, 0.36, BLUE)
    words(im, "KETCHUP", 3.75, 1.92, 0.62, RED)
    words(im, "NET WT 9 g", 3.75, 2.66, 0.20, INK, NARROW)
    words(im, "TEAR HERE", 0.37, 1.9, 0.17, RED, NARROW, 90)
    words(im, "TEAR HERE", 7.13, 1.9, 0.17, RED, NARROW, 90)
    finish(im, "table_ketchup", 0.35, 4)
    im, d = page(4.6, 2.6, CREAM)
    d.rectangle((0.5 * K, 0.35 * K, 4.1 * K, 0.50 * K), fill=BLUE)
    d.rectangle((0.5 * K, 2.10 * K, 4.1 * K, 2.25 * K), fill=BLUE)
    words(im, "SALT", 2.3, 1.18, 0.66, BLUE)
    words(im, "ONE PINCH", 2.3, 1.84, 0.17, BLUE, NARROW)
    finish(im, "table_salt", 0.35, 9)


def tapes():
    """Strips of masking tape on which the kitchen writes what is in a bottle and since when. 7 x 2.4 cm."""
    for name, seed in (("KETCHUP", 3), ("MUSTARD", 7)):
        im, _ = page(7.0, 2.4, (226, 208, 160))
        words(im, name, 3.5, 0.92, 0.72, INK, HAND, 2.0 if seed == 3 else -1.5, stroke=0.022)
        words(im, "opened Oct 4", 3.5, 1.88, 0.34, INK, HAND, 1.0, stroke=0.010)
        finish(im, "table_tape_" + name.lower(), 0.15, seed, (226, 208, 160))


def dispenser():
    """A sticker on the napkin box, 7 x 2.6 cm."""
    im, d = page(7.0, 2.6, BLUE)
    d.rounded_rectangle((0.14 * K, 0.14 * K, 6.86 * K, 2.46 * K), int(0.25 * K), outline=CREAM, width=int(0.07 * K))
    words(im, "ONE AT A TIME", 3.5, 0.95, 0.52, CREAM)
    words(im, "trees say thanks", 3.5, 1.80, 0.34, CREAM, HAND, stroke=0.008)
    finish(im, "table_dispenser", 0.5, 12)


def lunch_bag():
    """What somebody wrote on a paper bag with a thick felt pen, black on white: 11 x 7 cm. The bag takes it as a mask."""
    im, d = page(11, 7, (255, 255, 255))
    words(im, "Maya", 5.3, 2.7, 2.3, (20, 20, 24), HAND, 4, stroke=0.10)
    words(im, "room 12", 5.6, 5.5, 0.9, (20, 20, 24), HAND, 2, stroke=0.05)
    # A heart that was drawn in two strokes.
    t = np.linspace(0, math.tau, 80)
    heart = [((9.5 + 0.045 * 16 * math.sin(a) ** 3) * K, (4.7 - 0.045 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) * K) for a in t]
    d.line(heart, fill=(20, 20, 24), width=int(0.16 * K), joint="curve")
    finish(im, "table_bag", 0.0, 15, (255, 255, 255))


if __name__ == "__main__":
    sachets(); tapes(); dispenser(); lunch_bag()
