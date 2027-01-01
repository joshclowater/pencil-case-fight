"""Draws what is printed and written on the paper things of the coat hooks in level 2, for hall_hooks.py, with Pillow. Run: python3 drawings_hall_hooks.py

hooks_card_a, b, e, m, s, t    the fronts of flash cards, 9.5 x 7.5 cm
hooks_book1, 2                 the covers of composition books, 24.5 x 19 cm, lying with their spine at the bottom. They read from the side.
hooks_signout                  the sheet on the clipboard, 21.6 x 27.9 cm, on which everybody who leaves the room signs
hooks_pass                     a filled in hall pass slip, 12 x 9 cm
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "drawings/hall"
FONTS = Path("/System/Library/Fonts/Supplemental")
HAND, ROUND, PLAIN = "Bradley Hand Bold.ttf", "Arial Rounded Bold.ttf", "Arial.ttf"
CARD = 80  # Pixels for a centimetre of a flash card; it is drawn twice as big and then made smaller.


def noise(w, h, cell, seed):
    """Smooth noise from 0 to 1 with spots of about cell pixels."""
    r = np.random.default_rng(seed)
    small = Image.fromarray((r.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), np.float32) / 255


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), int(size))


def write(d, x, y, words, name, size, ink, anchor="mm", fat=0):
    d.text((x, y), words, font=font(name, size), fill=ink, anchor=anchor, stroke_width=fat, stroke_fill=ink)


# ---- flash cards -------------------------------------------------------------------------------------------------------

def blob(im, points, color, line="#2e2826", wide=9, glow=(0.35, 0.3), dark=0.28, seed=1):
    """A filled shape the way children's cards are printed: a flat colour that is lighter towards the sun, with a dark line around it."""
    w, h = im.size
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    x0, y0, x1, y1 = mask.getbbox()
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    far = np.hypot((x - x0) / (x1 - x0) - glow[0], (y - y0) / (y1 - y0) - glow[1])
    c = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    k = np.clip(far * 1.1, 0, 1)[..., None]
    a = (c + (255 - c) * 0.25) * (1 - k) + c * (1 - dark) * k
    a += (noise(w, h, 5, seed)[..., None] - 0.5) * 10
    im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), (0, 0), mask)
    if wide:
        ImageDraw.Draw(im).line(list(points) + [points[0], points[1]], fill=line, width=wide, joint="curve")


def ring(cx, cy, rx, ry=None, n=80, wave=None):
    return [(cx + math.cos(t) * rx * (wave(t) if wave else 1), cy + math.sin(t) * (ry or rx) * (wave(t) if wave else 1)) for t in np.linspace(0, math.tau, n, endpoint=False)]


def apple(im, x, y):
    d = ImageDraw.Draw(im)
    body = [(x + 290 * math.sin(t) * (1 - 0.10 * math.cos(t)), y - 265 * math.cos(t) + 95 * math.exp(-(t - math.pi * 2 * (t > math.pi)) ** 2 * 5) - 30 * math.exp(-(t - math.pi) ** 2 * 9)) for t in np.linspace(0, math.tau, 120, endpoint=False)]
    blob(im, body, "#d4302a", glow=(0.28, 0.28), dark=0.35)
    d.line([(x, y - 165), (x + 8, y - 260), (x + 50, y - 335)], fill="#5b3a22", width=28, joint="curve")
    blob(im, [(x + 45 + 210 * u, y - 275 - 62 * math.sin(math.pi * u) * s - 45 * u) for u, s in [(u, 1) for u in np.linspace(0, 1, 20)] + [(u, -0.9) for u in np.linspace(1, 0, 20)]], "#57a23f", wide=8)
    d.ellipse([x - 190, y - 130, x - 130, y - 20], fill="#f0a49a")


def ball(im, x, y):
    blob(im, ring(x, y, 270), "#f4efe0")
    for i, c in enumerate(("#d9352c", "#2f77c0", "#f0b92c")):
        a = i * math.tau / 3 - 0.5
        edge = [(x + 268 * math.cos(t), y + 268 * math.sin(t)) for t in np.linspace(a, a + 1.05, 24)]
        mid = (x - 60, y - 60)
        bow = lambda p, s: [((1 - u) * mid[0] + u * p[0] + s * 50 * math.sin(math.pi * u) * math.sin(a), (1 - u) * mid[1] + u * p[1] - s * 50 * math.sin(math.pi * u) * math.cos(a)) for u in np.linspace(0, 1, 16)]
        blob(im, bow(edge[0], 1) + edge + bow(edge[-1], 1)[::-1], c, wide=7)
    ImageDraw.Draw(im).ellipse([x - 78, y - 78, x - 42, y - 42], fill="#f4efe0", outline="#2e2826", width=7)


