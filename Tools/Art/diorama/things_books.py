"""Books, pads and boards: everything made of cloth, card and paper that heroes run over. Runs inside Blender, on top of real.py.

Every hardback is built like a real one: one cloth case (two boards, a joint, a flat spine with a round back) around a block
of leaves that is really made of layers. Prints (gilt, labels, pencil lines) are thin shapes lying just above the surface.
"""
import math
import random
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

from kit import Mat, cylinder, mesh, srgb, text, to_mesh, wire
from real import Photo, at, cached, card, cm, ink, paper, shade, size, soft_box, steel

SERIF = "PTSerif.ttc"


# ---- materials ---------------------------------------------------------------------------------------------------------

def _place(m, name):
    """The same piece of the photograph every time (the hash that Photo uses changes from run to run)."""
    k = zlib.crc32(name.encode())
    next(n for n in m.t.nodes if n.type == "MAPPING").inputs["Location"].default_value = (k % 97 / 97, k % 89 / 89, k % 83 / 83)
    return m


def _math(m, how, a, b=None, clamp=False):
    n = m.node("ShaderNodeMath", operation=how, use_clamp=clamp)
    for i, q in enumerate((a, b)):
        if q is None:
            continue
        if isinstance(q, (int, float)):
            n.inputs[i].default_value = q
        else:
            m.link(q, n.inputs[i])
    return n.outputs[0]


