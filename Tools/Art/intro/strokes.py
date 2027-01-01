#!/usr/bin/env python3
"""Works out in which order the lines of a drawing appear, for the opening scene.

    python3 Tools/Art/intro/strokes.py

Writes into Art/Intro: the wizard as he looks on the page, one map that says when each spot of him is drawn (black first, white
last), the same for the scribble that swallows the cat, and Strokes.json with the way the pencil takes. Needs Python 3 with numpy
and Pillow. The strokes below follow the scan by eye, in pixels of a picture 1932 wide.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cut_parts import curve, noise, save  # noqa: E402

OUT = HERE.parents[2] / "Assets/_Project/Art/Intro"
SEEN = 1932.0

# Name, and the points the pencil goes through.
WIZARD = [
    ("hat", [(660, 735), (690, 650), (738, 555), (775, 470), (800, 395), (832, 358), (900, 300), (960, 250), (1022, 205), (1090, 235), (1180, 300), (1230, 350), (1268, 397)]),
    ("fold", [(1268, 397), (1170, 390), (1078, 380), (1062, 345), (1090, 415), (1098, 445), (1092, 492), (1140, 560), (1175, 640), (1212, 700)]),
    ("brim", [(480, 806), (600, 755), (760, 728), (950, 716), (1120, 695), (1250, 710), (1398, 732), (1200, 742), (950, 728), (750, 758), (560, 792), (480, 808)]),
    ("head", [(690, 765), (655, 830), (628, 930), (635, 980), (690, 1060), (750, 1115), (860, 1145), (960, 1160), (1080, 1145), (1180, 1095), (1240, 1010), (1265, 920), (1250, 820), (1195, 740)]),
    ("left eye", [(795, 895), (820, 900), (818, 925), (795, 922), (800, 900), (810, 912)]),
    ("right eye", [(1082, 885), (1108, 890), (1106, 915), (1083, 912), (1088, 890), (1097, 902)]),
    ("beard", [(850, 1105), (885, 1205), (910, 1110), (938, 1245), (968, 1115), (985, 1225), (1020, 1125), (1035, 1200), (1065, 1105)]),
    ("left sleeve", [(765, 1130), (650, 1205), (555, 1290), (630, 1392), (735, 1245)]),
    ("left hand", [(580, 1325), (538, 1370), (545, 1415), (592, 1408), (605, 1368)]),
    ("robe", [(715, 1290), (680, 1390), (670, 1470), (635, 1582), (720, 1580), (820, 1577), (900, 1600), (1000, 1614), (1100, 1598), (1265, 1560), (1262, 1500), (1240, 1420), (1200, 1330), (1185, 1260)]),
    ("right sleeve", [(1150, 1125), (1240, 1160), (1345, 1170), (1322, 1308), (1165, 1248)]),
    ("right hand", [(1350, 1195), (1400, 1185), (1450, 1220), (1440, 1280), (1390, 1280), (1345, 1255)]),
    ("staff", [(1332, 1465), (1362, 1350), (1385, 1230), (1412, 1140), (1440, 1085), (1428, 1010), (1470, 1030), (1455, 1090), (1415, 1150)]),
    ("staff top", [(1445, 995), (1405, 950), (1410, 890), (1490, 862), (1555, 890), (1567, 960), (1530, 1015), (1475, 1020)]),
    ("left leg", [(790, 1600), (786, 1740), (690, 1755)]),
    ("right leg", [(1112, 1600), (1122, 1740), (1215, 1750)]),
    ("mouth", [(880, 1030), (920, 995), (965, 985), (1010, 1000), (1035, 1030)]),
    ("left brow", [(742, 806), (880, 864)]),
    ("right brow", [(1158, 790), (1020, 862)]),
]
# Seconds each stroke takes, how long the pencil is lifted before it, and longer waits before some.
SPEED, LIFT, WAIT = 1500.0, 0.075, {"left brow": 1.05, "right brow": 0.22, "left eye": 0.12, "mouth": 0.2}


def walk(strokes, speed, lift, wait):
    """Every point of the way with its time in seconds: (t, x, y, down)."""
    t, way = 0.0, []
    for name, pts in strokes:
        line = np.asarray(curve(pts, 6))
        if way:
            t += wait.get(name, lift)
        way.append((t, line[0][0], line[0][1], 0))
        fast = 2.2 if "brow" in name else 1.0
        for a, b in zip(line[:-1], line[1:]):
            t += math.hypot(*(b - a)) / speed / fast
            way.append((t, b[0], b[1], 1))
    return np.asarray(way)


def when(size, way, reach):
    """For every pixel within reach of the way: the time its nearest stroke passes. Nearness counts, so crossing lines stay apart."""
    w, h = size; best = np.full((h, w), 1e9, np.float32); at = np.zeros((h, w), np.float32)
    for (t0, x0, y0, d0), (t1, x1, y1, d1) in zip(way[:-1], way[1:]):
        if not d1:
            continue
        l, r = int(max(0, min(x0, x1) - reach)), int(min(w, max(x0, x1) + reach)); u, d = int(max(0, min(y0, y1) - reach)), int(min(h, max(y0, y1) + reach))
        if l >= r or u >= d:
            continue
        yy, xx = np.mgrid[u:d, l:r].astype(np.float32); vx, vy = x1 - x0, y1 - y0; n = max(1e-6, vx * vx + vy * vy)
        k = np.clip(((xx - x0) * vx + (yy - y0) * vy) / n, 0, 1); far = np.hypot(xx - x0 - k * vx, yy - y0 - k * vy)
        near = far < best[u:d, l:r] - 1.5
        best[u:d, l:r][near] = far[near]; at[u:d, l:r][near] = (t0 + (t1 - t0) * k)[near]
    return at, best


def thin(way, step):
    """Fewer points, but never without the beginning or the end of a stroke."""
    out = [way[0]]
    for i in range(1, len(way) - 1):
        if way[i][3] == 0 or way[i + 1][3] == 0 or way[i][0] - out[-1][0] >= step:
            out.append(way[i])
    return out + [way[-1]]


def note(way, box, total):
    x, y, w, h = box
    return {"seconds": round(float(total), 3), "way": [{"t": round(float(p[0]), 3), "x": round(float((p[1] - x) / w), 4), "y": round(float(1 - (p[2] - y) / h), 4), "down": int(p[3])} for p in thin(way, 0.02)]}


def wizard():
    scan = Image.open(HERE / "ScribbleWizard.jpg").convert("L"); k = 900 / scan.height
    a = np.asarray(scan.resize((round(scan.width * k), 900), Image.LANCZOS)).astype(np.float32) / 255
    ink = np.clip((1 - a - 0.06) / 0.72, 0, 1)
    ys, xs = np.nonzero(ink > 0.3); x0, x1, y0, y1 = xs.min() - 14, xs.max() + 14, ys.min() - 14, ys.max() + 6
    way = walk(WIZARD, SPEED, LIFT, WAIT); way[:, 1:3] *= 900 / SEEN
    at, _ = when((a.shape[1], a.shape[0]), way, 60); total = way[-1][0]
    ink, at = ink[y0:y1, x0:x1], at[y0:y1, x0:x1]
    save("../Intro/WizardPage", np.dstack([np.full(ink.shape + (3,), 0.17, np.float32), ink]))
    Image.fromarray(np.uint8(np.clip(at / total, 0, 1) * 255)).save(OUT / "WizardWhen.png")
    return note(way, (x0, y0, x1 - x0, y1 - y0), total)


def scribble():
    """Round and round, wider and wider: first in purple, then in black over it, like the creatures it makes."""
    n = 700; rng = np.random.default_rng(5); c = n / 2
    def loops(turns, r0, r1, wild, start):
        t = np.linspace(0, turns * 2 * np.pi, int(turns * 34)); r = r0 + (r1 - r0) * (t / t[-1]) ** 0.95
        r = r * (1 + wild * np.sin(t * 0.37 + start) + wild * 0.6 * np.sin(t * 1.71 + start * 2))
        return np.stack([c + r * np.cos(t + start) * 1.03 + 14 * np.sin(t * 2.3), c + r * np.sin(t + start) * 0.92 + 12 * np.sin(t * 1.9 + 1)], 1)
    rgb = np.zeros((n, n, 3), np.float32); alpha = np.zeros((n, n), np.float32); at = np.zeros((n, n), np.float32); way = []; t0 = 0.0
    for pts, color, width in ((loops(16, 8, 268, 0.13, 0.4), (0.55, 0.36, 0.78), 27), (loops(6, 50, 268, 0.17, 2.1), (0.21, 0.19, 0.24), 12), (loops(10, 60, 272, 0.13, 4.0), (0.49, 0.30, 0.72), 24), (loops(4, 90, 270, 0.17, 1.0), (0.21, 0.19, 0.24), 12)):
        seg = np.hypot(*np.diff(pts, axis=0).T); t = t0 + np.concatenate([[0], np.cumsum(seg)]) / 14000.0; w = [(t[i], pts[i][0], pts[i][1], int(i > 0)) for i in range(len(pts))]
        tm = np.zeros((n, n), np.float32); far = np.full((n, n), 1e9, np.float32)
        for (ta, xa, ya, _), (tb, xb, yb, _) in zip(w[:-1], w[1:]):  # The first line over a spot counts, so nothing shows before its time.
            l, r, u, d = int(max(0, min(xa, xb) - 16)), int(min(n, max(xa, xb) + 16)), int(max(0, min(ya, yb) - 16)), int(min(n, max(ya, yb) + 16))
            if l >= r or u >= d: continue
            yy, xx = np.mgrid[u:d, l:r].astype(np.float32); vx, vy = xb - xa, yb - ya; k = np.clip(((xx - xa) * vx + (yy - ya) * vy) / max(1e-6, vx * vx + vy * vy), 0, 1)
            f = np.hypot(xx - xa - k * vx, yy - ya - k * vy); hit = (f < width * 0.62) & (far[u:d, l:r] > width * 0.62)
            tm[u:d, l:r][hit] = ta; far[u:d, l:r] = np.minimum(far[u:d, l:r], f)
        rough = far + noise((n, n), 2) * 1.6; line = np.clip((width / 2 - rough) / 3 + 0.5, 0, 1); grain = 1 + noise((n, n), 2)[..., None] * 0.05
        paint = np.clip(np.asarray(color, np.float32) * grain, 0, 1); fresh = (alpha < 0.3) & (line > 0.02); at[fresh] = tm[fresh]
        out = line + alpha * (1 - line); rgb = (paint * line[..., None] + rgb * (alpha * (1 - line))[..., None]) / np.maximum(out, 1e-5)[..., None]; alpha = out
        way += w; t0 = t[-1] + 0.05
    way = np.asarray(way); total = way[-1][0]
    save("../Intro/Scribble", np.dstack([rgb, alpha]))
    Image.fromarray(np.uint8(np.clip(at / total, 0, 1) * 255)).save(OUT / "ScribbleWhen.png")
    return note(way, (0, 0, n, n), total)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    drawings = {"wizard": wizard(), "scribble": scribble()}
    (OUT / "Strokes.json").write_text(json.dumps(drawings, separators=(",", ":")))
    print({k: (v["seconds"], len(v["way"])) for k, v in drawings.items()})
