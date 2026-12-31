"""Everything that stands on the stage. A prop is one upright picture: the front face with the top face above it."""
import math
import numpy as np
from stage_crayon import *
from stage_things import *

H, D = 0.866, 0.5   # How much of a height and of a depth is left on screen under the 30 degree camera.
STEEL = (0.76, 0.77, 0.80)
HAZE = (0.97, 0.92, 0.84)   # Big things are rubbed a little paler, so the heroes in front of them stay the brightest.


def prop(name, w, h, ppu=200):
    return Sheet(name, w, h, ppu)


def wood_box(s, x, y, w, h, top, color, lw=None):
    lw = lw or s.lw; i = lw * 0.62
    t = s.shape(rect(x + i, y + h - 0.02, x + w - i, y + h + top - i, 0.06), wood(light(color, 0.28)), 0); s.line(t, lw, closed=True, shake=0)
    b = s.shape(rect(x + i, y + i, x + w - i, y + h, 0.06), wood(color), 0); s.shade(b, dark(color, 0.8), 0.4, 10, ramp=(x, y + h * 0.7, x, y))
    s.line([(x + 0.08, y + h - lw), (x + w - 0.08, y + h - lw)], 0.035, light(color, 0.75), 0.7, taper=0.1); s.line(b, lw, closed=True, shake=0)
    return b


def Eraser():
    w, f, t = 1.8, 1.1 * H, 1.1 * D; s = prop("Eraser", w, f + t); c = (0.90, 0.53, 0.60); i = 0.04
    top = s.shape(rect(i, f - 0.12, w - i, f + t - i, 0.16), light(c, 0.42), 0)
    s.shade(top, c, 0.45, 24, ramp=(0.4, f + 0.1, 1.9, f + t + 0.3)); s.line(top, s.lw, closed=True, shake=0)
    s.shade(ell(1.42, f + t * 0.66, 0.26, 0.11), (0.45, 0.42, 0.48), 0.5, 15)  # Rubbed-off pencil on the corner.
    b = s.shape(rect(i, i, w - i, f + 0.02, 0.15), c, 0)
    s.shade(b, (0.52, 0.20, 0.33), 0.5, 16, ramp=(0, f * 0.8, 0, 0)); s.line([(0.18, f - 0.09), (w - 0.18, f - 0.09)], 0.07, light(c, 0.8), 0.8, taper=0.12)
    s.write("ERASER", w / 2, f * 0.50, 0.27, dark(c, 0.36), 0.045); s.line(b, s.lw, closed=True, shake=0)
    return s


def rolling(name, w, front, length, color, tip_long, ppu, marker=False):
    """A pencil or marker that points away from the camera: its round end in front, its back going up the picture."""
    s = prop(name, w, front + length, ppu); s.lw = 0.055; i = 0.033; top = front + length; mid = w / 2; y0 = front * 0.5
    shoulder = top - tip_long
    if marker:
        b = s.shape(rect(i, y0, w - i, shoulder, 0.02), color, 0)
        s.fill([(0, y0), (w, y0), (w, front + 0.34), (0, front + 0.34)], dark(color, 0.12), inside=b)
        s.shape([(w * 0.2, shoulder), (w * 0.8, shoulder), (w * 0.70, shoulder + tip_long * 0.55), (w * 0.30, shoulder + tip_long * 0.55)], (0.90, 0.89, 0.87))
        s.shape(rect(w * 0.37, shoulder + tip_long * 0.45, w * 0.63, top - i, 0.06), dark(color, 0.12))
        s.shape(rect(w * 0.0 + i, front + 0.52, w - i, shoulder - 0.22, 0.02), CREAM, 0.03)
        s.shape(star(mid, front + 0.72, 0.13), color, 0.028)
    else:
        s.shape([(w * 0.06, shoulder - 0.04), (w * 0.94, shoulder - 0.04), (w * 0.60, top - i), (w * 0.40, top - i)], wood((0.93, 0.78, 0.56), True))
        s.fill([(w * 0.33, shoulder + tip_long * 0.62), (w * 0.67, shoulder + tip_long * 0.62), (w * 0.58, top - i), (w * 0.42, top - i)], (0.33, 0.32, 0.34))
        b = s.shape(rect(i, y0, w - i, shoulder, 0.02), color, 0)
        s.line([(i + 0.03, shoulder - 0.01), (w * 0.3, shoulder - 0.09), (w * 0.5, shoulder), (w * 0.7, shoulder - 0.09), (w - i - 0.03, shoulder - 0.01)], 0.035, dark(color, 0.45), shake=0.3)
    s.shade([(w * 0.70, 0), (w, 0), (w, top), (w * 0.70, top)], dark(color, 0.75), 0.42, 88, inside=b)
    s.shade([(0, 0), (w * 0.16, 0), (w * 0.16, top), (0, top)], dark(color, 0.7), 0.25, 88, inside=b)
    s.line([(w * 0.34, front + 0.28), (w * 0.34, shoulder - 0.12)], w * 0.10, light(color, 0.8), 0.8, taper=0.06, inside=b)
    s.line(b, s.lw, closed=True, shake=0)
    if not marker:
        s.fill([(i, y0), (w - i, y0), (w - i, front + 0.10), (i, front + 0.10)], (0.92, 0.58, 0.64))
        s.shape(rect(i, front + 0.05, w - i, front + 0.25, 0.02), STEEL, 0.045)
        for v in (0.10, 0.15, 0.20): s.line([(i, front + v), (w - i, front + v)], 0.016, (0.45, 0.46, 0.5), 0.8)
        s.line([(i, y0), (i, front + 0.1)], s.lw); s.line([(w - i, y0), (w - i, front + 0.1)], s.lw)
    face = (0.92, 0.58, 0.64) if not marker else dark(color, 0.12)
    e = s.shape(ell(mid, front / 2 + 0.005, mid - i, front / 2 - i), light(face, 0.12), 0)
    s.shade(e, dark(face, 0.6), 0.45, 20, ramp=(mid, front * 0.75, mid + 0.05, 0)); s.line(ell(mid - 0.02, front * 0.55, w * 0.24, front * 0.24), 0.026, dark(face, 0.22), 0.8, closed=True)
    s.line(ell(mid, front * 0.5, w * 0.34, front * 0.34, 105, 165, 12), 0.05, light(face, 0.85), 0.9, taper=0.2); s.line(e, s.lw, closed=True, shake=0)
    return s


def Pencil(): return rolling("Pencil", 0.5, 0.6 * H, 3.4 * D, (0.95, 0.75, 0.30), 0.40, 200)


def Marker(): return rolling("Marker", 0.75, 0.7 * H, 1.9 - 0.7 * H, (0.36, 0.56, 0.84), 0.30, 300, True)


BOX, CHEVRON = (0.96, 0.78, 0.32), (0.36, 0.60, 0.36)