def _range(m, value, a, b, lo=0.0, hi=1.0):
    k = m.node("ShaderNodeMapRange")
    for n, v in (("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)):
        k.inputs[n].default_value = v
    m.link(value, k.inputs[0])
    return k.outputs[0]


def _over(m, mask, color):
    """Lays a colour over what a photo material shows so far, where the mask says so."""
    mix = m.node("ShaderNodeMix", data_type="RGBA")
    m.link(mask, mix.inputs[0])
    m.link(m.shade, mix.inputs[6])
    mix.inputs[7].default_value = (*srgb(color), 1)
    m.shade = mix.outputs[2]
    return m.paint(m.shade)


def _dim(m, amount):
    """The colour so far, darker by this much."""
    k = m.node("ShaderNodeVectorMath", operation="SCALE")
    m.link(m.shade, k.inputs[0]); m.link(_math(m, "SUBTRACT", 1.0, amount, True), k.inputs["Scale"])
    return k.outputs[0]


JOINT = 0.19  # From the face of a spine to the groove beside it.


@cached
def bookcloth(color, w, d, h, wear=0.5, fray="#8f6d48"):
    """Book cloth for a case of w x d: fine weave, soft stains, rubbed edges and corners where the board shows through."""
    key = "Case%s%.2f%.2f" % (color, w, d)
    m = _place(Photo(key, "rough_linen", color, 0.85, 1.3, 0.15, 0.85, tones=0.09, sat=0.6), key)
    m.b.inputs["Specular IOR Level"].default_value = 0.35
    # Threads, both ways, uneven as in real cloth.
    knot = m.noise((1, 1, 1), 60, 2, 0.6)
    thread = _math(m, "ADD", _math(m, "ADD", m.noise((62, 5, 62), 1, 2, 0.6), m.noise((5, 62, 62), 1, 2, 0.6)), _math(m, "MULTIPLY", knot, 0.6))
    grain = m.node("ShaderNodeVectorMath", operation="SCALE")
    m.link(m.shade, grain.inputs[0]); m.link(_range(m, thread, 0.95, 1.65, 0.72, 1.30), grain.inputs["Scale"])
    m.shade = grain.outputs[0]
    m.bump(thread, 0.35, 0.006)
    dirt = m.noise((1, 1, 1), 2.6, 5, 0.65)
    _over(m, _range(m, dirt, 0.60, 0.80, 0, 0.12 * wear), "#a89274")
    scuff = m.noise((0.5, 7, 7), 3.2, 4, 0.75, 0.4)
    _over(m, _range(m, scuff, 0.69, 0.74, 0, 0.35 * wear), fray)
    m.worn(fray, 0.55 + 0.4 * wear, 0.022)
    c = m.node("ShaderNodeSeparateXYZ")
    m.link(m.node("ShaderNodeTexCoord").outputs["Object"], c.inputs[0])
    # Hands darken the spine, most of all below; dirt gathers in the joint and the ridge in front of it is rubbed.
    back, high = _math(m, "ADD", c.outputs[1], d / 2), _math(m, "DIVIDE", c.outputs[2], h)
    front = _range(m, back, 0.05, 0.02)
    dark = _math(m, "MULTIPLY", front, _range(m, high, 0.95, 0.1, 0.20, 0.52))
    joint = _math(m, "MULTIPLY", _range(m, _math(m, "ABSOLUTE", _math(m, "SUBTRACT", back, JOINT)), 0.030, 0.008), 0.62)
    m.shade = _dim(m, _math(m, "ADD", dark, joint))
    ridge = _range(m, _math(m, "ABSOLUTE", _math(m, "SUBTRACT", back, 0.095)), 0.055, 0.0, 0, 1)
    ridge = _math(m, "MULTIPLY", ridge, _range(m, m.noise((0.7, 3, 3), 5, 5, 0.75), 0.36, 0.72, 0.05, 0.42 + 0.2 * wear))
    _over(m, _math(m, "MULTIPLY", ridge, _range(m, high, 0.8, 0.9)), shade(color, 0.42))
    near = [_range(m, _math(m, "ABSOLUTE", _math(m, "SUBTRACT", c.outputs[i], mid)), q / 2 - far, q / 2, 0, 1) for i, q, far, mid in ((0, w, 0.18, 0), (1, d, 0.18, 0), (2, h, 0.10, h / 2))]
    corner = _math(m, "MULTIPLY", _math(m, "MULTIPLY", near[0], near[1]), near[2])
    rag = m.noise((1, 1, 1), 16, 5, 0.75)
    return _over(m, _range(m, _math(m, "ADD", corner, rag), 1.22 - 0.32 * wear, 1.36 - 0.32 * wear, 0, 0.85), fray)


@cached
def leaves(color="#bfa983", line="#9e8662", fine=55.0):
    """The cut edges of paper: pale streaks about 0.05 cm thin. What shows as steps are only the sewn bundles, see block()."""
    m = Mat("Leaves" + color, color, "Matte", 0.92)
    a, b = m.noise((0.22, 0.22, fine), 2.4, 3, 0.65), m.noise((0.5, 0.5, fine * 2.4), 3.1, 3, 0.7)
    k = _math(m, "ADD", a, _math(m, "MULTIPLY", b, 0.7))
    soft = m.noise((1, 1, 2), 1.3, 3, 0.6)
    k = _math(m, "ADD", k, _math(m, "MULTIPLY", soft, 0.12))
    m.paint(m.ramp(k, [(0.60, shade(line, -0.3)), (0.70, line), (0.82, color), (0.96, color), (1.08, shade(color, 0.35))]))
    return m.bump(k, 0.45, 0.012)


@cached
def foil(color="#b48a5a", gone=0.42):
    """Stamped gold on cloth: dull, a little uneven, and rubbed away in small spots."""
    m = Mat("Foil" + color, color, "Satin", 0.46)
    m.b.inputs["Metallic"].default_value = 0.45
    m.paint(m.ramp(m.noise((1, 1, 1), 14, 5, 0.7), [(0.3, shade(color, -0.25)), (0.55, color), (0.8, shade(color, 0.35))]))
    m.link(_range(m, m.noise((1, 1, 1), 48, 4, 0.7), gone - 0.12, gone, 0.15, 1), m.b.inputs["Alpha"])
    return m


@cached
def graphite(color="#4a4642", gone=0.50):
    """A pencil line on rough paper."""
    m = Mat("Graphite" + color, color, "Matte", 0.7)
    m.link(_range(m, m.noise((1, 1, 1), 55, 3, 0.7), gone - 0.16, gone + 0.06, 0.10, 0.95), m.b.inputs["Alpha"])
    return m


@cached
def kraft(color="#9a6f48"):
    """Smooth brown cover card with darker and lighter fibres."""
    m = Mat("Kraft" + color, color, "Matte", 0.78)
    f, g = m.noise((2.2, 9, 9), 9, 6, 0.8, 0.8), m.noise((1, 1, 1), 0.9, 4, 0.6)
    k = _math(m, "ADD", _math(m, "MULTIPLY", f, 0.75), _math(m, "MULTIPLY", g, 0.35))
    m.paint(m.ramp(k, [(0.36, shade(color, -0.42)), (0.46, shade(color, -0.10)), (0.56, color), (0.64, shade(color, 0.08)), (0.74, shade(color, 0.42))]))
    return m.bump(f, 0.16, 0.006)


@cached
def tooth(color="#f3ecdc", rough=0.35, grain=34):
    """Drawing paper with a grain that catches low light."""
    m = Mat("Tooth" + color + str(rough), color, "Matte", 0.88).mottle(0.02, 1.0)
    m.b.inputs["Subsurface Weight"].default_value = 0.0
    return m.bump(m.noise((1, 1, 1), grain, 3, 0.55), rough, 0.012)


@cached
def leather(color="#17161a"):
    """The black oilcloth of a sketchbook."""
    m = Mat("Oilcloth" + color, color, "Satin", 0.52).mottle(0.12, 3)
    return m.bump(m.noise((1, 1, 1), 42, 4, 0.65), 0.22, 0.008)


@cached
def brushed(color="#b4bfcc", rough=0.20):
    """Bent sheet steel. The bands of light and dark that a room leaves in a curved plate follow its slope."""
    m = Mat("Brushed" + color, color, "Metal", rough)
    c = m.node("ShaderNodeSeparateXYZ")
    m.link(m.node("ShaderNodeNewGeometry").outputs["Normal"], c.inputs[0])
    spot = m.noise((1, 1, 1), 5, 4, 0.7)
    k = _math(m, "ADD", _range(m, c.outputs[0], -0.8, 0.8), _math(m, "MULTIPLY", _math(m, "SUBTRACT", spot, 0.5), 0.02))
    m.paint(m.ramp(k, [(0.05, shade(color, -0.6)), (0.30, shade(color, 0.35)), (0.42, color), (0.52, shade(color, -0.25)), (0.60, shade(color, 0.55)), (0.72, color), (0.92, shade(color, -0.65))]))
    m.link(_range(m, spot, 0.35, 0.7, rough * 0.9, rough * 1.25), m.b.inputs["Roughness"])
    return m.bump(m.noise((70, 0.8, 20), 2, 3, 0.7), 0.04, 0.002)


@cached
def ply_edge():
    """The side of a plywood board: five plies, end grain dark, long grain light."""
    m = Mat("PlyEdge", "#cda878", "Matte", 0.8)
    c = m.node("ShaderNodeSeparateXYZ")
    m.link(m.node("ShaderNodeTexCoord").outputs["Object"], c.inputs[0])
    wave = _math(m, "SINE", _math(m, "MULTIPLY", c.outputs[2], math.tau / 0.072))
    k = _math(m, "ADD", _math(m, "MULTIPLY", wave, 0.32), m.noise((1, 1, 16), 7, 4, 0.7))
    m.paint(m.ramp(k, [(0.20, "#8a6238"), (0.42, "#b98c58"), (0.62, "#dcbb8b"), (0.9, "#e8cda2")]))
    return m.bump(k, 0.3, 0.01)


@cached
def board_wood(color="#d6ab76", photo="oak_veneer_01", wide=5.0, turn=0.0, gloss=0.7, scars=0.4, contrast=1.05):
    """A handled board of thin wood: grain, a dull varnish and fine scratches."""
    key = "Board" + color + photo
    m = _place(Photo(key, photo, color, wide, contrast, 0.10, gloss, turn, "Satin", 0.07, sat=0.7), key)
    s = m.noise((0.35, 9, 9), 4.5, 4, 0.8, 0.9)
    _over(m, _range(m, s, 0.70, 0.76, 0, 0.35 * scars), "#eed9b4")
    return m.worn("#9a6d3f", 0.4, 0.02)


# ---- prints ------------------------------------------------------------------------------------------------------------

def _soft(p, rounds=2):
    """Chaikin's way of rounding a line."""
    p = np.asarray(p, float)
    for _ in range(rounds):
        q = np.empty((2 * len(p), 2))
        q[0], q[-1] = p[0], p[-1]
        q[1:-1:2], q[2::2] = 0.75 * p[:-1] + 0.25 * p[1:], 0.25 * p[:-1] + 0.75 * p[1:]
        p = q
    return p


def strokes(lines, wide, mat, z=0.0, soft=0, taper=0.0, name="Print"):
    """Flat ribbons along [(x, y), ...], all in one object. taper: how much thinner their ends are."""
    v, f = [], []
    for p in lines:
        closed = tuple(p[0]) == tuple(p[-1]) and len(p) > 2
        p = _soft(p, soft) if soft else np.asarray(p, float)
        far = [p[:1]]
        for a, b in zip(p[:-1], p[1:]):  # Extra points near the ends of long pieces, so that a mitre stays small.
            l = np.linalg.norm(b - a)
            if l > 5 * wide:
                far.append([a + (b - a) * 1.5 * wide / l, b - (b - a) * 1.5 * wide / l])
            far.append([b])
        p = np.concatenate(far)
        n, z = len(p), z + 0.00012
        g = np.gradient(p, axis=0)
        if closed:
            g[0] = g[-1] = p[1] - p[0] + p[-1] - p[-2]
        g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        w = np.full(n, wide / 2)
        for i in range(n):  # A mitre keeps corners as wide as the line.
            for a, b in ((i, i + 1), (i - 1, i)):
                a, b = (a % (n - 1), a % (n - 1) + 1) if closed else (a, b)
                if 0 <= a and b < n:
                    e = p[b] - p[a]
                    e = e / max(np.linalg.norm(e), 1e-9)
                    w[i] = min(wide, max(w[i], wide / 2 / max(abs(e.dot(g[i])), 0.5)))
        w *= 1 - taper * np.abs(np.linspace(-1, 1, n)) ** 2
        k = len(v)
        for (x, y), (a, b), q in zip(p, g, w):
            v += [(x - b * q, y + a * q, z), (x + b * q, y - a * q, z)]
        f += [(k + 2 * i, k + 2 * i + 1, k + 2 * i + 3, k + 2 * i + 2) for i in range(n - 1)]
    return mesh(name, v, f, mat, smooth=False)


def _box_line(x0, x1, y0, y1, notch=0.0, n=7):
    """A closed frame; notch cuts its corners with a hollow quarter circle."""
    if not notch:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    p, r = [], notch
    for cx, cy, a in ((x1, y0, 180), (x1, y1, 270), (x0, y1, 0), (x0, y0, 90)):
        arc = [math.radians(a - 90 * i / n) for i in range(n + 1)]
        p += [(cx + math.cos(q) * r, cy + math.sin(q) * r) for q in arc]
    return p + p[:1]


def _spiral(x, y, r, start, turns, way=1, n=14):
    """A curl that ends in its middle."""
    return [(x + math.cos(math.radians(start) + way * math.tau * turns * i / n) * r * (1 - 0.85 * i / n), y + math.sin(math.radians(start) + way * math.tau * turns * i / n) * r * (1 - 0.85 * i / n)) for i in range(n + 1)]


def _corner(s=0.34):
    """A little triangle of scrollwork for the corner at (0, 0), growing to +x and +y."""
    one = [[(0.05, 0.10), (0.25, 0.03), (0.55, 0.10), (0.80, 0.02), (1.05, 0.05)], _spiral(0.30, 0.22, 0.14, 250, 1.3), _spiral(0.58, 0.17, 0.10, 270, 1.2, -1), _spiral(0.80, 0.11, 0.07, 270, 1.1), [(0.12, 0.16), (0.24, 0.40), (0.42, 0.34)], [(0.92, 0.10), (1.0, 0.14), (1.06, 0.10)]]
    one += [[(q[1], q[0]) for q in p] for p in one]
    return [[(x * s, y * s) for x, y in p] for p in one] + [_spiral(0.17 * s, 0.17 * s, 0.10 * s, 0, 1)]


def gilt_frame(w, d, z, back=0.20, corners=True, mat=None, s=0.46):
    """A double gold frame on a cover, with scrollwork in its corners. back: how far the spine's joint pushes it away."""
    mat = mat or foil()
    x, y0, y1 = w / 2 - 0.13, -d / 2 + back + 0.07, d / 2 - 0.13
    out = [strokes([_box_line(-x, x, y0, y1)], 0.017, mat, z), strokes([_box_line(-x + 0.04, x - 0.04, y0 + 0.04, y1 - 0.04)], 0.009, mat, z)]
    if corners:
        curl = []
        for sx in (-1, 1):
            for sy, y in ((1, y0), (-1, y1)):
                curl += [[(sx * (-x + 0.065 + a), y + sy * (0.065 + b)) for a, b in p] for p in _corner(s)]
        out.append(strokes(curl, 0.0135, mat, z, 1, 0.35))
    return out


HAND = {  # Capitals as a felt pen draws them, in a box 1 high.
    "S": (0.62, [[(0.58, 0.84), (0.40, 0.99), (0.14, 0.92), (0.06, 0.72), (0.22, 0.56), (0.46, 0.46), (0.58, 0.28), (0.46, 0.06), (0.20, 0.0), (0.02, 0.14)]]),
    "K": (0.62, [[(0.08, 1.0), (0.07, 0.5), (0.05, 0.0)], [(0.56, 0.97), (0.30, 0.66), (0.08, 0.46)], [(0.20, 0.56), (0.40, 0.26), (0.62, 0.0)]]),
    "E": (0.54, [[(0.54, 0.97), (0.07, 0.98)], [(0.07, 0.98), (0.06, 0.5), (0.05, 0.01)], [(0.07, 0.51), (0.46, 0.53)], [(0.05, 0.01), (0.54, 0.03)]]),
    "T": (0.64, [[(0.0, 0.96), (0.64, 0.99)], [(0.33, 0.97), (0.32, 0.5), (0.31, 0.0)]]),
    "C": (0.66, [[(0.62, 0.82), (0.48, 0.99), (0.22, 0.95), (0.03, 0.66), (0.04, 0.30), (0.22, 0.03), (0.48, 0.0), (0.64, 0.16)]]),
    "H": (0.62, [[(0.06, 1.0), (0.05, 0.5), (0.04, 0.0)], [(0.58, 0.99), (0.58, 0.5), (0.60, 0.0)], [(0.05, 0.50), (0.58, 0.52)]]),
    "A": (0.70, [[(0.0, 0.0), (0.18, 0.52), (0.34, 1.0)], [(0.34, 1.0), (0.52, 0.5), (0.70, 0.0)], [(0.13, 0.35), (0.58, 0.36)]]),
    "R": (0.62, [[(0.07, 0.98), (0.06, 0.5), (0.05, 0.0)], [(0.07, 0.97), (0.40, 0.98), (0.56, 0.78), (0.42, 0.54), (0.07, 0.48)], [(0.28, 0.50), (0.44, 0.26), (0.62, 0.0)]]),
}


def handwriting(words, high, mat, x=0, y=0, z=0, pen=0.12, gap=0.20, narrow=0.8):
    """Words in capitals written with a felt pen, centred on (x, y)."""
    wide = sum(HAND[c][0] + gap for c in words) - gap
    at_x = lambda q: x + q * high * narrow
    out, a = [], -wide / 2
    for c in words:
        out += [[(at_x(a + q[0]), y + (q[1] - 0.5) * high) for q in p] for p in HAND[c][1]]
        a += HAND[c][0] + gap
    v, f, n, r = [], [], 12, pen * high / 2
    for p in out:  # Round ends.
        for i in (0, -1):
            f.append(tuple(range(len(v), len(v) + n)))
            v += [(p[i][0] + math.cos(math.tau * k / n) * r, p[i][1] + math.sin(math.tau * k / n) * r, z - 0.0006) for k in range(n)]
    return [strokes(out, pen * high, mat, z, 2), mesh("Ends", v, f, mat, smooth=False)]


def label(words, w, d, x, y, z, turn=0.0):
    """A cream paper label with a drawn frame."""
    pen, thin = Mat("Pen", "#37302b", "Matte", 0.6), Mat("PenThin", "#5b5048", "Matte", 0.7)
    out = [soft_box(-w / 2, w / 2, -d / 2, d / 2, 0, 0.007, tooth("#d9c8a6", 0.15, 50), 0.002, 1, "Label")]
    a, b, q = w / 2 - 0.075, d / 2 - 0.075, 0.0085
    out += [strokes([_box_line(-a, a, -b, b)], 0.018, thin, q), strokes([_box_line(-a + 0.035, a - 0.035, -b + 0.035, b - 0.035)], 0.007, thin, q)]
    curl = [[(sx * (-a + 0.05 + p[0]), sy * (-b + 0.05 + p[1])) for p in l] for sx in (-1, 1) for sy in (-1, 1) for l in (_spiral(0.06, 0.05, 0.045, 270, 1.2), _spiral(0.14, 0.035, 0.028, 270, 1.0, -1))]
    out.append(strokes(curl, 0.009, thin, q))
    high = min(d * 0.40, (w - 0.42) / 0.8 / (sum(HAND[c][0] + 0.2 for c in words) - 0.2))
    out += handwriting(words, high, pen, 0, 0, q, 0.05 / high)
    return at(out, x, y, z, turn)


# ---- hardbacks ---------------------------------------------------------------------------------------------------------

def _case_line(d, h, joint=JOINT, r=0.06, belly=0.035):
    """The outside of a case from the back edge of its top board, over joint and spine, to that of the bottom board: (y, z)."""
    y0 = -d / 2
    top = [(d / 2, h), (y0 + joint + 0.050, h), (y0 + joint + 0.028, h - 0.018), (y0 + joint, h - 0.040), (y0 + joint - 0.026, h - 0.028), (y0 + joint - 0.050, h - 0.008), (y0 + joint - 0.070, h)]
    top += [(y0 + belly + r * (1 - math.sin(a)), h - r * (1 - math.cos(a))) for a in np.linspace(0.15, 1.35, 5)]
    n = 7
    side = [(y0 + belly * (2 * i / (n + 1) - 1) ** 2, h - r - (h - 2 * r) * i / (n + 1)) for i in range(1, n + 1)]
    return top + side + [(y, h - z) for y, z in top[::-1]]


def _spine_at(d, h):
    """How far in front the spine is at a height."""
    line = [(z, y) for y, z in _case_line(d, h) if y < -d / 2 + 0.09]
    line.sort()
    z, y = np.array(line).T
    return lambda q: float(np.interp(q, z, y))


def on_spine(o, d, h, lift=0.004):
    """Lets a print that stands upright follow the roundness of a spine."""
    f = _spine_at(d, h)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for q in np.linspace(0.03, h - 0.03, 9):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, q), plane_no=(0, 0, 1))
    for v in bm.verts:
        v.co.y = f(v.co.z) - lift
    bm.to_mesh(o.data)
    bm.free()
    return o


