#!/usr/bin/env python3
"""Cuts the enemy drawings into layers, the way cut_parts.py does for the heroes.

    python3 Tools/Art/cut_enemies.py                  cuts Art/Enemies/*.png into Art/Characters
    python3 Tools/Art/cut_enemies.py Brute TaterTot   only does these
    python3 Tools/Art/cut_enemies.py --clean FOLDER   first takes the paper away from the scans found in FOLDER, named Grunt.jpg and so on

The tater tot and the spaghetti slinger have no scan. They are drawn here, piece by piece, so nothing has to be cut apart.

Needs Python 3 with numpy and Pillow. All coordinates are pixels from the top left of the cleaned drawing.
"""
from pathlib import Path
import math
import sys
import numpy as np
from PIL import Image
import cut_parts
from crayon import blur, tooth, spread as even
from cut_parts import ART, load, save, inside, over, ink, crayon, cut, distance, tidy, curve, noise

KINDS = ("Grunt", "Brute", "Boss", "Hopper", "Tosser", "Dasher", "Captain", "Wizard", "Swooper", "MagnetImp", "LockerTroll", "HallMonitor",
         "BaronBrainfreeze", "KingMegaMelt")
# How high each cleaned drawing gets, then places that have to go too although ink closes them off, as shares of the
# scan: the gap between legs and board, and the hopper's two motion lines.
HEIGHT = {"Grunt": 680, "Brute": 800, "Boss": 900, "Hopper": 680, "Tosser": 800, "Dasher": 780, "Captain": 840, "Wizard": 900,
          "Swooper": 560, "MagnetImp": 680, "LockerTroll": 880, "HallMonitor": 900, "BaronBrainfreeze": 900, "KingMegaMelt": 900}
HOLES = {"Dasher": [(0.507, 0.713), (0.41, 0.707), (0.605, 0.707)]}
DROP = {"Hopper": [(0.43, 0.81), (0.6, 0.81), (0.6, 0.93), (0.43, 0.93)]}


# ---- Taking the paper away ----

