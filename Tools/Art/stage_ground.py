"""Floors seen from above, 6 by 6 units and endless both ways, and the front faces below them, 6 by 3 and endless sideways."""
import math
import numpy as np
from stage_crayon import *
from stage_things import *

PENCIL = (0.55, 0.53, 0.55)


def floor(name, back):
    s = Sheet("Floor" + name, 6, 6, 1024 / 6, back, "xy"); s.edge = SOFT; s.lw = 0.035; return s


def front(name, back):
    s = Sheet("Front" + name, 6, 3, 1024 / 6, back, "x"); s.lw = 0.05; return s


def finish(s, low=(0.36, 0.25, 0.30), deep=0.36, rim=None):
    """Darker towards the bottom, a bright rim where the light catches the edge, and the crayon line along the very top."""
    y = s.grid()[1][..., None]; t = np.clip((2.6 - y) / 2.6, 0, 1) * deep; s.rgb = s.rgb * (1 - t) + s.rgb * np.float32(low) * 1.25 * t
    if rim: s.line([(-0.1, 2.88), (6.1, 2.88)], 0.05, rim, 0.7)
    s.line([(-0.1, 2.965), (6.1, 2.965)], 0.085, INK); s.rgb[:3] = INK  # Solid at the very edge, whatever the hand does.
    return s


def band(s, y0, y1, stuff, line=0.045):
    """A strip right across the sheet."""
    s.fill([(-0.3, y0), (6.3, y0), (6.3, y1), (-0.3, y1)], stuff)
    if line: s.line([(-0.1, y0), (6.1, y0)], line); s.line([(-0.1, y1), (6.1, y1)], line)


# ---- floors -------------------------------------------------------------------------------------------------------------

def FloorDesk():
    old = np.asarray(Image.open(ART / "Stage/Floor.png").convert("RGB")).astype(np.float32) / 255   # The desk everybody already knows, with crayon grain rubbed over it.
    for axis in (0, 1):
        a = np.moveaxis(old, axis, 0).copy(); n = 48; gap = (a[0] - a[-1]) / 2
        for j in range(n): k = (1 - j / n) ** 2; a[j] -= gap * k; a[-1 - j] += gap * k
        old = np.moveaxis(a, 0, axis)
    s = floor("Desk", (0.9, 0.75, 0.55)); y, x = np.mgrid[0:s.H, 0:s.W]; g = grain(86, 22, 1.6)[y, x]; old = old * np.float32([1.0, 0.975, 0.93])
    s.rgb[:] = old * (1 - np.clip(-g - 0.8, 0, 2) * 0.05)[..., None] + (1 - old) * (np.clip(g - 0.9, 0, 2) * 0.12)[..., None]
    s.line([(0, -0.1), (0, 6.1)], 0.034, (0.52, 0.35, 0.22), 0.85, shake=0.6); return s  # The joint between two planks hides the seam.


def FloorNotebook():
    s = floor("Notebook", crayon((0.985, 0.965, 0.90), 28, 0.3))
    for j in range(10): s.line([(-0.1, 0.3 + j * 0.6), (6.1, 0.3 + j * 0.6)], 0.035, (0.60, 0.74, 0.88), 0.8, shake=0.8)
    for x, y in ((1.2, 1.4), (4.6, 4.3)): s.line(star(x, y, 0.26), 0.026, PENCIL, 0.40, closed=True)
    s.line(curve([(2.6, 3.5), (2.9, 3.9), (3.3, 3.5), (3.0, 3.2), (2.8, 3.6), (3.4, 3.9), (3.9, 3.6)]), 0.026, PENCIL, 0.38); s.hatch([(4.1, 1.0), (5.2, 1.0), (5.0, 1.7), (4.2, 1.6)], PENCIL, 40, 0.14, 0.018, 0.25); return s