def spine_print(w, d, h, title=None, bands="double", mat=None, size=None, wide=None, font=SERIF, x=0.0):
    """Title and gold lines on a spine."""
    mat, out = mat or foil(), []
    if title:
        s = size or h * 0.70
        o = text(title, s, mat, (x, 0, 0), "front", font, 0.0)
        a = np.array([v.co for v in o.data.vertices])
        k = min(1, (wide or w * 0.62) / np.ptp(a[:, 0]))
        for v in o.data.vertices:
            v.co.x, v.co.z = x + (v.co.x - x) * k, h * 0.5 + (v.co.z - (a[:, 2].max() + a[:, 2].min()) / 2) * k
        out.append(on_spine(o, d, h))
    e = w / 2
    for q, b in {"double": ((0.40, 0.034), (0.49, 0.034)), "rich": ((0.22, 0.040), (0.28, 0.012), (0.315, 0.012), (0.36, 0.028)), "fine": ((0.25, 0.018), (0.30, 0.010)), None: ()}[bands]:
        for s in (-1, 1):
            c = s * (e - q)
            v = [(c + i * b / 2, 0, z) for z in np.linspace(0.02, h - 0.02, 14) for i in (-1, 1)]
            out.append(on_spine(mesh("Band", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(13)], mat, smooth=False), d, h))
    return out


def block(w, d, z0, z1, mat, seed=1, hollow=0.05, loose=0.005, warp=0.003):
    """A block of leaves lying flat: bundles of slightly different size, hollow in front (-Y)."""
    rng = random.Random(seed)
    count = max(5, int((z1 - z0) / 0.045))  # Sewn bundles are 0.2 cm thick.
    nx = 7
    v, f = [], []
    x, y = w / 2, d / 2
    cuts = [z0 + (z1 - z0) * (i + (rng.uniform(-0.3, 0.3) if 0 < i < count else 0)) / count for i in range(count + 1)]
    for i in range(count):
        out, side = rng.uniform(-1, 1) * loose, [rng.uniform(-1, 1) * loose * 0.7 for _ in (0, 1)]
        phase, amp = rng.uniform(0, 6), rng.uniform(0.2, 1) * warp
        for z in (cuts[i], cuts[i + 1]):
            t = (z - z0) / (z1 - z0)
            front = -y + hollow * math.sin(math.pi * t) ** 0.8 + out
            ring = [(-x + side[0] + (2 * x + side[1] - side[0]) * k / nx, front + math.sin(phase + k * 1.7) * amp) for k in range(nx + 1)] + [(x + side[1], y), (-x + side[0], y)]
            v += [(a, b, z) for a, b in ring]
    n = nx + 3
    for i in range(2 * count - 1):
        f += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    f += [tuple(range(n)), tuple(range(len(v) - n, len(v)))]
    o = mesh("Leaves", v, f, mat, smooth=False)
    return o


CLOTH = {"stone": "#7d7362", "slate": "#37444f", "sage": "#50583f", "wine": "#552421", "ochre": "#7c5828", "brown": "#47382f", "forest": "#2b3d34", "rust": "#6a3524", "plum": "#3b2f42"}