def soften(a, n):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0)) / 3
        a = (a + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 3
    return a


def spread(seed, open_):
    """Flood fill: everything open that can be reached from the seeds, one run of pixels at a time."""
    reach = seed & open_
    while True:
        before = reach.sum()
        for _ in range(2):
            run = np.cumsum(~open_, 1) + np.arange(open_.shape[0])[:, None] * (open_.shape[1] + 1)
            hit = np.bincount(run.ravel(), (reach & open_).ravel().astype(np.float32), minlength=int(run.max()) + 1) > 0
            reach = hit[run] & open_
            reach, open_ = reach.T.copy(), open_.T.copy()
        if reach.sum() == before:
            return reach


def clean(path, kind):
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255
    h, w = rgb.shape[:2]; px = h / 2000  # Widths below are for a scan of 2000 pixels.
    if kind in DROP:
        rgb = np.where(inside(rgb.shape, [(x * w, y * h) for x, y in DROP[kind]])[..., None] > 0.5, 1, rgb)
    dark = 1 - rgb.min(2)
    paper = soften(dark, 2) < 0.06
    seed = np.zeros_like(paper); seed[0] = seed[-1] = True; seed[:, 0] = seed[:, -1] = True
    for x, y in HOLES.get(kind, []):
        seed[int(y * h), int(x * w)] = True
    outside = spread(seed, paper)
    # How deep every pixel lies inside the drawing, up to 16.
    depth = np.zeros_like(dark); ring = outside
    for _ in range(16):
        depth += ~ring
        ring = ring | np.roll(ring, 1, 0) | np.roll(ring, -1, 0) | np.roll(ring, 1, 1) | np.roll(ring, -1, 1)
    # Edge pixels are ink mixed with paper. The ink around them says how much, and the paper is taken out again.
    weight = np.clip(dark - 0.25, 0, 1) ** 2 + 1e-7
    near = np.stack([soften(rgb[..., c] * weight, 10) for c in range(3)], 2) / soften(weight, 10)[..., None]
    lack = 1 - near
    share = np.clip(((1 - rgb) * lack).sum(2) / np.maximum((lack * lack).sum(2), 1e-4) * 1.08, 0, 1)
    solid = np.clip((depth / px - 5) / 9, 0, 1)
    solid = solid * solid * (3 - 2 * solid)
    alpha = np.where(outside, 0, share + (1 - share) * solid)
    alpha[alpha < 0.06] = 0
    color = np.clip((rgb - (1 - alpha[..., None])) / np.maximum(alpha, 0.2)[..., None], 0, 1)
    color = near + (color - near) * solid[..., None]

    ys, xs = np.nonzero(alpha > 0.3)
    pad = int(10 * px); y0, y1, x0, x1 = ys.min() - pad, ys.max() + 4, xs.min() - pad, xs.max() + pad
    a = np.dstack([color * alpha[..., None], alpha])[y0:y1, x0:x1]
    size = (round(HEIGHT[kind] * a.shape[1] / a.shape[0]), HEIGHT[kind])
    a = np.dstack([np.asarray(Image.fromarray(a[..., c]).resize(size, Image.LANCZOS)) for c in range(4)])
    a[..., :3] /= np.maximum(a[..., 3:], 1e-3)
    save("../Enemies/" + kind, tidy(np.clip(a, 0, 1), 12))


# ---- Cutting. Legs, boards and arms go behind the body and run on underneath it, so no gap opens when they swing. ----

def stroke(base, points, width, color):
    """A coloured crayon stroke with light flecks in it, like the scribbles these creatures are made of."""
    d = distance(base.shape, curve(points, 5)) + noise(base.shape, 2) * 0.9
    grain = 1 + noise(base.shape, 2) * 0.035
    fleck = np.clip(noise(base.shape, 1) - 1.7, 0, 1)[..., None] * 0.55
    rgb = np.clip(np.asarray(color, np.float32) * grain[..., None], 0, 1)
    over(base, rgb + (1 - rgb) * fleck, np.clip((width / 2 - d) / 3 + 0.5, 0, 1))


def wax(base, points, width, tone, only=1.0):
    """An outline as rough as the hopper's and the captain's: blotchy, flecked with paper, paler and frayed at the edges.
    Only says where to draw it, for closing a gap in a line that is still there on both sides."""
    grit = noise(base.shape, 2); blot = noise(base.shape, 6); fray = noise(base.shape, 7)
    d = distance(base.shape, curve(points, 5)) + fray * 1.4 + grit * 0.7
    grain = tone + 0.02 + blot * 0.028 + grit * 0.018 + np.clip(grit + blot * 0.6 - 1.3, 0, 2) * 0.13 + np.clip((d - width * 0.28) / width, 0, 1) * 0.5
    over(base, np.repeat(np.clip(grain, 0, 1)[..., None], 3, 2), np.clip((width / 2 - d) / 5 + 0.5, 0, 1) * only)


def outline(base, points, width, tone, only=1.0):
    """The smoother outline of the slip and the magnet: even black with a few fine flecks."""
    d = distance(base.shape, curve(points, 5)) + noise(base.shape, 1) * 0.55 + noise(base.shape, 6) * 0.5
    fleck = np.clip(noise(base.shape, 2) - 1.6, 0, 1.5) * 0.2 + np.clip((d - width * 0.38) / width, 0, 1) * 0.5
    over(base, np.repeat(np.clip(tone + fleck, 0, 1)[..., None], 3, 2), np.clip((width / 2 - d) / 2.4 + 0.5, 0, 1) * only)


def around(shape, areas, n):
    """Everything in these areas and a few pixels around them, with a soft edge."""
    m = np.zeros(shape[:2], np.float32)
    for area in areas:
        m = np.maximum(m, inside(shape, area))
    return np.clip(soften(m, n) * 4, 0, 1)


def borrow(art, dx, dy):
    """The colouring found that far away, for covering something without changing the direction of the strokes."""
    return np.roll(art[..., :3], (-dy, -dx), (0, 1))


def erase(base, area):
    base[..., 3] *= 1 - inside(base.shape, area)


def fill(base, area, rgb):
    over(base, np.broadcast_to(np.asarray(rgb, np.float32), base.shape[:2] + (3,)), inside(base.shape, area))


def heal(b):
    """Whatever is see-through but shut in by scribbles is paper again, like the other gaps in the drawing."""
    clear = b[..., 3] < 0.5; seed = np.zeros_like(clear); seed[0] = seed[-1] = True; seed[:, 0] = seed[:, -1] = True
    rim = spread(seed, clear)
    for _ in range(6):
        rim = rim | np.roll(rim, 1, 0) | np.roll(rim, -1, 0) | np.roll(rim, 1, 1) | np.roll(rim, -1, 1)
    a = b[..., 3:].copy()
    b[..., :3] = np.where(rim[..., None], b[..., :3], b[..., :3] * a + 0.99 * (1 - a)); b[..., 3] = np.where(rim, b[..., 3], 1)
    return b


def tint(art, x0, y0, x1, y1):
    return np.median(art[y0:y1, x0:x1, :3], (0, 1))


def grow_up(part, y, x0, x1, n, m):
    """Carries a leg on upwards by mirroring its top m rows back and forth, so its grain runs on too."""
    strip = part[y:y + m, x0:x1].copy(); strip = np.concatenate([strip, strip[::-1]], 0)
    rows = [strip[(i % (2 * m))] for i in range(n)]
    part[y - n:y, x0:x1] = np.stack(rows[::-1])
    return part


def oval(x, y, rx, ry):
    t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    return np.stack([x + np.cos(t) * rx, y + np.sin(t) * ry], 1)


def shut(kind, b, skin, eyes, brows, tone, width, pen=ink):
    """The same body with its eyes closed: each eye is coloured over, and a squeezed line takes its place."""
    b = b.copy(); brow = np.zeros(b.shape[:2], np.float32)
    for area in brows:
        brow = np.maximum(brow, inside(b.shape, area))
    for x, y, rx, ry in eyes:
        over(b, np.broadcast_to(np.asarray(skin, np.float32), b.shape[:2] + (3,)), inside(b.shape, oval(x, y, rx + 6, ry + 6)) * (1 - brow))
        pen(b, [(x - rx, y + ry * 0.05), (x - rx * 0.4, y + ry * 0.5), (x + rx * 0.4, y + ry * 0.5), (x + rx, y + ry * 0.05)], width, tone)
    save(kind + "Blink", b)


def grunt():
    art = load("Enemies/Grunt.png"); purple = tint(art, 320, 600, 370, 614)
    b = art.copy()
    erase(b, [(180, 680), (190, 630), (237, 630), (239, 588), (243, 575), (256, 574), (270, 582), (271, 604), (284, 680)])
    erase(b, [(425, 680), (433, 604), (434, 574), (445, 572), (460, 574), (466, 586), (468, 630), (520, 630), (520, 680)])
    stroke(b, [(226, 566), (246, 575), (270, 589), (300, 602), (318, 607)], 20, purple)
    stroke(b, [(386, 606), (412, 599), (438, 589), (462, 577), (482, 568)], 20, purple)
    save("GruntBody", heal(b))
    shut("Grunt", b, (0.995, 0.995, 0.99), [(253, 324, 24, 30), (442, 321, 24, 30)], [], 0.26, 11)
    leg = cut(art, [(180, 680), (180, 632), (236, 632), (236, 607), (278, 607), (290, 680)])
    save("GruntLegA", grow_up(leg, 608, 230, 280, 66, 24))
    leg = cut(art, [(425, 680), (430, 607), (470, 607), (470, 632), (525, 632), (525, 680)])
    save("GruntLegB", grow_up(leg, 608, 428, 474, 66, 24))


def booted(kind, scale, dx, dy):
    """The brute and the boss stand on the same pair of boots, one drawn a little larger than the other."""
    art = load("Enemies/" + kind + ".png")
    def at(points): return [(x * scale + dx, y * scale + dy) for x, y in points]
    color = tint(art, int(380 * scale + dx), int(706 * scale + dy), int(420 * scale + dx), int(720 * scale + dy))
    b = art.copy()
    erase(b, at([(165, 803), (165, 730), (236, 730), (237, 680), (247, 655), (262, 662), (290, 684), (302, 684), (302, 660), (318, 652), (326, 664), (326, 705), (340, 803)]))
    erase(b, at([(485, 803), (497, 712), (497, 700), (540, 684), (570, 668), (580, 668), (582, 730), (650, 730), (650, 803)]))
    for gap in ([(296, 664), (322, 654), (338, 658), (338, 704), (300, 690)], [(482, 683), (508, 676), (508, 700), (482, 706)]):
        fill(b, at(gap), (0.995, 0.995, 0.99))
    stroke(b, at([(268, 654), (288, 677), (318, 693), (352, 705), (378, 711)]), 22 * scale, color)
    stroke(b, at([(196, 668), (238, 670), (276, 664), (300, 654)]), 21 * scale, color)
    stroke(b, at([(446, 710), (480, 704), (514, 693), (548, 676), (580, 652)]), 22 * scale, color)
    stroke(b, at([(626, 669), (600, 671), (574, 670), (548, 664)]), 21 * scale, color)
    for name, area in (("LegA", [(165, 803), (165, 728), (234, 728), (234, 704), (323, 704), (323, 740), (340, 803)]),
                       ("LegB", [(485, 803), (496, 740), (496, 712), (582, 712), (582, 728), (650, 728), (650, 803)])):
        leg = cut(art, at(area)); top = 706 if name == "LegA" else 714
        x0, x1 = (230, 328) if name == "LegA" else (490, 584)
        y = int(top * scale + dy)
        save(kind + name, grow_up(leg, y, int(x0 * scale + dx), int(x1 * scale + dx), int(80 * scale), 20))
    return art, heal(b)


def brute():
    art, b = booted("Brute", 1, 0, 0)
    save("BruteBody", b)
    shut("Brute", b, crayon(art.shape, art, (340, 456, 440, 500)), [(325, 372, 24, 29), (492, 370, 24, 29)],
         [[(240, 280), (262, 326), (300, 342), (322, 350), (350, 362), (378, 366), (396, 320)],
          [(420, 320), (436, 366), (462, 364), (486, 350), (512, 340), (575, 322), (560, 280)]], 0.22, 12)


def boss():
    art, b = booted("Boss", 1.12, -5, 1)
    save("BossBody", b)
    shut("Boss", b, crayon(art.shape, art, (440, 422, 512, 456)), [(358, 428, 27, 31), (545, 426, 27, 31)],
         [[(260, 320), (276, 372), (330, 393), (356, 404), (384, 414), (410, 424), (440, 370)],
          [(462, 370), (486, 420), (506, 416), (530, 406), (556, 396), (630, 370), (620, 320)]], 0.2, 13)


def hopper():
    art = load("Enemies/Hopper.png"); tone = 0.36
    b = art.copy()
    erase(b, [(90, 680), (90, 574), (190, 574), (199, 558), (210, 543), (228, 552), (248, 571), (268, 590), (268, 680)])
    erase(b, [(510, 680), (505, 600), (524, 562), (532, 557), (550, 551), (562, 540), (572, 534), (600, 556), (695, 556), (695, 680)])
    wax(b, [(166, 531), (188, 526), (208, 529), (229, 541), (252, 559), (276, 576)], 25, tone)
    wax(b, [(478, 534), (504, 539), (528, 541), (546, 534), (562, 517)], 25, tone)
    save("HopperBody", heal(b))
    shut("Hopper", b, (0.995, 0.995, 0.995), [(265, 335, 31, 34), (451, 307, 31, 33)],
         [[(180, 230), (190, 276), (240, 292), (276, 301), (316, 306), (320, 260)], [(380, 270), (392, 296), (412, 294), (440, 274), (510, 214), (470, 190)]], 0.34, 15)
    leg = cut(art, [(90, 680), (90, 584), (190, 584), (198, 566), (208, 556), (226, 562), (236, 576), (250, 590), (260, 680)])
    up = np.zeros_like(leg); wax(up, [(214, 584), (226, 558), (240, 520)], 27, tone); over(up, leg[..., :3], leg[..., 3])
    save("HopperLegA", up)
    leg = cut(art, [(505, 680), (505, 600), (532, 574), (540, 566), (562, 560), (574, 570), (590, 558), (695, 556), (695, 680)])
    up = np.zeros_like(leg); wax(up, [(560, 586), (548, 560), (534, 520)], 27, tone); over(up, leg[..., :3], leg[..., 3])
    save("HopperLegB", up)


def tosser():
    art = load("Enemies/Tosser.png"); tone = 0.255; s = art.shape
    skin = crayon(s, art, (365, 362, 410, 402)); deep = crayon(s, art, (284, 700, 302, 740)); purple = tint(art, 280, 690, 304, 740)
    hat_area = [(296, 96), (330, 99), (405, 0), (436, 0), (484, 122), (510, 126), (494, 178), (487, 176), (440, 177), (400, 173.5), (380, 169.5), (360, 164.5), (340, 158.5), (320, 153.5), (307, 148)]
    b = art.copy()
    erase(b, hat_area)
    fill(b, [(284, 160), (320, 150), (400, 150), (450, 162), (490, 182), (480, 190), (430, 184), (390, 180), (340, 168), (300, 160)], skin)
    stroke(b, [(262, 168), (290, 157), (322, 150), (362, 147), (404, 151), (446, 160), (480, 176), (506, 190)], 16, purple)
    erase(b, [(0, 180), (136, 180), (136, 402), (143, 418), (152, 433), (149, 446), (143, 466), (139, 483), (0, 484)])
    stroke(b, [(168, 426), (159, 446), (150, 470), (148, 494)], 14, purple)
    erase(b, [(190, 800), (190, 740), (253, 740), (254, 674), (258, 666), (268, 666), (274, 681), (306, 692), (318, 690), (322, 700), (322, 800)])
    erase(b, [(416, 800), (418, 692), (430, 690), (466, 679), (470, 671), (480, 671), (486, 676), (486, 740), (535, 740), (535, 800)])
    stroke(b, [(226, 655), (252, 665), (284, 680), (318, 692), (344, 697)], 13, purple)
    stroke(b, [(394, 698), (424, 692), (454, 681), (484, 669), (512, 659)], 13, purple)
    save("TosserBody", heal(b))
    shut("Tosser", b, skin, [(300, 383, 16, 20), (436, 381, 16, 20)], [], tone, 9)
    save("TosserHat", cut(art, hat_area))

    for name, x0, x1, area in (("LegA", 254, 320, [(190, 800), (190, 738), (252, 738), (252, 700), (322, 700), (324, 800)]),
                               ("LegB", 418, 486, [(414, 800), (416, 700), (488, 700), (488, 738), (536, 738), (536, 800)])):
        save("Tosser" + name, grow_up(cut(art, area), 701, x0 - 4, x1 + 4, 70, 24))

    def shoulder(arm):
        """The arm runs on under the body, where it hangs from the shoulder."""
        base = np.zeros_like(arm)
        fill(base, [(132, 428), (170, 432), (214, 436), (226, 456), (214, 478), (170, 482), (132, 476)], deep)
        ink(base, [(134, 424), (160, 430), (190, 433), (214, 434)], 12, tone); ink(base, [(134, 476), (160, 482), (190, 483), (214, 480)], 12, tone)
        over(base, arm[..., :3], arm[..., 3])
        return base
    arm = cut(art, [(0, 200), (136, 200), (136, 402), (143, 418), (148, 432), (141, 466), (137, 483), (0, 500)])
    save("TosserArm", shoulder(arm))
    # The same arm just after the throw: only the hand, closed round nothing.
    hand = cut(art, [(62, 362), (64, 351), (72, 343), (84, 341), (95, 343), (104, 352), (109, 366), (107, 380), (100, 392), (108, 402), (125, 414), (148, 424), (148, 434), (141, 466), (137, 483), (62, 440), (74, 424), (82, 402), (88, 385), (76, 377), (66, 372)])
    finger = cut(art, [(5, 387), (6, 365), (12, 348), (23, 335), (35, 329), (44, 331), (54, 342), (59, 358), (57, 375), (49, 389), (38, 396), (28, 397), (19, 393)])
    empty = np.zeros_like(art)
    fill(empty, [(22, 388), (50, 366), (64, 374), (92, 380), (100, 392), (90, 440), (72, 434), (40, 414)], deep)
    ink(empty, [(24, 390), (34, 408), (48, 420), (66, 430), (84, 446)], 12, tone); ink(empty, [(50, 372), (60, 379), (72, 376)], 11, tone)
    over(empty, hand[..., :3], hand[..., 3]); over(empty, finger[..., :3], finger[..., 3])
    save("TosserArmEmpty", shoulder(empty))


def dasher():
    art = load("Enemies/Dasher.png"); pink = tint(art, 330, 596, 370, 604)
    line = [(170, 604), (262, 607), (262, 573), (290, 573), (290, 606), (350, 610), (423, 606), (423, 570), (449, 570), (450, 606), (510, 608), (704, 604)]
    b = art.copy()
    erase(b, [(0, 780), (0, 604)] + line + [(704, 780)])
    stroke(b, [(248, 566), (270, 572), (294, 578)], 20, pink); stroke(b, [(418, 578), (440, 571), (460, 564)], 20, pink)
    stroke(b, [(236, 566), (256, 575), (280, 586), (308, 595), (330, 599)], 16, pink)
    stroke(b, [(382, 598), (406, 594), (432, 585), (456, 574), (476, 566)], 16, pink)
    save("DasherBody", heal(b))
    shut("Dasher", b, crayon(art.shape, art, (322, 358, 398, 392)), [(274, 364, 20, 25), (429, 362, 20, 25)],
         [[(200, 270), (212, 314), (270, 338), (300, 350), (330, 350)], [(370, 350), (396, 350), (430, 336), (490, 312), (480, 270)]], 0.22, 10)
    board = cut(art, [(0, 780), (0, 604), (170, 606), (258, 611), (258, 598), (292, 598), (292, 611), (420, 611), (420, 598), (453, 598), (453, 611), (510, 609), (704, 606), (704, 780)])
    for x0, x1 in ((256, 294), (418, 455)):
        grow_up(board, 599, x0, x1, 60, 9)
    save("DasherBoard", board)


def captain():
    art = load("Enemies/Captain.png"); tone = 0.37; s = art.shape; wide = 33
    crown = [(200, 40), (230, 46), (312, 92), (350, 28), (378, 0), (400, 10), (455, 70), (506, 8), (530, 0), (560, 26), (593, 168), (590, 194), (520, 199), (460, 204), (400, 213), (340, 226), (300, 236), (262, 248), (236, 250), (228, 220)]
    ruler = [(848, 190), (836, 206), (805, 300), (777, 392), (757, 456), (702, 648), (710, 662), (812, 700), (834, 696), (862, 592), (905, 580), (930, 520), (905, 478), (942, 370), (984, 235), (975, 222), (865, 190)]
    ring = [(236, 240), (300, 207), (380, 184), (460, 175), (540, 176), (600, 188), (650, 215), (694, 262), (728, 326), (750, 396), (758, 460), (754, 524), (740, 584), (712, 638), (672, 680), (630, 706),
            (576, 726), (500, 738), (420, 738), (350, 732), (290, 717), (240, 692), (196, 660), (164, 618), (144, 570), (130, 520), (124, 466), (130, 410)]
    fist = [(0, 400), (110, 425), (126, 440), (122, 480), (126, 520), (138, 560), (138, 590), (100, 630), (0, 630)]
    feet = [(170, 840), (176, 700), (396, 742), (400, 840)], [(512, 840), (512, 744), (736, 690), (745, 840)]
    whole = inside(s, curve(ring + [(136, 380)], 6)); b = art.copy()
    for area, dx, dy in ((crown, 0, 90), (ruler, -100, 0), (fist, 80, 0)):
        gone = around(s, [area], 2); b[..., 3] *= 1 - gone
        over(b, borrow(art, dx, dy), whole * gone)
    over(b, borrow(art, 80, 0), whole * np.clip(soften(inside(s, [(80, 424), (160, 424), (172, 500), (160, 596), (80, 596)]), 7), 0, 1))
    # Nothing of the feet stays outside the outline.
    low = np.arange(s[0])[:, None] > 640
    b[..., 3] *= np.where(low * around(s, feet, 3) > 0, np.clip(whole + (distance(s, curve(ring[14:23], 5)) < wide / 2), 0, 1), 1)
    # The outline is only drawn where something used to cover it. Everywhere else it is still the real one.
    wax(b, ring + [(136, 380)], wide, tone, around(s, (crown, ruler, fist) + feet, 6)); b = tidy(b, 12)
    save("CaptainBody", heal(b))
    shut("Captain", b, borrow(art, 0, 100), [(363, 426, 34, 33), (552, 409, 34, 33)],
         [[(280, 310), (280, 350), (330, 376), (372, 394), (400, 406), (425, 400), (420, 360)], [(480, 370), (486, 402), (512, 402), (540, 390), (574, 368), (640, 330), (610, 290)]], 0.25, 15)
    save("CaptainCrown", cut(art, crown))
    save("CaptainRuler", cut(art, ruler))

    arm = np.zeros_like(art)
    fill(arm, [(616, 486), (850, 486), (872, 520), (850, 554), (616, 554)], borrow(art, -330, 40))
    wax(arm, [(622, 482), (700, 480), (850, 486)], 26, tone); wax(arm, [(622, 558), (700, 560), (850, 554)], 26, tone)
    save("CaptainArm", arm)
    hand = cut(art, [(0, 400), (112, 425), (126, 440), (150, 470), (140, 520), (120, 540), (126, 572), (132, 594), (90, 630), (0, 630)])
    base = np.zeros_like(art)
    fill(base, [(112, 440), (230, 440), (230, 574), (112, 574)], borrow(art, 90, 0))
    wax(base, [(106, 446), (150, 438), (230, 440)], 28, tone); wax(base, [(112, 586), (150, 574), (230, 572)], 28, tone)
    over(base, hand[..., :3], hand[..., 3])
    save("CaptainHand", base)
    for name, area, up, lines in (
            ("FootA", [(180, 840), (180, 770), (216, 752), (250, 730), (300, 744), (372, 754), (396, 770), (396, 840)], [(262, 680), (356, 680), (362, 780), (250, 780)], ([(238, 752), (258, 726), (262, 680)], [(366, 772), (364, 730), (358, 680)])),
            ("FootB", [(518, 840), (518, 757), (560, 750), (620, 742), (650, 726), (700, 745), (740, 780), (740, 840)], [(548, 680), (650, 680), (690, 770), (548, 780)], ([(545, 780), (546, 730), (548, 680)], [(690, 756), (664, 730), (652, 680)]))):
        foot = np.zeros_like(art)
        fill(foot, up, borrow(art, 0, -130))
        for l in lines:
            wax(foot, l, 28, tone)
        piece = cut(art, area); over(foot, piece[..., :3], piece[..., 3])
        save("Captain" + name, foot)

def swooper():
    """The wings hang behind the slip, so the flap at its back is drawn on where the right one used to cover it."""
    art = load("Enemies/Swooper.png"); tone = 0.285; s = art.shape
    deep = tint(art, 708, 190, 722, 250); pink = tint(art, 760, 160, 800, 230)
    left = [(0, 90), (262, 90), (262, 200), (261, 260), (262, 312), (262, 360), (0, 360)]
    right = [(703, 160), (720, 144), (734, 130), (742, 116), (800, 56), (998, 56), (998, 310), (820, 310), (768, 275), (752, 282), (712, 305), (703, 300)]
    feet = [(396, 459), (432, 456), (496, 470), (496, 560), (440, 560), (396, 510)], [(570, 450), (608, 446), (670, 460), (670, 548), (610, 548), (566, 500)]
    b = art.copy()
    for area in (left, right) + feet:
        erase(b, area)
    erase(b, [(714, 118), (800, 60), (800, 306), (740, 306), (722, 200)]); erase(b, [(0, 100), (269, 100), (268, 170), (265, 200), (264, 260), (265, 310), (269, 340), (0, 340)])
    flap = np.zeros_like(b); stroke(flap, [(716, 100), (728, 320)], 90, deep)
    over(b, flap[..., :3], inside(s, [(702, 150), (701, 128), (720, 118), (744, 296), (708, 306), (702, 280)]))
    outline(b, [(714, 60), (722, 110), (732, 180), (741, 245), (749, 300), (753, 335)], 18, tone, around(s, [[(700, 114), (780, 114), (780, 310), (700, 310)]], 2))
    outline(b, [(693, 120), (691, 170), (690, 230), (694, 280), (701, 320)], 19, tone, around(s, [right], 2))
    for l in ([(380, 450), (420, 447), (460, 445)], [(560, 440), (592, 437), (625, 432)]):
        outline(b, l, 20, tone, around(s, feet, 2))
    b = tidy(b, 12); save("SwooperBody", heal(b))
    shut("Swooper", b, borrow(b, 0, 64), [(400, 243, 20, 25), (570, 231, 20, 25)],
         [[(335, 160), (360, 165), (446, 200), (444, 222), (425, 222), (340, 190)], [(505, 180), (525, 190), (605, 150), (628, 160), (620, 178), (535, 212), (505, 212)]], tone, 11)
    for name, area, root, lines in (("WingA", left, [(250, 190), (330, 212), (330, 292), (250, 312)], ([(254, 184), (290, 200), (330, 210)], [(254, 314), (290, 304), (330, 292)])),
                                    ("WingB", right, [(716, 168), (640, 200), (640, 270), (716, 292)], ([(712, 160), (680, 180), (640, 196)], [(712, 297), (680, 288), (640, 272)]))):
        wing = np.zeros_like(art); fill(wing, root, deep)
        for l in lines:
            outline(wing, l, 19, tone)
        piece = cut(art, area); over(wing, piece[..., :3], piece[..., 3])
        save("Swooper" + name, wing)
    for name, area, line in (("FootA", feet[0], [(419, 474), (419, 450), (421, 416)]), ("FootB", feet[1], [(592, 464), (591, 440), (592, 406)])):
        foot = np.zeros_like(art); outline(foot, line, 24, tone)
        piece = cut(art, area); over(foot, piece[..., :3], piece[..., 3])
        save("Swooper" + name, foot)


def magnet_imp():
    """Its legs bend in the rig, all in one piece with the body. Only the arms come off."""
    art = load("Enemies/MagnetImp.png"); tone = 0.28; s = art.shape
    red = tint(art, 50, 420, 80, 440); side = tint(art, 704, 300, 718, 325)
    left = [(0, 320), (102, 338), (102, 434), (97, 450), (97, 520), (0, 520)]
    right = [(714, 331), (745, 331), (842, 380), (842, 520), (745, 520), (745, 454), (741, 435), (723, 416), (706, 404), (706, 392), (719, 392), (719, 346), (714, 344)]
    b = art.copy()
    erase(b, left); erase(b, right)
    fill(b, [(704, 326), (732, 326), (732, 440), (704, 440)], side)
    outline(b, [(731, 290), (733, 330), (734, 385), (732, 440), (729, 480)], 21, tone, around(s, [[(700, 322), (760, 322), (760, 440), (700, 440)]], 3))
    b = tidy(b, 12); save("MagnetImpBody", heal(b))
    shut("MagnetImp", b, borrow(b, 0, 62), [(320, 201, 22, 28), (507, 200, 22, 28)],
         [[(270, 120), (300, 120), (368, 158), (362, 182), (340, 178), (270, 145)], [(455, 158), (530, 115), (552, 135), (480, 178), (460, 178)]], tone, 12)
    for name, area, root, lines in (("ArmA", left, [(94, 352), (130, 338), (180, 340), (180, 406), (130, 408), (94, 420)], ([(96, 350), (130, 338), (182, 340)], [(96, 422), (130, 408), (182, 406)])),
                                    ("ArmB", right, [(744, 350), (706, 336), (660, 340), (660, 404), (706, 404), (744, 416)], ([(745, 346), (706, 336), (660, 340)], [(740, 416), (706, 404), (660, 404)]))):
        arm = np.zeros_like(art); fill(arm, root, red)
        for l in lines:
            outline(arm, l, 20, tone)
        piece = cut(art, area); over(arm, piece[..., :3], piece[..., 3])
        save("MagnetImp" + name, arm)


def locker_troll():
    """Cut like the captain. The sneaker stands inside the bag, between the back of the opening and its front rim."""
    art = load("Enemies/LockerTroll.png"); tone = 0.27; s = art.shape; navy = tint(art, 290, 192, 318, 206)
    shoe = [(340, 222), (326, 194), (317, 168), (286, 140), (280, 90), (380, 30), (470, 0), (530, 0), (548, 60), (520, 110), (486, 140), (478, 160), (473, 180), (474, 200), (462, 196), (442, 192), (418, 180), (396, 177), (370, 188), (350, 202)]
    sock = [(640, 40), (840, 40), (870, 320), (926, 380), (926, 580), (790, 580), (800, 500), (805, 460), (804, 436), (798, 416), (776, 407), (748, 402), (744, 360), (750, 352), (730, 322), (694, 284), (668, 240), (640, 200)]
    arm_area = [(706, 420), (748, 400), (776, 405), (800, 416), (808, 440), (806, 504), (770, 540), (722, 540), (720, 500), (712, 470), (701, 436)]
    hand = [(0, 440), (146, 452), (134, 486), (130, 512), (122, 542), (119, 586), (121, 640), (100, 680), (0, 680)]
    feet = [(150, 880), (150, 786), (242, 786), (242, 756), (300, 769), (352, 778), (362, 880)], [(500, 880), (504, 778), (560, 768), (616, 751), (616, 782), (700, 790), (700, 880)]
    b = art.copy()
    for area in (shoe, sock, arm_area, hand) + feet:
        erase(b, area)
    erase(b, [(290, 60), (306, 166), (330, 190), (335, 212), (360, 205), (400, 190), (440, 205), (476, 205), (480, 170), (494, 154), (560, 60)])
    # The inside of the bag behind the sneaker, and the two rims in front of and behind it.
    rim = [(262, 205), (300, 213), (330, 222), (350, 220), (372, 205), (398, 195), (420, 198), (446, 212), (470, 216), (490, 202), (518, 190)]
    fill(b, [(296, 180), (400, 172), (500, 172), (486, 202), (468, 214), (440, 206), (400, 190), (370, 200), (345, 218), (300, 210)], navy * (1 + noise(s, 2)[..., None] * 0.09))
    wax(b, [(270, 184), (300, 180), (350, 175), (420, 171), (470, 169), (510, 163)], 23, tone, around(s, [[(304, 150), (494, 145), (494, 200), (304, 200)]], 4))
    wax(b, rim, 21, tone, around(s, [[(316, 180), (490, 180), (490, 240), (316, 240)]], 3))
    wax(b, [(678, 405), (690, 440), (706, 480), (712, 505), (720, 540), (722, 570)], 28, tone, around(s, [arm_area], 3))
    wax(b, [(157, 450), (149, 480), (143, 515), (136, 550), (133, 585), (134, 615)], 27, tone, around(s, [hand], 2))
    for l in ([(225, 733), (260, 744), (300, 754), (350, 763), (400, 768)], [(470, 768), (510, 763), (560, 753), (610, 737), (640, 725)]):
        wax(b, l, 30, tone, around(s, feet, 2))
    b = tidy(b); save("LockerTrollBody", heal(b))
    shut("LockerTroll", b, borrow(b, 95, 0), [(341, 470, 27, 27), (528, 464, 27, 27)],
         [[(262, 378), (290, 372), (394, 424), (390, 444), (366, 448), (262, 404)], [(472, 424), (566, 366), (588, 388), (496, 448), (472, 444)]], 0.2, 14)
    # The front of the opening once more, to go over the sneaker.
    lip = [(x, y - 10) for x, y in rim] + [(540, 180), (596, 180), (596, 230), (540, 286), (420, 292), (280, 286), (236, 230), (236, 196)]
    save("LockerTrollRim", cut(b, lip))

    base = np.zeros_like(art); fill(base, [(345, 170), (460, 170), (466, 262), (362, 268)], np.roll(crayon(s, art, (352, 120, 408, 178)), 9, 1))
    for l in ([(330, 180), (344, 215), (358, 274)], [(462, 180), (466, 215), (468, 268)], [(358, 272), (410, 276), (468, 268)]):
        wax(base, l, 22, tone)
    piece = cut(art, shoe); over(base, piece[..., :3], piece[..., 3])
    save("LockerTrollSneaker", base)

    held = cut(art, sock); wax(held, [(762, 372), (760, 392), (774, 406), (794, 411), (812, 404)], 21, tone)
    save("LockerTrollSock", held)
    arm = np.zeros_like(art); teal = borrow(art, -230, 0)
    fill(arm, [(634, 452), (712, 452), (790, 380), (830, 364), (850, 400), (790, 486), (712, 512), (634, 512)], teal)
    wax(arm, [(640, 444), (690, 448), (712, 444)], 24, tone); wax(arm, [(640, 522), (690, 524), (722, 522)], 24, tone)
    wax(arm, [(800, 470), (826, 440), (846, 410)], 24, tone); wax(arm, [(756, 402), (780, 376), (810, 364)], 24, tone)
    piece = cut(art, arm_area); over(arm, piece[..., :3], piece[..., 3])
    save("LockerTrollArm", arm)

    base = np.zeros_like(art); fill(base, [(118, 482), (240, 470), (240, 552), (118, 562)], borrow(art, 60, 60))
    wax(base, [(128, 470), (170, 462), (240, 462)], 26, tone); wax(base, [(112, 576), (160, 562), (240, 560)], 26, tone)
    piece = cut(art, hand); over(base, piece[..., :3], piece[..., 3])
    save("LockerTrollHand", base)
    for name, area, x0, x1 in (("FootA", [(150, 880), (150, 784), (242, 784), (242, 782), (352, 782), (362, 880)], 244, 352), ("FootB", [(500, 880), (500, 782), (616, 782), (700, 786), (700, 880)], 506, 614)):
        save("LockerTroll" + name, grow_up(cut(art, area), 783, x0, x1, 90, 8))


def hall_monitor():
    """Clipboard and arms lie in front of the scribbles, so the loops they cover are drawn on underneath."""
    art = load("Enemies/HallMonitor.png"); s = art.shape; black = 0.2
    line = tint(art, 300, 760, 350, 810); purple = tint(art, 440, 350, 520, 390)
    board = [(14, 130), (60, 130), (60, 118), (74, 112), (80, 80), (136, 80), (144, 112), (164, 118), (166, 126), (205, 126), (214, 138), (220, 160), (231, 215), (242, 285), (254, 340), (261, 376), (256, 392), (244, 398), (66, 401), (52, 360), (40, 356), (4, 320), (4, 270), (26, 250)]
    arm_area = [(36, 352), (54, 346), (66, 400), (112, 398), (124, 410), (160, 425), (167, 432), (166, 445), (160, 460), (160, 490), (169, 499), (167, 515), (150, 516), (96, 480), (62, 436), (40, 380)]
    hand = [(791, 457), (806, 459), (836, 477), (854, 492), (871, 514), (886, 535), (894, 553), (901, 572), (914, 593), (923, 620), (923, 650), (914, 674), (896, 687), (874, 693), (855, 687), (845, 674), (843, 662), (836, 665), (821, 656), (816, 640), (821, 627), (834, 614), (837, 605), (827, 584), (814, 566), (799, 553), (781, 541), (783, 530), (793, 505), (792, 475)]
    legs = [(215, 900), (215, 826), (282, 822), (284, 740), (300, 734), (366, 734), (382, 740), (380, 800), (390, 900)], [(566, 900), (574, 796), (570, 756), (590, 752), (640, 738), (664, 738), (668, 820), (740, 826), (740, 900)]
    gap = [(0, 300), (60, 300), (180, 380), (180, 440), (160, 524), (90, 500), (20, 380)]; b = art.copy()
    for area in (board, arm_area, gap, hand) + legs:
        b[..., 3] *= 1 - around(s, [area], 8)
    new = np.zeros_like(art)
    def crayoned(area):
        under = np.zeros_like(art); stroke(under, [(0, 300), (933, 300)], 1400, purple)
        over(new, under[..., :3], inside(s, curve(area, 6)) * np.clip(2.1 - noise(s, 7), 0, 1))
    crayoned([(262, 170), (225, 230), (196, 300), (176, 380), (166, 440), (170, 540), (300, 540), (300, 170), (262, 170)])
    crayoned([(760, 440), (800, 440), (806, 500), (792, 560), (760, 560), (760, 440)])
    for l in ([(214, 330), (232, 292), (244, 268)], [(196, 424), (212, 384), (226, 360)]):
        stroke(new, l, 9, (0.99, 0.99, 0.985))
    dark = [[(326, 78), (270, 88), (215, 108), (170, 142), (142, 186), (130, 240), (132, 300), (144, 360), (164, 420), (200, 468), (240, 502)],
            [(40, 450), (36, 410), (42, 368), (62, 326), (98, 288), (146, 256), (200, 234), (250, 222)],
            [(300, 90), (262, 150), (238, 210), (232, 270), (240, 330), (240, 400), (236, 470)],
            [(104, 540), (92, 490), (84, 440), (88, 384), (108, 332), (148, 292), (200, 270), (262, 262)],
            [(300, 122), (256, 128), (214, 146), (184, 178), (168, 224), (164, 280), (178, 340), (196, 380)],
            [(112, 540), (116, 490), (128, 440), (150, 392), (186, 350), (240, 318)],
            [(912, 440), (906, 490), (890, 535), (864, 572), (828, 606), (784, 636), (730, 664)],
            [(826, 430), (826, 480), (812, 530), (788, 576)], [(776, 470), (780, 520), (774, 580)],
            [(200, 740), (240, 752), (284, 752), (326, 742), (366, 722)], [(300, 730), (336, 762), (384, 786), (430, 800)],
            [(390, 776), (342, 760), (304, 738)], [(560, 772), (612, 756), (652, 736)],
            [(520, 802), (570, 790), (614, 772), (650, 742)], [(570, 742), (616, 752), (664, 748), (700, 738)]]
    for l in dark:
        stroke(new, l, 21, line)
    wax(new, [(850, 400), (854, 450), (848, 500), (830, 540), (800, 574), (750, 606)], 19, black + 0.03)
    new[..., 3] *= around(s, (board, arm_area, gap, hand) + legs, 14)
    # Under the real drawing, so nothing that was there is painted over.
    over(new, b[..., :3], b[..., 3]); b = tidy(new); save("HallMonitorBody", heal(b))
    shut("HallMonitor", b, crayon(s, art, (428, 352, 520, 390)), [(371, 356, 24, 30), (559, 356, 24, 30)],
         [[(290, 250), (424, 310), (418, 342), (396, 342), (290, 300)], [(502, 314), (630, 250), (650, 290), (522, 346), (504, 340)]], black, 13)

    save("HallMonitorClipboard", cut(art, board))
    arm = np.zeros_like(art)
    fill(arm, curve([(44, 350), (66, 318), (92, 340), (110, 388), (150, 420), (186, 440), (196, 476), (176, 508), (140, 496), (92, 456), (60, 400), (44, 350)], 6), line)
    stroke(arm, [(150, 456), (164, 470)], 58, line)
    wax(arm, [(86, 326), (96, 364), (118, 400), (150, 424), (172, 432)], 16, black); wax(arm, [(40, 340), (52, 384), (80, 436), (120, 478), (166, 506)], 17, black)
    piece = cut(art, arm_area); over(arm, piece[..., :3], piece[..., 3])
    save("HallMonitorArm", arm)
    base = np.zeros_like(art); stroke(base, [(797, 490), (794, 506)], 56, line)
    piece = cut(art, hand); over(base, piece[..., :3], piece[..., 3])
    save("HallMonitorHand", base)
    for name, area, x0, x1 in (("LegA", [(215, 900), (215, 820), (280, 820), (280, 786), (384, 786), (392, 900)], 280, 384), ("LegB", [(566, 900), (572, 786), (666, 786), (672, 818), (740, 820), (740, 900)], 572, 668)):
        save("HallMonitor" + name, grow_up(cut(art, area), 787, x0, x1, 110, 20))


def wizard():
    """He was never coloured in, so every part is an outline on white paper. Hat, brows and arms are cut so that each can get its colour later."""
    art = load("Enemies/Wizard.png"); tone, white = 0.24, (0.995, 0.995, 0.99); s = art.shape
    hat = [(0, 372), (0, 330), (60, 316), (112, 302), (120, 270), (150, 215), (170, 150), (196, 90), (310, 0), (345, 0), (470, 110), (470, 140), (380, 134), (376, 168), (412, 214), (446, 284),
           (545, 292), (545, 326), (470, 324), (418, 322), (340, 317), (270, 317), (205, 327), (142, 338), (60, 357)]
    brows = [[(152, 358), (158, 342), (176, 334), (250, 378), (246, 392), (232, 400), (214, 392)], [(310, 380), (324, 400), (340, 394), (408, 350), (402, 334), (386, 332)]]
    left = [(182, 528), (160, 524), (96, 566), (44, 612), (40, 640), (26, 676), (40, 706), (74, 708), (96, 690), (112, 692), (138, 666), (160, 636), (168, 602), (182, 560)]
    right = [(384, 528), (398, 526), (440, 536), (504, 546), (514, 560), (526, 556), (520, 380), (641, 370), (641, 500), (586, 640), (530, 640), (510, 740), (474, 740), (492, 648), (478, 648), (412, 616), (392, 604), (384, 570)]

    b = art.copy()
    erase(b, hat); erase(b, left); erase(b, right)
    erase(b, [(120, 900), (130, 806), (170, 802), (174, 800), (212, 806), (214, 900)]); erase(b, [(348, 900), (350, 812), (384, 802), (440, 802), (440, 900)])
    # A bald head under the hat, for when it comes off, and a robe under the sleeves.
    fill(b, [(122, 345), (132, 312), (152, 288), (190, 268), (240, 257), (296, 254), (350, 262), (392, 280), (420, 305), (436, 330), (420, 345)], white)
    fill(b, [(172, 545), (192, 545), (192, 640), (152, 652), (160, 600)], white); fill(b, [(372, 545), (396, 545), (404, 600), (410, 622), (376, 625)], white)
    ink(b, [(120, 352), (126, 326), (144, 298), (182, 274), (240, 259), (296, 256), (350, 264), (394, 283), (420, 306), (436, 334)], 17, tone)
    ink(b, [(176, 532), (166, 560), (160, 600), (150, 644)], 17, tone); ink(b, [(394, 530), (402, 560), (406, 600), (412, 628)], 17, tone)
    ink(b, [(146, 508), (166, 521), (190, 532), (222, 542)], 17, tone); ink(b, [(352, 544), (380, 534), (404, 521), (430, 504)], 17, tone)
    ink(b, [(100, 792), (160, 792), (210, 795), (260, 804)], 17, tone); ink(b, [(330, 804), (380, 796), (420, 792), (456, 786)], 17, tone)
    for area in brows:
        fill(b, area, white)
    b = heal(b); save("WizardBody", b)
    shut("Wizard", b, white, [(200, 411, 18, 21), (362, 406, 18, 21)], [], tone, 13)

    bows = np.zeros_like(art)
    for area in brows:
        ink_only = cut(art, area); ink_only[..., 3] *= np.clip((0.80 - ink_only[..., :3].mean(2)) / 0.35, 0, 1); over(bows, ink_only[..., :3], ink_only[..., 3])
    save("WizardBrows", bows)
    save("WizardHat", cut(art, hat))
    for name, area, joint in (("WizardHand", left, (168, 566)), ("WizardStaff", right, (398, 566))):
        arm = np.zeros_like(art); fill(arm, oval(*joint, 27, 27), white)  # The shoulder: plain paper that covers the seam however the arm swings.
        part = cut(art, area); over(arm, part[..., :3], part[..., 3]); save(name, arm)
    for name, area, y, x0, x1 in (("WizardLegA", [(120, 900), (120, 850), (172, 850), (172, 812), (208, 812), (208, 900)], 813, 174, 206), ("WizardLegB", [(350, 900), (356, 814), (392, 814), (392, 850), (440, 850), (440, 900)], 815, 360, 390)):
        save(name, grow_up(cut(art, area), y, x0 - 2, x1 + 2, 60, 24))


def doodle():
    """The little cat from the notebook: the same pencil lines, on the bit of paper they were drawn on."""
    line = np.asarray(Image.open(Path(__file__).resolve().parent / "intro/DoodleCat.png").convert("RGBA")).astype(np.float32) / 255
    wall = line[..., 3] > 0.25
    for _ in range(4):  # Closes the small gaps between the strokes.
        wall = wall | np.roll(wall, 1, 0) | np.roll(wall, -1, 0) | np.roll(wall, 1, 1) | np.roll(wall, -1, 1)
    seed = np.zeros_like(wall); seed[0] = seed[-1] = True; seed[:, 0] = seed[:, -1] = True
    paper = ~spread(seed, ~wall)
    for _ in range(4):
        paper = paper & np.roll(paper, 1, 0) & np.roll(paper, -1, 0) & np.roll(paper, 1, 1) & np.roll(paper, -1, 1)
    b = np.zeros_like(line); over(b, np.broadcast_to(np.float32([0.985, 0.975, 0.95]), line.shape[:2] + (3,)), np.clip(soften(paper.astype(np.float32), 1), 0, 1))
    over(b, line[..., :3] * 0.72, np.clip(line[..., 3] * 1.15, 0, 1)); save("DoodleBody", b)
    shut("Doodle", b, (0.985, 0.975, 0.95), [(142, 215, 17, 20), (250, 215, 17, 20)], [], 0.28, 9)


# ---- From level 3 on. Each one has its own grain, so it comes out the same whichever others are made along with it. ----

def joined(s, *areas):
    """One mask for several areas."""
    return np.maximum.reduce([inside(s, a) for a in areas])


def taken(art, mask):
    p = art.copy(); p[..., 3] *= mask
    return tidy(p)


def baron_brainfreeze():
    """Cut like the captain: his hand belongs to the scoop, and the end of the arm is round so that the hand can turn on it."""
    cut_parts.rng = np.random.default_rng(301)
    art = load("Enemies/BaronBrainfreeze.png"); tone = (68, 67, 65); s = art.shape; d = Drawing(s[1], s[0], 301); sleeve_color = tint(art, 665, 515, 725, 555) * 255
    hat = [[(270, 56), (300, 56), (312, 64), (314, 14), (336, 12), (362, 38), (374, 0), (392, 0), (404, 40), (414, 84), (400, 150), (340, 150), (318, 132), (300, 116), (268, 70)], oval(398, 144, 75, 64),
           [(408, 110), (414, 84), (440, 48), (476, 26), (492, 36), (488, 50), (462, 58), (436, 88), (436, 110)]]
    scoop = [(600, 100), (790, 100), (790, 365), (845, 375), (845, 570), (764, 570), (762, 522), (757, 498), (757, 470), (740, 474), (716, 470), (704, 458), (690, 430), (696, 398), (722, 388), (700, 306), (600, 300)]
    arm_area = [(641, 499), (676, 490), (700, 470), (704, 456), (716, 468), (740, 472), (758, 468), (756, 500), (750, 524), (736, 552), (700, 575), (655, 588), (646, 580), (645, 520)]
    hand = [(0, 515), (168, 515), (158, 530), (143, 548), (140, 575), (140, 590), (134, 606), (122, 618), (128, 720), (0, 720)]
    feet = [(170, 900), (170, 806), (225, 800), (244, 786), (260, 793), (300, 801), (330, 806), (335, 900)], [(465, 900), (470, 805), (500, 801), (540, 792), (556, 785), (575, 800), (630, 806), (630, 900)]
    b = art.copy(); gone = joined(s, *hat); b[..., 3] *= 1 - gone
    for area in (scoop, arm_area, hand) + feet:
        erase(b, area)
    erase(b, [(300, 60), (500, 60), (500, 166), (470, 156), (440, 146), (400, 142), (360, 146), (330, 156), (300, 166)])
    # Sauce where the cherry sat.
    top = curve([(280, 188), (320, 172), (360, 161), (400, 157), (440, 160), (480, 171), (520, 193)], 5)
    under = np.zeros_like(art); m = inside(s, np.vstack([top, [(520, 216), (440, 212), (360, 212), (280, 216)]]))
    d.rub(under, m, (134, 86, 62), 2); d.rub(under, m, (112, 70, 50), 0.35, -36, 30, 2.6); d.flecks(under, m, -38, 0.05); over(under, b[..., :3], b[..., 3]); b = under
    d.line(b, top, 22, tone, only=around(s, hat, 3))
    d.line(b, [(612, 486), (628, 506), (640, 530), (644, 556), (643, 580), (640, 600)], 21, tone, only=around(s, [arm_area], 3))
    d.line(b, [(172, 508), (158, 534), (151, 560), (150, 588), (155, 612)], 21, tone, only=around(s, [hand], 3))
    d.line(b, [(215, 766), (250, 779), (290, 789), (330, 796), (370, 799), (430, 799), (470, 796), (510, 789), (550, 778), (585, 766)], 21, tone, only=around(s, feet, 3))
    b = tidy(b); save("BaronBrainfreezeBody", heal(b))
    shut("BaronBrainfreeze", b, borrow(b, 80, 0), [(320, 473, 23, 23), (480, 472, 23, 23)],
         [[(264, 394), (292, 394), (366, 440), (360, 460), (345, 460), (266, 420)], [(430, 440), (520, 390), (532, 404), (526, 420), (440, 460)]], tone, 13, d.line)
    save("BaronBrainfreezeHat", taken(art, gone))

    held = cut(art, scoop); d.line(held, [(703, 446), (710, 464), (728, 474), (746, 472), (760, 462)], 20, tone)
    save("BaronBrainfreezeScoop", held)
    def sleeve(points, lines):
        part = np.zeros_like(art); m = inside(s, points); d.rub(part, m, sleeve_color, 2); d.rub(part, m, sleeve_color * 1.08, 0.4, -52, 34, 2.4); d.flecks(part, m, -52, 0.05, (190, 198, 202))
        for l in lines:
            d.line(part, l, 21, tone)
        return part
    # Short at the shoulder, or it would peep out on the other side when the arm goes round.
    arm = sleeve([(594, 511), (660, 506), (716, 462), (722, 436), (748, 436), (756, 480), (720, 542), (660, 570), (594, 572)],
                 [[(598, 511), (620, 509), (656, 506), (690, 490)], [(598, 574), (620, 573), (656, 572), (690, 566)], [(712, 470), (713, 440), (728, 424), (746, 430), (752, 452), (756, 490)]])
    piece = cut(art, arm_area); over(arm, piece[..., :3], piece[..., 3]); save("BaronBrainfreezeArm", arm)
    arm = sleeve([(128, 540), (170, 534), (220, 532), (220, 590), (170, 590), (128, 594)], [[(124, 532), (170, 524), (222, 524)], [(124, 600), (170, 596), (222, 596)]])
    piece = cut(art, hand); over(arm, piece[..., :3], piece[..., 3]); save("BaronBrainfreezeHand", arm)
    for name, area, x0, x1 in (("LegA", [(170, 900), (170, 810), (335, 810), (335, 900)], 242, 332), ("LegB", [(465, 900), (465, 810), (630, 810), (630, 900)], 468, 556)):
        save("BaronBrainfreeze" + name, grow_up(cut(art, area), 811, x0, x1, 80, 9))


def king_mega_melt():
    """Boots, arms and the olive come off. The stick of the olive leaves a hole in the bun."""
    cut_parts.rng = np.random.default_rng(302)
    art = load("Enemies/KingMegaMelt.png"); tone = (58, 57, 55); s = art.shape; d = Drawing(s[1], s[0], 302)
    olive = [oval(465, 92, 64, 51), [(464, 60), (466, 34), (474, 0), (498, 0), (496, 34), (488, 62)], [(448, 130), (472, 130), (467, 165), (461, 201), (437, 197), (444, 160)]]
    left = [(0, 440), (130, 440), (139, 462), (141, 474), (145, 490), (153, 504), (163, 516), (152, 528), (142, 541), (135, 553), (126, 580), (126, 700), (0, 700)]
    right = [(893, 440), (756, 440), (749, 462), (746, 476), (742, 494), (731, 512), (742, 526), (752, 540), (758, 554), (766, 580), (766, 700), (893, 700)]
    feet = [(200, 900), (200, 800), (262, 779), (282, 782), (320, 787), (358, 791), (362, 900)], [(532, 900), (536, 791), (580, 787), (610, 782), (626, 778), (690, 800), (690, 900)]
    b = art.copy(); gone = joined(s, *olive); wide = np.clip(soften(gone.copy(), 2) * 4, 0, 1)
    b[..., 3] *= 1 - wide * (np.arange(s[0])[:, None] < 168)
    for area in (left, right) + feet:
        erase(b, area)
    bun = np.zeros_like(art); stick = np.clip(soften(inside(s, [(436, 160), (474, 160), (468, 208), (430, 206)]), 2), 0, 1)
    d.rub(bun, stick, (232, 172, 92), 2); d.rub(bun, stick, (222, 158, 76), 0.6, -30, 34, 2.6); d.flecks(bun, stick, -30, 0.08); over(b, bun[..., :3], bun[..., 3])
    erase(b, [(425, 120), (480, 120), (480, 153), (425, 153)])
    d.line(b, [(392, 159), (430, 160), (470, 161), (510, 163)], 17, tone, only=around(s, [[(428, 140), (478, 140), (478, 175), (428, 175)]], 4))
    d.line(b, [(428, 197), (446, 200), (462, 205)], [7, 12, 8], (92, 58, 40))
    d.line(b, [(150, 440), (148, 466), (153, 488), (165, 505), (182, 514)], 15, tone, only=around(s, [left], 3)); d.line(b, [(171, 516), (158, 532), (147, 548), (140, 562)], 16, tone, only=around(s, [left], 3))
    d.line(b, [(738, 440), (738, 470), (734, 492), (721, 506), (704, 514)], 15, tone, only=around(s, [right], 3)); d.line(b, [(721, 512), (735, 527), (745, 542), (752, 558)], 16, tone, only=around(s, [right], 3))
    for l in ([(230, 765), (280, 776), (320, 782), (360, 785), (400, 787)], [(500, 788), (545, 785), (590, 781), (625, 775), (670, 764)]):
        d.line(b, l, 19, tone, only=around(s, feet, 3))
    b = tidy(b); save("KingMegaMeltBody", heal(b))
    shut("KingMegaMelt", b, borrow(b, 88, 16), [(348, 343, 25, 26), (537, 342, 25, 26)],
         [[(284, 284), (306, 250), (408, 290), (400, 330), (386, 330)], [(480, 318), (482, 290), (580, 246), (602, 284), (500, 330)]], tone, 14, d.line)
    top = taken(art, gone); d.line(top, [(441, 197), (450, 199), (459, 200)], 8, tone); save("KingMegaMeltOlive", top)
    # The cut keeps clear of the body's own outline.
    for name, area, x, way in (("KingMegaMeltHand", left, 128, 1), ("KingMegaMeltArm", right, 765, -1)):
        arm = np.zeros_like(art)
        def at(points): return [(x + way * u, y) for u, y in points]
        m = inside(s, at([(0, 488), (30, 478), (86, 478), (86, 536), (30, 538), (0, 546)]))
        d.rub(arm, m, (150, 95, 62), 2); d.rub(arm, m, (134, 82, 52), 0.4, -50 * way, 34, 2.6); d.flecks(arm, m, -50 * way, 0.07, (206, 164, 136))
        d.line(arm, at([(-4, 479), (30, 473), (88, 474)]), 18, tone); d.line(arm, at([(-4, 550), (30, 543), (88, 542)]), 18, tone)
        piece = cut(art, [(u - 7 * way * (y < 560), y) for u, y in area]); over(arm, piece[..., :3], piece[..., 3]); save(name, arm)
    for name, area, x0, x1 in (("LegA", [(200, 900), (200, 804), (362, 804), (362, 900)], 268, 360), ("LegB", [(530, 900), (530, 804), (690, 804), (690, 900)], 536, 626)):
        save("KingMegaMelt" + name, grow_up(cut(art, area), 805, x0, x1, 80, 20))


# ---- Drawing from nothing ----

class Drawing:
    """Wax on a see-through picture. Strokes lie in one direction, and the crayon only sticks to the tops of the paper's bumps. Colours go to 255."""
    def __init__(self, w, h, seed):
        self.rng = np.random.default_rng(seed); self.shape = (h, w); self.turn = 0
        self.teeth = [tooth(self.shape, self.rng, n) for n in (0.9, 0.9, 1.1, 1.1)]
        self.blots = [even(blur(self.rng.normal(size=self.shape), 9)) for _ in range(3)]
        self.ys, self.xs = np.mgrid[0:h, 0:w].astype(np.float32)

    def sheet(self):
        return np.zeros(self.shape + (4,), np.float32)

    def tooth(self):
        self.turn += 1
        return self.teeth[self.turn % 4]

    def streaks(self, angle, long=40.0, thin=2.6):
        """Noise drawn out along the strokes, evenly spread from 0 to 1."""
        h, w = self.shape; a = math.radians(angle); fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None]
        u = fx * math.cos(a) + fy * math.sin(a); v = -fx * math.sin(a) + fy * math.cos(a)
        def drawn(long, thin):
            n = np.fft.irfft2(np.fft.rfft2(self.rng.normal(size=self.shape)) * np.exp(-2 * math.pi ** 2 * ((u * long) ** 2 + (v * thin) ** 2)), self.shape)
            return n / n.std()
        return even(drawn(long, thin) + 0.8 * drawn(long * 1.3, thin * 2.6))

    def rub(self, base, mask, color, press, angle=-38, long=40.0, thin=2.6, hard=2.6):
        """Colours in. Press is how much of the paper gets covered, here or at each place: nothing at 0, all of it at 1."""
        rough = even(self.streaks(angle, long, thin) * 0.86 + self.tooth() * 0.24)
        tone = 1 + 0.12 * (self.streaks(angle, long * 1.2, thin * 1.4) - 0.5) + 0.05 * (self.tooth() - 0.5)
        over(base, np.clip(np.asarray(color, np.float32) / 255 * tone[..., None], 0, 1).astype(np.float32),
             (np.clip((press * (1 + 1 / hard) - rough) * hard, 0, 1) * mask).astype(np.float32))

    def flecks(self, base, mask, angle=-38, much=0.13, color=(255, 252, 240)):
        """Where the wax skipped, the paper shows: thin, and along the strokes."""
        press = much * (0.35 + 1.3 * self.blots[0]); rough = 1 - even(self.streaks(angle, 20, 1.5) * 0.75 + self.tooth() * 0.35)
        over(base, np.broadcast_to(np.asarray(color, np.float32) / 255, base[..., :3].shape), (np.clip((press - rough) * 9, 0, 0.85) * mask).astype(np.float32))

    def near(self, points, widths, pad=8):
        """A box around a line, and how far outside of the line every pixel in it lies. The line may get wider and thinner on its way."""
        p = np.asarray(points, np.float32); w = np.atleast_1d(np.asarray(widths, np.float32)); r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(w)), w) / 2
        m = r.max() + pad; lo = np.maximum(p.min(0) - m, 0).astype(int); hi = np.maximum((p.max(0) + m + 1).astype(int), lo)
        box = np.s_[lo[1]:hi[1], lo[0]:hi[0]]; xx, yy = self.xs[box], self.ys[box]; best = np.full(xx.shape, 1e9, np.float32)
        for a, b, ra, rb in zip(p[:-1], p[1:], r[:-1], r[1:]):
            d = b - a; t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / max(1e-6, float(d @ d)), 0, 1)
            best = np.minimum(best, np.hypot(xx - a[0] - d[0] * t, yy - a[1] - d[1] * t) - ra - (rb - ra) * t)
        return box, best

    def steady(self, points, size, reach=34):
        """The same line by a hand that is not perfectly steady."""
        p = np.asarray(points, float); along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); knots = np.arange(0, along[-1] + 2 * reach, reach)
        return p + np.stack([np.interp(along, knots, self.rng.normal(0, size, len(knots))) for _ in (0, 1)], 1)

    def put(self, base, box, color, alpha):
        part = base[box]; over(part, np.broadcast_to(np.asarray(color, np.float32), part[..., :3].shape), alpha.astype(np.float32)); base[box] = part

    def line(self, base, points, width, color, shake=0.8, smooth=True, only=None):
        """A wax line: blotchy, flecked with paper, a little frayed at the edges. Only says where to draw it."""
        box, d = self.near(self.steady(curve(points, 5) if smooth else points, shake), width)
        t, t2, blot = self.tooth()[box], self.tooth()[box], self.blots[self.turn % 3][box]
        speck = np.clip((t2 - 0.80 + 0.10 * (blot - 0.5) + np.clip(d / float(np.max(width)) + 0.28, 0, 0.3) * 0.5) * 4, 0, 1)[..., None] * 0.23
        c = np.clip(np.asarray(color, np.float32) / 255 * (0.94 + 0.14 * blot[..., None]), 0, 1)
        self.put(base, box, c + (1 - c) * speck, np.clip(0.5 - (d + (t - 0.5) * 2.5 + (blot - 0.5) * 1.8) / 3.4, 0, 1) * (1 if only is None else only[box]))

    def brow(self, base, a, b, wide):
        """A few strokes of the same crayon, with their ends sticking out."""
        a, b = np.array(a, float), np.array(b, float); d = b - a; n = np.array([-d[1], d[0]]) / np.hypot(*d)
        for off, s, e in ((-0.28, 0.03, 1.0), (0.0, -0.05, 0.98), (0.28, 0.02, 1.02), (0.1, 0.0, 1.0)):
            self.line(base, [a + d * s + n * off * wide, a + d * 0.5 + n * (off * wide - 1.5), a + d * e + n * off * wide * 0.7], wide * 0.55, INKY, 0.6)

    def bumpy(self, points, size, low, high):
        """A crispy edge: uneven little bulges all the way round."""
        p = np.asarray(curve(list(points) + [points[0]], 3)); along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); cuts = [0.0]
        while cuts[-1] < along[-1]:
            cuts.append(cuts[-1] + self.rng.uniform(low, high))
        cuts = np.array(cuts) * along[-1] / cuts[-1]; much = self.rng.uniform(0.45, 1.25, len(cuts))
        i = np.clip(np.searchsorted(cuts, along, "right") - 1, 0, len(cuts) - 2); u = (along - cuts[i]) / (cuts[i + 1] - cuts[i])
        d = np.roll(p, -3, 0) - np.roll(p, 3, 0); n = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.hypot(*d.T), 1e-3)[:, None]
        q = p + n * (np.sin(u * np.pi) ** 0.8 * much[i] * size - size * 0.4)[:, None]
        for _ in range(3):
            q = (np.roll(q, 1, 0) + q + np.roll(q, -1, 0)) / 3
        return q


