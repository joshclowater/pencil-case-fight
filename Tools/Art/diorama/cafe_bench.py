"""Zone 1 of the cafeteria: Lunchbox Row, X -20 to 32, and the far walls of the zones 1 and 2. Runs inside Blender, see cafeteria.py.

One unit is five centimetres. The heroes walk on a long varnished table on which school lunches have been unpacked: juice boxes that fell over,
sandwiches in foil, a box of crackers. At its end a tray leans against the next table, which is five centimetres higher. Everything has the size
that it has in a real cafeteria: a lunchbox is taller than a hero. What is printed on things comes from drawings_cafe_bench.py.
"""
import math
import os
import random
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, geometry, noise
from mathutils.bvhtree import BVHTree

import backdrops_room as rooms
import hall_fountain as fountain
import hall_hooks as hooks
import kit
import real
import things_art as art
import things_boss as boss
import things_books as books
import things_cubby as cubby
from cafe_shared import tray_plastic
from hall_fountain import brushed, curve, pipe
from hall_hooks import _stand, cloth, ribbon, webbing
from kit import Mat, lathe, mesh, move, srgb, wire
from real import Photo, at, cached, card, cm, ink, paper, plastic, shade, size, soft_box, steel
from things_boss import _math, _mix
from things_sill import bits, span, tint, tinted

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/cafe"
LEFT, LOW, TRAY, RIGHT, HIGH = -20.0, 1.2, 25.0, 32.0, 2.2  # The table, how high it is, and the tray that leads up to the next one.
EDGE, END = -2.4, 9.4  # The front edge of the table and its back.
# What is not in real.SIZES, in centimetres. The tray is the one that school kitchens buy by the thousand: 14 x 18 inches.
MORE = {"serving tray": (35.5, 45.7, 1.8), "thermos": (8.0, 24.5), "lunch napkin": (16.5, 16.5), "teaspoon": (14.0, 3.1), "orange": (7.4,), "bread": (9.9, 8.5, 1.05), "deli paper": (30, 38), "coin": (2.4,), "straw wrapper": (12.5, 0.8)}
boss.TONES.setdefault("cafeteria", ("#77502e", "#a67548", "#c3966a", 0.06))  # Yellower than the desks upstairs, and bleached by big windows.


def sized(name):
    return tuple(cm(x) for x in MORE[name]) if name in MORE else size(name)


# ---- materials ---------------------------------------------------------------------------------------------------------

@cached
def printed(name, rough=0.6, finish="Matte", inside=None, swell=0.03, uv="Print", coat=0.0):
    """Something from drawings/cafe. inside: the colour of the other side of the sheet."""
    m = Mat("Cafe" + name, "#ffffff", finish, rough)
    t = m.node("ShaderNodeTexImage", interpolation="Cubic")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.link(m.node("ShaderNodeUVMap", uv_map=uv).outputs[0], t.inputs[0])
    m.paint(_mix(m, m.node("ShaderNodeNewGeometry").outputs["Backfacing"], t.outputs[0], inside) if inside else t.outputs[0])
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = coat, 0.18
    m.bump(m.noise((1, 1, 1), 1.6, 3), 0.12, swell)
    return m.bump(m.noise((1, 1, 1), 60, 3, 0.6), 0.04, 0.003)


@cached
def foil(color="#d4d6da"):
    """Kitchen foil. It mirrors whatever is around it, and the empty room of Blender has nothing in it, so a room with dark and bright places is painted into its reflection."""
    m = Mat("Foil" + color, color, "Metal", 0.2)
    p, n = m.node("ShaderNodeMapping"), m.node("ShaderNodeTexNoise")
    m.link(m.node("ShaderNodeTexCoord").outputs["Reflection"], p.inputs["Vector"])
    p.inputs["Scale"].default_value = (1.5, 1.5, 2.2)
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.5, 3, 0.55
    m.link(p.outputs[0], n.inputs["Vector"])
    m.paint(m.ramp(n.outputs["Fac"], [(0.36, "#54565c"), (0.46, "#a3a6ac"), (0.56, "#dfe1e4"), (0.66, "#ffffff")]))
    # Between the big creases the sheet is broken into small flat pieces, and each of them looks another way.
    way = m.node("ShaderNodeNewGeometry").outputs["Normal"]
    warp = m.node("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 2.5
    m.link(m.coords((1, 1, 1)), warp.inputs["Vector"])
    place = m.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    place.inputs[1].default_value = (0.5, 0.5, 0.5)
    m.link(warp.outputs["Color"], place.inputs[0]); m.link(m.coords((1, 1, 1)), place.inputs[2])
    for scale, much in ((5.5, 0.50), (13.0, 0.42)):
        v = m.node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = scale
        m.link(place.outputs[0], v.inputs["Vector"])
        tip = m.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
        tip.inputs[1].default_value, tip.inputs[2].default_value = (much,) * 3, (-much / 2,) * 3
        add = m.node("ShaderNodeVectorMath", operation="ADD")
        m.link(v.outputs["Color"], tip.inputs[0]); m.link(tip.outputs[0], add.inputs[0]); m.link(way, add.inputs[1])
        way = add.outputs[0]
    unit = m.node("ShaderNodeVectorMath", operation="NORMALIZE")
    m.link(way, unit.inputs[0]); m.link(unit.outputs[0], m.b.inputs["Normal"])
    m.link(span(m, m.noise((1, 1, 1), 2.2, 4), 0.35, 0.65, 0.20, 0.34), m.b.inputs["Roughness"])
    m.b.inputs["Metallic"].default_value = 0.60  # The rest is paint, or the brown table would be seen in every crease.
    return m


@cached
def crumb():
    """The cut side of white bread: pores of all sizes."""
    m = Mat("Crumb", "#efdcb2", "Matte", 0.95)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    deep = None
    for scale, reach, far in ((6, 0.26, 1.0), (13, 0.30, 0.8), (30, 0.36, 0.6)):
        v = m.node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = scale
        m.link(m.coords((1, 1.3, 1)), v.inputs["Vector"])
        hole = k("MULTIPLY", span(m, v.outputs["Distance"], reach, reach * 0.4), far)
        deep = hole if deep is None else k("MAXIMUM", deep, hole)
    m.paint(_mix(m, k("MULTIPLY", deep, 0.55), m.ramp(m.noise((1, 1, 1), 1.5, 4), [(0.35, "#e9d3a4"), (0.65, "#f5e6c4")]), "#c39a5c"))
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.15, (0.06, 0.04, 0.02)
    return m.bump(k("SUBTRACT", 1.0, deep), 0.7, 0.03)


@cached
def crust(color="#b9783a"):
    m = Mat("Crust" + color, color, "Satin", 0.55)
    m.paint(m.ramp(m.noise((1, 1, 2), 3.5, 6, 0.7), [(0.30, shade(color, -0.30)), (0.52, color), (0.75, shade(color, 0.28))]))
    return m.bump(m.noise((1, 1, 1), 14, 5, 0.7), 0.35, 0.02)


@cached
def baked():
    """Cheese crackers: their colour is painted on every point, and the grain of the dough is added here."""
    m = Mat("Baked", "#e39a35", "Matte", 0.72)
    grain = m.ramp(m.noise((1, 1, 1), 16, 5, 0.7), [(0.28, "#b8a08c"), (0.5, "#f4ece4"), (0.75, "#ffffff")])
    m.paint(_mix(m, 1.0, tinted(m), grain, "MULTIPLY"))
    return m.bump(m.noise((1, 1, 1), 34, 4, 0.7), 0.35, 0.010)


@cached
def enamel(color, gloss=0.30):
    """The glossy paint of a tin lunchbox that went to school for years: scratched, and chipped to the grey metal here and there, most of all around its corners."""
    m = Photo("Tin" + color, "white_plaster_02", color, 5.0, 0.18, 0.0, 0.42, tones=0.06, sat=0.1)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, z = fountain._xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    place, t = m.node("ShaderNodeCombineXYZ"), m.node("ShaderNodeTexImage", interpolation="Cubic")
    m.link(k("ADD", k("MULTIPLY", x, 1 / 7), k("MULTIPLY", y, 0.3)), place.inputs[0]); m.link(k("MULTIPLY", z, 1 / 7), place.inputs[1])
    t.image = boss._wear().m
    m.link(place.outputs[0], t.inputs[0])
    w = m.node("ShaderNodeSeparateColor")
    m.link(t.outputs[0], w.inputs[0])
    wide, _, high = size("lunchbox tin")
    dx, dy, dz = k("SUBTRACT", wide / 2, k("ABSOLUTE", x)), k("SUBTRACT", size("lunchbox tin")[1] / 2, k("ABSOLUTE", y)), k("MINIMUM", z, k("SUBTRACT", high, z))
    rim = k("MAXIMUM", k("MINIMUM", dx, dy), k("MINIMUM", k("MAXIMUM", dx, dy), dz))  # Small where two sides meet.
    chips = k("ADD", m.noise((1, 1, 1), 5, 6, 0.75), span(m, rim, 0.14, 0.02, 0.0, 0.11))
    paint = _mix(m, k("MULTIPLY", w.outputs[0], 0.55), m.shade, shade(color, 0.45))
    bare = span(m, chips, 0.71, 0.725)
    paint = _mix(m, span(m, chips, 0.695, 0.71), paint, shade(color, -0.45))
    m.paint(_mix(m, bare, paint, "#8f8a80"))
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = 0.5, gloss * 0.5
    m.bump(k("SUBTRACT", 1.0, bare), 0.5, 0.008)
    return m.bump(m.noise((1, 1, 1), 1.4, 3), 0.15, 0.04)


@cached
def waxed():
    return printed("bench_deli", 0.36, "Satin", None, 0.02)


def uv_of(o, place, name="Print"):
    """Lays a print on a shape. place: from the number of a corner of its mesh to U and V."""
    layer = (o.data.uv_layers.get(name) or o.data.uv_layers.new(name=name)).data
    for l in o.data.loops:
        layer[l.index].uv = place(l.vertex_index)
    return o


# ---- the table ---------------------------------------------------------------------------------------------------------

def bench(x0=LEFT, x1=RIGHT - 0.03, seed=12):
    """Long boards glued together, their top on Z = 0. The front one is rounded by many elbows, and its varnish has worn off there."""
    rng = random.Random(seed)
    thick, nose = hooks.THICK, hooks.NOSE
    cuts = [EDGE, EDGE + 2.9, EDGE + 5.75, EDGE + 8.5, END]
    out, b = [], cuts[1] - 0.004
    m = boss._board(-cuts[1] - 2, -EDGE + thick, rng, "cafeteria", True)
    rub = _math(m, "MULTIPLY", cubby._edges(m, 0.16), span(m, m.noise((1, 0.4, 1), 3.0, 5, 0.7), 0.35, 0.65, 0.15, 0.75))
    m.paint(_mix(m, rub, m.color.links[0].from_socket, "#d0a06a"))
    rings = []
    for x in np.linspace(x0, x1, round((x1 - x0) / 0.16) + 1):
        dent = lambda k: 0.034 * max(0.0, noise.noise(Vector((x * 0.55, k * 0.3, 5.1)))) + 0.05 * max(0.0, noise.noise(Vector((x * 1.9, k * 0.25, 2.7))) - 0.4)
        rings.append([(-b, x, -thick), (-b, x, 0.0), (-EDGE - 1.2, x, 0.0)] + [(-EDGE - y - dent(i) * (i > 0) * 0.8, x, z - dent(i + 5) * (0 < i < 7) * 0.6) for i, (y, z) in enumerate(nose)])
    out.append(_stand(cubby.loft(rings, m, name="Edge"), (0, -1, 0), (1, 0, 0), (0, 0, 1)))
    for a, c in zip(cuts[1:], cuts[2:]):
        out.append(_stand(soft_box(a + 0.003, c - 0.003, -x1, -x0, -thick, rng.uniform(-0.006, 0), boss._board(a - 2, c + 2, rng, "cafeteria"), 0.010, 2, "Top"), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    # What a tall screen shows below the edge: the steel frame that carries the boards, and the floor of the room 72 cm further down.
    grey = real.painted("#4d4a47", 0.45)
    out.append(soft_box(x0, x1, EDGE + 0.55, EDGE + 1.15, -1.35, -thick, grey, 0.05, 3, "Frame"))
    for x in np.arange(x0 + 5, x1, 16.0):
        out.append(kit.cylinder(cm(1.6), -14.4, -1.3, grey, (x, EDGE + 0.9), 24, name="Leg"))
    out.append(kit.box(x0, x1, EDGE - 14, END, -14.6, -14.4, Mat("Below", "#b9aa8c", "Satin", 0.4).mottle(0.06, 0.6), 0, name="Below"))
    return out


def bench_shape(a, b):
    """The same with few faces: a flat top with a round edge, and one upright face below it."""
    edge = [(END, 0.0)] + [(EDGE + y, z) for y, z in hooks.NOSE[1::2]] + [(EDGE + 0.16, -hooks.THICK), (EDGE + 0.16, -3.0)]
    v = [(x, y, LOW + z) for x in (a, b) for y, z in edge]
    n = len(edge)
    return [mesh("Shape", v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], None, smooth=False)]


def sheet_of(w, d, name, curl=0.05, seed=1, rough=0.7):
    """A piece of paper with a print, which does not lie quite flat."""
    o = books._flat_sheet(w, d, printed(name, rough), curl, seed)
    return uv_of(o, lambda i: (o.data.vertices[i].co.x / w + 0.5, o.data.vertices[i].co.y / d + 0.5))


def folded_napkin():
    """A paper napkin as it comes out of its pack: folded twice, so four layers lie on each other, with a note on the top one."""
    w = sized("lunch napkin")[0]
    out, tissue = [], paper("#f4f0e6", 0.3)
    for i, (dx, dy, t) in enumerate(((0.03, 0.02, 0.5), (-0.02, 0.035, -0.4), (0.015, -0.02, 0.3))):
        out += at([books._flat_sheet(w - 0.01, w - 0.01, tissue, 0.03, 5 + i)], dx, dy, 0.006 + 0.012 * i, t)
    return out + at([sheet_of(w, w, "bench_napkin", 0.16, 9, 0.9)], 0, 0, 0.044)


def drips(places, color, seed=1):
    """Drops of juice that nobody has wiped up. places: x, y and radius."""
    m = Mat("Juice" + color, color, "Gloss", 0.06)
    m.b.inputs["Transmission Weight"].default_value = 0.55
    out, rng = [], random.Random(seed)
    for x, y, r in places:
        a = rng.uniform(0, TAU)
        out.append(art._drop(np.array([(x + math.cos(t) * r * (1.15 + 0.12 * math.sin(2 * t + a) + 0.05 * math.sin(5 * t)), y + math.sin(t) * r) for t in np.linspace(0, TAU, 36, endpoint=False)]), 0.035, m, min(0.07, r), 0.15)[0])
    return out


def wet_ring(x, y, r, seed=1):
    """Where something cold has stood: a ring of water that has nearly dried."""
    m = Mat("WetRing%d" % seed, "#6d431f", "Gloss", 0.12)
    m.link(span(m, m.noise((1, 1, 1), 1.6, 5), 0.38, 0.58, 0.05, 0.55), m.b.inputs["Alpha"])
    n = 90
    v = [(x + math.cos(a) * q, y + math.sin(a) * q, 0.004) for q in (r - 0.07, r) for a in np.linspace(0, TAU, n, endpoint=False)]
    return [mesh("WetRing", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m, smooth=False)]


def teaspoon():
    """14 cm of steel, lying on its back along X, its bowl to the right."""
    long, wide = sized("teaspoon")
    m = brushed("#c6c3bb", "X", 0.20)
    s = np.linspace(0, 1, 60)
    half = np.interp(s, [0, 0.03, 0.12, 0.40, 0.62, 0.68, 0.76, 0.86, 0.95, 0.99, 1], [0.02, 0.10, 0.125, 0.065, 0.045, 0.07, 0.24, 0.31, 0.22, 0.09, 0.01]) * wide / 0.62
    rise = np.interp(s, [0, 0.15, 0.45, 0.64, 0.72, 0.86, 1.0], [0.05, 0.03, 0.12, 0.13, 0.05, 0.01, 0.05])
    hollow = np.interp(s, [0, 0.66, 0.76, 0.87, 0.97, 1.0], [0, 0, 0.13, 0.17, 0.06, 0.0])
    q = np.linspace(-1, 1, 17)
    xs, ys = np.repeat(((s - 0.5) * long)[:, None], 17, 1), half[:, None] * q[None]
    z = rise[:, None] + hollow[:, None] * q[None] ** 2 + 0.018 * (1 - q[None] ** 2) * (hollow[:, None] == 0)
    o = art.field(xs, ys, z, m, "Spoon")
    k = o.modifiers.new("Thick", "SOLIDIFY")
    k.thickness = 0.022
    return [o]


def straw_wrapper():
    """The paper sleeve of a straw: torn open at one end, and pushed together like an accordion at the other."""
    long, wide = sized("straw wrapper")
    m = Mat("Wrapper", "#f2eee2", "Matte", 0.75)
    m.b.inputs["Subsurface Weight"].default_value = 0.1
    m.bump(m.noise((1, 1, 1), 24, 4), 0.25, 0.006)
    n, sides, rng = 210, 14, random.Random(4)
    s = np.linspace(0, 1, n)
    push = np.clip((s - 0.42) * 8, 0, 1)
    v = []
    for i, q in enumerate(s):
        x = (q - 0.5) * long
        zig = push[i] * (abs((q * 34) % 2 - 1) - 0.5)
        half, high = wide / 2 * (1.0 + 0.45 * zig), 0.016 + push[i] * (0.050 + 0.024 * zig)
        y = 0.20 * math.sin(q * 4.0 + 0.6) + 0.03 * push[i] * zig
        for k in range(sides):
            a = k / sides * TAU
            rag = (0.05 * noise.noise(Vector((k * 1.3, 0, 2)))) if i == 0 else 0
            v.append((x + rag + 0.25 * zig * 0.05 * math.sin(a), y + math.cos(a) * half, 0.005 + high + math.sin(a) * high * (1 + 0.15 * noise.noise(Vector((q * 40, k, 0))))))
    return [mesh("Wrapper", v, [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(n - 1) for k in range(sides)], m)]


def litter():
    """Flat little things that lie on the table. One simply walks over them, and they tell how big everything is."""
    out = at(folded_napkin(), -2.9, 2.35, 0.0, 9)
    out += at([sheet_of(cm(7.6), cm(7.6), "bench_trade", 0.10, 2)], 15.9, 1.55, 0.002, -14)
    out += at(teaspoon(), 4.3, -0.72, 0.0, 6) + at(straw_wrapper(), 11.6, -0.75, 0.0, -7) + at(fountain.coin(), -6.2, -0.55, 0.0, 30) + at(hooks.button(), 21.15, 2.45, 0.0, -20)
    out += drips(((9.35, 4.55, 0.10), (9.62, 4.40, 0.05), (9.22, 4.30, 0.035), (9.95, 4.62, 0.03)), "#b98f2c", 1) + drips(((21.55, 0.95, 0.11), (21.85, 1.10, 0.05), (21.38, 0.72, 0.04)), "#5b2470", 2)
    out += wet_ring(1.1, 4.5, 0.66, 1) + wet_ring(1.75, 4.15, 0.66, 2)
    rng = random.Random(8)
    heaps = ((12.1, 2.4, 0.5, 20), (19.4, 3.3, 0.45, 30), (19.2, 2.7, 0.3, 14), (4.9, 1.9, 0.4, 14), (24.0, 2.9, 0.5, 12), (-10.5, 2.2, 0.5, 16))
    bread = [((x + rng.gauss(0, s), y + rng.gauss(0, s * 0.7), 0.012), abs(rng.gauss(0, 0.022)) + 0.010) for x, y, s, n in heaps for _ in range(n)]
    dust = [((rng.uniform(LEFT, TRAY), rng.uniform(-1.6, 7), 0.003), rng.choice((0.005, 0.007, 0.010))) for _ in range(420)]
    return out + [bits(bread, Mat("BreadCrumbs", "#d7a860", "Matte", 0.95).mottle(0.25, 18), "Crumbs", 2), bits(dust, Mat("Dust", "#e6d3ae", "Matte", 0.95), "Dust", 3)]


# ---- the tray ----------------------------------------------------------------------------------------------------------

SLOPE = math.atan2(HIGH - LOW, RIGHT - TRAY)
TRAY_Y = 3.20  # The middle of the tray: its front rim is in front of the path, its back rim behind it.


def tray():
    """A cafeteria tray that leans against the next table, lined with waxed paper. Its surface runs from Z = 0 at X = 0 up to where it ends.

    Its rim stands up in front and behind. Where one steps on and off it is worn down flat."""
    long, deep = (RIGHT - TRAY) / math.cos(SLOPE), sized("serving tray")[1]
    m = tray_plastic("mint")
    thick, high = 0.055, 0.34
    steps = [(0.55, 0.0, -thick), (0.34, 0.0, -thick), (0.22, 0.10, -thick), (0.05, 0.92, -thick), (0.0, 0.93, -thick * 0.7), (-0.012, 0.965, -thick * 0.4), (0.0, 1.0, -0.01), (0.045, 1.01, 0), (0.09, 0.99, 0), (0.13, 0.90, 0), (0.27, 0.16, 0), (0.33, 0.045, 0), (0.42, 0.0, 0), (0.60, 0.0, 0)]
    rings = []
    for inset, up, t in steps:
        ring = []
        for x, y in cubby.rounded(long - 2 * inset, deep - 2 * inset, max(0.55 - inset, 0.06), 9):
            ring.append((x, y, up, t))
        rings.append(ring)
    even = []
    for r in rings:  # The same number of points in every ring, evenly along it.
        p = np.array(r + r[:1])
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))])
        q = np.linspace(0, far[-1], 260, endpoint=False)
        even.append(np.stack([np.interp(q, far, p[:, k]) for k in range(4)], 1))
    ends = lambda y: float(np.clip(1 - (deep / 2 - abs(y) - 0.30) / 0.75, 0, 1))
    skin = []
    for r in even:
        skin.append([])
        for x, y, up, t in r:
            k = ends(y)
            k = k * k * (3 - 2 * k)
            skin[-1].append((x, y, up * high * (0.03 + 0.97 * k) + t))
    return at([cubby.loft(skin, m, name="Tray", flat=False)], (RIGHT - TRAY) / 2, 0, (HIGH - LOW) / 2, roll=-math.degrees(SLOPE))