def hardback(w, d, h, color, title=None, spine=True, bands="double", wear=0.5, seed=1, frame=None, gold=None, leaf=None, over=None, name=None, wide=None):
    """A closed hardback on Z = 0, centred. spine: it faces the player, else the pages do. frame: 'plain' or 'rich' gold on the cover."""
    t, over = cm(0.30), over or cm(0.38)
    if color in ("ochre", "stone") and gold is None:  # Gold would not show on these.
        gold = foil("#33251b", 0.36)
    color = CLOTH.get(color, color)
    m = bookcloth(color, w, d, h, wear)
    line = _case_line(d, h)
    line += [(d / 2, t), (-d / 2 + t + 0.02, t), (-d / 2 + t + 0.02, h - t), (d / 2, h - t)]
    n = len(line)
    v = [(x, y, z) for x in (-w / 2, w / 2) for y, z in line]
    o = mesh("Case", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))], m, 0.013, 3)
    o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    # The block is drawn with its hollow side to the player, so it is turned to look away from the spine.
    pages = block(w - 2 * over, d - over - t - 0.02, t, h - t, leaf or leaves(), seed)
    at([pages], 0, (over - t - 0.02) / 2, 0)
    out = [o, *at([pages], turn=180)]
    out[1].matrix_world.translation = (0, -(over - t - 0.02) / 2, 0)
    if spine and (title or bands):
        out += spine_print(w, d, h, title, bands, gold, wide=wide)
    if frame:
        out += gilt_frame(w, d, h + 0.0015, corners=frame == "rich", mat=gold)
    return out if spine else at(out, turn=180)


# ---- the list ----------------------------------------------------------------------------------------------------------

@cached
def gilding(color, cloth, gone=0.40):
    """Gold stamped into cloth. Where it is rubbed away the cloth shows; nothing is see-through."""
    m = Mat("Gilding" + color + cloth, color, "Satin", 0.44)
    there = _range(m, m.noise((1, 1, 1), 48, 4, 0.7), gone - 0.12, gone, 0.2, 1)
    m.shade = m.ramp(m.noise((1, 1, 1), 14, 5, 0.7), [(0.3, shade(color, -0.25)), (0.55, color), (0.8, shade(color, 0.35))])
    _over(m, _math(m, "SUBTRACT", 1.0, there), cloth)
    m.link(_math(m, "MULTIPLY", there, 0.45), m.b.inputs["Metallic"])
    return m


@cached
def skiver(color="#d8c493"):
    """The thin leather of a label: smooth, finely grained, darker where hands were."""
    m = Mat("Skiver" + color, color, "Satin", 0.55)
    k = _math(m, "ADD", _math(m, "MULTIPLY", m.noise((1, 1, 1), 5, 5, 0.65), 0.7), _math(m, "MULTIPLY", m.noise((1, 1, 1), 38, 4, 0.7), 0.3))
    m.paint(m.ramp(k, [(0.32, shade(color, -0.30)), (0.46, shade(color, -0.08)), (0.56, color), (0.72, shade(color, 0.25))]))
    return m.bump(m.noise((1, 1, 1), 70, 3, 0.6), 0.15, 0.004)


def _area(p, mat):
    """A filled flat shape [(x, y), ...]."""
    p = p[:-1] if tuple(p[0]) == tuple(p[-1]) else p
    return mesh("Area", [(x, y, 0) for x, y in p], [tuple(range(len(p)))], mat, smooth=False)


def _bar(x0, x1, y0, y1, mat):
    return _area([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], mat)


def _word(words, x, y, high, wide, mat, font=SERIF, narrow=1.0):
    """Flat print, its letters exactly this high and no wider than this, centred on (x, y). narrow: a slimmer cut of the letters."""
    o = text(words, 1.0, mat, (0, 0, 0), "top", font, 0.0)
    a = np.array([v.co for v in o.data.vertices])[:, :2]
    lo, hi = a.min(0), a.max(0)
    k = high / (hi[1] - lo[1])
    kx = min(k * narrow, wide / (hi[0] - lo[0]))
    for v in o.data.vertices:
        v.co = (x + (v.co.x - (lo[0] + hi[0]) / 2) * kx, y + (v.co.y - (lo[1] + hi[1]) / 2) * k, 0)
    return o


def pressed(case, w, d, h, spine=(), cover=()):
    """Presses flat prints into the spine (their Y is its height) and the cover of a case; later ones lie over earlier ones.

    Cloth and gold become one closed skin that is cut along their outlines. Sheets lying in front of the cloth would hide
    pieces of it from the game's photographer, who leaves those out, and then holes show between the letters.
    """
    mats, case = [case.data.materials[0]], to_mesh(case)
    m = case.data
    v, f, kind, normal = [tuple(q.co) for q in m.vertices], [], [], []
    corner = [tuple(q.vector) for q in m.corner_normals]
    strips, top = {}, []
    for p in m.polygons:
        q, n = np.array([v[i] for i in p.vertices]), [corner[i] for i in p.loop_indices]
        lo, hi = q.min(0), q.max(0)
        if len(spine) and hi[0] - lo[0] > 0.9 * w and hi[1] < -d / 2 + 0.09 and p.normal.y < -0.5 and lo[2] > 0.014 and hi[2] < h - 0.014:
            strips.update({round(float(a[2]), 5): (a[1], b[1], b[2]) for a, b in zip(q, n)})
            ends = lo[0], hi[0]
        elif len(cover) and hi[0] - lo[0] > 0.9 * w and hi[1] - lo[1] > 0.9 * (d - 0.3) and p.normal.z > 0.99 and lo[2] > h - 1e-3:
            top = [lo[0], hi[0], lo[1], hi[1]]
        else:
            f.append(tuple(p.vertices)); kind.append(0); normal += n

    def inlay(prints, x0, x1, y0, y1, lines, place):
        points, edges, faces, owner = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], [], [(0, 1, 2, 3)], [0]
        for q in lines:
            edges.append((len(points), len(points) + 1)); points += [(x0, q), (x1, q)]
        for o in prints:
            mat = o.data.materials[0]
            if mat not in mats:
                mats.append(mat)
            a = np.array([o.matrix_world @ q.co for q in o.data.vertices])[:, :2].clip((x0, y0), (x1, y1))
            for p in o.data.polygons:
                faces.append(tuple(len(points) + i for i in p.vertices)); owner.append(mats.index(mat))
            points += [tuple(q) for q in a]
        points, _, tris, _, _, whose = delaunay_2d_cdt([Vector(q) for q in points], edges, faces, 1, 1e-5)
        k = len(v)
        both = [place(q.x, q.y) for q in points]
        v.extend(q for q, _ in both)
        for t, who in zip(tris, whose):
            f.append(tuple(k + i for i in t)); kind.append(owner[max(who)]); normal.extend(both[i][1] for i in t)
    if strips:
        z, a = np.array(sorted(strips)), np.array([strips[q] for q in sorted(strips)])
        on = lambda x, q: ((x, *(float(np.interp(q, z, a[:, 0])), q)), (0, float(np.interp(q, z, a[:, 1])), float(np.interp(q, z, a[:, 2]))))
        inlay(spine, *ends, z[0], z[-1], z[1:-1], on)
    if top:
        inlay(cover, *top, [], lambda x, y: ((x, y, h), (0, 0, 1)))
    new = bpy.data.meshes.new("Case")
    new.from_pydata(v, [], f)
    for q in mats:
        new.materials.append(q)
    new.polygons.foreach_set("material_index", kind)
    new.polygons.foreach_set("use_smooth", [True] * len(f))
    new.normals_split_custom_set(normal)
    case.data = new
    for o in (*spine, *cover):
        bpy.data.objects.remove(o)
    return case


def _emblem(words, side, ink, lines, panel=None, above=None):
    """The sign on a cover, turned on its side."""
    a, b = 1.0, 0.62
    out = [_area(_box_line(-a, a, -b, b, 0.17), panel)] if panel else []
    out += [strokes([_box_line(-a, a, -b, b, 0.17)], 0.024 if panel else 0.018, lines), strokes([_box_line(-a + 0.045, a - 0.045, -b + 0.045, b - 0.045, 0.165)], 0.009, ink if panel else lines)]
    if above:
        out += [_word(above, 0, 0.34, 0.14, 1.45, ink, narrow=0.95), _bar(-0.5, 0.5, 0.195, 0.207, ink), _word(words, 0, -0.17, 0.52, 1.5, ink)]
    else:
        out.append(_word(words, 0, 0, 0.60, 1.5, ink))
    return at(out, side * 1.02, 0.09, 0, -90 * side)


def dictionary(side=1, w=4.37, d=3.06, h=0.65):
    """The red one: gilt frame, A-Z on its cover, its title towards the middle of the arena (side=1: to the right)."""
    red = "#642619"
    gold = gilding("#b48a5c", red)
    out = hardback(w, d, h, red, bands=None, wear=0.4, seed=5)
    s = lambda x0, x1: _bar(min(side * x0, side * x1), max(side * x0, side * x1), 0, h, gold)
    spine = [s(2.055, 2.085), s(1.985, 2.015), s(-1.985, -2.015), s(-2.055, -2.085), s(-0.62, -0.65), s(-0.69, -0.72), _word("DICTIONARY", side * 0.90, h / 2, 0.29, 1.94, gold)]
    out[0] = pressed(out[0], w, d, h, spine, gilt_frame(w, d, 0, mat=gold) + _emblem("A\u2013Z", side, gold, gold))
    return out