def CrayonBox():
    w, f, t = 1.4, 1.2 * H, 1.2 * D; s = prop("CrayonBox", w, f + t); i = 0.037
    top = s.shape(rect(i, f - 0.02, w - i, f + t - i, 0.04), light(BOX, 0.42), 0)
    s.shape(rect(0.22, f + 0.0, w - 0.22, f + t * 0.52, 0.10), light(BOX, 0.62), 0.03, dark(BOX, 0.4))  # The tuck-in flap.
    s.line([(i, f + t * 0.72), (w - i, f + t * 0.72)], 0.022, dark(BOX, 0.35), 0.7); s.line(top, s.lw, closed=True, shake=0)
    b = s.shape(rect(i, i, w - i, f, 0.04), BOX, 0)
    for y0, sign in ((f - 0.24, 1), (0.05, 1)):
        s.fill([(0, y0), (w, y0), (w, y0 + 0.19), (0, y0 + 0.19)], CHEVRON, inside=b)
        zig = [(w * j / 10, y0 + (0.05 if j % 2 else 0.14)) for j in range(11)]; s.line(zig, 0.03, light(BOX, 0.4), shake=0.4, inside=b)
    win = s.shape(rect(0.16, 0.30, w - 0.16, 0.74, 0.20), dark(BOX, 0.55), 0)
    for j, c in enumerate((RED, ORANGE, GREEN, BLUE, PURPLE)):  # The crayons inside, seen through the window.
        x = 0.29 + j * 0.205; q = rect(x - 0.085, 0.1, x + 0.085, 0.58, 0.03); s.fill(q, c, inside=win)
        s.fill([(x - 0.07, 0.56), (x + 0.07, 0.56), (x + 0.025, 0.71), (x - 0.025, 0.71)], dark(c, 0.08), inside=win)
        s.line([(x - 0.085, 0.50), (x + 0.085, 0.50)], 0.02, dark(c, 0.5), inside=win); s.line([(x - 0.03, 0.32), (x - 0.03, 0.47)], 0.025, light(c, 0.7), 0.8, inside=win)
        s.line([(x + 0.1, 0.28), (x + 0.1, 0.6)], 0.022, (0.3, 0.2, 0.2), 0.8, inside=win)
    s.line(win, 0.045, closed=True, shake=0); s.shade(b, (0.45, 0.24, 0.12), 0.38, 10, ramp=(0, f * 0.6, 0, 0)); s.shade([(w * 0.8, 0), (w, 0), (w, f), (w * 0.8, f)], (0.45, 0.24, 0.12), 0.18, 80, inside=b)
    s.line(b, s.lw, closed=True, shake=0)
    s.veil(HAZE, 0.13)
    return s


def CrayonBoxBroken():
    s = prop("CrayonBoxBroken", 1.4, 0.95); s.lw = 0.055; i = 0.035
    s.shape([(0.16, 0.20), (0.05, 0.56), (0.26, 0.62), (0.30, 0.88), (0.52, 0.72), (0.70, 0.91), (0.88, 0.72), (1.10, 0.87), (1.14, 0.62), (1.35, 0.54), (1.24, 0.20)], light(BOX, 0.35))
    stick(s, 0.34, 0.60, 0.74, 0.19, 8, BLUE, 0.04); stick(s, 1.16, 0.44, 0.76, 0.19, 172, PURPLE, 0.04)
    b = s.shape([(0.05, 0.06), (i, 0.30), (0.20, 0.38), (0.36, 0.28), (0.52, 0.37), (0.70, 0.27), (0.88, 0.36), (1.06, 0.27), (1.22, 0.38), (1.4 - i, 0.28), (1.35, 0.06)], BOX, 0)
    s.fill([(0, 0.10), (1.4, 0.10), (1.4, 0.21), (0, 0.21)], CHEVRON, inside=b); s.shade(b, (0.45, 0.24, 0.12), 0.3, 10, ramp=(0, 0.3, 0, 0)); s.line(b, s.lw, closed=True, shake=0)
    stick(s, 0.33, 0.12, 0.80, 0.19, 3, RED, 0.04)
    return s


def RulerRamp():
    w, rise, t = 3.0, 1.4 * H, 1.7 * D; s = prop("RulerRamp", w, rise + t); c = (0.93, 0.74, 0.36); i = 0.036; up = lambda x: rise * x / w; slab = 0.13
    # What it leans on: a couple of books in the shade.
    s.fill([(0.30, 0.03), (w - i, 0.03), (w - i, rise - 0.10), (0.30, up(0.30) - 0.06)], crayon((0.52, 0.42, 0.41), 24, 0.35))
    book(s, 1.62, 0, w - 1.62, 0.40, 0, dark(BLUE, 0.12), "pages"); book(s, 2.10, 0.40, w - 2.10, 0.42, 0, dark(RED, 0.12), "pages")
    s.shade([(0.3, 0), (w, 0), (w, rise), (0.3, up(0.3))], (0.25, 0.16, 0.22), 0.45, 24)
    s.line([(0.34, i), (w - i, i)], 0.045); s.line([(w - i, i), (w - i, rise)], 0.05)
    top = s.shape([(i, i), (w - i, up(w) - 0.01), (w - i, up(w) + t - i), (i, t - i)], wood(light(c, 0.25), rings=4), 0)
    s.shade(top, light(c, 0.95), 0.3, 25, ramp=(0.5, 0.2, 2.8, 2.0))
    for j in range(1, 47):  # Tick marks along both long edges.
        x = w * j / 47; long = 0.24 if j % 8 == 0 else 0.16 if j % 4 == 0 else 0.09
        s.line([(x, up(x) + 0.045), (x, up(x) + 0.045 + long)], 0.022, dark(c, 0.62), 0.9, shake=0.3); s.line([(x, up(x) + t - 0.05), (x, up(x) + t - 0.05 - long * 0.7)], 0.018, dark(c, 0.55), 0.7, shake=0.3)
    s.shape(place(ell(0, 0, 0.13, 0.075), 2.74, up(2.74) + t * 0.5, 22), (0.42, 0.32, 0.30), 0.03)
    s.line(top, s.lw, closed=True, shake=0)
    f = s.shape([(i, i), (0.34, i * 0.9), (w - i, up(w) - slab), (w - i, up(w) + 0.01)], wood(dark(c, 0.16)), 0); s.line(f, 0.045, closed=True, shake=0)
    s.line([(0.15, 0.10), (w - 0.1, up(w) - 0.045)], 0.03, light(c, 0.7), 0.6, taper=0.1)
    s.veil(HAZE, 0.13)
    return s


def Lunchbox():
    f, t = 1.4 * H, 1.7 * D; s = prop("Lunchbox", 9.5, f + t)
    lunchbox(s, 0.0, 0, 2.10, f, t, BLUE, PINK, sticker_rainbow(s)); lunchbox(s, 2.10, 0, 1.60, f, t, (0.80, 0.36, 0.36), STEEL, sticker_star(s), True)
    lunchbox(s, 3.70, 0, 2.20, f, t, GREEN, YELLOW, sticker_flower(s)); lunchbox(s, 5.90, 0, 1.50, f, t, (0.62, 0.52, 0.78), STEEL, sticker_heart(s, PINK), True)
    lunchbox(s, 7.40, 0, 2.10, f, t, ORANGE, TEAL, sticker_star(s, CREAM))
    s.veil(HAZE, 0.13)
    return s