def egg(im, x, y):
    blob(im, [(x + 205 * math.sin(t) * (1 - 0.16 * math.cos(t)), y - 275 * math.cos(t)) for t in np.linspace(0, math.tau, 90, endpoint=False)], "#f2dcc0", dark=0.2)
    d, r = ImageDraw.Draw(im), random.Random(3)
    for _ in range(26):
        a, b, q = r.uniform(-140, 140), r.uniform(-200, 210), r.uniform(5, 12)
        if (a / 175) ** 2 + (b / 245) ** 2 < 0.9:
            d.ellipse([x + a - q, y + b - q, x + a + q, y + b + q], fill="#b98a63")


def moon(im, x, y):
    out = [(x + 270 * math.cos(t), y + 270 * math.sin(t)) for t in np.linspace(0.9, math.tau - 0.9, 70)]
    inner = [(x + 128 + 215 * math.cos(t), y + 215 * math.sin(t)) for t in np.linspace(math.tau - 1.42, 1.42, 60)]
    blob(im, out + inner, "#f2c23a")
    for a, b, q in ((150, -60, 52), (215, 110, 36)):
        star(im, x + a, y + b, q, "#7fb2dd")


def star(im, x, y, r, color, wide=6):
    blob(im, [(x + math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.48), y - math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.48)) for i in range(10)], color, wide=wide)


def sun(im, x, y):
    blob(im, [(x + math.cos(i * math.pi / 12) * (290 if i % 2 else 205), y + math.sin(i * math.pi / 12) * (290 if i % 2 else 205)) for i in range(24)], "#ee8f2a")
    blob(im, ring(x, y, 185), "#f6c834")


def tree(im, x, y):
    blob(im, [(x - 42, y + 285), (x - 30, y + 20), (x + 30, y + 20), (x + 42, y + 285)], "#8a5a34")
    blob(im, ring(x, y - 75, 225, 205, 160, lambda t: 1 + 0.07 * math.sin(t * 9)), "#4f9a46")