def FloorTextbook():
    c = (0.81, 0.56, 0.52); s = floor("Textbook", cloth(c, 0.75, 6)); gold = (0.90, 0.76, 0.54)
    for y in (0.22, 5.78): s.line([(-0.1, y), (6.1, y)], 0.045, gold, 0.75, shake=0.7)
    for y in (0.75, 5.25): s.line([(-0.1, y), (6.1, y)], 0.022, gold, 0.65, shake=0.7)
    for x in np.arange(0.375, 6, 0.75):
        for y in (0.485, 5.515): s.fill(star(x, y, 0.13, 0.42, 4), gold, 0.7); s.fill(ell(x + 0.375, y, 0.035, 0.035), gold, 0.6)
    s.line(ell(3, 3, 1.15, 1.15), 0.03, dark(c, 0.22), 0.45, closed=True); s.line(star(3, 3, 0.95, 0.5), 0.03, dark(c, 0.22), 0.45, closed=True); return s


def FloorRuler():
    c = (0.955, 0.85, 0.60); s = floor("Ruler", wood(c, rings=5, bold=0.8)); d = (0.45, 0.33, 0.22)
    for j in range(48): s.line([(j / 8, 0.02), (j / 8, 1.05 if j % 8 == 0 else 0.72 if j % 4 == 0 else 0.42)], 0.036 if j % 8 == 0 else 0.026, d, 0.8, shake=0.4)
    for j in range(24): s.line([(j / 4, 5.98), (j / 4, 5.40 if j % 4 == 0 else 5.70)], 0.024, d, 0.55, shake=0.4)
    s.line([(-0.1, 1.95), (6.1, 1.95)], 0.02, dark(c, 0.25), 0.4); return s


def FloorRug():
    s = floor("Rug", (1, 1, 1)); X, Y = s.grid(); y, x = np.mgrid[0:s.H, 0:s.W]; w = grain(0, 26, 26, 21)[y, x] * 0.028
    cream, coral, teal, sun = (0.965, 0.915, 0.80), (0.925, 0.70, 0.645), (0.655, 0.815, 0.785), (0.965, 0.865, 0.665)
    plan = np.float32([[coral, cream, teal, cream], [cream, sun, cream, coral], [teal, cream, coral, cream], [cream, teal, cream, sun]])
    plan = plan * 0.86 + np.float32(cream) * 0.14  # Faded by many washes, so glue and heroes show up on it.
    tint = plan[(np.floor((Y + w) / 1.5).astype(int) % 4), (np.floor((X - w) / 1.5).astype(int) % 4)]
    s.rgb[:] = cloth(tint, 0.7, 9)(x, y, s.k)
    for j in range(4):
        for q in (([(-0.1, j * 1.5), (6.1, j * 1.5)]), ([(j * 1.5, -0.1), (j * 1.5, 6.1)])): s.line(q, 0.05, (0.68, 0.55, 0.48), 0.38, shake=1.6)
        for u in np.arange(0.1, 6, 0.25): s.line([(u, j * 1.5 + 0.09), (u + 0.12, j * 1.5 + 0.09)], 0.025, (1, 0.97, 0.9), 0.65, shake=0.5); s.line([(j * 1.5 + 0.09, u), (j * 1.5 + 0.09, u + 0.12)], 0.025, (1, 0.97, 0.9), 0.65, shake=0.5)
    return s


def stitches(s, a, b, color, long=0.14, gap=0.10, width=0.032, alpha=0.85):
    a, b = arr(a), arr(b); n = int(np.hypot(*(b - a)) / (long + gap)); d = (b - a) / n
    for j in range(n): s.line([a + d * (j + 0.1), a + d * (j + 0.1 + long / (long + gap))], width, color, alpha, shake=0.4)


def FloorBackpack():
    c = (0.61, 0.71, 0.83); s = floor("Backpack", cloth(c, 0.85, 7)); t = (0.95, 0.88, 0.70)
    for x in (1.5, 4.5):
        s.shade([(x - 0.02, -0.1), (x + 0.45, -0.1), (x + 0.45, 6.1), (x - 0.02, 6.1)], dark(c, 0.6), 0.22, 88, ramp=(x + 0.45, 0, x, 0)); s.line([(x, -0.1), (x, 6.1)], 0.045, dark(c, 0.4), 0.7)
        for e in (-0.14, 0.14): stitches(s, (x + e, 0), (x + e, 6), t)
    s.line([(-0.1, 3), (6.1, 3)], 0.045, dark(c, 0.4), 0.6); stitches(s, (0, 2.86), (6, 2.86), t); return s


