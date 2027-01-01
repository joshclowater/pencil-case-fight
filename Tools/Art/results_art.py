#!/usr/bin/env python3
"""Draws the score screen with the crayon: LEVEL 1 CLEAR!, the ruler with the team's numbers, the players' cards and ribbons,
the star for the best player, and the heroes as stickers.

What gets a player's colour in the game is drawn in white, so the game can tint it. Run it again after changing a drawing in
Art/Heroes. Needs Python 3 with numpy and Pillow. Takes a few seconds:  python3 Tools/Art/results_art.py
"""
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

from crayon import CHARCOAL, INK, Sheet, area, blur, coloured, line, line_mask, shaky, straight, tooth
from draw_hud import strokes
from draw_picker import ART, BLUE, GREEN, ORANGE, PURPLE, RED, YELLOW, cut_out, rounded, tooth_edge, words

OUT = ART / "Results"
LOGO = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]
HIGH = 170  # Of the big letters.


def closed(points, rng, shake, reach):
    edge = shaky(points, rng, shake, reach); edge[-1] = edge[0]
    return edge


def level_one():
    front, back = words("LEVEL 1", HIGH, 25, 31, LOGO, 9)
    back.put(front.rgb, front.a).save(OUT / "LevelOne.png")


def clear():
    """The dot of the exclamation mark was just made by the pencil of the logo."""
    front, back = words("CLEAR", HIGH, 25, 36, LOGO, 9); k = HIGH / 100; more = int(48 * k); h, w = front.shape
    both = [Sheet(w + more, h), Sheet(w + more, h)]
    for s, old in zip(both, (back, front)):
        s.rgb[:, :w] = old.rgb; s.a[:, :w] = old.a
    mark, rim = pencil((h, w + more), w - 24 * k, h / 2, k)
    both[0].put(rim.rgb, rim.a).put(both[1].rgb, both[1].a).put(mark.rgb, mark.a).save(OUT / "Clear.png")


def pencil(size, cx, cy, k):
    rng = np.random.default_rng(37); lean = math.radians(8)
    def at(x, y):
        return (cx + (x * math.cos(lean) - y * math.sin(lean)) * k, cy + (x * math.sin(lean) + y * math.cos(lean)) * k)
    def shape(*points):
        return area(size, shaky(straight(*[at(*p) for p in points]), rng, 0.5 * k, 14 * k))
    r = 14.5; top, cone, tip = -62, 8, 33
    outline = [at(x, y) for x, y in rounded([(-r, top), (r, top), (r, cone), (1.5, tip), (-1.5, tip), (-r, cone)], 2)]
    spot = at(0, 52); dot = [(spot[0] + math.cos(a) * 12.5 * k, spot[1] + math.sin(a) * 12.5 * k) for a in np.linspace(0, 2 * math.pi, 40)]
    body, round_ = area(size, outline), area(size, dot)
    ink = np.maximum.reduce([body, round_, line_mask(size, outline, 15 * k), line_mask(size, dot, 15 * k)])
    rim = cut_out(Sheet(size[1], size[0]), ink, 13 * k, 0.38); s = Sheet(size[1], size[0]).put(INK, tooth_edge(ink, rng, k))
    def fill(color, mask, flecks=0.7):
        s.put(coloured(size, color, rng, -72, 6 * k, flecks), mask)
    fill((253, 196, 50), body); fill((255, 222, 100), np.minimum(body, shape((-20, -50), (-5, -50), (-5, 12), (-20, 12), (-20, -50))))
    fill((230, 160, 34), np.minimum(body, shape((6, -50), (20, -50), (20, 12), (6, 12), (6, -50))))
    fill((246, 216, 172), np.minimum(body, shape((-20, 9), (-10, 5), (-5, 9), (0, 5), (5, 9), (10, 5), (20, 9), (20, 40), (-20, 40), (-20, 9))), 0.4)
    s.put(INK, np.minimum(body, shape((-20, 23), (20, 23), (20, 40), (-20, 40), (-20, 23))))
    fill((190, 192, 204), np.minimum(body, shape((-20, -52), (20, -52), (20, -42), (-20, -42), (-20, -52))), 0.4)
    fill((247, 142, 152), np.minimum(body, shape((-20, -70), (20, -70), (20, -51), (-20, -51), (-20, -70))))
    fill(BLUE, round_)
    return s, rim


def ruler():
    """A wooden school ruler. The numbers of the team are written on it by the game."""
    rng = np.random.default_rng(38); w, h = 2220, 196; size = (h, w); a, b, c, d = 26, 24, w - 26, h - 30
    edge = closed(rounded([(a, b), (c, b + 2), (c - 2, d), (a + 2, d - 1)], 14), rng, 1.6, 90); inside = area(size, edge)
    s = cut_out(Sheet(w, h), np.maximum(inside, line_mask(size, edge, 11)), 12)
    s.put(coloured(size, (250, 208, 122), rng, 2, 12, 0.5, 1.2), inside)
    marks = np.zeros(size); step = (c - a - 50) / 120
    for i in range(121):
        x = a + 25 + i * step; long = 34 if i % 10 == 0 else 25 if i % 5 == 0 else 16; lo, hi = int(x) - 8, int(x) + 9
        marks[:, lo:hi] = np.maximum(marks[:, lo:hi], line_mask((h, hi - lo), [(x - lo, b + 6), (x - lo + rng.normal(0, 0.7), b + 6 + long + rng.normal(0, 1.5))], 4.2))
    soft = blur(marks, 0.8)
    s.put((98, 66, 50), np.clip((soft * 1.2 - 0.62 * tooth(size, rng)) * 2.4, 0, 1) * inside)
    s.put(CHARCOAL, line(size, edge + edge[1:10], 11, rng, 2, 1.1)).save(OUT / "Ruler.png")