def encyclopedia(letters, volume, side=1, cover=False, seed=1, w=4.37, d=3.08, h=0.65):
    """One volume of the set in navy cloth: the title, and its letters on a pale leather label, towards the middle of the arena."""
    navy = "#15223c"
    gold, dark, pale = gilding("#c79a58", navy), ink("#121722", 0.75), skiver("#c4aa76")
    out = hardback(w, d, h, navy, bands=None, wear=0.35, seed=seed)
    s = lambda x0, x1, y0=0, y1=h, mat=gold: _bar(min(side * x0, side * x1), max(side * x0, side * x1), y0, y1, mat)
    x0, x1 = 1.27, 2.0
    spine = [s(2.065, 2.10), s(x0, x1), *(s(x0 + q, x1 - q, 0.05 + q, h - 0.05 - q, m) for q, m in ((0.022, dark), (0.030, pale)))]
    spine += [_word(letters, side * (x0 + x1) / 2, h / 2, 0.39 if "J" in letters else 0.36, 0.54, dark)]
    spine += [_word("ENCYCLOPEDIA", side * 0.56, h / 2, 0.20, 1.23, gold)] + [s(-0.055, 1.175, q, q + 0.014) for q in (0.135, h - 0.149)]
    spine += [s(-0.19, -0.15), s(-0.225, -0.213), s(-2.065, -2.10), s(-2.028, -2.040), _word("VOL. %d" % volume, side * -1.12, h / 2, 0.19, 1.0, gold)]
    out[0] = pressed(out[0], w, d, h, spine, gilt_frame(w, d, 0, mat=gold) + _emblem(letters, side, dark, gold, pale, "ENCYCLOPEDIA") if cover else ())
    return out


def dictionary_stack(side=1):
    """4.4 x 3.1 x 1.3, spines to the player. Left in zone 5 (side=1) the dictionary on volume A, right (side=-1) volume J-K on W-Z."""
    sink = 0.004  # The top book is this much thicker and rests in the cloth of the lower one, so that no light shows between them.
    low = encyclopedia("A", 1, 1, seed=2) if side > 0 else encyclopedia("W\u2013Z", 21, -1, seed=3)
    top = dictionary(1, h=0.65 + sink) if side > 0 else encyclopedia("J\u2013K", 11, -1, True, 5, d=3.06, h=0.65 + sink)
    return at(low, 0.015, 0, 0) + at(top, -0.012, 0.01, 0.65 - sink, 0.25)


PITCH, WIRE = 0.18, 0.010  # How every small pad and sketchbook is bound: a pair of wires 0.1 cm thick every 0.9 cm.


def wire_binding(w, y, h, lift=0.045, reach=0.13):
    """Double wire along the front edge (Y = y) of a pad of height h, around both covers; every pair ends in a dark slot."""
    mat, count, thick, gap = steel("#4d4844", 0.34), round(w / PITCH), WIRE, 0.05
    out = []
    for i in range(count):
        x = -w / 2 + w * (i + 0.5) / count
        for k in (-1, 1):
            q = x + k * gap / 2
            pts = [(x + k * gap * 0.32, y + reach, h - 0.03), (x + k * gap * 0.36, y + reach - 0.004, h + lift * 0.7), (q, y + reach * 0.62, h + lift), (q, y + reach * 0.1, h + lift * 0.9), (q, y - 0.045, h + lift * 0.2), (q, y - 0.062, h * 0.72), (q, y - 0.062, h * 0.35), (q, y - 0.040, 0.012), (q, y + 0.03, 0.004)]
            out.append(wire(pts, thick, mat, resolution=3))
        out.append(mesh("Slot", [(x + sx * 0.040, y + reach + sy, h + 0.0015) for sx, sy in ((-1, -0.024), (1, -0.024), (1, 0.03), (-1, 0.03))], [(0, 1, 2, 3)], Mat("Slot", "#1d1714", "Matte"), smooth=False))
    return out


def sketchbook(words, w=4.15, d=2.9, h=0.44, seed=1):
    """A kraft sketchbook with a double wire along its front and a framed label."""
    t = 0.032
    out = [soft_box(-w / 2, w / 2, -d / 2, d / 2, z, z + t, kraft(), 0.010, 2, "Cover") for z in (0, h - t)]
    out.append(block(w - 0.07, d - 0.09, t, h - t, leaves("#b3a28a", "#897762"), seed, hollow=0.0))
    out += wire_binding(w - 0.12, -d / 2, h)
    return out + label(words, 2.0, 1.36, -0.02 * seed, 0.18, h, 0.6 * (-1) ** seed)


def terrace():
    """8.4 x 2.9 x 1.4, front edge at Y = -0.85. Two piles: a sketchbook on two hardbacks with their pages to the front."""
    out = []
    for x, words, a, b, s in ((-2.1, "SKETCH", "#94501f", "#2c5a3c", 1), (2.1, "ART", "#23505e", "#46345f", 2)):
        rng = random.Random(s)
        low = hardback(4.17, 2.88, 0.47, b, spine=False, wear=0.6, seed=s + 10)
        mid = hardback(4.12, 2.86, 0.49, a, spine=False, wear=0.6, seed=s + 20)
        top = sketchbook(words, 4.10, 2.82, 0.44, s)
        out += at(low, x, 0.6, 0, rng.uniform(-0.2, 0.2)) + at(mid, x + 0.01, 0.6, 0.47, -0.3) + at(top, x - 0.01, 0.6, 0.96, 0.25)
    return out


def _sheet_metal(cells, mat, thick=0.012, bevel=0.006):
    """Bent sheet from a grid of points; cells left out of the list become holes. cells: ((i, j) -> point, ni, nj, holes)."""
    f, ni, nj, holes = cells
    v = [f(i, j) for i in range(ni) for j in range(nj)]
    q = [(i * nj + j, (i + 1) * nj + j, (i + 1) * nj + j + 1, i * nj + j + 1) for i in range(ni - 1) for j in range(nj - 1) if (i, j) not in holes]
    o = mesh("Sheet", v, q, mat)
    o.modifiers.new("Smooth", "SUBSURF").render_levels = 2
    o.modifiers["Smooth"].levels = 2
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = thick, 0
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = bevel, 2, "ANGLE", math.radians(50)
    return o


def clip(wide, long):
    """The spring clip of a clipboard, at the left end of a board: its hinge along Y at X = 0, its jaw at X = long, on Z = 0."""
    m = brushed()
    y = wide / 2
    out = [soft_box(-0.05, long * 0.62, -y * 0.92, y * 0.92, 0, 0.016, m, 0.007, 2, "Plate")]
    # The jaw plate: up from the hinge, over, and down to a lip that bites on the board.
    line = [(-0.075, 0.030), (-0.085, 0.085), (-0.045, 0.130), (0.02, 0.146), (0.10, 0.148), (0.20, 0.140), (0.30, 0.122), (0.40, 0.088), (0.47, 0.050), (0.51, 0.022), (0.545, 0.016), (0.58, 0.028)]
    ys = [-1, -0.965, -0.85, -0.50, -0.20, 0.20, 0.50, 0.85, 0.965, 1]
    k = long / 0.58

    def spot(i, j):
        x, z = line[i]
        e = abs(ys[j])
        round_ = 0.10 * max(0, (e - 0.8) / 0.2) ** 2 if i > 6 else 0
        return ((x - round_ * (i - 6) / 5) * k, ys[j] * y, z * (1 if e < 0.99 else 0.94))
    out.append(_sheet_metal((spot, len(line), len(ys), {(4, 4), (5, 4)}), m))
    # Its hinge pin, the coil spring under the window and the bent wire lever.
    pin = steel("#8f8b84", 0.3)
    out.append(cylinder(0.034, -y * 1.04, y * 1.04, pin, (-0.055 * k, 0.075), 20, bevel=0.008, axis="Y"))
    out.append(wire([(0.17 + math.cos(a) * 0.045, y * (-0.17 + 0.34 * i / 80), 0.075 + math.sin(a) * 0.045) for i, a in enumerate(np.linspace(0, 9 * math.tau, 81))], 0.010, pin, resolution=2))
    for s in (-1, 1):
        out.append(cylinder(0.030, 0.010, 0.026, pin, (0.30 * k, s * y * 0.80), 20, bevel=0.007))
    half = [(-0.055, 1.05, 0.075), (-0.05, 1.05, 0.13), (0.06, 1.02, 0.172), (0.22, 0.94, 0.165), (0.285, 0.86, 0.158), (0.30, 0.66, 0.152), (0.30, 0.3, 0.150)]
    out.append(wire([(a * k, b * y, z) for a, b, z in half] + [(a * k, -b * y, z) for a, b, z in half[::-1]], 0.017, pin, resolution=5))
    return out


