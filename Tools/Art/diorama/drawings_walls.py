"""Draws what is on the big pages of zones 1 and 5 and on the boss's sign, after the mockups, with Pillow. Run: python3 drawings_walls.py

Uses the pencils of drawings_books.py. The outlines are traced from the mockups, so that rocket, cat and clouds are the same ones.
"""
import math
import random

import numpy as np
from PIL import Image, ImageFilter

import doodles
import drawings_books as B
from drawings_books import Page, circle, smooth, straight

OUT = B.OUT.parent / "walls"
CAT = OUT.parents[2] / "intro/DoodleCat.png"
GRAPHITE = (92, 82, 74)


def traced(points, k, x0, y0):
    """Pixels of an enlarged mockup to units, y up."""
    return [((x - x0) * k, (y0 - y) * k) for x, y in points]


def rocket(p, x, y, k=0.0054):
    p.place(x, y)
    t = lambda q: traced(q, k, 950, 1280)
    w, d = 0.040, 0.8
    flame = [smooth(t(q), step=0.03) for q in ([(835, 1115), (790, 1135), (765, 1185)], [(765, 1185), (795, 1180), (775, 1225), (760, 1278)], [(760, 1278), (800, 1255), (845, 1228)], [(845, 1228), (852, 1255)], [(852, 1255), (895, 1210), (903, 1155)])]
    for q in flame + [smooth(t([(835, 1125), (820, 1160), (828, 1205)])), smooth(t([(828, 1205), (860, 1190), (895, 1168)]))]:
        p.line(q, 0.036, 0.7)
    p.hatch([a for q in flame for a in q], 55, 0.07, 0.02, 0.3)
    for f in ([(893, 950), (820, 965), (780, 1000), (746, 1062)], [(1055, 1075), (1062, 1120), (1040, 1180), (985, 1240)]):
        inner = {893: [(746, 1062), (800, 1045), (850, 1045)], 1055: [(985, 1240), (980, 1190), (965, 1140)]}[f[0][0]]
        a, b = smooth(t(f)), smooth(t(inner))
        p.hatch(a + b, 62, 0.05, 0.028, 0.5)
        p.line(a, w, d); p.line(b, w, d)
    body = [smooth(t(q)) for q in ([(1150, 783), (1157, 860), (1135, 950), (1090, 1040), (1030, 1102), (962, 1142)], [(850, 1055), (880, 960), (940, 880), (1040, 810), (1150, 783)])]
    shape = body[0] + body[1]
    p.clear(shape)
    p.hatch(t([(1150, 783), (1155, 860), (1138, 902), (1080, 872), (1040, 818)]), 28, 0.045, 0.028, 0.5)
    p.hatch(smooth(t([(1140, 920), (1128, 965), (1090, 1040), (1030, 1100), (962, 1142), (1000, 1085), (1070, 1010)])), 62, 0.055, 0.022, 0.4)
    for q in body + [smooth(t([(1040, 820), (1080, 872), (1138, 902)]))]:
        p.line(q, w, d)
    c = t([(1026, 943)])[0]
    for r in (50, 36):
        p.line(circle(*c, r * k), 0.045, 0.75)
    p.hatch(circle(*c, 36 * k), 25, 0.05, 0.025, 0.42)
    nozzle = t([(850, 1066), (835, 1092), (935, 1168), (957, 1142)])
    p.hatch(nozzle, 62, 0.05, 0.022, 0.35)
    p.line(straight(nozzle, True), 0.045, d)
    fin = smooth(t([(968, 1015), (915, 1060), (885, 1110), (868, 1150)])) + smooth(t([(868, 1150), (920, 1110), (960, 1060), (968, 1015)]))
    p.clear(fin)
    p.hatch(fin, 62, 0.045, 0.025, 0.5)
    p.line(fin, w, d)


