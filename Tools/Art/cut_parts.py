#!/usr/bin/env python3
"""Cuts each hero drawing into layers, so tails, wings and legs can move without tearing their neighbours.

Reads Assets/_Project/Art/Heroes/*.png and writes the body, its blink and every loose part to Art/Characters. The
outline the parts used to cover is drawn back onto the body, and each part runs on a little way underneath it, so there
is never a gap. Every layer keeps the canvas of the full drawing; claws get a taller one because they hang below the feet.

    python3 Tools/Art/cut_parts.py

Needs Python 3 with numpy and Pillow. All coordinates are pixels from the top left of the drawing.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ART = Path(__file__).resolve().parents[2] / "Assets/_Project/Art"
rng = np.random.default_rng(7)  # The same grain every run, so the pictures only change when the numbers do.


def load(name):
    return np.asarray(Image.open(ART / name).convert("RGBA")).astype(np.float32) / 255


def save(name, a):
    a = np.clip(a, 0, 1)
    solid = a[..., 3] > 0.02
    a[~solid] = 0
    # Colour runs on past the edge, or shrinking the picture mixes black into the outline.
    rgb = a[..., :3].copy(); known = solid.copy()
    for _ in range(6):
        total = np.zeros_like(rgb); count = np.zeros(known.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(known, (dy, dx), (0, 1)); total += np.roll(rgb, (dy, dx), (0, 1)) * k[..., None]; count += k
        new = ~known & (count > 0)
        rgb[new] = total[new] / count[new][:, None]; known |= new
    a[..., :3] = rgb
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(ART / "Characters" / (name + ".png"), optimize=True)
    print("wrote", name)


def curve(points, step=2.0):
    """A smooth line through the points."""
    p = np.asarray(points, np.float32)
    if len(p) < 3:
        return p
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for i in range(1, len(q) - 2):
        n = max(2, int(np.hypot(*(q[i + 1] - q[i])) / step)); t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2
                          + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    return np.vstack(out + [p[-1:]])


def inside(shape, points):
    h, w = shape[:2]
    m = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(m).polygon([(float(x) * 3, float(y) * 3) for x, y in points], fill=255)
    return np.asarray(m.resize((w, h), Image.BOX)).astype(np.float32) / 255


def noise(shape, blur):
    n = rng.random(shape[:2]).astype(np.float32)
    for _ in range(blur):
        n = (n + np.roll(n, 1, 0) + np.roll(n, 1, 1) + np.roll(n, (1, 1), (0, 1))) / 4
    return (n - n.mean()) / (n.std() + 1e-6)


def over(base, rgb, alpha):
    a = base[..., 3]; out = alpha + a * (1 - alpha)
    safe = np.maximum(out, 1e-5)[..., None]
    base[..., :3] = (rgb * alpha[..., None] + base[..., :3] * (a * (1 - alpha))[..., None]) / safe
    base[..., 3] = out


def distance(shape, line):
    h, w = shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); best = np.full((h, w), 1e9, np.float32)
    for a, b in zip(line[:-1], line[1:]):
        d = b - a; t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / max(1e-6, float(d @ d)), 0, 1)
        best = np.minimum(best, (xx - a[0] - d[0] * t) ** 2 + (yy - a[1] - d[1] * t) ** 2)
    return np.sqrt(best)


def ink(base, points, width, tone):
    """A crayon outline: slightly ragged edges and a little grain."""
    d = distance(base.shape, curve(points, 5)) + noise(base.shape, 1) * 1.1
    alpha = np.clip((width / 2 - d) / 3.2 + 0.5, 0, 1)
    grain = tone + noise(base.shape, 1) * 0.022 + np.clip((d - width * 0.3) / width, 0, 1) * 0.25
    over(base, np.repeat(grain[..., None], 3, 2), alpha)


def crayon(shape, art, box):
    """Fills a canvas with the colouring found inside a box, mirrored back and forth so it has no seams."""
    x0, y0, x1, y1 = box; t = art[y0:y1, x0:x1, :3]
    t = t.mean((0, 1)) + (t - t.mean((0, 1))) * 0.6  # Calmer than the original, so the repeat does not show.
    t = np.concatenate([t, t[::-1]], 0); t = np.concatenate([t, t[:, ::-1]], 1)
    return np.tile(t, (shape[0] // t.shape[0] + 1, shape[1] // t.shape[1] + 1, 1))[:shape[0], :shape[1]]


def cut(art, area):
    p = art.copy(); p[..., 3] *= inside(art.shape, area)
    return tidy(p)


def tidy(p, least=40):
    """Drops the crumbs of neighbouring parts that a cut leaves behind. Looks at blocks of 4 by 4 pixels."""
    p[..., 3][p[..., 3] < 0.12] = 0
    h, w = p.shape[0] // 4, p.shape[1] // 4
    on = p[:h * 4, :w * 4, 3].reshape(h, 4, w, 4).max((1, 3)) > 0; seen = np.zeros_like(on)
    for start in zip(*np.nonzero(on)):
        if seen[start]:
            continue
        seen[start] = True; heap = [start]; group = []
        while heap:
            y, x = heap.pop(); group.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < h and 0 <= nx < w and on[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; heap.append((ny, nx))
        if len(group) < least:
            for y, x in group:
                p[y * 4:y * 4 + 4, x * 4:x * 4 + 4, 3] = 0
    return p


def run_under(part, left=None, up=None):
    """Carries the cut edge on underneath the body. left = (x, y0, y1, length), up = (y, x0, x1, length)."""
    if left:
        x, y0, y1, n = left; part[y0:y1, x - n:x] = part[y0:y1, x:x + 1]
    if up:
        y, x0, x1, n = up; part[y - n:y, x0:x1] = part[y:y + 1, x0:x1]
    return part


def fade_top(part, y, n):
    """For a leg in front of the body: its top melts into the same colouring."""
    ramp = np.clip((np.arange(part.shape[0], dtype=np.float32) - y) / n, 0, 1)
    part[..., 3] *= ramp[:, None]
    return part


def body(art, skin, patches, hull, lines, tone, width):
    """Covers what the parts leave behind, trims everything outside the hull, and draws the missing outline."""
    b = art.copy()
    for area in patches:
        over(b, skin, inside(b.shape, area) * (b[..., 3] > 0))
        b[..., 3] = np.maximum(b[..., 3], inside(b.shape, area))
    for area in hull:
        b[..., 3] *= 1 - inside(b.shape, area)
    tidy(b)
    for line in lines:
        ink(b, line, width, tone)
    return b


def blink(name, new_body, eyes):
    """Takes only the closed eyes from the blink picture, so this can run again and again."""
    x0, y0, x1, y1 = eyes; old = load("Characters/" + name + ".png")
    out = new_body.copy(); out[y0:y1, x0:x1] = old[y0:y1, x0:x1]
    save(name, out)


def taller(a, extra):
    return np.concatenate([a, np.zeros((extra, a.shape[1], 4), np.float32)], 0)


def claws(paw, toes, tone):
    """Three short hooked claws on the ends of the toes."""
    paw = paw.copy(); front = np.zeros_like(paw)
    for x, y in toes:
        hook = curve([(x - 11, y - 6), (x - 13, y + 11), (x - 18, y + 29), (x - 2, y + 16), (x + 10, y - 6)], 2)
        over(front, np.ones(3, np.float32) * np.array([1, 0.98, 0.9], np.float32), inside(front.shape, hook))
        ink(front, hook, 5, tone)
    over(front, paw[..., :3], paw[..., 3])  # Paw on top, so the claws grow out from under the toes.
    return front


def dragon():
    art = load("Heroes/SunflowerDragon.png"); tone = 0.36; s = art.shape
    skin = crayon(s, art, (240, 470, 284, 530))
    back = [(296, 350), (322, 366), (350, 388), (378, 414), (400, 440), (416, 466)]
    rump = [(416, 466), (425, 492), (425, 520), (412, 540), (380, 548), (330, 547), (280, 546), (230, 541), (196, 531), (160, 512), (134, 484), (116, 452), (109, 425)]
    outside_wing = [(304, 338), (318, 330), (332, 319), (346, 306), (352, 290), (353, 262), (354, 240), (404, 240), (416, 244), (441, 291), (472, 303), (508, 340), (510, 396), (440, 408), (418, 405), (396, 397), (372, 384), (352, 379), (330, 372), (316, 352)]
    outside_tail = [(426, 462), (440, 432), (470, 412), (510, 396), (508, 340), (472, 303), (441, 291), (416, 244), (410, 200), (420, 90), (640, 90), (640, 601), (436, 601), (436, 520), (435, 490)]
    below = [(101, 430), (109, 455), (128, 488), (156, 516), (193, 539), (230, 549), (280, 554), (330, 555), (384, 558), (420, 550), (440, 520), (640, 520), (640, 601), (0, 601), (0, 430)]
    b = body(art, skin,
             [[(236, 440), (300, 440), (345, 432), (412, 470), (424, 500), (420, 540), (230, 541), (226, 520)]],
             [outside_wing, outside_tail, below], [back, rump], tone, 21)
    # The line between the chest and the leg belongs to the body too.
    ink(b, [(226, 462), (221, 490), (215, 532)], 17, tone)
    save("SunflowerDragonBody", b)
    blink("SunflowerDragonBlink", b, (120, 175, 190, 255))

    wing = cut(art, outside_wing)
    ink(wing, [(312, 352), (336, 372)], 18, tone)
    save("SunflowerDragonWing", wing)

    tail = cut(art, outside_tail)
    tail[488:562, 428:442, :3] = tail[488:562, 442:443, :3]
    tail[488:562, 428:442, 3] = 1
    save("SunflowerDragonTail", run_under(tail, left=(438, 480, 583, 60)))

    leg = cut(art, [(332, 434), (345, 432), (372, 442), (408, 462), (420, 470), (437, 480), (437, 540), (440, 601), (302, 601), (304, 562), (324, 549), (315, 534), (309, 514), (310, 488), (318, 460)])
    warm = (leg[..., 0] > 0.6)[..., None] * inside(s, [(424, 470), (440, 470), (440, 566), (424, 566)])[..., None]
    leg[..., :3] = leg[..., :3] * (1 - warm) + tone * warm  # A sliver of tail left along the edge.
    save("SunflowerDragonBackLeg", fade_top(leg, 434, 16))

    near = cut(art, [(236, 446), (292, 446), (300, 470), (307, 480), (306, 500), (300, 530), (296, 556), (292, 601), (160, 601), (160, 562), (176, 547), (196, 539), (209, 535), (216, 505), (226, 468)])
    ink(near, [(298, 482), (297, 512), (292, 545), (278, 574), (262, 588)], 18, tone)
    near = taller(near, 40)
    save("SunflowerDragonNearClaw", fade_top(near, 446, 12))
    arm = near.copy(); round_top = distance(arm.shape, np.array([[264, 484], [262, 560]], np.float32))
    top = np.arange(arm.shape[0])[:, None] < 484
    arm[..., 3] = np.where(top, np.maximum(arm[..., 3], 0) * np.clip((38 - round_top) / 6, 0, 1), arm[..., 3])
    save("SunflowerDragonNearClawOut", claws(arm, [(186, 584), (218, 592), (254, 592)], tone))

    far = cut(art, [(103, 446), (120, 470), (146, 498), (168, 512), (161, 545), (161, 601), (30, 601), (30, 520), (70, 505), (80, 440)])
    over(far, crayon(s, art, (100, 508, 126, 535)), inside(s, [(110, 424), (146, 424), (152, 520), (140, 545), (108, 540), (100, 470)]))
    ink(far, [(152, 540), (158, 500), (154, 450), (138, 424), (116, 424), (102, 444), (94, 480), (88, 516)], 18, tone)
    far = taller(far, 40)
    save("SunflowerDragonFarClaw", far)
    save("SunflowerDragonFarClawOut", claws(far, [(60, 574), (92, 582), (126, 582)], tone))


def unicorn():
    art = load("Heroes/Unicorny.png"); tone = 0.45; s = art.shape
    white = np.full((s[0], s[1], 3), 0.995, np.float32)
    belly = [(152, 380), (160, 398), (182, 420), (212, 437), (255, 449), (300, 455), (345, 454), (390, 452), (425, 444), (446, 426), (456, 400), (458, 372), (454, 340), (444, 316), (430, 303)]
    out = [(140, 384), (150, 402), (176, 430), (208, 447), (255, 460), (300, 466), (345, 465), (392, 463), (432, 454), (456, 434), (467, 402), (468, 366), (464, 338), (452, 312), (436, 298), (426, 290), (420, 220), (640, 220), (640, 556), (0, 556), (0, 384)]
    b = body(art, white, [[(205, 400), (300, 405), (350, 400), (440, 396), (448, 400), (440, 430), (400, 447), (300, 450), (230, 440), (205, 432)]], [out], [belly], tone, 21)
    save("UnicornyBody", b)
    blink("UnicornyBlink", b, (150, 175, 200, 245))

    tail = cut(art, [(426, 290), (424, 220), (640, 220), (640, 520), (520, 520), (490, 470), (478, 420), (466, 392), (470, 366), (466, 338), (453, 312)])
    save("UnicornyTail", run_under(tail, left=(472, 296, 372, 56)))

    leg = cut(art, [(138, 384), (150, 402), (178, 430), (206, 446), (200, 470), (176, 540), (70, 540), (70, 470)])
    over(leg, white, inside(s, [(150, 392), (182, 432), (172, 446), (120, 446)]))
    ink(leg, [(116, 440), (142, 392), (158, 372)], 19, tone); ink(leg, [(176, 470), (190, 440), (200, 410)], 19, tone)
    save("UnicornyFarFrontLeg", leg)

    leg = cut(art, [(316, 469), (398, 469), (396, 500), (398, 540), (312, 540)])
    over(leg, white, inside(s, [(340, 420), (384, 420), (384, 476), (340, 476)]))
    ink(leg, [(332, 480), (334, 450), (338, 420)], 18, tone); ink(leg, [(388, 480), (388, 450), (388, 420)], 18, tone)
    save("UnicornyFarBackLeg", leg)

    leg = cut(art, [(218, 402), (300, 414), (306, 424), (302, 448), (298, 470), (290, 556), (186, 556), (202, 470), (208, 444)])
    save("UnicornyNearFrontLeg", fade_top(leg, 402, 14))
    leg = cut(art, [(350, 404), (466, 404), (472, 420), (492, 470), (494, 556), (396, 556), (399, 470), (374, 452), (350, 440)])
    save("UnicornyNearBackLeg", fade_top(leg, 402, 14))


def potato():
    art = load("Heroes/Potato.png"); tone = 0.34; s = art.shape
    skin = crayon(s, art, (330, 340, 440, 382))
    belly = [(80, 338), (108, 358), (150, 377), (200, 390), (260, 397), (330, 401), (400, 398), (460, 390), (515, 377), (560, 360), (590, 340)]
    out = [(60, 340), (92, 366), (140, 388), (196, 402), (260, 409), (330, 413), (400, 410), (462, 402), (520, 389), (568, 371), (602, 346), (640, 346), (640, 477), (0, 477), (0, 340)]
    b = body(art, skin, [[(206, 352), (262, 362), (318, 366), (340, 392), (260, 392), (206, 386)], [(484, 350), (560, 338), (586, 342), (556, 362), (516, 376), (484, 380)]], [out], [belly], tone, 23)
    save("PotatoBody", b)
    blink("PotatoBlink", b, (75, 155, 290, 230))

    fur = crayon(s, art, (230, 400, 270, 440))
    leg = cut(art, [(70, 356), (96, 366), (140, 388), (176, 398), (180, 460), (50, 460), (50, 400)])
    over(leg, fur, inside(s, [(100, 340), (150, 340), (146, 396), (96, 392)]))
    ink(leg, [(80, 400), (88, 370), (96, 336)], 21, tone); ink(leg, [(152, 404), (156, 370), (152, 336)], 21, tone)
    save("PotatoFarFrontLeg", leg)
    leg = cut(art, [(370, 409), (400, 409), (474, 400), (474, 460), (366, 460)])
    over(leg, fur, inside(s, [(396, 360), (448, 360), (446, 418), (398, 418)]))
    ink(leg, [(387, 424), (388, 390), (390, 360)], 21, tone); ink(leg, [(455, 420), (456, 390), (454, 360)], 21, tone)
    save("PotatoFarBackLeg", leg)
    leg = cut(art, [(214, 354), (240, 354), (300, 372), (318, 384), (316, 414), (314, 477), (180, 477), (190, 430), (206, 404), (214, 384)])
    save("PotatoNearFrontLeg", fade_top(leg, 354, 14))
    leg = cut(art, [(490, 360), (504, 346), (530, 336), (554, 332), (566, 344), (572, 352), (592, 358), (600, 376), (606, 400), (606, 477), (480, 477), (486, 400), (488, 376)])
    save("PotatoNearBackLeg", fade_top(leg, 330, 14))


def kiwi():
    art = load("Heroes/FireIceKiwi.png"); tone = 0.36; s = art.shape
    skin = crayon(s, art, (180, 385, 260, 440))
    under = [(374, 386), (368, 408), (352, 433), (329, 454), (300, 471), (266, 483), (232, 488), (198, 485), (164, 476), (134, 460), (111, 438), (96, 414), (86, 392)]
    out = [(386, 398), (382, 414), (364, 440), (338, 463), (306, 481), (270, 493), (232, 498), (194, 495), (156, 485), (124, 468), (100, 446), (84, 420), (73, 392), (0, 392), (0, 549), (640, 549), (640, 0), (398, 0), (398, 240), (404, 268), (404, 292), (462, 292), (462, 340), (450, 372), (430, 393), (402, 404)]
    b = body(art, skin, [], [out], [under], tone, 25)
    save("FireIceKiwiBody", b)
    blink("FireIceKiwiBlink", b, (145, 255, 320, 322))

    tail = cut(art, [(384, 412), (404, 404), (452, 380), (464, 340), (462, 292), (430, 287), (404, 252), (398, 220), (400, 0), (640, 0), (640, 500), (380, 500), (372, 440)])
    save("FireIceKiwiTail", run_under(tail, left=(392, 400, 486, 60)))
    foot = crayon(s, art, (130, 500, 170, 520))
    for name, x0, l, r in (("Front", 90, 114, 191), ("Back", 238, 258, 336)):
        leg = cut(art, [(x0, 549), (x0, 503), (x0 + 122, 503), (x0 + 122, 549)])
        over(leg, foot, inside(s, [(l + 16, 440), (r - 16, 440), (r - 6, 505), (l + 6, 505)]))
        ink(leg, [(l, 510), (l + 5, 480), (l + 18, 444)], 23, tone); ink(leg, [(r, 510), (r - 5, 480), (r - 18, 444)], 23, tone)
        save("FireIceKiwi" + name + "Foot", leg)


if __name__ == "__main__":
    dragon(); unicorn(); potato(); kiwi()