def ToyBlock():
    w, f, t = 1.2, 1.2 * H, 1.2 * D; s = prop("ToyBlock", w, f + t); c = (0.90, 0.72, 0.48); wood_box(s, 0, 0, w, f, t, c)
    s.shape(rect(0.15, 0.14, w - 0.15, f - 0.12, 0.06), light(RED, 0.10), 0.035, dark(RED, 0.4)); s.shape(rect(0.24, 0.23, w - 0.24, f - 0.21, 0.05), light(c, 0.5), 0.025, dark(RED, 0.3))
    s.write("A", w / 2, f / 2, 0.44, RED, 0.10)
    s.shape(rect(0.16, f + 0.10, w - 0.16, f + t - 0.12, 0.05), light(BLUE, 0.35), 0.03, dark(BLUE, 0.35))
    s.shape(rect(0.25, f + 0.16, w - 0.25, f + t - 0.18, 0.04), light(c, 0.62), 0.02, dark(BLUE, 0.25)); s.shape(star(w / 2, f + t / 2 - 0.01, 0.14) * (1, 0.6) + (0, 0.4 * (f + t / 2)), light(BLUE, 0.15), 0.02, dark(BLUE, 0.35))
    return s


def PlantPot():
    w, f, t = 1.3, 1.35 * H, 1.2 * D; s = prop("PlantPot", w, f + t + 0.7 * H); c = (0.83, 0.49, 0.34); i = 0.036; mid = w / 2; rim = 0.26; b = 0.40; cy = f + t / 2 - 0.02
    low = [(mid + b * math.cos(a), 0.11 + 0.075 * math.sin(a)) for a in np.linspace(0, -math.pi, 14)]
    pot = s.shape([(w - 0.13, f - rim + 0.1)] + low + [(0.13, f - rim + 0.1)], c, 0)
    s.shade([(mid + 0.12, 0), (w, 0), (w, f), (mid + 0.3, f)], dark(c, 0.8), 0.45, 80, inside=pot); s.shade([(0, f - rim - 0.16), (w, f - rim - 0.16), (w, f), (0, f)], dark(c, 0.8), 0.45, 5, inside=pot)
    s.line([(0.30, 0.25), (0.25, f - rim - 0.2)], 0.09, light(c, 0.6), 0.7, taper=0.2); s.line(pot, s.lw, closed=True, shake=0)
    arc = lambda y, k=1: [(mid + (mid - i) * math.cos(a), y + (t / 2 - 0.05) * k * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, 26)]
    band = s.shape(arc(cy) + arc(cy - rim)[::-1], light(c, 0.05), 0); s.shade([(mid + 0.2, 0), (w, 0), (w, cy), (mid + 0.35, cy)], dark(c, 0.8), 0.35, 80, inside=band); s.line(band, s.lw, closed=True, shake=0)
    s.shape(ell(mid, cy, mid - i, t / 2 - 0.045), light(c, 0.34)); soil = s.shape(ell(mid, cy - 0.01, mid - 0.13, t / 2 - 0.11), (0.45, 0.32, 0.26), 0.035)
    s.shade(soil, (0.2, 0.12, 0.12), 0.4, 20, ramp=(0, cy - 0.2, 0, cy + 0.25))
    for _ in range(22): s.fill(ell(mid + s.r(-0.42, 0.42), cy + s.r(-0.13, 0.13), 0.02, 0.014), s.pick([(0.62, 0.48, 0.38), (0.32, 0.22, 0.2)]), inside=soil)
    leaf = (0.52, 0.72, 0.46); x0, y0 = mid, cy + 0.03
    for layer, (n, long, wide, tone) in enumerate(((9, 0.47, 0.105, 0.14), (7, 0.36, 0.10, 0.0), (5, 0.24, 0.085, -0.25))):
        a = [180 * (j + 0.5) / n + s.r(-4, 4) for j in range(n)]
        for q in sorted(a, key=lambda v: -abs(v - 90) if layer else abs(v - 90)):
            l = long * (1 if 25 < q < 155 else 0.92) * s.r(0.94, 1.05); shape = curve([(0, -wide * 0.5), (l * 0.55, -wide), (l * 0.92, -wide * 0.35), (l * 1.04, 0), (l * 0.92, wide * 0.35), (l * 0.55, wide), (0, wide * 0.5)])
            col = dark(leaf, tone) if tone > 0 else light(leaf, -tone); g = s.shape(place(shape, x0, y0 + layer * 0.015, q), col, 0.04)
            s.line(place([(l * 0.15, 0), (l * 0.85, 0)], x0, y0 + layer * 0.015, q), 0.022, light(col, 0.5), 0.8, taper=0.2); s.fill(place(ell(l * 0.98, 0, 0.022, 0.018), x0, y0 + layer * 0.015, q), PINK, 0.8)
    s.shape(ell(x0, y0 + 0.07, 0.075, 0.055), light(leaf, 0.45), 0.03)
    return s


def BookBridge():
    f, t = 1.4 * H, 1.6 * D; s = prop("BookBridge", 8.4, f + t); h = f / 3
    s.fill([(2.2, 0.0), (6.2, 0.0), (6.2, f - 0.05), (2.2, f - 0.05)], crayon((0.52, 0.42, 0.42), 24, 0.35))  # The dark underneath.
    s.shade([(2.2, 0.0), (6.2, 0.0), (6.2, 0.62), (2.2, 0.62)], (0.62, 0.50, 0.46), 0.5, 4, ramp=(0, 0.55, 0, 0)); s.line([(2.2, 0.03), (6.2, 0.03)], 0.04, alpha=0.7)
    for x, books in ((0.0, ((0.0, 2.75, BLUE, "spine", "ATLAS"), (0.10, 2.6, GREEN, "pages", None), (0.02, 2.65, RED, "spine", None))),
                     (5.65, ((0.0, 2.75, TEAL, "pages", None), (0.08, 2.62, ORANGE, "spine", "TALES"), (0.0, 2.73, PURPLE, "pages", None)))):
        for j, (dx, w, c, side, title) in enumerate(books): book(s, x + dx, h * j, w, h, t if j == 2 else 0.12, dark(c, 0.05), side, title)
    c = (0.80, 0.60, 0.38); x0, x1 = 1.55, 6.85; bh = 0.15
    p = s.shape(rect(x0, f - 0.02, x1, f + t - 0.035, 0.10), wood(light(c, 0.30)), 0); s.shade(p, dark(c, 0.4), 0.14, 10, ramp=(0, f + 0.2, 0, f + t)); s.line(p, s.lw, closed=True, shake=0)
    e = s.shape(rect(x0, f - bh, x1, f + 0.01, 0.05), wood(dark(c, 0.10)), 0.05); s.shade([(2.8, f - bh - 0.16), (5.6, f - bh - 0.16), (5.6, f - bh), (2.8, f - bh)], (0.25, 0.16, 0.2), 0.5, 4)
    # The clip lies flat, so nobody trips over it.
    s.shape(rect(1.72, f + 0.16, 2.02, f + t - 0.17, 0.05), STEEL, 0.045); s.shape(rect(1.98, f + 0.27, 2.22, f + t - 0.28, 0.07), light(STEEL, 0.4), 0.045); s.line([(1.80, f + 0.24), (1.80, f + t - 0.25)], 0.03, (1, 1, 1), 0.8)
    s.shape(ell(2.1, f + t / 2, 0.045, 0.035), (0.4, 0.4, 0.44), 0.02)
    s.veil(HAZE, 0.13)
    return s