def card(letter, word, color, draw):
    w, h = int(9.5 * CARD * 2), int(7.5 * CARD * 2)
    im = Image.new("RGB", (w, h), "#fbf7ec")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([48, 48, w - 48, h - 48], 70, outline=color, width=22)
    write(d, w * 0.29, h * 0.44, letter.upper() + letter, ROUND, h * (0.30 if letter == "m" else 0.40), color)
    draw(im, int(w * 0.72), int(h * 0.45))
    write(ImageDraw.Draw(im), w * 0.5, h * 0.85, word, ROUND, h * 0.115, "#35302e")
    finish(im.resize((w // 2, h // 2), Image.LANCZOS), "hooks_card_" + letter, 11)


# ---- composition books -------------------------------------------------------------------------------------------------

def composition(n, label, name, subject):
    """Upright first: 19 wide and 24.5 high, its spine on the left. Then it is turned on its side."""
    k = 62
    w, h = int(19 * k), int(24.5 * k)
    # The marbling: ink blots of a few millimetres that run into each other, and fine specks between them.
    a = noise(w, h, 0.62 * k, n) * 0.50 + noise(w, h, 0.30 * k, n + 10) * 0.32 + noise(w, h, 0.13 * k, n + 20) * 0.18
    vein = np.abs(noise(w, h, 0.85 * k, n + 30) * 0.6 + noise(w, h, 0.35 * k, n + 40) * 0.4 - 0.5)
    white = np.clip((a - 0.505) * 26, 0, 1) * np.clip((vein - 0.018) * 60, 0, 1)
    # Softer than real ones, which would be louder than the heroes in front of them.
    rgb = np.array((60, 58, 62), np.float32) * (1 - white[..., None]) + np.array((160, 155, 143), np.float32) * white[..., None]
    im = Image.fromarray(rgb.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    d = ImageDraw.Draw(im)
    x0, x1, y0, y1 = int(w * 0.27), int(w * 0.87), int(h * 0.17), int(h * 0.50)
    d.rounded_rectangle([x0, y0, x1, y1], 26, fill="#ece7da")
    d.rounded_rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], 18, outline="#242226", width=5)
    mid = (x0 + x1) / 2
    write(d, mid, y0 + 92, "Composition", "Georgia Bold.ttf", 1.55 * k, "#242226")
    write(d, mid, y0 + 168, "100 sheets  -  200 pages  -  wide ruled", PLAIN, 0.44 * k, "#242226")
    for i, (what, hand) in enumerate((("Name", name), ("Subject", subject), ("Room", label))):
        y = y0 + 268 + i * 92
        write(d, x0 + 50, y, what, "Georgia.ttf", 0.52 * k, "#242226", "ls")
        d.line([x0 + 175, y + 4, x1 - 50, y + 4], fill="#242226", width=2)
        write(d, x0 + 195, y - 5, hand, HAND, 1.02 * k, "#2f4f8f", "ls", 1)
    finish(im.transpose(Image.ROTATE_90), "hooks_book%d" % n, n, 6)


# ---- paper -------------------------------------------------------------------------------------------------------------

def signout():
    k = 52
    w, h = int(21.6 * k), int(27.9 * k)
    im = Image.new("RGB", (w, h), "#f7f3e8")
    d, r = ImageDraw.Draw(im), random.Random(5)
    write(d, w / 2, 3.4 * k, "HALL PASS SIGN-OUT", ROUND, 1.15 * k, "#a5322b")
    write(d, w / 2, 4.5 * k, "Please write your name and the time. Walk, do not run!", PLAIN, 0.42 * k, "#4a4642")
    cols = [1.6, 8.2, 13.6, 17.0, 20.0]
    for x, words in zip(cols, ("Name", "Where to", "Out", "Back")):
        write(d, x * k + 12, 6.0 * k, words, "Arial Bold.ttf", 0.46 * k, "#33302f", "ls")
    for i in range(23):
        y = int((6.3 + i * 0.86) * k)
        d.line([cols[0] * k, y, cols[-1] * k, y], fill="#7c8796", width=2)
    for x in cols:
        d.line([x * k, 5.3 * k, x * k, (6.3 + 22 * 0.86) * k], fill="#7c8796", width=2)
    rows = (("Mia", "library", "9:05", "9:20"), ("Leo", "bathroom", "9:30", "9:36"), ("Ana", "water", "9:42", "9:45"), ("Sam", "nurse", "10:10", "10:30"), ("Ruby", "office", "10:35", "10:41"), ("Theo", "bathroom", "11:02", "11:08"), ("Ivy", "lost mitten", "11:15", ""))
    for i, row in enumerate(rows):
        ink = ("#2f4f8f", "#33302f", "#7a2f5d", "#2b6a45")[i % 4]
        for x, words in zip(cols, row):
            write(d, x * k + 16 + r.uniform(-5, 9), (7.0 + i * 0.86) * k + r.uniform(-3, 3), words, HAND, r.uniform(0.72, 0.86) * k, ink, "ls", 1)
    finish(im, "hooks_signout", 21)


def hall_pass():
    k = 85
    w, h = 12 * k, 9 * k
    im = Image.new("RGB", (w, h), "#f2e3b4")
    d = ImageDraw.Draw(im)
    d.rectangle([0.5 * k, 0.5 * k, w - 0.5 * k, h - 0.5 * k], outline="#8c2f2a", width=5)
    write(d, w / 2, 1.5 * k, "HALL PASS", ROUND, 1.15 * k, "#8c2f2a")
    for i, (what, hand) in enumerate((("Name", "Leo"), ("To", "the library"), ("Time", "10:20"), ("Signed", "Mrs. Pine"))):
        y = (3.6 + i * 1.35) * k
        write(d, 1.1 * k, y, what, "Arial Bold.ttf", 0.46 * k, "#5a3a30", "ls")
        d.line([3.0 * k, y + 5, w - 1.1 * k, y + 5], fill="#5a3a30", width=3)
        write(d, 3.3 * k, y - 5, hand, HAND, 0.95 * k, "#2f4f8f", "ls", 1)
    finish(im, "hooks_pass", 31)


def finish(im, name, seed, grain=5):
    """Paper is never one even colour."""
    w, h = im.size
    a = np.asarray(im, np.float32)
    a = a * (0.97 + 0.06 * noise(w, h, 90, seed))[..., None] + (noise(w, h, 2, seed + 1)[..., None] - 0.5) * grain
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / (name + ".jpg"), quality=92)
    print(name, im.size)


if __name__ == "__main__":
    for c in (("a", "apple", "#c8302a", apple), ("b", "ball", "#2f6fb4", ball), ("e", "egg", "#3f8a4a", egg), ("m", "moon", "#6a4a9a", moon), ("s", "sun", "#d9701f", sun), ("t", "tree", "#2c7f78", tree)):
        card(*c)
    composition(1, "4B", "Ruby", "Science")
    composition(2, "4B", "Theo", "Spelling")
    signout()
    hall_pass()