def deli_paper():
    """The red and white paper in the tray. It follows the tray closely where heroes walk, and only its corners in front and behind have curled up."""
    w, d = sized("deli paper")
    nx, ny = 121, 153
    xs, ys = np.meshgrid(np.linspace(-w / 2, w / 2, nx), np.linspace(-d / 2, d / 2, ny))
    h, _, _ = art.crumple(xs * 1.25 + 4, ys * 1.25 + 9)
    z = 0.020 + np.clip((h - h.mean()) * 0.42, -0.016, 0.026)
    for sx, sy, much, reach in ((-1, -1, 0.40, 0.85), (1, 1, 0.30, 1.0), (1, -1, 0.10, 0.9), (-1, 1, 0.12, 0.8)):
        far = (w / 2 - sx * xs) + (d / 2 - sy * ys)
        lift = np.clip(1 - far / reach, 0, 1)
        z += much * lift ** 2
        xs, ys = xs - sx * 0.25 * lift ** 2 * (much > 0.2), ys - sy * 0.25 * lift ** 2 * (much > 0.2)
    o = art.field(xs, ys, z, waxed(), "DeliPaper")
    # The light sees the creases much deeper than they are, as the feet of heroes have to stay on the ground.
    h2, _, _ = art.crumple(xs * 0.8 + 21, ys * 0.8 + 3)
    gy, gx = np.gradient(z + (h - h.mean()) * 2.2 + (h2 - h2.mean()) * 3.0, d / (ny - 1))
    way = np.stack([-gx, -gy, np.ones_like(z)], -1).reshape(-1, 3)
    o.data.normals_split_custom_set_from_vertices(way / np.linalg.norm(way, axis=1, keepdims=True))
    uv_of(o, lambda i: (i % nx / (nx - 1), i // nx / (ny - 1)))
    return o


def ramp():
    """From (0, 0, 0) up to (7, 0, 1), the middle of its depth at Y = 0."""
    mid = ((RIGHT - TRAY) / 2, 0, (HIGH - LOW) / 2)
    rng = random.Random(6)
    loose = [((rng.gauss(0.8, 0.9), rng.gauss(3.05, 0.2), 0.05), abs(rng.gauss(0, 0.02)) + 0.012) for _ in range(26)]
    on = at([deli_paper()], 0.05, 0.10, 0, 1.6) + [bits(loose, Mat("TrayCrumbs", "#c98d43", "Matte", 0.95).mottle(0.2, 18), "TrayCrumbs", 4)]
    for i, (x, y, turn, cut) in enumerate(((1.15, 2.85, 14, None), (1.95, 3.05, -32, None), (0.35, 3.10, 50, (30, 0.05)))):
        on += at(cracker(40 + i, cut), x, y, 0.06, turn)
    return tray() + at(at(on, roll=-math.degrees(SLOPE)), *mid)


# ---- juice boxes -------------------------------------------------------------------------------------------------------

FLAVOURS = {"apple": ("#4a9834", "#3d8a2c"), "orange": ("#f0941e", "#e2622a"), "berry": ("#763e96", "#7d2f8e")}
ATLAS = (23.4, 10.5)


def straw(path, color, r=size("straw")[0] / 2):
    """A white straw with a coloured stripe and its bellows, where it bends most."""
    p = np.asarray(path, float)
    out = [pipe(p, r, plastic("#f4f1e8", 0.34), 16, name="Straw")]
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    turn = np.array([way[max(i - 1, 0)] @ way[min(i + 1, len(p) - 1)] for i in range(len(p))])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    mid, ribs = far[int(np.argmin(turn))], []
    for i in range(13):  # Rings that are a little wider than the straw.
        s = mid + (i - 6) * 0.036
        q = Vector([np.interp(s, far, p[:, k]) for k in range(3)])
        o = lathe([(r * 0.96, -0.014), (r * 1.22, 0.0), (r * 0.96, 0.014)], plastic("#f4f1e8", 0.34), sides=16, name="Bellows")
        o.matrix_world = Matrix.Translation(q) @ Vector([np.interp(s, far, way[:, k]) for k in range(3)]).to_track_quat("Z", "Y").to_matrix().to_4x4()
        ribs.append(o)
    side = np.cross(way, (0.3, 1, 0.2))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(way, side)
    for k in range(2):  # The stripe winds around it.
        a = far * 3.2 + k * math.pi
        line = p + (side * np.cos(a)[:, None] + other * np.sin(a)[:, None]) * r * 0.97
        out.append(pipe(line, r * 0.16, plastic(color, 0.35), 6, name="Stripe"))
    # One sees that it is hollow.
    end = lathe([(r * 0.70, 0.002), (0, 0.002)], Mat("StrawHole", "#6d675c", "Matte", 0.9), sides=16, name="Hole")
    end.matrix_world = Matrix.Translation(Vector(p[-1])) @ Vector(way[-1]).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return out + ribs + [end]


def juice_box(kind="apple", seed=1, high=None, sip=True):
    """A juice box of 200 ml, standing on Z = 0 with its front to -Y: 5.2 x 3.9 x 10.5 cm. high: how deep it is, if it must fit exactly when it lies down."""
    w, d, h = size("juice box")
    d = high or d
    m = printed("bench_juice_" + kind, 0.34, "Satin", None, 0.03, coat=0.35)
    rng, r = random.Random(seed), 0.035
    spots = []  # Around the box: where, and which place of the print.
    u = 0.0
    for (ax, ay), (bx, by), long, wide in (((-1, -1), (1, -1), w, 5.2), ((1, -1), (1, 1), d, 3.9), ((1, 1), (-1, 1), w, 5.2), ((-1, 1), (-1, -1), d, 3.9)):
        for s in [0, 0.25 * r / long, 0.6 * r / long, r / long] + list(np.linspace(0, 1, 13)[1:-1]) + [1 - r / long, 1 - 0.6 * r / long, 1 - 0.25 * r / long]:
            x, y = (ax + (bx - ax) * s) * w / 2, (ay + (by - ay) * s) * d / 2
            cx, cy = np.clip(x, r - w / 2, w / 2 - r), np.clip(y, r - d / 2, d / 2 - r)
            if (x - cx) and (y - cy) or min(s, 1 - s) * long < r:
                q = Vector((x - cx, y - cy)).normalized() * r if (x - cx or y - cy) else Vector((0, 0))
                x, y = cx + q.x, cy + q.y
            spots.append((x, y, u + s * wide, s, (ax + bx) / 2, (ay + by) / 2))
        u += wide
    # It bulges a little, and small hands have squeezed it.
    tall = [(0.0, r), (r * 0.3, r * 0.3), (r, 0.0)] + [(z, 0.0) for z in np.linspace(0, h, 26)[1:-1]] + [(h - r, 0.0), (h - r * 0.3, r * 0.3), (h, r)]
    rings, places = [], []
    for z, in_ in tall:
        ring = []
        for x, y, u, s, nx, ny in spots:
            flat = (4 * s * (1 - s)) * math.sin(math.pi * z / h)
            out_ = flat ** 0.7 * (0.006 if ny else 0.018) + flat * 0.030 * (min(0, noise.noise(Vector((x * 1.5 + seed, y * 1.5, z * 1.1)))) if nx else 0.4 * min(0, noise.noise(Vector((x * 1.5 + seed, y * 1.5, z * 1.1)))))
            k = 1 - in_ / (w / 2), 1 - in_ / (d / 2)
            ring.append((x * k[0] + nx * out_, y * k[1] + ny * out_, z))
            places.append((u / ATLAS[0], z / h))
        rings.append(ring)
    n = len(spots)
    v = [p for g in rings for p in g]
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rings) - 1) for i in range(n)]
    body = mesh("JuiceBox", v, f, m)
    layer = body.data.uv_layers.new(name="Print").data
    for q in body.data.polygons:
        ids = [body.data.loops[l].vertex_index for l in q.loop_indices]
        over = max(places[i][0] for i in ids) - min(places[i][0] for i in ids) > 0.5
        for l, i in zip(q.loop_indices, ids):
            a, b = places[i]
            layer[l].uv = (18.2 / ATLAS[0] if over and a < 0.1 else a, b)
    out = [body]
    for z, ring, low in ((h, rings[-1], 0.0), (0.0, rings[0], 3.9)):
        o = mesh("End", ring, [tuple(range(n))], m, smooth=False)
        out.append(uv_of(o, lambda i, ring=ring, low=low: ((18.2 + (ring[i][0] / w + 0.5) * 5.2) / ATLAS[0], 1 - (low + (0.5 - ring[i][1] / d) * 3.9) / ATLAS[1])))
    bare = lambda o: uv_of(o, lambda i: (19.0 / ATLAS[0], 1 - 8.9 / ATLAS[1]))
    # The seam over its top, and the two ears that are glued down at its sides.
    out.append(bare(soft_box(-w / 2 + 0.02, w / 2 - 0.02, 0.10, 0.25, h - 0.01, h + 0.012, m, 0.006, 2, "Seam")))
    for s in (-1, 1):
        ear = [(s * (w / 2 + 0.008), -d / 2 + 0.03, h - 0.03), (s * (w / 2 + 0.008), d / 2 - 0.03, h - 0.03), (s * (w / 2 + 0.022), 0.03, h - 0.40), (s * (w / 2 + 0.022), -0.03, h - 0.40)]
        o = bare(mesh("Ear", ear, [(0, 1, 2, 3)], m, smooth=False))
        o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.014
        out.append(o)
    if sip:
        x, y = cm(-1.45), -d / 2 + d * 1.15 / 3.9
        up = [(x, y, h - 0.25), (x + 0.005, y, h + 0.10), (x + 0.02, y, h + cm(2.6)), (x + 0.06, y - 0.01, h + cm(3.3)), (x + 0.20, y - 0.02, h + cm(4.0)), (x + cm(3.0), y - 0.06, h + cm(4.9)), (x + cm(4.6), y - 0.10, h + cm(5.5))]
        out += straw(curve(up, 9), FLAVOURS[kind][1])
        out.append(lathe([(cm(0.42), 0.004), (cm(0.30), 0.014), (cm(0.22), 0.0)], steel("#c9cacc", 0.3), (x, y, h), 20, "Foil"))
    return out