def _round_board(x0, x1, y0, y1, z0, z1, r, mat, edge=None, bevel=0.018, n=8):
    """A flat board with rounded corners."""
    p = [(cx + math.cos(a) * r, cy + math.sin(a) * r) for cx, cy, s in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 1), (x0 + r, y0 + r, 2), (x1 - r, y0 + r, 3)) for a in np.linspace(s * math.pi / 2, (s + 1) * math.pi / 2, n + 1)]
    k = len(p)
    o = mesh("Board", [(x, y, z) for z in (z0, z1) for x, y in p], [tuple(range(k)), tuple(range(k, 2 * k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)], mat, bevel, 3)
    if edge:
        o.data.materials.append(edge.m)
        for f in o.data.polygons:
            f.material_index = int(abs(f.normal.z) < 0.5)
    o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def bridge():
    """8.4 x 4.6 x 1.4, front edge at Y = -0.8. A legal size clipboard (36 x 23 cm) across two piles of three books (21 x 15) that lie deep side back, open in the middle."""
    left = [("#1b2b47", dict(title="TALES", bands="rich"), 0.46), ("#2c4729", dict(spine=False), 0.42), ("#74201d", dict(bands="rich"), 0.49)]
    right = [("#24463a", dict(spine=False), 0.44), ("#5e2120", dict(spine=False), 0.46), ("#511a24", dict(spine=False), 0.47)]
    out = []
    for x, pile, dx in ((-2.72, left, (0.0, 0.03, -0.01)), (2.72, right, (0.0, -0.03, 0.01))):
        z = 0
        for i, (c, how, h) in enumerate(pile):
            out += at(hardback((4.2, 4.1, 4.16)[i], 2.94, h, c, wear=0.4, seed=i + 7, gold=foil("#d0a052", 0.36), **how), x + dx[i], 1.36, z, math.copysign(90, x) + (0.3, -0.5, 0.2)[i])  # Spines look outwards.
            z += h
    m = board_wood("#8f653f", wide=3.6, contrast=0.6)
    out.append(_round_board(-3.05, 4.2, -0.8, 3.8, 1.31, 1.4, 0.26, m, None, 0.022))
    return out + at(clip(2.2, 0.70), -2.90, 1.5, 1.4)


def textbooks(w=16.0, d=7.4, h=1.2):
    """A walkable terrace: three columns and two rows of piles of two textbooks. Front edge at Y = -d / 2."""
    rng = random.Random(8)
    front = [(("slate", "HISTORY", "double"), ("stone", None, None)), (("wine", None, None), ("sage", "SCIENCE", "fine")), (("ochre", "STORIES", "rich"), ("slate", None, None))]
    back = [(("sage", None, None), ("wine", "MATHS", "double")), (("slate", None, None), ("ochre", "NATURE", "double")), (("stone", None, None), ("brown", "ATLAS", "fine"))]
    out = []
    cw, cd = w / 3, d / 2
    for row, (piles, y) in enumerate(((front, -d / 4), (back, d / 4))):
        for i, pile in enumerate(piles):
            for j, (c, title, bands) in enumerate(pile):
                bw, bd = cw - 0.05 - (0.05 if j == 0 else 0), cd - 0.04 - (0.03 if j == 0 else 0)
                one = hardback(bw, bd, h / 2, c, title, title is not None, bands, 0.65, 10 * row + 3 * i + j, "plain" if j and (row + i) % 3 == 0 else None, wide=1.9)
                if j and (row, i) in ((0, 1), (1, 2)):
                    one += _tag(1.5, 0.9, h / 2, 0.25)
                out += at(one, -w / 2 + cw * (i + 0.5) + rng.uniform(-0.012, 0.012), y, h / 2 * j, rng.uniform(-0.25, 0.25))
    return out


def _tag(w, d, z, y):
    """A plain school label with ruled lines."""
    red, blue = Mat("TagLine", "#a4483e", "Matte"), Mat("TagRule", "#7d8a98", "Matte")
    a, b = w / 2 - 0.06, d / 2 - 0.06
    out = [soft_box(-w / 2, w / 2, -d / 2, d / 2, 0, 0.006, tooth("#cbbd9f", 0.15, 50), 0.002, 1, "Tag"), strokes([_box_line(-a, a, -b, b, 0.09)], 0.016, red, 0.0075), strokes([[(-a + 0.2, q), (a - 0.2, q)] for q in (0.12, -0.08, -0.24)], 0.008, blue, 0.0075)]
    return at(out, 0, y, z, 0.8)


def pad(w, d, h, slope=0.0, seed=1):
    """A lined pad with double wire along the back, its top at Z = h. slope: its left end is cut to lie on a table that rises like this."""
    rng = random.Random(seed)
    lean = lambda z: (h - z) / math.tan(math.radians(slope)) if slope else 0
    t, layers = 0.035, 6
    y0, y1 = -d / 2, d / 2

    def leaf(z0, z1, mat, inset, r=0.09):
        j = [rng.uniform(0, 0.010) for _ in range(4)]
        a0, a1, b0, b1 = -w / 2 + inset + (0 if not slope else rng.uniform(0, 0.01)), w / 2 - inset - j[1], y0 + inset + j[2], y1 - inset - j[3]
        v = []
        for z in (z0, z1):
            for cx, cy, s in ((a1 - r, b1 - r, 0), (a0 + r, b1 - r, 1), (a0 + r, b0 + r, 2), (a1 - r, b0 + r, 3)):
                for q in np.linspace(s * math.pi / 2, (s + 1) * math.pi / 2, 6):
                    x = cx + math.cos(q) * r
                    v.append((max(x, x + (lean(z) if s in (1, 2) else 0)), cy + math.sin(q) * r, z))
        k = len(v) // 2
        return mesh("Leaf", v, [tuple(range(k)), tuple(range(k, 2 * k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)], mat, smooth=False)
    out = [leaf(0, t, kraft("#8d6238"), 0.0)]
    edge = leaves("#c3b59b", "#998970")
    for i in range(layers):
        a, b = t + (h - t) * i / layers, t + (h - t) * (i + 1) / layers
        out.append(leaf(a + 0.002, b - 0.001 if i < layers - 1 else b, edge if i < layers - 1 else tooth("#cfc7b6", 0.16, 46), 0.028))
    step = cm(0.87)  # As on the pages of the big notebooks behind it.
    xs = [x for x in np.arange(-w / 2 + 0.38, w / 2 - 0.28, step)]
    out.append(strokes([[(x, y0 + 0.10), (x, y1 - 0.42)] for x in xs], 0.010, Mat("Rule", "#6d8aa8", "Matte", 0.9), h + 0.0012))
    # The wire: it stands up behind the edge, comes over and ends in a slot in the paper.
    m, count, dark = steel("#5d524a", 0.33), round((w - 0.26) / PITCH), Mat("Slot", "#2a2420", "Matte")
    for i in range(count):
        x = -w / 2 + 0.13 + (w - 0.26) * (i + 0.5) / count
        for k in (-1, 1):
            q = x + k * 0.025
            low = -min(h * 0.9, max(0, (w / 2 + q) * math.tan(math.radians(slope)) - 0.03)) if slope else -h * 0.8
            pts = [(x + k * 0.016, y1 - 0.16, h - 0.02), (x + k * 0.018, y1 - 0.16, h + 0.045), (q, y1 - 0.11, h + 0.090), (q, y1 - 0.03, h + 0.095), (q, y1 + 0.04, h + 0.055), (q, y1 + 0.07, h + low * 0.4), (q, y1 + 0.05, h + low)]
            out.append(wire(pts, WIRE, m, resolution=3))
        out.append(mesh("Slot", [(x + a * 0.040, y1 - 0.16 + b, h + 0.0014) for a, b in ((-1, -0.028), (1, -0.028), (1, 0.030), (-1, 0.030))], [(0, 1, 2, 3)], dark, smooth=False))
    return out


def pad_ramp(run=5.0, rise=1.2, d=7.4):
    """Two lined pads, one behind the other, leaning. Their top is a straight line from 0 at X = -run / 2 to rise at X = run / 2."""
    slope, long, h = math.degrees(math.atan2(rise, run)), math.hypot(run, rise), 0.26
    out = []
    for i, y in enumerate((-d / 4, d / 4)):
        one = at(pad(long, d / 2 - 0.10, h, slope, 3 + i), 0, 0, -h)
        out += at(one, 0, y - 0.03, rise / 2, roll=-slope)
    return out


def open_sketchbook(w=11.0, d=7.0, h=0.36):
    """A big black sketchbook, open in the middle. Its paper is at h and dips a little into the fold."""
    skin, base = leather(), 0.062
    out = []
    for s in (-1, 1):
        out.append(_round_board(min(0.14 * s, s * w / 2), max(0.14 * s, s * w / 2), -d / 2, d / 2, 0, base, 0.13, skin, None, 0.02))
    out.append(soft_box(-0.21, 0.21, -d / 2 + 0.005, d / 2 - 0.005, 0, 0.04, skin, 0.018, 3, "Spine"))
    edge = leaves("#b7a78a", "#8b7b61")
    sheet = tooth("#d6cdbb", 0.75, 19)
    rng = random.Random(6)
    x1, y, r, layers = w / 2 - 0.11, d / 2 - 0.09, 0.16, 8
    # Heights across one half, from the fold outwards: the paper rises steeply out of the fold and then lies flat.
    xs = np.concatenate([np.linspace(0, 0.5, 9), np.linspace(0.6, 1.6, 9), np.linspace(1.9, x1 - r, 10)])
    top = lambda x: h - 0.08 * math.exp(-(x / 0.42) ** 1.25) - 0.012 * max(0, (x - x1 + 0.5) / 0.5) ** 2
    low = lambda x: base + 0.105 * math.exp(-(x / 0.24) ** 1.6)
    for s in (-1, 1):
        for i in range(layers):
            last = i == layers - 1
            j, jy = rng.uniform(-0.010, 0.010) + 0.05 * (1 - i / layers) ** 2 * 0.6, rng.uniform(-0.009, 0.009)
            ring = [(x, -y - jy) for x in xs] + [(x1 + j - r + math.sin(a) * r, -y - jy + r - math.cos(a) * r) for a in np.linspace(0.2, math.pi / 2, 6)]
            ring += [(px, -py) for px, py in ring[::-1]]
            v = []
            for k in (i / layers, (i + 1) / layers - (0 if last else 0.008)):
                v += [(s * px, py, low(px) + (top(px) - low(px)) * k) for px, py in ring]
            n = len(ring)
            f = [(a, (a + 1) % n, n + (a + 1) % n, n + a) for a in range(n)]
            f += [(n + a, n + a + 1, 2 * n - 2 - a, 2 * n - 1 - a) for a in range(n // 2 - 1)]
            o = mesh("Leaves", v, f, edge, smooth=False)
            if last:
                o.data.materials.append(sheet.m)
                for q in o.data.polygons:
                    if q.normal.z > 0.5:
                        q.material_index, q.use_smooth = 1, True
            out.append(o)
    # The sewn head: a red and white band just inside the fold, and the thread that comes up between the pages.
    red, white = Mat("BandRed", "#5a1f25", "Matte"), Mat("BandWhite", "#a8977f", "Matte")
    for i in range(13):
        x = -0.13 + 0.26 * i / 12
        z = low(abs(x)) - 0.014
        out.append(cylinder(0.0145, -y - 0.012, -y + 0.05, red if i % 2 else white, (x, z), 10, bevel=0.003, axis="Y"))
    out.append(strokes([[(0, a), (0, a + 0.75)] for a in np.arange(-y + 0.35, y - 0.6, 1.35)], 0.011, white, top(0) + 0.004))
    return out


def _sketch():
    """A child's pencil drawing of a house, a tree, a cat and the sun, about 5 x 3.4."""
    p = [[(-1.0, -1.1), (-1.02, 0.3), (0.72, 0.33), (0.74, -1.12), (-1.0, -1.1)], [(-1.25, 0.28), (-0.15, 1.25), (0.98, 0.30), (-1.25, 0.28)], [(-0.38, -1.1), (-0.40, -0.32), (0.04, -0.30), (0.05, -1.1)], [(-0.04, -0.72), (-0.08, -0.70), (-0.05, -0.67)],
         [(-0.84, -0.36), (-0.84, 0.08), (-0.52, 0.09), (-0.51, -0.35), (-0.84, -0.36)], [(-0.68, 0.08), (-0.67, -0.35)], [(-0.84, -0.14), (-0.51, -0.13)], [(0.24, -0.36), (0.23, 0.09), (0.56, 0.08), (0.57, -0.36), (0.24, -0.36)], [(0.40, 0.08), (0.40, -0.36)], [(0.23, -0.14), (0.57, -0.14)],
         [(0.42, 0.78), (0.42, 1.18), (0.66, 1.18), (0.66, 0.58)], [(-2.5, -1.13), (-1.4, -1.07), (0.2, -1.12), (1.6, -1.06), (2.5, -1.12)]]
    soft = [_spiral(0.60, 1.42, 0.14, 270, 1.3), _spiral(0.82, 1.66, 0.12, 250, 1.2), [(1.50, -1.08), (1.56, -0.5), (1.50, 0.0)], [(1.78, -1.08), (1.72, -0.5), (1.80, 0.0)]]
    soft += [[(1.65 + math.cos(a) * (0.52 + 0.09 * math.sin(6 * a)), 0.45 + math.sin(a) * (0.50 + 0.09 * math.sin(6 * a))) for a in np.linspace(0.3, 0.3 + math.tau, 40)]]
    soft += [[(-2.0 + math.cos(a) * 0.30, 1.05 + math.sin(a) * 0.30) for a in np.linspace(0, math.tau * 1.05, 24)]]
    p += [[(-2.0 + math.cos(a) * 0.38, 1.05 + math.sin(a) * 0.38), (-2.0 + math.cos(a + .05) * 0.56, 1.05 + math.sin(a + .05) * 0.56)] for a in np.linspace(0, math.tau, 10)[:-1]]
    # The cat.
    soft += [[(-2.02 + math.cos(a) * 0.22, -0.48 + math.sin(a) * 0.18) for a in np.linspace(0, math.tau, 20)], [(-1.95, -0.66), (-1.62, -0.66), (-1.50, -0.80), (-1.52, -1.08)], [(-2.10, -0.65), (-2.12, -0.9), (-2.10, -1.10)], [(-1.52, -0.75), (-1.32, -0.55), (-1.36, -0.32)]]
    p += [[(-2.20, -0.38), (-2.18, -0.16), (-2.06, -0.31)], [(-1.98, -0.31), (-1.86, -0.17), (-1.84, -0.38)], [(-2.10, -0.45), (-2.10, -0.42)], [(-1.95, -0.45), (-1.95, -0.42)], [(-2.04, -0.54), (-2.0, -0.54)]]
    hatch = [[(-1.05 + 0.13 * i, 0.32 + 0.03 * (i % 2)), (-1.05 + 0.13 * i + 0.30, min(1.18, 0.32 + 0.30 + 0.06 * (i % 3)))] for i in range(12)]
    # A child's hand is not steady, and goes over some lines twice.
    rng = random.Random(9)

    def shaky(line, by=0.014):
        q = []
        for a, b in zip(line[:-1], line[1:]):
            k = max(1, int(math.dist(a, b) / 0.22))
            q += [(a[0] + (b[0] - a[0]) * i / k + rng.gauss(0, by), a[1] + (b[1] - a[1]) * i / k + rng.gauss(0, by)) for i in range(k)]
        return q + [line[-1]]
    p = [shaky(l) for l in p] + [[(x + 0.025, y + 0.015) for x, y in shaky(l, 0.02)] for l in p if rng.random() < 0.4]
    return p, soft, hatch


def _flat_sheet(w, d, mat, curl=0.03, seed=1):
    """A sheet of paper that does not lie quite flat."""
    rng = random.Random(seed)
    a, b, n, k = rng.uniform(0, 6), rng.uniform(0, 6), 24, 16
    spot = lambda u, v: 0.001 + 0.003 * (1 + math.sin(3 * u + a) * math.cos(2.4 * v + b)) + curl * max(0, (abs(u) + abs(v) - 1.72) / 0.28) ** 2 * (1 if v > 0 else 0.4)
    v = [(w / 2 * u, d / 2 * q, spot(u, q)) for u in np.linspace(-1, 1, n) for q in np.linspace(-1, 1, k)]
    o = mesh("Paper", v, [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(n - 1) for j in range(k - 1)], mat)
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = 0.004, 1
    return o


@cached
def masking(color="#c9ae78"):
    """Masking tape: thin crinkled paper that lets a little of the ground through."""
    m = Mat("Masking" + color, color, "Satin", 0.6).mottle(0.06, 5)
    m.b.inputs["Alpha"].default_value = 0.88
    return m.bump(m.noise((10, 1, 1), 6, 4, 0.7), 0.35, 0.008)


def tape(long, wide, mat=None, seed=1):
    """A torn strip of tape along X."""
    rng = random.Random(seed)
    n = 9
    end = [[(s * long / 2 + rng.uniform(-0.022, 0.022), -wide / 2 + wide * i / (n - 1)) for i in range(n)] for s in (-1, 1)]
    v = [(x, y, z) for z in (0.0, 0.006) for e in end for x, y in e]
    f = [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)] + [(2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1) for i in range(n - 1)]
    f += [(0, n, 3 * n, 2 * n), (n - 1, 2 * n - 1, 4 * n - 1, 3 * n - 1)]
    return mesh("Tape", v, f, mat or masking(), smooth=False)


PAINTS = ("#3f6f9c", "#a83c36", "#c4922f", "#4d7f48", "#6d4a88", "#c26a86", "#d8d0c2")


@cached
def easel_wood(color, a=2.15, b=1.62):
    """Plywood that was painted on for years. Around the place of the paper (2a x 2b) the brushes ran over its edge."""
    m = Photo("Easel", "plywood", color, 6.5, 1.05, 0.10, 0.8, 90, "Satin", 0.07, sat=0.7)
    _place(m, "Easel")
    c = m.node("ShaderNodeSeparateXYZ")
    m.link(m.node("ShaderNodeTexCoord").outputs["Object"], c.inputs[0])
    out = _math(m, "MAXIMUM", _math(m, "SUBTRACT", _math(m, "ABSOLUTE", c.outputs[0]), a), _math(m, "SUBTRACT", _math(m, "ABSOLUTE", c.outputs[1]), b))
    near = _math(m, "MULTIPLY", _range(m, out, 0.0, 0.03), _range(m, out, 0.05, 0.85, 1, 0))
    _over(m, _range(m, m.noise((1, 1, 1), 0.8, 6, 0.7), 0.5, 0.75, 0, 0.35), "#6d4a2c")
    for i, p in enumerate(PAINTS):
        def cloud(scale, size, *how):
            n = m.node("ShaderNodeTexNoise")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value, n.inputs["Distortion"].default_value = size, *how
            g = m.node("ShaderNodeMapping")
            g.inputs["Scale"].default_value, g.inputs["Location"].default_value = scale, (3.7 * i + size, 1.9 * i, 5.3 * i)
            m.link(m.node("ShaderNodeTexCoord").outputs["Object"], g.inputs["Vector"]); m.link(g.outputs[0], n.inputs["Vector"])
            return n.outputs["Fac"]
        dry = _range(m, cloud((1, 6, 6), 5, 4, 0.8, 0.3), 0.30, 0.50, 0.25, 0.92)  # Thin paint sits on the grain.
        swipe = _math(m, "ADD", cloud((1.0, 1.5, 1), 1.25, 4, 0.55, 0.7), _math(m, "MULTIPLY", near, 0.155))
        drop = _math(m, "ADD", cloud((1, 1, 1), 4.6, 1.5, 0.4, 0.2), _math(m, "MULTIPLY", near, 0.03))
        _over(m, _math(m, "MULTIPLY", _range(m, swipe, 0.735, 0.76), dry), p)
        _over(m, _range(m, drop, 0.755, 0.765, 0, 0.92), shade(p, -0.1))
    return m


def drawing_board(run=7.0, drop=3.2, d=7.4, style="clip"):
    """A plywood board as a slide. Its top falls in a straight line from drop at X = -run / 2 to 0 at X = run / 2."""
    a, long, t, r = math.atan2(drop, run), math.hypot(run, drop), 0.18, 0.16
    # In the board's own frame the top is Z = 0; its lower end is cut so that it lies flat on the table.
    face = board_wood("#b58a58", "plywood", 6.5, 90, 0.8, 0.8) if style == "clip" else easel_wood("#a98152")
    n, k = 7, long / 2
    ring = lambda z, e: [(x, y) for cx, cy, s in ((k - r, d / 2 - r, 0), (-k + r, d / 2 - r, 1), (-k + r, -d / 2 + r, 2), (k - r, -d / 2 + r, 3)) for x, y in [(cx + math.cos(q) * (r - e) + (min(0, z) / math.tan(a) if s in (0, 3) else 0), cy + math.sin(q) * (r - e)) for q in np.linspace(s * math.pi / 2, (s + 1) * math.pi / 2, n)]]
    levels = [(0, 0.022), (-0.007, 0.007), (-0.022, 0), (-0.09, 0), (-t + 0.022, 0), (-t + 0.007, 0.007), (-t, 0.022)]
    v = [(x, y, z) for z, e in levels for x, y in ring(z, e)]
    m = len(v) // len(levels)
    f = [tuple(range(m)), tuple(range(len(v) - m, len(v)))] + [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i) for j in range(len(levels) - 1) for i in range(m)]
    o = mesh("Board", v, f, face)
    o.data.materials.append(ply_edge().m)
    for q in o.data.polygons:
        q.use_smooth, q.material_index = False, int(abs(q.normal.z) < 0.6)
    out = [o]
    if style == "clip":
        w, high = 5.94, 4.2
        x, y = -k + 0.34 + w / 2, 0.35
        page = [_flat_sheet(w, high, tooth("#e2dac9", 0.22, 40), 0.004)]
        hard, soft, hatch = _sketch()
        lead = graphite()
        big = lambda ls: [[(q[0] * 1.02 + 0.25, q[1] * 1.12 - 0.12) for q in l] for l in ls]
        page += [strokes(big(hard), 0.030, lead, 0.0115, 1), strokes(big(soft), 0.032, lead, 0.0118, 1), strokes(big(hatch), 0.026, graphite("#6a655f", 0.56), 0.0112)]
        for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, -1), (-1, 1))):
            page += at([tape(0.95, 0.36, seed=i)], sx * (w / 2 - 0.10), sy * (high / 2 - 0.10), 0.012, -45 * sx * sy + (4, -6, 3, 5)[i])
        out += at(page, x, y, 0, -0.8) + at(clip(2.1, 0.80), -k + 0.16, y, 0.012)
    else:
        old = masking("#bda070")
        for i, (x, y, l, q) in enumerate(((-2.22, 1.70, 0.95, 43), (2.20, 1.72, 0.52, -48), (-2.25, -1.66, 0.46, -40), (2.20, -1.68, 1.05, 47))):
            out += at([tape(l, 0.36, old, 20 + i)], x, y, 0.001, q)
    return at(out, 0, 0, drop / 2, roll=math.degrees(a))


