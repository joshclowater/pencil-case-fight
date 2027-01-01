#!/usr/bin/env python3
"""Draws the pictures of the score screen: LEVEL 1 CLEAR! in the letters of the logo, the ruler with the team's numbers, the
players' cards and ribbons, and the heroes as stickers with a white edge.

    python3 Tools/Art/results_art.py

Needs Python 3 with numpy and Pillow. Run it again after changing a drawing in Art/Heroes. Everything is drawn from
distances: how far a pixel is from the line of a pen decides whether it is crayon, ink, white edge or nothing. Sizes are in
pixels of the finished picture, and HudView shows them at 1 / SCALE.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ART = Path(__file__).resolve().parents[2] / "Assets/_Project/Art"
OUT = ART / "Results"
SCALE = 1.5
INK, CREAM = (55, 50, 60), (255, 253, 245)
RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE = (240, 92, 88), (247, 152, 62), (253, 208, 74), (110, 192, 98), (92, 166, 236), (160, 116, 218)

rng = np.random.default_rng(11)  # The same wobble every run.


# ---- Distances ----

def grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x + 0.5, y + 0.5


def to_line(x, y, points):
    """Distance to a line through all points."""
    best = np.full(x.shape, 1e9, np.float32)
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def to_shape(x, y, points):
    """Distance to the edge of a closed shape, negative inside it."""
    closed = list(points) + [points[0]]
    inside = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(closed, closed[1:]):
        if ay != by:
            inside ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    d = to_line(x, y, closed)
    return np.where(inside, -d, d)


def to_box(x, y, x0, y0, x1, y1, r):
    """Distance to a box with round corners."""
    qx = np.abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 + r
    qy = np.abs(y - (y0 + y1) / 2) - (y1 - y0) / 2 + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def noise(w, h, size):
    """Smooth hills between about -1 and 1, this many pixels wide."""
    small = rng.normal(0, 1, (int(h / size) + 3, int(w / size) + 3)).astype(np.float32)
    big = Image.fromarray(small).resize((int(small.shape[1] * size), int(small.shape[0] * size)), Image.BICUBIC)
    return np.asarray(big)[:h, :w]


def cover(d):
    return np.clip(0.5 - d, 0, 1)


# ---- Paint ----

def blank(w, h):
    return np.zeros((h, w, 4), np.float32)


def paint(under, color, alpha):
    """Lays a color over a picture. The color is one for all, or one for every pixel, from 0 to 255."""
    a = np.asarray(alpha, np.float32)[..., None]
    c = np.broadcast_to(np.asarray(color, np.float32), under.shape[:2] + (3,))
    total = a + under[..., 3:] * (1 - a)
    under[..., :3] = np.where(total > 0, (c * a + under[..., :3] * under[..., 3:] * (1 - a)) / np.maximum(total, 1e-6), c)
    under[..., 3:] = total


def shadow(pic, alpha, down, soft, strength=0.38):
    a = Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(soft))
    a = np.roll(np.asarray(a).astype(np.float32) / 255, down, 0); a[:down] = 0
    paint(pic, (30, 20, 30), a * strength)


def crayon(w, h, step=13.0, angle=-32):
    """How much lighter or darker the strokes of a crayon make each pixel."""
    x, y = grid(w, h); a = np.radians(angle)
    across = -np.sin(a) * x + np.cos(a) * y + noise(w, h, 40) * 2
    return np.sin(across * 2 * np.pi / step) * 7 + noise(w, h, 3) * 6 + rng.normal(0, 4, (h, w))


def save(pic, name):
    OUT.mkdir(parents=True, exist_ok=True)
    edge = pic.copy()
    # Invisible pixels keep the color of their neighbours, so nothing dark bleeds in when the game scales the picture.
    empty = edge[..., 3] <= 0
    if (~empty).any(): edge[empty, :3] = CREAM
    edge[..., 3] *= 255
    Image.fromarray(edge.clip(0, 255).round().astype(np.uint8)).save(OUT / (name + ".png"))
    print(name, pic.shape[1], "x", pic.shape[0])


# ---- Letters ----

def arc(cx, cy, rx, ry, a0, a1, n=18):
    return [(cx + rx * np.cos(np.radians(a)), cy + ry * np.sin(np.radians(a))) for a in np.linspace(a0, a1, n)]


# The middle of the pen strokes, with the top of the letter at 0 and the foot at 1.
LETTERS = {
    "L": (0.46, [[(0.02, 0), (0, 1), (0.46, 0.98)]]),
    "E": (0.48, [[(0.46, 0.0), (0, 0.02), (0.02, 1), (0.48, 0.98)], [(0.02, 0.5), (0.40, 0.49)]]),
    "V": (0.66, [[(0, 0), (0.33, 1), (0.66, 0)]]),
    "C": (0.62, [arc(0.38, 0.5, 0.38, 0.5, -48, -312, 30)]),
    "A": (0.68, [[(0, 1), (0.34, 0), (0.68, 1)], [(0.14, 0.68), (0.54, 0.68)]]),
    "R": (0.56, [[(0.02, 1), (0, 0), (0.26, 0)] + arc(0.26, 0.27, 0.27, 0.27, -90, 90) + [(0.0, 0.54)], [(0.24, 0.54), (0.56, 1)]]),
    "1": (0.34, [[(0, 0.24), (0.24, 0), (0.25, 1)]]),
}


def word(letters, name, high=205, pen=29, ink=15, edge=17):
    """letters: (letter, color, turn in degrees, steps down, gap after it). '!' is a pencil that has just made its dot."""
    pad = pen + ink + edge + 16
    width = sum((LETTERS[c][0] if c != "!" else 0.34) * high + gap for c, _, _, _, gap in letters)
    w, h = int(width + pad * 2), int(high + pad * 2 + 24)
    x, y = grid(w, h)
    wobble = noise(w, h, 24) * 1.5 + noise(w, h, 9) * 0.5
    everything = np.full((h, w), 1e9, np.float32); fills = []; at = pad
    for c, color, turn, down, gap in letters:
        wide = (LETTERS[c][0] if c != "!" else 0.34) * high
        cx, cy = at + wide / 2, pad + 8 + high / 2 + down
        a = np.radians(-turn); u = np.cos(a) * (x - cx) - np.sin(a) * (y - cy); v = np.sin(a) * (x - cx) + np.cos(a) * (y - cy)
        if c == "!":
            d, colors = pencil(u, v + high * 0.17, high * 0.84, pen * 1.12)
            dot = np.hypot(u, v - high * 0.52) - pen * 0.9
            colors = np.where((dot < d)[..., None], np.asarray(BLUE, np.float32), colors); d = np.minimum(d, dot)
        else:
            d = np.min([to_line(u, v, [((px * high) - wide / 2, (py - 0.5) * high) for px, py in s]) for s in LETTERS[c][1]], 0) - pen
            colors = np.broadcast_to(np.asarray(color, np.float32), (h, w, 3))
        d = d + wobble; fills.append((d, colors, c == "!")); everything = np.minimum(everything, d)
        at += wide + gap
    pic = blank(w, h)
    shadow(pic, cover(everything - ink - edge), 9, 5)
    paint(pic, CREAM, cover(everything - ink - edge)); paint(pic, INK, cover(everything - ink))
    strokes = crayon(w, h)
    for d, colors, smooth in fills: paint(pic, colors + strokes[..., None] * (0.35 if smooth else 1), cover(d))
    save(pic, name)


def pencil(u, v, long, r):
    """The pencil of the logo, point down. Returns distances and colors."""
    top, tip = -long / 2, long / 2; cone = tip - r * 1.75
    body = to_box(u, v, -r, top, r, cone + r, r * 0.55)
    body = np.where(v > cone, 1e9, body)
    d = np.minimum(body, to_shape(u, v, [(-r, cone - 2), (r, cone - 2), (0, tip)]))
    c = np.zeros(u.shape + (3,), np.float32); c[:] = (253, 196, 50)
    c[u < -r * 0.33] = (255, 221, 92); c[u > r * 0.38] = (228, 161, 32)
    scallop = cone + np.cos(u / r * 3 * np.pi) * r * 0.10
    c[v > scallop] = (246, 216, 172); c[v > tip - r * 0.72] = INK
    c[v < top + r * 1.25] = (190, 192, 204); c[(v < top + r * 1.25) & (np.abs(v - top - r * 1.0) < 1.6)] = (130, 132, 148)
    c[v < top + r * 0.78] = (247, 142, 152)
    return d, c


# ---- Things ----

def ruler(w=2220, h=196):
    """A wooden school ruler. The numbers of the team are printed on it by the game."""
    pad = 18; x, y = grid(w, h)
    d = to_box(x, y, pad, pad, w - pad, h - pad - 6, 12) + noise(w, h, 30) * 0.8
    pic = blank(w, h)
    shadow(pic, cover(d - 6), 9, 6); paint(pic, INK, cover(d - 6))
    grain = np.sin((y + noise(w, h, 260) * 26) * 0.34 + noise(w, h, 90) * 1.4) * 3.5 + noise(w, h, 5) * 3
    light = 1 + 0.06 * np.cos((y - pad) / (h - 2 * pad) * np.pi)
    paint(pic, np.asarray((247, 206, 124), np.float32) * light[..., None] + grain[..., None], cover(d))
    paint(pic, (255, 232, 170), cover(np.abs(y - pad - 5) - 2.5) * cover(d + 3) * 0.7)
    step = (w - 2 * pad - 60) / 120
    for i in range(121):
        long = 34 if i % 10 == 0 else 25 if i % 5 == 0 else 16
        at = pad + 30 + i * step
        paint(pic, (92, 62, 48), cover(to_box(x, y, at - 1.5, pad + 2, at + 1.5, pad + 2 + long, 1.4)) * 0.85)
    save(pic, "Ruler")


def score_card(w=640, h=900):
    """White paper with a crayon line around it. The game tints it."""
    pad = 20; x, y = grid(w, h)
    d = to_box(x, y, pad, pad, w - pad, h - pad - 6, 30)
    pic = blank(w, h)
    shadow(pic, cover(d), 9, 7, 0.5)
    paint(pic, np.asarray((255, 255, 255), np.float32) - np.abs(rng.normal(0, 2.2, (h, w)) + noise(w, h, 4) * 1.6)[..., None], cover(d))
    line = np.abs(d + 13 + noise(w, h, 30) * 1.1) - 3.2
    paint(pic, INK, cover(line) * np.clip(0.93 + noise(w, h, 2.5) * 0.12, 0, 1))
    save(pic, "ScoreCard")


def burst(w=546, h=340):
    """Rays of crayon behind a hero, in shades of white for the game to tint."""
    pad = 10; x, y = grid(w, h)
    d = to_box(x, y, pad, pad, w - pad, h - pad, 22) + noise(w, h, 26) * 1.0
    a = np.arctan2(y - h * 0.62, x - w / 2); rays = np.clip(np.sin(a * 11) * 9 + noise(w, h, 9) * 0.8, -1, 1) * 0.5 + 0.5
    glow = np.exp(-(((x - w / 2) / (w * 0.30)) ** 2 + ((y - h * 0.58) / (h * 0.42)) ** 2))
    shade = 196 + rays * 34 + glow * 40 + crayon(w, h) * 1.1
    pic = blank(w, h)
    paint(pic, INK, cover(d)); paint(pic, shade[..., None] * np.ones(3), cover(d + 7))
    save(pic, "Burst")


def ribbon(w=690, h=126):
    """The ribbon with a player's title, in white for the game to tint."""
    x, y = grid(w, h); wob = noise(w, h, 24) * 1.0
    def tail(side):
        at = (lambda px: px) if side < 0 else (lambda px: w - px)
        return to_shape(x, y, [(at(14), 42), (at(122), 42), (at(122), 110), (at(14), 110), (at(44), 76)]) + wob
    tails = np.minimum(tail(-1), tail(1)); front = to_box(x, y, 66, 14, w - 66, 92, 7) + wob
    pic = blank(w, h); strokes = crayon(w, h)[..., None]
    shadow(pic, cover(np.minimum(tails, front) - 5), 6, 4)
    paint(pic, INK, cover(tails - 5)); paint(pic, 176 + strokes, cover(tails))
    for side in (-1, 1):  # The fold between the tail and the front.
        at = (lambda px: px) if side < 0 else (lambda px: w - px)
        paint(pic, INK, cover(to_shape(x, y, [(at(66), 88), (at(122), 88), (at(122), 110)]) - 2))
    paint(pic, INK, cover(front - 5)); paint(pic, 246 + strokes, cover(front))
    save(pic, "Ribbon")


