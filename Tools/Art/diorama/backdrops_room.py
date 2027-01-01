"""The far walls of zone 2 (Cubby), zone 3 (Sill) and zone 4 (ArtTable), rendered from real little scenes.

blender -b --factory-startup -P backdrops_room.py -- Cubby                   the finished picture into Backdrops/
blender -b --factory-startup -P backdrops_room.py -- Cubby look.jpg 24 16    a look: pixels per unit, samples, and if
                                                                             wanted the left and right edge in units
One unit is five centimetres, as everywhere, and everything has the size that it has in a real classroom.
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
import real  # noqa: E402
import things_cubby as things  # noqa: E402
from kit import Mat, lathe, mesh, plain, wire  # noqa: E402

DRAWINGS = Path(__file__).resolve().parent / "drawings/room"
HIGH, LINE = 12.5, 3.5
ZONE = 46  # Where the cubby begins in the level.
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


def picture(name, rough=0.85, pale=0.0):
    """A sheet with one of the drawings on it. pale: how far its colours have faded, for the calmer they are, the better the characters in front of them stand out."""
    m = Mat(name, "#ffffff", "Matte", rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    old = m.node("ShaderNodeMix", data_type="RGBA")
    old.inputs[0].default_value, old.inputs[7].default_value = pale, (*kit.srgb("#eee3cf"), 1)
    m.link(t.outputs["Color"], old.inputs[6])
    m.paint(old.outputs[2])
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
    """A smooth closed outline through a few points. Level 2 uses it, in hall_hooks.py."""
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
        """The same crayon as in every box of the level, 9.2 long and 1.1 thick, lying along X. Worn ones are shorter, never thinner."""
        return self.keep(("crayon", color, worn), lambda: real.crayon(WAX[color], real.cm((9.2, 8.1, 6.2)[worn])))

    def jar(self, color, tall=1.5):
        """A paint jar, 6.2 across, with a white lid of 90 fine ribs and a printed label with a dab of its colour."""
        def build():
            body = Mat("Paint " + color, WAX[color], "Gloss", 0.2).mottle(0.06, 3)
            r = 0.62
            lid = [[((r + 0.010 + rib * math.cos(i / 4 * math.tau) - in_) * math.cos(i / 360 * math.tau), (r + 0.010 + rib * math.cos(i / 4 * math.tau) - in_) * math.sin(i / 360 * math.tau), tall + z) for i in range(360)]
                   for z, in_, rib in ((-0.03, 0.02, 0), (-0.01, 0, 0), (0.02, 0, 0.008), (0.29, 0, 0.008), (0.32, 0.004, 0), (0.35, 0.03, 0), (0.37, 0.09, 0), (0.35, 0.13, 0), (0.35, 0.5, 0))]
            parts = [lathe([(0, 0), (r * 0.9, 0), (r * 0.98, 0.04), (r, 0.12), (r, tall - 0.24), (r * 0.94, tall - 0.12), (r * 0.86, tall - 0.06), (r * 0.86, tall)], body),
                     loft(lid, self.white, cap1=True)]
            arc = lambda rr, a0, a1, z: [(rr * math.sin(a), -rr * math.cos(a), z) for a in np.linspace(a0, a1, 30)]  # noqa: E731
            parts.append(loft([arc(r + 0.008, -1.25, 1.25, 0.26), arc(r + 0.008, -1.25, 1.25, tall - 0.34)], self.label, closed=False))
            blob = [(0.20 * (1 + 0.16 * math.sin(3 * a + 1)) * math.cos(a), 0.20 * (1 + 0.16 * math.sin(4 * a)) * math.sin(a)) for a in np.linspace(0, math.tau, 30, endpoint=False)]
            z = 0.25 + (tall - 0.6) / 2
            parts.append(loft([[((r + 0.013) * math.sin(k * x / r), -(r + 0.013) * math.cos(k * x / r), z + k * y) for x, y in blob] for k in (1, 0.75, 0.5, 0.25, 0.02)], body))
            for words, high, up in (("PAINT", 0.11, tall - 0.45), ("washable  250 ml", 0.045, 0.32)):
                o = things._finer(things.letters(words, high, self.ink, "Futura.ttc"))
                for p in o.data.vertices:
                    p.co = ((r + 0.011) * math.sin(p.co.x / r), -(r + 0.011) * math.cos(p.co.x / r), up + p.co.y)
                parts.append(o)
            return parts
        return self.keep(("jar", color, tall), build)

    def bin(self, w, d, h):
        """A milky plastic box with a lip."""
        def build():
            ring = lambda k, z, more=0.0: [(x, y, z) for x, y in rrect(w * k + more, d * k + more, 0.26)]  # noqa: E731
            wall = loft([ring(0.90, 0), ring(0.91, 0.02), ring(0.975, h - 0.22), ring(0.98, h - 0.20), ring(0.985, h - 0.04)], self.milky, cap0=True)
            lip = loft([ring(0.985, h - 0.05), ring(0.985, h, 0.02), ring(0.985, h + 0.02, 0.05), ring(0.985, h + 0.015, 0.17), ring(0.985, h - 0.02, 0.2), ring(0.985, h - 0.11, 0.2)], self.rim)
            return [wall, lip]
        return self.keep(("bin", w, d, h), build)

    def book(self, w, d, h, color, title="", mark=""):
        """Stands upright, its rounded spine to the front with two gold lines at each end. mark: the sticker of the school library."""
        def build():
            cover, gold = real.linen(WAX.get(color, color)), self.mat("#cfa65a", "Satin")
            out = [box(-w / 2, -w / 2 + 0.045, 0.06, d, 0, h, cover, 0.012), box(w / 2 - 0.045, w / 2, 0.06, d, 0, h, cover, 0.012),
                   box(-w / 2 + 0.03, w / 2 - 0.03, 0.08, d - 0.06, 0.06, h - 0.07, real.sheets(axis="Z"), 0)]
            bow = min(0.12, w * 0.3)
            arc = [(w / 2 * math.sin(a), 0.09 - bow * math.cos(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 14)] + [(w / 2 - 0.045, 0.1), (-w / 2 + 0.045, 0.1)]
            out.append(loft([[(x, y, z) for x, y in arc] for z in (0, h)], cover, True, True))
            band = lambda z, high, m, lift=0.004: out.append(loft([[(x * 1.01, y - lift, q) for x, y in arc[:14]] for q in (z, z + high)], m, closed=False))  # noqa: E731
            for z in (0.2, 0.27, h - 0.31, h - 0.24):
                band(z, 0.03, gold)
            if mark:  # 3.2 high, a little under 4 above the foot of the book, as librarians glue them.
                foot = 0.66 + 0.2 * (h % 1)
                band(foot, 0.64, self.label, 0.006)
                out.extend(kit.text(words, 0.13, self.ink, (0, 0.09 - bow - 0.008, foot + z), font="Arial Bold.ttf", depth=0.002) for words, z in ((mark[:1], 0.45), (mark[1:], 0.22)))
            if title:
                high = min(w * 0.62, 0.24)
                o = kit.text(title, high, gold, (0, 0, 0), font="Georgia Bold.ttf", depth=0.003, turn=-90)
                top = max(p.co.z for p in o.data.vertices)
                kit.move(o, (0, 0.09 - bow - 0.003, h - 0.55 - top if not mark else foot + 0.85 - min(p.co.z for p in o.data.vertices)))
                out.append(o)
            return out
        return self.keep(("book", w, d, h, color, title, mark), build)

    def tub(self, color, r=0.75, h=1.9):
        """A plain coloured beaker for pencils, 7.5 across and 9.5 high."""
        return self.keep(("tub", color, r, h), lambda: [lathe([(0, 0), (r * 0.84, 0), (r * 0.87, 0.04), (r * 0.97, h - 0.10), (r, h - 0.09), (r, h), (r * 0.94, h), (r * 0.84, 0.06), (0, 0.06)], self.mat(color, "Satin", 0.05))])

    def block(self, letter, color, s=0.95):
        """A wooden alphabet block with a coloured frame, not quite 5 wide."""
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

    def basket(self, w=5.6, d=3.8, h=3.0):
        """Really woven: canes half a centimetre thick that go in front of and behind the uprights by turns."""
        def build():
            cane, dark = Mat("Cane", "#c99c62", "Satin", 0.6).mottle(0.28, 5), Mat("Cane 2", "#ad7e48", "Satin", 0.6).mottle(0.25, 5)
            out, posts, step = [], 56, 0.112
            p = np.array(rrect(1, d / w, 0.12, 8) + rrect(1, d / w, 0.12, 8)[:1])
            s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
            at = lambda u, k: np.array([np.interp(u % 1 * s[-1], s, p[:, i]) for i in (0, 1)]) * k  # noqa: E731
            for row in range(int(h / step)):
                z = 0.06 + row * step
                k = w * (0.84 + 0.16 * z / h)
                ring = [(*(at(i / posts / 4, k) * (1 + 0.072 / w * math.cos(math.pi * (i / 4 + row)))), z) for i in range(posts * 4)]
                out.append(wire(ring, 0.054, cane if row % 3 else dark, closed=True, resolution=2))
            for i in range(posts):
                a, b = at(i / posts, w * 0.84), at(i / posts, w)
                out.append(wire([(*a, 0), (*((a + b) / 2), h / 2), (*b, h)], 0.045, dark, resolution=2))
            for turn in (0, 1):  # Two thick canes twisted around each other are its rim.
                ring = [(*(at(i / 400, w * 1.005) * (1 + 0.05 / w * math.cos(i * math.tau / 10 + turn * math.pi))), h + 0.03 + 0.05 * math.sin(i * math.tau / 10 + turn * math.pi)) for i in range(400)]
                out.append(wire(ring, 0.07, cane, closed=True, resolution=1))
            inside = loft([[(x * 0.96, y * 0.95, 0.05) for x, y in rrect(w * 0.84, d * 0.84, 0.5)], [(x * 0.97, y * 0.96, h) for x, y in rrect(w, d, 0.6)]], self.mat("#7d5631"), True)
            return out + [inside]
        return self.keep(("basket", w, d, h), build)

    def roll(self, color, r=0.35, h=6.0):
        """A big sheet of paper rolled up, 3.5 across and as long as the sheet is wide."""
        def build():
            a = np.linspace(0, 3.3 * math.tau, 110)
            ring = [((r - 0.018 * t / math.tau) * math.cos(t), (r - 0.018 * t / math.tau) * math.sin(t)) for t in a]
            return [loft([[(x, y, z) for x, y in ring] for z in (0, h)], self.mat(color), closed=False)]
        return self.keep(("roll", color, r, h), build)

    # ---- one-offs ----
    def crayon_box(self, x, y, z, w=6.6, d=4.0, h=2.2, seed=1, count=420):
        """A storage box of 33 x 20 x 11 heaped with crayons. Each one drops to the lowest of a few places and comes to rest on those below."""
        put(self.bin(w, d, h), (x, y, z))
        rng, r, cell = random.Random(seed), real.size("crayon")[1] / 2, 0.04
        floor = np.full((int(w / cell) + 1, int(d / cell) + 1), 0.03)
        cells = lambda a, b: (np.clip(((a + w / 2) / cell).astype(int), 0, floor.shape[0] - 1), np.clip(((b + d / 2) / cell).astype(int), 0, floor.shape[1] - 1))  # noqa: E731
        around = np.linspace(-0.9 * r, 0.9 * r, 5)[:, None]
        for _ in range(count):
            worn, best = rng.choice((0, 0, 0, 1, 1, 2)), None
            half = real.cm((9.2, 8.1, 6.2)[worn]) / 2
            t = np.linspace(-half, half, 33)
            for _ in range(26):
                a = math.radians(rng.gauss(0, 38) + 180 * rng.randrange(2))
                c, s = math.cos(a), math.sin(a)
                wide, deep = w * 0.49 - 0.12 - half * abs(c), d * 0.49 - 0.12 - half * abs(s)
                px, py = rng.uniform(-wide, wide), rng.uniform(-deep, deep)
                need = (floor[cells(px + t * c - around * s, py + t * s + around * c)] + np.sqrt(r * r - around ** 2)).max(0)
                left, right = np.arange(16), np.arange(17, 33)
                up = max(need[16], ((need[left][:, None] * t[right] - need[right] * t[left][:, None]) / (t[right] - t[left][:, None])).max())
                slope = float(np.clip(0, ((need[right] - up) / t[right]).max(), ((up - need[left]) / -t[left]).min()))
                lean = 0.04 * max(0, 1 - up / h)  # The walls come in towards the floor.
                if abs(slope) < 0.6 and abs(px) < wide - w * lean and abs(py) < deep - d * lean and (best is None or up < best[0]):
                    best = up, slope, px, py, a
            if best is None or best[0] > h + 0.05 + 0.5 * (1 - (2 * best[2] / w) ** 2 - (2 * best[3] / d) ** 2):
                continue
            up, slope, px, py, a = best
            c, s, t = math.cos(a), math.sin(a), np.linspace(-half, half, 90)
            np.maximum.at(floor, cells(px + t * c - around * s, py + t * s + around * c), up + slope * t + np.sqrt(r * r - around ** 2))
            put(self.crayon(rng.choice(list(WAX)), worn), (x + px, y + py, z + up - r), turn=math.degrees(a), roll=-math.degrees(math.atan(slope)))

    def stack(self, x, y, z, w=4.6, d=6.0, seed=1, colors=("#e8b7b4", "#f0dca2", "#bcd3b0", "#aecbdc", "#cdbbdc", "#f0e8d6", "#e3a98a")):
        """Packs of coloured paper of 30 x 23, each a centimetre or less, not quite straight, with single sheets slipping out. Hands back its top."""
        rng, last = random.Random(seed), None
        for i in range(9):
            t, color = rng.uniform(0.10, 0.19), rng.choice([c for c in colors if c != last]) if i < 8 else "#f0dca2"
            last = color
            dx, dy, turn = rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), rng.uniform(-1.6, 1.6)
            kit.move(box(-w / 2, w / 2, -d / 2, d / 2, 0, t, real.sheets(color, real.shade(color, -0.28)), 0.006), (x + dx, y + dy, z), turn=turn)
            z += t
            top = real.paper(color if i % 3 or i == 8 else rng.choice(colors))  # The sheet on top of it is a little askew.
            kit.move(box(-w / 2 - 0.03, w / 2 + 0.03, -d / 2 - 0.03, d / 2 + 0.03, 0, 0.008, top, 0), (x + dx + rng.uniform(-0.03, 0.03), y + dy + rng.uniform(-0.06, 0.02), z), turn=turn + rng.uniform(-0.9, 0.9))
            z += 0.009
        return z

    def teddy(self, x, y, z, turn=8):
        """A plush bear of 30, lying on its tummy with its chin up, so that its face looks out of the shelf. The fur is about half a centimetre long."""
        fur, pale, pad, dark = Mat("Fur", "#c9965f", "Matte", 0.95).mottle(0.12, 2.5), Mat("Muzzle", "#e2c49a", "Matte", 0.95).mottle(0.06, 3), kit.cloth("Pad", "#dcbc8c"), Mat("Button", "#2b211d", "Gloss", 0.15)
        body = [((0, 2.0, 1.15), (1.35, 1.7, 1.1)), ((-1.2, 3.1, 0.5), (0.5, 1.0, 0.48)), ((1.2, 3.1, 0.5), (0.5, 1.0, 0.48)), ((-1.12, -0.72, 0.42), (0.42, 1.0, 0.40)), ((1.12, -0.78, 0.42), (0.42, 1.0, 0.40))]
        head = [((0, -0.2, 1.6), (1.32, 1.12, 1.16)), ((-0.98, 0.05, 2.48), (0.46, 0.24, 0.46)), ((0.98, 0.05, 2.48), (0.46, 0.24, 0.46))]
        nose = [((0, -1.10, 1.25), (0.62, 0.48, 0.48))]
        face = [ball((0, -1.55, 1.46), (0.20, 0.12, 0.14), dark)] + [ball((k * 0.5, -1.17, 1.95), (0.125, 0.10, 0.13), dark) for k in (-1, 1)] + [ball((k * 0.98, -0.13, 2.46), (0.27, 0.10, 0.27), pad) for k in (-1, 1)]
        face += [tube([(0, -1.63, 1.36), (0, -1.645, 1.2), (k * 0.10, -1.625, 1.07), (k * 0.24, -1.55, 1.08)], 0.024, dark) for k in (-1, 1)]
        face += [ball(a, r, m) for eggs, m in ((head, fur), (nose, pale)) for a, r in eggs]
        kit.move(face, roll=-7, about=head[0][0])  # It holds its head a little askew.
        askew = np.array(Euler((0, math.radians(-7), 0)).to_matrix())
        o = put(proto([ball(a, r, fur) for a, r in body] + face), (x, y, z), turn)
        rng = np.random.default_rng(5)
        for eggs, m, long, tilted in ((body, fur, 0.12, False), (head, fur, 0.12, True), (nose, pale, 0.05, True)):
            roots, normals = [], []
            for a, r in eggs:
                n = int(5200 * (r[0] * r[2] + r[1] * r[2]) / 1.3)
                d = rng.standard_normal((n, 3))
                d /= np.linalg.norm(d, axis=1)[:, None]
                roots.append(np.array(a) + d * r)
                nn = d / np.array(r)
                normals.append(nn / np.linalg.norm(nn, axis=1)[:, None])
            p, nn = np.vstack(roots), np.vstack(normals)
            free = np.ones(len(p), bool)
            for spot, q in (((-0.5, -1.17, 1.95), 0.17), ((0.5, -1.17, 1.95), 0.17), ((0, -1.55, 1.46), 0.19), ((-0.98, -0.16, 2.46), 0.25), ((0.98, -0.16, 2.46), 0.25)):  # Nothing grows over its eyes, its nose and inside its ears.
                free &= np.linalg.norm(p - spot, axis=1) > q
            p, nn = p[free], nn[free]
            if tilted:
                p, nn = (p - head[0][0]) @ askew.T + head[0][0], nn @ askew.T
            lean = nn + rng.standard_normal(p.shape) * 0.3 + np.array([0, 0, -0.3])
            far = rng.uniform(0.5, 1, len(p))[:, None] * long
            pts = np.stack([p - nn * 0.01, p + (nn * 0.6 + lean * 0.4) * far * 0.5, p + lean * far], 1).astype(np.float32)
            c = bpy.data.hair_curves.new("Fur")
            c.add_curves([3] * len(p))
            c.attributes["position"].data.foreach_set("vector", pts.ravel())
            rad = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
            rad.data.foreach_set("value", np.tile(np.float32([0.013, 0.011, 0.004]), len(p)))
            c.materials.append(m.m)
            h = bpy.data.objects.new("Fur", c)
            bpy.context.collection.objects.link(h)
            h.matrix_world = o.matrix_world

    def brush(self, color, wet):
        """A school paint brush, 15.6 long and nowhere thicker than 0.8: standing on its handle, bristles up."""
        def build():
            hair, tip = Mat("Bristles", "#8a5a38", "Matte").mottle(0.25, 12, (6, 6, 0.6)), self.mat(wet, "Satin")
            return [lathe([(0, 0), (0.025, 0.02), (0.035, 0.4), (0.074, 1.5), (0.056, 2.05), (0.056, 2.12)], self.mat(color, "Gloss"), sides=16),
                    lathe([(0.058, 2.08), (0.062, 2.11), (0.062, 2.17), (0.057, 2.19), (0.061, 2.32), (0.057, 2.34), (0.063, 2.66), (0.064, 2.70)], self.steel, sides=16),
                    lathe([(0.060, 2.69), (0.074, 2.80), (0.073, 2.90)], hair, sides=16), lathe([(0.0745, 2.88), (0.066, 2.98), (0.040, 3.06), (0.0, 3.12)], tip, sides=16)]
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
            put(self.brush(rng.choice(["#b8834e", "#c9a26a", "#456a92", "#a8453c", "#c79a55", "#5b7f58"]), wet), (x - c * r * 0.45, y - s * r * 0.4, z + 0.12), roll=c * 17, tilt=-s * 11, size=rng.uniform(1.03, 1.15))


# ---- wall things --------------------------------------------------------------------------------------------------------

def sheet(name, x, z, wide, wall=0.0, turn=0.0, curl=0.10, seed=0, held="", pale=0.0):
    """A drawing on the wall, its middle at the height z. Its lower corners come away a little, except the ones held ("l", "r" or "lr"). Hands back its height."""
    m = picture(name, pale=pale)
    high = wide * m.size[1] / m.size[0]
    rng = random.Random(name + str(seed))
    lift = [0 if side in held else rng.uniform(0.5, 1.3) * curl for side in "lr"]
    n = 24
    v, uv = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            a, b = i / n, j / n
            corner = lift[0] * max(0, 1 - (a + b) * 2.2) ** 1.6 + lift[1] * max(0, 1 - (1 - a + b) * 2.2) ** 1.6
            bow = 0.02 + (curl * 0.35 * (1 - b) ** 2 + 0.03 * math.sin(a * 3 + seed) * (1 - b)) * (0.3 if held == "lr" else 1)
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


def hang(name, x, foot, wide, *how, **more):
    """The same, but its lower edge is at the height foot."""
    w, h = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True).size
    return sheet(name, x, foot + wide * h / w / 2, wide, *how, **more)


def on_sheet(x, foot, wide, high, turn, a, b):
    """Where a spot of a sheet is on the wall: a and b run from -1 to 1, from its middle to its edges."""
    r, a, b = math.radians(turn), a * wide / 2, b * high / 2
    return x + a * math.cos(r) - b * math.sin(r), foot + high / 2 + a * math.sin(r) + b * math.cos(r)


def tape(mat, x, z, wall, turn, long=0.98, wide=0.38, seed=0):
    """A strip of masking tape, 4.9 x 1.9 cm, with torn ends."""
    rng = random.Random(seed)
    teeth = [(long / 2 + rng.uniform(-0.04, 0.03), -wide / 2 + wide * i / 9) for i in range(10)] + [(-long / 2 - rng.uniform(-0.04, 0.03), wide / 2 - wide * i / 9) for i in range(10)]
    o = mesh("Tape", [(a, 0, b) for a, b in teeth], [tuple(range(20))], mat)
    return kit.move(o, (x, wall, z), roll=-turn)


def flat_star(x, z, wall, r, mat, turn=0):
    o = pillow(star_outline(r, 0.5, 90 + turn, False), 0.02, mat, 0, 8)
    return kit.move(o, (x, wall, z))


def pin(x, z, wall, mat):
    """A push pin seen from the front: a round head on a collar. 1 cm across, and it stands out 1.3 cm."""
    out = [lathe([(0, 0), (0.082, 0), (0.084, 0.02), (0.045, 0.035), (0.04, 0.12), (0.07, 0.15), (0.098, 0.19), (0.096, 0.23), (0.06, 0.255), (0, 0.26)], mat, sides=24)]
    kit.move(out, (x, wall, z), tilt=78)


def note(words, x, z, wall, turn=0.0, wide=1.52):
    """A sticky note, 7.6 cm square, with a few words in pencil. It is stuck along its top, and its lower edge comes away."""
    m = Mat("Note", "#f2dd90", "Matte", 0.8).mottle(0.04, 2)
    bow = lambda u: -0.01 - 0.16 * (1 - u) ** 2  # noqa: E731
    out = [loft([[(-wide / 2, bow(u), (u - 0.5) * wide), (wide / 2, bow(u) - 0.03 * (1 - u), (u - 0.5) * wide)] for u in np.linspace(0, 1, 9)], m, closed=False, name="Note")]
    for i, line in enumerate(words):
        u = 0.80 - i * 0.235
        out.append(kit.text(line, 0.36, plain("Pencil", "#5b5550"), (0.03 * (-1) ** i, bow(u) - 0.02, (u - 0.5) * wide), font="Bradley Hand Bold.ttf", depth=0.001))
    kit.move(out, (x, wall, z), roll=-turn)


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
    """Shelves of 36.5 wide, 35 high and 30 deep, as schools have them. The game shows the lowest 14 centimetres, so that is where things have their faces."""
    s = Shop()
    honey = lambda n, a: oak(n, "#cb9a62", "#a87443", a, 0.45)  # noqa: E731
    across, up, back = honey("Shelf", "X"), honey("Upright", "Z"), oak("Back", "#ad7c4c", "#8d6036", "X", 0.6)
    kit.move(things.floorboards(ZONE - 3, ZONE + width + 3, -8, 1, 0), (-ZONE, 0, 0))  # The very boards that the heroes walk on.
    posts = [0.25 + 7.7 * i for i in range(6)]
    deep, step = 6.0, 7.38
    for z in (0.0, step, 2 * step):
        for a, b in zip(posts[:-1], posts[1:]):
            box(a + 0.17, b - 0.17, 0, deep, z, z + 0.38, across, 0.045)
    for a in posts:
        box(a - 0.2, a + 0.2, -0.05, deep, 0, 16, up, 0.05)
    for a, b in ((-3, posts[0] - 0.2), (posts[-1] + 0.2, width + 3)):  # Its sides, as far as the picture goes.
        box(a, b, 0, deep, 0, 16, up, 0.05)
    for i in range(11):
        box(-1, width + 1, deep, deep + 0.1, i * 1.5 + 0.01, i * 1.5 + 1.49, back, 0.02)
    low, mid = 0.38, step + 0.38
    c = [p + 3.85 for p in posts[:-1]]

    # Crayons, hundreds of them, and one that got away.
    s.crayon_box(c[0] + 0.05, 2.75, low, seed=3)
    put(s.crayon("red"), (c[0] - 1.3, 0.34, low), turn=-9)
    # The school bag.
    kit.move(things.backpack(), (c[1] + 0.22, 2.35, low), turn=-9)
    put(s.jar("yellow", 1.35), (c[1] - 2.9, 0.72, low), turn=12)
    # Picture books, one of them leaning, and the bear.
    at = c[2] - 3.62
    for w, h, d, k, title, mark in ((0.24, 5.0, 4.0, "red", "The Little Boat", ""), (0.36, 4.3, 3.1, "blue", "Moon Garden", "EMOO"), (0.20, 5.6, 4.2, "yellow", "Ten Ducks", ""), (0.30, 5.2, 4.1, "green", "In the Woods", "EWOO"),
                                    (0.44, 4.2, 3.0, "brown", "Big Book of Bears", ""), (0.22, 5.5, 4.2, "teal", "Snow Day", "ESNO"), (0.26, 4.9, 3.9, "purple", "Good Night, Owl", ""), (0.18, 5.8, 4.2, "sky", "Rain", ""),
                                    (0.40, 4.4, 3.1, "orange", "Stories for Autumn", "EAUT"), (0.24, 5.3, 4.0, "pink", "Where Is Otter?", "")):
        put(s.book(w, d, h, k, title, mark), (at + w / 2, 0.55 + 0.12 * math.sin(at * 9), low))
        at += w + 0.02
    put(s.book(0.3, 3.8, 4.8, "green", "Trains", ""), (at + 0.62, 0.6, low), roll=-6)
    s.teddy(c[2] + 1.85, 1.9, low)
    # Coloured paper with a roll of masking tape on it, and a beaker with brushes.
    z = s.stack(c[3] - 1.15, 3.35, low, seed=5)
    crepe = Mat("Crepe", "#dcc48c", "Satin", 0.6).mottle(0.06, 3)
    crepe.bump(crepe.noise((1, 1, 1), 22, 3, 0.6), 0.2, 0.006)
    put(s.keep("tape", lambda: [lathe([(0.78, 0.01), (1.08, 0.01), (1.1, 0.03), (1.1, 0.45), (1.08, 0.47), (0.78, 0.47)], crepe, sides=96), lathe([(0.78, 0.47), (0.78, 0.48), (0.745, 0.48), (0.745, 0), (0.78, 0), (0.78, 0.01)], s.mat("#a67c50"), sides=96)]), (c[3] - 1.9, 1.75, z))
    x, y = c[3] + 2.45, 1.15
    put(s.tub("teal"), (x, y, low))
    for i, (k, wet, dx, dy) in enumerate((("#b8834e", "red", -0.5, 0.1), ("#456a92", "#8a5a38", 0.35, 0.3), ("#a8453c", "blue", 0.1, -0.4), ("#c9a26a", "green", -0.15, 0.4), ("#5b7f58", "yellow", 0.5, -0.15))):
        put(s.brush(k, wet), (x - dx * 0.8, y - dy * 0.8, low + 0.08), roll=dx * 32, tilt=-dy * 32, size=1.05 + 0.03 * i)
    # Rolled paper in a basket, and alphabet blocks that are tiny next to it.
    x, y = c[4] - 0.62, 3.3
    put(s.basket(), (x, y, low))
    for i, (k, h, dx, dy) in enumerate((("#efe5cf", 6.0, -1.9, 0.5), ("#dfa3a5", 5.6, -1.1, -0.9), ("#a3bfd2", 6.1, -0.2, 0.7), ("#ecd08c", 5.5, 0.7, -0.7), ("#b5cda3", 5.9, 1.7, 0.3), ("#efe5cf", 5.3, 0.1, -1.1))):
        put(s.roll(k, 0.33 + 0.03 * (i % 3), h), (x + dx * 0.75, y + dy * 0.75, low + 0.1), turn=i * 70, tilt=-dy * 9, roll=dx * 6)
    for l, k, dx, y, dz, t in (("A", "red", 3.02, 1.15, 0, 9), ("D", "orange", 2.97, 1.2, 0.965, -6), ("B", "blue", 1.55, 0.72, 0, -14), ("C", "green", -2.3, 0.78, 0, 11)):
        put(s.block(l, k), (c[4] + dx, y, low + dz), turn=t)

    # The row above stands behind the players' panels; no more than its feet are ever seen.
    for i, (w, h, words, color) in enumerate(((6.4, 3.2, "PUZZLES", "#b89a6e"), (6.2, 4.0, "", "#94683d"), (5.8, 3.4, "GAMES", "#b89a6e"), (6.4, 3.0, "", "#a98557"), (6.4, 3.2, "CARD", "#b89a6e"))):
        kit.move(things._carton(w, 4.6, h, words, color), (c[i] + 0.2 * (-1) ** i, 2.9, mid), turn=(-1) ** i * 2)
    dapple(width, 4)


def sill(width):
    end = 28.0
    wall = painted("Wall", "#e8d8b9", "#decba7", "Z", 0.7, 0.35, False)
    white = painted("White", "#f1eadf", "#e5dac7", "X", 0.45, 0.8)
    upright = painted("White up", "#f1eadf", "#e0d4bf", "Z", 0.45)
    # One window, 90 cm between its jambs. It stands on the board the heroes walk on, which is its sill. The cubby hides its left
    # jamb, and it runs out of the top: of its panes, 27 cm wide and 40 high, one sees the lowest row.
    a, b, high, rail, stile, bar = -3.0, 15.0, 14.0, 1.4, 0.9, 0.46
    box(b, width + 2, 0, 0.6, 0, 13, wall, 0)
    g = Mat("Garden", "#000000", "Matte", 1)
    t = g.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / "Garden.jpg"), check_existing=True)
    gamma = g.node("ShaderNodeGamma")
    gamma.inputs[1].default_value = 1.45
    g.link(t.outputs[0], gamma.inputs[0])
    calm = g.node("ShaderNodeHueSaturation", Hue=0.488, Saturation=0.82)
    g.link(gamma.outputs[0], calm.inputs["Color"])
    g.link(calm.outputs[0], g.b.inputs["Emission Color"])
    g.b.inputs["Emission Strength"].default_value = 1.3
    o = mesh("Garden", [(a - 1, 1.2, -1), (b + 1, 1.2, -1), (b + 1, 1.2, high), (a - 1, 1.2, high)], [(0, 1, 2, 3)], g)
    layer = o.data.uv_layers.new()
    for l in o.data.loops:
        layer.data[l.index].uv = ((0, 0.1), (1, 0.1), (1, 1), (0, 1))[l.vertex_index]
    # The jamb, and the casing on the wall around it: a flat board with a bead inside and a raised edge outside, 8 cm in all.
    box(b - 0.06, b + 0.1, -0.02, 0.9, 0, high, upright, 0.02)
    box(b, b + 1.6, -0.16, 0.02, -0.02, high, upright, 0.03)
    box(b + 0.06, b + 0.24, -0.21, -0.1, 0, high, upright, 0.045)
    box(b + 1.26, b + 1.62, -0.27, 0.02, -0.02, high, upright, 0.06)
    # The sash, with a thin moulding all around the glass.
    box(b - 0.06 - stile, b - 0.08, 0.14, 0.42, -0.03, high, upright, 0.04)
    box(a, b - 0.08, 0.135, 0.42, -0.03, rail, white, 0.05)
    box(a, b, -0.01, 0.6, -0.5, -0.02, white, 0)  # Or a line of garden would show below it.
    edge, step = b - 0.06 - stile, (b - a - 2 * stile) / 3
    box(edge - 0.11, edge + 0.02, 0.2, 0.4, rail - 0.02, high, upright, 0.03)
    box(a, edge + 0.02, 0.19, 0.39, rail - 0.03, rail + 0.11, white, 0.03)
    for i in (1, 2):
        x = edge - step * i
        box(x - bar / 2, x + bar / 2, 0.24, 0.42, rail, high, upright, 0.05)
        box(x - 0.11, x + 0.11, 0.16, 0.3, rail - 0.04, high, upright, 0.04)
    box(a, edge, 0.25, 0.41, rail + 8 - bar / 2, rail + 8 + bar / 2, white, 0.05)
    brass = kit.metal("Window brass", "#b9935a", 0.38)
    for x in (2.1, 10.6):  # The handles to push it up with, 9 cm wide.
        out = [tube([(-0.72, 0, 0), (-0.72, -0.2, 0.02), (-0.5, -0.27, 0.03), (0.5, -0.27, 0.03), (0.72, -0.2, 0.02), (0.72, 0, 0)], 0.062, brass)]
        for k in (-1, 1):
            out += [box(k * 0.72 - 0.15, k * 0.72 + 0.15, -0.03, 0.01, -0.19, 0.19, brass, 0.025), ball((k * 0.72, -0.03, -0.12), (0.035, 0.02, 0.035), brass, 12)]
        kit.move(out, (x, 0.135, 0.72))
    # A ladybird, 7 mm long, on its way up the casing.
    red, black = Mat("Ladybird", "#b8402f", "Gloss", 0.25), Mat("Ladybird black", "#2b2422", "Satin", 0.4)
    bug = [ball((0, 0, 0), (0.06, 0.05, 0.07), red, 20), ball((0, 0.005, 0.07), (0.035, 0.03, 0.025), black, 14), tube([(0, -0.052, -0.06), (0, -0.054, 0.05)], 0.004, black)]
    bug += [ball((k * 0.03, -0.042, q), (0.011, 0.008, 0.011), black, 10) for k in (-1, 1) for q in (-0.03, 0.02)]
    kit.move(bug, (b + 0.74, -0.18, 2.35), roll=-24)
    # A cork board of 60 x 90 cm, hung upright, so that it runs out of the top too.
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
    a, b, lo, hi, t = 18.0, 30.0, 1.6, 19.6, 0.6
    box(a, b, -0.1, 0.02, lo, hi, cork, 0)
    box(a - t, b + t, -0.3, 0.02, lo - t, lo, frame_x, 0.06)
    for x in (a - t, b):
        box(x, x + t, -0.295, 0.02, lo - t * 0.02, hi, frame_z, 0.06)
    for name, x, foot, w, turn, held, k in (("Family", 20.6, 1.86, 4.6, -1.6, "l", "red"), ("Rainbow", 26.8, 2.02, 6.0, 1.4, "r", "green")):
        h = hang(name, x, foot, w, -0.11, turn, 0.09, held=held, pale=0.25)
        pin(*on_sheet(x, foot, w, h, turn, -0.93 if held == "l" else 0.95, -0.94), -0.15, pins[k])
        pin(*on_sheet(x, foot, w, h, turn, 0, 0.95), -0.14, pins[k])
    for x, z, k in ((23.45, 2.3, "blue"), (23.2, 2.78, "yellow"), (29.86, 3.3, "orange")):  # Nothing hangs from these any more.
        pin(x, z, -0.1, pins[k])
    flat_star(18.9, 1.3, -0.3, 0.26, gold, 9)
    note(("Please", "water the", "plant!"), 32.9, 1.95, 0, 4)
    # The sill, and past its end the panelled wall going on down.
    y = 0.0
    for d in (1.15, 2.3, 2.3, 2.3, 2.3):
        box(-2, end, y - d + 0.018, y - 0.018, -0.42, 0, white, 0.03)
        y -= d
    box(end - 0.22, end + 0.03, -11, 0, -0.45, 0.012, upright, 0.05)
    box(16.6, width + 2, -0.07, 0.02, 0.0, 0.2, white, 0.03)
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
    # Five sheets of 30 x 23 cm. The first one is upright: from the easel one sees this end of the wall up to 35 cm above the table.
    for i, (name, x, foot, w, turn, held) in enumerate((("FlowerRed", 2.95, 2.05, 4.6, -2.5, ""), ("HouseRed", 8.7, 1.5, 6.0, 1.8, "l"), ("Tree", 14.65, 2.2, 4.6, -1, "r"), ("Fish", 20.3, 1.55, 6.0, 1.2, ""), ("CatOrange", 26.5, 1.8, 4.6, -2.8, "l"))):
        h = hang(name, x, foot, w, 0, turn, 0.13, i, held, 0.38)
        for a, b in [(-0.96, 0.96), (0.96, 0.96)] + [({"l": -0.96, "r": 0.96}[q], -0.96) for q in held]:
            tape(strip, *on_sheet(x, foot, w, h, turn, a, b), -0.085, turn + a * b * -42, seed=i * 4 + a * 2 + b)
    spots = [(5.5, 2.7, 2.2, 1, "pink"), (11.95, 2.5, 2.0, 2, "purple"), (17.1, 2.3, 2.1, 4, "orange"), (23.75, 2.8, 2.2, 3, "green"), (29.2, 3.6, 2.2, 5, "sky"), (5.6, 6.9, 1.9, 4, "teal"), (17.1, 6.8, 2.0, 5, "yellow")]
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
    # Close to the wall on the table. Only a few, because real jars like these stand right in front.
    s.glass(5.6, -1.15, 0, 0.52, 1.35, "#9bb9c4", 5, 3)
    s.glass(11.75, -0.85, 0, 0.66, 1.65, None, 8, 6)
    s.glass(13.1, -1.5, 0, 0.55, 1.4, "#c79aa6", 13, 2)
    put(s.jar("blue", 1.3), (16.3, -0.85, 0), turn=16)
    for x, y, k in ((18.5, -1.45, "green"), (19.75, -0.8, "purple")):
        put(s.jar(k, 1.35), (x, y, 0), turn=x * 5 % 20 - 10)
    put(s.jar("orange", 1.4), (25.15, -1.3, 0), turn=-14)
    put(s.jar("teal", 1.35), (28.2, -0.8, 0), turn=11)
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


def main(name, out=None, ppu=100, samples=80, x0=None, x1=None):
    """ppu: pixels per unit. The game shows about 90, and Unity takes pictures of up to 4096: 39 units are 3900."""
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
    # Names, or nothing for all three. One name and a file is a look.
    given = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(given) > 1 and given[1] not in SCENES:
        main(*given)
    else:
        for scene in given or SCENES:
            main(scene)