def cat(p, x, y, k=0.0036, flip=False):
    p.place(x, y, 0, 1, flip)
    t = lambda q: traced(q, k, 420, 680)
    s = lambda q, closed=False: smooth(t(q), closed, 0.03)
    w, d = 0.040, 0.8
    far = s([(495, 590), (485, 640), (505, 665), (535, 645), (552, 575)])
    p.hatch(far, 60, 0.045, 0.026, 0.5)
    p.line(far, w, d)
    tail = s([(605, 402), (640, 370), (650, 320), (630, 240), (632, 200), (655, 190), (690, 230), (706, 290), (690, 360), (640, 430)])
    p.line(tail, w, d)
    for a, b in (((655, 262), (694, 250)), ((655, 282), (700, 275)), ((655, 340), (690, 330)), ((650, 358), (680, 352))):
        p.line(straight(t([a, b])), 0.035, 0.5)
    body = [s(q) for q in ([(450, 400), (520, 387), (590, 395), (635, 435), (650, 520), (656, 600), (645, 650), (620, 670), (596, 650), (580, 610), (556, 570)], [(556, 570), (480, 588), (405, 590)], [(402, 565), (398, 610), (385, 655), (350, 685), (325, 665), (337, 600), (335, 562)], [(332, 582), (275, 556)], [(278, 560), (262, 630), (238, 668), (206, 655), (217, 580), (213, 462)])]
    for q in body:
        p.line(q, w, d)
    p.hatch(s([(640, 440), (655, 560), (640, 660), (600, 640), (625, 560)]), 70, 0.06, 0.022, 0.25)
    p.hatch(s([(216, 470), (240, 520), (232, 640), (208, 650)]), 70, 0.06, 0.022, 0.3)
    for a in ([(498, 396), (504, 440), (512, 470), (522, 440), (520, 392)], [(555, 396), (562, 440), (570, 470), (582, 440), (580, 394)]):
        p.line(s(a), 0.036, 0.6)
        p.hatch(s(a), 80, 0.035, 0.02, 0.35)
    head = straight(t([(140, 182), (158, 128), (235, 205)])) + s([(235, 205), (290, 187), (355, 205)]) + straight(t([(355, 205), (435, 128), (450, 185)])) + s([(450, 185), (457, 250), (466, 330), (440, 400), (380, 440), (290, 460), (200, 440), (140, 400), (110, 330), (125, 255), (140, 182)])
    p.clear(head)
    p.line(head, w, d)
    for ear in ([(160, 175), (197, 205), (150, 236)], [(388, 205), (424, 175), (428, 236)]):
        p.line(straight(t(ear), True), 0.036, 0.65)
        p.hatch(t(ear), 65, 0.04, 0.022, 0.4)
    for a in ([(238, 206), (236, 246), (252, 215)], [(276, 192), (282, 256), (298, 200)], [(318, 200), (316, 250), (338, 206)]):
        p.line(s(a), 0.035, 0.6)
    for ex in (202, 352):
        c = t([(ex, 318)])[0]
        for q in (1, 0.5):
            p.line(circle(*c, 9 * k * q, 15 * k * q), 0.045, 1.0)
    p.line(straight(t([(256, 346), (286, 346), (272, 360)]), True), 0.045, 0.95)
    p.line(s([(226, 372), (245, 396), (272, 365), (298, 396), (322, 370)]), 0.042, 0.85)
    for a, b in (((62, 348), (146, 348)), ((74, 403), (152, 374)), ((424, 336), (507, 326)), ((410, 350), (485, 372)), ((406, 378), (492, 402))):
        p.line(straight(t([a, b])), 0.032, 0.7, 2)


PUFFS = ([(1040, 262), (990, 252), (952, 280), (950, 320), (1000, 355)], [(1045, 265), (1030, 215), (1060, 165), (1110, 158), (1157, 198)], [(1152, 197), (1170, 130), (1250, 80), (1322, 105), (1348, 200)], [(1343, 197), (1395, 155), (1450, 180), (1464, 220), (1443, 262)], [(1448, 250), (1500, 250), (1528, 290), (1515, 330), (1478, 350)], [(990, 353), (1150, 354), (1250, 344), (1490, 345)])


def cloud(p, x, y, wide=2.4, flip=False, dark=0.55):
    """A light pencil cloud, gone over twice."""
    k = wide / 580
    p.place(x, y, 0, 1, flip)
    for q in PUFFS:
        a = smooth(traced(q, k, 1240, 355), step=0.03)
        p.line(a, 0.034, dark, 2, 0.022)
        p.line([(u + 0.03, v - 0.02) for u, v in a], 0.024, dark * 0.6, 1, 0.03)


