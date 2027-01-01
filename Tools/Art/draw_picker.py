#!/usr/bin/env python3
"""Draws the character select screen: cut-out panels, doodled stars and arrows, its words, and the game's own lettering.

What gets a player's colour in the game is drawn in white and grey, so the game can tint it.
Needs Python 3 with numpy and Pillow. Takes about half a minute:  python3 Tools/Art/draw_picker.py
"""
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from crayon import CHARCOAL, CREAM, INK, Sheet, area, blur, coloured, contours, letter, line, line_mask, shaky, simpler, straight, write_font

PROJECT = Path(__file__).resolve().parents[2] / "Assets/_Project"
ART = PROJECT / "Art"
RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE = (240, 92, 86), (249, 150, 62), (253, 205, 66), (112, 192, 88), (88, 160, 234), (166, 118, 220)

# The size of a panel in the game, how far its top leans to the right, and the room around it for the paper rim. Also in PickerView.cs.
WIDE, HIGH, LEAN, ROOM = 400, 760, 130, 30
SHARP = 1.5  # Pixels per unit, for big screens.


def rounded(corners, r, step=7):
    """A shape with soft corners, as one line that ends where it began."""
    out = []; n = len(corners)
    for i in range(n):
        a, b, c = (np.array(corners[(i + k) % n], float) for k in (-1, 0, 1))
        p = b + (a - b) / np.linalg.norm(a - b) * r; q = b + (c - b) / np.linalg.norm(c - b) * r
        out += [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q) for t in np.linspace(0, 1, 9)]
    dense = []
    for a, b in zip(out, out[1:] + out[:1]):
        k = max(1, int(math.dist(a, b) / step)); dense += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(k)]
    return dense + dense[:1]


