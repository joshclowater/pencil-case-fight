#!/usr/bin/env python3
"""Draws the map of the school that is shown between two levels, on the photograph of a desk that Tools/Art/map/desk.py takes.

A place nobody has reached is only an outline in pencil. Reaching it colours it in, so every place is drawn twice from the same shapes: in pencil on the
sheet itself, and in crayon as a picture that the game lays over it stroke by stroke. Both are multiplied with the photographed paper, like real crayon.
Needs Python 3 with numpy and Pillow. Takes about a minute:  python3 Tools/Art/draw_map.py
"""
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from crayon import CHARCOAL, CREAM, INK, Sheet, area, blur, coloured, letter, line, line_mask, shaky, smooth, straight
from draw_picker import ART, BLUE, GREEN, ORANGE, PURPLE, RED, YELLOW, cut_out, rounded, words

HERE = Path(__file__).resolve().parent / "map"
OUT = ART / "Map"
# The same numbers as in desk.py and in MapView.cs: the photograph is larger than any screen, and its middle is the middle of the map.
# MORE is how much longer the sheet is than for three levels: 525 for every further one, and for the sign. The other things count from the middle of the first screen.
MORE = 525
WIDE, HIGH, K = 2560 + MORE, 1200, 1.5
# The middle of every drawing, from the middle of the map to the right and up. The same numbers as MapX and MapY of the levels in DefaultContent.cs.
PLACES = {"Place1": (-590, 165), "Place2": (-65, 178), "Place3": (460, 165)}
TOWER = (775 + MORE, 190)
ROOM = (440, 350)  # How much of the sheet one place may use.
PENCIL, WHITE, BROWN, SKIN = (128, 126, 134), (255, 255, 255), (176, 116, 66), (236, 190, 134)
GREY, DARK, TEAL, PINK, GOLD, LIME = (196, 200, 208), (70, 66, 82), (76, 164, 160), (244, 150, 176), (252, 200, 56), (160, 208, 98)


class Drawing:
    """Shapes and lines in canvas units, from the lower left corner, in the order in which they cover each other."""
    def __init__(self, w, h, seed):
        self.w, self.h, self.seed, self.todo = w, h, seed, []

    def fill(self, points, color, angle=35.0, outline=6.5, close=True):
        self.todo.append(("fill", points, color, angle, outline)); return self

    def line(self, points, color=CHARCOAL, width=6.0):
        self.todo.append(("line", points, color, 0, width)); return self

    def box(self, x0, y0, x1, y1, color, r=8, angle=35.0, outline=6.5):
        return self.fill(rounded([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], min(r, (x1 - x0) / 2.1, (y1 - y0) / 2.1), 9), color, angle, outline)

    def round(self, x, y, rx, ry, color, angle=35.0, outline=6.5):
        return self.fill([(x + math.cos(a) * rx, y + math.sin(a) * ry) for a in np.linspace(0, 2 * math.pi, 40)], color, angle, outline)

    def write(self, text, x, y, high, color, width, gap=8):
        rng = np.random.default_rng(self.seed + 7); k = high / 100
        for c in text:
            if c == " ": x += 40 * k; continue
            strokes, wide = letter(c, rng, 3, 1.0)
            for s in strokes: self.line([(x + px * k, y + py * k) for px, py in s], color, width)
            x += wide * k + width + gap * k
        return self

    def paint(self, pencil, k=K):
        """The picture as colours to multiply the paper with, and where there is anything at all."""
        rng = np.random.default_rng(self.seed); size = (int(self.h * k), int(self.w * k)); s = Sheet(size[1], size[0]); s.rgb[:] = 255
        at = lambda ps: [(x * k, (self.h - y) * k) for x, y in ps]
        for kind, points, color, angle, width in self.todo:
            p = at(points)
            if kind == "fill":
                edge = shaky(p, rng, 1.0 * k, 46 * k); edge[-1] = edge[0]; inside = area(size, edge)
                if pencil: s.put(WHITE, inside)
                else: s.put(WHITE, inside).put(coloured(size, color, rng, angle + rng.normal(0, 5), 6.5 * k, 0.75), inside * 0.96)
                if width > 0: s.put(PENCIL if pencil else CHARCOAL, line(size, edge + edge[1:6], (3.0 if pencil else width) * k, rng, 1 if pencil else 2, 0.8 * k, 1.0) * (0.75 if pencil else 1))
            elif pencil:
                if color != WHITE: s.put(PENCIL, line(size, shaky(p, rng, 0.5 * k, 30 * k), 2.6 * k, rng, 1, 0.5 * k) * 0.7)
                else: s.put(PENCIL, line(size, p, 2.4 * k, rng, 1, 0.4 * k) * 0.45)
            else: s.put(color, line(size, shaky(p, rng, 0.5 * k, 30 * k), width * k, rng, 2, 0.7 * k))
        return s.rgb * s.a[..., None] + 255 * (1 - s.a[..., None]), s.a


