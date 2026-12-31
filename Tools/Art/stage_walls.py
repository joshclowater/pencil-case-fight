"""The five walls behind the belt: 18 by 9 units each, and they repeat sideways. Paler and softer than any character.

The game hangs a wall from the lowest floor of its zone and the camera sees about 4.5 units of it, the top 1.2 of those behind
the players' cards. So what matters sits between 0.3 and 3.4 where the floor is level (cubby, art table, throne), and between
2 and 6 where the floor is higher than that lowest spot (desk, sill). A second, quieter row above keeps taller views busy.
"""
import math
import numpy as np
from stage_crayon import *
from stage_things import *
from stage_props import craft_bin

PENCIL = (0.52, 0.50, 0.52)


def wall(name, back):
    s = Sheet(name, 18, 9, 2048 / 18, back, "x"); s.edge = SOFT; s.lw = 0.05; s.shake = 1.4
    return s


def ruled(s, x0, x1, y0, y1, gap=0.62, color=(0.62, 0.74, 0.86), margin=None, inside=None):
    for y in np.arange(y1, y0, -gap): s.line([(x0, y), (x1, y)], 0.026, color, 0.75, shake=0.8, inside=inside)
    if margin: s.line([(margin, y0), (margin, y1 + gap)], 0.028, (0.90, 0.55, 0.58), 0.7, shake=0.8, inside=inside)


def coil(s, x, y0, y1, w=0.62, gap=0.42, metal=(0.62, 0.62, 0.66)):
    """The wire of a spiral notebook running up the picture, with the holes it goes through."""
    for y in np.arange(y0, y1, gap):
        for e in (-1, 1): s.fill(ell(x + e * w * 0.52, y, 0.075, 0.085), (0.42, 0.37, 0.38))
        q = curve([(x - w * 0.5, y), (x - w * 0.3, y + 0.13), (x + w * 0.3, y + 0.13), (x + w * 0.5, y)]); s.line(q, 0.13, (0.38, 0.36, 0.40), shake=0.3); s.line(q, 0.070, metal, shake=0); s.line(q + (0, 0.015), 0.022, (0.95, 0.95, 0.97), 0.9, shake=0, taper=0.2)


