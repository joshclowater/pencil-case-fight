"""The far walls of zone 2 (Cubby), zone 3 (Sill) and zone 4 (ArtTable), rendered from real little scenes.

blender -b --factory-startup -P backdrops_room.py -- Cubby                   the finished picture into Backdrops/
blender -b --factory-startup -P backdrops_room.py -- Cubby look.png 24 16    a look: pixels per unit, samples, and if
                                                                             wanted the left and right edge in units
The pictures in drawings/room come from drawings_room.py. X starts at 0 on the left edge of the picture. The wall or shelf
stands on Z = 0 at Y = 0, which is 3.5 units above the bottom of the picture; the camera looks down 30 degrees.
"""
import math
import random
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402
from kit import Mat, lathe, mesh, plain, wire  # noqa: E402

DRAWINGS = Path(__file__).resolve().parent / "drawings/room"
HIGH, LINE = 12.5, 3.5
WAX = {"red": "#c9483f", "orange": "#dd8640", "yellow": "#e6bd4d", "green": "#6c9c58", "blue": "#5079b0", "purple": "#8a68a6", "pink": "#d57c92", "teal": "#4c9690", "brown": "#8c6248", "sky": "#86b2cf"}


# ---- materials ---------------------------------------------------------------------------------------------------------

def apart(m, scale=(1, 1, 1)):
    """Object coordinates, shifted by a different amount for each object, so that no two boards share their grain."""
    c, r, p = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeObjectInfo"), m.node("ShaderNodeMapping")
    k = m.node("ShaderNodeVectorMath", operation="SCALE")
    k.inputs[0].default_value = (37, 53, 71)
    m.link(r.outputs["Random"], k.inputs["Scale"])
    m.link(k.outputs[0], p.inputs["Location"])
    m.link(c.outputs["Object"], p.inputs["Vector"])
    p.inputs["Scale"].default_value = scale
    return p.outputs["Vector"]


def oak(name, light, dark, along="X", rough=0.5, vary=0.1, pores=0.5):
    """Oiled wood: broad figure, long rings and short dark pores. Every board has its own tone."""
    m = Mat(name, light, "Satin", rough)
    s = {"X": (0.055, 1, 1), "Y": (1, 0.055, 1), "Z": (1, 1, 0.055)}[along]

    def noise(k, detail, distort=0.0, stretch=1.0):
        n = m.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = k, detail, distort
        m.link(apart(m, tuple(v * (stretch if v < 1 else 1) for v in s)), n.inputs["Vector"])
        return n.outputs["Fac"]
    broad, fine, pore = noise(1.5, 2, 0.5), noise(10, 6, 0.2), noise(24, 3)
    rings = m.node("ShaderNodeMath", operation="PINGPONG")
    many = m.node("ShaderNodeMath", operation="MULTIPLY")
    many.inputs[1].default_value = 9
    m.link(broad, many.inputs[0])
    m.link(many.outputs[0], rings.inputs[0])
    rings.inputs[1].default_value = 1
    add = m.node("ShaderNodeMath", operation="MULTIPLY_ADD")
    m.link(rings.outputs[0], add.inputs[0])
    add.inputs[1].default_value = 0.3
    m.link(fine, add.inputs[2])
    color = m.ramp(add.outputs[0], [(0.40, dark), (0.66, light), (0.9, light)])
    mix = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    m.link(m.ramp(pore, [(0.34, "#a9805a"), (0.46, "#ffffff")]), mix.inputs[7])
    m.link(color, mix.inputs[6])
    mix.inputs[0].default_value = pores
    tone = m.node("ShaderNodeHueSaturation")
    r = m.node("ShaderNodeObjectInfo")
    v = m.node("ShaderNodeMapRange")
    v.inputs["To Min"].default_value, v.inputs["To Max"].default_value = 1 - vary, 1 + vary
    m.link(r.outputs["Random"], v.inputs["Value"])
    m.link(v.outputs[0], tone.inputs["Value"])
    m.link(mix.outputs[2], tone.inputs["Color"])
    m.paint(tone.outputs[0])
    return m.bump(fine, 0.12, 0.01)


def painted(name, color, dirt="#d8c7a2", along="X", rough=0.55, amount=0.55, boards=True):
    """Old cream or white paint: brush marks, and the wood just starting to grin through."""
    m = Mat(name, color, "Satin", rough)
    s = {"X": (0.05, 1, 1), "Z": (1, 1, 0.05)}[along]
    n = m.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 11, 7
    m.link(apart(m, s) if boards else m.coords(s), n.inputs["Vector"])
    cloud = m.noise((1, 1, 1), 0.5, 2)
    mix = m.node("ShaderNodeMath", operation="MULTIPLY_ADD")
    m.link(n.outputs["Fac"], mix.inputs[0])
    mix.inputs[1].default_value = amount
    few = m.node("ShaderNodeMath", operation="MULTIPLY")
    few.inputs[1].default_value = 0.35
    m.link(cloud, few.inputs[0])
    m.link(few.outputs[0], mix.inputs[2])
    at = 0.175 + amount * 0.5  # The middle of what the two noises add up to.
    m.paint(m.ramp(mix.outputs[0], [(at - 0.12, dirt), (at + 0.03, color), (1.0, color)]))
    return m.bump(n.outputs["Fac"], 0.12, 0.012)