# ---- The places ----

def classroom():
    d = Drawing(*ROOM, 101)
    d.box(52, 150, 388, 336, BROWN, 12, 10).box(68, 165, 372, 321, (82, 146, 104), 6, 30, 5)
    d.write("ABC", 92, 244, 52, WHITE, 6.5, 14).line(smooth([(262, 268), (276, 296), (300, 300), (318, 282), (312, 256), (288, 246), (266, 258)], True), WHITE, 5)
    d.line(straight((92, 214), (182, 214)), WHITE, 4.5).line(straight((92, 196), (150, 196)), WHITE, 4.5)
    for a in range(8):
        q = a * math.pi / 4 + 0.2; d.line(straight((290 + math.cos(q) * 40, 274 + math.sin(q) * 38), (290 + math.cos(q) * 56, 274 + math.sin(q) * 52)), WHITE, 4.5)
    d.box(210, 142, 262, 156, (250, 246, 236), 5, 0, 4.5)
    # The teacher's desk, with what stands on it.
    d.box(46, 14, 78, 98, ORANGE, 5, 80).box(362, 14, 394, 98, ORANGE, 5, 80).box(232, 34, 366, 98, (244, 170, 96), 6, 8).line(straight((282, 66), (316, 66)), CHARCOAL, 7)
    d.box(24, 92, 416, 122, (246, 176, 92), 10, 4)
    d.box(66, 120, 176, 146, RED, 6, 5).box(78, 144, 168, 167, BLUE, 6, 5).box(70, 165, 160, 187, YELLOW, 6, 5)
    d.line(straight((84, 125), (84, 141)), (250, 246, 236), 5).line(straight((96, 149), (96, 162)), (250, 246, 236), 5)
    for x, top, c, lean in ((300, 212, YELLOW, -12), (318, 224, RED, 2), (336, 208, GREEN, 14)):
        d.fill([(x - 7, 150), (x + 7, 150), (x + lean + 7, top), (x + lean, top + 16), (x + lean - 7, top), (x - 7, 150)], c, 80, 5)
    d.box(290, 119, 346, 172, (150, 200, 232), 9, 60)
    d.fill(smooth([(222, 122), (200, 130), (194, 152), (206, 170), (224, 166), (242, 170), (254, 152), (248, 130), (232, 122)], True), RED, 50).line(smooth([(224, 166), (226, 178), (234, 188)]), BROWN, 6)
    d.fill(smooth([(232, 180), (248, 190), (262, 182), (248, 174)], True), GREEN, 20, 4.5)
    return d