def BackDesk():
    s = wall("BackDesk", crayon((0.95, 0.89, 0.77), 40, 0.5)); s.shade([(-1, 6.0), (19, 6.0), (19, 9.2), (-1, 9.2)], (0.70, 0.52, 0.38), 0.22, 40, ramp=(0, 6.2, 0, 9.2))
    cover = s.shape(rect(0.35, -0.5, 17.65, 8.35, 0.25), cloth((0.44, 0.67, 0.66)), 0.07); page = (0.985, 0.965, 0.905)
    for x0, x1, m, lean in ((0.62, 8.78, 1.75, 1), (9.22, 17.38, None, -1)):
        for d in (0.10, 0.05): s.shape(rect(x0 - d * (lean > 0), -0.3 - d, x1 + d * (lean < 0), 8.12 - d, 0.16), paper(dark(page, 0.07)), 0.025, (0.70, 0.62, 0.54))
        p = s.shape(rect(x0, -0.3, x1, 8.15, 0.16), crayon(page, 30, 0.25), 0.045); ruled(s, x0, x1, 0.2, 7.35, margin=m, inside=p)
        fold = 8.78 if lean > 0 else 9.22; s.shade(p, (0.55, 0.42, 0.40), 0.32, 86, ramp=(fold - lean * 1.5, 0, fold, 0)); s.shade(p, (0.75, 0.62, 0.45), 0.18, 30, ramp=(0, 3.4, 0, 0))
    coil(s, 9.0, 0.3, 8.0)
    # Daydreams in pencil: hills, clouds, a rocket, a cat, a kite.
    for x0, x1, tops in ((2.0, 8.6, (2.5, 3.4, 2.8, 3.2, 2.55, 2.9)), (9.6, 17.2, (2.75, 2.55, 3.05, 2.65, 3.5, 2.7))):
        q = curve([(x0 + (x1 - x0) * j / 5, v) for j, v in enumerate(tops)]); s.line(q, 0.035, PENCIL, 0.65, taper=0.05); s.hatch(np.vstack([q, [(x1, 0.9), (x0, 0.9)]]), PENCIL, 55, 0.20, 0.018, 0.30)
    for x, y, z in ((3.55, 4.50, 0.60), (15.2, 5.35, 0.62), (11.2, 4.35, 0.45), (5.2, 6.75, 0.62), (12.3, 6.9, 0.55)): cloud(s, x, y, z, None, PENCIL, 0.035, 0.5)
    for x, y, r in ((5.2, 4.75, 0.20), (13.3, 4.95, 0.22), (16.85, 4.2, 0.18), (2.5, 3.45, 0.16), (10.0, 5.35, 0.16), (7.7, 7.1, 0.2), (16.3, 7.0, 0.22), (2.7, 6.3, 0.18)): s.fill(star(x, y, r), (0.98, 0.88, 0.58), 0.55); s.line(star(x, y, r), 0.028, PENCIL, 0.7, closed=True)
    r = lambda p: place(p, 6.75, 4.25, -28)  # Rocket.
    s.fill(r(curve([(-0.32, -0.7), (-0.36, 0.2), (0, 1.0), (0.36, 0.2), (0.32, -0.7)])), (0.93, 0.70, 0.66), 0.5); s.line(r(curve([(-0.32, -0.7), (-0.36, 0.2), (0, 1.0), (0.36, 0.2), (0.32, -0.7)])), 0.035, PENCIL, 0.8, closed=True)
    for q in ([(-0.34, -0.2), (-0.65, -0.85), (-0.30, -0.7)], [(0.34, -0.2), (0.65, -0.85), (0.30, -0.7)], [(-0.2, -0.75), (-0.1, -1.25), (0, -0.95), (0.1, -1.3), (0.2, -0.75)]): s.line(r(q), 0.03, PENCIL, 0.75)
    s.line(r(ell(0, 0.18, 0.14, 0.14)), 0.03, PENCIL, 0.8, closed=True); s.line(curve([(5.85, 2.85), (5.55, 3.15), (5.95, 3.25), (6.05, 3.0)]), 0.022, PENCIL, 0.5)
    c = lambda p: place(p, 13.4, 3.55, 4)  # A cat who may come back later.
    s.line(c(curve([(-0.5, 0.1), (-0.45, -0.35), (0, -0.55), (0.45, -0.35), (0.5, 0.1), (0.48, 0.65), (0.22, 0.38), (-0.22, 0.38), (-0.48, 0.65)], True)), 0.035, PENCIL, 0.75, closed=True)
    for e in (-1, 1): s.fill(c(ell(e * 0.18, 0.05, 0.045, 0.07)), PENCIL, 0.8); s.line(c([(e * 0.25, -0.18), (e * 0.7, -0.10)]), 0.02, PENCIL, 0.6); s.line(c([(e * 0.25, -0.26), (e * 0.68, -0.32)]), 0.02, PENCIL, 0.6)
    s.line(c(curve([(-0.15, -0.26), (-0.06, -0.33), (0, -0.24), (0.06, -0.33), (0.15, -0.26)])), 0.025, PENCIL, 0.8)
    k = lambda p: place(p, 15.95, 3.65, 18); s.fill(k([(0, 0.6), (0.38, 0), (0, -0.6), (-0.38, 0)]), (0.66, 0.80, 0.90), 0.5); s.line(k([(0, 0.6), (0.38, 0), (0, -0.6), (-0.38, 0)]), 0.03, PENCIL, 0.75, closed=True); s.line(k([(0, 0.6), (0, -0.6)]), 0.02, PENCIL, 0.6); s.line(k(curve([(0, -0.6), (0.15, -0.9), (-0.15, -1.2), (0.05, -1.5)])), 0.024, PENCIL, 0.7)
    s.veil((0.97, 0.94, 0.87), 0.16); return s