def wire(s, pts, thick, color):
    s.line(pts, thick + 0.062, shake=0.25, rag=0.8); s.line(pts, thick, color, shake=0); s.line(arr(pts) + (-0.010, 0.012), thick * 0.32, light(color, 0.8), 0.9, shake=0)


def clips(name, deep, colors):
    """A fence that runs straight away from the camera. A real wire fence would be one thin line from here, so it is a row of
    paperclips standing one behind the other, each of them turned towards us."""
    s = prop(name, 0.6, 0.9 * H + deep * D); n = len(colors); tall = 0.9 * H - 0.02; e = 0.065
    for j in range(n - 1, -1, -1):  # Far to near.
        y = 0.01 + (deep * D - 0.01) * j / (n - 1); X = lambda u: e + (0.6 - 2 * e) * u; Y = lambda v: y + e + (tall - 2 * e) * v
        def bend(u0, u1, v, up): cx, r = (X(u0) + X(u1)) / 2, (X(u1) - X(u0)) / 2; return [(cx - r * math.cos(q), Y(v) + (r if up else -r) * math.sin(q)) for q in np.linspace(0, math.pi, 12)]
        s.shade(ell(0.3, y + 0.05, 0.27, 0.05), alpha=0.30, full=1.0)
        wire(s, [(X(0.0), Y(0.34))] + bend(0.0, 1.0, 0.66, True) + bend(0.22, 1.0, 0.27, False)[::-1] + bend(0.22, 0.76, 0.60, True) + [(X(0.76), Y(0.36))], 0.062, colors[j])
    return s


def Paperclip(): return clips("Paperclip", 1.8, (RED, YELLOW, BLUE))
def PaperclipLong(): return clips("PaperclipLong", 3.6, (RED, YELLOW, BLUE, GREEN, PINK))


def Palette():
    w, f, t = 5.5, 0.4 * H, 3.8 * D; s = prop("Palette", w, f + t); c = (0.93, 0.92, 0.89); i = 0.037
    top = s.shape(rect(i, f - 0.02, w - i, f + t - i, 0.16), paper(c), 0); s.line(rect(0.12, f + 0.09, w - 0.12, f + t - 0.13, 0.10), 0.03, dark(c, 0.3), 0.7, closed=True); s.line(top, s.lw, closed=True, shake=0)
    cols = (RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK)
    for row, y in enumerate((f + 0.20, f + 0.72)):
        for j in range(8):
            x = 0.24 + j * 0.635; c0 = cols[(j + row * 3) % 8] if row else cols[j]; c0 = dark(c0, 0.10) if row else c0
            s.fill(rect(x - 0.02, y - 0.03, x + 0.595, y + 0.43, 0.10), dark(c, 0.22)); q = s.shape(rect(x + 0.02, y, x + 0.555, y + 0.38, 0.09), mix(c0, (1, 1, 1), 0.05), 0)
            s.shade(q, dark(c0, 0.55), 0.55, 20, ramp=(x, y + 0.12, x, y + 0.42)); s.fill(curve([(x + 0.10, y + 0.10), (x + 0.25, y + 0.07), (x + 0.36, y + 0.11), (x + 0.22, y + 0.15)], True), light(c0, 0.85), 0.8)
            s.line(q, 0.042, closed=True, shake=0)
    for x0, x1, c0, c1 in ((0.24, 1.72, BLUE, PURPLE), (1.88, 3.36, PINK, ORANGE), (3.52, 5.26, YELLOW, GREEN)):  # Mixing wells with leftover washes.
        y0, y1 = f + 1.26, f + t - 0.17; q = s.shape(rect(x0, y0, x1, y1, 0.10), (0.98, 0.97, 0.95), 0); m = (x0 + x1) / 2
        s.fill(curve([(x0 + 0.1, y0 + 0.1), (m, y0 + 0.05), (m + 0.1, y1 - 0.1), (x0 + 0.2, y1 - 0.06)], True), light(c0, 0.35), 0.75, inside=q); s.fill(curve([(m - 0.1, y0 + 0.1), (x1 - 0.12, y0 + 0.08), (x1 - 0.15, y1 - 0.1), (m, y1 - 0.08)], True), light(c1, 0.35), 0.7, inside=q)
        s.shade(q, (0.4, 0.35, 0.4), 0.35, 5, ramp=(0, y1 - 0.14, 0, y1 + 0.03)); s.line(q, 0.035, dark(c, 0.55), closed=True, shake=0)
    b = s.shape(rect(i, i, w - i, f, 0.08), paper(dark(c, 0.09)), 0); s.shade(b, (0.42, 0.38, 0.46), 0.5, 5, ramp=(0, f, 0, 0)); s.line([(0.2, f - 0.06), (w - 0.2, f - 0.06)], 0.04, (1, 1, 1), 0.9, taper=0.05)
    for x, c0 in ((1.1, BLUE), (3.9, RED), (4.12, RED)): s.fill(curve([(x - 0.07, f), (x - 0.05, 0.16), (x, 0.09), (x + 0.05, 0.17), (x + 0.07, f)]), c0, 0.9)
    s.line(b, s.lw, closed=True, shake=0)
    s.veil(HAZE, 0.13)
    return s


def SketchbookTerrace():
    f, t = 1.4 * H, 1.7 * D; s = prop("SketchbookTerrace", 8.4, f + t); h = f / 3
    for x, w, books in ((0.0, 4.2, ((0.0, 4.2, GREEN), (0.08, 4.05, ORANGE), (0.0, 4.2, (0.40, 0.55, 0.74)))), (4.2, 4.2, ((0.0, 4.2, PURPLE), (0.06, 4.1, TEAL), (0.0, 4.2, (0.86, 0.50, 0.46))))):
        for j, (dx, w0, c) in enumerate(books):
            last = j == 2; y = h * j; book(s, x + dx, y, w0, h, t if last else 0.1, c, "spine" if j == 1 else "pages", lid=light(c, 0.34) if last else None)
            for u in np.arange(0.35, w0 - 0.2, 0.44) if last else ():  # Wire rings through the front edge.
                q = curve([(x + dx + u, y + h * 0.40), (x + dx + u - 0.06, y + h * 0.80), (x + dx + u, y + h + 0.12), (x + dx + u + 0.05, y + h + 0.10)]); s.line(q, 0.105, shake=0.2); s.line(q, 0.05, STEEL, shake=0)
        c = books[2][2]; m = x + w / 2; q = s.shape(rect(m - 0.95, f + 0.23, m + 0.95, f + t - 0.17, 0.05), CREAM, 0.035)
        s.write("SKETCH" if x == 0 else "ART", m - (0.0 if x == 0 else 0.25), f + 0.23 + (t - 0.40) / 2, 0.22, dark(c, 0.25), 0.04)
        if x: s.shape(star(m + 0.5, f + 0.46, 0.17) * (1, 0.75) + (0, 0.25 * (f + 0.46)), YELLOW, 0.028)
    s.veil(HAZE, 0.13)
    return s


