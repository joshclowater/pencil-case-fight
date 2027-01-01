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
    ("right leg", [(1112, 1600), (1122, 1740), (1215, 1750)]),
    ("left leg", [(790, 1600), (786, 1740), (690, 1755)]),
    ("mouth", [(880, 1030), (920, 995), (965, 985), (1010, 1000), (1035, 1030)]),
    ("left brow", [(742, 806), (880, 864)]),
    ("right brow", [(1158, 790), (1020, 862)]),
]
# How long the whole drawing takes, the strokes that follow without lifting the pencil, longer looks before some, and where the scan is
# too tangled to follow by itself.
SECONDS, JOINED, WAIT, LOOSE = 10.6, ("fold",), {"left eye": 0.10, "mouth": 0.12, "left brow": 0.55, "right brow": 0.06}, ("left eye", "right eye", "beard")


def soft(a, r):
    """Smooths along the line, and leaves both ends where they are."""
    n = int(r * 3); k = np.exp(-0.5 * (np.arange(-n, n + 1) / r) ** 2); k /= k.sum(); b = np.concatenate([2 * a[:1] - a[n:0:-1], a, 2 * a[-1:] - a[-2:-n - 2:-1]]) if len(a) > n + 1 else None
    return a if b is None else np.stack([np.convolve(b[:, c], k, "valid") for c in range(a.shape[1])], 1)


def even(line, step):
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))]); n = max(2, int(round(d[-1] / step)) + 1); s = np.linspace(0, d[-1], n)
    return np.stack([np.interp(s, d, line[:, c]) for c in range(2)], 1)


def follow(ink, line, wide=17):
    """Moves a stroke that was laid down by eye onto the middle of the ink: the best way sideways for the whole line at once."""
    line = even(line, 3.0); way = np.gradient(soft(line, 3), axis=0); way /= np.maximum(np.hypot(*way.T), 1e-6)[:, None]; side = np.stack([-way[:, 1], way[:, 0]], 1); off = np.arange(-wide, wide + 1)
    at = line[:, None] + side[:, None] * off[None, :, None]; x, y = np.clip(at[..., 0], 0, ink.shape[1] - 1).astype(int), np.clip(at[..., 1], 0, ink.shape[0] - 1).astype(int)
    cost = -ink[y, x] + 0.00035 * off[None] ** 2; bend = 0.05 * (off[:, None] - off[None]) ** 2; total = cost[0].copy(); back = []
    for c in cost[1:]:
        t = total[None] + bend; b = t.argmin(1); back.append(b); total = t[np.arange(len(off)), b] + c
    k = int(total.argmin()); ks = [k]
    for b in back[::-1]: k = int(b[k]); ks.append(k)
    return soft(line + side * off[np.array(ks[::-1])][:, None], 1.6)


def pace(line):
    """How a hand travels along a line: it slows down where the line bends, starts from rest and comes to rest. Returns the time at every point, for a top speed of 1."""
    way = np.gradient(soft(line, 4), axis=0); turn = np.unwrap(np.arctan2(way[:, 1], way[:, 0])); bend = soft(np.abs(np.gradient(soft(turn[:, None], 3)[:, 0]))[:, None], 7)[:, 0]
    fast = np.minimum(1, (0.016 / (bend + 0.004)) ** (1 / 3)); fast = np.maximum(0.28, fast); room = 64.0  # Pixels it needs to get going.
    fast[0] = fast[-1] = 0.20
    for order in (range(1, len(fast)), range(len(fast) - 2, -1, -1)):
        last = 0.20
        for i in order:
            last = math.sqrt(min(fast[i] ** 2, last ** 2 + 1.0 / room)); fast[i] = last
    fast = np.maximum(0.17, soft(fast[:, None], min(11.0, len(fast) / 8))[:, 0]); return np.concatenate([[0], np.cumsum(1 / ((fast[1:] + fast[:-1]) / 2))])