def BackCubby():
    s = wall("BackCubby", wood((0.78, 0.65, 0.53), rings=3, bold=0.6)); board, deep = (0.86, 0.70, 0.52), (0.44, 0.31, 0.30)
    rows = ((0.15, 2.35), (2.70, 4.85), (5.20, 7.35))
    for x in (0, 6, 12):
        for y0, y1 in rows: s.shade([(x, y0), (x + 6, y0), (x + 6, y1), (x, y1)], deep, 0.45, 30, ramp=(0, y0 - 1.0, 0, y1))
    lb = lambda x, y, w, h, c, t, tin=False: lunchbox(s, x, y, w, h, 0.22, c, t, None, tin, 0.05)
    y = 5.20
    craft_bin(s, 0.45, y, 2.5, 1.75, TEAL); craft_bin(s, 3.15, y, 2.45, 1.55, PINK)
    for j, (c, h) in enumerate(((YELLOW, 1.25), (GREEN, 1.25), (RED, 1.05), (BLUE, 1.25), (PURPLE, 1.05))): jar(s, 6.55 + j * 1.02, y, 0.86, h, c, 0.045)
    lb(12.4, y, 2.4, 1.35, BLUE, PINK); lb(15.0, y, 2.5, 1.0, ORANGE, YELLOW); lb(15.2, y + 1.0, 2.1, 0.75, GREEN, YELLOW)
    y = 2.70
    for j, (c, h) in enumerate(((ORANGE, 1.1), (PINK, 1.3), (TEAL, 1.1))): jar(s, 0.55 + j * 1.0, y, 0.85, h, c, 0.045)
    for j, (c, h, w) in enumerate(((BLUE, 1.7, 0.34), (RED, 1.55, 0.42), (YELLOW, 1.75, 0.3), (GREEN, 1.6, 0.4), (PURPLE, 1.45, 0.34))):  # Books on end.
        x = 3.75 + sum(q[2] for q in ((0, 0, 0.34), (0, 0, 0.42), (0, 0, 0.3), (0, 0, 0.4))[:j]) + 0.02 * j; b = s.shape(rect(x, y, x + w, y + h, 0.05), cloth(c), 0.045)
        for v in (0.18, 0.80): s.line([(x, y + h * v), (x + w, y + h * v)], 0.045, light(YELLOW, 0.2), 0.8, inside=b)
    lb(6.4, y, 2.3, 1.2, PURPLE, TEAL); lb(8.9, y, 2.5, 1.45, (0.87, 0.56, 0.52), STEELY, True); craft_bin(s, 12.4, y, 2.6, 1.7, YELLOW); 
    for j, c in enumerate((BLUE, GREEN)): jar(s, 15.35 + j * 1.05, y, 0.9, 1.3, c, 0.045)
    y = 0.15
    def basket(x):  # With rolled-up drawings sticking out.
        for u, a, c in ((0.55, 8, CREAM), (1.05, -5, light(PINK, 0.4)), (1.50, 6, light(BLUE, 0.4)), (1.90, -9, CREAM)):
            q = lambda p: place(p, x + u, y + 0.9, a); s.shape(q(rect(-0.17, 0, 0.17, 1.05, 0.04)), paper(c), 0.04); s.shape(q(ell(0, 1.05, 0.17, 0.07)), dark(c, 0.12), 0.035)
        b = s.shape([(x, y + 1.15), (x + 0.15, y), (x + 2.2, y), (x + 2.35, y + 1.15)], cloth((0.82, 0.68, 0.48), 1.6, 26), 0.05); s.shape(rect(x - 0.05, y + 1.05, x + 2.4, y + 1.30, 0.1), (0.88, 0.75, 0.56), 0.045)
    craft_bin(s, 0.40, y, 2.55, 1.70, ORANGE); basket(3.25)
    for j, (c, h) in enumerate(((TEAL, 1.30), (YELLOW, 1.10), (PINK, 1.30))): jar(s, 6.45 + j * 0.98, y, 0.84, h, c, 0.045)
    lb(9.55, y, 2.1, 1.30, GREEN, YELLOW); basket(12.45); craft_bin(s, 15.15, y, 2.45, 1.75, BLUE)
    for x in (0, 6, 12):  # Shadows first, then the shelf boards over them.
        for y0, y1 in rows: s.shade([(x, y1 - 0.75), (x + 6, y1 - 0.75), (x + 6, y1), (x, y1)], deep, 0.50, 4, ramp=(0, y1 - 0.75, 0, y1)); s.shade([(x + 0.1, y0), (x + 0.8, y0), (x + 0.8, y1), (x + 0.1, y1)], deep, 0.35, 88, ramp=(x + 0.8, 0, x + 0.1, 0))
    for y0 in (-0.20, 2.35, 4.85, 7.35):
        s.fill([(-0.2, y0), (18.2, y0), (18.2, y0 + 0.35), (-0.2, y0 + 0.35)], wood(board)); s.line([(-0.1, y0 + 0.27), (18.1, y0 + 0.27)], 0.04, light(board, 0.7), 0.6); 
        for v in (y0, y0 + 0.35): s.line([(-0.1, v), (18.1, v)], 0.05)
    for x in (0, 6, 12):
        s.fill([(x - 0.16, -0.2), (x + 0.16, -0.2), (x + 0.16, 7.36), (x - 0.16, 7.36)], wood(board, True)); 
        for e in (-0.16, 0.16): s.line([(x + e, -0.2), (x + e, 7.36)], 0.05)
    # The underside of the desk, out of the light.
    s.fill([(-0.2, 7.70), (18.2, 7.70), (18.2, 9.2), (-0.2, 9.2)], wood((0.74, 0.58, 0.43), rings=3)); s.line([(-0.1, 7.72), (18.1, 7.72)], 0.06); s.shade([(-0.2, 7.7), (18.2, 7.7), (18.2, 9.2), (-0.2, 9.2)], deep, 0.35, 6, ramp=(0, 7.7, 0, 9.2))
    s.veil((0.92, 0.82, 0.70), 0.46); return s