def fallen_box(kind, seed, mirror):
    """The same box lying on its back, its front looking up, 2.1 long and 0.8 high. Its straw has bent where it hit the table."""
    h = size("juice box")[2]
    high = 0.8 - 0.006
    out = juice_box(kind, seed, high, sip=False)
    x, y = cm(-1.45), -0.06
    path = [(x, y, h - 0.2), (x, y, h + 0.08), (x + 0.01, y, h + 0.22), (x + 0.05, y - 0.01, h + 0.32), (x + 0.17, y - 0.05, h + 0.40), (x + 0.40, y - 0.13, h + 0.43), (x + 0.62, y - 0.20, h + 0.42)]
    out += straw(curve(path, 9), FLAVOURS[kind][1])
    out.append(lathe([(cm(0.42), 0.004), (cm(0.30), 0.014), (cm(0.22), 0.0)], steel("#c9cacc", 0.3), (x, y, h), 20, "Foil"))
    bpy.context.view_layer.update()
    # Its front (-Y) looks up, its top (+Z) to the right.
    lie = Matrix(((0, 0, 1, -h / 2), (-1, 0, 0, 0), (0, -1, 0, high / 2), (0, 0, 0, 1)))
    for o in out:
        o.matrix_world = lie @ o.matrix_world
    return at(out, turn=180) if mirror else out


# ---- sandwiches --------------------------------------------------------------------------------------------------------

def _profile(h):
    """Across a wrapped sandwich, from the middle of its top around its edge to the middle of its bottom: how far out (0 to 1) and how high."""
    line = [(0, h), (0.40, h * 1.0), (0.74, h * 0.99), (0.90, h * 0.90), (0.985, h * 0.68), (1.0, h * 0.45), (0.985, h * 0.22), (0.94, h * 0.06), (0.86, 0.0), (0.0, 0.0)]
    return np.array(line)