def Dictionary():
    f, t = 1.3 * H, 2.7 * D; s = prop("Dictionary", 3.6, f + t); h = f / 2; c, d, gold = (0.70, 0.30, 0.32), (0.32, 0.42, 0.62), (0.92, 0.74, 0.40)
    book(s, 0.0, 0, 3.6, h, 0.12, d, "spine", "WORDS A-M", gold); book(s, 0.05, h, 3.5, h, t, c, "spine", "DICTIONARY", gold, lid=light(c, 0.20))
    for e, lw in ((0.17, 0.045), (0.25, 0.02)): s.line(rect(0.05 + e, f + e * 0.6, 3.55 - e, f + t - e * 0.6, 0.03), lw, gold, 0.9, closed=True)
    for x in (0.42, 3.18):
        for y in (f + 0.26, f + t - 0.26): s.shape(star(x, y, 0.11, 0.4, 4) * (1, 0.7) + (0, 0.3 * y), gold, 0)
    s.write("A-Z", 1.8, f + t * 0.52, 0.46, light(gold, 0.15), 0.075); s.line(ell(1.8, f + t * 0.52, 0.86, 0.40), 0.03, gold, 0.9, closed=True)
    s.veil(HAZE, 0.13)
    return s


# ---- scenery ------------------------------------------------------------------------------------------------------------

def craft_bin(s, x, y, w, h, lid, tilt=0, open_front=True):
    """A clear plastic bin; the crayons inside are drawn first and the plastic is a thin milky film over them."""
    P = lambda p: place(p, x + w / 2, y, tilt) if tilt else arr(p) + (x + w / 2, y); s_in = P(rect(-w / 2 + 0.05, 0.05, w / 2 - 0.05, h * 0.86, 0.14))
    s.fill(s_in, (0.80, 0.87, 0.88), 0.96); n = int(w * 3.4)
    for row in (2, 1, 0):
        for j in range(n):
            u = -w / 2 + 0.2 + (w - 0.4) * (j + 0.5 * (row % 2)) / n; a = s.r(65, 115) if row else s.pick([s.r(0, 28), s.r(152, 180)])
            q = P([(u, 0.13 + (row - 1) * h * 0.09 if row else 0.13 + h * 0.05 * (j % 3))])[0]; start = q if row else q + (0.35 if a > 90 else -0.35, 0.06)
            if x + 0.16 < start[0] < x + w - 0.16 and x + 0.18 < start[0] + h * 0.5 * math.cos(math.radians(a)) < x + w - 0.18: stick(s, start[0], start[1], h * (0.50 if row else 0.42), 0.17, a + tilt, s.vary(s.pick(RAINBOW)), 0.032)
    s.fill(s_in, (0.93, 0.97, 0.98), 0.30); s.shade(s_in, (0.35, 0.45, 0.52), 0.3, 80, ramp=(x + w * 0.6, 0, x + w * 1.2, 0))
    for u in (0.12, 0.17): s.line(P([(-w / 2 + w * u, h * 0.16), (-w / 2 + w * (u + 0.02), h * 0.72)]), 0.05, (1, 1, 1), 0.75, taper=0.15)
    s.line(s_in, 0.055, closed=True, shake=0.6); s.line(P([(-w / 2 + 0.1, h * 0.12), (w / 2 - 0.1, h * 0.12)]), 0.02, (0.45, 0.5, 0.55), 0.6)
    q = s.shape(P(rect(-w / 2, h * 0.82, w / 2, h, 0.08)), lid, 0); s.line(P([(-w / 2 + 0.1, h * 0.95), (w / 2 - 0.1, h * 0.95)]), 0.04, light(lid, 0.7), 0.8, taper=0.1); s.line(q, 0.055, closed=True, shake=0)
    for e in (-1, 1): s.shape(P(rect(e * w * 0.30 - 0.16, h * 0.70, e * w * 0.30 + 0.16, h * 0.90, 0.05)), dark(lid, 0.12), 0.04)


def tipped_bin(s, x, y, w, h, rim):
    """A clear bin that fell on its side: the open end is on the left and the crayons slide out of it over the floor."""
    left = x + w * 0.30; body = s.wob([(left, y + 0.03), (x + w - 0.22, y + 0.12), (x + w - 0.03, y + 0.34), (x + w - 0.05, y + h - 0.42), (x + w - 0.25, y + h - 0.22), (left, y + h - 0.04)], True, 0.8)
    s.fill(body, (0.80, 0.87, 0.88), 0.96); mouth = ell(left, y + h / 2, 0.26, h / 2 - 0.03); s.fill(mouth, (0.62, 0.70, 0.74))
    pile = [(left + 0.35 + s.r(0, w * 0.40), y + 0.20 + min(0.42, abs(s.rng.normal(0, 0.22))) * h, s.pick([s.r(-14, 14), s.r(166, 194)])) for _ in range(17)]
    for u, v, a in sorted(pile, key=lambda q: -q[1]): stick(s, u + (0.45 if a > 90 else -0.45), v, 0.92, 0.19, a, s.vary(s.pick(RAINBOW)), 0.035)
    s.fill(body, (0.93, 0.97, 0.98), 0.30); s.shade(body, (0.35, 0.45, 0.52), 0.3, 10, ramp=(0, y + h * 0.55, 0, y + h * 1.1))
    for v, e in ((0.80, 0.62), (0.72, 0.42)): s.line([(left + 0.42, y + h * v), (left + 0.42 + w * e * 0.8, y + h * (v - 0.03))], 0.05, (1, 1, 1), 0.8, taper=0.15)
    s.line(body, 0.055, closed=True, shake=0)
    for q, c in ((0.17, INK), (0.095, rim)): s.line(mouth, q, c, closed=True, shake=0.4)
    for u, v, a, c in ((left + 0.30, y + 0.62, 187, PURPLE), (left + 0.42, y + 0.42, 170, YELLOW), (left + 0.20, y + 0.30, 196, BLUE), (x + 0.02, y + 0.33, -6, GREEN), (left + 0.25, y + 0.13, 180, RED)): stick(s, u, v, 0.98, 0.20, a, c, 0.04)