STEELY = (0.80, 0.81, 0.83)


def pinned(s, x, y, w, h, angle, draw, pin=None, taped=False, back=(0.99, 0.98, 0.95)):
    """A kid's drawing on the wall. draw gets a function from the paper's own 0..1 square to the wall."""
    P = lambda p: place((arr(p) - 0.5) * (w, h), x, y, angle); s.shade(P([(0.02, -0.06), (1.04, -0.06), (1.04, 0.94), (0.02, 0.94)]), (0.35, 0.25, 0.25), 0.35, 30)
    q = s.shape(P([(0, 0), (1, 0), (1, 1), (0, 1)]), crayon(back, 25, 0.3), 0.035); draw(P, q)
    if taped:
        for u, a in ((0.04, 45), (0.96, -45)): c = P([(u, 0.97)])[0]; tape(s, c[0], c[1], 0.62, 0.22, a + angle)
    if pin: c = P([(0.5, 0.93)])[0]; pushpin(s, c[0], c[1], pin, 0.12)


def draw_family(s):
    def go(P, q):
        s.fill(P([(0, 0), (1, 0), (1, 0.16), (0, 0.16)]), (0.66, 0.82, 0.55), inside=q); s.fill(P(ell(0.88, 0.86, 0.09, 0.12)), YELLOW, inside=q)
        for x, h, c in ((0.24, 0.52, PINK), (0.48, 0.66, BLUE), (0.72, 0.42, ORANGE)):
            s.fill(P([(x - 0.09, 0.2), (x + 0.09, 0.2), (x + 0.035, h - 0.08), (x - 0.035, h - 0.08)]), c); s.shape(P(ell(x, h, 0.062, 0.085)), (0.98, 0.84, 0.70), 0.022)
            for e in (-1, 1): s.line(P([(x + e * 0.04, 0.2), (x + e * 0.05, 0.08)]), 0.03); s.line(P([(x + e * 0.03, h - 0.14), (x + e * 0.12, h - 0.22)]), 0.028)
    return go


def draw_house(s):
    def go(P, q):
        s.fill(P([(0, 0), (1, 0), (1, 0.18), (0, 0.18)]), (0.66, 0.82, 0.55), inside=q); s.shape(P([(0.28, 0.12), (0.72, 0.12), (0.72, 0.52), (0.28, 0.52)]), (0.97, 0.86, 0.62), 0.028); s.shape(P([(0.20, 0.52), (0.80, 0.52), (0.50, 0.86)]), RED, 0.028)
        s.fill(P([(0.44, 0.12), (0.56, 0.12), (0.56, 0.34), (0.44, 0.34)]), BLUE); s.line(P(ell(0.10, 0.84, 0.07, 0.09)), 0.04, YELLOW, closed=True)
    return go


def draw_rainbow(s):
    def go(P, q):
        for j, c in enumerate((RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE)): s.line(P(ell(0.5, 0.22, 0.42 - j * 0.045, 0.60 - j * 0.07, 4, 176, 24)), 0.105, light(c, 0.12), 0.95, inside=q)
        for x in (0.14, 0.86): s.shape(P(lobes([(x - 0.06, 0.22, 0.07), (x + 0.06, 0.22, 0.07), (x, 0.29, 0.08)])), (0.86, 0.92, 0.97), 0.022)
    return go