def hallway():
    d = Drawing(*ROOM, 202)
    d.line(straight((16, 20), (424, 20)), CHARCOAL, 6)
    for i, c in enumerate((BLUE, YELLOW, RED)):
        x = 30 + i * 92; d.box(x, 20, x + 92, 286, c, 6, 84)
        for n in range(3): d.line(straight((x + 26, 258 - n * 15), (x + 66, 258 - n * 15)), CHARCOAL, 5)
        d.box(x + 68, 128, x + 79, 166, GREY, 4, 0, 4.5)
        d.box(x + 30, 188, x + 62, 206, (250, 246, 236), 3, 0, 4)
    # The last one is open, and somebody's things are falling out.
    d.box(306, 20, 398, 286, DARK, 6, 20).line(straight((312, 214), (392, 214)), GREY, 7)
    d.round(338, 236, 17, 17, ORANGE, 20, 5).line(smooth([(322, 240), (338, 232), (354, 240)]), CHARCOAL, 3.5)
    d.box(362, 218, 384, 262, GREEN, 4, 84, 5)
    d.fill(smooth([(318, 40), (314, 90), (322, 142), (350, 160), (378, 142), (386, 90), (382, 40), (350, 32)], True), PURPLE, 60).box(330, 52, 370, 92, (196, 150, 236), 8, 10, 5).line(smooth([(336, 156), (350, 178), (364, 156)]), CHARCOAL, 6)
    d.fill([(398, 20), (430, 6), (430, 300), (398, 286), (398, 20)], GREEN, 84).line(straight((408, 262), (421, 265)), CHARCOAL, 4).line(straight((408, 248), (421, 251)), CHARCOAL, 4)
    # On top: what was won, and a ball that nobody can reach.
    d.fill([(92, 318), (88, 342), (148, 342), (144, 318), (128, 306), (108, 306), (92, 318)], GOLD, 40).box(112, 292, 124, 308, GOLD, 2, 0, 5).box(94, 284, 142, 296, BROWN, 3, 0, 5)
    d.line(smooth([(90, 336), (74, 334), (78, 316), (98, 314)]), CHARCOAL, 5).line(smooth([(146, 336), (162, 334), (158, 316), (138, 314)]), CHARCOAL, 5)
    d.round(232, 310, 25, 25, (196, 226, 90), 30).line(smooth([(214, 326), (226, 312), (216, 294)]), WHITE, 5).line(smooth([(250, 326), (240, 310), (248, 294)]), WHITE, 5)
    return d


def cafeteria():
    d = Drawing(*ROOM, 303)
    # A sign on two strings.
    d.line(straight((142, 346), (158, 322)), CHARCOAL, 4.5).line(straight((300, 346), (284, 322)), CHARCOAL, 4.5)
    d.box(112, 252, 330, 326, (255, 238, 170), 12, 20).write("LUNCH", 134, 268, 42, RED, 9, 10)
    # A table with a checked cloth.
    d.box(58, 8, 84, 70, GREY, 4, 80).box(356, 8, 382, 70, GREY, 4, 80)
    cloth = [(18, 128), (422, 128), (432, 62), (396, 52), (360, 64), (324, 52), (288, 64), (252, 52), (216, 64), (180, 52), (144, 64), (108, 52), (72, 64), (36, 52), (8, 62), (18, 128)]
    d.fill(cloth, (252, 248, 240), 0)
    for row in range(2):
        for i in range(8):
            x = 22 + i * 51 + (25 if row else 0)
            if x + 24 < 424: d.box(x, 98 - row * 28, x + 25, 124 - row * 28, (236, 88, 84), 2, 30, 0)
    d.line(cloth, CHARCOAL, 6.5)
    # Today: soup, pizza, milk and an apple.
    d.box(36, 122, 404, 140, TEAL, 8, 4)
    d.fill([(58, 176), (168, 176), (152, 144), (128, 136), (98, 136), (74, 144), (58, 176)], BLUE, 20).round(113, 177, 55, 11, ORANGE, 0, 5.5)
    for x in (92, 116, 140): d.line(smooth([(x, 196), (x - 9, 208), (x + 7, 222), (x - 2, 238)]), GREY, 5)
    d.fill([(184, 142), (282, 142), (238, 228), (184, 142)], YELLOW, 70).fill(rounded([(178, 134), (288, 134), (288, 152), (178, 152)], 8, 9), (226, 150, 82), 5)
    for x, y in ((214, 166), (246, 164), (234, 194)): d.round(x, y, 10, 9, RED, 30, 4)
    d.fill([(306, 138), (360, 138), (360, 200), (346, 226), (320, 226), (306, 200), (306, 138)], (250, 250, 252), 80).box(306, 150, 360, 182, BLUE, 2, 10, 5).line(straight((306, 200), (360, 200)), CHARCOAL, 5).box(318, 222, 348, 238, (250, 250, 252), 3, 0, 5)
    d.round(385, 158, 17, 18, GREEN, 40, 5.5).line(straight((386, 176), (390, 188)), BROWN, 5)
    return d