def desk_pages():
    """Two open notebooks, from left to right."""
    B.GRAPHITE = GRAPHITE

    def page(name, seed, margin, draw, sharp=130):
        p = Page(9.6, 11.6, sharp, seed)
        p.rules(0.42, 0.62, (150, 166, 186), margin, strength=0.62)
        draw(p)
        p.place()
        p.press(GRAPHITE, 0.95, 0.3)
        p.save(name)

    def one(p):
        # The heroes live here. The game draws them itself, because in the opening scene they climb out: the sunflower dragon stands on the
        # hill, the unicorn in the meadow, the potato on its mound and the kiwi on the low cloud (HeroesAt in IntroView.cs).
        doodles.meadow(p)

    def two(p):
        # Here the wizard is drawn, on the empty left half, and a little cat plays beside him: doodle_cat() makes it, and the game puts it here.
        doodles.playground(p)

    def three(p):
        B.sun(p, 4.0, 5.3, 0.72)
        B.kite(p, 7.2, 4.9, -26, 0.85)
        B.flower(p, 3.0, 0.85, 0.85)
        B.flower(p, 4.1, 0.85, 0.62, -0.1)
        cloud(p, 6.0, 7.9, 2.2)

    def four(p):
        B.boat(p, 4.6, 1.8, 0.95)
        cloud(p, 2.6, 4.8, 2.2, True)
        cloud(p, 7.0, 5.6, 1.9)
        B.star(p, 7.9, 2.9, 0.28, 9)

    for i, (margin, draw) in enumerate(((1.35, one), (None, two), (1.35, three), (None, four))):
        page("page%d" % (i + 1), 10 + i, margin, draw, 180 if i < 2 else 130)  # The opening scene goes close to the first two.


def doodle_cat():
    """The cat of the opening scene by itself, as nothing but pencil on nothing: black, and as see-through as the pencil is faint."""
    p = Page(2.9, 2.5, 200, 11)
    p.a = np.full_like(p.a, 255.0)
    cat(p, 1.5, 0.12)
    p.place()
    p.press((0, 0, 0), 1.0, 0.3)
    dark = 1 - np.clip(p.a.mean(2) / 255, 0, 1)
    rgb = np.full(dark.shape + (3,), GRAPHITE, np.float32)
    im = Image.fromarray(np.dstack([rgb, np.clip(dark * 1.25, 0, 1) * 255]).astype(np.uint8), "RGBA")
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(CAT)
    print("wrote", CAT)


STORM = [(172, 1128), (105, 1145), (45, 1100), (50, 1040), (105, 1015)], [(105, 1018), (112, 970), (182, 968)], [(178, 975), (190, 880), (280, 852), (370, 880), (388, 937)], [(388, 935), (440, 900), (505, 940), (512, 994)], [(510, 992), (570, 985), (615, 1040), (595, 1110), (540, 1138), (488, 1125)], [(495, 1118), (470, 1160), (410, 1168), (350, 1137)], [(355, 1132), (310, 1185), (240, 1190), (180, 1160), (172, 1125)]


def storm(p, x, y, wide, dark=1.0, flip=False, tone=(96, 90, 94)):
    """A big charcoal cloud, scribbled in one direction with paper showing between the strokes, under a bold outline."""
    k = wide / 572
    parts = [smooth(traced(q, k, 330, 1020), step=0.05) for q in STORM]
    shape = [a for q in parts for a in q]
    p.place(x, y, 0, 1, flip)
    rub = np.asarray(p.mask(shape).filter(ImageFilter.GaussianBlur(5)), np.float32)[..., None] / 255
    p.a = p.a * (1 - rub * 0.30 * dark) + np.array((168, 162, 158), np.float32) * rub * 0.30 * dark  # Smudged with a finger.
    lean = 125 if flip else 50
    inner = [(q[0] * 0.95, q[1] * 0.93) for q in shape]
    p.hatch(inner, lean, 0.115, 0.085, 0.62 * dark, (1.1, 0.9), 0.35)
    p.hatch(inner, lean + 5, 0.19, 0.075, 0.80 * dark, (1.15, 0.8), 0.4)
    p.press(tone, 0.86, 0.8)
    p.place(x, y, 0, 1, flip)
    for q in parts:
        p.line(q, 0.085, 0.95 * dark, 2, 0.03)
        p.line([(u * 1.012, v * 1.03) for u, v in q], 0.03, 0.6 * dark, 1, 0.03)
    p.press((66, 60, 62), 0.92, 0.6)


def bolt(p, x, y, high, lean=0.0):
    """Lightning as in the mockup: yellow crayon, a grey pencil edge."""
    k = high / 262
    q = traced([(322, 1175), (392, 1175), (372, 1222), (434, 1222), (312, 1428), (356, 1272), (292, 1280)], k, 355, 1165)
    q = [(a + b * lean, b) for a, b in q]
    p.place(x, y)
    m = np.asarray(p.mask(q).filter(ImageFilter.GaussianBlur(2)), np.float32)[..., None] / 255
    p.a = p.a * (1 - m * 0.65) + np.array((236, 200, 96), np.float32) * m * 0.65
    p.hatch(q, 62, 0.08, 0.08, 0.85)
    p.press((222, 172, 52), 0.95, 0.75)
    p.place(x, y)
    p.line(straight(q, True), 0.065, 0.9, 2, 0.02)
    p.press((92, 82, 70), 0.9, 0.6)