def FloorSill():
    c = (0.945, 0.925, 0.875); s = floor("Sill", wood(c, rings=4, bold=0.6)); d = (0.70, 0.64, 0.57)
    for y in (0.0, 2.0, 4.0): s.line([(-0.1, y), (6.1, y)], 0.045, d, 0.75); s.line([(-0.1, y - 0.07), (6.1, y - 0.07)], 0.04, (1, 1, 0.98), 0.7)
    for x, y in ((1.6, 1.1), (4.7, 3.1), (2.7, 5.2)):   # Paint worn down to the wood.
        q = curve([(x - 0.24, y), (x, y + 0.07), (x + 0.27, y + 0.02), (x + 0.05, y - 0.06)], True); s.fill(q, wood((0.84, 0.72, 0.56)), 0.75); s.line(q, 0.018, d, 0.6, closed=True)
    return s


def FloorEasel():
    c = (0.89, 0.71, 0.48); s = floor("Easel", wood(c, rings=5)); d = dark(c, 0.45)
    for y in (0.0, 3.0): s.line([(-0.1, y), (6.1, y)], 0.045, d, 0.65); s.line([(-0.1, y - 0.07), (6.1, y - 0.07)], 0.03, light(c, 0.6), 0.6)
    for x, y, r, k in ((1.3, 1.6, 0.17, BLUE), (4.8, 4.4, 0.20, RED), (3.4, 2.2, 0.10, YELLOW), (2.2, 5.0, 0.12, GREEN)):
        s.fill(curve([(x + r * k0 * math.cos(a), y + r * k0 * math.sin(a)) for a, k0 in zip(np.linspace(0, 6.28, 12, endpoint=False), s.rng.uniform(0.75, 1.25, 12))], True), light(k, 0.25), 0.45)
    s.line([(4.0, 1.0), (5.2, 1.3)], 0.12, light(PURPLE, 0.3), 0.35, taper=0.2); return s


def crumple(s, creases=95):
    """Paper that was a ball once: sharp folds, each bright on one side and dark on the other, over soft dents."""
    X, Y = s.grid(); y, x = np.mgrid[0:s.H, 0:s.W]; tone = 0.022 * grain(30, 75, 48, 22)[y, x] + 0.012 * grain(-40, 40, 22, 23)[y, x]
    for j in range(creases):
        cx, cy, a, long = s.r(0, 6), s.r(0, 6), s.r(0, math.pi), s.r(0.35, 1.0) if j % 3 else s.r(1.0, 2.3); dx, dy = (X - cx + 3) % 6 - 3, (Y - cy + 3) % 6 - 3
        t = (dx * math.cos(a) + dy * math.sin(a)) / long; q = dy * math.cos(a) - dx * math.sin(a) + 0.05 * long * np.sin(t * 5 + cx); fade = np.clip(1 - np.abs(t), 0, 1) ** 0.7
        tone += fade * (np.sign(q) * np.exp(-np.abs(q) / (0.10 + 0.12 * long)) * 0.055 - np.exp(-(q / 0.012) ** 2) * 0.09)
    s.rgb *= (1 + np.clip(tone, -0.24, 0.16))[..., None]


def FloorArtTable():
    c = (0.84, 0.71, 0.55); s = floor("ArtTable", crayon(c, 30, 0.5)); crumple(s)
    for k, q in ((BLUE, [(0.7, 1.2), (1.3, 1.6), (1.1, 1.1), (1.8, 1.5), (1.6, 1.0), (2.2, 1.35)]), (RED, [(4.2, 4.4), (4.8, 4.7), (5.1, 4.3), (4.7, 4.0), (4.4, 4.5)]), (GREEN, [(4.4, 1.3), (4.7, 1.9), (5.0, 1.3), (5.3, 1.9)]), (YELLOW, [(1.2, 4.6), (1.9, 4.9), (2.4, 4.5)])):
        s.line(curve(q), 0.055, k, 0.42, taper=0.1)
    return s


