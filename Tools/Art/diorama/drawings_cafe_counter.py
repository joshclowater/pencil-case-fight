"""Draws what is written and printed in zone 5 of level 3 for cafe_counter.py, with Pillow. Run: python3 drawings_cafe_counter.py

counter_board.jpg   the slate of the menu board, 48 x 26 cm, with the words in chalk
counter_slips.jpg   four order slips of 7 x 12 cm next to each other, as the kitchen spikes them
counter_label.jpg   the front plate of the napkin dispenser, 8 x 4 cm
counter_steel.jpg   the wear of the counter top, 60 x 60 cm. Red: scratches, green: dried water, blue: where a cloth wiped
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from drawings_books import noise

OUT = Path(__file__).resolve().parent / "drawings/cafe"
FONTS = "/System/Library/Fonts/Supplemental/"


def font(name, size):
    return ImageFont.truetype(FONTS + name, int(size))


def cloud(h, w, size, seed, octaves=4):
    """Soft noise from 0 to 1."""
    r, out, total = np.random.default_rng(seed), np.zeros((h, w), np.float32), 0
    for o in range(octaves):
        n = max(2, int(max(h, w) / size * 2 ** o))
        a = Image.fromarray(r.random((max(2, int(n * h / max(h, w)) + 2), max(2, int(n * w / max(h, w)) + 2))).astype(np.float32))
        out += np.asarray(a.resize((w, h), Image.BICUBIC)) * 0.5 ** o
        total += 0.5 ** o
    return np.clip(out / total, 0, 1)


def strokes(d, letters, x, y, high, wide, gap, rng, thick):
    """Letters drawn by hand with a stick of chalk. Each is a few lines in a box from 0 to 1, and no two are quite the same."""
    for c in letters:
        if c == " ":
            x += wide * 0.55
            continue
        w = wide * WIDTHS.get(c, 1.0)
        lean, up, grow = rng.normal(0, 0.025), rng.normal(0, 0.02) * high, 1 + rng.normal(0, 0.03)
        for line in GLYPHS[c]:
            p = np.array(line, float)
            if len(p) > 2:  # Round ones are bent, and straight ones stay straight.
                q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
                t = np.linspace(0, 1, 14, endpoint=False)[:, None]
                p = np.vstack([0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)] + [p[-1:]])
            else:
                p = p[0] + (p[1] - p[0]) * np.linspace(0, 1, 24)[:, None]
            p = p + np.cumsum(rng.normal(0, 0.0035, p.shape), 0)
            px = x + (p[:, 0] + lean * p[:, 1]) * w
            py = y - p[:, 1] * high * grow - up
            for i in range(len(px) - 1):
                for t in np.linspace(0, 1, max(2, int(math.hypot(px[i + 1] - px[i], py[i + 1] - py[i]) / 2))):
                    a, b, r = px[i] + (px[i + 1] - px[i]) * t, py[i] + (py[i + 1] - py[i]) * t, thick * rng.uniform(0.42, 0.55)
                    d.ellipse((a - r, b - r * 1.1, a + r, b + r * 1.1), fill=int(rng.uniform(205, 255)))
        x += w + gap
    return x


O = [(0.50, 1.0), (0.14, 0.82), (0.02, 0.5), (0.14, 0.17), (0.50, 0.0), (0.86, 0.17), (0.98, 0.5), (0.86, 0.83), (0.50, 1.0)]
S = [(0.90, 0.84), (0.66, 0.99), (0.30, 0.97), (0.10, 0.78), (0.24, 0.58), (0.56, 0.48), (0.86, 0.33), (0.84, 0.11), (0.54, 0.0), (0.24, 0.02), (0.05, 0.18)]
GLYPHS = {"T": [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]], "O": [O], "D": [[(0.06, 1), (0.06, 0)], [(0.06, 1), (0.55, 0.95), (0.92, 0.70), (0.95, 0.36), (0.62, 0.06), (0.06, 0)]],
          "A": [[(0, 0), (0.5, 1)], [(0.5, 1), (1, 0)], [(0.2, 0.36), (0.8, 0.36)]], "Y": [[(0, 1), (0.5, 0.48)], [(1, 1), (0.5, 0.48)], [(0.5, 0.48), (0.5, 0)]], "'": [[(0.6, 1.06), (0.3, 0.80)]],
          "S": [S], "P": [[(0.06, 1), (0.06, 0)], [(0.06, 1), (0.62, 0.99), (0.92, 0.77), (0.66, 0.50), (0.06, 0.46)]], "E": [[(0.06, 1), (0.06, 0)], [(0.06, 1), (0.9, 1)], [(0.06, 0.52), (0.76, 0.52)], [(0.06, 0), (0.92, 0)]],
          "C": [[(0.95, 0.80), (0.70, 0.98), (0.38, 0.97), (0.10, 0.74), (0.03, 0.42), (0.20, 0.10), (0.52, 0.0), (0.82, 0.07), (0.97, 0.22)]], "I": [[(0.5, 1), (0.5, 0)]], "L": [[(0.06, 1), (0.06, 0)], [(0.06, 0), (0.88, 0)]],
          ":": [[(0.5, 0.68), (0.5, 0.64)], [(0.5, 0.20), (0.5, 0.16)]], "?": [[(0.04, 0.74), (0.16, 0.95), (0.48, 1.04), (0.84, 0.92), (0.92, 0.68), (0.70, 0.48), (0.50, 0.36), (0.48, 0.20)], [(0.48, 0.02), (0.48, -0.01)]]}
WIDTHS = {"I": 0.30, "'": 0.28, ":": 0.34, "L": 0.86, "E": 0.86, "T": 0.95, "?": 0.95, "O": 1.08, "D": 1.0}


def board():
    k = 50  # Pixels for one centimetre.
    w, h, rng = 48 * k, 26 * k, np.random.default_rng(8)
    chalk = Image.new("L", (w, h))
    d = ImageDraw.Draw(chalk)
    end = strokes(d, "TODAY'S SPECIAL:", 0, 400, 1, 100, 40, np.random.default_rng(1), 1)
    d.rectangle((0, 0, w, h), fill=0)
    strokes(d, "TODAY'S SPECIAL:", (w - end + 40) / 2, 12.3 * k, 3.9 * k, 100, 40, rng, 0.52 * k)
    strokes(d, "???", (w - 3 * 250 * 0.95 - 2 * 150) / 2, 22.9 * k, 6.4 * k, 250, 150, rng, 0.85 * k)
    line = np.array([(x, 14.4 * k + 5 * math.sin(x / 190) + (x - w / 2) * 0.008) for x in np.linspace(w * 0.09, w * 0.91, 600)])
    for x, y in line:
        r = 0.16 * k * rng.uniform(0.7, 1.2)
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(140, 235)))
    a = np.asarray(chalk.filter(ImageFilter.GaussianBlur(1.6))).astype(np.float32) / 255
    grain = np.clip(rng.normal(0.62, 0.42, (h, w)), 0, 1)
    grain = np.asarray(Image.fromarray((grain * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.3))).astype(np.float32) / 255
    skips = np.clip((cloud(h, w, 60, 4, 3) - 0.30) / 0.22, 0.35, 1)  # The stick does not touch everywhere.
    a = a * np.clip((grain - 0.34) / 0.30, 0.22, 1) * skips
    dust = np.asarray(chalk.filter(ImageFilter.GaussianBlur(26))).astype(np.float32) / 255 * 0.13
    # What was written last week, wiped away with a damp cloth in big arcs.
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    wipe = np.zeros((h, w), np.float32)
    for i in range(16):
        cx, cy, r, t = rng.uniform(0, w), rng.uniform(-h * 0.2, h * 1.2), rng.uniform(300, 900), rng.uniform(50, 130)
        far = np.sqrt((x - cx) ** 2 + ((y - cy) * 1.5) ** 2)
        side = np.arctan2(y - cy, x - cx)
        arc = np.exp(-((far - r) / t) ** 2) * np.clip(np.cos(side - rng.uniform(0, 6.3)) * 1.4, 0, 1)
        wipe = np.maximum(wipe, arc * (0.5 + 0.5 * np.sin(far / rng.uniform(4, 9) + 3 * cloud(64, 64, 20, i, 1).mean())) * rng.uniform(0.3, 1))
    ghost = Image.new("L", (w, h))
    strokes(ImageDraw.Draw(ghost), "SPLIT PEAS", 300, 20.4 * k, 5.0 * k, 190, 50, np.random.default_rng(3), 0.9 * k)
    ghost = np.asarray(ghost.filter(ImageFilter.GaussianBlur(14))).astype(np.float32) / 255 * 0.045
    haze = np.clip(0.030 + 0.085 * cloud(h, w, 700, 2) + 0.060 * wipe * cloud(h, w, 260, 6) + dust + ghost, 0, 1)
    slate, white = np.float32([41, 44, 43]), np.float32([240, 237, 228])
    out = slate + (white - slate) * np.clip(haze + a * 0.96, 0, 1)[..., None]
    out *= (0.985 + 0.03 * rng.random((h, w, 1)))
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((w * 3 // 4, h * 3 // 4), Image.LANCZOS).save(OUT / "counter_board.jpg", quality=93)


SLIPS = ((41, "TABLE 6", ("2 x mystery meat", "1 x red jello", "1 x milk"), "NO peas!!"), (42, "TABLE 2", ("3 x mac+cheese", "2 x green jello"), "extra cheese"),
         (43, "TABLE 9", ("1 x meatballs", "1 x veggie stew", "4 x rolls"), "hurry up!"), (44, "TEACHERS", ("5 x coffee", "1 x salad"), "the spork??"))


def slips():
    k = 90
    w, h = 7 * k, 12 * k
    out = Image.new("RGB", (w * 4, h), (250, 246, 232))
    d = ImageDraw.Draw(out)
    for i, (number, table, lines, note) in enumerate(SLIPS):
        x = i * w
        paper = ((250, 247, 236), (249, 240, 206), (250, 247, 236), (244, 224, 220))[i]
        d.rectangle((x, 0, x + w, h), fill=paper)
        red, green = (190, 58, 50), (92, 128, 118)
        d.text((x + w / 2, 1.1 * k), "KITCHEN ORDER", font=font("Arial Black.ttf", 0.62 * k), fill=green, anchor="mm")
        d.line((x + 0.5 * k, 1.75 * k, x + w - 0.5 * k, 1.75 * k), fill=green, width=5)
        d.text((x + 0.6 * k, 2.35 * k), table, font=font("Arial Bold.ttf", 0.55 * k), fill=green, anchor="lm")
        d.text((x + w - 0.6 * k, 2.35 * k), "No. %d" % number, font=font("Courier New Bold.ttf", 0.62 * k), fill=red, anchor="rm")
        for j in range(9):
            y = (3.0 + j * 0.92) * k
            d.line((x + 0.4 * k, y, x + w - 0.4 * k, y), fill=(168, 190, 196), width=3)
        d.line((x + 5.5 * k, 3.0 * k, x + 5.5 * k, 10.36 * k), fill=(214, 150, 142), width=3)
        for j, line in enumerate(lines):
            d.text((x + 0.5 * k, (3.62 + j * 0.92 * 1.5) * k), line, font=font("Bradley Hand Bold.ttf", 0.74 * k), fill=(40, 52, 110), anchor="lm")
        d.text((x + 0.7 * k, 9.3 * k), note, font=font("Bradley Hand Bold.ttf", 1.0 * k), fill=(178, 40, 44), anchor="lm")
        d.line((x + 0.7 * k, 9.95 * k, x + 4.9 * k, 9.85 * k), fill=(178, 40, 44), width=6)
        d.text((x + w / 2, 11.3 * k), "THANK YOU!", font=font("Arial Bold.ttf", 0.42 * k), fill=green, anchor="mm")
    a = np.asarray(out).astype(np.float32) * (0.965 + 0.05 * cloud(h, w * 4, 300, 5)[..., None])
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / "counter_slips.jpg", quality=93)


def label():
    k = 110
    w, h = 8 * k, 4 * k
    out = Image.new("RGB", (w, h), (186, 44, 40))
    d = ImageDraw.Draw(out)
    d.rounded_rectangle((0.18 * k, 0.18 * k, w - 0.18 * k, h - 0.18 * k), 0.35 * k, outline=(247, 238, 216), width=int(0.07 * k))
    d.text((w / 2, 1.45 * k), "Wipe-O", font=font("Brush Script.ttf", 1.9 * k), fill=(247, 238, 216), anchor="mm")
    d.text((w / 2, 2.72 * k), "NAPKINS", font=font("Arial Black.ttf", 0.62 * k), fill=(247, 238, 216), anchor="mm")
    d.text((w / 2, 3.38 * k), "one at a time, please", font=font("Arial Bold.ttf", 0.36 * k), fill=(244, 206, 120), anchor="mm")
    a = np.asarray(out).astype(np.float32) * (0.93 + 0.1 * cloud(h, w, 200, 7)[..., None])
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / "counter_label.jpg", quality=93)


def steel():
    """Repeats itself without a seam, so everything is drawn around the edges."""
    n, k, rng = 3072, 3072 / 12, np.random.default_rng(12)
    scratch = np.zeros((n, n), np.float32)

    def line(x, y, t, long, bend, deep, thin):
        m = max(8, int(long * 1.2))
        s = np.linspace(0, 1, m)
        q = t + bend * s
        px, py = x + np.cumsum(np.cos(q)) * long / m, y + np.cumsum(np.sin(q)) * long / m
        c = deep * np.sin(np.pi * np.clip(s * 1.03, 0, 1)) ** 0.4 * (0.65 + 0.35 * np.sin(s * rng.uniform(8, 30) + x))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                u, v = np.floor(px).astype(int) + dx, np.floor(py).astype(int) + dy
                np.maximum.at(scratch, (v % n, u % n), (c * np.exp(-((u + 0.5 - px) ** 2 + (v + 0.5 - py) ** 2) / thin)).astype(np.float32))
    for i in range(900):  # Thin ones, from thousands of trays and pans, mostly to the left and right.
        line(*rng.uniform(0, n, 2), rng.normal(0, 0.55) if i % 4 else rng.uniform(0, 3.14), k * rng.gamma(2.0, 0.30), rng.normal(0, 0.30), rng.uniform(0.10, 0.75) ** 1.5, rng.uniform(0.35, 0.8))
    for i in range(34):  # A few that somebody will have to explain.
        line(*rng.uniform(0, n, 2), rng.normal(0.2, 0.7), k * rng.uniform(0.8, 3.0), rng.normal(0, 0.2), rng.uniform(0.7, 1.0), rng.uniform(1.0, 1.8))
    water = np.zeros((n, n), np.float32)
    for i in range(190):  # Drops that dried: a pale rim around nothing.
        x, y, r = *rng.uniform(0, n, 2), k * rng.choice((0.03, 0.05, 0.07, 0.10, 0.16)) * rng.uniform(0.8, 1.2)
        m = int(r * 1.6) + 4
        v, u = np.mgrid[-m:m + 1, -m:m + 1].astype(np.float32)
        far = np.sqrt(u ** 2 + (v * 1.05) ** 2) * (1 + 0.06 * np.sin(np.arctan2(v, u) * 3 + i))
        ring = np.exp(-((far - r) / (0.05 * r + 1.6)) ** 2) * (0.6 + 0.4 * np.sin(np.arctan2(v, u) + i)) + 0.22 * (far < r)
        iy, ix = (np.arange(-m, m + 1) + int(y)) % n, (np.arange(-m, m + 1) + int(x)) % n
        water[np.ix_(iy, ix)] = np.maximum(water[np.ix_(iy, ix)], ring * rng.uniform(0.25, 0.9))
    wipe = np.zeros((n, n), np.float32)
    y, x = np.mgrid[0:n:4, 0:n:4].astype(np.float32)
    small = np.zeros_like(x)
    for i in range(30):  # A wet cloth goes in arcs, and its threads leave fine lines.
        cx, cy, r, t, a = *rng.uniform(0, n, 2), k * rng.uniform(1.2, 3.0), k * rng.uniform(0.25, 0.6), rng.uniform(0, 6.28)
        dx, dy = (x - cx + n / 2) % n - n / 2, (y - cy + n / 2) % n - n / 2
        far = np.sqrt(dx ** 2 + dy ** 2)
        arc = np.exp(-((far - r) / t) ** 2) * np.clip(np.cos(np.arctan2(dy, dx) - a) * 1.5 - 0.3, 0, 1) * (0.6 + 0.4 * np.sin(far / rng.uniform(5, 14) + i))
        small = np.maximum(small, arc * rng.uniform(0.3, 1))
    wipe = np.asarray(Image.fromarray(small).resize((n, n), Image.BICUBIC))
    a = np.stack([scratch, water, wipe], -1)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(OUT / "counter_steel.jpg", quality=95)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    board(), slips(), label(), steel()