def tower():
    """Where the one behind all this lives. It is not finished: nobody has dared to colour it in."""
    d = Drawing(300, 420, 404)
    d.fill([(96, 30), (204, 30), (194, 232), (106, 232), (96, 30)], GREY, 80)
    for y in (70, 116, 160, 206): d.line(straight((104, y), (196, y + 2)), CHARCOAL, 4)
    for x, y in ((132, 50), (168, 92), (130, 138), (166, 184)): d.line(straight((x, y - 18), (x, y + 20)), CHARCOAL, 4)
    d.fill([(126, 30), (126, 76), (150, 94), (174, 76), (174, 30), (126, 30)], DARK, 30).line(straight((150, 32), (150, 88)), CHARCOAL, 4)
    # A wizard's hat for a roof.
    d.fill(smooth([(66, 226), (110, 238), (190, 238), (236, 228), (196, 250), (172, 318), (196, 372), (236, 352), (202, 396), (160, 384), (126, 318), (104, 250)], True), PURPLE, 60)
    return d


def scribble(size, rng, cx, cy, rx, ry, turns, k=K):
    """The Scribble Wizard has been here: round and round in black."""
    a = np.linspace(0, turns * 2 * math.pi, int(turns * 30)); loops = [(0.62 + 0.20 * math.sin(q * 0.31 + 1) + 0.12 * math.sin(q * 1.618), q) for q in a]
    return line(size, [((cx + (math.cos(q) * g + 0.22 * math.cos(q * 0.23)) * rx) * k, (cy + (math.sin(q) * g + 0.22 * math.sin(q * 0.29 + 2)) * ry) * k) for g, q in loops], 6 * k, rng, 2, 1.0 * k)


# ---- The sheet ----

def sheet():
    photo = np.minimum(np.asarray(Image.open(HERE / "Desk.jpg").convert("RGB"), float) * 1.035, 255); h, w = photo.shape[:2]
    assert (w, h) == (int(WIDE * K), int(HIGH * K)), "take the whole photograph with desk.py, without quick"
    def corner(x, y, d): return int(round((1280 + x - d.w / 2) * K)), int(round((HIGH / 2 - y - d.h / 2) * K))
    def press(onto, d, x, y, rgb, much=1.0):
        a, b = corner(x, y, d); part = onto[b:b + rgb.shape[0], a:a + rgb.shape[1]]
        part *= 1 - much * (1 - rgb[:part.shape[0], :part.shape[1]] / 255)
    for d, x, y in doodles(): press(photo, d, x, y, d.paint(False)[0], 0.80)
    t = tower(); rgb, _ = t.paint(True); press(photo, t, *TOWER, rgb)
    for name, draw in zip(PLACES, (classroom, hallway, cafeteria)):
        d = draw(); x, y = PLACES[name]; done = photo.copy(); colour, there = d.paint(False); press(done, d, x, y, colour); press(photo, d, x, y, d.paint(True)[0])
        # Soft around the drawing, so that the paper under it and the paper in it are the same paper.
        a, b = corner(x, y, d); mask = np.clip(blur((there > 0.02).astype(float), 5 * K) * 4, 0, 1); part = done[b:b + mask.shape[0], a:a + mask.shape[1]]
        OUT.mkdir(parents=True, exist_ok=True); Image.fromarray(np.dstack([part, mask * 255]).round().clip(0, 255).astype(np.uint8)).save(OUT / (name + ".png"), optimize=True)
        print(name, mask.shape[1], "x", mask.shape[0])
    Image.fromarray(photo.round().clip(0, 255).astype(np.uint8)).save(OUT / "Sheet.jpg", quality=92); print("Sheet", w, "x", h)