def FloorBookStair():
    c = (0.65, 0.76, 0.62); s = floor("BookStair", cloth(c, 0.75, 6)); g = (0.93, 0.85, 0.62)
    for y, w in ((0.25, 0.045), (0.42, 0.022), (5.75, 0.045), (5.58, 0.022)): s.line([(-0.1, y), (6.1, y)], w, g, 0.75, shake=0.7)
    return s


def FloorSketchbook():
    s = floor("Sketchbook", crayon((0.975, 0.95, 0.885), 34, 0.45)); 
    for q in ([(0.4, 1.5), (2.0, 2.1), (3.6, 1.7), (5.4, 2.3)], [(3.2, 4.6), (4.2, 5.0), (5.6, 4.7)]): s.line(curve(q), 0.028, PENCIL, 0.28, taper=0.1); s.line(curve(arr(q) + (0.05, 0.05)), 0.018, PENCIL, 0.22, taper=0.1)
    s.line(ell(1.5, 4.4, 0.75, 0.75), 0.026, PENCIL, 0.28, closed=True); s.line(ell(1.52, 4.42, 0.79, 0.73, 20, 300), 0.018, PENCIL, 0.22); s.hatch([(0.9, 3.8), (2.0, 3.8), (2.2, 4.4), (1.5, 4.1)], PENCIL, 45, 0.11, 0.018, 0.25); s.hatch([(4.3, 0.4), (5.4, 0.5), (5.2, 1.1), (4.5, 1.0)], PENCIL, 50, 0.12, 0.018, 0.22); return s


# ---- front faces --------------------------------------------------------------------------------------------------------

def FrontDesk():
    c = (0.80, 0.60, 0.40); s = front("Desk", wood(c, rings=4)); band(s, 2.45, 3.1, wood(light(c, 0.16), rings=4)); s.shade([(-0.2, 2.05), (6.2, 2.05), (6.2, 2.43), (-0.2, 2.43)], (0.35, 0.2, 0.15), 0.5, 5, ramp=(0, 2.05, 0, 2.43))
    q = s.shape(rect(0.7, 0.55, 5.3, 1.95, 0.08), wood(light(c, 0.08), rings=4), 0.05); s.line(rect(0.85, 0.70, 5.15, 1.80, 0.06), 0.022, dark(c, 0.4), 0.6, closed=True); s.shape(ell(3.0, 1.28, 0.19, 0.17), (0.93, 0.76, 0.46), 0.05); s.fill(ell(2.95, 1.34, 0.06, 0.05), light(YELLOW, 0.8))
    return finish(s, rim=light(c, 0.75))


def FrontNotebook():
    s = front("Notebook", crayon((0.48, 0.38, 0.38), 20, 0.3)); 
    for y0, h, cover in ((1.62, 1.38, (0.46, 0.66, 0.68)), (0.30, 1.26, (0.86, 0.62, 0.56))):
        band(s, y0 + 0.12, y0 + h - 0.10, paper(PAGES), 0)
        for v in np.arange(y0 + 0.18, y0 + h - 0.14, 0.062): a = s.r(0, 6); s.line([(a, v), (a + s.r(2.5, 5.9), v)], 0.016, (0.66, 0.56, 0.44), s.r(0.3, 0.7))
        for v in (y0, y0 + h - 0.13): band(s, v, v + 0.13, cloth(cover), 0.04)
    for x in np.arange(0.25, 6, 0.5): q = curve([(x - 0.05, 2.35), (x - 0.12, 2.62), (x - 0.02, 3.0)]); s.fill(ell(x - 0.05, 2.33, 0.07, 0.07), (0.4, 0.33, 0.33)); s.line(q, 0.12); s.line(q, 0.06, (0.76, 0.77, 0.80), shake=0)
    return finish(s)