def draw_star(s, color=YELLOW, bg=None):
    def go(P, q):
        if bg: s.fill(P([(0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95)]), light(bg, 0.45), 0.8)
        s.shape(P(star(0.5, 0.47, 0.32)), color, 0.03)
    return go


def draw_flower(s, color=PINK):
    def go(P, q):
        s.line(P([(0.5, 0.05), (0.49, 0.5)]), 0.05, GREEN); s.fill(P(ell(0.62, 0.24, 0.12, 0.06)), GREEN)
        for a in range(0, 360, 60): s.shape(P(place(ell(0.17, 0, 0.10, 0.075), 0.5, 0.62, a)), color, 0.022)
        s.shape(P(ell(0.5, 0.62, 0.09, 0.08)), YELLOW, 0.022)
    return go


def draw_fish(s):
    def go(P, q):
        s.fill(P([(0, 0), (1, 0), (1, 1), (0, 1)]), light(BLUE, 0.45), 0.7, inside=q); s.shape(P([(0.70, 0.5), (0.90, 0.70), (0.90, 0.28)]), ORANGE, 0.025); s.shape(P(ell(0.46, 0.49, 0.28, 0.22)), ORANGE, 0.028); s.fill(P(ell(0.32, 0.55, 0.03, 0.04)), INK)
        for x, y in ((0.14, 0.75), (0.2, 0.86), (0.12, 0.9)): s.line(P(ell(x, y, 0.03, 0.04)), 0.02, (1, 1, 1), closed=True)
    return go