def BinsBack():
    s = prop("BinsBack", 12, 3.2)
    craft_bin(s, 0.05, 0.0, 2.7, 1.62, TEAL); craft_bin(s, 0.25, 1.60, 2.3, 1.45, BLUE)
    craft_bin(s, 8.95, 0.0, 2.95, 1.75, ORANGE); craft_bin(s, 9.3, 1.73, 2.2, 1.35, PINK)
    tipped_bin(s, 2.75, 0.02, 2.75, 2.10, TEAL)
    # The backpack slumped between them.
    c = (0.40, 0.53, 0.74); x = 5.45; b = s.shape(curve([(x + 0.10, 0.10), (x, 0.9), (x + 0.12, 2.1), (x + 0.75, 2.92), (x + 1.75, 3.0), (x + 2.6, 2.8), (x + 3.15, 2.0), (x + 3.3, 0.9), (x + 3.2, 0.10), (x + 1.6, 0.04)], True), cloth(c), 0)
    s.shade(b, dark(c, 0.7), 0.45, 30, ramp=(x + 1.2, 1.8, x + 3.4, 0)); s.line(curve([(x + 1.25, 2.92), (x + 1.35, 3.12), (x + 1.95, 3.13), (x + 2.05, 2.92)]), 0.13); s.line(curve([(x + 1.25, 2.92), (x + 1.35, 3.12), (x + 1.95, 3.13), (x + 2.05, 2.92)]), 0.06, light(c, 0.2))
    s.line(curve([(x + 0.18, 1.75), (x + 0.7, 2.45), (x + 1.7, 2.6), (x + 2.6, 2.42), (x + 3.08, 1.75)]), 0.11, dark(c, 0.45)); s.line(curve([(x + 0.18, 1.75), (x + 0.7, 2.45), (x + 1.7, 2.6), (x + 2.6, 2.42), (x + 3.08, 1.75)]), 0.035, YELLOW, shake=0)
    p = s.shape(rect(x + 0.50, 0.22, x + 2.80, 1.55, 0.25), cloth(light(c, 0.16)), 0.055); s.line(rect(x + 0.58, 0.30, x + 2.72, 1.47, 0.2), 0.02, light(c, 0.7), 0.8, closed=True)
    s.line([(x + 0.6, 1.24), (x + 2.7, 1.24)], 0.09, dark(c, 0.45)); s.line([(x + 0.65, 1.24), (x + 2.65, 1.24)], 0.03, YELLOW); s.shape(rect(x + 2.32, 0.98, x + 2.46, 1.24, 0.04), YELLOW, 0.03)
    s.shape(star(x + 1.65, 0.74, 0.32), YELLOW, 0.045); s.line(b, 0.065, closed=True, shake=0)
    for x0, y0, a, k in ((3.0, 0.10, 6, RED), (4.1, 0.09, -2, GREEN), (5.9, 0.10, 176, PURPLE), (8.5, 0.10, 3, BLUE)): stick(s, x0, y0, 1.0, 0.18, a, k, 0.04)
    s.veil(HAZE, 0.13)
    return s


def BinsFront():
    s = prop("BinsFront", 12, 0.8)
    for x, w, c in ((0.05, 3.1, TEAL), (6.3, 2.9, ORANGE)):  # Lids leaning flat.
        q = s.shape(rect(x, 0.03, x + w, 0.50, 0.16), light(c, 0.05), 0); s.shade(q, dark(c, 0.7), 0.4, 8, ramp=(0, 0.4, 0, 0)); s.line(rect(x + 0.14, 0.13, x + w - 0.14, 0.40, 0.10), 0.03, dark(c, 0.3), 0.8, closed=True)
        s.line([(x + 0.2, 0.445), (x + w - 0.2, 0.445)], 0.045, light(c, 0.75), 0.8, taper=0.1); s.line(q, 0.06, closed=True, shake=0)
    c = (0.40, 0.53, 0.74)
    for pts in ([(3.0, 0.10), (3.5, 0.42), (4.2, 0.60), (4.9, 0.36), (5.6, 0.16), (6.5, 0.24)], [(9.0, 0.12), (9.6, 0.44), (10.4, 0.52), (11.1, 0.30), (11.9, 0.14)]):  # Backpack straps.
        s.line(curve(pts), 0.26); s.line(curve(pts), 0.16, dark(c, 0.05), shake=0); s.line(curve(pts), 0.022, light(c, 0.7), 0.9, shake=0.4)
    s.shape(rect(4.35, 0.32, 4.72, 0.64, 0.05), STEEL, 0.05)
    for x, a, k in ((3.4, 2, YELLOW), (6.1, 178, PINK), (9.3, 3, GREEN), (11.7, 177, RED)): stick(s, x, 0.13, 1.05, 0.20, a, k, 0.045)
    return s


CARD = (0.80, 0.62, 0.43)


def cardboard(s, p, c=CARD, lw=0.06, corr=None):
    q = s.shape(p, paper(c, 2.2), 0); s.shade(q, (0.52, 0.34, 0.22), 0.20, 88, full=0.4)
    if corr is not None: corr(q)
    s.line(q, lw, closed=True, shake=0); return q


def BossArch():
    s = prop("BossArch", 4.6, 5.0); edge = dark(CARD, 0.20)
    outer = [(0.14, 0.30), (0.14, 3.70), (1.16, 4.95), (3.44, 4.95), (4.46, 3.70), (4.46, 0.30), (3.72, 0.30), (3.72, 3.22), (3.16, 3.86), (1.44, 3.86), (0.88, 3.22), (0.88, 0.30)]
    q = cardboard(s, outer)
    # The cut edge of the board runs all the way round the doorway, with its wavy inside showing.
    way = lambda d: [(0.88 + d, 0.06), (0.88 + d, 3.22 - d * 0.4), (1.44 + d * 0.5, 3.86 - d), (3.16 - d * 0.5, 3.86 - d), (3.72 - d, 3.22 - d * 0.4), (3.72 - d, 0.06)]
    e = cardboard(s, way(0) + way(0.15)[::-1], edge, 0.045); a, b = (s.wob(way(d), False, 0, 0.05) for d in (0.045, 0.105)); n = min(len(a), len(b)); s.line([(a if j % 2 else b)[j] for j in range(0, n)], 0.022, light(CARD, 0.45), 0.95, shake=0.2, inside=e)
    s.shade([(0.88, 3.2), (3.7, 3.2), (3.7, 4.05), (0.88, 4.05)], (0.35, 0.2, 0.15), 0.3, 4, inside=q, ramp=(0, 4.1, 0, 3.6))
    for a, b in (((0.3, 0.8), (0.30, 3.3)), ((4.3, 0.9), (4.28, 3.2)), ((1.4, 4.8), (3.2, 4.82))): s.line([a, b], 0.02, (0.60, 0.44, 0.30), 0.7)
    for w, c, sh in ((0.19, (0.34, 0.20, 0.48), 0.5), (0.115, (0.58, 0.36, 0.76), 0.5)): s.rng = np.random.default_rng(5); s.write("BOSS", 2.30, 4.40, 0.62, c, w, 2, 0.30, shake=sh)
    for x, y, w, h, a in ((0.52, 3.66, 0.78, 0.26, 50), (4.08, 3.66, 0.78, 0.26, -50), (0.50, 1.75, 0.92, 0.27, 4), (4.10, 1.35, 0.92, 0.27, -5), (0.98, 4.42, 0.50, 0.22, -40), (3.62, 4.42, 0.50, 0.22, 40)):
        tape(s, x, y, w, h, a, 0.94)
    for x in (0.0, 3.52): cardboard(s, [(x + 0.035, 0.035), (x + 1.045, 0.035), (x + 0.84, 0.44), (x + 0.24, 0.44)], dark(CARD, 0.10))  # Feet, so it does not fall over.
    for x, y, r in ((0.5, 2.55, 0.17), (4.1, 2.45, 0.17)): s.shape(star(x, y, r), (0.62, 0.44, 0.78), 0.028, (0.36, 0.22, 0.50))
    return s