def FrontTextbook():
    s = front("Textbook", crayon((0.45, 0.35, 0.36), 20, 0.3)); y = 2.98
    rows = ((0.80, 0.0, ((3.1, (0.76, 0.44, 0.42), "HISTORY"), (2.9, (0.70, 0.40, 0.40), "MATH"))), (0.72, 1.35, ((3.3, (0.47, 0.60, 0.74), "SCIENCE"), (2.7, (0.86, 0.68, 0.42), "ART"))),
            (0.78, 0.5, ((2.8, (0.52, 0.66, 0.50), "ATLAS"), (3.2, (0.66, 0.54, 0.70), "STORIES"))), (0.75, 2.0, ((3.0, (0.80, 0.56, 0.40), "SPELLING"), (3.0, (0.45, 0.62, 0.62), "MUSIC"))))
    for h, x, books in rows:
        y -= h
        for w, c, t in books: book(s, x, y, w, h + 0.02, 0, c, "spine", t); x += w
    return finish(s)


def FrontRuler():
    c = (0.88, 0.70, 0.36); s = front("Ruler", crayon((0.60, 0.48, 0.42), 22, 0.45)); s.hatch([(0, 0), (6, 0), (6, 2.4), (0, 2.4)], (0.36, 0.26, 0.28), 38, 0.16, 0.03, 0.35)
    s.shade([(-0.2, 1.7), (6.2, 1.7), (6.2, 2.5), (-0.2, 2.5)], (0.25, 0.15, 0.2), 0.6, 5, ramp=(0, 1.7, 0, 2.5)); band(s, 2.50, 3.1, wood(c))
    for j in range(48): s.line([(j / 8, 3.0), (j / 8, 2.76 if j % 4 else 2.66)], 0.024, dark(c, 0.55), 0.7, shake=0.3)
    return finish(s, rim=light(c, 0.6))


def FrontRug():
    s = front("Rug", wood((0.62, 0.48, 0.38), rings=3)); s.shade([(-0.2, 0.9), (6.2, 0.9), (6.2, 2.6), (-0.2, 2.6)], (0.28, 0.18, 0.22), 0.75, 8, ramp=(0, 0.9, 0, 2.6))
    cols = ((0.90, 0.66, 0.60), (0.95, 0.89, 0.76), (0.62, 0.78, 0.75), (0.95, 0.89, 0.76)); s.fill([(-0.2, 2.55), (6.2, 2.55), (6.2, 3.1), (-0.2, 3.1)], cloth((0.93, 0.86, 0.74), 1.6, 9))
    for j in range(48):  # Tassels.
        x = (j + 0.5) / 8; c = cols[int(j / 12) % 4]; e = 2.05 + s.r(-0.07, 0.07); q = [(x - 0.035, 2.55), (x + 0.035, 2.55), (x + 0.06 + s.r(-0.02, 0.03), e), (x - 0.06 + s.r(-0.02, 0.03), e)]; s.shape(q, light(c, 0.2), 0.026); s.line([(x - 0.045, 2.47), (x + 0.045, 2.47)], 0.03, dark(c, 0.3))
    for j in range(4): s.fill([(j * 1.5, 2.58), (j * 1.5 + 1.5, 2.58), (j * 1.5 + 1.5, 3.0), (j * 1.5, 3.0)], cloth(cols[j], 1.6, 9))
    s.line([(-0.1, 2.56), (6.1, 2.56)], 0.05); stitches(s, (0, 2.70), (6, 2.70), (1, 0.97, 0.9)); return finish(s)