def BackSill():
    s = wall("BackSill", crayon((0.965, 0.915, 0.80), 35, 0.45)); white = (0.97, 0.95, 0.90); x0, x1, y0, y1 = 0.85, 8.25, 3.15, 8.75
    # Wainscot below, mostly behind the floor.
    s.fill([(-0.2, -0.3), (18.2, -0.3), (18.2, 2.55), (-0.2, 2.55)], wood((0.93, 0.88, 0.78), True, 3, 0.5))
    for x in np.arange(0, 18, 1.5): s.line([(x, -0.2), (x, 2.5)], 0.035, (0.72, 0.64, 0.55), 0.7)
    s.shape([(-0.3, 2.45), (18.3, 2.45), (18.3, 2.72), (-0.3, 2.72)], (0.96, 0.92, 0.84), 0.045)
    s.shape(rect(x0 - 0.45, y0 - 0.2, x1 + 0.45, y1 + 0.6, 0.06), wood(white, rings=3, bold=0.5), 0.055); g = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    s.fill(g, crayon((0.74, 0.88, 0.95), 40, 0.8)); s.shade(g, (1.0, 0.97, 0.80), 0.85, 40, ramp=(6.5, 4.0, 1.0, 8.6))
    for x, y, z in ((2.7, 7.3, 0.6), (6.3, 7.7, 0.5)): s.fill(place(lobes([(-1, 0, 0.4), (-0.4, 0.3, 0.5), (0.3, 0.32, 0.55), (0.95, 0, 0.42), (0, -0.1, 0.45)]), x, y, 0, z), (1, 1, 0.98), 0.85, inside=g)
    for tone, base, n, h in (((0.77, 0.87, 0.68), 4.75, 7, 0.75), ((0.67, 0.81, 0.56), 4.05, 8, 0.70), ((0.58, 0.74, 0.48), 3.35, 9, 0.55)):  # Bushes, far to near.
        for j in range(n):
            x = x0 + (x1 - x0) * (j + 0.5) / n; b = lobes([(x + s.r(-0.6, 0.6), base + s.r(-0.3, 0.25), s.r(0.35, 0.6) * h / 0.6) for _ in range(5)]); b = np.vstack([b, [(x, 2.9)]]) if 0 else b
            s.fill(b, crayon(s.vary(tone, 0.02), s.r(20, 70), 1.2), inside=g); s.line(b, 0.030, dark(tone, 0.28), 0.45, closed=True, inside=g)
        s.fill([(x0, 2.9), (x1, 2.9), (x1, base - 0.1), (x0, base - 0.1)], tone, inside=g)
    s.light(np.clip(1 - np.abs((s.grid()[0] - 4.5) / 3.9), 0, 1) * np.clip((s.grid()[1] - 3) / 5, 0, 1) * 0.35 * (s.grid()[1] < y1))
    for x in (x0, x0 + (x1 - x0) / 3, x0 + 2 * (x1 - x0) / 3, x1): s.fill([(x - 0.13, y0 - 0.1), (x + 0.13, y0 - 0.1), (x + 0.13, y1 + 0.2), (x - 0.13, y1 + 0.2)], wood(white, True, 3, 0.5)); [s.line([(x + e, y0), (x + e, y1 + 0.2)], 0.04) for e in (-0.13, 0.13)]
    for y in (y0, 6.0, y1): s.fill([(x0 - 0.1, y - 0.12), (x1 + 0.1, y - 0.12), (x1 + 0.1, y + 0.12), (x0 - 0.1, y + 0.12)], wood(white, rings=3, bold=0.5)); [s.line([(x0, y + e), (x1, y + e)], 0.04) for e in (-0.12, 0.12)]
    s.shape(rect(x0 - 0.75, 2.62, x1 + 0.75, 3.05, 0.08), wood((0.98, 0.96, 0.91), rings=3, bold=0.5), 0.055); s.shade([(x0 - 0.7, 2.3), (x1 + 0.7, 2.3), (x1 + 0.7, 2.62), (x0 - 0.7, 2.62)], alpha=0.25, angle=5)
    # The corkboard.
    a0, a1, b0, b1 = 9.95, 17.25, 3.30, 8.10; s.shade(rect(a0 + 0.1, b0 - 0.25, a1 + 0.2, b1, 0.1), alpha=0.25); s.shape(rect(a0, b0, a1, b1, 0.08), wood((0.80, 0.62, 0.44)), 0.055)
    cork = rect(a0 + 0.28, b0 + 0.28, a1 - 0.28, b1 - 0.28, 0.04); s.shape(cork, crayon((0.87, 0.71, 0.52), 60, 0.9), 0.04)
    for _ in range(330): x, y = s.r(a0 + 0.35, a1 - 0.35), s.r(b0 + 0.35, b1 - 0.35); z = s.r(0.012, 0.03); s.fill(ell(x, y, z * 1.4, z, n=10), s.pick([(0.70, 0.52, 0.36), (0.95, 0.83, 0.66), (0.76, 0.58, 0.40)]), 0.75)
    pinned(s, 11.45, 6.45, 1.75, 1.45, -4, draw_family(s), RED); pinned(s, 13.55, 6.60, 1.55, 1.15, 3, draw_rainbow(s), BLUE); pinned(s, 15.75, 6.35, 1.35, 1.65, -3, draw_flower(s), GREEN)
    pinned(s, 12.05, 4.60, 1.35, 1.15, 5, draw_star(s, YELLOW, BLUE), YELLOW); pinned(s, 14.35, 4.75, 1.60, 1.35, -3, draw_house(s), RED); pinned(s, 16.20, 4.45, 0.95, 1.0, 6, draw_star(s, PINK), BLUE)
    for x, y in ((10.65, 4.7), (13.15, 5.55), (14.75, 7.2)): s.shape(star(x, y, 0.24), YELLOW, 0.035)
    s.veil((0.99, 0.94, 0.83), 0.30)
    X, Y = s.grid(); beam = 0; y, x = np.mgrid[0:s.H, 0:s.W]
    for k, w in ((3.7, 0.55), (5.9, 0.85), (8.2, 0.45)):  # Sunlight falls in from the top left in straight bands and fades towards the floor.
        beam = beam + np.clip((w - np.abs(X - k - (8.6 - Y) * 0.95) / 1.38) / 0.16, 0, 1)
    beam = np.clip(beam, 0, 1) * np.clip((Y - 1.6) / 3.5, 0, 1) * np.clip((17.4 - X) / 3, 0, 1); s.rgb *= 1 - (1 - beam[..., None]) * np.float32([0.015, 0.030, 0.055])  # Next to a sunbeam the wall looks a bit darker.
    s.light(beam * (0.46 + 0.06 * grain(-46, 60, 3, 2)[y % N, x % N]), (1.0, 0.985, 0.84)); return s