def BookStand():
    s = prop("BookStand", 3.0, 1.4); book(s, 0, 0, 3.0, 0.36, 0.1, (0.34, 0.60, 0.58), "pages"); book(s, 0.12, 0.35, 2.72, 0.33, 0.1, (0.86, 0.60, 0.34), "spine")
    book(s, 0.22, 0.67, 2.5, 0.31, 0.42, (0.60, 0.44, 0.36), "pages", lid=(0.84, 0.66, 0.50))
    return s


def blades(s, x, y, r, squash, alpha, turn0=20, blur=False):
    for j in range(4):
        p = curve([(0.10, -0.04), (0.55, -0.34), (0.98, -0.16), (0.94, 0.22), (0.5, 0.20), (0.10, 0.07)], True); q = place(p, 0, 0, turn0 + 90 * j, r) * (squash, 1) + (x, y)
        if blur: s.fill(q, (0.78, 0.90, 0.93), alpha)
        else: s.shape(q, (0.60, 0.80, 0.82), 0.035)


def DeskFan():
    s = prop("DeskFan", 1.9, 2.3); c = (0.50, 0.74, 0.72); x, y, rx, ry = 0.80, 1.42, 0.66, 0.84
    s.shape(curve([(0.55, 0.04), (0.50, 0.17), (0.80, 0.27), (1.30, 0.27), (1.62, 0.17), (1.58, 0.04), (1.05, 0.035)], True), c); s.line([(0.66, 0.165), (1.4, 0.165)], 0.03, light(c, 0.7), 0.8, taper=0.1)
    s.shape(ell(1.30, 0.11, 0.055, 0.045), RED, 0.025); s.shape(ell(1.13, 0.11, 0.055, 0.045), CREAM, 0.025)
    s.shape([(0.96, 0.24), (0.98, 0.95), (1.20, 0.95), (1.18, 0.24)], dark(c, 0.12)); s.shape(curve([(1.05, 1.05), (1.45, 1.03), (1.80, 1.20), (1.86, 1.42), (1.78, 1.66), (1.45, 1.80), (1.05, 1.78)], True), c)
    for u in (1.56, 1.65, 1.74): s.line([(u, 1.28), (u, 1.56)], 0.03, dark(c, 0.45), 0.8)
    s.shape(ell(x + 0.10, y, rx, ry), dark(c, 0.15)); s.fill(ell(x, y, rx, ry), (0.88, 0.94, 0.93)); s.shade(ell(x, y, rx, ry), (0.25, 0.4, 0.45), 0.35, 40, ramp=(x - 0.2, y + 0.5, x + 0.5, y - 0.8))
    blades(s, x, y, 0.74, rx / ry, 1)
    for a in np.arange(0, 360, 20): s.line([(x + math.cos(math.radians(a)) * rx * 0.2, y + math.sin(math.radians(a)) * ry * 0.2), (x + math.cos(math.radians(a)) * rx, y + math.sin(math.radians(a)) * ry)], 0.020, (0.38, 0.44, 0.47), 0.85, shake=0.3)
    s.line(ell(x, y, rx * 0.62, ry * 0.62), 0.022, (0.38, 0.44, 0.47), 0.85, closed=True); s.line(ell(x, y, rx, ry), 0.11, closed=True, shake=0.6); s.line(ell(x, y, rx, ry), 0.045, light(c, 0.2), closed=True, shake=0)
    s.shape(ell(x, y, rx * 0.22, ry * 0.21), YELLOW, 0.045); s.fill(ell(x - 0.04, y + 0.06, 0.035, 0.04), light(YELLOW, 0.85))
    return s


def DeskFanBlades():
    """A see-through whirl to turn on top of the fan. Square it off by 0.786 sideways to match the cage."""
    s = prop("DeskFanBlades", 1.6, 1.6)
    for j in range(6): blades(s, 0.8, 0.8, 0.70, 1, 0.16, 20 + j * 7, True)
    for r in (0.34, 0.50, 0.66):
        for a in range(0, 360, 90): s.line(ell(0.8, 0.8, r, r, a + r * 90, a + r * 90 + 48, 16), 0.03, (1, 1, 1), 0.7, taper=0.3)
    return s


# ---- flat things seen from above ----------------------------------------------------------------------------------------

def puddle(name, c, edge, shine, drops):
    s = Sheet(name, 2.0, 1.0, 256); s.lw = 0.030; a = np.linspace(0, 2 * math.pi, 26, endpoint=False)
    r = 1 + 0.10 * np.sin(3 * a + s.r(0, 6)) + 0.075 * np.sin(5 * a + s.r(0, 6)) + 0.05 * np.sin(7 * a + s.r(0, 6)); r *= 0.86 / r.max()
    p = lambda k, dx=0, dy=0: curve(np.stack([1.0 + dx + np.cos(a) * r * 0.98 * k, 0.5 + dy + np.sin(a) * r * 0.50 * k], 1), True)
    for x, y, q in drops: s.shape(ell(x, y, q, q * 0.62), c, 0.022, edge); s.fill(ell(x - q * 0.25, y + q * 0.2, q * 0.35, q * 0.15), shine)
    b = s.shape(p(1), crayon(c, 15, 0.35), 0, shake=0.4); s.shade(b, edge, 0.55, 15, ramp=(0, 0.42, 0, 0.0)); s.fill(p(0.86, -0.01, 0.025), crayon(light(c, 0.12), 15, 0.35), 0.85)
    for q, w in (([(0.36, 0.60), (0.48, 0.71), (0.68, 0.78), (0.92, 0.80)], 0.050), ([(1.02, 0.80), (1.10, 0.79)], 0.045), ([(1.35, 0.24), (1.55, 0.31), (1.64, 0.40)], 0.028)): s.line(curve(q), w, shine, 0.95, taper=0.25, inside=p(0.93))
    s.fill(curve([(0.62, 0.50), (0.82, 0.57), (1.12, 0.55), (0.90, 0.47)], True), shine, 0.40); s.line(b, s.lw, edge, closed=True, shake=0)
    return s


def GluePuddle(): return puddle("GluePuddle", (0.955, 0.97, 0.985), (0.42, 0.49, 0.62), (1, 1, 1), ((0.12, 0.18, 0.065), (1.88, 0.80, 0.075), (1.80, 0.12, 0.05)))
def PaintBlue(): return puddle("PaintBlue", (0.33, 0.62, 0.87), (0.16, 0.34, 0.60), (0.90, 0.97, 1.0), ((0.12, 0.80, 0.075), (1.88, 0.20, 0.07), (0.22, 0.12, 0.045)))
def PaintPink(): return puddle("PaintPink", (0.94, 0.45, 0.56), (0.66, 0.20, 0.36), (1.0, 0.92, 0.95), ((0.11, 0.22, 0.07), (1.89, 0.76, 0.065), (1.76, 0.90, 0.045)))


def LandingRing():
    s = Sheet("LandingRing", 2, 2, 256); c = (0.90, 0.24, 0.22)
    for j in range(12): s.line(ell(1, 1, 0.86, 0.86, j * 30 + 4, j * 30 + 22, 14), 0.10, c, shake=0.6)
    for j in range(4): a = math.radians(45 + 90 * j); s.line([(1 + 0.70 * math.cos(a), 1 + 0.70 * math.sin(a)), (1 + 0.50 * math.cos(a), 1 + 0.50 * math.sin(a))], 0.075, c, 0.9)
    return s