def FrontBackpack():
    c = (0.44, 0.56, 0.75); s = front("Backpack", cloth(c, 1.4, 7)); t = (0.95, 0.84, 0.56)
    s.line([(-0.1, 2.35), (6.1, 2.35)], 0.24, dark(c, 0.45), shake=0.6)
    for x in np.arange(0.05, 6, 0.125): s.line([(x, 2.31 + 0.025 * (round(x * 8) % 2)), (x, 2.37 + 0.025 * (round(x * 8) % 2))], 0.05, t, shake=0)
    stitches(s, (0, 2.60), (6, 2.60), light(c, 0.7)); stitches(s, (0, 2.12), (6, 2.12), light(c, 0.7)); s.shape(rect(4.42, 2.20, 4.66, 2.50, 0.05), t, 0.04); s.shape(rect(4.48, 1.78, 4.60, 2.24, 0.04), t, 0.035)
    p = s.shape(rect(0.7, 0.25, 3.5, 1.75, 0.22), cloth(light(c, 0.14), 1.4, 7), 0.05); s.line(rect(0.82, 0.37, 3.38, 1.63, 0.18), 0.025, light(c, 0.7), 0.7, closed=True); s.shape(star(2.1, 0.98, 0.36), t, 0.045)
    band_ = [(5.0, -0.2), (5.42, -0.2), (5.42, 1.92), (5.0, 1.92)]; s.shape(band_, cloth(dark(c, 0.14), 1.4, 7), 0.045); s.shape(rect(4.92, 1.0, 5.50, 1.38, 0.06), (0.78, 0.79, 0.82), 0.045); return finish(s, (0.30, 0.28, 0.42), rim=light(c, 0.55))


def FrontSill():
    c = (0.90, 0.875, 0.82); s = front("Sill", wood(c, rings=4, bold=0.6)); band(s, 2.42, 3.1, wood(light(c, 0.4), rings=4, bold=0.6)); s.shade([(-0.2, 2.0), (6.2, 2.0), (6.2, 2.4), (-0.2, 2.4)], (0.45, 0.36, 0.38), 0.5, 5, ramp=(0, 2.0, 0, 2.4))
    for x in (0.35, 3.35): s.shape(rect(x, 0.45, x + 2.3, 1.85, 0.05), wood(light(c, 0.15), rings=4, bold=0.6), 0.04, SOFT); s.line(rect(x + 0.14, 0.59, x + 2.16, 1.71, 0.04), 0.022, SOFT, 0.6, closed=True)
    return finish(s, (0.46, 0.38, 0.42), 0.34, (1, 1, 1))


def FrontEasel():
    c = (0.78, 0.58, 0.37); s = front("Easel", crayon((0.58, 0.45, 0.38), 22, 0.45)); s.hatch([(0, 0), (6, 0), (6, 2.3), (0, 2.3)], (0.36, 0.26, 0.28), 38, 0.16, 0.03, 0.35)
    for x in (0.6, 3.6): s.shape([(x, -0.2), (x + 0.5, -0.2), (x + 0.5, 2.5), (x, 2.5)], wood(c, True), 0.05); s.shape(ell(x + 0.25, 1.75, 0.10, 0.10), (0.78, 0.79, 0.82), 0.035)
    band(s, 0.75, 1.15, wood(dark(c, 0.05))); s.shade([(-0.2, 1.75), (6.2, 1.75), (6.2, 2.32), (-0.2, 2.32)], (0.25, 0.15, 0.2), 0.55, 5, ramp=(0, 1.75, 0, 2.32)); band(s, 2.32, 3.1, wood(light(c, 0.12))); return finish(s, rim=light(c, 0.7))