def splat(s, x, y, r, color, alpha=0.8):
    a = np.linspace(0, 2 * math.pi, 40, endpoint=False); k = 1 + 0.16 * np.sin(5 * a + s.r(0, 6)) + 0.13 * np.sin(8 * a + s.r(0, 6)) + 0.10 * np.sin(13 * a + s.r(0, 6))
    s.fill(curve(np.stack([x + r * k * np.cos(a), y + r * k * np.sin(a)], 1), True, 5), color, alpha)
    for _ in range(7): q, d, z = s.r(0, 6.3), r * s.r(1.35, 2.1), r * s.r(0.07, 0.18); s.fill(ell(x + d * math.cos(q), y + d * math.sin(q), z, z, n=16), color, alpha)
    for d in (-0.35, 0.25): s.line([(x + r * d, y - r * 0.6), (x + r * d, y - r * s.r(1.5, 2.2))], r * 0.16, color, alpha, taper=0.1)


def BackArtTable():
    s = wall("BackArtTable", crayon((0.945, 0.915, 0.895), 38, 0.5)); top = 0.72
    for x, y, r, c in ((5.85, 2.35, 0.40, BLUE), (12.0, 2.30, 0.34, PINK), (8.98, 2.95, 0.24, YELLOW), (17.75, 2.35, 0.38, GREEN), (2.98, 1.95, 0.24, ORANGE), (14.85, 2.95, 0.22, PURPLE),
                       (2.2, 5.9, 0.75, TEAL), (8.6, 7.0, 0.55, ORANGE), (13.6, 5.7, 0.70, YELLOW), (16.9, 7.2, 0.45, PINK)): splat(s, x, y, r, light(c, 0.30))
    def flags(y0):  # A string of paper flags sagging between tacks.
        for x in (0, 6, 12):
            q = curve([(x, y0), (x + 1.5, y0 - 0.33), (x + 3, y0 - 0.43), (x + 4.5, y0 - 0.33), (x + 6, y0)]); s.line(q, 0.035)
            for j in range(7): u = x + 0.55 + j * 0.815; v = float(np.interp(u, q[:, 0], q[:, 1])); s.shape([(u - 0.25, v - 0.01), (u + 0.25, v - 0.01), (u, v - 0.50)], light(RAINBOW[(j + x) % 8], 0.18), 0.032)
            pushpin(s, x, y0 + 0.01, RED, 0.10)
    pinned(s, 1.75, 2.48, 2.05, 1.45, -3, draw_rainbow(s), taped=True); pinned(s, 4.35, 2.42, 1.30, 1.60, 4, draw_flower(s, PURPLE), taped=True); pinned(s, 7.45, 2.42, 2.05, 1.45, 2, draw_fish(s), taped=True)
    pinned(s, 10.45, 2.42, 1.45, 1.60, -4, draw_star(s, ORANGE, PURPLE), taped=True); pinned(s, 13.40, 2.48, 2.0, 1.45, 3, draw_house(s), taped=True); pinned(s, 16.10, 2.42, 1.40, 1.60, -2, draw_flower(s, RED), taped=True)
    flags(3.98)
    # Only seen on a taller screen.
    pinned(s, 5.2, 5.85, 2.0, 1.6, -3, draw_family(s), taped=True); pinned(s, 11.0, 5.75, 1.5, 1.8, 3, draw_flower(s, PINK), taped=True); pinned(s, 16.0, 5.55, 2.0, 1.5, -4, draw_rainbow(s), taped=True); flags(8.05)
    # A counter of jars and brushes, and plain cupboard doors below it.
    s.fill([(-0.2, -0.3), (18.2, -0.3), (18.2, top - 0.3), (-0.2, top - 0.3)], wood((0.80, 0.67, 0.53), rings=3, bold=0.6))
    for x in range(0, 18, 3): s.line([(x, -0.2), (x, top - 0.3)], 0.045)
    s.fill([(-0.2, top - 0.33), (18.2, top - 0.33), (18.2, top), (-0.2, top)], wood((0.90, 0.76, 0.58))); [s.line([(-0.1, v), (18.1, v)], 0.05) for v in (top - 0.33, top)]
    for x, c, n in ((0.9, TEAL, 4), (4.9, YELLOW, 3), (9.2, RED, 4), (13.5, BLUE, 3)):
        for j in range(n): brush(s, x + 0.22 + j * 0.14, top + 0.25, s.r(1.10, 1.30), 90 + (n / 2 - 0.5 - j) * 11 + s.r(-3, 3), s.pick([(0.85, 0.62, 0.36), RED, BLUE, GREEN]), s.pick(RAINBOW), 0.032)
        jar(s, x, top, 0.92, 0.88, light(c, 0.35), 0.045, (0.84, 0.90, 0.92), False); s.fill(rect(x + 0.05, top + 0.06, x + 0.87, top + 0.34, 0.1), c, 0.55)
    for x, c in ((2.3, RED), (3.02, YELLOW), (6.4, GREEN), (7.12, PURPLE), (10.8, BLUE), (11.52, ORANGE), (15.1, PINK), (15.82, GREEN)): jar(s, x, top, 0.64, 0.76, c, 0.045)
    s.veil((0.965, 0.935, 0.90), 0.36); return s