def spark(p, x, y, size, seed):
    """A thin forked yellow line."""
    r = random.Random(seed)
    p.place()
    q = [(x, y)]
    for i in range(3):
        q.append((q[-1][0] + (-0.32 if i % 2 == 0 else 0.10) * size, q[-1][1] - 0.45 * size * r.uniform(0.8, 1.2)))
    p.line(straight(q), 0.055, 0.75, 2)
    p.line(straight([q[2], (q[2][0] + 0.42 * size, q[2][1] - 0.35 * size), (q[2][0] + 0.55 * size, q[2][1] - 0.9 * size), (q[2][0] + 0.8 * size, q[2][1] - 1.2 * size)]), 0.05, 0.7, 2)
    p.press((228, 182, 78), 0.8, 0.7)


def throne_page():
    p = Page(27.4, 11.6, 80, 40)
    p.rules(0.64, 0.45, (140, 142, 148), None, True, 0.62)
    faint = (128, 124, 128)
    for x, y, w, flip in ((3.4, 9.7, 4.6, True), (14.2, 9.9, 5.2, False), (23.6, 9.5, 5.0, True)):
        storm(p, x, y, w, 0.5, flip, faint)
    storm(p, 8.6, 7.1, 5.5, 0.6, True, faint)
    storm(p, 11.4, 4.2, 5.8, 0.55, False, faint)
    bolt(p, 8.5, 5.75, 1.6)
    bolt(p, 18.1, 5.1, 1.5, 0.15)
    storm(p, 4.4, 5.3, 5.8, 1.0)
    storm(p, 17.0, 6.25, 5.5, 0.92, False, (100, 98, 106))
    storm(p, 22.3, 5.0, 6.1, 0.95, True, (100, 98, 106))
    bolt(p, 4.9, 3.85, 2.8)
    bolt(p, 23.4, 3.55, 2.6)
    for i, (x, y, s) in enumerate(((3.1, 3.4, 1.1), (7.0, 3.5, 0.6), (19.2, 4.3, 0.9), (20.4, 3.0, 0.7), (25.2, 3.0, 0.9), (13.6, 2.4, 0.7))):
        spark(p, x, y, s, i)
    p.save("storm")


# ---- the sign ----------------------------------------------------------------------------------------------------------