def FrontArtTable():
    c = (0.74, 0.56, 0.40); s = front("ArtTable", wood(c, rings=4)); band(s, 0.9, 1.25, wood(dark(c, 0.1)), 0.04); a = np.linspace(0, 6, 37); y = 1.42 + 0.14 * np.sin(a * math.pi) + 0.10 * np.sin(a * math.pi * 7 / 3 + 1) + 0.06 * np.where(np.arange(37) % 2, 1, -1) * 0.8; y[-1] = y[0]
    hang = np.vstack([np.stack([a, y], 1), [(6.0, 3.1), (0.0, 3.1)]]); brown = (0.83, 0.69, 0.53)
    s.shade(np.vstack([np.stack([a, y - 0.22], 1), [(6.0, 3.1), (0.0, 3.1)]]), (0.25, 0.15, 0.15), 0.5, 10); s.fill(np.vstack([[(-0.5, y[0])], np.stack([a, y], 1), [(6.5, y[0]), (6.5, 3.1), (-0.5, 3.1)]]), crayon(brown, 80, 0.45)); s.line(np.stack([a, y], 1), 0.05, shake=0.6)
    X, Y = s.grid(); paper_on = Y > np.interp(X, a, y); sag = np.sin(X * math.pi * 4 / 3 + 0.5 * np.sin(X * math.pi) + 0.12 * Y) * 0.055 + np.sin(X * math.pi * 3 + 1.2 + 0.4 * Y) * 0.03
    s.rgb *= (1 + sag * paper_on * np.clip((3.2 - Y) / 1.2, 0.35, 1))[..., None]   # It hangs in lazy waves.
    for _ in range(9): u, v = s.r(0, 6), s.r(1.9, 2.8); q = [(u, v), (u + s.r(-0.35, 0.35), v - s.r(0.15, 0.45))]; s.line(q, 0.020, dark(brown, 0.35), 0.5, taper=0.2); s.line(arr(q) + (0.03, 0), 0.020, light(brown, 0.5), 0.5, taper=0.2)
    for x, k in ((1.1, BLUE), (3.9, RED), (4.15, RED), (5.3, YELLOW)): s.line([(x, 3.0), (x, 2.45 - s.r(0, 0.4))], 0.10, k, 0.75, taper=0.1)
    tape(s, 2.5, 2.72, 0.42, 0.62, 4); return finish(s, rim=light(brown, 0.6))


def FrontBookStair():
    s = front("BookStair", crayon((0.42, 0.34, 0.34), 20, 0.3)); 
    for y0, h, c in ((1.66, 1.34, (0.50, 0.66, 0.50)), (0.26, 1.32, (0.80, 0.56, 0.44))):
        band(s, y0 + 0.16, y0 + h - 0.14, paper(PAGES), 0)
        for v in np.arange(y0 + 0.23, y0 + h - 0.2, 0.058): a = s.r(0, 6); s.line([(a, v), (a + s.r(2.5, 5.9), v)], 0.016, (0.66, 0.56, 0.44), s.r(0.3, 0.7))
        s.shade([(-0.2, y0 + h * 0.6), (6.2, y0 + h * 0.6), (6.2, y0 + h - 0.15), (-0.2, y0 + h - 0.15)], (0.4, 0.28, 0.25), 0.4, 5, ramp=(0, y0 + h * 0.6, 0, y0 + h))
        for v in (y0, y0 + h - 0.20): band(s, v, v + 0.20, cloth(c), 0.045)
    q = s.shape([(4.5, 1.86), (4.78, 1.86), (4.78, 1.15), (4.64, 1.32), (4.5, 1.15)], RED, 0.04); return finish(s)


def FrontSketchbook():
    s = front("Sketchbook", crayon((0.46, 0.36, 0.38), 20, 0.3)); band(s, 0.95, 3.1, paper((0.95, 0.90, 0.80)), 0)
    for v in np.arange(1.02, 2.88, 0.062):
        for _ in range(2): a = s.r(0, 6); s.line([(a, v), (a + s.r(1.5, 4.5), v + s.r(-0.015, 0.015))], 0.017, (0.64, 0.55, 0.46), s.r(0.25, 0.65))
    for x in (1.3, 3.1, 5.2): s.hatch([(x, 1.1), (x + 0.6, 1.1), (x + 0.5, 2.7), (x + 0.1, 2.7)], (0.60, 0.50, 0.44), 70, 0.10, 0.018, 0.25)
    band(s, 0.62, 0.95, cloth((0.74, 0.38, 0.38)), 0.05); s.line([(-0.1, 0.86), (6.1, 0.86)], 0.035, (0.92, 0.66, 0.62), 0.7); return finish(s, rim=(1, 1, 0.97))


ALL = (FloorDesk, FloorNotebook, FloorTextbook, FloorRuler, FloorRug, FloorBackpack, FloorSill, FloorEasel, FloorArtTable, FloorBookStair, FloorSketchbook,
       FrontDesk, FrontNotebook, FrontTextbook, FrontRuler, FrontRug, FrontBackpack, FrontSill, FrontEasel, FrontArtTable, FrontBookStair, FrontSketchbook)