def score_card():
    """Paper in the player's colour, and on top of it the crayon line with the cut-out rim around it."""
    rng = np.random.default_rng(39); w, h = 854, 1200; size = (h, w); room = 30
    edge = closed(rounded([(room, room + 3), (w - room, room), (w - room - 3, h - room - 8), (room + 4, h - room - 10)], 42), rng, 2, 90); inside = area(size, edge)
    Sheet(w, h).put(strokes(size, rng, -38, 15, 0.97) * 0.45 + 255 * 0.55, inside).save(OUT / "ScoreCard.png")
    s = cut_out(Sheet(w, h), np.maximum(inside, line_mask(size, edge, 15)), 15, 0.38); s.a *= 1 - inside
    s.put(CHARCOAL, line(size, edge + edge[1:12], 15, rng, 2, 1.3)).save(OUT / "ScoreCardEdge.png")


def burst():
    """Rays coloured in behind a hero."""
    rng = np.random.default_rng(40); w, h = 728, 454; size = (h, w); cx, cy = w / 2, h * 0.62
    edge = closed(rounded([(16, 18), (w - 16, 15), (w - 18, h - 16), (18, h - 18)], 30), rng, 2, 70); inside = area(size, edge); rays = np.zeros(size)
    for i in range(11):
        m = (i + 0.5) * 2 * math.pi / 11 - math.pi / 2; g = math.pi / 22
        rays = np.maximum(rays, area(size, [(cx, cy)] + [(cx + math.cos(t) * 700, cy + math.sin(t) * 700) for t in (m - g, m + g)]))
    wax = np.clip((blur(rays, 2.5) * 1.5 - 0.6 * tooth(size, rng, 1.2)) * 2.6, 0, 1)
    s = Sheet(w, h).put(strokes(size, rng, -38, 13, 0.80), inside).put(strokes(size, rng, -38, 13, 0.99), wax * inside)
    s.put(CHARCOAL, line(size, edge + edge[1:12], 13, rng, 2, 1.3)).save(OUT / "Burst.png")


def ribbon():
    """The ribbon with a player's title."""
    rng = np.random.default_rng(41); w, h = 920, 168; size = (h, w); s = Sheet(w, h)
    def side(points, right):
        return straight(*[(w - x if right else x, y) for x, y in points])
    tails = [closed(side([(22, 56), (160, 54), (160, 146), (20, 148), (56, 102), (22, 56)], r), rng, 1.3, 40) for r in (False, True)]
    folds = [side([(90, 118), (160, 118), (160, 146), (90, 118)], r) for r in (False, True)]
    front = closed(rounded([(90, 20), (w - 90, 18), (w - 91, 120), (91, 122)], 9), rng, 1.5, 70); inside = area(size, front)
    every = np.maximum.reduce([inside, line_mask(size, front, 12)] + [area(size, t) for t in tails] + [line_mask(size, t, 12) for t in tails])
    fall = np.roll(blur(every, 5), 7, 0); s.put((40, 30, 40), fall * 0.34)
    for t, f in zip(tails, folds):
        s.put(strokes(size, rng, -30, 12, 0.74), area(size, t)).put(CHARCOAL, line(size, t + t[1:6], 11, rng, 2, 1)).put(INK, area(size, f))
    s.put(strokes(size, rng, -38, 13, 0.96), inside).put(CHARCOAL, line(size, front + front[1:10], 12, rng, 2, 1.1)).save(OUT / "Ribbon.png")


def star():
    """The stars of the select screen, but bigger, rounder and cut out."""
    rng = np.random.default_rng(43); n = 400; size = (n, n); c = n / 2; tips = []
    for i in range(10):
        r = (152 if i % 2 == 0 else 93) + rng.normal(0, 3); a = -math.pi / 2 + i * math.pi / 5 + rng.normal(0, 0.025)
        tips.append((c + math.cos(a) * r, c + 8 + math.sin(a) * r))
    edge = rounded(tips, 16); inside = area(size, edge)
    s = cut_out(Sheet(n, n), np.maximum(inside, line_mask(size, edge, 19)), 15, 0.38)
    s.put(coloured(size, (255, 212, 52), rng, 52, 13, 0.8), inside)
    shade = np.clip(inside - np.roll(inside, (-24, -20), (0, 1)), 0, 1)
    s.put(coloured(size, (255, 160, 34), rng, 52, 11, 0.5), blur(shade, 4) * inside * 0.85)
    s.put((255, 250, 205), line(size, straight((c - 46, c - 46), (c - 66, c - 28)), 12, rng, 1, 0.6) * 0.9)
    s.put(CHARCOAL, line(size, edge + edge[1:10], 19, rng, 2, 1.4)).save(OUT / "Star.png")


def sticker(name, pad=32):
    """A hero cut out of paper: the same drawing with a rim around it."""
    hero = Image.open(ART / "Heroes" / (name + ".png")).convert("RGBA"); big = Image.new("RGBA", (hero.width + 2 * pad, hero.height + 2 * pad)); big.paste(hero, (pad, pad))
    px = np.asarray(big, float); alpha = px[..., 3] / 255
    cut_out(Sheet(big.width, big.height), np.where(alpha > 0.35, alpha, 0), 15, 0.38).put(px[..., :3], alpha).save(OUT / (name + ".png"))


if __name__ == "__main__":
    jobs = [(level_one,), (clear,), (ruler,), (score_card,), (burst,), (ribbon,), (star,)] + [(sticker, n) for n in ("SunflowerDragon", "Unicorny", "Potato", "FireIceKiwi")]
    with ProcessPoolExecutor(4) as pool:
        for job in [pool.submit(*j) for j in jobs]:
            job.result()