def walk(ink, strokes, k):
    """Every point of the way, a hundred a second: (t, x, y, down, up). Up is how far the pencil is off the paper, from 0 to 1."""
    lines = []
    for name, pts in strokes:
        line = even(np.asarray(curve(pts, 6)) * k, 1.0); lines.append((name, line if name in LOOSE else even(follow(ink, line), 1.0)))
    hops = []
    for (_, a), (name, b) in zip(lines[:-1], lines[1:]): hops.append(0.05 if name in JOINED else 0.16 + 0.00062 * math.hypot(*(b[0] - a[-1])))
    times = [pace(line) * (0.55 if "brow" in name else 1.0) for name, line in lines]; scale = (SECONDS - sum(hops) - sum(WAIT.values())) / sum(t[-1] for t in times); print("top speed %.0f pixels a second, lifts %.1f s" % (1 / scale, sum(hops)))
    keys, t0 = [], 0.0
    for i, ((name, line), t) in enumerate(zip(lines, times)):
        if i:
            last, hop = keys[-1], hops[i - 1]; wait = WAIT.get(name, 0.0); a, b = np.array(last[1:3]), line[0]; n = max(3, int((hop + wait) * 100)); n0 = int(hop * 100)
            # Off the paper in an arc: on with the swing of the last line, and down in the direction of the next.
            out, into = (lines[i - 1][1][-1] - lines[i - 1][1][-6]) * 1.2, (line[min(6, len(line) - 1)] - line[0]) * 1.2
            for q in range(1, n):
                u = min(1.0, q / max(1, n - 1)); e = u * u * u * (u * (u * 6 - 15) + 10); u1 = 1 - e; p = a * u1 ** 3 + 3 * (a + out) * u1 ** 2 * e + 3 * (b - into) * u1 * e ** 2 + b * e ** 3
                keys.append((t0 + q / 100, p[0], p[1], 0, 0.0 if name in JOINED else math.sin(math.pi * u) ** 0.8 * min(1.0, 0.45 + hop + wait)))
            t0 += n / 100
            keys.append((t0, b[0], b[1], 0, 0.0))
        else: keys.append((0.0, line[0][0], line[0][1], 0, 0.0))
        t = t0 + t * scale; n = max(2, int(math.ceil((t[-1] - t0) * 100)))
        for q in np.linspace(t0, t[-1], n + 1)[1:]: keys.append((q, np.interp(q, t, line[:, 0]), np.interp(q, t, line[:, 1]), 1, 0.0))
        t0 = t[-1]
    return np.asarray(keys)


def nearest(size, way, reach):
    """For every pixel within reach of one stroke: when the pencil passes closest to it, and how close."""
    w, h = size; best = np.full((h, w), 1e9, np.float32); at = np.zeros((h, w), np.float32)
    for (t0, x0, y0), (t1, x1, y1, d1) in zip(way[:-1, :3], way[1:, :4]):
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


def when(size, way, reach, half=6.5):
    """The same for a whole drawing. Where two lines cross, the spot belongs to the one that was there first, or the first would have a gap."""
    w, h = size; best = np.full((h, w), 1e9, np.float32); at = np.zeros((h, w), np.float32); ends = [i for i in range(len(way)) if way[i][3] == 0 and (i + 1 == len(way) or way[i + 1][3] == 1)] + [len(way)]
    for a, b in zip(ends[:-1], ends[1:]):
        part = np.asarray([way[a]] + [p for p in way[a + 1:b] if p[3] == 1]); t, far = nearest(size, part, reach); far = np.maximum(0, far - half)
        new = far < best - 0.01; best[new] = far[new]; at[new] = t[new]
    return at, best


def note(way, box, total):
    x, y, w, h = box
    return {"seconds": round(float(total), 4), "way": [{"t": round(float(p[0]), 4), "x": round(float((p[1] - x) / w), 5), "y": round(float(1 - (p[2] - y) / h), 5), "down": int(p[3]), "up": round(float(p[4]) if len(p) > 4 else 0.0, 3)} for p in way]}


def times(name, at):
    """Numbers and not a picture: 65536 steps, so that the line never falls behind the pencil."""
    Image.fromarray(np.uint16(np.clip(at, 0, 1) * 65535)).save(OUT / (name + ".png")); print("wrote", name)


def wizard():
    scan = Image.open(HERE / "ScribbleWizard.jpg").convert("L"); k = 900 / scan.height
    a = np.asarray(scan.resize((round(scan.width * k), 900), Image.LANCZOS)).astype(np.float32) / 255
    ink = np.clip((1 - a - 0.06) / 0.72, 0, 1)
    ys, xs = np.nonzero(ink > 0.3); x0, x1, y0, y1 = xs.min() - 14, xs.max() + 14, ys.min() - 14, ys.max() + 6
    near = np.asarray(Image.fromarray(np.uint8(ink * 255)).filter(ImageFilter.GaussianBlur(2.5))).astype(np.float32) / 255; way = walk(near, WIZARD, 900 / SEEN)
    at, _ = when((a.shape[1], a.shape[0]), way, 60); total = way[-1][0]
    ink, at = ink[y0:y1, x0:x1], at[y0:y1, x0:x1]
    save("../Intro/WizardPage", np.dstack([np.full(ink.shape + (3,), 0.17, np.float32), ink]))
    times("WizardWhen", at / total)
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
    times("ScribbleWhen", at / total)
    return note(way, (0, 0, n, n), total)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    drawings = {"wizard": wizard(), "scribble": scribble()}
    (OUT / "Strokes.json").write_text(json.dumps(drawings, separators=(",", ":")))
    print({k: (v["seconds"], len(v["way"])) for k, v in drawings.items()})
