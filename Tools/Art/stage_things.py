"""Small objects shared by the props and the walls: crayons, jars, books, lunchboxes, brushes, tape and so on."""
import numpy as np
from stage_crayon import *

RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK, BROWN = ((0.86, 0.36, 0.34), (0.94, 0.60, 0.32), (0.96, 0.80, 0.38), (0.50, 0.72, 0.42),
    (0.36, 0.68, 0.66), (0.40, 0.60, 0.82), (0.62, 0.48, 0.76), (0.93, 0.58, 0.66), (0.62, 0.44, 0.32))
RAINBOW = (RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PINK, TEAL)
CREAM = (0.97, 0.93, 0.83)
PAGES = (0.95, 0.89, 0.76)
TIMBER = (0.86, 0.66, 0.42)


def stick(s, x, y, long, thick, angle, color, lw=None):
    """A wax crayon with its paper sleeve. x, y is the middle of the blunt end, angle is where the tip points."""
    lw = lw or s.lw * 0.7; r = thick / 2; body = long * 0.80; P = lambda p: place(p, x, y, angle)
    tip = P([(body, -r * 0.72), (body + long * 0.04, -r * 0.66), (long, -r * 0.24), (long, r * 0.24), (body + long * 0.04, r * 0.66), (body, r * 0.72)])
    s.shape(tip, dark(color, 0.06), lw)
    b = s.shape(P(rect(0, -r, body, r, r * 0.35)), color, 0)
    s.shade(P([(0, -r), (body, -r), (body, -r * 0.2), (0, -r * 0.2)]), dark(color, 0.6), 0.28, angle, inside=b)
    for u in (0.10, 0.17, 0.80, 0.87):
        s.line(P([(body * u, -r), (body * u, r)]), max(0.012, long * 0.022), dark(color, 0.5), 0.8, inside=b)
    if thick > 0.12: s.line(P(ell(body * 0.48, 0, body * 0.17, r * 0.42)), 0.012, dark(color, 0.45), 0.7, closed=True)
    s.line(P([(body * 0.06, r * 0.55), (body * 0.9, r * 0.55)]), r * 0.26, light(color, 0.75), 0.75, taper=0.2)
    s.line(b, lw, closed=True, shake=0)


def jar(s, x, y, w, h, color, lw=None, lid=(0.86, 0.85, 0.82), label=True):
    """A jar of poster paint seen from the front."""
    lw = lw or s.lw; b = s.shape(rect(x, y, x + w, y + h * 0.80, w * 0.16), color, 0)
    s.shade([(x + w * 0.70, y), (x + w, y), (x + w, y + h), (x + w * 0.70, y + h)], dark(color, 0.6), 0.30, 80, inside=b)
    s.fill(rect(x + w * 0.09, y + h * 0.12, x + w * 0.17, y + h * 0.70, 0.03), light(color, 0.8), 0.8)
    if label:
        s.shape(rect(x + w * 0.02, y + h * 0.20, x + w * 0.98, y + h * 0.54, 0.02), CREAM, lw * 0.45)
        s.fill(ell(x + w * 0.5, y + h * 0.37, w * 0.17, h * 0.10), color)
    s.line(b, lw, closed=True, shake=0)
    c = s.shape(rect(x - w * 0.02, y + h * 0.76, x + w * 1.02, y + h, w * 0.08), lid, lw)
    for u in np.arange(0.14, 0.95, 0.12): s.line([(x + w * u, y + h * 0.79), (x + w * u, y + h * 0.95)], lw * 0.35, dark(lid, 0.4), 0.7, inside=c)


def brush(s, x, y, long, angle, handle, hair, lw=None):
    """A paint brush; x, y is the end of the handle and the hairs point along the angle."""
    lw = lw or s.lw * 0.6; r = long * 0.028; P = lambda p: place(p, x, y, angle)
    s.shape(P([(0, -r * 0.6), (long * 0.66, -r * 1.3), (long * 0.66, r * 1.3), (0, r * 0.6)]), handle, lw)
    s.shape(P(curve([(long * 0.78, -r * 1.6), (long * 0.9, -r * 2.3), (long, 0), (long * 0.9, r * 2.3), (long * 0.78, r * 1.6)])), hair, lw)
    s.shape(P([(long * 0.63, -r * 1.5), (long * 0.80, -r * 1.7), (long * 0.80, r * 1.7), (long * 0.63, r * 1.5)]), (0.80, 0.80, 0.80), lw)