def bolt(s, x, y, size, angle=0, fill=(0.98, 0.84, 0.42)):
    p = place([(-0.10, 1.0), (0.32, 1.0), (0.10, 0.42), (0.38, 0.42), (-0.20, -1.0), (0.0, 0.10), (-0.30, 0.10)], x, y, angle, size)
    s.fill(p + (0.05, -0.05), (0.50, 0.44, 0.52), 0.5); s.shape(p, fill, 0.05, (0.40, 0.36, 0.42), shake=0.6)


def BackThrone():
    s = wall("BackThrone", crayon((0.58, 0.48, 0.50), 35, 0.4)); page = (0.965, 0.945, 0.895); g = (0.40, 0.38, 0.45)
    for d in (0.12, 0.06): s.shape(rect(0.30, -0.6, 17.70 + d, 8.80 - d, 0.2), paper(dark(page, 0.08)), 0.03, (0.66, 0.60, 0.58))
    p = s.shape(rect(0.30, -0.5, 17.70, 8.85, 0.22), crayon(page, 30, 0.3), 0.05); ruled(s, 0.3, 17.7, 0.2, 7.9, color=(0.66, 0.72, 0.84), margin=1.45, inside=p)
    s.shade(p, (0.52, 0.44, 0.62), 0.42, 28, ramp=(0, -1.5, 0, 6.5)); 
    for e, x in ((1, 0.3), (-1, 17.7)): s.shade(p, (0.45, 0.36, 0.46), 0.30, 80, ramp=(x + e * 2.2, 0, x, 0))
    # Rain and wind behind the clouds.
    for _ in range(150): x, y = s.r(1.8, 17.2), s.r(0.5, 5.6); l = s.r(0.25, 0.6); s.line([(x, y), (x - l * 0.38, y - l)], 0.022, (0.55, 0.58, 0.70), 0.55, taper=0.2)
    for x, y, z, a in ((2.9, 1.50, 0.80, -10), (4.2, 1.35, 1.00, 6), (6.5, 1.95, 0.75, 10), (9.0, 1.30, 1.15, -6), (10.5, 1.60, 0.75, 14), (12.2, 2.00, 0.70, -8), (14.6, 1.35, 1.05, -10), (15.9, 1.60, 0.75, 8), (5.2, 5.75, 0.8, 8), (13.4, 5.65, 0.85, -8)): bolt(s, x, y, z, a)
    for x, y, z, h in ((6.4, 3.20, 0.80, 0.75), (12.3, 3.28, 0.74, 0.75), (3.5, 2.62, 1.12, 1.0), (9.5, 2.78, 1.30, 1.0), (15.1, 2.58, 1.10, 1.0), (4.9, 6.9, 0.95, 0.7), (9.6, 6.3, 0.75, 0.6), (13.6, 6.85, 1.05, 0.7)): cloud(s, x, y, z, (0.77, 0.75, 0.80), g, 0.055, h)
    for x, y in ((1.85, 3.9), (7.7, 4.35), (11.2, 4.5), (17.0, 3.85), (2.3, 7.4), (7.5, 7.6), (11.4, 7.7), (16.6, 7.3)): s.line(star(x, y, 0.20, 0.35, 4), 0.03, g, 0.6, closed=True)
    # The wire binding runs over the join, so the page turns into the next one.
    coil(s, 0.0, 0.3, 8.8, 0.95, 0.52, (0.70, 0.68, 0.74))
    s.veil((0.95, 0.92, 0.89), 0.32); return s


ALL = (BackDesk, BackCubby, BackSill, BackArtTable, BackThrone)