INKY = (46, 40, 40)
CRUST = (70, 45, 33)


def stacked(name, layers):
    """The whole drawing, for looking at and for stickers: all pieces as they lie on each other at rest."""
    whole = layers[0].copy()
    for l in layers[1:]:
        over(whole, l[..., :3], l[..., 3])
    save("../Enemies/" + name, whole)


def tater_tot():
    d = Drawing(690, 680, 51); rng = d.rng; s = d.shape
    def at(points): return [((x - 325) * 1.105 + 345, (y - 60) * 1.105 + 17) for x, y in points]
    def crust(base, mask, dark):
        d.rub(base, mask, (253, 240, 206), 2); d.rub(base, mask, (246, 190, 98), 1.02, -38, 46, 2.6, 2.0)
        d.rub(base, mask, (234, 164, 70), np.clip(0.34 + dark * 0.6, 0, 1), -33, 44, 3.4, 1.6); d.rub(base, mask, (207, 126, 44), np.clip(dark * 1.2 - 0.10, 0, 0.95), -42, 36, 3.2, 1.8)
        d.rub(base, mask, (160, 88, 32), np.clip(dark * 1.1 - 0.62, 0, 0.8), -30, 24, 2.4, 2.0); d.flecks(base, mask)
    def limb(name, points, fingers, dark):
        part = d.sheet(); points = curve(at(points), 4); crust(part, inside(s, points), np.full(s, dark)); d.line(part, points, 19, CRUST, smooth=False)
        for l in fingers:
            d.line(part, at(l), 11, CRUST, 0.4)
        save("TaterTot" + name, part); return part
    limbs = [
        limb("Arm", [(200, 284), (160, 294), (138, 304), (108, 318), (74, 342), (50, 374), (42, 404), (50, 428), (66, 436), (82, 431), (98, 431), (108, 417), (104, 397), (116, 380), (138, 366), (200, 352)],
             [[(67, 434), (63, 420), (68, 410)], [(86, 430), (83, 418), (88, 409)]], 0.35),
        limb("Hand", [(455, 312), (498, 324), (532, 340), (563, 366), (587, 400), (600, 438), (599, 468), (583, 486), (562, 489), (546, 483), (530, 479), (522, 463), (532, 444), (540, 430), (524, 408), (500, 392), (455, 378)],
             [[(563, 488), (566, 474), (561, 464)], [(545, 482), (545, 470), (540, 460)]], 0.55),
        limb("LegA", [(184, 470), (184, 540), (182, 572), (180, 592), (160, 598), (142, 612), (138, 630), (152, 643), (190, 645), (222, 641), (234, 626), (236, 592), (243, 540), (246, 470)], [], 0.5),
        limb("LegB", [(372, 470), (380, 540), (382, 592), (384, 626), (398, 640), (436, 645), (464, 642), (474, 627), (462, 610), (440, 600), (434, 574), (434, 540), (430, 470)], [], 0.6)]

    b = d.sheet()
    edge = d.bumpy(at([(176, 104), (206, 74), (250, 68), (296, 64), (342, 62), (388, 68), (432, 70), (474, 86), (496, 118), (500, 160), (498, 210), (504, 262), (508, 318), (503, 376), (504, 430), (494, 482), (462, 520),
                       (412, 538), (360, 543), (308, 540), (254, 534), (202, 522), (160, 494), (142, 448), (140, 392), (148, 334), (152, 282), (150, 230), (156, 172), (162, 132)]), 13, 30, 84)
    m = inside(s, edge); x = (d.xs - 345) / 205; y = (d.ys - 290) / 285
    depth = blur(m.astype(float), 34) * 2 - 1  # 0 at the edge, 1 well inside.
    lump = d.blots[0] * 0.5 + even(blur(rng.normal(size=s), 20)) * 0.5
    crust(b, m, np.clip(np.clip(1.0 - depth * 1.02, 0, 1) * np.clip(0.75 + 0.42 * x + 0.42 * y, 0.45, 1.5) + 0.34 * (lump - 0.5) + 0.03, 0, 1.1))
    # Light falls on the upper left.
    d.rub(b, m, (255, 218, 136), np.clip(0.62 - 0.75 * np.hypot(x + 0.2, (y + 0.15) * 0.9) + 0.25 * (lump - 0.5), 0, 0.6), -42, 44, 3.4, 2.4)
    # Crispy bits, and little cracks.
    for px, py, r in ((190, 452, 15), (214, 484, 18), (262, 506, 13), (430, 470, 20), (462, 436, 14), (398, 505, 14), (474, 300, 12), (470, 210, 13), (172, 210, 11), (430, 120, 13), (236, 132, 12), (470, 366, 11), (168, 392, 11), (330, 505, 11)):
        (px, py), = at([(px, py)]); far = np.hypot((d.xs - px) / 1.45, d.ys - py) / r
        d.rub(b, m, (164, 92, 36), np.clip(0.95 - far * 0.55 + 0.3 * (lump - 0.5), 0, 0.72), -32, 14, 2.4, 2.2)
    for l, w in (([(205, 140), (222, 154), (244, 160), (258, 158)], 8), ([(300, 163), (330, 169), (366, 166)], 8), ([(398, 162), (426, 164), (446, 156), (462, 142)], 8), ([(336, 114), (352, 110), (370, 113)], 7),
                 ([(190, 176), (194, 192), (204, 206)], 7), ([(466, 192), (454, 202), (448, 218)], 7), ([(458, 290), (450, 306), (454, 322)], 7), ([(174, 382), (182, 402), (194, 408)], 7), ([(210, 452), (220, 470), (240, 476)], 7),
                 ([(388, 466), (404, 464), (414, 456)], 7), ([(440, 410), (436, 430), (424, 444)], 7), ([(470, 430), (466, 452), (454, 464)], 7), ([(300, 484), (318, 492), (338, 488)], 7), ([(250, 96), (264, 90), (280, 92)], 6)):
        d.line(b, at(l), [w * 0.45, w, w * 0.45], (128, 70, 30), 0.5)
    d.line(b, np.vstack([edge, edge[:3]]), 21, CRUST, 0.5, smooth=False)

    def face(closed):
        f = b.copy()
        for eye, px, py in (((222, 296), 4, -2), ((366, 304), -7, 2)):
            (ex, ey), = at([eye])
            if closed:
                d.line(f, [(ex - 36, ey + 6), (ex - 15, ey + 19), (ex + 15, ey + 19), (ex + 36, ey + 6)], 13, INKY, 0.5)
                continue
            white = oval(ex, ey, 40, 45)
            d.rub(f, inside(s, white), (254, 253, 250), 0.99); d.line(f, np.vstack([white, white[:2]]), 11, INKY, 0.5, smooth=False); d.line(f, [(ex + px, ey + py - 3), (ex + px, ey + py + 3)], 44, INKY, 0)
        for l in ([(190, 232), (262, 272)], [(410, 244), (318, 282)]):
            d.brow(f, *at(l), 24)
        d.line(f, at([(262, 268), (268, 258)]), 10, INKY, 0.3); d.line(f, at([(319, 279), (312, 262)]), 10, INKY, 0.3)
        d.line(f, at([(248, 376), (262, 360), (286, 354), (310, 360), (328, 386)]), [11, 14, 14, 11], INKY, 0.5)
        return f
    awake = face(False); save("TaterTotBody", awake); save("TaterTotBlink", face(True)); stacked("TaterTot", limbs + [awake])