def wrapping(w, d, h, seed=1, hole=None):
    """Foil around something flat. It is made from the flat sheet, which has sharp creases of three sizes and smooth places between them.

    hole: a function that says for a place on the sheet whether the foil is torn away there, and how near its edge is."""
    rng = np.random.default_rng(seed)
    prof = _profile(h)
    a, b = w / 2 - 0.045, d / 2 - 0.045
    real_ = np.concatenate([[0], np.cumsum(np.hypot(np.diff(prof[:, 0]) * (a + b) / 2, np.diff(prof[:, 1])))])
    reach = real_[-1] - 0.35 * min(1, w / 2)  # Nobody sees the middle of its bottom.
    gap = min(0.036, reach / 22)
    g = np.arange(-reach - gap, reach + gap, gap)
    px, py = (q.ravel() for q in np.meshgrid(g, g))
    px, py = px + rng.uniform(-0.46, 0.46, px.shape) * gap, py + rng.uniform(-0.46, 0.46, py.shape) * gap
    keep = np.hypot(px, py) < reach
    px, py = px[keep], py[keep]
    far, angle = np.hypot(px, py), np.arctan2(py, px)
    edge = np.clip((far - 0.6) / 0.35, 0, 1)
    off = np.zeros_like(px)
    for i, (wide, flat, fold, share) in enumerate(((0.66, 0.050, 0.034, 0.8), (0.29, 0.026, 0.024, 0.7), (0.13, 0.011, 0.012, 0.6))):
        high, ridge = art._facets(px * (1.0 if i else 0.8), py, wide, seed * 3 + 40 * i, 0.018, share)
        off += (flat * high + fold * ridge) * (0.65 + 0.55 * edge)
    # Around the edge the sheet had too much room and lies in folds.
    fold = np.abs(((angle / TAU * 17 + 0.55 * np.sin(angle * 3 + seed) + 0.25 * np.sin(far * 4)) % 1) * 2 - 1) ** 1.6
    off += edge * (fold - 0.5) * 0.055
    # Where the two ends of the sheet were folded over each other there is a step across the top.
    step = py - 0.20 - 0.05 * np.sin(px * 2.3 + seed) - 0.03 * np.sin(px * 7)
    off += 0.030 * np.clip(-step / 0.03, 0, 1) * (1 - edge) + 0.02 * np.exp(-(step / 0.05) ** 2) * (1 - edge)
    out_, z = np.interp(far, real_, prof[:, 0]), np.interp(far, real_, prof[:, 1])
    slope = np.interp(far + 0.03, real_, prof[:, 1]) - np.interp(far - 0.03, real_, prof[:, 1]), np.interp(far + 0.03, real_, prof[:, 0]) - np.interp(far - 0.03, real_, prof[:, 0])
    size_ = np.hypot(slope[0], slope[1] * (a + b) / 2) + 1e-9
    nz, nr = slope[1] * (a + b) / 2 / size_, -slope[0] / size_
    n = 5.5 if hole else 4.2
    round_ = (np.abs(np.cos(angle)) ** n + np.abs(np.sin(angle)) ** n) ** (-1 / n)
    x, y = np.cos(angle) * round_ * out_ * a, np.sin(angle) * round_ * out_ * b
    near = np.zeros_like(x)
    gone = np.zeros(len(x), bool)
    if hole:
        gone, near = hole(x, y, z)
        off = np.maximum(off, 0.0)  # There is something hard inside.
        off += near * (0.07 + 0.04 * np.sin(px * 4 + py * 3))  # The torn edge stands off.
    x, y, z = x + np.cos(angle) * nr * off, y + np.sin(angle) * nr * off, z + nz * off
    top = np.sort(z)[-max(2, len(z) // 90)]
    z = np.where(z > 0.2, 0.2 + (z - 0.2) * (h - 0.2) / (top - 0.2), z)
    z = np.maximum(np.where(near > 0, z, np.minimum(z, h + 0.012)), 0.0)
    got = geometry.delaunay_2d_cdt([Vector(q) for q in zip(px, py)], [], [], 0, 1e-7)
    faces = [t for t in got[2] if not gone[list(t)].any()]
    o = mesh("Foil", list(zip(x, y, z)), faces, foil())
    return [o]


def slice_of_bread(z, seed=1):
    """A slice of toast bread, lying. Its crust is thin and brown, and a little higher than its crumb."""
    w, d, t = sized("bread")
    line = art.smooth(np.array([(-0.47, -0.48), (0.47, -0.48), (0.50, -0.42), (0.485, 0.0), (0.50, 0.25), (0.45, 0.43), (0.25, 0.50), (0.0, 0.48), (-0.25, 0.50), (-0.45, 0.43), (-0.50, 0.25), (-0.485, 0.0), (-0.50, -0.42)]) * (w, d), 8, True)
    ring = lambda k, h: [(x * k, y * k, z + h + 0.012 * noise.noise(Vector((x * 2, y * 2, seed)))) for x, y in line]
    side = cubby.loft([ring(0.93, 0.0), ring(0.962, 0.012), ring(0.986, 0.05), ring(1.0, t * 0.5), ring(0.986, t - 0.05), ring(0.962, t - 0.012), ring(0.935, t)], crust(), (True, False), "Crust", False)
    inner = []
    for k in (0.937, 0.88, 0.75, 0.55, 0.35, 0.15, 0.01):
        inner.append([(x * k, y * k, z + t - 0.006 + 0.016 * noise.noise(Vector((x * k * 3, y * k * 3, seed + 4)))) for x, y in line])
    return [side, cubby.loft(inner, crumb(), (False, True), "Slice", False)]


def sandwich():
    """Two slices with ham, cheese and lettuce: 11 x 10 x 3 cm."""
    w, d, t = sized("bread")
    out = slice_of_bread(0.02, 1) + slice_of_bread(0.02 + t + 0.13, 2)
    z = 0.02 + t
    ham = Mat("Ham", "#dc9a92", "Satin", 0.35).mottle(0.10, 4)
    ham.b.inputs["Subsurface Weight"].default_value = 0.2
    cheese = Mat("Cheese", "#f0ad2e", "Satin", 0.38).mottle(0.03, 2)
    cheese.b.inputs["Subsurface Weight"].default_value, cheese.b.inputs["Subsurface Radius"].default_value = 0.25, (0.08, 0.05, 0.02)
    green = Mat("Lettuce", "#6ba33a", "Satin", 0.40)
    green.paint(green.ramp(green.noise((1, 1, 1), 3.5, 5), [(0.32, "#3f7a22"), (0.55, "#73ab3e"), (0.78, "#b4d27a")]))
    green.b.inputs["Transmission Weight"].default_value = 0.10

    def ruffled(mat, z, wide, deep, wave, many, thick, seed, turn=0.0, drop=0.0, name="Filling"):
        q = np.linspace(-1, 1, 46)
        u, v = np.meshgrid(q, q)
        rim = np.maximum(np.abs(u), np.abs(v))
        a = np.arctan2(v, u)
        edge = np.clip((rim - 0.72) / 0.28, 0, 1)
        h = z + wave * edge * np.sin(a * many + 2 * np.sin(a * 3 + seed)) - drop * edge ** 2
        k = 1 + 0.03 * np.sin(a * 5 + seed) + (0.04 * np.sin(a * many * 1.7) * edge if wave > 0.02 else 0)
        o = art.field(u * wide / 2 * k, v * deep / 2 * k, h, mat, name)
        o.modifiers.new("Thick", "SOLIDIFY").thickness = thick
        return at([o], turn=turn)
    out += ruffled(ham, z + 0.035, w * 0.99, d * 0.98, 0.012, 9, 0.025, 1, 3, 0.02, "Ham")
    out += ruffled(ham, z + 0.060, w * 0.96, d * 1.01, 0.012, 7, 0.025, 4, -4, 0.01, "Ham")
    out += ruffled(cheese, z + 0.090, w * 0.95, w * 0.89, 0.0, 1, 0.030, 2, 7, 0.06, "Cheese")
    out += ruffled(green, z + 0.130, w * 1.03, d * 1.05, 0.040, 17, 0.010, 3, 0, 0.0, "Lettuce")
    return out


def foil_sandwich(open_=False, seed=1):
    """A sandwich in foil, 12 x 10.5 x 3.25 cm. open_: somebody has torn it open at its right corner in front, and has gone to find a seat."""
    w, d, h = 2.4, 2.1, 0.65
    if not open_:
        return wrapping(w, d, h, seed)
    rng = random.Random(seed)

    def hole(x, y, z):
        """Torn away from the corner in front on the right, except below."""
        along = x * 0.66 + y * 0.75
        line = (x * 0.75 - y * 0.66) - 0.47 + 0.10 * np.sin(along * 5.1 + 1) + 0.05 * np.sin(along * 13) + 0.04 * np.sin(along * 29)
        gone = (line > 0) & (z > 0.045)
        return gone, np.where(gone | (z < 0.045), 0, np.clip(1 + line / 0.17, 0, 1))
    out = wrapping(w, d, h, seed, hole) + at(sandwich(), 0.045, -0.01, 0.0)
    scraps = at(wrapping(0.42, 0.30, 0.16, 9), 1.10, -0.92, 0.0, 30)  # The piece that came off, rolled into a ball.
    crumbs = [((rng.gauss(0.95, 0.18), rng.gauss(-0.75, 0.16), 0.02), rng.uniform(0.01, 0.03)) for _ in range(24)]
    return out + scraps + [bits(crumbs, crumb(), "Crumbs", 2)]


# ---- crackers ----------------------------------------------------------------------------------------------------------

def cracker(seed=1, cut=None):
    """A cheese cracker of 4.8 x 4.8 x 0.5 cm with nine holes and grains of salt, lying on Z = 0. cut: (angle, where) of a break, to keep only what is left of it."""
    w, _, t = size("cracker")
    rng, n = random.Random(seed), 35
    q = np.linspace(-1, 1, n)
    u, v = np.meshgrid(q, q)
    # Its edge was cut with a wavy knife.
    wave = lambda s: 0.030 * np.cos(s * math.pi * 9)
    x = (u * (1 - 0.03 * v ** 2) + np.sign(u) * np.abs(u) ** 24 * wave(v)) * w / 2 * 0.97
    y = (v * (1 - 0.03 * u ** 2) + np.sign(v) * np.abs(v) ** 24 * wave(u)) * w / 2 * 0.97
    lump = np.array([[noise.noise(Vector((a * 5, b * 5, seed * 3.7))) for a, b in zip(r, s)] for r, s in zip(x, y)])
    soft = np.array([[noise.noise(Vector((a * 1.7, b * 1.7, seed * 1.3))) for a, b in zip(r, s)] for r, s in zip(x, y)])
    rim = np.maximum(np.abs(u), np.abs(v))
    hole = np.zeros_like(x)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            hole = np.maximum(hole, np.clip(1.25 - np.hypot(u - i * 0.56, v - j * 0.56) / 0.085, 0, 1))
    z = t * (0.80 + 0.22 * lump + 0.10 * soft - 0.35 * np.clip((rim - 0.90) / 0.10, 0, 1) ** 2) - 0.055 * hole + 0.05 * (soft - 0.2) * rim
    low, gold, brown, dark = (np.array(srgb(c)) for c in ("#d98a26", "#eba63c", "#b8691c", "#6f3c10"))
    k = np.clip(0.5 + 1.1 * lump, 0, 1)[..., None]
    c = low * (1 - k) + gold * k
    toast = np.clip((rim - 0.72) / 0.28, 0, 1) * 0.70 + np.clip(lump * 1.9 - 0.15, 0, 0.6) + np.clip(soft * 1.2, 0, 0.35)
    c = c + (brown - c) * np.clip(toast, 0, 0.9)[..., None]
    c = c + (dark - c) * (hole ** 0.6 * 0.95)[..., None]
    o = art.field(x, y, z, baked(), "Cracker")
    tint(o, c.reshape(-1, 3))
    gone = lambda a, b: False
    if cut:
        s, e = math.sin(math.radians(cut[0])), math.cos(math.radians(cut[0]))
        gone = lambda a, b: a * e + b * s > cut[1] + 0.05 * noise.noise(Vector((a * 7, b * 7, seed))) + 0.03 * noise.noise(Vector((a * 21, b * 21, seed)))
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[p for p in bm.verts if gone(p.co.x, p.co.y)], context="VERTS")
        bm.to_mesh(o.data)
        bm.free()
    thick = o.modifiers.new("Thick", "SOLIDIFY")
    thick.thickness, thick.offset = t * 0.78, -1
    salt = [((a, b, t * 0.84), rng.uniform(0.008, 0.016)) for a, b in ((rng.uniform(-0.38, 0.38), rng.uniform(-0.38, 0.38)) for _ in range(30)) if not gone(a, b)]
    return [o] + ([bits(salt, Mat("Salt", "#fbf6ea", "Gloss", 0.25), "Salt", seed)] if salt else [])


NET = (19.6, 27.5)  # The picture of the cracker box, in centimetres.


def _board_inside():
    return card("#b9a88c")


def cracker_box():
    """A box of cheese crackers on its side: 2.5 wide with its flaps, 1.4 deep, 1.35 high. It is open on the left, where the heroes come from."""
    d, h, x0, x1, r, t = 1.40, 1.35, -1.02, 1.25, 0.022, 0.022
    m, raw = printed("bench_crackers", 0.38, "Satin", None, 0.03, coat=0.25), _board_inside()
    # Around it from the fold above and behind: over the top, down the front, below and up the back.
    sides = (((1, 1), (-1, 1), 7.0), ((-1, 1), (-1, -1), 6.75), ((-1, -1), (1, -1), 7.0), ((1, -1), (1, 1), 6.75))
    spots, far = [], 0.0
    for (ay, az), (by, bz), long in sides:
        for s in [0, 0.012, 0.03] + list(np.linspace(0, 1, 9)[1:-1]) + [0.97, 0.988]:
            y, z = (ay + (by - ay) * s) * d / 2, (az + (bz - az) * s) * h / 2
            cy, cz = np.clip(y, r - d / 2, d / 2 - r), np.clip(z, r - h / 2, h / 2 - r)
            q = Vector((y - cy, z - cz))
            if q.length > r:
                q = q.normalized() * r
            dent = 4 * s * (1 - s)
            spots.append((cy + q.x, cz + q.y, far + s * long, dent, (ay + by) / 2, (az + bz) / 2))
        far += long
    spots.append((*spots[0][:2], far, 0, 0, 0))
    xs, n = np.linspace(x0, x1, 20), len(spots)
    v, uv = [], []
    for x in xs:
        for y, z, w, dent, ny, nz in spots:
            k = 0.035 * dent * (noise.noise(Vector((x * 1.4, w * 0.5, 2))) - 0.15) * (1 if nz < 1 else 0.4)  # Heroes stand on its top.
            v.append((x, y + ny * k, h / 2 + z + nz * k))
            uv.append(((x - x0) / (x1 - x0), 1 - w / NET[1]))
    body = mesh("CrackerBox", v, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(xs) - 1) for i in range(n - 1)], m)
    uv_of(body, lambda i: (uv[i][0] * 12.5 / NET[0], uv[i][1]))

    def carton(o, flip=False):
        o.data.materials.append(raw.m)
        s = o.modifiers.new("Card", "SOLIDIFY")
        s.thickness, s.offset, s.material_offset, s.material_offset_rim = t, -1, 1, 1
        return o
    out = [carton(body)]
    end = mesh("End", [(x1 - 0.008, -d / 2 + 0.012, 0.012), (x1 - 0.008, d / 2 - 0.012, 0.012), (x1 - 0.008, d / 2 - 0.012, h - 0.012), (x1 - 0.008, -d / 2 + 0.012, h - 0.012)], [(0, 1, 2, 3)], m, smooth=False)
    corner = ((12.6, 6.75), (19.6, 6.75), (19.6, 0), (12.6, 0))
    out.append(uv_of(end, lambda i: (corner[i][0] / NET[0], 1 - corner[i][1] / NET[1])))

    def flap(long, wide, place, print_):
        """One of its four flaps, with cut corners and a soft bend. place puts it; its fold lies on Y."""
        c, rows = 0.10, 8
        pts, where = [], []
        for i in range(rows + 1):
            a = i / rows
            half = wide / 2 - 0.012 - c * max(0, (a * long - (long - c)) / c) ** 2 * 0.8
            for b in np.linspace(-1, 1, 7):
                pts.append((a * long, b * half, 0.05 * a * a * (1 + 0.3 * b)))
                where.append((print_[0] + a * long * 5, print_[1] + b * half * 5))
        o = mesh("Flap", pts, [(i * 7 + j, i * 7 + j + 1, i * 7 + j + 8, i * 7 + j + 7) for i in range(rows) for j in range(6)], m)
        return move([carton(uv_of(o, lambda i: (where[i][0] / NET[0], 1 - where[i][1] / NET[1])))], *place[:1], **place[1])
    plain = (14.0, 12.0)
    # Below it lies flat with crackers on it, the one on top was ripped off, and the two at the sides stick out.
    out += flap(0.40, d, ((x0, 0, 0.022), dict(turn=180, tilt=180, roll=0)), plain)
    out += flap(0.11, d, ((x0, 0, h - 0.012), dict(turn=180, roll=-22)), plain)
    out += move(flap(0.34, h, ((0, 0, 0), dict(tilt=90)), plain), (x0, -d / 2 + 0.012, h / 2), turn=180 + 112)
    out += move(flap(0.34, h, ((0, 0, 0), dict(tilt=90)), plain), (x0, d / 2 - 0.012, h / 2), turn=180 - 24)
    # The bag inside, pushed back, and crackers that slide out of it.
    bag = wrapping(1.9, 1.28, 1.20, 5)
    for o in bag:
        o.data.materials.clear()
        film = Mat("CrackerBag", "#ded6c4", "Satin", 0.30)
        film.b.inputs["Subsurface Weight"].default_value = 0.1
        o.data.materials.append(film.m)
    out += at(bag, 0.26, 0, 0.03)
    for i, (x, y, z, turn, tilt, roll) in enumerate(((-1.0, -0.10, 0.06, 10, 0, 4), (-0.97, 0.10, 0.17, -14, 2, 2), (-0.84, -0.06, 0.28, 9, -2, -7), (-0.72, -0.04, 0.40, -6, 2, -16), (-0.62, 0.06, 0.52, 4, 3, -26), (-0.50, -0.05, 0.66, -8, -2, -38), (-0.40, 0.06, 0.82, 8, 2, -50))):
        out += at(cracker(i + 1), x, y, z, turn, tilt, roll)
    rng = random.Random(3)
    crumbs_ = [((rng.gauss(-1.25, 0.10), rng.gauss(0, 0.35), 0.015), rng.uniform(0.008, 0.026)) for _ in range(30)]
    return out + [bits(crumbs_, Mat("CrackerCrumbs", "#dd9433", "Matte", 0.9).mottle(0.2, 20), "Crumbs", 2)]


def scrap(w, d, print_, seed, ragged=(1, 1, 0, 0), curl=0.05, flip=False):
    """A torn piece of the cracker box lying flat. print_: which place of its picture is in the middle. ragged: which sides were torn: right, left, back, front."""
    nx, ny = 40, 26
    u, v = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny))
    rag = lambda s, k: 0.07 * np.array([noise.noise(Vector((q * 2.3, k, seed))) for q in s.ravel()]).reshape(s.shape) + 0.035 * np.array([noise.noise(Vector((q * 9, k, seed))) for q in s.ravel()]).reshape(s.shape)
    x = u * w / 2 + np.clip(u, 0, 1) ** 6 * ragged[0] * rag(v, 1) * 2 - np.clip(-u, 0, 1) ** 6 * ragged[1] * rag(v, 2) * 2
    y = v * d / 2 + np.clip(v, 0, 1) ** 6 * ragged[2] * rag(u, 3) * 2 - np.clip(-v, 0, 1) ** 6 * ragged[3] * rag(u, 4) * 2
    h, _, _ = art.crumple(x * 1.3 + seed * 5, y * 1.3)
    z = 0.03 + np.clip(h - h.mean(), -0.03, 0.06) + curl * (np.abs(u) ** 3 * np.abs(v) ** 2 + 0.3 * np.abs(u) ** 4)
    o = art.field(x, y, z, printed("bench_crackers", 0.38, "Satin", None, 0.03, coat=0.25), "Scrap")
    px, py = print_[0] + x.ravel() * 5, print_[1] - y.ravel() * 5
    uv_of(o, lambda i: (px[i] / NET[0], 1 - py[i] / NET[1]))
    o.data.materials.append(_board_inside().m)
    s = o.modifiers.new("Card", "SOLIDIFY")
    s.thickness, s.offset, s.material_offset, s.material_offset_rim = 0.022, -1, 1, 1
    if flip:
        for p in o.data.polygons:
            p.material_index = 1
    return [o]