def milky(name="Milky", color="#f1ede4", alpha=0.17, edge=0.62, rough=0.28):
    """Cheap see-through plastic or glass: clear when seen straight on, whiter towards its edges."""
    m = Mat(name, color, "Satin", rough)
    f = m.node("ShaderNodeLayerWeight")
    f.inputs["Blend"].default_value = 0.35
    r = m.node("ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = alpha, edge
    m.link(f.outputs["Facing"], r.inputs["Value"])
    m.link(r.outputs[0], m.b.inputs["Alpha"])
    m.m.use_backface_culling = False
    return m


def picture(name, rough=0.85):
    """A sheet with one of the drawings on it."""
    m = Mat(name, "#ffffff", "Matte", rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.paint(t.outputs["Color"])
    m.b.inputs["Specular IOR Level"].default_value = 0.2
    m.size = t.image.size[:]
    return m.bump(m.noise((1, 1, 1), 1.6, 3), 0.25, 0.06)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def box(*a, **k):
    """kit.box with its big faces shaded flat; plain smooth shading would draw a false gradient over a whole wall."""
    o = kit.box(*a, **k)
    if o.modifiers:
        o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = False
    else:
        for p in o.data.polygons:
            p.use_smooth = False
    return o


def loft(rings, mat, cap0=False, cap1=False, closed=True, name="Loft"):
    """Skin over a row of rings that all have the same number of points."""
    n = len(rings[0])
    v = [p for r in rings for p in r]
    m = n if closed else n - 1
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(m)]
    f += [tuple(range(n))[::-1]] * cap0 + [tuple(range((len(rings) - 1) * n, len(rings) * n))] * cap1
    return mesh(name, v, f, mat)


def rrect(w, d, r, n=6):
    """A rectangle with round corners, as a ring of points."""
    out = []
    for cx, cy, a in ((w / 2 - r, d / 2 - r, 0), (r - w / 2, d / 2 - r, 90), (r - w / 2, r - d / 2, 180), (w / 2 - r, r - d / 2, 270)):
        out += [(cx + r * math.cos(math.radians(a + 90 * i / n)), cy + r * math.sin(math.radians(a + 90 * i / n))) for i in range(n + 1)]
    return out


def smooth(points, n=8):
    """A smooth closed outline through a few points."""
    p = np.asarray(points, float)
    q = np.vstack([p[-1:], p, p[:2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    return np.vstack([0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2
                             + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)])


def pillow(outline, depth, mat, y=0.0, power=4.0, at=(0, 0)):
    """An outline in X and Z, stuffed towards the player."""
    p = np.asarray(outline, float)
    mid = p.mean(0)
    rings = []
    for s in (1, 0.985, 0.95, 0.9, 0.82, 0.7, 0.5, 0.25, 0.02):
        q = mid + (p - mid) * s
        rings.append([(a + at[0], y - depth * (1 - s ** power) ** (1 / power), b + at[1]) for a, b in q])
    return loft(rings, mat, True, True, name="Pillow")


def star_outline(r, inner=0.5, turn=90, soft=True):
    p = [((r if i % 2 == 0 else r * inner) * math.cos(math.radians(turn + i * 36)), (r if i % 2 == 0 else r * inner) * math.sin(math.radians(turn + i * 36))) for i in range(10)]
    return p if not soft else [tuple(np.array(p[i]) * (1 - t) + np.array(p[(i + 1) % 10]) * t) for i in range(10) for t in (0.06, 0.35, 0.65, 0.94)]


def ball(at, radii, mat, sides=32):
    """An egg shape."""
    r = [[(at[0] + radii[0] * math.sin(b) * math.cos(a), at[1] + radii[1] * math.sin(b) * math.sin(a), at[2] - radii[2] * math.cos(b))
          for a in np.linspace(0, math.tau, sides, endpoint=False)] for b in np.linspace(0.02, math.pi - 0.02, sides // 2)]
    return loft(r, mat, True, True, name="Ball")


def tube(points, thick, mat, resolution=4):
    return wire(points, thick, mat, resolution=resolution)


def stitches(path, mat, thick=0.012, dash=0.09, gap=0.06):
    """Sewing thread along a line of points."""
    p = np.asarray(path, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    on = lambda s: tuple(np.interp(s, d, p[:, i]) for i in range(3))  # noqa: E731
    return [tube([on(s), on(s + dash / 2), on(s + dash)], thick, mat, 1) for s in np.arange(0, d[-1] - dash, dash + gap)]


def proto(objects):
    """Melts parts into one shape that can be put down many times."""
    o = kit.join(objects, "Proto")
    d = o.data
    bpy.data.objects.remove(o)
    return d


def put(shape, at, turn=0.0, tilt=0.0, roll=0.0, size=1.0):
    """Puts a proto somewhere: turn around Z, tilt around X, roll around Y, in degrees."""
    o = bpy.data.objects.new("Put", shape)
    bpy.context.collection.objects.link(o)
    s = size if isinstance(size, tuple) else (size,) * 3
    o.matrix_world = Matrix.Translation(at) @ Euler([math.radians(v) for v in (tilt, roll, turn)], "YXZ").to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
    return o


# ---- things on the shelves ---------------------------------------------------------------------------------------------

class Shop:
    """Makes each kind of thing once, in the colours asked for, and keeps it."""

    def __init__(self):
        self.made = {}
        self.ink = plain("Ink", "#4b423d")
        self.white = plain("White plastic", "#e9e4d8", "Satin", 0.04)
        self.label = plain("Label", "#f1e8d3", "Matte", 0.05)
        self.milky = milky()
        self.rim = milky("Rim", "#f4f0e8", 0.5, 0.85, 0.3)
        self.paper = kit.pages()
        self.steel = kit.metal("Steel", "#c4beb2", 0.35)

    def keep(self, key, build):
        if key not in self.made:
            self.made[key] = proto(build())
        return self.made[key]

    def mat(self, color, finish="Matte", amount=0.1):
        key = ("mat", color, finish)
        if key not in self.made:
            self.made[key] = plain("%s %s" % (color, finish), WAX.get(color, color), finish, amount)
        return self.made[key]

    def crayon(self, color, worn=0):
        """A chunky crayon, 3 high: wax with a paper sleeve and two dark bands."""
        def build():
            wax = Mat("Wax " + color, WAX[color], "Satin", 0.42).mottle(0.12, 5)
            pale = tuple(c * 0.66 + g * 0.34 for c, g in zip([int(WAX[color][i:i + 2], 16) / 255 for i in (1, 3, 5)], (0.95, 0.90, 0.80)))
            sleeve = Mat("Sleeve " + color, pale, "Matte").mottle(0.1, 6)
            band = Mat("Band " + color, tuple(c * 0.42 for c in pale), "Matte")
            top = (2.72, 2.84, 2.95)[worn]
            parts = [lathe([(0, 0), (0.23, 0), (0.255, 0.03), (0.255, 2.56), (0.247, 2.58), (0.155, top), (0.148, top + 0.03), (0.13, top + 0.045), (0, top + 0.05)], wax, sides=28),
                     lathe([(0.255, 0.16), (0.272, 0.165), (0.272, 2.52), (0.255, 2.525)], sleeve, sides=28)]
            for z in (0.3, 0.42, 2.26, 2.38):
                parts.append(lathe([(0.272, z), (0.2755, z + 0.004), (0.2755, z + 0.056), (0.272, z + 0.06)], band, sides=28))
            return parts
        return self.keep(("crayon", color, worn), build)

    def jar(self, color, tall=1.5):
        """A paint jar with a white ribbed lid and a label with a dab of its colour."""
        def build():
            body = Mat("Paint " + color, WAX[color], "Gloss", 0.2).mottle(0.06, 3)
            r = 0.62
            lid = [[((r * 1.0 + 0.026 * (i // 2 % 2) - in_) * math.cos(i / 96 * math.tau), (r * 1.0 + 0.026 * (i // 2 % 2) - in_) * math.sin(i / 96 * math.tau), tall + z) for i in range(96)]
                   for z, in_ in ((-0.03, 0.02), (0, 0), (0.3, 0.0), (0.35, 0.03), (0.37, 0.09), (0.35, 0.13), (0.35, 0.5))]
            parts = [lathe([(0, 0), (r * 0.9, 0), (r * 0.98, 0.04), (r, 0.12), (r, tall - 0.24), (r * 0.94, tall - 0.12), (r * 0.86, tall - 0.06), (r * 0.86, tall)], body),
                     loft(lid, self.white, cap1=True)]
            arc = lambda rr, a0, a1, z: [(rr * math.sin(a), -rr * math.cos(a), z) for a in np.linspace(a0, a1, 30)]  # noqa: E731
            parts.append(loft([arc(r + 0.008, -1.25, 1.25, 0.26), arc(r + 0.008, -1.25, 1.25, tall - 0.34)], self.label, closed=False))
            blob = [(0.23 * (1 + 0.16 * math.sin(3 * a + 1)) * math.cos(a), 0.23 * (1 + 0.16 * math.sin(4 * a)) * math.sin(a)) for a in np.linspace(0, math.tau, 30, endpoint=False)]
            z = 0.26 + (tall - 0.6) / 2
            parts.append(loft([[((r + 0.013) * math.sin(k * x / r), -(r + 0.013) * math.cos(k * x / r), z + k * y) for x, y in blob] for k in (1, 0.75, 0.5, 0.25, 0.02)], body))
            return parts
        return self.keep(("jar", color, tall), build)

    def bin(self, w=3.0, d=1.9, h=1.9):
        """A milky plastic tub with a lip."""
        def build():
            ring = lambda k, z, more=0.0: [(x, y, z) for x, y in rrect(w * k + more, d * k + more, 0.26)]  # noqa: E731
            wall = loft([ring(0.85, 0), ring(0.87, 0.02), ring(0.965, h - 0.32), ring(0.975, h - 0.30), ring(0.985, h - 0.04)], self.milky, cap0=True)
            lip = loft([ring(0.985, h - 0.05), ring(0.985, h, 0.02), ring(0.985, h + 0.02, 0.06), ring(0.985, h + 0.015, 0.2), ring(0.985, h - 0.02, 0.24), ring(0.985, h - 0.14, 0.24)], self.rim)
            return [wall, lip]
        return self.keep(("bin", w, d, h), build)

    def book(self, w, d, h, color):
        """Stands upright with a rounded spine to the front and two gold lines."""
        def build():
            cover, gold = kit.cloth("Cloth " + color, WAX.get(color, color)), self.mat("#cfa65a", "Satin")
            out = [box(-w / 2, -w / 2 + 0.05, 0.06, d, 0, h, cover, 0.015), box(w / 2 - 0.05, w / 2, 0.06, d, 0, h, cover, 0.015),
                   box(-w / 2 + 0.03, w / 2 - 0.03, 0.08, d - 0.05, 0.05, h - 0.07, self.paper, 0)]
            arc = [(w / 2 * math.sin(a), 0.09 - 0.12 * math.cos(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 14)] + [(w / 2 - 0.05, 0.1), (-w / 2 + 0.05, 0.1)]
            out.append(loft([[(x, y, z) for x, y in arc] for z in (0, h)], cover, True, True))
            for z in (0.3, 0.38, h - 0.45, h - 0.37):
                a = [(x * 1.01, y - 0.004) for x, y in arc[:14]]
                out.append(loft([[(x, y, z) for x, y in a], [(x, y, z + 0.035) for x, y in a]], gold, closed=False))
            return out
        return self.keep(("book", w, d, h, color), build)

    def tub(self, color, r=0.75, h=1.5):
        """A plain coloured beaker."""
        return self.keep(("tub", color, r, h), lambda: [lathe([(0, 0), (r * 0.8, 0), (r * 0.84, 0.05), (r, h - 0.06), (r * 1.05, h - 0.05), (r * 1.05, h), (r * 0.96, h), (r * 0.8, 0.1), (0, 0.1)], self.mat(color, "Satin", 0.05))])

    def block(self, letter, color, s=0.9):
        """A wooden alphabet block with a coloured frame."""
        def build():
            w, c = oak("Block", "#e2bd84", "#c4935a", "X", 0.6), self.mat(color, "Matte")
            h, e, t = s / 2, 0.09 * s, 0.012
            out = [box(-h, h, -h, h, 0, s, w, 0.05)]
            for face in (0, 1):
                fr = [box(-h + e, h - e, -h - t, -h + 0.02, z, z + e, c, 0.008) for z in (e, s - 2 * e)] + [box(x, x + e, -h - t, -h + 0.02, 2 * e, s - 2 * e, c, 0.008) for x in (-h + e, h - 2 * e)]
                fr.append(kit.text(letter, s * 0.66, c, (0, -h, h), depth=0.012, font="Rockwell.ttc"))
                out += fr if face == 0 else kit.move(fr, (0, 0, 0), tilt=-90, about=(0, 0, h))
            return out
        return self.keep(("block", letter, color, s), build)

    def basket(self, w=2.8, d=1.8, h=1.7):
        """Really woven: rods that go in front of and behind the uprights by turns."""
        def build():
            cane, dark = Mat("Cane", "#c99c62", "Satin", 0.6).mottle(0.28, 5), Mat("Cane 2", "#ad7e48", "Satin", 0.6).mottle(0.25, 5)
            out, posts = [], 34
            p = np.array(rrect(1, d / w, 0.12, 8) + rrect(1, d / w, 0.12, 8)[:1])
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
            at = lambda u, k: np.array([np.interp(u % 1 * s[-1], s, p[:, i]) for i in (0, 1)]) * k  # noqa: E731
            rows = int(h / 0.125)
            for row in range(rows):
                z = 0.07 + row * 0.125
                k = w * (0.82 + 0.18 * z / h)
                ring = []
                for i in range(posts * 4):
                    u = i / posts / 4
                    q = at(u, k)
                    q = q * (1 + 0.026 * math.cos(math.pi * (i / 4 * 2 / 2 + row)))
                    ring.append((q[0], q[1], z))
                out.append(wire(ring, 0.062, cane if row % 3 else dark, closed=True, resolution=2))
            for i in range(posts):
                a, b = at(i / posts, w * 0.82), at(i / posts, w)
                out.append(wire([(*a, 0), (*((a + b) / 2), h / 2), (*b, h)], 0.045, dark, resolution=2))
            for turn in (0, 1):
                ring = [(*(at(i / 220, w * 1.005) * (1 + 0.018 * math.cos(i * math.tau / 11 + turn * math.pi))), h + 0.03 + 0.05 * math.sin(i * math.tau / 11 + turn * math.pi)) for i in range(220)]
                out.append(wire(ring, 0.07, cane, closed=True, resolution=1))
            inside = loft([[(x * 0.94, y * 0.94, 0.05) for x, y in rrect(w * 0.82, d * 0.82, 0.3)], [(x * 0.94, y * 0.94, h) for x, y in rrect(w, d, 0.3)]], self.mat("#7d5631"), True)
            return out + [inside]
        return self.keep(("basket", w, d, h), build)

    def roll(self, color, r=0.26, h=3.0):
        """A sheet of paper rolled up."""
        def build():
            a = np.linspace(0, 3.3 * math.tau, 110)
            ring = [((r - 0.018 * t / math.tau) * math.cos(t), (r - 0.018 * t / math.tau) * math.sin(t)) for t in a]
            return [loft([[(x, y, z) for x, y in ring] for z in (0, h)], self.mat(color), closed=False)]
        return self.keep(("roll", color, r, h), build)

    def yarn(self, color, r=0.62):
        def build():
            rng = random.Random(color)
            m = self.mat(color, "Matte", 0.2)
            out = [ball((0, 0, r), (r * 0.95,) * 3, m)]
            for k in range(6):
                turn = Euler((rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))).to_matrix()
                pts = []
                for i in range(14 * 14):
                    a, lat = i / 14 * math.tau, 0.95 * math.sin(i / (14 * 14) * math.pi * 2)
                    pts.append(tuple(turn @ Vector((math.cos(a) * math.cos(lat * 0.55), math.sin(a) * math.cos(lat * 0.55), math.sin(lat * 0.55))) * r * (1 + 0.012 * k) + Vector((0, 0, r))))
                out.append(wire(pts, 0.036, m, resolution=1))
            return out
        return self.keep(("yarn", color, r), build)

    # ---- one-offs ----
    def fill_bin(self, x, y, z, how="jumble", seed=1, w=3.0, d=1.9, h=1.9, colors=None):
        """A tub on a shelf with crayons lying about in it, or standing in it."""
        rng = random.Random(seed)
        put(self.bin(w, d, h), (x, y, z))
        colors = colors or list(WAX)[:7]
        if how in ("jumble", "both"):
            for i in range(26):
                level = i // 7
                t = rng.uniform(-42, 42) + (180 if rng.random() < 0.5 else 0)
                reach = 0.65 * abs(math.cos(math.radians(t)))
                cx = rng.uniform(-1, 1) * max(0.05, w * 0.43 - reach)
                cy = -d * 0.3 + (i % 7) / 6 * d * 0.6
                roll = rng.uniform(-9, 9)
                c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
                put(self.crayon(rng.choice(colors), rng.randrange(3)), (x + cx - c * 0.65, y + cy * (1 - 0.8 * abs(s)) - s * 0.65, z + 0.17 + level * 0.23 + rng.uniform(0, 0.05)), turn=t, roll=90 - roll, size=0.44)
        if how in ("stand", "both"):
            n = len(colors) if how == "stand" else 4
            for i, c in enumerate(colors[:n]):
                u = (i + 0.5) / n * 2 - 1
                put(self.crayon(c, i % 3), (x + u * w * 0.33 + rng.uniform(-0.05, 0.05), y + (0.32 if i % 2 else -0.12), z + 0.04), turn=rng.uniform(0, 360) * 0, tilt=rng.uniform(-7, 1), roll=u * 5 + rng.uniform(-4, 4), size=rng.uniform(0.93, 1.02))

    def stack(self, x, y, z, w=2.5, d=1.7, seed=1, sheets=16, colors=("#e8b7b4", "#f0dca2", "#bcd3b0", "#aecbdc", "#cdbbdc", "#f0e8d6")):
        """Folded coloured paper, not quite straight."""
        rng = random.Random(seed)
        for i in range(sheets):
            t = rng.uniform(0.05, 0.11)
            m = self.mat(rng.choice(colors))
            fold = loft([[(-w / 2, d / 2, 0), (-w / 2, -d / 2 + t / 2, 0), (-w / 2, -d / 2, t * 0.25), (-w / 2, -d / 2, t * 0.7), (-w / 2, -d / 2 + t / 2, t * 0.96), (-w / 2, d / 2, t * 0.9)][::1],
                         [(w / 2, d / 2, 0), (w / 2, -d / 2 + t / 2, 0), (w / 2, -d / 2, t * 0.25), (w / 2, -d / 2, t * 0.7), (w / 2, -d / 2 + t / 2, t * 0.96), (w / 2, d / 2, t * 0.9)]], m, True, True)
            kit.move(fold, (x + rng.uniform(-0.07, 0.07), y + rng.uniform(-0.05, 0.05), z), turn=rng.uniform(-2.5, 2.5))
            z += t
        return z

    def backpack(self, x, y, z, size=1.0):
        """Denim, with a felt star, a front pocket with a zip, piping and a loop on top."""
        denim, dark = kit.cloth("Denim", "#5c7da6", 90, amount=0.24), kit.cloth("Denim dark", "#3f5a80", 90, amount=0.2)
        denim.bump(denim.noise((1, 1, 1), 2.2, 3), 0.35, 0.12)
        felt, thread, brass = Mat("Felt", "#e2b34d", "Matte").mottle(0.12, 7), self.mat("#d9b26a"), kit.metal("Brass", "#c79a55", 0.35)
        body = smooth([(-1.32, 0.1), (0, 0.02), (1.32, 0.1), (1.46, 0.75), (1.34, 1.75), (1.05, 2.5), (0.5, 2.92), (0, 3.0), (-0.5, 2.92), (-1.05, 2.5), (-1.34, 1.75), (-1.46, 0.75)])
        pocket = smooth([(-1.0, 0.16), (0, 0.1), (1.0, 0.16), (1.1, 0.6), (1.03, 1.12), (0.8, 1.3), (0, 1.34), (-0.8, 1.3), (-1.03, 1.12), (-1.1, 0.6)])
        out = [pillow(body, 0.75, denim, 0.35, 5), pillow(body * (0.985, 0.985), -0.6, denim, 0.35, 5)]
        out.append(wire([(a * 1.005, 0.33, b * 1.003) for a, b in body[::2]], 0.045, dark, closed=True, resolution=3))
        out.append(pillow(pocket, 0.38, denim, -0.3, 5))
        out.append(wire([(a, -0.36, b) for a, b in pocket[::2]], 0.03, dark, closed=True, resolution=3))
        zip_ = [(u * 0.86, -0.69 + 0.10 * abs(u) ** 3, 1.0 - 0.05 * u * u) for u in np.linspace(-1, 1, 15)]
        out += [tube([(a, b + 0.03, c) for a, b, c in zip_], 0.055, dark), tube([(a, b - 0.02, c) for a, b, c in zip_], 0.022, brass)]
        out.append(box(-0.84, -0.72, -0.72, -0.67, 0.70, 0.99, brass, 0.02))
        inner = body.mean(0) + (body - body.mean(0)) * 0.885
        out += stitches([(a, -0.30 - 0.018, b) for a, b in inner if b > 1.4][::1], thread, 0.014)
        inner = pocket.mean(0) + (pocket - pocket.mean(0)) * 0.86
        out += stitches([(a, -0.628, b) for a, b in inner if b < 0.9], thread, 0.013)
        star = [(a, b + 2.05) for a, b in star_outline(0.44, 0.52, 94)]
        out.append(pillow(star, 0.06, felt, -0.385, 6))
        out.append(tube([(-0.42, 0.4, 2.9), (-0.4, 0.4, 3.22), (0, 0.4, 3.36), (0.4, 0.4, 3.22), (0.42, 0.4, 2.9)], 0.075, dark))
        for k in (-1, 1):
            out.append(tube([(k * 1.0, 0.5, 2.5), (k * 1.62, 0.6, 1.7), (k * 1.66, 0.55, 0.7), (k * 1.3, 0.45, 0.2)], 0.09, dark))
        put(proto(out), (x, y, z), turn=-7, size=size)

    def teddy(self, x, y, z, size=1.0, turn=-8):
        """A sitting bear with real fur, cloth pads and a bow tie."""
        fur, pad, dark = Mat("Fur", "#c9965f", "Matte", 0.95).mottle(0.12, 4), kit.cloth("Pad", "#e3c597"), Mat("Button", "#2b211d", "Gloss", 0.15)
        eggs = [((0, 0.1, 0.92), (0.78, 0.62, 0.92)), ((0, 0.0, 2.25), (0.72, 0.62, 0.64)), ((-0.56, 0.08, 2.78), (0.27, 0.15, 0.27)), ((0.56, 0.08, 2.78), (0.27, 0.15, 0.27)),
                ((-0.55, -0.62, 0.3), (0.31, 0.68, 0.30)), ((0.55, -0.62, 0.3), (0.31, 0.68, 0.30)), ((-0.82, -0.18, 1.12), (0.24, 0.30, 0.56)), ((0.82, -0.18, 1.12), (0.24, 0.30, 0.56))]
        out = [ball(a, r, fur) for a, r in eggs]
        out += [ball((0, -0.52, 2.1), (0.33, 0.24, 0.25), pad), ball((-0.55, -1.27, 0.32), (0.21, 0.07, 0.21), pad), ball((0.55, -1.27, 0.32), (0.21, 0.07, 0.21), pad),
                ball((-0.56, -0.05, 2.77), (0.16, 0.06, 0.16), pad), ball((0.56, -0.05, 2.77), (0.16, 0.06, 0.16), pad), ball((0, -0.75, 2.2), (0.11, 0.06, 0.075), dark)]
        out += [ball((k * 0.27, -0.575, 2.4), (0.07, 0.05, 0.075), dark) for k in (-1, 1)]
        out += [tube([(0, -0.775, 2.13), (0, -0.775, 2.05), (k * 0.09, -0.755, 1.98), (k * 0.17, -0.72, 2.03)], 0.016, dark) for k in (-1, 1)]
        bow = self.mat("#7a9a72", "Satin")
        out += [ball((k * 0.25, -0.60, 1.62), (0.25, 0.09, 0.15), bow) for k in (-1, 1)] + [ball((0, -0.65, 1.62), (0.085, 0.08, 0.09), bow)]
        o = put(proto(out), (x, y, z), turn, size=size)
        rng = np.random.default_rng(5)
        roots, normals = [], []
        for a, r in eggs:
            n = int(5200 * (r[0] * r[2] + r[1] * r[2]) / 1.3)
            d = rng.standard_normal((n, 3))
            d /= np.linalg.norm(d, axis=1)[:, None]
            roots.append(np.array(a) + d * r)
            nn = d / np.array(r)
            normals.append(nn / np.linalg.norm(nn, axis=1)[:, None])
        p, nn = np.vstack(roots), np.vstack(normals)
        lean = nn + rng.standard_normal(p.shape) * 0.3 + np.array([0, 0, -0.3])
        long = rng.uniform(0.05, 0.10, len(p))[:, None]
        pts = np.stack([p - nn * 0.01, p + (nn * 0.6 + lean * 0.4) * long * 0.5, p + lean * long], 1).astype(np.float32)
        c = bpy.data.hair_curves.new("Fur")
        c.add_curves([3] * len(p))
        c.attributes["position"].data.foreach_set("vector", pts.ravel())
        rad = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
        rad.data.foreach_set("value", np.tile(np.float32([0.013, 0.011, 0.004]), len(p)))
        c.materials.append(fur.m)
        h = bpy.data.objects.new("Fur", c)
        bpy.context.collection.objects.link(h)
        h.matrix_world = o.matrix_world

    def globe(self, x, y, z, size=1.0):
        sea = Mat("Globe", "#7fa9bd", "Satin", 0.35)
        n = sea.noise((1, 1, 1), 1.5, 5, 0.55)
        sea.paint(sea.ramp(n, [(0.50, "#7aa6bd"), (0.52, "#8fae72"), (0.60, "#c9b679"), (0.72, "#b98f5c")]))
        brass, base = kit.metal("Brass 2", "#c79a55", 0.3), oak("Globe foot", "#a86d3c", "#7d4b27", "X", 0.4)
        arc = [(1.16 * math.sin(a), 0, 1.75 + 1.16 * math.cos(a)) for a in np.linspace(-0.5, math.pi + 0.35, 24)]
        out = [ball((0, 0, 1.75), (1.05,) * 3, sea, 48), tube(arc, 0.045, brass), lathe([(0, 0), (0.7, 0), (0.72, 0.06), (0.66, 0.14), (0.3, 0.2), (0.12, 0.3), (0.1, 0.6), (0, 0.6)], base)]
        put(proto(out), (x, y, z), 20, size=size)

    def carton(self, x, y, z, w=2.6, d=1.7, h=1.5, words="PAPER", turn=0):
        """A brown cardboard box with a lid and a label."""
        card = Mat("Card", "#b98a5c", "Matte").mottle(0.1, 3)
        out = [box(-w / 2, w / 2, -d / 2, d / 2, 0, h, card, 0.03), box(-w / 2 - 0.05, w / 2 + 0.05, -d / 2 - 0.05, d / 2 + 0.05, h - 0.42, h + 0.04, card, 0.035),
               box(-0.75, 0.75, -d / 2 - 0.012, -d / 2, 0.22, h - 0.56, self.label, 0), kit.text(words, 0.34, self.ink, (0, -d / 2 - 0.014, 0.22 + (h - 0.78) / 2), font="Bradley Hand Bold.ttf", depth=0.004)]
        put(proto(out), (x, y, z), turn)

    def brush(self, color, wet):
        """A paint brush 3 high: standing on its handle, bristles up."""
        def build():
            hair, tip = Mat("Bristles", "#8a5a38", "Matte").mottle(0.25, 12, (6, 6, 0.6)), self.mat(wet, "Satin")
            return [lathe([(0, 0), (0.035, 0.02), (0.05, 0.4), (0.085, 1.5), (0.06, 2.1), (0.062, 2.15)], self.mat(color, "Gloss"), sides=16),
                    lathe([(0.066, 2.1), (0.07, 2.14), (0.07, 2.2), (0.064, 2.22), (0.078, 2.48), (0.08, 2.5)], self.steel, sides=16),
                    lathe([(0.074, 2.48), (0.115, 2.62), (0.11, 2.78)], hair, sides=16), lathe([(0.112, 2.76), (0.1, 2.88), (0.06, 3.02), (0.0, 3.12)], tip, sides=16)]
        return self.keep(("brush", color, wet), build)

    def glass(self, x, y, z, r=0.62, h=1.6, water=None, seed=1, brushes=4):
        """A jam jar with brushes, and perhaps some painty water."""
        clear, thick = self.made.setdefault("clear", milky("Glass", "#eef2ea", 0.07, 0.62, 0.06)), self.made.setdefault("thick", milky("Glass rim", "#f2f4ec", 0.4, 0.9, 0.06))
        put(self.keep(("glass", r, h), lambda: [lathe([(0, 0.0), (r * 0.9, 0.0), (r, 0.12), (r, h * 0.74), (r * 0.96, h * 0.82), (r * 0.84, h * 0.88), (r * 0.84, h)], clear),
                                                 lathe([(r * 0.8, h - 0.05), (r * 0.86, h), (r * 0.9, h - 0.02), (r * 0.9, h - 0.08), (r * 0.84, h - 0.1)], thick),
                                                 lathe([(r * 0.85, h * 0.9), (r * 0.89, h * 0.915), (r * 0.85, h * 0.93)], thick), lathe([(0, 0.0), (r * 0.86, 0.0), (r * 0.94, 0.1), (r * 0.7, 0.12), (0, 0.13)], thick)]), (x, y, z))
        if water:
            key = ("water", water, r)
            put(self.keep(key, lambda: [lathe([(0, 0.1), (r * 0.92, 0.12), (r * 0.965, 0.2), (r * 0.965, h * 0.5), (0, h * 0.5)], milky("Water " + water, water, 0.5, 0.7, 0.1))]), (x, y, z))
        rng = random.Random(seed)
        for i in range(brushes):
            a = i / brushes * math.tau + rng.uniform(-0.5, 0.5) + 0.5
            c, s = math.cos(a), math.sin(a)
            wet = rng.choice(["#8a5a38", "red", "blue", "yellow", "green", "purple"])
            put(self.brush(rng.choice(["#b8834e", "#c9a26a", "#456a92", "#a8453c", "#c79a55", "#5b7f58"]), wet), (x - c * r * 0.45, y - s * r * 0.4, z + 0.12), roll=c * 17, tilt=-s * 11, size=rng.uniform(0.84, 1.1))


# ---- wall things --------------------------------------------------------------------------------------------------------

def sheet(name, x, z, wide, wall=0.0, turn=0.0, curl=0.10, seed=0):
    """A drawing on the wall with its lower corners coming away a little. Hands back its height."""
    m = picture(name)
    high = wide * m.size[1] / m.size[0]
    rng = random.Random(name + str(seed))
    lift = [rng.uniform(0.3, 1.3) * curl for _ in range(4)]
    n = 12
    v, uv = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            a, b = i / n, j / n
            corner = lift[0] * max(0, 1 - (a + b) * 1.5) ** 1.6 + lift[1] * max(0, 1 - (1 - a + b) * 1.5) ** 1.6
            bow = 0.02 + curl * 0.35 * (1 - b) ** 2 + 0.03 * math.sin(a * 3 + rng.random() * 0.0 + seed) * (1 - b)
            v.append(((a - 0.5) * wide, -abs(bow) - corner * 2.2, (b - 0.5) * high))
            uv.append((a, b))
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    o = mesh("Sheet", v, f, m)
    layer = o.data.uv_layers.new()
    for l in o.data.loops:
        layer.data[l.index].uv = uv[l.vertex_index]
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness = 0.012
    kit.move(o, (x, wall, z), roll=-turn)
    return high


def tape(mat, x, z, wall, turn, long=0.98, wide=0.27, seed=0):
    """A strip of masking tape with torn ends."""
    rng = random.Random(seed)
    teeth = [(long / 2 + rng.uniform(-0.04, 0.03), -wide / 2 + wide * i / 6) for i in range(7)] + [(-long / 2 - rng.uniform(-0.04, 0.03), wide / 2 - wide * i / 6) for i in range(7)]
    o = mesh("Tape", [(a, 0, b) for a, b in teeth], [tuple(range(14))], mat)
    return kit.move(o, (x, wall, z), roll=-turn)


def flat_star(x, z, wall, r, mat, turn=0):
    o = pillow(star_outline(r, 0.5, 90 + turn, False), 0.05, mat, 0, 8)
    return kit.move(o, (x, wall, z))


def pin(x, z, wall, mat, size=1.0):
    """A push pin seen from the front: a round head on a collar."""
    out = [lathe([(0, 0), (0.12, 0), (0.12, 0.03), (0.06, 0.05), (0.055, 0.16), (0.1, 0.2), (0.125, 0.25), (0.12, 0.31), (0.07, 0.35), (0, 0.36)], mat, sides=24)]
    kit.move(out, (x, wall, z), tilt=78, scale=size)


def dapple(width, seed=1, height=10.0, bar=0.7):
    """Things outside the picture that break up the sunlight: the bars of a window and some leaves. The camera cannot see them."""
    rng = random.Random(seed)
    m = plain("Shade", "#6b5a44")
    ray = Vector((0.55, 0.42, -0.72)).normalized()
    out = []
    for i in range(int(width / 9) + 2):
        x = i * 9 + rng.uniform(-1, 1) - 1
        out.append(kit.move(box(x, x + bar, -0.05, 0, 0.9, 12, m, 0), roll=6, about=(x, 0, 1)))
        for _ in range(9):
            out.append(ball((x + 1.5 + rng.uniform(0, 5), 0, rng.uniform(2.5, 12)), (rng.uniform(0.25, 0.6), 0.05, rng.uniform(0.3, 0.8)), m, 10))
    out.append(box(-6, width + 6, -0.05, 0, 5.2, 5.2 + bar * 0.8, m, 0))
    for o in out:
        kit.move(o, -ray * height)
        o.visible_camera = False
        o.visible_diffuse = False
        o.visible_glossy = False


def windows(width):
    """Bright panes in front of the scene that only show up as reflections on plastic, paint and glass."""
    m = Mat("Pane", "#000000")
    m.b.inputs["Emission Color"].default_value = (*kit.srgb("#fff0d4"), 1)
    m.b.inputs["Emission Strength"].default_value = 7
    for x in np.arange(-14, width + 6, 9):
        for i in (0, 1):
            for j in (0, 1):
                o = box(x + i * 2.2, x + i * 2.2 + 1.9, -14, -13.9, 1 + j * 4.2, 4.8 + j * 4.2, m, 0)
                o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False


# ---- the three walls ----------------------------------------------------------------------------------------------------

def cubby(width):
    s = Shop()
    honey = lambda n, a: oak(n, "#cb9a62", "#a87443", a, 0.45)  # noqa: E731
    across, up, back = honey("Shelf", "X"), honey("Upright", "Z"), oak("Back", "#ad7c4c", "#8d6036", "X", 0.6)
    floor = oak("Floorboard", "#c4976a", "#b08457", "Y", 0.4, 0.1, 0.3)
    x = -0.6
    box(-3, width + 3, -10, 4, -1, -0.12, s.mat("#5a3b22"), 0)
    while x < width + 1:
        w = 1.55
        box(x + 0.012, x + w - 0.012, -9, 3, -0.4, 0, floor, 0.022)
        x += w
    posts = [0.25 + 7.7 * i for i in range(6)]
    deep = 2.6
    for i, z in enumerate((0.0, 4.5, 9.0)):
        for a, b in zip(posts[:-1], posts[1:]):
            box(a + 0.17, b - 0.17, 0, deep, z, z + 0.38, across, 0.045)
    for a in posts:
        box(a - 0.2, a + 0.2, -0.05, deep, 0, 13, up, 0.05)
    box(-3, posts[0] - 0.2, 0, deep, 0, 13, up, 0.05)
    for i in range(9):
        box(-1, width + 1, deep, deep + 0.1, i * 1.5 + 0.01, i * 1.5 + 1.49, back, 0.02)
    low, mid, top = 0.38, 4.88, 9.38
    c = [p + 3.85 for p in posts[:-1]]

    # The row the heroes walk past.
    s.fill_bin(c[0] - 1.8, 1.15, low, "both", 3, colors=["red", "yellow", "green", "purple", "orange", "blue"])
    s.fill_bin(c[0] + 1.75, 1.2, low, "stand", 4, colors=["pink", "purple", "sky", "brown", "orange"])
    for i, (k, t) in enumerate((("teal", 1.55), ("yellow", 1.35), ("pink", 1.5))):
        put(s.jar(k, t), (c[1] - 2.95 + i * 1.36, 1.25 - (i == 1) * 0.35, low), turn=(-12, 8, 4)[i])
    s.backpack(c[1] + 2.08, 1.15, low, 1.03)
    at = c[2] - 3.35
    for w, h, k in ((0.42, 2.7, "red"), (0.55, 2.45, "blue"), (0.36, 2.85, "yellow"), (0.6, 2.6, "green"), (0.4, 2.3, "purple"), (0.46, 2.7, "orange")):
        put(s.book(w, 1.7, h, k), (at + w / 2, 0.55, low))
        at += w + 0.015
    put(s.book(0.42, 1.7, 2.55, "teal"), (at + 0.62, 0.55, low), roll=-13)
    s.teddy(c[2] + 1.9, 1.35, low, 1.02)
    s.fill_bin(c[3] + 1.85, 1.2, low, "stand", 9, colors=["yellow", "red", "blue", "green"])
    z = s.stack(c[3] - 1.9, 1.15, low, 2.9, 1.8, 5, 20)
    put(s.tub("teal", 0.42, 0.75), (c[3] - 2.5, 1.2, z))
    for i, k in enumerate(("orange", "purple", "red")):
        put(s.crayon(k, i), (c[3] - 2.6 + i * 0.13, 1.25, z + 0.1), roll=-10 + 11 * i, tilt=-5, size=0.42)
    put(s.keep("tape", lambda: [lathe([(0.3, 0), (0.55, 0), (0.55, 0.32), (0.3, 0.32), (0.3, 0)], s.mat("#dcc48c", "Satin")), lathe([(0.27, 0), (0.3, 0), (0.3, 0.32), (0.27, 0.32), (0.27, 0)], s.mat("#a67c50"))]), (c[3] - 1.2, 1.0, z))
    put(s.basket(), (c[4] - 1.9, 1.2, low))
    for i, k in enumerate(("#efe5cf", "#dfa3a5", "#a3bfd2", "#ecd08c", "#b5cda3")):
        put(s.roll(k, 0.25, 2.85), (c[4] - 2.75 + i * 0.42, 1.2 + (0.3 if i % 2 else -0.15), low + 0.1), roll=-9 + 4.5 * i, tilt=-3)
    for l, k, dx, dz, t in (("A", "red", 0.75, 0, 10), ("B", "blue", 1.95, 0, -8), ("C", "green", 3.0, 0, 5), ("D", "orange", 1.4, 0.9, -5)):
        put(s.block(l, k), (c[4] + dx, 0.95, low + dz), turn=t)

    # The row above it.
    for i, k in enumerate(("red", "orange", "teal")):
        put(s.tub(k, 0.72, 1.6), (c[0] - 2.75 + i * 1.6, 1.1, mid))
        for j, q in enumerate(("yellow", "blue", "green", "pink")):
            put(s.crayon(q, j % 3), (c[0] - 2.75 + i * 1.6 + 0.3 * math.cos(j * 1.6 + i), 1.1 + 0.25 * math.sin(j * 1.6 + i), mid + 0.15), roll=12 * math.cos(j * 1.6 + i), size=0.75)
    s.stack(c[0] + 2.2, 1.1, mid, 2.3, 1.7, 8, 12)
    s.carton(c[1] - 1.9, 1.15, mid, 2.9, 1.8, 1.7, "CHALK", 3)
    s.fill_bin(c[1] + 1.8, 1.15, mid, "jumble", 12, colors=["purple", "blue", "sky", "pink"])
    s.globe(c[2] - 2.0, 1.3, mid, 1.0)
    for i, (k, t) in enumerate((("orange", 1.4), ("blue", 1.55), ("green", 1.4))):
        put(s.jar(k, t), (c[2] + 0.15 + i * 1.4, 1.2 - (i == 1) * 0.25, mid), turn=10 - 9 * i)
    put(s.basket(3.0, 1.9, 1.3), (c[3] - 1.75, 1.2, mid))
    for i, k in enumerate(("#c9736e", "#e0b65c", "#7fa6a0", "#a78bb8")):
        put(s.yarn(k), (c[3] - 2.65 + i * 0.62, 1.15 + (0.35 if i % 2 else -0.1), mid + 0.55 + 0.28 * (i % 2)), turn=i * 50)
    at = c[3] + 0.6
    for w, h, k in ((0.5, 2.5, "teal"), (0.4, 2.75, "orange"), (0.6, 2.4, "red"), (0.42, 2.65, "sky"), (0.5, 2.5, "purple")):
        put(s.book(w, 1.7, h, k), (at + w / 2, 0.55, mid))
        at += w + 0.015
    s.fill_bin(c[4] - 1.8, 1.15, mid, "stand", 21, colors=["teal", "orange", "red", "purple", "yellow"])
    s.carton(c[4] + 1.85, 1.15, mid, 2.6, 1.8, 1.4, "PAPER", -3)

    # Mostly above the screen.
    for i in range(5):
        for j in range(3):
            put(s.tub(("yellow", "purple", "green", "blue", "pink", "orange", "red")[(i * 3 + j) % 7], 0.85, 1.8), (c[i] - 2.4 + j * 2.4, 1.2, top))
    dapple(width, 4)


def sill(width):
    s = Shop()
    end = 28.0
    wall = painted("Wall", "#e8d8b9", "#decba7", "Z", 0.7, 0.35, False)
    white = painted("White", "#f1eadf", "#e5dac7", "X", 0.45, 0.8)
    upright = painted("White up", "#f1eadf", "#e0d4bf", "Z", 0.45)
    sun_out = 1.45
    wins = [(0.9, 8.3), (19.3, 26.7)]
    z0, z1 = 0.95, 8.9
    # The wall, with holes for the windows.
    xs = [-2] + [v for w in wins for v in w] + [width + 2]
    for a, b in zip(xs[::2], xs[1::2]):
        box(a, b, 0, 0.5, 0, 13, wall, 0)
    for a, b in wins:
        box(a, b, 0, 0.5, 0, z0 - 0.06, wall, 0)
        box(a, b, 0, 0.5, z1, 13, wall, 0)
    for n, (a, b) in enumerate(wins):
        g = Mat("Garden", "#000000", "Matte", 1)
        t = g.node("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(DRAWINGS / "Garden.jpg"), check_existing=True)
        gamma = g.node("ShaderNodeGamma")
        gamma.inputs[1].default_value = 1.45
        g.link(t.outputs[0], gamma.inputs[0])
        calm = g.node("ShaderNodeHueSaturation", Hue=0.488, Saturation=0.82)
        g.link(gamma.outputs[0], calm.inputs["Color"])
        g.link(calm.outputs[0], g.b.inputs["Emission Color"])
        g.b.inputs["Emission Strength"].default_value = sun_out
        o = mesh("Garden", [(a - 0.5, 0.6, z0 - 0.5), (b + 0.5, 0.6, z0 - 0.5), (b + 0.5, 0.6, z1 + 0.5), (a - 0.5, 0.6, z1 + 0.5)], [(0, 1, 2, 3)], g)
        layer = o.data.uv_layers.new()
        flip = [(0, 0.05), (1, 0.05), (1, 0.95), (0, 0.95)] if n == 0 else [(1, 0), (0.1, 0), (0.1, 0.9), (1, 0.9)]
        for l in o.data.loops:
            layer.data[l.index].uv = flip[l.vertex_index]
        # The case around it, then the sash and its bars.
        for x0, x1 in ((a - 0.62, a), (b, b + 0.62)):
            box(x0, x1, -0.16, 0.02, z0 - 0.1, z1 + 0.1, upright, 0.04)
            box(x0 + 0.14, x1 - 0.14, -0.21, -0.1, z0, z1 + 0.05, upright, 0.03)
        box(a - 0.75, b + 0.75, -0.2, 0.02, z1 + 0.05, z1 + 0.8, white, 0.05)
        box(a - 0.85, b + 0.85, -0.3, 0.02, z1 + 0.78, z1 + 0.95, white, 0.05)
        box(a - 0.85, b + 0.85, -0.42, 0.3, z0 - 0.26, z0, white, 0.07)
        box(a - 0.65, b + 0.65, -0.13, 0.02, z0 - 0.72, z0 - 0.24, white, 0.03)
        for x0, x1 in ((a, a + 0.32), (b - 0.32, b)):
            box(x0, x1, 0.12, 0.34, z0, z1, upright, 0.05)
        for q0, q1 in ((z0, z0 + 0.42), (z1 - 0.35, z1), ((z0 + z1) / 2 - 0.17, (z0 + z1) / 2 + 0.17)):
            box(a, b, 0.11, 0.35, q0, q1, white, 0.05)
        for i in (1, 2):
            x = a + (b - a) * i / 3
            box(x - 0.1, x + 0.1, 0.16, 0.32, z0, z1, upright, 0.05)
    # The two cork boards.
    cork = Mat("Cork", "#b88a58", "Matte", 0.95)
    v = cork.node("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 11
    cork.link(cork.coords((1, 1, 1)), v.inputs["Vector"])
    sep = cork.node("ShaderNodeSeparateColor")
    cork.link(v.outputs["Color"], sep.inputs[0])
    grit = cork.noise((1, 1, 1), 14, 6, 0.7)
    mix = cork.node("ShaderNodeMath", operation="MULTIPLY_ADD")
    cork.link(sep.outputs[0], mix.inputs[0])
    mix.inputs[1].default_value = 0.45
    cork.link(grit, mix.inputs[2])
    cork.paint(cork.ramp(mix.outputs[0], [(0.42, "#85592f"), (0.54, "#b0804c"), (0.82, "#c29560"), (0.98, "#dab683")]))
    cork.bump(mix.outputs[0], 0.35, 0.03)
    frame_x, frame_z = oak("Frame", "#cf9c5e", "#a97340", "X", 0.45), oak("Frame up", "#cf9c5e", "#a97340", "Z", 0.45)
    gold = Mat("Sticker", "#ecc14e", "Satin", 0.35).mottle(0.06)
    pins = {k: Mat("Pin " + k, WAX[k], "Gloss", 0.18) for k in ("red", "yellow", "green", "blue", "orange")}
    boards = [(10.3, 17.6, [("Flowerbed", 12.1, 6.15, 2.6, -2, "red"), ("Butterfly", 15.6, 6.35, 2.3, 4, "green"), ("StarYellow", 11.6, 3.05, 1.7, 3, "yellow"), ("HouseRed", 14.05, 3.0, 2.3, -2, "red"), ("Heart", 16.4, 3.55, 1.35, 6, "blue")],
               [(13.9, 5.0, 0.34, 8), (10.95, 4.45, 0.33, -10), (16.9, 5.05, 0.3, 14)]),
              (28.7, 35.4, [("Rainbow", 30.5, 6.3, 2.7, 3, "blue"), ("FlowerPink", 33.8, 6.1, 1.9, -3, "yellow"), ("CatOrange", 29.95, 3.05, 1.7, -4, "red"), ("Snail", 32.4, 3.1, 2.1, 3, "green"), ("StarPink", 34.55, 3.2, 1.2, -7, "orange")],
               [(32.3, 4.95, 0.34, -8), (29.35, 4.75, 0.3, 12), (34.9, 4.5, 0.3, 5)])]
    for a, b, drawings, stars in boards:
        lo, hi, t = 1.3, 8.2, 0.42
        box(a, b, -0.1, 0.02, lo, hi, cork, 0)
        box(a - t, b + t, -0.26, 0.02, lo - t, lo, frame_x, 0.05)
        box(a - t, b + t, -0.26, 0.02, hi, hi + t, frame_x, 0.05)
        for x in (a - t, b):
            box(x, x + t, -0.255, 0.02, lo - t * 0.02, hi + t * 0.02, frame_z, 0.05)
        for i, (name, x, z, w, turn, k) in enumerate(drawings):
            h = sheet(name, x, z, w * 1.12, -0.11, turn, 0.09, i)
            r = math.radians(turn)
            pin(x - math.sin(r) * (h / 2 - 0.16), z + math.cos(r) * (h / 2 - 0.16), -0.14, pins[k], 1.15)
        for x, z, r, turn in stars:
            flat_star(x, z, -0.105, r, gold, turn)
    # The sill, and past its end the panelled wall going on down.
    y = 0.0
    for d in (1.15, 2.3, 2.3, 2.3, 2.3):
        box(-2, end, y - d + 0.018, y - 0.018, -0.42, 0, white, 0.03)
        y -= d
    box(end - 0.22, end + 0.03, -11, 0, -0.45, 0.012, upright, 0.05)
    box(-2, width + 2, -0.07, 0.02, 0.0, 0.2, white, 0.03)
    box(end, width + 2, -0.16, 0.02, -0.12, 0.24, white, 0.05)
    x = end - 6
    while x < width + 2:
        box(x + 0.012, x + 0.988, -0.02, 0.3, -9, 0, wall, 0.035)
        x += 1.0
    dapple(width, 9, 6.5, 1.0)


def art_table(width):
    s = Shop()
    wall = Mat("Plaster", "#e6d9c3", "Matte", 0.9)
    cloud, trowel = wall.noise((1, 1, 1), 0.5, 5), wall.noise((0.7, 1, 1), 1.6, 9, 0.6)
    wall.paint(wall.ramp(cloud, [(0.3, "#dccdb3"), (0.5, "#e6d9c3"), (0.72, "#ece1cf")]))
    wall.bump(trowel, 0.35, 0.05)
    box(-2, width + 2, 0, 0.5, -0.5, 13, wall, 0)
    kraft = Mat("Kraft", "#bd9a70", "Matte", 0.85)
    fibre = kraft.noise((1, 1, 1), 9, 5)
    kraft.paint(kraft.ramp(fibre, [(0.3, "#ab875f"), (0.5, "#b6946b"), (0.75, "#bf9f78")]))
    rng = np.random.default_rng(6)
    # Crumpled and smoothed out again: flat facets between points that are a little higher or lower.
    dots = [(x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3)) for x in np.arange(-2, width + 2, 0.62) for y in np.arange(-9, -0.2, 0.62)]
    dots += [(x, 0.03) for x in np.arange(-2.4, width + 2.5, 0.8)]
    points, _, facets, *_ = delaunay_2d_cdt([Vector(p) for p in dots], [], [], 0, 0.001)
    paper = mesh("Kraft", [(p.x, p.y, -rng.uniform(0, 0.24) if p.y < 0 else -0.05) for p in points], facets, kraft)
    paper.modifiers.new("Rounder", "SUBSURF").render_levels = 3
    paper.modifiers["Rounder"].subdivision_type = "SIMPLE"
    paper.modifiers.new("Soft", "SMOOTH").iterations = 1
    kraft.bump(kraft.noise((1, 1, 1), 1.1, 3, 0.5, 1.5), 0.25, 0.06)

    strip = Mat("Tape", "#e2c26e", "Satin", 0.4)
    strip.b.inputs["Alpha"].default_value = 0.66
    low = [("StarOrange", 1.75, 3.9, 2.35, -3), ("HouseRed", 5.6, 3.75, 3.0, 2), ("FlowerRed", 9.3, 3.95, 2.15, -2), ("Rainbow", 13.35, 3.85, 3.2, 2), ("CatOrange", 17.3, 3.8, 2.3, -3), ("TreeAutumn", 20.9, 3.95, 2.25, 3), ("Fish", 24.6, 3.75, 3.0, -2), ("FlowerPurple", 28.3, 3.95, 2.1, 2)]
    high = [("Family", 3.5, 7.7, 3.1, -2), ("Boat", 7.7, 7.9, 2.7, 3), ("Butterfly", 11.4, 7.8, 2.7, -3), ("Tree", 15.2, 7.8, 2.4, 2), ("HouseBlue", 19.0, 7.8, 2.8, -2), ("Snail", 22.9, 7.7, 3.0, 2), ("CatGrey", 26.6, 7.8, 2.4, -2)]
    for i, (name, x, z, w, turn) in enumerate(low + high):
        h = sheet(name, x, z, w, 0, turn, 0.13, i)
        for k in (-1, 1):
            r = math.radians(turn)
            a, b = k * (w / 2 - 0.12), h / 2 - 0.1
            tape(strip, x + a * math.cos(r) - b * math.sin(r), z + a * math.sin(r) + b * math.cos(r), -0.075, turn - k * 42, seed=i * 2 + k)
    spots = [(3.65, 4.5, 2.3, 1, "pink"), (7.6, 4.6, 1.9, 2, "purple"), (11.15, 4.0, 2.3, 3, "green"), (15.45, 4.1, 2.0, 4, "orange"), (19.15, 4.4, 2.1, 5, "sky"), (22.75, 4.2, 2.1, 1, "yellow"), (26.65, 4.3, 2.1, 3, "pink"),
             (1.0, 7.4, 2.2, 4, "teal"), (9.6, 7.9, 1.7, 5, "yellow"), (17.0, 7.6, 1.6, 2, "pink"), (28.9, 7.6, 2.2, 2, "purple")]
    for i, (x, z, w, k, color) in enumerate(spots):
        p = Mat("Splat %d" % i, {"pink": "#ec9fb0", "purple": "#b99bd4", "green": "#a4cb7c", "orange": "#f2a766", "sky": "#9bcbee", "yellow": "#f2d068", "teal": "#7fc8bd"}[color], "Matte", 0.6)
        t = p.node("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(DRAWINGS / ("Splat%d.png" % k)), check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        thin = p.node("ShaderNodeMath", operation="MULTIPLY")
        thin.inputs[1].default_value = 0.72
        p.link(t.outputs[0], thin.inputs[0])
        p.link(thin.outputs[0], p.b.inputs["Alpha"])
        o = mesh("Splat", [(x - w / 2, -0.006, z - w / 2), (x + w / 2, -0.006, z - w / 2), (x + w / 2, -0.006, z + w / 2), (x - w / 2, -0.006, z + w / 2)], [(0, 1, 2, 3)], p)
        layer = o.data.uv_layers.new()
        for l in o.data.loops:
            layer.data[l.index].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[l.vertex_index]
    # Close to the wall on the table: jars of brushes, paint pots and crayons in a jar, with room between them.
    s.glass(1.0, -0.8, 0, seed=2, brushes=5)
    s.glass(2.75, -0.95, 0, 0.52, 1.35, "#9bb9c4", 5, 3)
    for x, k, t in ((7.3, "yellow", 1.3), (8.55, "red", 1.45)):
        put(s.jar(k, t), (x, -0.8 - (k == "red") * 0.12, 0), turn=x * 3 % 20 - 10)
    s.glass(11.5, -0.85, 0, 0.66, 1.65, None, 8, 6)
    put(s.jar("blue", 1.3), (12.95, -0.95, 0), turn=6)
    s.glass(16.0, -0.85, 0, 0.55, 1.4, "#c79aa6", 13, 3)
    for x, k in ((17.6, "green"), (18.75, "purple")):
        put(s.jar(k, 1.35), (x, -0.8, 0), turn=x * 5 % 20 - 10)
    s.glass(22.8, -0.85, 0, 0.64, 1.6, None, 21, 5)
    put(s.jar("orange", 1.4), (24.3, -0.9, 0), turn=-6)
    s.glass(27.0, -0.9, 0, 0.55, 1.4, "#a9bf95", 34, 4)
    put(s.jar("teal", 1.35), (28.5, -0.85, 0), turn=5)
    # Little flags on a string, near the top of the picture.
    string, felt = s.mat("#cbb48a"), [s.mat(k) for k in ("#cf7b72", "#dfa062", "#e3c274", "#93b283", "#7f9fc0", "#a48bb8")]
    for i in range(3):
        a, b = i * 10.5 - 1, i * 10.5 + 9.5
        drop = lambda u: 10.6 - 0.75 * (1 - (2 * u - 1) ** 2)  # noqa: E731
        tube([(a + (b - a) * u, -0.08, drop(u)) for u in np.linspace(0, 1, 14)], 0.02, string)
        for j in range(8):
            u = (j + 0.5) / 8
            x, z = a + (b - a) * u, drop(u)
            box(x - 0.36, x + 0.36, -0.10, -0.085, z - 0.06, z, felt[(i * 8 + j) % 6], 0)
            mesh("Flag", [(x - 0.36, -0.09, z), (x + 0.36, -0.09, z), (x, -0.13, z - 0.8)], [(0, 1, 2)], felt[(i * 8 + j) % 6], smooth=False)
    dapple(width, 2)


# ---- taking the picture --------------------------------------------------------------------------------------------------

def finish(path):
    """A little glow around what is bright, a soft shoulder instead of burnt out white, and a touch less colour."""
    image = bpy.data.images.load(path)
    w, h = image.size
    a = np.empty(w * h * image.channels, np.float32)
    image.pixels.foreach_get(a)
    a = a.reshape(h, w, image.channels)[..., :3]
    unit = h / HIGH
    fy, fx = np.fft.fftfreq(2 * h)[:, None], np.fft.rfftfreq(2 * w)[None]
    glow = np.zeros_like(a)
    for c in range(3):
        bright = np.pad(np.clip(a[..., c] - 0.62, 0, 1.0), ((0, h), (0, w)), "symmetric")
        blur = sum(k * np.exp(-2 * (math.pi * s * unit) ** 2 * (fx ** 2 + fy ** 2)) for s, k in ((0.12, 0.10), (0.6, 0.16), (1.8, 0.12)))
        glow[..., c] = np.fft.irfft2(np.fft.rfft2(bright) * blur, bright.shape)[:h, :w]
    a = np.maximum(a, 0) + glow * np.float32([1.0, 0.93, 0.78])
    a = np.where(a > 0.6, 0.6 + 0.4 * (1 - np.exp(-(a - 0.6) / 0.4)), a)
    a = kit._to_srgb(a)
    grey = a @ np.float32([0.3, 0.59, 0.11])
    a = grey[..., None] + (a - grey[..., None]) * 0.94
    a = 0.035 + a * 0.965 + np.float32([0.012, 0.004, -0.006])  # The darkest corners stay warm and open.
    return a


# What to build, how wide it is, and its light: strength and colour of the sun, strength of the sky.
SCENES = {"Cubby": (cubby, 39.0, 3.2, "#ffe6c0", 0.66), "Sill": (sill, 36.0, 2.7, "#ffefdc", 0.42), "ArtTable": (art_table, 30.0, 3.7, "#ffecce", 0.78)}


def main(name, out=None, ppu=64, samples=80, x0=None, x1=None):
    build, width, strength, color, sky = SCENES[name]
    s = kit.reset(7)
    build(width)
    kit.sun(strength, sky).data.color = kit.srgb(color)
    windows(width)
    a, b = float(x0 or 0), float(x1 or width)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    s.collection.objects.link(cam)
    s.camera = cam
    pitch = math.radians(30)
    cam.data.type, cam.data.clip_end = "ORTHO", 200
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.ortho_scale = b - a
    cam.rotation_euler = (math.radians(60), 0, 0)
    middle = HIGH / 2 - LINE
    cam.location = Vector(((a + b) / 2, math.sin(pitch) * middle, math.cos(pitch) * middle)) + Vector((0, -math.cos(pitch), math.sin(pitch))) * 60
    s.render.resolution_x, s.render.resolution_y = round((b - a) * int(ppu)), round(HIGH * int(ppu))
    s.render.resolution_percentage = 100
    s.cycles.samples = int(samples)
    s.cycles.max_bounces, s.cycles.transparent_max_bounces = 6, 24
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 4
    raw = str(Path(tempfile.gettempdir()) / ("backdrop_%s.exr" % name))
    s.render.filepath = raw
    s.render.image_settings.file_format = "OPEN_EXR"
    bpy.ops.render.render(write_still=True)
    done = finish(raw)
    Path(raw).unlink()
    if out in (None, "final"):
        out = kit.ART / "Backdrops" / (name + ".jpg")
        out.parent.mkdir(parents=True, exist_ok=True)
    s.render.image_settings.file_format = "JPEG"
    kit._save(done, out, 90)
    print("BACKDROP", name, done.shape, out, flush=True)


if __name__ == "__main__":
    # Names, or nothing for all three.
    for scene in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or SCENES:
        main(scene)