def star(size=330):
    """The gold star for the best player, with a white edge like every sticker."""
    x, y = grid(size, size); c = size / 2
    points = [(c + np.sin(i * np.pi / 5) * r, c + 4 - np.cos(i * np.pi / 5) * r) for i in range(10) for r in [size * (0.37 if i % 2 == 0 else 0.215)]]
    d = to_shape(x, y, points) - 16 + noise(size, size, 22) * 1.0
    pic = blank(size, size)
    shadow(pic, cover(d - 19), 8, 5); paint(pic, CREAM, cover(d - 19)); paint(pic, INK, cover(d - 8))
    light = np.clip((c - y) / size, -0.5, 0.5)
    paint(pic, np.asarray((254, 205, 62), np.float32) + light[..., None] * np.asarray((10, 50, 60)) + crayon(size, size)[..., None], cover(d))
    save(pic, "Star")


def sticker(name, edge=15):
    """A hero cut out of paper: the same drawing on a white edge."""
    pad = edge + 14
    hero = Image.open(ART / "Heroes" / (name + ".png")).convert("RGBA")
    w, h = hero.width + pad * 2, hero.height + pad * 2
    big = Image.new("RGBA", (w, h)); big.paste(hero, (pad, pad))
    px = np.asarray(big).astype(np.float32); alpha = px[..., 3] / 255
    solid = np.where(alpha > 0.35, alpha, 0); wide = solid.copy()
    for r in np.arange(2, edge + 1, 2.0):
        for a in np.linspace(0, 2 * np.pi, 40, endpoint=False):
            wide = np.maximum(wide, np.roll(solid, (int(round(np.sin(a) * r)), int(round(np.cos(a) * r))), (0, 1)))
    wide = np.asarray(Image.fromarray((wide * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255
    wide = np.clip((wide - 0.5) * 4 + 0.5, 0, 1)
    pic = blank(w, h)
    shadow(pic, wide, 7, 5); paint(pic, CREAM, wide); paint(pic, px[..., :3], alpha)
    save(pic, name)


if __name__ == "__main__":
    word([("L", RED, -4, 2, 62), ("E", ORANGE, 2, -3, 62), ("V", YELLOW, -2, 3, 58), ("E", GREEN, 3, -2, 62), ("L", BLUE, -2, 3, 118), ("1", PURPLE, 3, -2, 0)], "LevelOne")
    word([("C", RED, -3, 0, 62), ("L", ORANGE, 3, 3, 62), ("E", YELLOW, -3, -3, 62), ("A", GREEN, 2, 2, 62), ("R", BLUE, -2, -3, 66), ("!", BLUE, 8, 0, 0)], "Clear")
    ruler(); score_card(); burst(); ribbon(); star()
    for hero in ("SunflowerDragon", "Unicorny", "Potato", "FireIceKiwi"): sticker(hero)