def broken_crackers():
    """The box after a blow: torn, trodden flat, and its crackers all around it. 15 x 10 cm, nothing higher than 2 cm."""
    out = at(scrap(1.9, 1.28, (6.6, 17.2), 2, (1, 1, 1, 0), 0.04, True), -0.18, 0.10, 0.0, 5)
    out += at(scrap(1.95, 1.20, (5.6, 3.5), 5, (1, 1, 0, 1), 0.05), 0.02, 0.16, 0.07, -9, 1, -1)
    out += at(scrap(0.75, 0.62, (16.1, 3.3), 8, (1, 0, 1, 0), 0.06), -1.08, -0.52, 0.01, 28)
    out += at(scrap(0.9, 0.40, (10.6, 9.6), 11, (1, 1, 0, 1), 0.05), 0.72, 0.86, 0.0, -14)
    for i, (x, y, z, turn, tilt, roll, cut) in enumerate((
            (-1.20, 0.34, 0.01, 20, 0, 0, None), (0.98, -0.58, 0.01, -15, 0, 0, None), (0.66, 0.14, 0.19, 24, 2, -2, None),
            (-0.28, -0.72, 0.01, 8, 0, 0, (20, 0.06)), (0.06, -0.76, 0.01, -2, 0, 0, (200, 0.10)), (1.24, 0.04, 0.01, 65, 0, 0, (80, 0.02)), (1.22, 0.58, 0.01, -50, 0, 0, (300, -0.12)),
            (-0.62, -0.10, 0.17, -40, 1, 2, (140, 0.0)), (-0.72, 0.92, 0.01, 10, 0, 0, (250, -0.10)), (-0.10, 0.94, 0.01, 75, 0, 0, (10, -0.05)))):
        out += at(cracker(20 + i, cut), x, y, z, turn, tilt, roll)
    rng = random.Random(7)
    near = [(rng.gauss(0, 0.75), rng.gauss(0, 0.5)) for _ in range(150)]
    at(out, 0, 0, 0.05)  # Some pieces are bent a little below the table.
    return out + [bits([((x, y, 0.018), abs(rng.gauss(0, 0.022)) + 0.008) for x, y in near if abs(x) < 1.55 and abs(y) < 1.1], Mat("CrackerCrumbs", "#dd9433", "Matte", 0.9).mottle(0.2, 20), "Crumbs", 2)]


# ---- lunchboxes --------------------------------------------------------------------------------------------------------

def tin(color, picture=None, grip="#2a2626", name=None, seed=1):
    """A lunchbox of pressed tin as grandparents had them: 21 x 8.5 x 17 cm and the handle on top. Its front is at Y = -depth / 2."""
    w, d, h = size("lunchbox tin")
    m, bare = enamel(color), steel("#bdb8ac", 0.28)
    f = -d / 2
    outline = lambda a: [(x, z + h / 2) for x, z in cubby.rounded(w - 2 * a, h - 2 * a, max(0.42 - a, 0.05), 10)]
    # From the picture over the raised bead and the rounded edge to the seam, and then the deeper half behind it.
    steps = [(0.33, f + 0.075), (0.30, f + 0.072), (0.255, f + 0.020), (0.21, f + 0.0), (0.165, f + 0.008), (0.13, f + 0.045), (0.10, f + 0.050), (0.055, f + 0.060), (0.018, f + 0.10), (0.0, f + 0.17),
             (0.0, f + 0.42), (-0.022, f + 0.44), (-0.022, f + 0.485), (0.030, f + 0.50), (0.030, f + 0.52), (0.0, f + 0.535), (0.0, -f - 0.17), (0.018, -f - 0.10), (0.055, -f - 0.06), (0.10, -f - 0.05), (0.165, -f - 0.01), (0.25, -f - 0.02), (0.33, -f - 0.075)]
    dent = lambda x, z: 0.03 * min(0, noise.noise(Vector((x * 0.9, z * 0.9, seed * 5))) + 0.1)
    rings = [[(x * (1 + (dent(y * 3, z) if 0.2 < i / len(steps) < 0.8 else 0)), y, z) for x, z in outline(a)] for i, (a, y) in enumerate(steps)]
    out = [cubby.loft(rings, m, name="Tin", flat=False)]
    if picture:
        ring = outline(0.315)
        k = (w - 0.63, h - 0.63)
        grid = np.array(ring)
        mid = grid.mean(0)
        v, faces, n = [], [], len(ring)
        for s in (1.0, 0.75, 0.5, 0.25, 0.01):
            v += [(mid[0] + (x - mid[0]) * s, f + 0.066 - 0.022 * (1 - s * s), mid[1] + (z - mid[1]) * s) for x, z in ring]
        for j in range(4):
            faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
        o = mesh("Picture", v, faces + [tuple(range(4 * n, 5 * n))], printed(picture, 0.34, "Satin", None, 0.03, coat=0.5))
        out.append(uv_of(o, lambda i: (o.data.vertices[i].co.x / k[0] + 0.5, (o.data.vertices[i].co.z - h / 2) / k[1] + 0.5)))
    else:  # A plain one has a pressed panel and a name on a strip of tape.
        out += [at([cubby.tub(w - 1.15, h - 1.15, 0.28, [(0.0, 0.0), (0.03, 0.035), (0.09, 0.05), (0.14, 0.045), (0.2, 0.03)], m, (False, True), name="Panel")], 0, f + 0.07, h / 2, tilt=90)[0]]
        if name:
            tag = [books.tape(cm(8.5), cm(2.4), books.masking("#e6dcc0"), seed)] + at([cubby.letters(name, cm(1.35), ink("#2c3358"), hooks.HAND, 0.0005, fat=0.016)], 0, 0, 0.010)
            out += at(tag, -0.45, f + 0.022, h * 0.33, tilt=90, roll=-3)
    # Two latches that snap over the seam.
    for x in (-1.22, 1.22):
        z = h
        out += [soft_box(x - 0.17, x + 0.17, f + 0.16, f + 0.40, z - 0.01, z + 0.035, bare, 0.012, 2, "Latch"), soft_box(x - 0.12, x + 0.12, f + 0.58, f + 0.86, z - 0.01, z + 0.03, bare, 0.012, 2, "Latch")]
        out.append(wire([(x - 0.11, f + 0.66, z + 0.045), (x - 0.11, f + 0.32, z + 0.085), (x - 0.06, f + 0.25, z + 0.085), (x + 0.06, f + 0.25, z + 0.085), (x + 0.11, f + 0.32, z + 0.085), (x + 0.11, f + 0.66, z + 0.045)], 0.022, bare, name="Wire"))
        out.append(soft_box(x - 0.14, x + 0.14, f + 0.085, f + 0.155, z - 0.22, z + 0.05, bare, 0.02, 3, "Lever"))
    # The handle: a grip of hard plastic on a steel strap, held by two ears.
    for s in (-1, 1):
        out += [soft_box(s * 0.98 - 0.13, s * 0.98 + 0.13, 0.10, 0.46, h - 0.01, h + 0.03, bare, 0.012, 2, "Ear"), kit.cylinder(0.035, s * 0.98 - 0.09, s * 0.98 + 0.09, bare, (0.28, h + 0.065), 16, bevel=0.005, axis="X")]
        out.append(lathe([(0, 0.05), (0.03, 0.045), (0.042, 0.03)], bare, (s * 0.98, 0.16, h), 14, "Rivet"))
    arch = curve([(-0.98, 0.28, h + 0.06), (-0.99, 0.28, h + 0.22), (-0.86, 0.28, h + 0.42), (-0.45, 0.28, h + 0.50), (0.45, 0.28, h + 0.50), (0.86, 0.28, h + 0.42), (0.99, 0.28, h + 0.22), (0.98, 0.28, h + 0.06)], 8)
    thick = [0.045 + 0.060 / (1 + math.exp((abs(p[0]) - 0.80) * 30)) for p in arch]
    return out + [pipe(arch, thick, plastic(grip, 0.34), 18, name="Handle")]


def soft_bag(color="#2f6b3b"):
    """A soft cool bag, 25 x 15 x 20 cm: padded cloth, a zip around its lid, a pocket in front and a strap to carry it."""
    w, d, h = size("soft lunch bag")
    m, dark, bind = cloth(color, 2.6, 0.5, 0.30), cloth(shade(color, -0.35), 2.6), webbing(shade(color, -0.62))
    seam = 2.95  # Where the zip is.
    thread = Mat("BagThread", shade(color, 0.35), "Matte", 0.8)

    def ring(a, z, more=0.0):
        line = []
        p = cubby.rounded(w - 2 * a, d - 2 * a, max(0.62 - a, 0.1), 10)
        full = []
        for q, r in zip(p, p[1:] + p[:1]):
            n = max(1, round(math.dist(q, r) / 0.16))
            full += [(q[0] + (r[0] - q[0]) * i / n, q[1] + (r[1] - q[1]) * i / n) for i in range(n)]
        for x, y in full:
            out_ = Vector((x / w, y / d)).normalized()
            puff = 0.10 * math.sin(math.pi * min(1, z / seam)) + 0.055 * noise.noise(Vector((x * 0.9, y * 0.9, z * 1.1 + 3))) + 0.025 * noise.noise(Vector((x * 2.6, y * 2.6, z * 2.2)))
            line.append((x + out_.x * (puff + more), y + out_.y * (puff + more), max(0.0, z + 0.05 * noise.noise(Vector((x * 0.7, y * 0.7, 9))) * min(1, z))))
        return line
    steps = [(0.45, 0.0), (0.22, 0.0), (0.09, 0.05), (0.02, 0.17)] + [(0.0, z) for z in np.linspace(0.35, seam - 0.06, 15)] + [(0.05, seam), (0.0, seam + 0.06), (0.0, seam + 0.25), (0.01, h - 0.55), (0.04, h - 0.36), (0.12, h - 0.19), (0.25, h - 0.09)]
    rings = [ring(a, z) for a, z in steps]
    for k in (0.88, 0.72, 0.5, 0.25, 0.02):  # Its lid sags a little in the middle.
        rings.append([(x * k, y * k, h - 0.09 + 0.09 * (1 - k) ** 0.5 + 0.05 * noise.noise(Vector((x * k * 1.5, y * k * 1.5, 3)))) for x, y, _ in rings[len(steps) - 1]])
    out = [cubby.loft(rings, m, name="CoolBag", flat=False)]
    around = np.array(ring(0.0, seam))
    around[:, 2] = seam
    way = np.gradient(around, axis=0)
    away = np.stack([way[:, 1], -way[:, 0], np.zeros(len(way))], 1)
    away /= np.linalg.norm(away, axis=1, keepdims=True)
    tape, teeth = Mat("CoolZip", "#20261f", "Matte", 0.9), Mat("CoolTeeth", "#2b302a", "Satin", 0.35)
    front = [i for i in range(len(around)) if around[i, 1] < 0.6]
    front = sorted(front, key=lambda i: math.atan2(around[i, 0], -around[i, 1]))
    out += hooks.zipper(around[front] + away[front] * 0.030, away[front], (0, 0, 1), teeth, tape)
    for z, a in ((0.16, 0.02), (h - 0.36, 0.035)):  # Piping along its edges.
        out.append(pipe(np.array(ring(a, z, 0.012) + ring(a, z, 0.012)[:1]), cm(0.24), dark, 8, name="Piping"))
    y = -d / 2 - 0.10
    # The pocket in front, full of something, with its own binding.
    pw, ph = 3.5, 1.95
    shape = lambda a: [(x, z + 0.42 + ph / 2) for x, z in cubby.rounded(pw - 2 * a, ph - 2 * a, max(0.34 - a, 0.04), 9)]
    bulge = [(0.0, 0.06), (0.0, -0.05), (0.03, -0.10), (0.10, -0.15), (0.25, -0.19), (0.5, -0.22), (0.8, -0.235), (0.965, -0.24)]
    out.append(cubby.loft([[(x, y + q + 0.05 * noise.noise(Vector((x * 1.8, z * 1.8, 7))) * (a > 0.05), z) for x, z in shape(a)] for a, q in bulge], m, (False, True), "Pocket", False))
    line = np.array([(x, y - 0.07, z) for x, z in shape(0.0)] + [(x, y - 0.07, z) for x, z in shape(0.0)][:1])
    out.append(pipe(line, cm(0.28), dark, 8, name="Binding"))
    inner = np.array([(x, y - 0.165, z) for x, z in shape(0.13)] + [(x, y - 0.165, z) for x, z in shape(0.13)][:1])
    out.append(cubby.stitches(inner, thread, cm(0.32), cm(0.16), cm(0.035)))
    zip_line = np.array([(x, y - 0.235, 0.42 + ph * 0.72) for x in np.linspace(-1.42, 1.42, 20)])
    out += hooks.zipper(zip_line, (0, -1, 0), (0, 0, 1), teeth, tape) + hooks.zip_pull(1.18, y - 0.25, 0.42 + ph * 0.72, steel("#a7a299", 0.3), "#e0b23a")
    # A rubber badge and the strap.
    badge = [cubby.plaque(-0.85, 0.85, 0.72, 1.32, y - 0.20, y - 0.275, 0.16, 0.02, plastic("#e8e2cf", 0.45))] + at([cubby.letters("COOL CREW", 0.20, plastic(shade(color, -0.45), 0.45), "Arial Rounded Bold.ttf", 0.012)], 0, y - 0.280, 1.02, tilt=90)
    out += badge
    grip = curve([(-1.05, -0.35, h - 0.02), (-1.05, -0.36, h + 0.28), (-0.75, -0.38, h + 0.62), (0, -0.40, h + 0.74), (0.75, -0.38, h + 0.62), (1.05, -0.36, h + 0.28), (1.05, -0.35, h - 0.02)], 7)
    out.append(ribbon(grip, cm(2.6), cm(0.3), bind, (0, 1, 0)))
    for s in (-1, 1):
        out.append(soft_box(s * 1.05 - 0.27, s * 1.05 + 0.27, -0.62, 0.0, h - 0.06, h + 0.045, bind, 0.02, 2, "Patch"))
    return out