def spaghetti_slinger():
    """Every noodle is drawn for itself, from the back of the tangle to the front, so they really lie over and under each other."""
    d = Drawing(796, 808, 77); s = d.shape; line, rind, coal = (118, 64, 24), (74, 45, 28), (62, 60, 64)
    def at(*points): return [((x - 1000) * 1.2 + 398, (y - 55) * 1.2 + 17) for x, y in points]

    def noodle(base, points, width=27, deep=0.0, gap=5.5):
        """Brown on both sides, yellow in between, darker below and lighter on top. Without a gap it has no edge, for joining two."""
        p = d.steady(curve(points, 6), 1.2, 50); wide = np.atleast_1d(np.asarray(width, float)); thick = float(wide.max())
        if gap > 0:
            d.line(base, p, wide + gap * 2, line, 0, smooth=False)
        box, far = d.near(p, wide, 14); light, dark = np.array([250, 206, 98]), np.array([226, 152, 54])
        d.put(base, box, (light * (1 - deep) + dark * deep) / 255, np.clip(0.5 - (far + (d.tooth()[box] - 0.5) * 2.2) / 2.4, 0, 1))
        way = np.roll(p, -2, 0) - np.roll(p, 2, 0); down = np.stack([-way[:, 1], way[:, 0]], 1) / np.maximum(np.hypot(*way.T), 1e-3)[:, None]; down[:2] = down[2]; down[-2:] = down[-3]
        down *= np.where(down[:, 1:] < 0, -1, 1)
        for off, w, color, much in ((0.27, 0.36, (224, 146, 48), 0.62), (-0.22, 0.24, (255, 234, 160), 0.55)):
            part, side = d.near(p + down * thick * off, wide * w); full = np.full(s, 1e3, np.float32); full[box] = far + wide.max() * 0.03
            d.put(base, part, np.float32(color) / 255, np.clip((0.95 - d.tooth()[part]) * 2.2, 0, 1) * np.clip(0.5 - side / 4, 0, 1) * np.clip(0.5 - full[part] / 2, 0, 1) * much)

    def rimmed(part):
        """The dark line around everything on this piece."""
        near = blur((part[..., 3] > 0.5).astype(float), 6); edge = d.sheet(); c = np.float32(rind) / 255 * (0.94 + 0.16 * d.blots[0][..., None])
        speck = (np.clip((d.tooth() - 0.82) * 4, 0, 1) * 0.22)[..., None]
        over(edge, (c + (1 - c) * speck).astype(np.float32), np.clip((near - 0.055 - (d.tooth() - 0.5) * 0.05) * 16, 0, 1).astype(np.float32)); over(edge, part[..., :3], part[..., 3])
        return edge

    def meatball(base, x, y, r):
        edge = d.bumpy(oval(x, y, r, r * 0.95), 9, 18, 34); m = inside(s, edge); dx = (d.xs - x) / r; dy = (d.ys - y) / r
        d.rub(base, m, (172, 104, 64), 2); d.rub(base, m, (122, 66, 38), np.clip(0.25 + 0.45 * (dx * 0.6 + dy * 0.8), 0, 0.95), -38, 20, 2.6)
        d.rub(base, m, (186, 116, 72), np.clip(0.5 - 0.9 * np.hypot(dx + 0.35, dy + 0.4), 0, 0.6), -38, 16, 2.4); d.flecks(base, m, -38, 0.10)
        for px, py, n in ((-0.45, 0.1, 10), (0.1, -0.45, 12), (0.35, 0.2, 11), (-0.1, 0.45, 9), (0.55, -0.25, 8), (-0.5, -0.4, 8)):
            d.line(base, [(x + px * r - n, y + py * r), (x + px * r, y + py * r - n * 0.6), (x + px * r + n, y + py * r + 2)], [4, 8, 4], (74, 38, 26), 0.4)
        d.line(base, np.vstack([edge, edge[:3]]), 12, (52, 36, 32), 0.4, smooth=False)

    def raised(ball):
        part = d.sheet()
        if ball:
            noodle(part, [(99, 266), (95, 250), (93, 236)], 44); meatball(part, 96, 176, 62)
        noodle(part, [(360, 476), (290, 474), (215, 458), (150, 410), (116, 345), (104, 282)], [32, 32, 31, 30, 30, 32])
        for l in ([(108, 284), (136, 262), (150, 232)], [(100, 280), (112, 252), (112, 222)], [(94, 280), (84, 252), (76, 226)], [(92, 290), (62, 268), (44, 236)]) if ball else \
                 ([(108, 284), (140, 262), (164, 236)], [(104, 280), (112, 244), (114, 204)], [(98, 280), (80, 248), (66, 214)], [(94, 290), (58, 276), (28, 262)]):
            noodle(part, l, [24, 22, 21], gap=5)
        noodle(part, [(104, 306), (103, 293), (102, 279)], [31, 40, 38], gap=0)
        return rimmed(part)
    arm = raised(True); save("SpaghettiSlingerArm", arm); save("SpaghettiSlingerArmEmpty", raised(False))
    hand = d.sheet(); noodle(hand, at((1120, 440), (1185, 436), (1240, 456), (1276, 498), (1290, 536)), [32, 32, 31, 30, 32])
    for l in (at((1284, 528), (1266, 548), (1262, 566)), at((1288, 530), (1284, 560), (1286, 582)), at((1294, 528), (1304, 552), (1308, 570))):
        noodle(hand, l, [24, 22, 21], gap=5)
    noodle(hand, at((1284, 512), (1288, 524), (1289, 536)), [31, 40, 36], gap=0); hand = rimmed(hand); save("SpaghettiSlingerHand", hand)
    legs = []
    for name, l in (("LegA", at((964, 540), (954, 590), (944, 630), (934, 660), (916, 677), (890, 682))), ("LegB", at((1098, 540), (1110, 590), (1118, 630), (1126, 660), (1146, 677), (1172, 682)))):
        leg = d.sheet(); noodle(leg, l, [32, 31, 31, 34, 42, 38]); legs.append(rimmed(leg)); save("SpaghettiSlinger" + name, legs[-1])

    b = d.sheet()
    def ring(a, z, r, start, wobble=0.03):
        """Part of a round through the tangle. Angles go against the clock from the right."""
        t = np.linspace(0, 1, 11); turn = np.radians(a + (z - a) * t); r = r + wobble * np.sin(t * 3 * np.pi + start)
        return list(zip(440 + np.cos(turn) * 252 * r, 442 - np.sin(turn) * 232 * r))
    m = inside(s, ring(0, 360, 0.86, 0, 0)); d.rub(b, m, (178, 100, 34), 2); d.rub(b, m, (206, 130, 46), 0.5, -20)
    # Loose ends and loops that hang out behind.
    noodle(b, at((1180, 360), (1232, 316), (1276, 330), (1280, 378), (1236, 400)), 24); noodle(b, at((880, 300), (838, 262), (812, 290), (790, 276)), 23)
    noodle(b, at((1060, 250), (1010, 200), (955, 190), (905, 218), (880, 262)), 25, 0.2)
    for a, z, rounds in ((84, -100, ((0.90, 0.35, 0.3), (0.79, 0.5, 0.8), (0.68, 0.6, 1.4))), (280, 92, ((0.90, 0.3, 2), (0.79, 0.45, 2.5), (0.68, 0.55, 3))),
                         (188, 372, ((0.93, 0.3, 1), (0.82, 0.4, 1.5), (0.70, 0.5, 2))), (190, 20, ((0.90, 0.0, 4), (0.79, 0.1, 4.4), (0.68, 0.2, 5)))):
        for r, deep, start in rounds:
            noodle(b, ring(a, z, r, start), 27, deep)
    # The face lies in the middle of the nest.
    (fx, fy), = at((1000, 392)); m = np.clip(blur(inside(s, oval(fx, fy, 150, 126)).astype(float), 3), 0, 1); x = (d.xs - fx) / 150; y = (d.ys - fy) / 126
    d.rub(b, m, (255, 240, 190), 2); d.rub(b, m, (253, 214, 100), 0.97, -38, 46, 2.8, 2.2)
    d.rub(b, m, (240, 172, 62), np.clip(np.hypot(x, y) * 1.3 - 0.55 + 0.2 * y, 0, 1) * 0.55, -34, 38, 3, 1.9); d.flecks(b, m, -38, 0.14)
    # Noodles that frame it. Their ends go under the two that come last.
    for deep, *l in ((0, (836, 400), (852, 346), (890, 290), (960, 262), (1040, 262)), (0.1, (842, 470), (872, 400), (872, 340), (920, 292), (990, 286)), (0, (1060, 240), (1130, 262), (1180, 320), (1184, 392), (1150, 452), (1096, 500)),
                     (0.15, (1030, 262), (1092, 272), (1140, 318), (1150, 378), (1124, 440), (1080, 486)), (0.05, (1120, 250), (1050, 284), (980, 296), (920, 282), (872, 300), (838, 346)),
                     (0.15, (840, 520), (900, 560), (960, 586), (1040, 590), (1120, 570), (1180, 520)), (0.1, (826, 440), (850, 494), (910, 540), (990, 560), (1070, 552)),
                     (0, (832, 452), (880, 500), (950, 512), (1020, 484), (1080, 478), (1130, 506), (1190, 492), (1236, 440)), (0.05, (840, 494), (910, 540), (990, 538), (1050, 508), (1110, 512), (1160, 536), (1216, 500))):
        noodle(b, at(*l), 27, deep)
    noodle(b, at((960, 226), (900, 270), (872, 320), (880, 360), (864, 410), (838, 440)), 25, 0.05)
    noodle(b, at((1222, 392), (1176, 404), (1132, 440), (1122, 488), (1154, 516), (1190, 490), (1180, 446), (1150, 426), (1122, 432)), 24, 0.05)
    noodle(b, at((1060, 232), (960, 222), (890, 256), (846, 312), (824, 380), (828, 450), (862, 520), (872, 566), (846, 604), (812, 606)), 26)
    noodle(b, at((1120, 232), (1180, 268), (1226, 330), (1240, 400), (1226, 470), (1184, 524), (1180, 560), (1206, 594)), 26)
    d.flecks(b, (b[..., 3] > 0.5) * 1.0, -38, 0.05, (255, 246, 214)); b = heal(rimmed(b))

    def face(closed):
        f = b.copy()
        for eye in ((936, 390), (1050, 394)):
            (ex, ey), = at(eye)
            if closed:
                d.line(f, [(ex - 26, ey + 2), (ex - 10, ey + 13), (ex + 10, ey + 13), (ex + 26, ey + 2)], 11, INKY, 0.4)
            else:
                d.line(f, [(ex, ey - 7), (ex, ey + 7)], 40, INKY, 0)
        d.brow(f, *at((906, 332), (972, 366)), 20); d.brow(f, *at((1094, 338), (1016, 370)), 20)
        d.line(f, at((960, 444), (974, 430), (996, 424), (1018, 430), (1034, 450)), [9, 12, 12, 9], INKY, 0.4)
        return f
    awake = face(False); save("SpaghettiSlingerBody", awake); save("SpaghettiSlingerBlink", face(True))

    hat = d.sheet()
    for n, l in enumerate((at((1012, 150), (1012, 190), (1006, 222), (1050, 238), (1104, 250), (1158, 256), (1164, 220), (1176, 176)),
                           at((1016, 172), (992, 148), (988, 112), (1008, 82), (1044, 76), (1066, 58), (1104, 50), (1142, 62), (1160, 90), (1196, 92), (1226, 118), (1230, 156), (1208, 188), (1172, 196), (1140, 190), (1108, 196), (1080, 186), (1046, 186), (1016, 172)))):
        l = curve(l, 4); m = inside(s, l); x = (d.xs - 530) / 140; d.rub(hat, m, (253, 253, 251), 2)
        d.rub(hat, m, (176, 196, 218), np.clip(0.35 - 0.1 * n + 0.5 * x, 0, 0.62), -62, 40, 3.2, 2.0); d.rub(hat, m, (146, 158, 176), np.clip(0.55 * x - 0.12, 0, 0.5), -62, 34, 2.8, 2.2); d.line(hat, l, 14, coal, 0.6, smooth=False)
    for l in (at((1064, 70), (1056, 98), (1070, 126)), at((1160, 90), (1168, 112), (1152, 138), (1130, 146)), at((1060, 196), (1058, 214), (1054, 226)), at((1112, 206), (1112, 226), (1108, 238))):
        d.line(hat, l, [6, 9, 5], coal, 0.4)
    save("SpaghettiSlingerHat", hat); stacked("SpaghettiSlinger", [arm, hand] + legs + [awake, hat])