def InkRing():
    s = Sheet("InkRing", 2, 2, 512); a = np.linspace(0, 2 * math.pi, 720, endpoint=False); ink, deep, lite = (0.55, 0.32, 0.80), (0.27, 0.13, 0.42), (0.84, 0.70, 0.97)
    wave = lambda: sum(k * np.sin(n * a + s.r(0, 6.3)) for n, k in ((9, 0.35), (17, 0.35), (29, 0.3), (43, 0.18)))
    out = 0.920 + 0.012 * wave(); inn = 0.838 + 0.010 * wave()
    for _ in range(26):  # Splashes thrown outwards: round tongues, some fat and some thin.
        d = (a - s.r(0, 2 * math.pi) + math.pi) % (2 * math.pi) - math.pi; out += s.r(0.012, 0.050) * np.exp(-(d / s.r(0.018, 0.050)) ** 2)
    out = np.minimum(out, 0.975); gy, gx = np.mgrid[0:s.H, 0:s.W]; X, Y = gx / 512 - 1, 1 - gy / 512; rad = np.hypot(X, Y); ang = np.arctan2(Y, X) % (2 * math.pi)
    lo, hi = np.interp(ang, a, inn, period=2 * math.pi), np.interp(ang, a, out, period=2 * math.pi); n = grain(0, 1.6, 1.6, 11)[gy % N, gx % N] * 0.004
    m = np.clip(np.minimum(rad - lo, hi - rad) * 300 + n * 200 + 0.5, 0, 1).astype(np.float32); t = np.clip((rad - lo) / (hi - lo), 0, 1); streak = grain(20, 20, 4, 1)[(ang * 60).astype(int) % N, (rad * 900).astype(int) % N]
    c = np.float32(deep) + (np.float32(ink) - np.float32(deep)) * np.clip(1.35 - np.abs(t - 0.5) * 2.4 + 0.10 * streak, 0, 1)[..., None]; s.rgb[:] = c; s.a[:] = m
    for j in range(26):
        q = s.r(0, 360); s.line(ell(1, 1, 0.895, 0.895, q, q + s.r(5, 14), 30) if j % 2 else ell(1, 1, 0.872, 0.872, q, q + s.r(4, 10), 30), 0.013, lite, 0.9, taper=0.3, shake=0.2)
    for j in range(30):
        q = s.r(0, 2 * math.pi); d = s.r(0.965, 0.985); z = s.r(0.006, 0.014); s.fill(ell(1 + d * math.cos(q), 1 + d * math.sin(q), z, z, n=16), ink)
        d = s.r(0.77, 0.81); s.fill(ell(1 + d * math.cos(q + 1), 1 + d * math.sin(q + 1), z * 0.8, z * 0.8, n=16), ink)
    return s


# ---- things that move ---------------------------------------------------------------------------------------------------

def SpringPad():
    s = prop("SpringPad", 1.5, 0.95, 300); s.lw = 0.052; c = (0.91, 0.47, 0.58); base = (0.80, 0.34, 0.47)
    s.shape(ell(0.75, 0.125, 0.50, 0.100), base, 0.044); s.fill(ell(0.75, 0.150, 0.40, 0.062), light(base, 0.35))
    for j in range(4): s.line([(0.52, 0.19 + j * 0.10), (0.98, 0.255 + j * 0.10)], 0.055, (0.45, 0.45, 0.50), shake=0.3)  # The far half of each coil.
    for j in range(4):
        y = 0.18 + j * 0.095; q = curve([(0.98, y + 0.035), (0.86, y - 0.025), (0.64, y - 0.030), (0.52, y + 0.022)]); s.line(q, 0.098, shake=0.2); s.line(q, 0.052, STEEL, shake=0); s.line(q + (0, 0.010), 0.016, (1, 1, 1), 0.9, shake=0, taper=0.2)
    t = s.shape(rect(0.032, 0.62, 1.468, 0.92, 0.13), light(c, 0.36), 0); s.shade(t, c, 0.4, 20, ramp=(0.3, 0.7, 1.5, 0.95)); s.line(t, s.lw, closed=True, shake=0)
    b = s.shape(rect(0.032, 0.50, 1.468, 0.70, 0.09), c, 0); s.shade(b, dark(c, 0.7), 0.4, 10, ramp=(0, 0.7, 0, 0.48)); s.line([(0.16, 0.665), (1.34, 0.665)], 0.03, light(c, 0.8), 0.9, taper=0.1); s.line(b, s.lw, closed=True, shake=0)
    for x in (0.45, 0.75, 1.05): s.line([(x - 0.10, 0.765), (x, 0.855)], 0.042, (0.99, 0.96, 0.92), shake=0.2); s.line([(x, 0.855), (x + 0.10, 0.765)], 0.042, (0.99, 0.96, 0.92), shake=0.2)  # Bounce here.
    return s


def Chalk():
    s = prop("Chalk", 0.55, 0.24, 300); b = s.shape(rect(0.028, 0.03, 0.522, 0.21, 0.055), (0.97, 0.97, 0.95), 0); s.shade(b, (0.50, 0.54, 0.64), 0.45, 5, ramp=(0, 0.14, 0, 0.02))
    s.line(ell(0.455, 0.12, 0.045, 0.075), 0.018, (0.62, 0.64, 0.70), closed=True); s.line([(0.08, 0.168), (0.38, 0.168)], 0.026, (1, 1, 1), taper=0.2); s.line(b, 0.048, closed=True, shake=0)
    return s


def PaperPlane():
    s = prop("PaperPlane", 1.1, 0.55, 300); s.lw = 0.032; nose, tail = (0.028, 0.215), (0.90, 0.315)
    s.shape([nose, (0.82, 0.175), (0.70, 0.030)], paper((0.70, 0.76, 0.87)), shake=0.3)              # The keel you hold it by.
    far = s.shape([nose, (0.80, 0.520), tail], paper((0.88, 0.91, 0.96)), shake=0.3)                 # Far wing.
    near = s.shape([nose, tail, (1.072, 0.120)], paper((0.99, 0.99, 0.98)), shake=0.3)               # Near wing.
    s.shade(far, (0.50, 0.58, 0.74), 0.35, 20, ramp=(0.5, 0.48, 0.8, 0.28)); s.shade(near, (0.55, 0.62, 0.75), 0.25, 10, ramp=(0.4, 0.3, 1.0, 0.1))
    for a, b in (((0.40, 0.335), (0.80, 0.455)), ((0.46, 0.225), (0.97, 0.215))): s.line([a, b], 0.011, (0.50, 0.66, 0.84), 0.8, shake=0.3)  # It was a page of homework.
    return s


ALL = (Eraser, Pencil, CrayonBox, CrayonBoxBroken, RulerRamp, Lunchbox, ToyBlock, PlantPot, BookBridge, Paperclip, PaperclipLong, Palette, SketchbookTerrace, Dictionary,
       BinsBack, BinsFront, BossArch, BookStand, DeskFan, DeskFanBlades, GluePuddle, PaintBlue, PaintPink, LandingRing, InkRing, SpringPad, Chalk, PaperPlane, Marker)