def doodles():
    """What else a child puts on a map: weather, flowers, and a paper plane."""
    def flower(seed, c):
        d = Drawing(90, 120, seed); d.line(smooth([(45, 8), (42, 36), (45, 62)]), GREEN, 6).fill(smooth([(43, 24), (62, 40), (72, 34), (60, 20)], True), LIME, 20, 4)
        for i in range(5):
            a = i * 2 * math.pi / 5 + 0.3; d.round(45 + math.cos(a) * 17, 82 + math.sin(a) * 17, 13, 13, c, 30, 4.5)
        return d.round(45, 82, 11, 11, YELLOW, 30, 4.5)
    def cloud(seed):
        return Drawing(190, 100, seed).fill(smooth([(20, 30), (14, 50), (34, 64), (54, 62), (72, 84), (104, 84), (122, 66), (150, 70), (172, 52), (166, 30), (130, 24), (60, 24)], True), (190, 220, 244), 20, 5)
    plane = Drawing(330, 120, 515).fill([(250, 62), (322, 96), (286, 40), (274, 56), (250, 62)], (250, 248, 240), 20, 5).line(straight((274, 56), (322, 96)), CHARCOAL, 4)
    for i in range(11):
        t0, t1 = i / 11, (i + 0.55) / 11; q = lambda t: (12 + 232 * t, 58 + 30 * math.sin(t * 7.0) * (1 - t * 0.5)); plane.line([q(t0), q((t0 + t1) / 2), q(t1)], PENCIL, 4)
    heart = Drawing(80, 76, 516).fill(smooth([(40, 10), (12, 40), (16, 62), (34, 62), (40, 50), (48, 63), (66, 60), (68, 40)], True), PINK, 30, 5)
    return [(cloud(511), -500, 420), (flower(513, PINK), -835, 60), (flower(514, BLUE), 205, 5), (flower(517, ORANGE), -335, 10), (plane, 1000, 425), (heart, -828, 190)]


# ---- What lies on the sheet ----

def sticker(d, name, rim=11, more=18, k=2.0):
    """Cut out, with its rim and shadow."""
    rgb, there = d.paint(False, k); pad = int(more * k); there = np.pad(there, pad); rgb = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), constant_values=255)
    s = cut_out(Sheet(there.shape[1], there.shape[0]), np.clip(there * 1.4, 0, 1), rim * k, 0.36); s.put(rgb, np.clip(there * 1.4, 0, 1)).save(OUT / (name + ".png"))
    return there


