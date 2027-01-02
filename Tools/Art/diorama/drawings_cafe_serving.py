"""Draws what is written on the serving line of level 3 for cafe_serving.py, with Pillow. Run: python3 drawings_cafe_serving.py

serving_labels.jpg    the little cards under the glass, one for each pan, from top to bottom
serving_dish.jpg      the card with the dish of the day, 10.5 x 14.8 cm
serving_tape.jpg      masking tape on the soup pot, written on with a marker
serving_honey.jpg     the same on the bottle of honey
serving_ticket.jpg    a lunch ticket, 9.5 x 5.5 cm, and serving_ticket2.jpg another
serving_return.jpg    the sign on the tray slide
serving_wash.jpg      the sign on the tiles of the kitchen
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "drawings/cafe"
FONTS = "/System/Library/Fonts/Supplemental/"
ROUND, PLAIN, NARROW, SLAB = FONTS + "Arial Rounded Bold.ttf", FONTS + "DIN Alternate Bold.ttf", FONTS + "DIN Condensed Bold.ttf", FONTS + "Rockwell.ttc"
HAND = FONTS + "Bradley Hand Bold.ttf"
RED, CREAM, BROWN, GREEN = (188, 52, 42), (248, 241, 224), (74, 52, 38), (78, 122, 62)
DISHES = (("Macaroni & Cheese", "contains milk, wheat"), ("Green Peas", "with butter"), ("Glazed Carrots", "with honey"), ("Mashed Potatoes", "contains milk"), ("Meatballs", "in tomato sauce"), ("Sweet Corn", "with butter"))


def font(path, size):
    return ImageFont.truetype(path, int(size))


def words(d, text, x, y, path, size, color, wide=None, anchor="mm", **k):
    """Writes text, smaller if it would be wider than it may be."""
    f = font(path, size)
    while wide and d.textlength(text, font=f) > wide:
        size *= 0.97
        f = font(path, size)
    d.text((x, y), text, font=f, fill=color, anchor=anchor, **k)


def aged(im, seed=1, much=5.0, soft=0.7):
    """Print is never quite even: fine grain, and paper that is a little darker here and there."""
    rng = np.random.default_rng(seed)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(soft)), np.float32)
    h, w = a.shape[:2]
    cloud = Image.fromarray((rng.random((6, 9)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a = a * (0.95 + 0.05 * np.asarray(cloud, np.float32)[..., None] / 255) + rng.normal(0, much, (h, w, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def labels():
    w, h = 1000, 300
    im = Image.new("RGB", (w, h * len(DISHES)), CREAM)
    d = ImageDraw.Draw(im)
    for i, (name, more) in enumerate(DISHES):
        y = i * h
        d.rectangle((0, y, w, y + 34), fill=RED)
        d.rectangle((0, y + h - 18, w, y + h), fill=RED)
        words(d, name, w / 2, y + 126, ROUND, 124, BROWN, w - 70)
        words(d, more, w / 2, y + 226, PLAIN, 62, (128, 96, 70), w - 120)
    aged(im, 2).save(OUT / "serving_labels.jpg", quality=92)


def macaroni(d, x, y, r, turn, color, rim):
    """One bent noodle: an arc as thick as a finger."""
    for k, c in ((1.0, rim), (0.72, color)):
        p = [(x + math.cos(t) * r, y + math.sin(t) * r) for t in np.linspace(turn, turn + 2.5, 18)]
        for q in p:
            s = r * 0.42 * k
            d.ellipse((q[0] - s, q[1] - s, q[0] + s, q[1] + s), fill=c)


def dish():
    w, h = 1050, 1480
    im = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(im)
    n, s = 14, w / 14  # A checkered edge, like the paper of the trays.
    for j in range(2):
        for i in range(n):
            if (i + j) % 2:
                for y in (j * s, h - (2 - j) * s):
                    d.rectangle((i * s, y, (i + 1) * s, y + s), fill=RED)
    words(d, "DISH", w / 2, 300, SLAB, 250, RED, w - 150)
    words(d, "OF THE DAY", w / 2, 462, SLAB, 130, RED, w - 190)
    d.line((150, 560, w - 150, 560), fill=BROWN, width=7)
    rng = random.Random(4)
    for k in range(34):  # A bowl full of noodles.
        a = rng.uniform(-1, 1)
        macaroni(d, w / 2 + a * 265, 800 - math.sqrt(1 - a * a) * 125 * rng.random(), 44, rng.uniform(0, 6.3), (246, 190, 62), (196, 124, 32))
    d.pieslice((w / 2 - 350, 800 - 265, w / 2 + 350, 800 + 265), 0, 180, fill=(84, 128, 150), outline=(48, 80, 98), width=9)
    d.rounded_rectangle((w / 2 - 378, 776, w / 2 + 378, 828), 24, fill=(104, 150, 172), outline=(48, 80, 98), width=9)
    d.rounded_rectangle((w / 2 - 120, 1052, w / 2 + 120, 1084), 10, fill=(62, 98, 118))
    for x in (-150, 0, 150):
        p = [(w / 2 + x + math.sin(t * 2.4) * 20, 640 - t * 24) for t in np.linspace(0, 2.6, 30)]
        d.line(p, fill=(170, 150, 128), width=10, joint="curve")
    words(d, "Macaroni & Cheese", w / 2, 1165, ROUND, 112, BROWN, w - 120)
    words(d, "ask for extra peas!", w / 2, 1268, HAND, 88, GREEN, w - 200)
    aged(im, 3).save(OUT / "serving_dish.jpg", quality=92)


def tape(name="tape", big="TOMATO SOUP", small="Wednesday", w=1400):
    h = 320
    im = Image.new("RGB", (w, h), (226, 205, 158))
    d = ImageDraw.Draw(im)
    rng = random.Random(7)
    for _ in range(420):  # Crepe paper: fine folds across the tape.
        x, t = rng.uniform(0, w), rng.randrange(-9, 10)
        d.line((x, 0, x + rng.uniform(-12, 12), h), fill=(226 + t, 205 + t, 158 + t), width=rng.choice((2, 3, 5)))
    words(d, big, w / 2, h * 0.42 if small else h * 0.5, HAND, 190, (38, 36, 46), w - 120, stroke_width=4, stroke_fill=(38, 36, 46))
    words(d, small, w * 0.70, h * 0.82, HAND, 84, (38, 36, 46), stroke_width=2, stroke_fill=(38, 36, 46))
    aged(im, 5, 4).save(OUT / ("serving_%s.jpg" % name), quality=92)


def tray_return():
    w, h = 1500, 600
    im = Image.new("RGB", (w, h), (236, 228, 206))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((24, 24, w - 24, h - 24), 60, outline=RED, width=18)
    words(d, "TRAY RETURN", w / 2, 205, ROUND, 190, RED, w - 170)
    words(d, "please empty your tray first", 560, 425, PLAIN, 76, BROWN, 820)
    d.polygon([(1030, 395), (1230, 395), (1230, 335), (1370, 430), (1230, 525), (1230, 465), (1030, 465)], fill=RED)
    aged(im, 6).save(OUT / "serving_return.jpg", quality=92)


def wash():
    w, h = 1500, 1000
    im = Image.new("RGB", (w, h), (243, 240, 230))
    d = ImageDraw.Draw(im)
    teal = (46, 112, 122)
    d.rectangle((0, 0, w, 250), fill=teal)
    words(d, "WASH YOUR HANDS", w / 2, 128, ROUND, 190, (246, 244, 236), w - 140)
    for i, line in enumerate(("Warm water and soap", "Count to twenty", "Dry with a clean towel")):
        y = 400 + i * 190
        d.ellipse((120, y - 62, 244, y + 62), fill=teal)
        words(d, str(i + 1), 182, y, ROUND, 92, (246, 244, 236))
        words(d, line, 310, y, ROUND, 100, BROWN, w - 400, "lm")
    aged(im, 8).save(OUT / "serving_wash.jpg", quality=92)


def ticket(name="ticket", number="No. 0417"):
    w, h = 1425, 825
    paper, blue = (233, 222, 190), (44, 78, 120)
    im = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, w - 40, h - 40), 46, outline=blue, width=10)
    d.rounded_rectangle((62, 62, w - 62, h - 62), 32, outline=blue, width=4)
    words(d, "LUNCH TICKET", w / 2, 215, SLAB, 170, blue, w - 240)
    d.line((170, 325, w - 170, 325), fill=blue, width=5)
    words(d, "good for one hot meal", w / 2, 415, PLAIN, 92, blue)
    words(d, number, w / 2, 590, NARROW, 190, RED)
    for x in np.arange(18, w, 46):  # Torn off along a line of holes.
        for y in (0, h):
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(120, 110, 90))
    aged(im, 11).save(OUT / ("serving_%s.jpg" % name), quality=92)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for draw in (labels, dish, tape, tray_return, wash, ticket):
        draw()
        print("DRAWN", draw.__name__)
    ticket("ticket2", "No. 0392")
    tape("honey", "HONEY", "", 870)