def thermos(color="#8f2a24"):
    """A steel flask with a cup for a lid, 24.5 cm high."""
    wide, h = sized("thermos")
    r = wide / 2
    bare, paint, black = brushed("#bfbcb4", "Z", 0.26), enamel(color), plastic("#26262a", 0.4)
    out = [lathe([(0, 0), (r * 0.90, 0), (r * 0.97, 0.03), (r, 0.08), (r, 0.42), (r * 0.985, 0.45)], bare, sides=72, name="Foot"),
           lathe([(r * 0.965, 0.44), (r * 0.985, 0.47), (r * 0.985, 3.22), (r * 0.965, 3.25)], paint, sides=72, name="Body"),
           lathe([(r * 0.97, 3.24), (r, 3.27), (r, 3.40), (r * 0.96, 3.46), (r * 0.86, 3.58), (r * 0.80, 3.62)], bare, sides=72, name="Shoulder"),
           lathe([(r * 0.80, 3.60), (r * 0.83, 3.62), (r * 0.83, 3.70), (r * 0.80, 3.72)], black, sides=60, name="Ring"),
           lathe([(r * 0.82, 3.72), (r * 0.90, 3.73), (r * 0.91, 3.76), (r * 0.91, 4.02), (r * 0.895, 4.04), (r * 0.91, 4.06), (r * 0.905, h - 0.14), (r * 0.86, h - 0.05), (r * 0.74, h - 0.01), (0, h)], bare, sides=72, name="Cup")]
    for z, k in ((0.95, 0.06), (1.08, 0.02), (2.72, 0.02), (2.82, 0.06)):  # Painted rings.
        out.append(lathe([(r * 0.985, z), (r * 0.989, z + 0.004), (r * 0.989, z + k - 0.004), (r * 0.985, z + k)], Mat("FlaskStripe", "#e9dfc6", "Satin", 0.4), sides=72, name="Stripe"))
    o = cubby._finer(cubby.letters("KEEPS IT HOT", 0.19, Mat("FlaskPrint", "#e9dfc6", "Satin", 0.45), "Rockwell.ttc"))
    for p in o.data.vertices:
        p.co = ((r * 0.991) * math.sin(p.co.x / r), -(r * 0.991) * math.cos(p.co.x / r), 1.95 + p.co.y)
    out.append(o)
    handle = curve([(r * 0.88, 0, 3.86), (r * 1.25, 0, 3.90), (r * 1.48, 0, 4.15), (r * 1.48, 0, 4.42), (r * 1.25, 0, 4.66), (r * 0.88, 0, 4.66)], 6)
    return out + at([pipe(handle, 0.065, black, 12, 0.8, "Handle")], turn=-28)


# ---- fruit -------------------------------------------------------------------------------------------------------------

def banana(seed=1):
    """A ripe banana, 18 cm long and 3.6 thick, lying on its side with both ends away from the player."""
    long, wide, _ = size("banana")
    m = Mat("Banana", "#e9bf35", "Satin", 0.42)
    spots = m.noise((1, 1, 1), 7, 5, 0.7)
    streak = m.noise((1, 1, 1), 3.0, 6, 0.75)
    paint = _mix(m, span(m, spots, 0.60, 0.68, 0, 0.75), tinted(m), "#6d4215")
    m.paint(_mix(m, span(m, streak, 0.58, 0.74, 0, 0.35), paint, "#9a6a1e"))
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.10, (0.06, 0.04, 0.01)
    m.bump(m.noise((1, 1, 1), 5, 4), 0.15, 0.02)
    s, sides = np.linspace(0, 1, 90), 40
    half = np.interp(s, [0, 0.015, 0.03, 0.07, 0.16, 0.30, 0.55, 0.74, 0.84, 0.90, 0.985, 1.0], [0.10, 0.13, 0.15, 0.36, 0.72, 0.95, 1.0, 0.86, 0.55, 0.28, 0.22, 0.20]) * wide / 2
    half = np.convolve(np.pad(half, 2, "edge"), np.ones(5) / 5, "valid")
    span_, bend = 1.35, long / 1.35 * 0.94
    a = (s - 0.5) * span_ + 0.28 * np.clip(s - 0.84, 0, 1)
    v, c = [], []
    yellow, green, tip, edge = (np.array(srgb(q)) for q in ("#ecc43c", "#a9ad3c", "#4a3016", "#c99a2a"))
    for q, t, r in zip(s, a, half):
        mid, out_ = Vector((math.sin(t) * bend, -math.cos(t) * bend + bend, 0)), Vector((math.sin(t), -math.cos(t), 0))
        for k in range(sides):
            b = k / sides * TAU
            five = 1 + 0.045 * math.cos(5 * b + 0.5) - 0.02 * math.cos(10 * b + 1.0)
            flat = max(0.0, -math.sin(b)) ** 3 * 0.06
            p = mid + out_ * math.cos(b) * r * five + Vector((0, 0, 1)) * math.sin(b) * r * five * (0.93 - flat)
            v.append(p)
            col = yellow + (edge - yellow) * max(0, math.cos(5 * b + 0.5)) ** 6 * 0.5
            col = col + (green - col) * min(1, max(0, (q - 0.78) / 0.16)) * 0.75
            col = col + (tip - col) * max(min(1, max(0, (0.045 - q) / 0.03)), min(1, max(0, (q - 0.965) / 0.02)))
            c.append(col)
    low = min(p.z for p in v)
    v = [(p.x, p.y, p.z - low) for p in v]
    n = len(s)
    f = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(n - 1) for k in range(sides)] + [tuple(range(sides)), tuple(range((n - 1) * sides, n * sides))]
    o = tint(mesh("Banana", v, f, m), c)
    # Where it was grown, and who sold it.
    tv, w_, h_ = [], cm(2.4), cm(1.9)
    skin = BVHTree.FromPolygons([Vector(q) for q in v], f)
    ring = [(0.0, 0.0)] + [(math.cos(t) * q, math.sin(t) * q) for q in (0.17, 0.34, 0.5) for t in np.linspace(0, TAU, 32, endpoint=False)]
    for x, y in ring:
        t, b = (x * w_) / bend - 0.10, math.radians(50) + y * h_ / (wide / 2)
        way = Vector((math.sin(t), -math.cos(t), 0)) * math.cos(b) + Vector((0, 0, 1)) * math.sin(b)
        mid = Vector((math.sin(t) * bend, -math.cos(t) * bend + bend, -low))
        tv.append(skin.ray_cast(mid + way, -way)[0] + way * 0.006)
    tag = mesh("Sticker", tv, [(0, 1 + i, 1 + (i + 1) % 32) for i in range(32)] + [(1 + j * 32 + i, 33 + j * 32 + i, 33 + j * 32 + (i + 1) % 32, 1 + j * 32 + (i + 1) % 32) for j in (0, 1) for i in range(32)], printed("bench_sticker", 0.35, "Satin"))
    return [o, uv_of(tag, lambda i: (ring[i][0] + 0.5, ring[i][1] + 0.5))]