def sign():
    """BOSS, a cross knot with cat ears, and an arrow, in purple crayon on a card of 2.4 by 1.95."""
    p = Page(2.4, 1.95, 420, 21)
    p.a = p.a * np.array((0.985, 0.975, 0.95), np.float32)
    purple, dark = (104, 62, 150), (62, 46, 78)
    fine = lambda q, closed=False: smooth(q, closed, 0.012)
    p.place()
    letters = {"B": [[(0, 0.6), (0.02, 0.0)], [(-0.03, 0.58), (0.22, 0.60), (0.31, 0.47), (0.21, 0.34), (0.02, 0.32)], [(0.02, 0.32), (0.27, 0.31), (0.38, 0.16), (0.25, 0.01), (-0.03, 0.01)]],
               "O": [[(0.2, 0.60), (0.02, 0.48), (0.0, 0.2), (0.15, 0.0), (0.34, 0.08), (0.42, 0.34), (0.33, 0.55), (0.16, 0.61)]],
               "S": [[(0.33, 0.52), (0.2, 0.61), (0.04, 0.53), (0.05, 0.38), (0.2, 0.30), (0.34, 0.2), (0.30, 0.04), (0.14, -0.01), (-0.01, 0.09)]]}
    for n, (c, x, y, turn) in enumerate((("B", 0.36, 1.00, 3), ("O", 0.82, 0.99, -4), ("S", 1.32, 1.02, 5), ("S", 1.75, 0.97, -6))):
        p.place(x, y, turn, 0.88)
        for s in letters[c]:
            a = fine(s) if len(s) > 2 else straight(s, step=0.012)
            for j in range(3):
                p.line([(u + 0.014 * (j - 1), v + 0.008 * (j % 2)) for u, v in a], 0.062, 0.85, 2, 0.010)
    p.press(purple, 1.0, 0.7)
    # The knot.
    r = random.Random(6)
    x, y, big = 0.62, 0.47, 0.30
    p.place()
    ears = [[(x - 0.27, y + 0.14), (x - 0.27, y + 0.43), (x - 0.06, y + 0.27)], [(x + 0.27, y + 0.14), (x + 0.29, y + 0.42), (x + 0.07, y + 0.27)]]
    for e in ears:
        p.hatch(e, 70, 0.02, 0.02, 0.9)
        p.line(straight(e, True, 0.012), 0.03, 0.95, 2, 0.008)
    p.press(dark, 1.0, 0.6)
    a, pts = 0.0, []
    for i in range(13 * 40):
        a += math.tau / 40
        q = big * (0.80 + 0.22 * math.sin(a * 0.29 + 1))
        pts.append((x + 0.05 * math.cos(a * 0.41) + q * math.cos(a), y + 0.04 * math.sin(a * 0.33) + q * 0.92 * math.sin(a) * (0.86 + 0.14 * math.sin(a * 0.17))))
    p.line(pts, 0.017, 0.8, 1, 0.006)
    for i in range(16):  # Spikes.
        t = i / 16 * math.tau + r.uniform(-0.1, 0.1)
        if 0.6 < t < 2.5:
            continue
        a0, a1, tip = t - 0.10, t + 0.10, big * r.uniform(1.22, 1.42)
        p.line(straight([(x + big * math.cos(a0), y + big * 0.92 * math.sin(a0)), (x + tip * math.cos(t), y + tip * 0.92 * math.sin(t)), (x + big * math.cos(a1), y + big * 0.92 * math.sin(a1))], step=0.012), 0.018, 0.85, 2, 0.005)
    p.press(purple, 1.0, 0.6)
    p.place()
    for s in (-1, 1):
        p.line(straight([(x + s * 0.17, y + 0.12), (x + s * 0.05, y + 0.05)], step=0.01), 0.032, 1.0, 3, 0.003)
        p.line(circle(x + s * 0.10, y + 0.01, 0.018, 0.026), 0.03, 1.0, 2, 0.002)
    p.line(straight([(x - 0.12, y - 0.11), (x - 0.08, y - 0.08), (x - 0.04, y - 0.12), (x, y - 0.08), (x + 0.04, y - 0.12), (x + 0.08, y - 0.08), (x + 0.12, y - 0.11)], step=0.01), 0.022, 1.0, 2, 0.003)
    p.press(dark, 1.0, 0.35)
    # The arrow.
    for j in range(3):
        p.line(fine([(1.18, 0.44 + 0.018 * j), (1.5, 0.52 + 0.012 * j), (1.98, 0.47 + 0.016 * j)]), 0.055, 0.85, 2, 0.008)
        p.line(straight([(1.76, 0.68 - 0.012 * j), (2.06, 0.48), (1.74, 0.27 + 0.012 * j)], step=0.012), 0.05, 0.85, 2, 0.008)
    p.press(purple, 1.0, 0.7)
    p.save("sign")


def garden():
    """Trees in the morning sun, far out of focus: discs of light in green and gold."""
    w, h, r = 800, 1200, np.random.default_rng(8)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (y / h)[..., None]
    a = np.array((246, 242, 200), np.float32) * (1 - t) + np.array((172, 176, 104), np.float32) * t
    tones = np.array(((212, 210, 148), (238, 226, 166), (172, 180, 112), (252, 246, 214), (142, 156, 92), (244, 214, 138)), np.float32)
    for i in range(230):
        cx, cy, q = r.uniform(0, w), r.uniform(0, h), r.uniform(22, 78)
        d = np.hypot(x - cx, y - cy)
        edge = np.clip((q - d) / 9 + 0.5, 0, 1) * (0.75 + 0.25 * np.clip(d / q, 0, 1) ** 4)  # A lens draws its discs a little brighter at the rim.
        c = tones[r.choice(6, p=(0.24, 0.2, 0.2, 0.16, 0.12, 0.08) if cy > h * 0.45 else (0.24, 0.26, 0.08, 0.32, 0.02, 0.08))]
        k = (edge * r.uniform(0.15, 0.45))[..., None]
        a = a * (1 - k) + c * k
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)).save(OUT / "garden.jpg", quality=93)


if __name__ == "__main__":
    B.OUT = OUT
    OUT.mkdir(parents=True, exist_ok=True)
    doodle_cat()
    desk_pages()
    throne_page()
    sign()
    garden()
    B.room("shelf", 8, 12, B.shelves(9, ["#a9614f", "#7f9a83", "#6f8ca0", "#d8c08c", "#8d7f9b"], "#cdb48c"), 0.22)