def small_step(w=2.0, d=7.4, h=0.3):
    """Two slim books, end to end in depth."""
    out = []
    for i, (c, y) in enumerate((("slate", -d / 4), ("rust", d / 4))):
        out += at(hardback(d / 2 - 0.04, w - 0.02, h, c, None, True, "fine", 0.6, 30 + i, "plain"), 0, y, 0, (-90, -89.7)[i])
    return out


def stand():
    """5.3 x 3.3 x 1.0: the two old books under the pencil case (26.5 x 16.3 and 24.5 x 15.5 cm), dark red on olive, pages to the front."""
    low = hardback(5.3, 3.26, 0.5, "#3d4a3c", spine=False, wear=1.4, seed=41, leaf=leaves("#927247", "#735632"))
    top = hardback(4.9, 3.1, 0.5, "#5a2a20", spine=False, wear=1.4, seed=42, leaf=leaves("#9a7a4d", "#795b36"))
    return at(low, 0, 0.05, 0) + at(top, 0.05, 0.06, 0.5, -0.5)  # Between the path and the wall.


def loose(kind=0):
    """Small piles of books for beside the way, each of its own kind."""
    big, small = size("textbook"), size("storybook")
    piles = [  # size, height in cm, colour, title, bands, spine to the front, frame, turn, x, y
        [(big, 3.0, "slate", None, None, False, None, 2, 0, 0), (big, 3.0, "stone", None, None, False, None, -3, -0.08, 0.05)],
        [(big, 2.8, "wine", "NATURE", "double", True, None, -2, 0, 0), (small, 2.4, "sage", None, None, False, None, 5, -0.2, 0.05), (small, 2.0, "ochre", "STORIES", "fine", True, "plain", -7, 0.1, 0)],
        [(big, 3.2, "forest", None, None, False, None, 1.5, 0, 0), (big, 2.6, "rust", "SCIENCE", "double", True, None, -4, 0.1, 0), (small, 2.2, "slate", "TALES", "rich", True, None, 6, -0.3, 0.1), (small, 1.8, "stone", None, None, False, "plain", -9, 0.1, 0)],
        [(small, 2.6, "plum", "POEMS", "double", True, None, 3, 0, 0), (small, 2.2, "rust", None, None, False, "rich", -8, 0.06, 0.04)],
    ]
    out, z = [], 0.0
    for i, ((a, b, _), h, c, title, bands, front, frame, turn, x, y) in enumerate(piles[kind]):
        k = cm(h)
        out += at(hardback(a, b, k, c, title, front, bands, 0.75, 50 + 7 * kind + i, frame), x, y, z, turn)
        z += k
    if kind == 0:  # The crayon box looks to the left, as in zone 1.
        from things_art import crayon_carton  # Here, because that file uses this one's paper.
        out += at(crayon_carton(3), 0.75, 0.25, z, 166)
    return out