def orange(seed=1):
    """An orange, 7.4 cm across, standing on Z = 0."""
    r = sized("orange")[0] / 2
    m = Mat("OrangePeel", "#ee8a1d", "Satin", 0.36)
    m.paint(m.ramp(m.noise((1, 1, 1), 1.3, 4), [(0.32, "#e0720f"), (0.52, "#ef8b1e"), (0.75, "#f5a338")]))
    v = m.node("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 15
    m.link(m.coords((1, 1, 1)), v.inputs["Vector"])
    m.bump(v.outputs["Distance"], 0.35, 0.02)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.10, (0.08, 0.03, 0.01)
    o = rooms.ball((0, 0, r * 0.96), (r, r, r * 0.96), m, 72)
    for p in o.data.vertices:
        q = p.co - Vector((0, 0, r * 0.96))
        far = math.hypot(q.x, q.y)
        p.co += q * 0.03 * noise.noise(q * 1.6 + Vector((seed, 0, 0)))
        if q.z > 0:
            p.co.z -= 0.05 * math.exp(-(far / 0.14) ** 2) - 0.006 * math.cos(math.atan2(q.y, q.x) * 7) * math.exp(-((far - 0.13) / 0.06) ** 2)
    star = [(math.cos(t) * (0.055 if i % 2 else 0.030), math.sin(t) * (0.055 if i % 2 else 0.030)) for i, t in enumerate(np.linspace(0, TAU, 10, endpoint=False))]
    top = mesh("Navel", [(x, y, r * 1.92 - 0.045) for x, y in star] + [(0, 0, r * 1.92 - 0.02)], [(i, (i + 1) % 10, 10) for i in range(10)], Mat("Navel", "#7d7a35", "Matte", 0.8), smooth=False)
    return [o, top]


def standing_apple():
    r = size("apple")[0] / 2
    return at(fountain.apple(), 0, 0, r * 0.80)


def grape(x, y, seed):
    m = Mat("Grape", "#5a2448", "Gloss", 0.26).mottle(0.20, 3)
    m.b.inputs["Subsurface Weight"].default_value = 0.15
    return at([rooms.ball((0, 0, 0), (0.215, 0.175, 0.17), m, 28)], x, y, 0.168, seed * 67)


# ---- the paper bag -----------------------------------------------------------------------------------------------------

def paper_bag(name="LEO"):
    """A brown lunch bag, 13 x 8 cm and rolled shut at the top, with the name of whoever forgets it every day."""
    w, d, h = size("paper lunch bag")
    h -= 0.5
    m = Photo("LunchBag", "white_plaster_02", "#b98b57", 3.0, 0.40, 0.05, 1.2, tones=0.06, sat=0.2)
    m.bump(m.noise((1, 1, 6), 20, 4, 0.7), 0.10, 0.006)
    m = m.worn("#d9b487", 0.6, 0.02)
    sides = [((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]
    nu, nz = 22, 74
    u, z = np.meshgrid(np.linspace(0, 4, 4 * nu, endpoint=False), np.linspace(0, h, nz))
    far = np.where(u % 2 < 1, (u % 1) * w, (u % 1) * d) + np.floor(u) * (w + d) / 2
    a, ra = art._facets(far, z, 0.85, 61, 0.03, 0.8)
    b, rb = art._facets(far, z, 0.34, 67, 0.02, 0.6)
    bump = 0.085 * a + 0.042 * b + 0.045 * ra + 0.022 * rb
    v = []
    for j in range(nz):
        t = z[j, 0] / h
        for i in range(4 * nu):
            k = int(u[j, i])
            s = u[j, i] - k
            (ax, ay), (bx, by) = sides[k]
            x, y = (ax + (bx - ax) * s) * w / 2, (ay + (by - ay) * s) * d / 2
            shut = np.clip((t - 0.45) / 0.55, 0, 1) ** 1.5
            edge = min(1.0, 8 * min(s, 1 - s))
            nx, ny = (ax + bx) / 2, (ay + by) / 2
            q = bump[j, i] * (0.25 + 0.75 * edge)
            x, y = x + nx * q, y + ny * q
            if k % 2:  # The sides fold inwards where the bag closes.
                x -= nx * shut * 0.62 * (1 - abs(2 * s - 1))
            v.append((x * (1 - 0.03 * shut), y * (1 - 0.90 * shut), z[j, i]))
    n = 4 * nu
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(nz - 1) for i in range(n)] + [tuple(range(n))]
    out = [mesh("PaperBag", v, f, m)]
    roll = lambda a: (0.0, math.cos(a) * 0.13 - 0.05, h + 0.02 + math.sin(a) * 0.15)
    out.append(cubby.loft([[(x, p[1] + 0.02 * noise.noise(Vector((x * 2, a, 1))), p[2] + 0.03 * noise.noise(Vector((x * 1.5, 0, 4)))) for a in np.linspace(0, TAU, 18, endpoint=False) for p in (roll(a),)] for x in np.linspace(-w / 2 * 0.985, w / 2 * 0.985, 24)], m, name="Roll", flat=False))
    bpy.context.view_layer.update()
    skin = BVHTree.FromPolygons([Vector(q) for q in v], f)
    mark = cubby._finer(cubby.letters(name, 0.60, ink("#23243a", 0.5), "Chalkboard.ttc", 0, fat=0.012))
    for p in mark.data.vertices:
        x, q = p.co.x - 0.15, 1.95 + p.co.y + 0.08 * p.co.x
        hit = skin.ray_cast(Vector((x, -3, q)), Vector((0, 1, 0)))[0]
        p.co = (x, (hit.y if hit else -d / 2) - 0.010, q)
    return out + [mark]


# ---- the far walls ------------------------------------------------------------------------------------------------------

METRE = 1.45  # How many units of the picture one metre of the far wall takes. So far away it is smaller than what stands on the table.
FOOT = 0.35  # Where the far wall meets the floor, above the line where the picture comes out from behind the table.
EYE, AWAY = 1.75, 35.0  # How high the camera stands in the room and how far from the far wall, in metres.
BLUR = 0.060  # How far out of focus it is, in units of the picture.


def _plain(name, color, rough=0.6, vary=0.05, size_=1.5):
    return Mat("Room" + name, color, "Satin", rough).mottle(vary, size_)


def _window(x, wide, low, high, white, bright):
    """A tall window with two sashes and the daylight outside, in a wall whose face is at Y = 0 and that is 0.35 deep."""
    flat, out = rooms.box, []
    f = 0.07
    for a, b in ((x, x + f), (x + wide - f, x + wide), (x + wide / 2 - 0.05, x + wide / 2 + 0.05)):
        out.append(flat(a, b, 0.14, 0.22, low, high, white, 0.01))
    for z in (low, (low + high) / 2 - 0.03, high - f):
        out.append(flat(x, x + wide, 0.13, 0.21, z, z + f, white, 0.01))
    for z in (0.25, 0.75):  # Thin bars.
        out.append(flat(x, x + wide, 0.16, 0.20, low + (high - low) * z - 0.015, low + (high - low) * z + 0.015, white, 0))
    out.append(flat(x - 0.10, x + wide + 0.10, -0.16, 0.20, low - 0.07, low, white, 0.02))  # Its sill.
    pane = mesh("Outside", [(x - 1.4, 3.0, low - 2.5), (x + wide + 1.4, 3.0, low - 2.5), (x + wide + 1.4, 3.0, high + 1.5), (x - 1.4, 3.0, high + 1.5)], [(0, 1, 2, 3)], bright, smooth=False)
    pane.visible_shadow = pane.visible_diffuse = False
    return out + [pane]


def _outside():
    """Trees in the sun, far behind the windows."""
    m = Mat("Outside", "#000000")
    leaves = m.ramp(m.noise((1, 1, 1), 1.1, 5, 0.65), [(0.32, "#6f9a52"), (0.44, "#a9c684"), (0.55, "#e6ecc8"), (0.66, "#fdfbf0")])
    m.link(leaves, m.b.inputs["Emission Color"])
    m.b.inputs["Emission Strength"].default_value = 1.9
    return m


def _radiator(white):
    """A cast iron radiator of 1.3 m, its middle at X = 0 and its back at Y = 0."""
    out = []
    for i in range(18):
        x = -0.63 + i * 0.074
        out.append(rooms.box(x - 0.028, x + 0.028, -0.17, -0.04, 0.12, 0.74, white, 0.024))
    return out + [rooms.box(-0.63, 0.63, -0.13, -0.08, z, z + 0.05, white, 0.01) for z in (0.18, 0.62)] + [rooms.box(s * 0.56 - 0.03, s * 0.56 + 0.03, -0.14, -0.06, 0, 0.14, white, 0.01) for s in (-1, 1)]


def _chair(color):
    """A school chair: a bent plastic shell on four steel legs, 80 cm high, its back to +Y."""
    shell, chrome = _plain("Shell" + color, color, 0.35, 0.04), steel("#bdb9b0", 0.3)
    out = [rooms.box(-0.21, 0.21, -0.20, 0.20, 0.42, 0.445, shell, 0.02)]
    for i, (z, y) in enumerate(((0.50, 0.215), (0.58, 0.225), (0.66, 0.24), (0.74, 0.255))):
        if i == 1:  # Two openings in its back.
            for a, b in ((-0.20, -0.12), (-0.03, 0.03), (0.12, 0.20)):
                out.append(rooms.box(a, b, y, y + 0.02, z - 0.04, z + 0.05, shell, 0.008))
        else:
            out.append(rooms.box(-0.205, 0.205, y, y + 0.022, z - 0.045, z + 0.05, shell, 0.012))
    for s in (-1, 1):
        out.append(wire([(s * 0.19, -0.20, 0), (s * 0.17, -0.15, 0.22), (s * 0.16, -0.12, 0.415), (s * 0.16, 0.12, 0.415), (s * 0.17, 0.17, 0.22), (s * 0.20, 0.24, 0)], 0.013, chrome))
        out.append(wire([(s * 0.13, 0.10, 0.41), (s * 0.13, 0.22, 0.44), (s * 0.13, 0.27, 0.66)], 0.011, chrome))
    return out


def _folding_table(wood, dark):
    """A cafeteria table that folds: 2.4 m long, 75 cm deep and high."""
    out = [rooms.box(-1.2, 1.2, -0.375, 0.375, 0.715, 0.75, wood, 0.012), rooms.box(-1.205, 1.205, -0.38, 0.38, 0.705, 0.735, dark, 0.008), rooms.box(-1.12, 1.12, -0.32, 0.32, 0.655, 0.705, dark, 0.008)]
    for x in (-0.95, 0.95):
        out += [rooms.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0, 0.68, dark, 0.006) for y in (-0.28, 0.28)] + [rooms.box(x - 0.015, x + 0.015, -0.28, 0.28, 0.12, 0.15, dark, 0.004)]
    return out


def _bookshelf(wood, rng, wide=1.4, high=1.15):
    flat, out = rooms.box, []
    out += [flat(a, b, -0.32, 0, 0, high, wood, 0.01) for a, b in ((-wide / 2, -wide / 2 + 0.04), (-0.02, 0.02), (wide / 2 - 0.04, wide / 2))]
    rows = [0.06, 0.42, 0.78]
    out += [flat(-wide / 2, wide / 2, -0.32, 0, z - 0.04, z, wood, 0.008) for z in rows + [high]] + [flat(-wide / 2, wide / 2, -0.02, 0, 0, high, _plain("ShelfBack", "#a5753f"), 0)]
    spines = [_plain("Spine" + c, c, 0.6) for c in ("#a8453c", "#3f6a94", "#d3a33c", "#5d8a55", "#7b5a8c", "#d9cdb2", "#b8703a")]
    for z in rows:
        for a in (-wide / 2 + 0.05, 0.03):
            x = a
            while x < a + wide / 2 - 0.13:
                w = rng.uniform(0.025, 0.055)
                out.append(flat(x, x + w, -0.26, -0.05, z, z + rng.uniform(0.20, 0.30), rng.choice(spines), 0.004))
                x += w + (0.003 if rng.random() < 0.9 else 0.08)
    return out


def _poster(wide, high, color, rng, lines=True):
    """A notice on the wall: a coloured sheet with a picture and some print, which nobody can read from here."""
    flat = rooms.box
    out = [flat(-wide / 2, wide / 2, -0.012, 0, -high / 2, high / 2, _plain("Sheet" + color, color, 0.8), 0)]
    k, colors = min(wide, high), ["#c2503c", "#e0a53a", "#6c9a58", "#5584b4", "#8a5f9a"]
    rng.shuffle(colors)
    for i, (x, z, r) in enumerate(((-0.17, 0.14, 0.20), (0.16, 0.20, 0.17), (0.07, -0.05, 0.19))):  # Something like fruit.
        ring = [(k * (x + math.cos(a) * r), -0.014 - 0.001 * i, k * (z + math.sin(a) * r * 1.05) + high * 0.06) for a in np.linspace(0, TAU, 20, endpoint=False)]
        out.append(mesh("Picture", ring, [tuple(range(20))], _plain("Blob" + colors[i], colors[i]), smooth=False))
    for i in range(3 if lines else 0):
        z = -high * (0.26 + 0.07 * i)
        out.append(flat(-wide * 0.36, wide * rng.uniform(0.1, 0.36), -0.016, -0.011, z - high * 0.014, z + high * 0.014, _plain("Print", "#6a5f58"), 0))
    return out


def _door(wood, white):
    """A wooden door with a narrow pane, 95 cm wide and 2.1 m high."""
    flat = rooms.box
    dark = Mat("DoorPane", "#56707a", "Gloss", 0.15)
    return [flat(-0.58, 0.58, -0.05, 0.1, 0, 2.20, white, 0.015), flat(-0.48, 0.48, -0.07, 0.05, 0.01, 2.10, wood, 0.01), flat(0.20, 0.34, -0.078, 0, 1.05, 1.80, dark, 0), flat(-0.42, -0.36, -0.13, -0.06, 0.95, 1.10, steel("#a9a59a", 0.3), 0.01),
            flat(-0.46, 0.46, -0.076, -0.06, 0.03, 0.24, steel("#a9a59a", 0.35), 0)]


def _hatch(x0, x1, rng):
    """Where lunch is handed out: a wide opening into the bright kitchen, a steel counter below it, a rolled up shutter above."""
    flat = rooms.box
    metal, pale = brushed("#c4c0b6", "X", 0.3), _plain("Kitchen", "#d9d8cb")
    out = [flat(x0, x1, 2.4, 2.5, 0, 3.2, pale, 0), flat(x0 - 0.1, x0, 0.34, 2.5, 0, 3.2, pale, 0), flat(x1, x1 + 0.1, 0.34, 2.5, 0, 3.2, pale, 0)]
    out += [flat(x0 - 0.08, x1 + 0.08, -0.45, 0.35, 0.92, 0.98, metal, 0.01), flat(x0 - 0.02, x1 + 0.02, -0.30, 0.0, 0.0, 0.92, metal, 0.01), flat(x0 - 0.05, x1 + 0.05, -0.12, 0.05, 2.02, 2.24, metal, 0.04)]
    out += [flat(a, b, -0.04, 0.1, 0.95, 2.24, metal, 0.01) for a, b in ((x0 - 0.06, x0), (x1, x1 + 0.06))]
    for i in range(3):  # Shelves with pots, an oven, and trays of food on the counter.
        out.append(flat(x0 + 0.3, x1 - 2.2, 2.0, 2.4, 1.15 + i * 0.42, 1.18 + i * 0.42, metal, 0))
        x = x0 + 0.5
        while x < x1 - 2.6:
            r = rng.uniform(0.09, 0.17)
            out.append(kit.cylinder(r, 1.18 + i * 0.42, 1.18 + i * 0.42 + rng.uniform(0.10, 0.28), rng.choice((metal, pale, _plain("Crock", "#b0553c"))), (x + r, 2.2), 20, bevel=0.01))
            x += 2 * r + rng.uniform(0.05, 0.25)
    out.append(flat(x1 - 1.8, x1 - 0.6, 1.7, 2.4, 0, 1.75, metal, 0.03))
    out.append(flat(x1 - 1.65, x1 - 0.75, 1.68, 1.72, 0.9, 1.45, Mat("Oven", "#33302d", "Gloss", 0.2), 0.02))
    for i, c in enumerate(("#c8742f", "#6f9a45", "#e0c15a", "#b5493a", "#d9c8a0")):
        a = x0 + 0.7 + i * (x1 - x0 - 1.2) / 5
        out += [flat(a, a + 0.55, -0.32, 0.02, 0.98, 1.05, metal, 0.01), flat(a + 0.03, a + 0.52, -0.29, -0.01, 1.04, 1.075, _plain("Food" + c, c, 0.5, 0.3, 9), 0.01)]
    for x in np.arange(x0 + 0.8, x1, 1.3):
        glow = bpy.data.lights.new("Kitchen", "AREA")
        glow.size, glow.energy, glow.color = 0.8, 26, srgb("#fff0d6")
        o = bpy.data.objects.new("Kitchen", glow)
        bpy.context.scene.collection.objects.link(o)
        o.location = (x, 1.2, 2.9)
    return out


def room(wide):
    """The cafeteria in metres: its far wall with its face on Y = 0 from X = 0 to wide, and the floor in front of it."""
    rng, flat = random.Random(5), rooms.box
    white, cream, yellow = _plain("White", "#f3eee2", 0.45, 0.03), _plain("Cream", "#f4ecd6", 0.8, 0.04, 0.7), _plain("Yellow", "#e6bd62", 0.7, 0.05, 0.7)
    wood, dark, oak_ = _plain("Laminate", "#d8b487", 0.35, 0.05), _plain("DarkSteel", "#4b4642", 0.45), rooms.oak("RoomOak", "#c08a50", "#a06c38", "Z", 0.5)
    low, high, band, top = 0.95, 3.45, 1.42, 8.0
    pairs = (-5.4, 0.9, 7.2, 13.5, 19.8, 31.4, 37.7)
    panes = [(x, 1.6) for a in pairs for x in (a, a + 1.95)]
    left, right = -14.0, wide + 14.0
    hatch = (48.6, 55.6)
    # The wall, with holes for the windows and the kitchen. Its lower part is yellow, as high as the band of the school's corridors.
    cuts = sorted([(x, x + w, low, high) for x, w in panes] + [(*hatch, 0.0, 2.15)])
    at_, d = left, 0.35
    for a, b, z0, z1 in cuts + [(right, right, 0, 0)]:
        flat(at_, a, 0, d, 0, band, yellow, 0); flat(at_, a, 0, d, band, top, cream, 0)
        if b > a:
            if z0:
                flat(a, b, 0, d, 0, z0, yellow, 0)
            flat(a, b, 0, d, z1, top, cream, 0)
        at_ = b
    flat(left, hatch[0], -0.03, 0, 0, 0.13, _plain("BaseBoard", "#6f5a44", 0.5), 0.008); flat(hatch[1], right, -0.03, 0, 0, 0.13, _plain("BaseBoard2", "#6f5a44", 0.5), 0.008)
    bright, heater = _outside(), rooms.proto(_radiator(white))
    for x, w in panes:
        _window(x, w, low, high, white, bright)
        rooms.put(heater, (x + w / 2, -0.02, 0.0))
    for a in [q + s for q in pairs for s in (-0.68, 3.68)]:  # Pillars beside the windows.
        flat(a, a + 0.55, -0.24, 0, 0, band, yellow, 0.02); flat(a, a + 0.55, -0.24, 0, band, top, cream, 0.02)
    # What hangs and stands between them.
    hung = lambda parts_, x, z, y=-0.005: move(parts_, (x, y, z))
    hung(_bookshelf(oak_, rng), 5.83, 0); hung(_bookshelf(oak_, rng), 18.43, 0); hung(_bookshelf(oak_, rng), 36.33, 0)
    for x, z, w, h, c in ((5.55, 2.05, 0.66, 0.95, "#cfe0e4"), (6.25, 1.98, 0.50, 0.70, "#f3dc98"), (12.13, 1.95, 0.80, 1.15, "#f6e3b4"), (18.43, 2.15, 1.15, 0.80, "#c9dcc4"), (30.1, 2.0, 0.66, 0.95, "#efc9b8"), (36.33, 2.1, 0.80, 1.10, "#f3e2a8"), (47.6, 1.95, 0.70, 1.0, "#cfe0e4"), (56.8, 1.95, 0.90, 1.25, "#f6dfa8")):
        hung(_poster(w, h, c, rng), x, z)
    cork = Mat("FarCork", "#b98a55", "Matte", 0.95).mottle(0.15, 8)
    for a, b in ((26.2, 29.3), (44.5, 46.8)):
        flat(a, b, -0.03, 0, 1.15, 2.35, cork, 0)
        for q in ((a - 0.05, b + 0.05, 1.10, 1.15), (a - 0.05, b + 0.05, 2.35, 2.40)):
            flat(q[0], q[1], -0.05, 0, q[2], q[3], oak_, 0.008)
        for x in (a - 0.05, b):
            flat(x, x + 0.05, -0.05, 0, 1.10, 2.40, oak_, 0.008)
        x = a + 0.25
        while x < b - 0.2:
            for z in (1.45, 2.03):
                move(_poster(rng.uniform(0.28, 0.40), rng.uniform(0.34, 0.46), rng.choice(("#f3ecd8", "#e9b9b0", "#b8d2dc", "#f0dc8c", "#c6d8ae")), rng, False), (x, -0.035, z + rng.uniform(-0.05, 0.05)), roll=rng.uniform(-4, 4))
            x += 0.52
    door = rooms.proto(_door(oak_, white))
    for x in (24.95, 43.1, 58.9):
        rooms.put(door, (x, -0.01, 0))
    _hatch(*hatch, rng)
    clock = [kit.cylinder(0.20, -0.06, 0.0, dark, (24.95, 0), 40, axis="Y"), kit.cylinder(0.175, -0.065, -0.05, white, (24.95, 0), 40, axis="Y", bevel=0)]
    move(clock, (0, 0, 2.55))
    grey = _plain("Bin", "#6f7a80", 0.4)
    for x in (12.13, 30.1, 41.95):
        kit.cylinder(0.24, 0, 0.72, grey, (x, -0.55), 30, top=0.29, bevel=0.02); kit.cylinder(0.31, 0.72, 0.80, dark, (x, -0.55), 30, top=0.20, bevel=0.03)
    plant = _plain("Leaves", "#4f7f45", 0.5, 0.3, 6)
    for x in (5.5, 18.9):  # Pots on the bookshelves.
        kit.cylinder(0.08, 1.15, 1.30, _plain("Pot", "#b5633c"), (x, -0.16), 24, top=0.10)
        for _ in range(16):
            a = rng.uniform(0, TAU)
            rooms.ball((x + math.cos(a) * 0.10, -0.16 + math.sin(a) * 0.08, 1.40 + rng.uniform(-0.05, 0.14)), (0.05, 0.04, 0.07), plant, 10)
    # The floor: pale tiles, waxed.
    tile = Mat("RoomTiles", "#e2d5b8", "Gloss", 0.20)
    c = tile.node("ShaderNodeTexBrick", offset=0.0, squash=1.0)
    tile.link(tile.coords((1, 1, 1)), c.inputs["Vector"])
    for k, v in (("Scale", 1.0), ("Brick Width", 0.6), ("Row Height", 0.6), ("Mortar Size", 0.010)):
        c.inputs[k].default_value = v
    for k, v in (("Color1", "#e6dabf"), ("Color2", "#dccfb0"), ("Mortar", "#c2b190")):
        c.inputs[k].default_value = (*srgb(v), 1)
    tile.paint(c.outputs["Color"])
    flat(left, right, -AWAY, 0.0, -0.1, 0.0, tile, 0)
    # Rows of tables with chairs on both sides, pushed about by a whole school.
    table = rooms.proto(_folding_table(wood, dark))
    chairs = [rooms.proto(_chair(q)) for q in ("#a93a34", "#2d5f8f", "#d9a636", "#4c8a5a")]
    tray = rooms.proto([rooms.box(-0.2, 0.2, -0.15, 0.15, 0, 0.02, _plain("FarTray", "#c98a7c", 0.4), 0.008), rooms.box(-0.13, 0.02, -0.08, 0.07, 0.02, 0.06, _plain("FarFood", "#e8dfcc"), 0.01), rooms.box(0.07, 0.13, -0.05, 0.01, 0.02, 0.13, _plain("FarMilk", "#4a7fb5"), 0.004)])
    for row, (y, shift) in enumerate(((-3.2, 0.4), (-7.0, 2.3), (-11.2, 1.0), (-15.6, 2.9))):
        for i in range(-2, int(wide / 4.3) + 3):
            x = i * 4.3 + shift + rng.uniform(-0.25, 0.25)
            turn = rng.uniform(-4, 4)
            rooms.put(table, (x, y, 0), turn)
            for side in (-1, 1):
                for k in (-0.72, 0.0, 0.72):
                    if rng.random() < 0.20:
                        continue
                    rooms.put(rng.choice(chairs[:3] * 3 + chairs[3:]), (x + k + rng.uniform(-0.06, 0.06), y + side * (0.52 + rng.choice((0, 0, 0.1, 0.35)) * rng.random()), 0), (0 if side > 0 else 180) + rng.uniform(-14, 14) + (rng.choice((0, 0, 0, 40, -35))))
            for k in (-0.7, 0.1, 0.75):
                if rng.random() < 0.38:
                    rooms.put(tray, (x + k, y + rng.choice((-0.16, 0.16)), 0.75), rng.uniform(-12, 12))


def _soft_disc(a, r):
    """Out of focus: every point becomes a small disc, as a lens makes it. r: in pixels. Worked out with waves, which is quick for any size."""
    h, w = a.shape[:2]
    pad = int(r * 2) + 2
    a = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), "edge")
    y, x = (np.fft.ifftshift(np.arange(n) - n // 2) for n in a.shape[:2])
    disc = np.clip(r + 0.5 - np.hypot(y[:, None], x[None]), 0, 1)
    k = np.fft.rfft2(disc / disc.sum())
    out = np.stack([np.fft.irfft2(np.fft.rfft2(a[..., c]) * k, a.shape[:2]) for c in range(3)], -1)
    return np.maximum(out[pad:pad + h, pad:pad + w], 0)


def wall(width):
    """The sunny cafeteria behind the tables of the zones 1 and 2. Both their pictures are cut out of this one room, 88 units wide.

    The camera of backdrops_room.py looks down steeply and has no perspective, which is right for a wall close behind the path but not for a big room. So the
    room is photographed here with a camera of its own, at the height of somebody standing, thrown out of focus, and hung up in front of the other camera.
    """
    s, dense = bpy.context.scene, int(os.environ.get("PCF_WALL_PPU", 44))
    wide = width / METRE
    room(wide)
    sun = bpy.data.objects.new("RoomSun", bpy.data.lights.new("RoomSun", "SUN"))  # Comes in through the windows and lies in patches on the floor.
    sun.data.energy, sun.data.angle, sun.data.color = 13.0, math.radians(1.2), srgb("#ffe6bd")
    sun.rotation_euler = Vector((0.42, -0.80, -0.40)).to_track_quat("-Z", "Y").to_euler()
    lamp = bpy.data.objects.new("RoomLight", bpy.data.lights.new("RoomLight", "AREA"))
    lamp.data.shape, lamp.data.size, lamp.data.size_y, lamp.data.energy, lamp.data.color = "RECTANGLE", wide + 20, 14, 7600, srgb("#fff2dc")
    lamp.location = (wide / 2, -24, 7.4)
    lamp.rotation_euler = (Vector((0, 24, -5.5))).to_track_quat("-Z", "Y").to_euler()
    lamp.visible_glossy = False
    for o in (sun, lamp):
        s.collection.objects.link(o)
    roof = rooms.box(-30, wide + 30, -60, 0.3, 7.9, 8.0, _plain("Roof", "#f0e8d6"), 0)  # Only keeps the sun out.
    roof.visible_camera = roof.visible_diffuse = roof.visible_glossy = False
    s.world = bpy.data.worlds.new("Inside")
    s.world.use_nodes = True
    sky = next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs[0].default_value, sky.inputs[1].default_value = (*srgb("#fff1da"), 1), 0.55
    eye = bpy.data.objects.new("RoomEye", bpy.data.cameras.new("RoomEye"))
    s.collection.objects.link(eye)
    s.camera = eye
    eye.location, eye.rotation_euler = (wide / 2, -AWAY, EYE), (math.radians(90), 0, 0)
    eye.data.sensor_fit, eye.data.sensor_width, eye.data.lens, eye.data.clip_end = "HORIZONTAL", 36.0, 36.0 * AWAY / wide, 300
    low, high = (-rooms.LINE - FOOT) / METRE, (rooms.HIGH - rooms.LINE - FOOT) / METRE  # What the picture shows of the far wall, in metres above its foot.
    eye.data.shift_y = ((low + high) / 2 - EYE) / wide
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = round(width * dense), round(rooms.HIGH * dense), 100
    s.cycles.samples, s.cycles.max_bounces, s.cycles.sample_clamp_indirect = 96, 6, 4
    s.render.image_settings.file_format = "OPEN_EXR"
    raw = str(Path(tempfile.gettempdir()) / ("cafeteria_%d.exr" % os.getpid()))
    s.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(raw)
    w, h = im.size
    a = np.empty(w * h * im.channels, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, im.channels)[..., :3]
    Path(raw).unlink()
    a = _soft_disc(np.minimum(a, 3.0), BLUR * dense)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    done = bpy.data.images.new("Cafeteria", w, h, float_buffer=True)
    done.colorspace_settings.name = "Non-Color"  # It is light already, not colour.
    done.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), np.float32)], 2).astype(np.float32).ravel())
    done.pack()
    m = bpy.data.materials.new("Cafeteria")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    picture, glow, out = t.nodes.new("ShaderNodeTexImage"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    picture.image, picture.extension = done, "EXTEND"
    t.links.new(picture.outputs[0], glow.inputs[0]); t.links.new(glow.outputs[0], out.inputs[0])
    up = Vector((0, math.sin(math.radians(30)), math.cos(math.radians(30))))
    o = mesh("Cafeteria", [Vector((x, 0, 0)) + up * v for v in (-rooms.LINE, rooms.HIGH - rooms.LINE) for x in (0, width)], [(0, 1, 3, 2)], None, smooth=False)
    o.data.materials.append(m)
    layer = o.data.uv_layers.new().data
    for l in o.data.loops:
        layer[l.index].uv = (l.vertex_index % 2, l.vertex_index // 2)


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    table = lambda: at(bench() + litter(), 0, 0, LOW)
    for name, a, b in (("BenchA", LEFT, -6.0), ("BenchB", -6.0, 8.5), ("BenchC", 8.5, 23.0), ("BenchD", 23.0, RIGHT - 0.03)):
        lv.part(name, a, b, table, share="lunchbench", shape=lambda a=a, b=b: bench_shape(a, b), sides=False)
    # Through the game's own camera, which looks over the front rim more steeply than one that takes it straight.
    lv.part("BenchTray", TRAY, RIGHT, lambda: at(ramp(), TRAY, TRAY_Y, LOW), wide=False, ppu=176)

    def put(name, make, x, y, turn=0.0, half=1.2, z=LOW, **k):
        lv.part("Bench" + name, x - half, x + half, lambda: at(make(), x, y, z, turn), "set", y, origin=(x, y, z), **k)
    put("TinPurple", lambda: tin("#6b4a86", None, "#d8cdb6", "Ruby", 4), -11.2, 7.9, 9, 2.3)
    put("TinBlue", lambda: tin("#1d4488", "bench_tin_rocket", "#c8322a"), -5.3, 7.75, 7, 2.3)
    put("JuiceOrange", lambda: juice_box("orange", 3), -2.0, 6.75, 16, 0.7)
    put("Foil", lambda: foil_sandwich(False, 6), -0.10, 6.95, -12, 1.3)
    put("TinRed", lambda: tin("#9e1d17", None, "#c9bfa8", "Sam", 2), 3.35, 8.0, -7, 2.3)
    put("JuiceApple", lambda: juice_box("apple", 5), 6.35, 6.75, -14, 0.7)
    put("Banana", banana, 8.72, 6.35, -3, 1.9)
    put("Flask", thermos, 8.55, 8.45, 0, 1.2)
    put("TinYellow", lambda: tin("#d09a1a", "bench_tin_dino", "#3a6fb0", None, 3), 12.6, 7.85, 6, 2.3)
    put("JuiceBerry", lambda: juice_box("berry", 8), 15.32, 6.75, 12, 0.7)
    put("Apple", standing_apple, 16.77, 6.36, 20, 0.8)
    put("CoolBag", soft_bag, 20.10, 7.74, -2, 2.8)
    put("Orange", orange, 23.60, 6.55, 0, 0.8)
    put("Grapes", lambda: grape(0, 0, 1) + grape(0.50, -0.04, 2) + grape(0.36, 0.38, 4), 1.75, 6.25, 0, 0.8)
    put("TinTeal", lambda: tin("#2a727a", None, "#c8322a", "Ivy", 7), 25.6, 8.5, 0, 2.3)
    put("PaperBag", paper_bag, 29.6, 8.40, -5, 1.5)
    lv.part("BrokenCrackers", -1.6, 1.6, lambda: at(broken_crackers(), 0, 2.0, 0), "loose", origin=(0, 2.0, 0), alone=True)


BLOCKS = {
    "JuiceBox": lambda b: (lambda n={6: 0, 12: 1}.get(int(b["x0"]), 2): fallen_box(("apple", "orange", "berry")[n], 11 + n, n == 1), None),
    "FoilSandwich": lambda b: (lambda n=b["x0"] > 12: foil_sandwich(n, 2 + n), None),
    "CrackerPack": lambda b: (cracker_box, None),
}