def tape(s, x, y, w, h, angle, alpha=0.88):
    """A torn piece of masking tape."""
    zig = lambda x0, n: [(x0 + (0.03 if i % 2 else -0.03) * min(1, h * 5), -h / 2 + h * i / n) for i in range(n + 1)]
    p = place(zig(w / 2, 5) + zig(-w / 2, 5)[::-1], x, y, angle)
    s.fill(p, paper((0.95, 0.87, 0.66)), alpha); s.shade(p, (0.75, 0.6, 0.35), 0.18, angle + 80); s.line(p, max(0.014, s.lw * 0.35), dark((0.80, 0.68, 0.45), 0.25), 0.8, closed=True)


def book(s, x, y, w, h, top, color, side="spine", title=None, band=(0.93, 0.76, 0.42), lw=None, lid=None):
    """A hardcover lying flat, seen from the front and a little above: spine or pages at the front, cover on top."""
    lw = lw or s.lw; i = lw * 0.62
    if top > 0:
        t = s.shape(rect(x + i, y + h - i * 0.2, x + w - i, y + h + top - i, 0.05), cloth(lid or light(color, 0.24)), 0)
        s.shade(t, dark(color, 0.5), 0.16, 20, ramp=(x, y + h + top * 0.3, x, y + h + top))
        s.line(t, lw, closed=True, shake=0)
    if side == "spine":
        b = s.shape(rect(x + i, y + i, x + w - i, y + h, min(0.10, h * 0.3)), cloth(color), 0)
        s.shade(b, dark(color, 0.75), 0.42, 8, ramp=(x, y + h * 0.75, x, y))
        s.line([(x + w * 0.03, y + h * 0.86), (x + w * 0.97, y + h * 0.86)], h * 0.09, light(color, 0.6), 0.6, taper=0.1, inside=b)
        for u in (0.07, 0.11, 0.89, 0.93): s.line([(x + w * u, y), (x + w * u, y + h)], min(0.045, h * 0.14), band, 0.95, inside=b)
        if title: s.write(title, x + w * 0.5, y + h * 0.5, h * 0.46, light(band, 0.25), h * 0.085)
        s.line(b, lw, closed=True, shake=0)
    else:
        e = min(0.075, h * 0.22)
        p = s.shape(rect(x + i + 0.05, y + e * 0.6, x + w - i - 0.05, y + h - e * 0.5, 0.03), paper(PAGES), 0)
        n = max(2, int(h / 0.055))
        for j in range(1, n):
            v = y + e + (h - 2 * e) * j / n; a = s.r(0, 0.25) * w
            s.line([(x + 0.08 + a * 0.4, v), (x + w - 0.08 - s.r(0, 0.2) * w, v)], 0.012, (0.66, 0.55, 0.42), s.r(0.35, 0.7), inside=p)
        s.shade(p, (0.45, 0.32, 0.25), 0.35, 5, ramp=(x, y + h * 0.35, x, y + h))
        for v in (y + i, y + h - e):
            c = s.shape(rect(x + i, v, x + w - i, v + e, 0.03), cloth(color), lw * 0.8)
        s.line([(x + i, y + i), (x + i, y + h)], lw, shake=0.5); s.line([(x + w - i, y + i), (x + w - i, y + h)], lw, shake=0.5)