MAKE = {"Grunt": grunt, "Brute": brute, "Boss": boss, "Hopper": hopper, "Tosser": tosser, "Dasher": dasher, "Captain": captain, "Wizard": wizard, "Doodle": doodle, "Swooper": swooper, "MagnetImp": magnet_imp,
        "LockerTroll": locker_troll, "HallMonitor": hall_monitor, "TaterTot": tater_tot, "SpaghettiSlinger": spaghetti_slinger, "BaronBrainfreeze": baron_brainfreeze, "KingMegaMelt": king_mega_melt}

if __name__ == "__main__":
    only = sys.argv[1:]
    if "--clean" in only:
        at = only.index("--clean"); folder = Path(only[at + 1]); only = only[:at] + only[at + 2:]
        scans = [(f, k) for k in KINDS for f in folder.glob(k + ".*")]
        other = sorted(f.name for f in folder.glob("*.*") if f.stem not in KINDS and not f.name.startswith("."))
        if not scans or other:
            sys.exit("In %s there should only be scans named %s. Found besides: %s" % (folder, ", ".join(KINDS), ", ".join(other) or "nothing"))
        for scan, k in scans:
            print("cleaning", scan.name)
            clean(scan, k)
    if set(only) - set(MAKE):
        sys.exit("Choose from " + ", ".join(MAKE))
    for name, make in MAKE.items():
        if name in only or not only:
            make()