def missing(there, name, k=2.0):
    """Only dashes where the sticker belongs, like an empty place in an album."""
    from crayon import contours
    small = Image.fromarray((blur(there, 5 * k).clip(0, 1) * 255).astype(np.uint8)); q = 3; field = np.asarray(small.resize((small.width // q, small.height // q), Image.BOX), float) / 255
    loop = max(contours(field, 0.25), key=len); p = [(x * q, y * q) for x, y in loop]; rng = np.random.default_rng(6); wax = np.zeros(there.shape); far = np.cumsum([0] + [math.dist(a, b) for a, b in zip(p, p[1:])]); dash = far[-1] / max(6, round(far[-1] / (30 * k)))
    n = 0
    while n * dash < far[-1]:
        part = [c for c, f in zip(p, far) if n * dash <= f <= (n + 0.58) * dash]; n += 1
        if len(part) > 2: wax = np.maximum(wax, line(there.shape, part, 5.5 * k, rng, 1, 0.6 * k))
    Sheet(there.shape[1], there.shape[0]).put((150, 140, 136), wax).save(OUT / (name + ".png"))


def sign():
    """A barrier over the path, where the next level will be."""
    d = Drawing(380, 300, 707); wood, pale = (206, 150, 92), (236, 190, 128)
    for x in (70, 290): d.box(x, 10, x + 24, 150, wood, 5, 84).fill([(x - 30, 8), (x + 54, 8), (x + 44, 30), (x - 20, 30), (x - 30, 8)], wood, 5)
    d.box(14, 54, 366, 102, (250, 248, 240), 8, 0, 0)
    for i in range(7):
        x = 14 + i * 51; d.fill([(max(14, x), 54), (min(366, x + 26), 54), (min(366, x + 48), 102), (max(14, x + 22), 102), (max(14, x), 54)], RED, 30, 0)
    d.line(rounded([(14, 54), (366, 54), (366, 102), (14, 102)], 8), CHARCOAL, 7)
    d.fill([(24, 126), (356, 120), (362, 282), (18, 288), (24, 126)], pale, 4, 8).line(straight((28, 205), (60, 204)), BROWN, 3.5).line(straight((322, 203), (354, 202)), BROWN, 3.5)
    for x, y in ((40, 272), (342, 268), (42, 142), (340, 138)): d.round(x, y, 5, 5, GREY, 0, 4)
    d.write("COMING", 72, 214, 50, RED, 10, 9).write("SOON!", 102, 141, 50, BLUE, 10, 9)
    sticker(d, "Sign", 9)


def treasures(which):
    if which == 1:
        d = Drawing(250, 130, 601)
        for x, c, lean in ((66, YELLOW, -6), (104, RED, 4), (140, GREEN, -3), (176, BLUE, 7)): d.fill([(x - 8, 70), (x + 8, 70), (x + lean + 8, 104), (x + lean, 121), (x + lean - 8, 104), (x - 8, 70)], c, 80, 5.5)
        d.box(14, 12, 236, 88, TEAL, 24, 12, 7).line(smooth([(24, 72), (80, 76), (160, 75), (226, 72)]), (244, 226, 140), 6).line(straight((206, 73), (212, 56)), GOLD, 7)
        for x, c in ((62, YELLOW), (122, PINK), (182, ORANGE)):
            tips = [(x + math.cos(math.pi / 2 + i * math.pi / 5) * (17 if i % 2 == 0 else 8), 40 + math.sin(math.pi / 2 + i * math.pi / 5) * (17 if i % 2 == 0 else 8)) for i in range(10)]; d.fill(tips + tips[:1], c, 30, 4)
    elif which == 2:
        d = Drawing(250, 130, 602); d.line(smooth([(34, 66), (8, 92), (22, 120), (60, 116), (52, 84)]), RED, 8).box(28, 14, 238, 98, GOLD, 14, 24, 7).box(42, 27, 224, 85, (255, 226, 120), 8, 24, 4)
        d.round(52, 74, 6, 6, (120, 90, 60), 0, 3).write("HALL", 72, 59, 20, (120, 78, 40), 5, 6).write("PASS", 130, 33, 20, (120, 78, 40), 5, 6)
    else:
        d = Drawing(250, 130, 603)
        bowl = smooth([(146, 50), (164, 34), (190, 30), (206, 34)]) + [(240, 38), (241, 47), (214, 50), (214, 57), (244, 58), (244, 67), (214, 68), (214, 75), (241, 78), (240, 87)] + smooth([(206, 91), (190, 95), (164, 90), (146, 74)]) + [(146, 50)]
        d.box(12, 48, 166, 74, GOLD, 12, 10, 7).fill(bowl, GOLD, 30, 7).line(smooth([(172, 54), (188, 46), (204, 48)]), (255, 244, 190), 6).line(straight((32, 64), (110, 65)), (255, 244, 190), 5)
    missing(sticker(d, "Treasure%d" % which), "Missing%d" % which)


def boss(which):
    """The boss as a sticker, and as a shape in black crayon for as long as nobody has beaten him."""
    im = Image.open(ART / "Enemies" / (("Boss", "HallMonitor", "KingMegaMelt")[which - 1] + ".png")).convert("RGBA"); im.thumbnail((620, 620), Image.LANCZOS); pad = 34; big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad)); big.paste(im, (pad, pad))
    px = np.asarray(big, float); alpha = px[..., 3] / 255; size = alpha.shape; rng = np.random.default_rng(70 + which); solid = np.where(alpha > 0.3, alpha, 0)
    cut_out(Sheet(size[1], size[0]), solid, 15, 0.38).put(px[..., :3], alpha).save(OUT / ("Boss%d.png" % which))
    s = cut_out(Sheet(size[1], size[0]), solid, 15, 0.38).put(coloured(size, (62, 56, 74), rng, -40, 13, 0.55), solid); low = blur(solid, 7)
    s.put(INK, np.clip((solid - low) * 3, 0, 1) * solid)
    ys, xs = np.nonzero(solid > 0.5); cx, cy, k = (xs.min() + xs.max()) / 2, ys.min() + (ys.max() - ys.min()) * 0.50, 2.1
    for stroke in letter("?", rng, 1, 0.5)[0]: s.put((255, 232, 130), line(size, [(cx + (x - 28) * k, cy - (y - 50) * k) for x, y in stroke], 34, rng, 2, 1.5))
    s.save(OUT / ("Mystery%d.png" % which))


def dashes():
    """One step of the path, in crayon and in pencil, and the spot where everybody stands."""
    rng = np.random.default_rng(81); size = (64, 128)
    Sheet(128, 64).put(INK, line(size, straight((26, 33), (102, 31)), 30, rng, 2, 1.0)).put(coloured(size, BLUE, rng, 10, 9, 0.7), line(size, straight((28, 33), (100, 31)), 19, rng, 2, 0.8)).save(OUT / "Step.png")
    Sheet(128, 64).put(PENCIL, line(size, straight((28, 32), (100, 32)), 8, rng, 2, 1.0) * 0.8).save(OUT / "StepPencil.png")
    size = (150, 420); ring = [(210 + math.cos(a) * 182, 75 + math.sin(a) * 52) for a in np.linspace(0.3, 2 * math.pi + 0.55, 60)]
    Sheet(420, 150).put(coloured(size, YELLOW, rng, 20, 12, 0.8), area(size, ring) * 0.9).put(CHARCOAL, line(size, ring, 11, rng, 2, 1.2)).save(OUT / "Spot.png")
    size = (600, 720); s = Sheet(720, 600)
    for color, rx, ry, turns in (((150, 104, 196), 150, 118, 15), (DARK, 143, 112, 11)): s.put(color, scribble(size, rng, 180, 150, rx, ry, turns, 2))
    assert max(s.a[0].max(), s.a[-1].max(), s.a[:, 0].max(), s.a[:, -1].max()) < 0.02, "the scribble is cut off"
    s.save(OUT / "Scribble.png")


def card():
    """An index card for what is known about a place, and the frame of a photograph."""
    rng = np.random.default_rng(91); k = 1.5; w, h = int(1240 * k), int(330 * k); size = (h, w); m = 18 * k
    edge = shaky(rounded([(m, m), (w - m, m + 2), (w - m - 2, h - m - 6), (m + 2, h - m - 4)], 16 * k), rng, 1.2, 80); edge[-1] = edge[0]; inside = area(size, edge); s = Sheet(w, h)
    cut_out(s, inside, 5 * k, 0.5).put((255, 252, 242), inside); y = np.arange(h)[:, None] / k
    rules = np.zeros(size)
    for at in (104, 156, 208, 260): rules = np.maximum(rules, np.clip(1.2 - np.abs(y - at), 0, 1) * np.ones(size))
    s.put((150, 190, 226), rules * inside * 0.55).put((236, 120, 120), np.clip(1.4 - np.abs(y - 100), 0, 1) * np.ones(size) * inside * 0.7).save(OUT / "Card.png")
    w, h = int(440 * k), int(300 * k); size = (h, w); m = 16 * k; s = Sheet(w, h); inside = area(size, straight((m, m), (w - m, m), (w - m, h - m), (m, h - m), (m, m))); hole = area(size, straight((m + 13 * k, m + 13 * k), (w - m - 13 * k, m + 13 * k), (w - m - 13 * k, h - m - 34 * k), (m + 13 * k, h - m - 34 * k), (m + 13 * k, m + 13 * k)))
    fall = np.roll(blur(inside, 6 * k), (int(6 * k), int(3 * k)), (0, 1)); s.put((40, 30, 40), fall * 0.42).put((253, 251, 245), inside); s.a *= 1 - hole; s.save(OUT / "Frame.png")


def heading(text, name):
    front, back = words(text, 130, 25, 23, [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE], 13)
    back.put(front.rgb, front.a).save(OUT / (name + ".png"))


if __name__ == "__main__":
    jobs = [(sheet,), (sign,), (dashes,), (card,), (heading, "WHERE TO NEXT?", "Heading"), (heading, "YOU SAVED IT ALL!", "HeadingAll")] + [(treasures, i) for i in (1, 2, 3)] + [(boss, i) for i in (1, 2, 3)]
    if len(sys.argv) > 1: jobs = [j for j in jobs if j[0].__name__ in sys.argv[1:]]
    with ProcessPoolExecutor(6) as pool:
        for job in [pool.submit(*j) for j in jobs]: job.result()