def lunchbox(s, x, y, w, h, top, color, trim, sticker=None, tin=False, lw=None):
    """A closed lunchbox with a flat lid. The clasp, the handle and a sticker are on the front."""
    lw = lw or s.lw; i = lw * 0.62
    if top > 0:
        t = s.shape(rect(x + i, y + h - 0.02, x + w - i, y + h + top - i, 0.12), light(color, 0.36), 0)
        s.line(rect(x + w * 0.05, y + h + top * 0.14, x + w * 0.95, y + h + top * 0.86, 0.10), lw * 0.5, dark(light(color, 0.2), 0.18), 0.8, closed=True)
        s.shade(rect(x + w * 0.05, y + h + top * 0.14, x + w * 0.95, y + h + top * 0.86, 0.10), light(color, 0.9), 0.35, 30)
        s.line(t, lw, closed=True, shake=0)
    b = s.shape(rect(x + i, y + i, x + w - i, y + h, 0.10), color, 0); seam = y + h * 0.70
    s.fill([(x, seam), (x + w, seam), (x + w, y + h + 0.02), (x, y + h + 0.02)], light(color, 0.16), inside=b)
    s.shade(b, dark(color, 0.75), 0.42, 12, ramp=(x, y + h * 0.62, x, y))
    s.line([(x + 0.1, y + h * 0.93), (x + w - 0.1, y + h * 0.93)], 0.045, light(color, 0.75), 0.75, taper=0.1)
    if tin:
        for u in np.linspace(0.06, 0.94, 7):
            for v in (0.10, 0.60): s.fill(ell(x + w * u, y + h * v, 0.026, 0.026), dark(color, 0.35))
    s.line([(x + i, seam), (x + w - i, seam)], lw * 0.8)
    cx = x + w * 0.5
    if not tin:
        s.line(curve([(cx - w * 0.17, seam - 0.12), (cx - w * 0.15, seam - 0.34), (cx, seam - 0.40), (cx + w * 0.15, seam - 0.34), (cx + w * 0.17, seam - 0.12)]), 0.15, shake=0.3)
        s.line(curve([(cx - w * 0.17, seam - 0.12), (cx - w * 0.15, seam - 0.34), (cx, seam - 0.40), (cx + w * 0.15, seam - 0.34), (cx + w * 0.17, seam - 0.12)]), 0.075, trim, shake=0.3)
    s.shape(rect(cx - 0.17, seam - 0.13, cx + 0.17, seam + 0.13, 0.06), trim, lw * 0.8); s.line([(cx - 0.09, seam + 0.05), (cx + 0.09, seam + 0.05)], 0.03, light(trim, 0.7), 0.8)
    if sticker: sticker(x + w * 0.20, y + h * 0.36, min(h * 0.24, w * 0.11)); 
    s.line(b, lw, closed=True, shake=0)


def sticker_star(s, color=YELLOW):
    return lambda x, y, r: s.shape(star(x, y, r * 1.15, 0.5), color, s.lw * 0.55)


def sticker_heart(s, color=RED):
    return lambda x, y, r: s.shape(place(curve([(0, -1), (0.95, 0.1), (0.75, 0.8), (0.25, 0.75), (0, 0.4), (-0.25, 0.75), (-0.75, 0.8), (-0.95, 0.1)], True), x, y, 6, r), color, s.lw * 0.55)


def sticker_rainbow(s, *_):
    def go(x, y, r):
        for i, c in enumerate((RED, ORANGE, YELLOW, GREEN, BLUE)): s.line(ell(x, y - r * 0.5, r * (1.25 - i * 0.2), r * (1.25 - i * 0.2), 0, 180, 20), r * 0.23, c, shake=0.3)
        for e in (-1, 1): s.shape(lobes([(x + e * r - r * 0.2, y - r * 0.5, r * 0.32), (x + e * r + r * 0.2, y - r * 0.5, r * 0.32), (x + e * r, y - r * 0.3, r * 0.34)]), (1, 1, 1), s.lw * 0.45)
    return go


def sticker_flower(s, color=PINK):
    def go(x, y, r):
        for a in range(0, 360, 60): s.shape(place(ell(r * 0.62, 0, r * 0.42, r * 0.33), x, y, a), color, s.lw * 0.45)
        s.shape(ell(x, y, r * 0.36, r * 0.36), YELLOW, s.lw * 0.45)
    return go


def cloud(s, x, y, size, fill, line, lw, hatching=0.0):
    c = [(-1.0, 0, 0.42), (-0.55, 0.32, 0.46), (0.05, 0.5, 0.60), (0.62, 0.28, 0.46), (1.05, 0.02, 0.40), (0.5, -0.14, 0.42), (0, -0.16, 0.46), (-0.5, -0.14, 0.42)]
    p = place(lobes([(a + s.r(-0.06, 0.06), b + s.r(-0.05, 0.05), r * s.r(0.92, 1.08)) for a, b, r in c]), x, y, 0, size)
    if fill is not None: s.fill(p, fill)
    if hatching:
        s.shade(p, line, 0.5 * hatching, 38, ramp=(x, y + size * 0.75, x, y - size * 0.35)); s.hatch(p, line, 40, size * 0.10, size * 0.022, 0.55 * hatching)
    s.line(p, lw, line, 0.9, closed=True, shake=0.6); s.line(p, lw * 0.5, line, 0.5, closed=True, shake=1.6)
    return p


def pushpin(s, x, y, color, r=0.13):
    s.shade(ell(x + r * 0.6, y - r * 0.9, r * 1.2, r * 0.9), alpha=0.35); s.shape(ell(x, y, r, r), color, r * 0.28, dark(color, 0.55)); s.fill(ell(x - r * 0.25, y + r * 0.3, r * 0.3, r * 0.25), light(color, 0.85))