def hatched(mask, rng, low):
    """Light strokes inside a panel."""
    h, w = mask.shape; y, x = np.mgrid[0:h, 0:w]
    def noise(grain):
        small = rng.random((max(2, h // grain), max(2, w // grain))) * 255
        return np.asarray(Image.fromarray(small.astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255
    stroke = 0.5 + 0.5 * np.sin((x * 0.55 + y * 0.83 + noise(90) * 26) * 0.42)
    return np.dstack([(1 - (1 - low) * (0.55 * stroke + 0.45 * noise(3))) * 255] * 3)


def cut_out(sheet, mask, rim, shadow=0.34):
    """Cream paper left around a drawing that was cut out with scissors, and the shadow under it."""
    wide = np.clip((blur(mask, rim * 0.62) - 0.06) * 24, 0, 1)
    fall = np.roll(blur(wide, rim * 0.45), (int(rim * 0.55), int(rim * 0.25)), (0, 1))
    return sheet.put((40, 30, 40), np.clip(fall * shadow - 0.006, 0, 1)).put(CREAM, wide)


def panels():
    rng = np.random.default_rng(11); k = SHARP
    w, h = int((WIDE + LEAN + 2 * ROOM) * k), int((HIGH + 2 * ROOM) * k)
    def at(x, up):
        return ((ROOM + x + up / HIGH * LEAN) * k, (ROOM + HIGH - up) * k)
    edge = shaky(rounded([at(0, 0), at(WIDE, 0), at(WIDE, HIGH), at(0, HIGH)], 40 * k), rng, 2.0, 80); edge[-1] = edge[0]
    whole = area((h, w), edge)
    Sheet(w, h).put(hatched(whole, rng, 0.90), whole).save(ART / "Hud/PickPanel.png")
    low = area((h, w), shaky(straight(at(-20, -20), at(WIDE + 20, -20), at(WIDE + 20, 334), at(-20, 266), at(-20, -20)), rng, 2.2, 30))
    Sheet(w, h).put(hatched(whole, rng, 0.84), np.minimum(low, whole)).save(ART / "Hud/PickBase.png")
    # Around it once, and a little further than where it began, the way one closes a shape by hand.
    extra = [(x + 1.5 * i * 0.10, y + 2.2 * i * 0.10) for i, (x, y) in enumerate(edge[:26])]
    wax = line((h, w), edge + extra, 13 * k, rng, 2, 1.5, 0.95)
    Sheet(w, h).put(CHARCOAL, wax).save(ART / "Hud/PickFrame.png")
    cut_out(Sheet(w, h), np.maximum(whole, line_mask((h, w), edge, 13 * k)), 15 * k).save(ART / "Hud/PickRim.png")
    # An empty seat is only sketched: dashes, all the way round.
    dashes = np.zeros((h, w)); i = 0
    while i < len(edge) - 4:
        n = int(rng.integers(7, 10)); dashes = np.maximum(dashes, line((h, w), edge[i:i + n], 9 * k, rng, 1, 1.0, 0.95)); i += n + 5
    Sheet(w, h).put((255, 255, 255), dashes).save(ART / "Hud/PickSketch.png")


def stars():
    for n in range(3):
        rng = np.random.default_rng(40 + n); size = 200; c = size / 2; tilt = math.radians((-7, 5, -2)[n])
        tips = []
        for i in range(10):
            r = (86 if i % 2 == 0 else 45) + rng.normal(0, 2.6); a = -math.pi / 2 + tilt + i * math.pi / 5 + rng.normal(0, 0.035)
            tips.append((c + math.cos(a) * r, c + 5 + math.sin(a) * r))
        edge = []
        for i in range(10):  # The sides bulge a little and the points are round, like a star by a child who has practised.
            a, b = np.array(tips[i]), np.array(tips[(i + 1) % 10]); out = (a + b) / 2 - c; out = out / np.linalg.norm(out) * 3.5
            edge += [tuple(a + (b - a) * t + out * math.sin(math.pi * t)) for t in np.arange(8) / 8]
        inside = area((size, size), edge); loop = edge + edge[:5]
        s = Sheet(size, size)
        s.put(coloured((size, size), (255, 214, 48), rng, 52 + n * 9, 8, 0.85), inside)
        # Orange goes in the shade, and a stroke along every arm, like in the sunflower's petals.
        shade = np.roll(inside, (-15, -13), (0, 1)); shade = np.clip(inside - shade, 0, 1)
        s.put(coloured((size, size), (255, 158, 30), rng, 52 + n * 9, 7, 0.5), blur(shade, 2.5) * inside * 0.85)
        for i in range(0, 10, 2):
            a = np.array(tips[i]) - c; p = [tuple(c + a * t) for t in np.linspace(0.22, 0.52, 6)]
            s.put((255, 158, 30), line((size, size), p, 7, rng, 1, 0.8) * 0.75)
        s.put((255, 250, 205), line((size, size), straight((c - 17, c - 22), (c - 27, c - 5)), 8, rng, 1, 0.5) * 0.9)
        s.put(CHARCOAL, line((size, size), loop, 12.5, rng, 2, 1.3, 0.8))
        s.save(ART / f"Hud/PickStar{n + 1}.png")
        Sheet(size, size).put((255, 255, 255), line((size, size), loop, 9, rng, 2, 1.8, 0.8)).save(ART / f"Hud/PickStarEmpty{n + 1}.png")


def arrow():
    """A triangle that points to the right, coloured in like the stars."""
    rng = np.random.default_rng(5); size = (180, 180)
    edge = shaky(rounded([(50, 32), (143, 90), (50, 148)], 13), rng, 1.5, 45); edge[-1] = edge[0]
    inside = area(size, edge); s = Sheet(180, 180)
    cut_out(s, np.maximum(inside, line_mask(size, edge, 13)), 9, 0.3)
    s.put(coloured(size, (255, 214, 48), rng, 58, 8, 0.85), inside)
    shade = np.clip(inside - np.roll(inside, (-17, -5), (0, 1)), 0, 1)
    s.put(coloured(size, (255, 158, 30), rng, 58, 7, 0.5), blur(shade, 2.5) * inside * 0.85)
    s.put((255, 250, 205), line(size, straight((66, 62), (66, 84)), 8, rng, 1, 0.5) * 0.9)
    s.put(CHARCOAL, line(size, edge + edge[1:9], 12.5, rng, 2, 1.2, 0.8))
    s.save(ART / "Hud/PickArrow.png")


def paper(name, wide, high, color, width, seed, k=2.0, rim=8):
    """A piece of coloured paper with a crayon line around it, cut out. Wide and high without the room around it, which is 16."""
    rng = np.random.default_rng(seed); room = 16; w, h = int((wide + 2 * room) * k), int((high + 2 * room) * k)
    a, b, c, d = room * k, room * k, (room + wide) * k, (room + high) * k
    edge = shaky(rounded([(a, b), (c, b + 2), (c - 2, d), (a + 3, d - 2)], min(18, high * 0.3) * k), rng, 1.4, 60); edge[-1] = edge[0]
    s = Sheet(w, h); inside = area((h, w), edge)
    cut_out(s, np.maximum(inside, line_mask((h, w), edge, width * k)), rim * k)
    s.put(coloured((h, w), color, rng, 24, 11, 0.45, 0.5), inside).put(CHARCOAL, line((h, w), edge + edge[1:10], width * k, rng, 2, 1.1))
    s.save(ART / f"Hud/{name}.png")


def words(text, high, thick, seed, colors, gap=10, bounce=3.0, tinted=False):
    """Big letters like the logo's. Returns the coloured letters and what is behind them as two pictures of the same size."""
    rng = np.random.default_rng(seed); k = high / 100; pad = 60 * k; x = pad + thick * k / 2; laid = []
    for c in text:
        if c == " ":
            x += 42 * k; laid.append(None); continue
        strokes, wide = letter(c, rng, 3.0, 0.9); up = rng.normal(0, bounce)
        laid.append([[(x + px * k, pad + (100 - py + up) * k + thick * k / 2) for px, py in s] for s in strokes])
        x += (wide + thick + gap) * k
    size = (int(high + thick * k + 2 * pad), int(x - (thick / 2 + gap) * k + pad)); front = Sheet(size[1], size[0]); back = Sheet(size[1], size[0])
    def around(strokes, width):
        m = np.zeros(size)
        for s in strokes:
            m = np.maximum(m, line_mask(size, s, width * k))
        return m
    every = [s for l in laid if l for s in l]; ink = around(every, thick + 15)
    cut_out(back, ink, 13 * k, 0.38); 
    if not tinted:
        back.put(INK, tooth_edge(ink, rng, k))
    n = 0
    for l in laid:
        if l is None:
            continue
        # Each letter covers a bit of the one before it, outline and all.
        front.put(INK, tooth_edge(around(l, thick + 15), rng, k))
        inside = tooth_edge(around(l, thick), rng, k); color = coloured(size, (0, 0, 0) if tinted else colors[n % len(colors)], rng, -48 + rng.normal(0, 8), 7.5 * k, 0.8); n += 1
        if tinted:  # A tint would colour the flecks too, so they are holes instead, and the paper behind shows.
            front.a *= 1 - inside; front.put((255, 255, 255), inside * (1 - color[..., 0] / 255))
        else:
            front.put(color, inside)
    return front, back


def tooth_edge(mask, rng, k):
    """Slightly uneven, as wax is, but without holes."""
    return np.clip((blur(mask, 1.5 * k) + 0.16 * blur(rng.normal(size=mask.shape), 1.3 * k) * 3 * k - 0.5) * 3.2 + 0.5, 0, 1) * (blur(mask, 1.5 * k) > 0.05)


def heading():
    front, back = words("CHOOSE YOUR CHARACTER!", 130, 25, 21, [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE], 13)
    back.put(front.rgb, front.a).save(ART / "Hud/PickHeading.png")
    front, back = words("READY!", 150, 27, 8, [], 13, 4.0, True)
    # The letters get the player's colour. Their ink stays ink, because it is nearly black already.
    front.save(ART / "Hud/PickReady.png"); back.save(ART / "Hud/PickReadyRim.png")


def lettering():
    """The letters as a font, so that names and buttons can be written with them. Small letters are capitals too, drawn a second time."""
    from crayon import LETTERS
    rng = np.random.default_rng(99); thick, k = 25, 3.2; unit = 6.0; pad = 24
    glyphs = [("\0", 420, []), (" \u00a0", 260, [])]
    for c in LETTERS:
        for form in ([c, c.lower()] if c.isalpha() else [c]):
            strokes, wide = letter(c, rng, 1.5, 1.0); w, h = int((wide + 2 * pad) * k), int((130 + 2 * pad) * k); field = np.zeros((h, w))
            for s in strokes:
                field = np.maximum(field, line((h, w), [((x + pad) * k, (115 + pad - y) * k) for x, y in s], thick * k, rng, 2, 1.0, 1.5))
            loops = []
            for l in contours(blur(field, 1.1)):
                p = np.array(l); size = abs(np.sum(p[:, 0] * np.roll(p[:, 1], 1) - p[:, 1] * np.roll(p[:, 0], 1))) / 2
                if size < 26:
                    continue  # Dust.
                p = simpler(l, 0.55)
                loops.append(np.column_stack([(p[:, 0] / k - pad + thick / 2 + 4) * unit, (115 + pad - p[:, 1] / k + thick / 2) * unit]))
            glyphs.append((form, (wide + thick + 8) * unit, loops))
    write_font(PROJECT / "Fonts/PencilCaseCrayon.ttf", "Pencil Case Crayon", glyphs, 1000, 830, 190)


def button(name, color, shine, strokes):
    """The same button as ButtonA.png, in another colour and with another letter."""
    k = 8; n = 130 * k
    img = Image.new("RGBA", (n, n)); d = ImageDraw.Draw(img)
    d.ellipse((5 * k, 5 * k, 125 * k, 125 * k), fill=INK + (255,))
    d.ellipse((13.5 * k, 13.5 * k, 116.5 * k, 116.5 * k), fill=color + (255,))
    d.arc((23 * k, 21 * k, 107 * k, 105 * k), 195, 262, fill=shine + (255,), width=int(6 * k))
    w = 13 * k
    for points in strokes:
        d.line([(x * k, y * k) for x, y in points], fill="white", width=w, joint="curve")
        for x, y in (points[0], points[-1]):
            d.ellipse((x * k - w / 2, y * k - w / 2, x * k + w / 2, y * k + w / 2), fill="white")
    img.resize((130, 130), Image.LANCZOS).save(ART / f"Title/{name}.png")


def button_b():
    def bowl(x, top, bottom, r):
        ry = (bottom - top) / 2; cy = (top + bottom) / 2
        return [(x + math.cos(a) * r, cy + math.sin(a) * ry) for a in np.linspace(-math.pi / 2, math.pi / 2, 40)]
    button("ButtonB", (226, 84, 76), (238, 200, 198), [[(48, 36), (48, 95)], [(48, 36)] + bowl(64, 36, 64, 16) + [(48, 64)], [(48, 64)] + bowl(67, 64, 95, 19) + [(48, 95)]])


if __name__ == "__main__":
    jobs = [(panels,), (heading,), (lettering,), (stars,), (arrow,), (button_b,), (paper, "PickStart", 520, 104, (255, 224, 120), 8, 31),
            (paper, "PickKey", 40, 40, (255, 251, 238), 5, 32, 2.5, 4), (paper, "PickKeyWide", 84, 40, (255, 251, 238), 5, 33, 2.5, 4)]
    with ProcessPoolExecutor(4) as pool:
        for job in [pool.submit(*j) for j in jobs]:
            job.result()
