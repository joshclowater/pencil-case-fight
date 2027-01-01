"""Zone 5 of the hallway: the oak bench in front of the trophy case, where the Hall Monitor waits. Runs inside Blender, on top of real.py.

One unit is five centimetres and everything has its real size, so heroes look up at trophies they could hide behind: of most
of them one only sees the base, the stem and the lower part of the cup. In the last fight the screen stands still at MIDDLE,
so the case is photographed from just there. Every function returns a list of objects standing on Z = 0 around X = 0 unless it
says something else. The papers, the engravings and the photograph come from drawings_hall_trophy.py.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import backdrops_room as rooms
import kit
import things_art as art
import things_books as books
import things_boss as boss
from kit import Mat, lathe, mesh, srgb, text
from real import Photo, at, cached, pencil, shade, size, soft_box, steel, _image, _mean
from things_boss import _grey, _math, _mix
from things_sill import rounded, span, tubes

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/hall"
LEFT, RIGHT, FLOOR, MIDDLE = 139.0, 180.0, 2.0, 156.0
FRONT = -0.6  # The front of the bench.
BOARD = (149.75, 162.25, -0.70, 6.45)  # The big board in the middle: from, to, front, back. Beside it is room for the yearbooks.
CASE = (142.6, 164.8, 8.72, 11.40)  # The trophy case: from, to, its glass, its back. It is let into the wall, and its oak frame stands out a little.
WALL = 9.34  # The plaster beside it.
DROP = 0.045  # So much lower the bench is than the board. Nobody's feet notice, but the sun does.
DECK = FLOOR + 0.52  # What the trophies stand on.


# ---- materials ---------------------------------------------------------------------------------------------------------

def _xyz(m, vector):
    s = m.node("ShaderNodeSeparateXYZ")
    m.link(vector, s.inputs[0])
    return s.outputs


def _picture(m, name, uv="UV", extend="EXTEND"):
    t = m.node("ShaderNodeTexImage", extension=extend, interpolation="Cubic")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.link(m.node("ShaderNodeUVMap", uv_map=uv).outputs[0], t.inputs[0])
    return t


STAVES = (0.055, 0.172, 0.292, 0.418, 0.575, 0.715, 0.800, 0.885)  # Where whole boards lie in the photograph of oak planks.


def polished(seed, color="#a5703f", scale=1 / 42.0, seam=1.0, half=1.2, shine=1.0, wear=1.0, figure=0.80, vary=0.05, along="X", mid=0.0, glued=()):
    """One stave of varnished oak. Its grain runs along the object's X; Y 0 is its middle and half is how wide it is from there.
    along "Z" stands it up: then X mid is its middle. glued: -1 and 1 for the long edges that are joined to another stave.

    scale: how much of the photograph one unit shows, so large figures need a small number. seam: how dark its long edges are. figure: how
    strong its grain is.
    """
    rng = random.Random(seed)
    m = Mat("Polished", color, "Satin", 0.3)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, z = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    fine = (0.7, 16, 16) if along == "X" else (16, 16, 0.7)
    x, y = (x, k("ADD", y, z)) if along == "X" else (z, k("SUBTRACT", k("SUBTRACT", x, mid), y))  # The grain goes on over the front edge.
    u, v = k("ADD", k("MULTIPLY", x, scale * rng.choice((-1, 1))), rng.random()), k("ADD", k("MULTIPLY", y, scale * rng.choice((-1, 1))), rng.choice(STAVES) + rng.uniform(-0.004, 0.004))
    at_ = m.node("ShaderNodeCombineXYZ")
    m.link(u, at_.inputs[0]); m.link(v, at_.inputs[1])

    def photo(kind):
        t = m.node("ShaderNodeTexImage", interpolation="Cubic")
        t.image = _image("oak_wood_planks_8k", kind)
        m.link(at_.outputs[0], t.inputs[0])
        return t.outputs[0]
    rel = m.node("ShaderNodeVectorMath", operation="DIVIDE")
    rel.inputs[1].default_value = tuple(float(q) for q in _mean("oak_wood_planks_8k"))
    m.link(photo("color"), rel.inputs[0])
    deep = m.node("ShaderNodeGamma")
    deep.inputs[1].default_value = figure
    m.link(rel.outputs[0], deep.inputs[0])
    own = rng.uniform(-vary, vary)
    to = m.node("ShaderNodeVectorMath", operation="MULTIPLY")
    to.inputs[1].default_value = srgb(shade(color, own))
    m.link(deep.outputs[0], to.inputs[0])
    paint = to.outputs[0]
    # Short dark pores, much finer than the photograph has them at this size.
    pores = m.noise(fine, 2.6, 4, 0.75)
    paint = _mix(m, span(m, pores, 0.40, 0.30, 0, 0.42), paint, shade(color, -0.55))
    cloud = k("ADD", k("MULTIPLY", m.noise((0.5, 1, 1), 0.5, 4, 0.55), 0.40), 0.80)
    paint = _mix(m, 1.0, paint, _grey(m, cloud), "MULTIPLY")
    place = m.node("ShaderNodeCombineXYZ")
    m.link(k("ADD", k("MULTIPLY", x, 1 / 12), rng.random()), place.inputs[0]); m.link(k("ADD", k("MULTIPLY", y, 1 / 12), rng.random()), place.inputs[1])
    t = m.node("ShaderNodeTexImage", interpolation="Cubic")
    t.image = boss._wear().m
    m.link(place.outputs[0], t.inputs[0])
    w = m.node("ShaderNodeSeparateColor")
    m.link(t.outputs[0], w.inputs[0])
    paint = _mix(m, k("MULTIPLY", w.outputs[0], 0.55 * wear), paint, shade(color, 0.45))
    paint = _mix(m, k("MULTIPLY", w.outputs[1], 0.5 * wear), paint, shade(color, -0.6))
    edge = k("ADD", k("SUBTRACT", half, k("ABSOLUTE", y)), k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 5, 6, 0.75), 0.5), 0.05))
    paint = _mix(m, span(m, edge, 0.035, 0.0, 0, 0.7 * seam), paint, "#40220f")
    # Where hands and shoes go over an edge the varnish is rubbed thin and the wood is pale.
    bevel = m.node("ShaderNodeBevel", samples=6)
    bevel.inputs["Radius"].default_value = 0.05
    dot = m.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    m.link(bevel.outputs[0], dot.inputs[0]); m.link(m.node("ShaderNodeNewGeometry").outputs["Normal"], dot.inputs[1])
    rub = k("MULTIPLY", span(m, dot.outputs["Value"], 0.995, 0.93), span(m, m.noise((0.5, 1, 1), 2.2, 4, 0.6), 0.3, 0.7, 0.35, 0.65))
    for s in glued:
        rub = k("MULTIPLY", rub, span(m, k("SUBTRACT", half, k("MULTIPLY", y, s)), 0.06, 0.16))
    paint = _mix(m, k("MULTIPLY", rub, 0.55 * wear), paint, _mix(m, 0.5, paint, shade(color, 0.5)))
    m.paint(paint)
    hand = m.noise((1, 1, 1), 0.7, 6, 0.65)
    m.link(k("ADD", span(m, hand, 0.3, 0.72, 0.15 / shine, 0.34 / shine), k("MULTIPLY", w.outputs[0], 0.2), True), m.b.inputs["Roughness"])
    m.b.inputs["Specular IOR Level"].default_value = 0.45
    m.bump(pores, 0.10, 0.006)
    m.bump(k("SUBTRACT", 1.0, k("ADD", w.outputs[0], w.outputs[1])), 0.3 * wear, 0.010)
    return m.bump(m.noise((0.25, 1, 1), 0.9, 2, 0.4), 0.18, 0.05)  # No wood stays perfectly flat, so reflections swim a little.


def joinery(x0, x1, color, along="Z", half=None):
    """Oiled oak for one board of the case. Every board is cut from another place."""
    return polished(int(x0 * 977 + x1 * 131), color, 1 / 27.0, 0.0, half or (x1 - x0) / 2 + 1, 0.85, 0.5, 0.95, 0.04, along, (x0 + x1) / 2)


@cached
def brass(color="#d6b266", rough=0.16, glint=1.6, stained=0.25):
    """Polished brass with a little tarnish in it, and the window in its shine."""
    m = Mat("TrophyBrass" + color + str(rough), color, "Metal", rough)
    n = m.noise((1, 1, 1), 3.2, 6, 0.7)
    m.paint(m.ramp(n, [(0.30, shade(color, -0.45 * stained)), (0.50, color), (0.78, shade(color, 0.22))]))
    m.link(span(m, m.noise((1, 1, 1), 5, 5, 0.7), 0.3, 0.75, rough * 0.7, rough * 1.9), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 9, 3, 0.5), 0.04, 0.01)
    if not glint:
        return m
    # A photographer would hold a white card beside the lens. This is that card: a broad soft light from the left in everything that bends.
    art.gleam(m, glint, wide=0.30, high=0.5, soft=0.10, color="#f6d79a")
    pane_ = m.b.inputs["Emission Strength"].links[0].from_socket
    seen = m.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    seen.inputs[1].default_value = Vector((-0.55, -0.80, -0.10)).normalized()
    m.link(m.node("ShaderNodeTexCoord").outputs["Reflection"], seen.inputs[0])
    soft = _math(m, "POWER", span(m, seen.outputs["Value"], 0.25, 1.0), 1.6)
    m.link(_math(m, "ADD", pane_, _math(m, "MULTIPLY", soft, 0.36)), m.b.inputs["Emission Strength"])
    return m


@cached
def mahogany(color="#3a1914"):
    """Dark lacquered wood of trophy bases."""
    m = Mat("Mahogany" + color, color, "Gloss", 0.22)
    f = m.noise((0.5, 7, 7), 3.0, 5, 0.7)
    m.paint(m.ramp(f, [(0.3, shade(color, -0.45)), (0.55, color), (0.8, shade(color, 0.12))]))
    return m.bump(f, 0.05, 0.004)


@cached
def marble(color="#d9d4ca", vein="#8b867e"):
    """Cloudy, with a few thin grey veins that run slantwise through the whole block."""
    m = Mat("TrophyMarble" + color, color, "Gloss", 0.16)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    cloud = m.ramp(m.noise((1, 1, 1), 1.3, 6, 0.6, 0.6), [(0.30, shade(color, -0.16)), (0.52, color), (0.75, shade(color, 0.35))])
    line = lambda scale, size, wide: span(m, k("ABSOLUTE", k("SUBTRACT", m.noise(scale, size, 5, 0.55, 0.7), 0.5)), wide, 0.0)
    veins = k("ADD", k("MULTIPLY", line((1.0, 0.8, 2.2), 0.75, 0.022), 0.75), k("MULTIPLY", line((2.0, 1.2, 1.0), 1.3, 0.012), 0.35), True)
    return m.paint(_mix(m, k("MULTIPLY", veins, span(m, m.noise((1, 1, 1), 1.7, 3, 0.5), 0.35, 0.6, 0.15, 1.0)), cloud, vein))


@cached
def glitter(color="#b6481f"):
    """The striped foil on the columns of school trophies."""
    m = Mat("Glitter" + color, color, "Gloss", 0.2)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, _ = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    wave = k("ADD", k("MULTIPLY", k("SINE", k("MULTIPLY", k("ARCTAN2", y, x), 30)), 0.5), 0.5)
    m.paint(_mix(m, span(m, wave, 0.2, 0.9), shade(color, -0.45), shade(color, 0.25)))
    m.b.inputs["Metallic"].default_value = 0.5
    return m


@cached
def satin(color="#1f4fae"):
    """Ribbon: fine ribs across, a soft sheen."""
    m = Mat("Satin" + color, color, "Satin", 0.42).mottle(0.08, 4)
    m.b.inputs["Sheen Weight"].default_value = 0.35
    m.b.inputs["Anisotropic"].default_value = 0.5
    return m.bump(m.noise((3, 3, 90), 2, 2, 0.5), 0.12, 0.003)


@cached
def velvet(color="#580a14"):
    """Deep red pile: dark where one looks straight into it, light where it bends away and where hands have brushed it over."""
    m = Mat("Velvet" + color, color, "Matte", 0.9)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    f = m.node("ShaderNodeLayerWeight")
    f.inputs["Blend"].default_value = 0.42
    nap = m.noise((1, 1, 1), 1.5, 5, 0.6, 1.0)
    fine = m.noise((1, 1, 1), 55, 3, 0.7)
    t = k("ADD", k("MULTIPLY", f.outputs["Facing"], 0.75), k("ADD", k("MULTIPLY", span(m, nap, 0.34, 0.70), 0.13), k("MULTIPLY", fine, 0.18)))
    m.paint(m.ramp(t, [(0.05, shade(color, -0.35)), (0.30, color), (0.60, shade(color, 0.07)), (1.0, "#b23f4a")]))
    m.b.inputs["Sheen Weight"].default_value = 0.55
    m.b.inputs["Sheen Roughness"].default_value = 0.35
    m.b.inputs["Sheen Tint"].default_value = (*srgb("#e8707a"), 1)
    m.b.inputs["Specular IOR Level"].default_value = 0.15
    m.bump(fine, 0.4, 0.006)
    return m.bump(nap, 0.25, 0.03)


@cached
def braid(color="#c59440"):
    """Gold thread."""
    m = Mat("Braid" + color, color, "Satin", 0.42)
    n = m.noise((1, 1, 1), 40, 4, 0.7)
    m.paint(m.ramp(n, [(0.3, shade(color, -0.45)), (0.52, color), (0.78, shade(color, 0.35))]))
    m.b.inputs["Metallic"].default_value = 0.35
    return m.bump(n, 0.3, 0.005)


@cached
def pane(haze=1.0, streaks=0.0):
    """A clean sheet of glass: what is behind it, and a little of the room. Glass that bends light would only add grain here.

    streaks: how bright the windows across the hallway lie on it, as slanted patches of light. Made for the glass of the case, in world coordinates.
    """
    m = Mat("Pane%.2f%.2f" % (haze, streaks), "#ffffff", "Gloss", 0.0)
    clear, shine, mix, f = m.node("ShaderNodeBsdfTransparent"), m.node("ShaderNodeBsdfGlossy"), m.node("ShaderNodeMixShader"), m.node("ShaderNodeFresnel")
    clear.inputs[0].default_value = (0.965, 0.985, 0.97, 1)
    shine.inputs["Roughness"].default_value = 0.03
    f.inputs[0].default_value = 1.45
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    path = m.node("ShaderNodeLightPath")
    how = k("MULTIPLY", k("MULTIPLY", f.outputs[0], haze), k("SUBTRACT", 1.0, path.outputs["Is Shadow Ray"]))
    m.link(how, mix.inputs[0]); m.link(clear.outputs[0], mix.inputs[1]); m.link(shine.outputs[0], mix.inputs[2])
    out = mix.outputs[0]
    if streaks:
        x, _, z = _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Position"])
        u = k("SUBTRACT", x, k("MULTIPLY", z, 0.42))  # Where this line of light meets the height 0.
        much = None
        for a, b, strong in ((146.2, 148.5, 1.0), (148.75, 149.35, 0.7), (159.1, 161.0, 0.8), (161.25, 161.7, 0.55)):
            one = k("MULTIPLY", k("MULTIPLY", span(m, u, a - 0.10, a + 0.10), span(m, u, b + 0.10, b - 0.10)), strong)
            much = one if much is None else k("ADD", much, one)
        much = k("MULTIPLY", much, span(m, z, 2.6, 7.5, 0.25, 1.0))
        much = k("MULTIPLY", much, k("MULTIPLY", path.outputs["Is Camera Ray"], k("ADD", k("MULTIPLY", m.noise((1, 1, 1), 0.8, 4, 0.6), 0.8), 0.6)))
        glow, both = m.node("ShaderNodeEmission"), m.node("ShaderNodeAddShader")
        glow.inputs[0].default_value = (*srgb("#fff0d6"), 1)
        m.link(k("MULTIPLY", much, streaks), glow.inputs[1])
        m.link(out, both.inputs[0]); m.link(glow.outputs[0], both.inputs[1])
        out = both.outputs[0]
    m.link(out, next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    return m


@cached
def glass_edge():
    """Sawn and polished glass is green where one looks into its edge."""
    m = Mat("GlassEdge", "#6fae97", "Gloss", 0.08)
    m.paint(m.ramp(m.noise((0.4, 1, 1), 3, 4, 0.6), [(0.3, "#3f7f6b"), (0.55, "#7dbba3"), (0.8, "#c4e6d8")]))
    m.b.inputs["Emission Color"].default_value = (*srgb("#8fcdb6"), 1)
    m.b.inputs["Emission Strength"].default_value = 0.10
    return m


@cached
def printed(name, tint="#ffffff", rough=0.8):
    """Paper with one of the drawings on it."""
    m = Mat("Printed" + name, tint, "Matte", rough)
    m.paint(_mix(m, 1.0, _picture(m, name).outputs[0], tint, "MULTIPLY"))
    m.b.inputs["Specular IOR Level"].default_value = 0.3
    return m.bump(m.noise((1, 1, 1), 60, 4, 0.6), 0.10, 0.004)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def _uv(o, places):
    layer = o.data.uv_layers.new(name="UV")
    for l in o.data.loops:
        layer.data[l.index].uv = places[l.vertex_index]
    return o


def _card(w, h, mat, nx=1, ny=1, bend=None, name="Card"):
    """A picture of w x h lying on Z = 0 and read from the front. bend(a, b): how high it is at this part of its width and depth."""
    v, uv = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            a, b = i / nx, j / ny
            v.append(((a - 0.5) * w, (b - 0.5) * h, bend(a, b) if bend else 0.0))
            uv.append((a, b))
    n = nx + 1
    return _uv(mesh(name, v, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(ny) for i in range(nx)], mat), uv)


def stave(x0, x1, y0, y1, z0, z1, mat, bevel=0.03, segments=3, name="Stave"):
    """A board with its grain along X, its material's zero in its own middle."""
    w, d = (x1 - x0) / 2, (y1 - y0) / 2
    return at([soft_box(-w, w, -d, d, z0 - z1, 0, mat, bevel, segments, name)], (x0 + x1) / 2, (y0 + y1) / 2, z1)[0]


def _curve(points, n=8):
    """A smooth open path through a few points."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)]
    return np.vstack(out + [p[-1:]])


def _pipe(points, radii, mat, sides=12, name="Pipe", flat=1.0):
    """A tube with its own thickness at each of its points. flat: how deep it is for its width."""
    p = [Vector(q) for q in points]
    v, side = [], None
    for i, q in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 1, 0))) if side is None else side
        side = side if side.length > 0.05 else t.cross(Vector((0, 0, 1)))
        side = (side - t * side.dot(t)).normalized()
        up = side.cross(t)
        r = radii[i] if hasattr(radii, "__len__") else radii
        v += [q + side * math.cos(a) * r + up * math.sin(a) * r * flat for a in np.linspace(0, TAU, sides, endpoint=False)]
    f = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for i in range(len(p) - 1) for j in range(sides)]
    f += [tuple(range(sides)), tuple(range((len(p) - 1) * sides, len(p) * sides))]
    return mesh(name, v, f, mat)


# ---- the bench ---------------------------------------------------------------------------------------------------------

def bench():
    """The top of the bench from LEFT to RIGHT in world coordinates, its front edge rounded by a hundred years of waiting, and the board on it."""
    out, rng = [], random.Random(12)
    top, thick = FLOOR - DROP, 0.34 - DROP
    rows = [FRONT, 1.28, 3.20, 5.05, 7.0, 9.4]
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        cuts = [LEFT, *sorted(LEFT + q for q in ((11.2, 21.5), (16.4, 31.0), (8.1, 25.3), (19.0, 33.2), (12.5, 28.0))[j]), RIGHT]
        for x0, x1 in zip(cuts, cuts[1:]):
            m = polished(rng.randrange(10 ** 6), "#a67a51", 1 / 34.0, 0.8, (b - a) / 2)
            out.append(stave(x0 + 0.004, x1 - 0.004, a + 0.003, b - 0.003, top - thick, top - rng.uniform(0, 0.004), m, 0.11 if j == 0 else 0.010, 6 if j == 0 else 2, "Bench"))
    # The step face at the left end: a solid strip across the ends of the boards, and below it the side of the bench.
    m = polished(77, "#9e7048", 1 / 34.0, 0.2, 0.3)
    end = at([soft_box(-5.0, 5.0, -0.16, 0.16, -thick, 0, m, 0.085, 6, "Nose")], LEFT + 0.16, FRONT + 5.0, top + 0.012, turn=-90)
    out += end
    # It all lies on a thicker slab that comes further forward, and that on the side of the bench.
    out.append(stave(LEFT + 0.05, RIGHT, FRONT - 1.1, 2.0, FLOOR - 0.95, FLOOR - 0.335, polished(78, "#a07248", 1 / 34.0, 0, 1.6), 0.10, 5, "Slab"))
    out.append(stave(LEFT + 0.16, RIGHT, FRONT - 0.9, 9.4, -0.05, FLOOR - 0.94, polished(79, "#86562e", 1 / 34.0, 0, 5.0), 0.02, 2, "Apron"))
    # The board: three staves glued so well that one only sees it by their grain.
    x0, x1, y0, y1 = BOARD
    n = 3
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        m = polished((31, 52, 9)[i], "#966745", 1 / 40.0, 0.35, (b - a) / 2, 1.15, vary=0.012, glued=((1,), (-1, 1), (-1,))[i])
        o = stave(x0, x1, a, b, FLOOR - 0.34, FLOOR + 0.012, m, 0, 1, "Board")
        out.append(_round(o, x1 - x0, b - a, i == 0, i == n - 1))
    return out


def _round(o, w, d, front, back, r=0.055):
    """Rounds only the outer edges of a stave, so that the joints to its neighbours stay closed."""
    bw = o.data.attributes.new("bevel_weight_edge", "FLOAT", "EDGE")
    for e in o.data.edges:
        a, b = [o.data.vertices[i].co for i in e.vertices]
        ends = abs(a.x - b.x) < 1e-5 and abs(abs(a.x) - w / 2) < 1e-4
        long = abs(a.y - b.y) < 1e-5 and (front and a.y < 0 or back and a.y > 0)
        corner = abs(a.z - b.z) > 1e-4
        bw.data[e.index].value = 1.0 if long or ends and not corner else 0.0
    for q in list(o.modifiers):
        o.modifiers.remove(q)
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method = r, 5, "WEIGHT"
    o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    return o


# ---- yearbooks ---------------------------------------------------------------------------------------------------------

def slip(kind, rng, curl=0.03):
    """One detention slip, 12.5 x 9 centimetres, lying on Z = 0. Paper that was carried in a fist never lies quite flat."""
    w, h = size("detention slip")
    lift = [rng.random() ** 2 * curl for _ in range(4)]
    p, q = rng.uniform(0, 6), rng.uniform(0, 6)
    bend = lambda a, b: (lift[0] * max(0, 1 - (a + b) * 1.9) ** 2 + lift[1] * max(0, 1 - (1 - a + b) * 1.9) ** 2 + lift[2] * max(0, 1 - (a + 1 - b) * 1.9) ** 2 + lift[3] * max(0, 1 - (2 - a - b) * 1.9) ** 2) * 2.2 + 0.0025 * (1 + math.sin(a * 5 + p) * math.cos(b * 4 + q))
    o = _card(w, h, printed("trophy_slip_" + kind, "#f4ece8" if "pink" in kind else "#f2eee0"), 18, 13, bend, "Slip")
    o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0045
    return o


def yearbooks(side=1):
    """Two thick school yearbooks lying on each other, 22 wide and 28.5 centimetres deep, the lower ends of their pages to the player, with detention slips strewn on top.

    The origin is the middle of their front edge. side: 1 for the left stack, -1 for the right one.
    """
    rng = random.Random(5 if side > 0 else 9)
    w, d, h = *size("yearbook")[:2], 0.647
    leaf = books.leaves("#d9c9a6", "#9a8159", 24)
    # A hardback is made with its spine to the player, so it is turned until that is on the left.
    low = at(books.hardback(d, w, h, "#1b3537" if side > 0 else "#6a2b25", bands=None, wear=0.55, seed=61 + side, leaf=leaf), turn=-90)
    cloth = "#6f2e27" if side > 0 else "#1b3537"  # The stacks lie the other way round, or they would look like twins.
    a, b = d - 0.05, w - 0.04
    top = books.hardback(a, b, h, cloth, bands=None, wear=0.5, seed=71 + side, leaf=leaf)
    gold = books.gilding("#c79a58", cloth)
    title = books.gilt_frame(a, b, 0, corners=False, mat=gold) + at([books._word("YEARBOOK", 0, 1.35, 0.40, 2.9, gold), books._word("OUR SCHOOL", 0, 0.75, 0.17, 2.0, gold), *at([books._area(rooms.star_outline(0.50, 0.42, 90, False), gold), books.strokes([[(math.cos(q) * r, math.sin(q) * r) for q in np.linspace(0, TAU, 61)] for r in (0.72, 0.78)], 0.022, gold)], 0, -0.45)], 0, 0.06, 0, 90)
    top[0] = books.pressed(top[0], a, b, h, (), title)
    out = at(low + at(at(top, turn=-90), side * 0.015, -0.01, h - 0.004, side * 0.5), 0, d / 2)
    # The slips: a small pile that somebody has pushed over, the last one lying loose on top of it.
    z = 2 * h - 0.002
    lie = [("yellow2", -0.30, 2.30, -14), ("pink2", -0.55, 1.75, 6), ("yellow1", 0.35, 2.05, -24), ("pink1", -0.30, 1.55, 9)]
    if side < 0:
        lie = [("pink2", -0.25, 2.25, 12), ("yellow2", 0.40, 1.85, -7), ("pink1", -0.35, 1.70, 21), ("yellow1", 0.20, 1.50, -11)]
    for i, (kind, x, y, turn) in enumerate(lie):  # Only the last one may curl, or the others would come through it.
        out += at([slip(kind, rng, 0.035 if i == len(lie) - 1 else 0)], x, y, z, turn)
        z += 0.0075
    return out


# ---- the golden hall pass ----------------------------------------------------------------------------------------------

@cached
def _engraved():
    """The plate: brushed gold, letters cut into it with brown wax in them."""
    m = Mat("Engraved", "#d9ac4c", "Metal", 0.3)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    cut = m.node("ShaderNodeSeparateColor")
    m.link(_picture(m, "trophy_plate").outputs[0], cut.inputs[0])
    hair, spot = m.noise((0.5, 60, 60), 2.2, 4, 0.7), m.noise((1, 1, 1), 2.4, 6, 0.65)
    c = m.ramp(hair, [(0.25, "#c08e34"), (0.5, "#dcae4e"), (0.8, "#f0cb74")])
    c = _mix(m, span(m, spot, 0.52, 0.74, 0, 0.35), c, "#9a6a28")
    c = _mix(m, k("MULTIPLY", cut.outputs[1], 0.35), c, "#8a5a20")
    c = _mix(m, span(m, cut.outputs[0], 0.25, 0.65, 0, 0.94), c, "#341a08")
    m.paint(c)
    m.link(k("SUBTRACT", 0.80, k("MULTIPLY", span(m, cut.outputs[0], 0.2, 0.6), 0.75)), m.b.inputs["Metallic"])
    m.link(k("ADD", span(m, spot, 0.3, 0.7, 0.20, 0.36), k("MULTIPLY", cut.outputs[0], 0.4), True), m.b.inputs["Roughness"])
    m.bump(k("SUBTRACT", 1.0, cut.outputs[0]), 0.9, 0.022)
    return m.bump(hair, 0.06, 0.003)


def _notched(w, h, r, n=8):
    """A plate whose corners are hollow quarter circles."""
    out = []
    for cx, cy, a in ((w / 2, h / 2, 270), (-w / 2, h / 2, 0), (-w / 2, -h / 2, 90), (w / 2, -h / 2, 180)):
        out += [(cx + math.cos(math.radians(a - 90 * i / n)) * r, cy + math.sin(math.radians(a - 90 * i / n)) * r) for i in range(n + 1)]
    return out


def hall_pass():
    """The treasure: a brass plate on a dark board, 2.3 wide and 1.3 high, leaning back a little. The origin is the middle of its foot."""
    w, h, t = 2.3, 1.3, 0.16
    wood = Mat("PassWood", "#4a2a1b", "Satin", 0.34)
    f = wood.noise((0.35, 6, 6), 2.4, 6, 0.7, 0.6)
    wood.paint(wood.ramp(f, [(0.30, "#2a150d"), (0.48, "#4c2b1b"), (0.62, "#5d3722"), (0.8, "#70452b")]))
    wood.bump(f, 0.10, 0.005)
    out = [art.loft(w, h, 0.035, [(0.02, -t), (0.0, -t + 0.02), (0.0, -0.055), (0.018, -0.045), (0.022, -0.030), (0.050, -0.004), (0.065, 0.0)], wood, name="Board")]
    # The plate in steps: a rim, a hollow beside it, and the field with the words.
    pw, ph, v, faces = 2.0, 1.0, [], []
    steps = [(0.0, 0.0, 0.10), (0.0, 0.026, 0.10), (0.008, 0.034, 0.10), (0.030, 0.034, 0.10), (0.040, 0.022, 0.10), (0.050, 0.022, 0.10)]
    for inset, z, r in steps:
        v += [(x, y, z) for x, y in _notched(pw - 2 * inset, ph - 2 * inset, r)]
    n = len(v) // len(steps)
    faces += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(steps) - 1) for i in range(n)]
    plate = mesh("Plate", v, faces, brass("#d2a244", 0.2, 0.0, 0.7), smooth=False)
    field = [(x, y) for x, y in _notched(pw - 0.10, ph - 0.10, 0.10)]
    bm = bmesh.new()  # Cut into small squares, because the photographer leaves out a face that is hidden, and this one has hollow corners.
    bmesh.ops.triangulate(bm, faces=[bm.faces.new([bm.verts.new((x, y, 0.022)) for x, y in field])])
    for axis, far in ((0, pw), (1, ph)):
        for q in np.arange(-far / 2 + 0.2, far / 2, 0.2):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(q, q, 0), plane_no=(1, 0, 0) if axis == 0 else (0, 1, 0))
    d = bpy.data.meshes.new("Field")
    bm.to_mesh(d); bm.free()
    face = bpy.data.objects.new("Field", d)
    bpy.context.collection.objects.link(face)
    d.materials.append(_engraved().m)
    for q in d.polygons:
        if q.normal.z < 0:
            q.flip()
    out += [plate, _uv(face, [(q.co.x / 2.0 + 0.5, q.co.y / 1.0 + 0.5) for q in d.vertices])]
    for sx in (-1, 1):  # Small domed nails in the hollow corners.
        for sy in (-1, 1):
            out += at([lathe([(0.0, 0.030), (0.016, 0.027), (0.027, 0.016), (0.030, 0.0)], brass("#b98a38", 0.25, 0.0), sides=18)], sx * (pw / 2 - 0.018), sy * (ph / 2 - 0.018), 0)
    # Up on its edge, and back against the cushion.
    return at(at(out, 0, 0, h / 2, tilt=90), 0, 0, 0, tilt=-9)


def cushion():
    """Red velvet with gold piping and tassels, 20 x 12 centimetres, which is all the room there is between the heroes and the case. The origin is below the hall pass, which stands 1.0 high and behind the middle."""
    w, d, seam, n, back = 4.0, 2.45, 0.40, 120, 0.39
    plan = lambda u, v: Vector((w / 2 * u * (1 - 0.075 * (1 - v * v)), d / 2 * v * (1 - 0.10 * (1 - u * u)), 0))

    def edge(u, v):  # The seam sags between the corners and dips under its own weight.
        return seam - 0.07 * (1 - abs(u * v)) + 0.02 * math.sin(u * 5 + v * 3)

    def full(u, v):
        return ((1 - abs(u) ** 2.6) * (1 - abs(v) ** 2.6)) ** 0.42

    def crease(u, v):
        """Folds that run from the corners and the seam towards the middle, and the hollow under the plaque."""
        c = (1 - abs(u)) ** 2 + (1 - abs(v)) ** 2
        a = math.atan2(1 - abs(v), 1 - abs(u))
        k = 0.075 * math.exp(-c / 0.20) * math.sin(a * 9 + (u > 0) * 1.3 + (v > 0) * 2.1)
        k += 0.028 * math.sin(u * 23 + math.sin(u * 7) * 2) * math.exp(-((abs(v) - 0.93) / 0.13) ** 2)
        k += 0.034 * noise.noise((u * 2.2, v * 1.6, 3.0)) + 0.008 * noise.noise((u * 7, v * 5, 1.0))
        return k
    rows = {}
    for s in (1, -1):
        v = []
        for j in range(n + 1):
            for i in range(n + 1):
                u, q = -math.cos(math.pi * i / n), -math.cos(math.pi * j / n)
                p, f = plan(u, q), full(u, q)
                if s > 0:
                    high = 1.075 - edge(u, q)
                    z = edge(u, q) + high * f + crease(u, q) * min(1, f * 1.6)
                    x, y = p.x, p.y
                    dent = math.exp(-(max(0, abs(x) - 1.12) / 0.16) ** 2 - (max(0, abs(y - back) - 0.06) / 0.20) ** 2)
                    z = z * (1 - dent) + min(z, 0.998) * dent
                else:
                    z = max(0.0, edge(u, q) * (1 - f * 1.25))
                v.append((p.x, p.y, z))
        rows[s] = v
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    out = [mesh("Cushion", rows[s], f, velvet()) for s in (1, -1)]
    # Piping: three gold threads twisted around each other, all along the seam.
    m = 360
    ring = []
    for i in range(m):
        t = i / m * 4
        k, a = int(t), (t % 1) * 2 - 1
        u, q = ((a, -1), (1, a), (-a, 1), (-1, -a))[k]
        ring.append(plan(u, q) * 1.008 + Vector((0, 0, edge(u, q))))
    paths = []
    for strand in range(3):
        p = []
        for i, c in enumerate(ring):
            for sub in range(4):
                c2 = c.lerp(ring[(i + 1) % m], sub / 4)
                way = (ring[(i + 1) % m] - ring[i - 1]).normalized()
                side = way.cross(Vector((0, 0, 1))).normalized()
                a = (i + sub / 4) / m * TAU * 88 + strand * TAU / 3
                p.append(c2 + (side * math.cos(a) + Vector((0, 0, 1)) * math.sin(a)) * 0.022)
        paths.append(p)
    out.append(tubes(paths, 0.024, braid(), 7, True, "Piping"))
    rng = random.Random(3)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        c = plan(sx, sy) * 1.01 + Vector((0, 0, edge(sx, sy)))
        out += tassel(c, Vector((sx * 0.62, 0.04 if sy < 0 else -0.25, 0)), rng)
    return at(out, 0, -back)


def tassel(top, way, rng):
    """It hangs from a corner of the cushion and its threads lie on the bench."""
    a = top + way * 0.16 + Vector((0, 0, -0.10))
    down = (way * 0.55 + Vector((0, 0, -0.9))).normalized()
    knot = lathe([(0, 0.10), (0.035, 0.095), (0.062, 0.06), (0.066, 0.02), (0.052, -0.02), (0.050, -0.035), (0.058, -0.045), (0.058, -0.075), (0.048, -0.085), (0.05, -0.10)], braid("#b98634"), sides=24, name="Knot")
    knot.matrix_world = Matrix.Translation(a) @ (-down).to_track_quat("Z", "Y").to_matrix().to_4x4()
    paths = []
    end = a + down * 0.08
    for i in range(150):
        q, r = rng.uniform(0, TAU), math.sqrt(rng.random())
        side = Vector((math.cos(q), math.sin(q), 0))
        foot = end + Vector((way.x, way.y, 0)) * rng.uniform(0.18, 0.40) + side * 0.12 * r
        foot.z = rng.uniform(0.010, 0.05)
        mid = end + side * 0.06 * r + down * 0.12
        mid.z = max(0.05, mid.z)
        paths.append([end + side * 0.035 * r, mid, mid.lerp(foot, 0.6) - Vector((0, 0, 0.02 if mid.z > 0.1 else 0)), foot])
    paths = [[Vector(q) for q in _curve([tuple(z) for z in p], 4)] for p in paths]
    return [knot, _pipe([top, top.lerp(a, 0.5) + Vector((0, 0, 0.01)), a - down * 0.08], 0.028, braid(), 10, "Cord"), tubes(paths, 0.006, braid("#cc9c48"), 5, name="Threads")]


# ---- trophies ----------------------------------------------------------------------------------------------------------

@cached
def _plates():
    """Brushed brass with the words of the engraver in it."""
    m = Mat("TrophyPlate", "#cfa85c", "Metal", 0.3)
    cut = m.node("ShaderNodeSeparateColor")
    m.link(_picture(m, "trophy_plates").outputs[0], cut.inputs[0])
    hair = m.noise((0.5, 60, 60), 2.2, 4, 0.7)
    c = m.ramp(hair, [(0.25, "#b98c42"), (0.5, "#d6b065"), (0.8, "#ecd08c")])
    m.paint(_mix(m, span(m, cut.outputs[0], 0.25, 0.65, 0, 0.92), c, "#36200f"))
    m.link(_math(m, "SUBTRACT", 0.75, _math(m, "MULTIPLY", span(m, cut.outputs[0], 0.2, 0.6), 0.7)), m.b.inputs["Metallic"])
    return m.bump(_math(m, "SUBTRACT", 1.0, cut.outputs[0]), 0.6, 0.008)


def plate(words, y, z, w=1.4):
    """An engraved plate, usually 7 x 2.5 centimetres, on a front at this depth, its middle this high. words: which line of trophy_plates it is, from above."""
    n, h = 6, w * 0.5 / 1.4
    o = _card(w, h, _plates(), 7, 3)
    for q in o.data.uv_layers["UV"].data:
        q.uv = (q.uv[0], 1 - (words + 1 - q.uv[1]) / n)
    return at([soft_box(-w / 2, w / 2, 0, 0.022, z - h / 2, z + h / 2, brass("#c9a25a", 0.3, 0.0, 0.8), 0.006, 2, "Plate")], 0, y - 0.022) + at([o], 0, y - 0.0235, z, tilt=90)


def base(w, d, h, words, mat=None):
    """The block under a big trophy: a foot, a hollow moulding, the block with its plate and a thin slab above it."""
    mat = mat or mahogany()
    hollow = [(0.03 + 0.15 * math.sin(q), 0.24 + 0.15 * (1 - math.cos(q))) for q in np.linspace(0, math.pi / 2, 7)]
    steps = [(0.02, 0), (0, 0.02), (0, 0.19), (0.008, 0.205), (0.022, 0.212), (0.03, 0.24), *hollow[1:], (0.19, 0.41), (0.19, h - 0.13), (0.15, h - 0.12), (0.145, h - 0.10), (0.145, h - 0.02), (0.165, h)]
    return [art.loft(w, d, 0.06, steps, mat, n=5, name="Base")] + plate(words, -d / 2 + 0.19, (h + 0.27) / 2)


def cup(h=6.8, r=1.05, handles="tall", gold="#d8b468", block=(2.7, 2.2, 1.25), words=0, sides=144):
    """A loving cup on its block, 34 centimetres high. r: nearly half as wide as its lip. block: width, depth and height of its base."""
    m, high = brass(gold), block[2]
    out = base(*block, words)
    k = h - high
    f = lambda pts: [(x * r, high + z * k) for x, z in pts]
    soft = lambda pts, n=5: [tuple(q) for q in _curve([(*q, 0) for q in pts], n)[:, :2]]
    foot = [(0, 0), (0.88, 0), (0.92, 0.004), (0.935, 0.012), (0.92, 0.020), (0.88, 0.024), (0.875, 0.030)] + soft([(0.855, 0.034), (0.80, 0.046), (0.64, 0.072), (0.42, 0.108), (0.27, 0.150), (0.205, 0.186)]) + [(0.25, 0.189), (0.265, 0.195), (0.25, 0.201), (0.21, 0.204)]
    knop = soft([(0.20, 0.208), (0.30, 0.218), (0.37, 0.235), (0.385, 0.246), (0.37, 0.257), (0.28, 0.272), (0.19, 0.282)]) + [(0.235, 0.286), (0.245, 0.291), (0.235, 0.296), (0.20, 0.300)]
    bowl = soft([(0.20, 0.304), (0.33, 0.318), (0.47, 0.345), (0.585, 0.395), (0.675, 0.465), (0.745, 0.56), (0.80, 0.68), (0.85, 0.82), (0.90, 0.92), (0.99, 0.975), (1.06, 0.988)]) + [(1.07, 0.994), (1.06, 1.0), (1.00, 1.0), (0.88, 0.95), (0.81, 0.83), (0.67, 0.58), (0.50, 0.41), (0.0, 0.35)]
    cupped = lathe(f(foot + knop + bowl), m, sides=sides, name="Cup")
    # Lobes are hammered into the foot and into the lower part of the bowl.
    for v in cupped.data.vertices:
        z = (v.co.z - high) / k
        ease = lambda a, b, c, d: min(1, max(0, min((z - a) / (b - a), (d - z) / (d - c))))
        q, how, n = (ease(0.036, 0.05, 0.10, 0.17), 0.045, 20) if z < 0.2 else (ease(0.312, 0.34, 0.44, 0.50), 0.040, 24)
        if q > 0 and v.co.xy.length > 1e-4:
            s = 1 + how * q * (abs(math.cos(math.atan2(v.co.y, v.co.x) * n / 2)) ** 0.7 * 2 - 1)
            v.co.x *= s; v.co.y *= s
    out.append(cupped)
    for z, q in ((0.505, 0.712), (0.525, 0.726), (0.835, 0.857)):
        out.append(lathe(f([(q, z - 0.006), (q + 0.022, z - 0.004), (q + 0.028, z), (q + 0.022, z + 0.004), (q + 0.004, z + 0.007)]), m, sides=sides, name="Ring"))
    beads = [((math.cos(a) * 0.90 * r, math.sin(a) * 0.90 * r, high + 0.027 * k), 0.026) for a in np.linspace(0, TAU, 96, endpoint=False)]
    beads += [((math.cos(a) * 0.385 * r, math.sin(a) * 0.385 * r, high + 0.246 * k), 0.020) for a in np.linspace(0, TAU, 48, endpoint=False)]
    out.append(_beads(beads, m))
    for s in (-1, 1):
        path = {"tall": [(0.60, 0.41), (0.86, 0.395), (1.16, 0.45), (1.44, 0.62), (1.58, 0.83), (1.56, 1.00), (1.42, 1.06), (1.28, 1.03), (1.24, 0.96), (1.08, 0.92), (0.86, 0.90)],
                "round": [(0.58, 0.40), (0.92, 0.37), (1.34, 0.47), (1.52, 0.68), (1.38, 0.86), (1.10, 0.90), (0.84, 0.86)],
                "wing": [(0.56, 0.385), (0.84, 0.335), (1.16, 0.36), (1.42, 0.52), (1.56, 0.78), (1.50, 1.02), (1.30, 1.08), (1.14, 0.99), (1.02, 0.93), (0.85, 0.89)]}[handles]
        p = _curve([(s * x * r, 0, high + z * k) for x, z in path], 9)
        t = np.linspace(0, 1, len(p))
        out.append(_pipe(p, 0.062 * (1 + 0.5 * np.sin(t * math.pi) ** 2), m, 18, "Handle", 0.75))
        # A small scroll where the handle leaves the bowl.
        x, z = path[1]
        curl = [(s * (x * r + math.cos(a) * 0.17 * q), 0, high + z * k - 0.19 * r + math.sin(a) * 0.17 * q) for a, q in zip(np.linspace(math.pi / 2, -math.pi * 1.1, 18), np.linspace(1, 0.45, 18))]
        out.append(_pipe(curl, np.linspace(0.060, 0.034, 18), m, 12, "Scroll", 0.8))
        out.append(rooms.ball(tuple(curl[-1]), (0.055,) * 3, m, 14))
    return out


def _beads(places, mat):
    """A row of little balls in one mesh."""
    v, f = [], []
    for c, r in places:
        k = len(v)
        ring = [(math.cos(a), math.sin(a)) for a in np.linspace(0, TAU, 8, endpoint=False)]
        v += [Vector(c) + Vector((x * math.sin(b), y * math.sin(b), math.cos(b))) * r for b in (0.3, 0.9, 1.57, 2.24, 2.84) for x, y in ring]
        f += [(k + j * 8 + i, k + j * 8 + (i + 1) % 8, k + j * 8 + 8 + (i + 1) % 8, k + j * 8 + 8 + i) for j in range(4) for i in range(8)] + [tuple(range(k, k + 8)), tuple(range(k + 32, k + 40))]
    return mesh("Beads", v, f, mat)


POSES = {  # Head, neck, shoulders, elbows, hands, hips, knees, feet of a figure one unit high.
    "ball": dict(head=(0.02, 0.885), neck=(0.0, 0.79), hip=(-0.02, 0.48), arms=(((0.085, 0.76), (0.20, 0.86), (0.13, 1.02)), ((-0.085, 0.75), (-0.17, 0.62), (-0.05, 0.56))), legs=(((0.04, 0.47), (0.12, 0.27), (0.05, 0.03)), ((-0.06, 0.47), (-0.13, 0.27), (-0.20, 0.03))), thing="ball"),
    "run": dict(head=(0.10, 0.88), neck=(0.07, 0.785), hip=(-0.02, 0.49), arms=(((0.13, 0.74), (0.24, 0.62), (0.34, 0.74)), ((0.0, 0.76), (-0.14, 0.68), (-0.20, 0.54))), legs=(((0.02, 0.48), (0.20, 0.38), (0.15, 0.17)), ((-0.05, 0.48), (-0.14, 0.27), (-0.02, 0.03))), thing=None),
}


def figure(pose, h=2.5, gold="#d8b468"):
    """A little golden athlete, as plain as they are on real trophies. Its limbs are melted into one casting."""
    p, m = POSES[pose], brass(gold, 0.18, 0.8)
    q = lambda a, y=0.0: (a[0], y, a[1])
    parts = [rooms.ball(q(p["head"]), (0.052, 0.058, 0.066), m, 32), _pipe([q(p["neck"], 0), q(p["head"])], 0.026, m, 24)]
    n, s = p["neck"], p["hip"]
    chest = [(n[0], n[1] + 0.005), (n[0], n[1] - 0.03), (n[0] * 0.8 + s[0] * 0.2, n[1] * 0.75 + s[1] * 0.25), (n[0] * 0.35 + s[0] * 0.65, n[1] * 0.35 + s[1] * 0.65), s, (s[0], s[1] - 0.05)]
    parts.append(_pipe([q(c) for c in chest], [0.045, 0.088, 0.092, 0.066, 0.078, 0.060], m, 36, flat=0.68))
    for i, arm in enumerate(p["arms"]):
        y = (-0.035, 0.03)[i]
        parts.append(_pipe(_curve([q(n, 0), q(arm[0], 0), q(arm[1], y), q(arm[2], y * 1.5)], 5), np.interp(np.linspace(0, 1, 16), [0, 0.33, 0.66, 1], [0.03, 0.038, 0.027, 0.020]), m, 24))
        parts.append(rooms.ball(q(arm[2], y * 1.5), (0.026, 0.022, 0.030), m, 12))
    for i, leg in enumerate(p["legs"]):
        y = (-0.03, 0.03)[i]
        parts.append(_pipe(_curve([q(s, 0), q(leg[0], y * 0.5), q(leg[1], y), q(leg[2], y)], 5), np.interp(np.linspace(0, 1, 16), [0, 0.33, 0.66, 0.8, 1], [0.056, 0.066, 0.042, 0.042, 0.025]), m, 24))
        x, z = leg[2]
        parts.append(rooms.ball((x + 0.03, y - 0.005, z - 0.008), (0.058, 0.027, 0.024), m, 14))
    o = kit.join(parts, "Figure")
    r = o.modifiers.new("Melt", "REMESH")
    r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", 0.005, True
    o.modifiers.new("Soft", "SMOOTH").iterations = 10
    out = [o]
    if p["thing"] == "ball":
        out.append(rooms.ball((0.10, -0.05, 1.085), (0.065,) * 3, m, 22))
    out.append(lathe([(0, 0.012), (0.17, 0.012), (0.20, 0.0), (0.21, -0.05), (0.13, -0.09), (0.12, -0.12), (0, -0.12)], m, sides=32, name="Mount"))
    return kit.move(out, (0, 0, 0.12 * h), scale=h)


def column(h, r, color):
    """A foil-covered post between two discs."""
    b = brass("#d8b468", 0.2, 0.6)
    disc = [(0, 0), (r * 1.25, 0), (r * 1.27, 0.03), (r * 1.25, 0.07), (r * 1.13, 0.09), (r * 1.10, 0.13), (r, 0.14)]
    return [lathe(disc, b, sides=64, name="Disc"), lathe([(r, 0.12), (r, h - 0.12)], glitter(color), sides=96, name="Post"), lathe([(q, h - z) for q, z in disc[::-1]], b, sides=64, name="Disc")]


def athlete(pose, post=0.0, color="#3b2420", h=2.5, words=3):
    """A golden figure, 12.5 centimetres high, on a marble block. post: on a column of that height besides."""
    w, d, high = (2.0, 1.7, 0.80) if post else (1.4, 1.15, 0.72)
    out = [art.loft(w, d, 0.03, [(0.02, 0), (0, 0.02), (0, high - 0.05), (0.05, high)], marble(), n=3, name="Marble")] + plate(words, -d / 2, high * 0.48, 1.35 if post else 1.1)
    out += at(column(post, 0.42, color), 0, 0, high) if post else []
    return out + at(figure(pose, h), 0, 0, high + post)


WREATH = 1.9  # It is drawn at about half its size.


def wreath(post=0.30, color="#b0441e"):
    """A medallion between two branches of laurel, on a post: 15 centimetres high, the medallion five across."""
    m = brass("#dcbb76", 0.2, 0.7)
    out = [soft_box(-0.32, 0.32, -0.26, 0.26, 0, 0.20, marble(), 0.012, 3, "Marble")]
    out += at(kit.move(column(post * WREATH, 0.17 * WREATH, color), scale=1 / WREATH), 0, 0, 0.20)
    z = 0.20 + post
    out.append(soft_box(-0.27, 0.27, -0.2, 0.2, z, z + 0.07, marble(), 0.012, 2, "Slab"))
    z += 0.07
    out += at([lathe([(0, 0.0), (0.16, 0.0), (0.15, 0.03), (0.07, 0.07), (0.05, 0.14), (0.07, 0.17), (0.04, 0.20), (0.04, 0.30), (0, 0.30)], m, sides=32)], 0, 0, z)
    c = z + 0.66
    out += at([lathe([(0, 0.030), (0.20, 0.030), (0.215, 0.045), (0.245, 0.045), (0.26, 0.02), (0.26, -0.02), (0, -0.02)], m, sides=56, name="Medal")], 0, 0, c, tilt=90)
    out += at([text("1", 0.27, brass("#a87a2c", 0.3, 0.0), (0, 0, 0), "front", "Georgia Bold.ttf", 0.012)], 0, -0.035, c)
    v, f = [], []
    for s in (-1, 1):
        stem = [(s * 0.37 * math.cos(math.radians(a)), 0.0, c + 0.37 * math.sin(math.radians(a))) for a in np.linspace(-86, 62, 16)]
        out.append(_pipe(stem, np.linspace(0.020, 0.009, 16), m, 8, "Stem"))
        for i in range(1, 16):
            for o in (-1, 1):
                p = Vector(stem[i])
                t = (p - Vector(stem[i - 1])).normalized()
                side = Vector((t.z, 0, -t.x)) * o
                way, long = (t * 0.85 + side * 0.62).normalized(), 0.125 * (1 - 0.25 * i / 15)
                across = Vector((way.z, 0, -way.x))
                k = len(v)
                for a, b, lift in ((0, 0, 0), (0.35, 0.42, 0.012), (0.72, 0.34, 0.012), (1.0, 0.0, 0.0), (0.72, -0.34, 0.012), (0.35, -0.42, 0.012), (0.5, 0.0, 0.034)):
                    v.append(p + way * a * long + across * b * long * 0.62 + Vector((0, -lift - 0.008 * o, 0)))
                f += [(k + a, k + (a + 1) % 6, k + 6) for a in range(6)]
    leaves = mesh("Laurel", v, f, m)
    leaves.modifiers.new("Thick", "SOLIDIFY").thickness = 0.008
    return kit.move(out + [leaves], scale=WREATH)


def rosette(high=2.1, kind="#1d4aa6"):
    """A blue ribbon, 11 centimetres across, leaning on a small wire easel with its middle this high. Its tails are 20 centimetres long, so their ends lie on the floor."""
    r, tail, m, out = 1.1, 4.0, satin(kind), []
    for q, lift, pleats in ((1.0, 0.0, 40), (0.80, 0.055, 34)):  # Two rows of pleats, each pleat folded over the next.
        v, n, rings = [], pleats * 6, ((0.45, 0.02), (0.62, 0.085), (0.80, 0.115), (0.94, 0.095), (1.0, 0.060))
        for j, (t, up) in enumerate(rings):
            for i in range(n):
                a, c = i / n * TAU, (i % 6) / 6
                fold = (0.8 * c if c < 0.84 else 0.3) * 0.085 * (0.35 + 0.65 * t)
                v.append((math.cos(a) * r * q * t * (1 + (0.016 * c if j == 4 else 0)), -lift - up - fold, math.sin(a) * r * q * t * (1 + (0.016 * c if j == 4 else 0))))
        f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(rings) - 1) for i in range(n)]
        ruff = mesh("Ruff", v, f, m)
        ruff.modifiers.new("Thick", "SOLIDIFY").thickness = 0.008
        out.append(ruff)

    def print_(name):
        q = Mat("RibbonPrint" + name, kind, "Satin", 0.45).mottle(0.06, 4)
        q.b.inputs["Sheen Weight"].default_value = 0.35
        return q.paint(_mix(q, span(q, _picture(q, name).outputs[0], 0.25, 0.6, 0, 0.9), shade(kind, 0.02), "#d9b766"))
    c = 0.56
    b = lathe([(0, 0.27), (c * 0.90, 0.262), (c * 0.97, 0.25), (c, 0.23), (c, 0.14)], print_("trophy_rosette"), sides=72, name="Button")
    out += at([_uv(b, [(0.5 + q.co.x / c * 0.5, 0.5 + q.co.y / c * 0.5) for q in b.data.vertices])], 0, 0, 0, tilt=90)
    out.append(lathe([(c * 1.0, 0.13), (c * 1.06, 0.15), (c * 1.06, 0.19), (c * 1.0, 0.21)], m, sides=72, name="Hem"))
    at([out[-1]], tilt=90)
    at(out, 0, 0, 0, tilt=-9)
    for s, side, mat in ((-1, -14, m), (1, 11, print_("trophy_tail"))):  # Two tails with their ends cut like a swallow's. They hang, and then run apart over the floor.
        slide, k = math.sin(math.radians(side)), 44
        way, v, uv = [], [], []
        down = high - 0.03
        for i in range(k + 1):
            t = i / k * tail
            if t < down - 0.5:
                y, z = -0.03 - 0.05 * math.sin(t * 2.4 + s), -t
            else:  # A quarter of a circle onto the floor, and on to the side, in one low wave.
                a = min(1.0, (t - down + 0.5) / 0.785) * math.pi / 2
                on = max(0, t - down - 0.285)
                y, z = -0.03 - 0.34 * (1 - math.cos(a)) - on * 0.04, -(down - 0.5) - 0.5 * math.sin(a) + 0.10 * math.sin(min(1, on / 1.1) * math.pi) ** 2
            way.append((slide * t + (0.62 * s * max(0, t - down + 0.3)), y, z))
        for i, (x, y, z) in enumerate(way):
            for j in range(9):
                a = j / 8 - 0.5
                wide = 0.92 * (0.75 + 0.25 * min(1, i / 12))
                notch = 0.28 * (0.5 - abs(a)) * 2 if i == k else 0  # The swallow's tail.
                v.append((x + a * wide + (0.16 * s if s else 0), y - 0.012 * (s > 0) - 0.02 * math.cos(a * 5) - (abs(a) * 0.05 if z > -down + 0.2 else 0) + notch * 0.5, z + 0.012 * (s > 0)))
                uv.append((0.5 + a, 1 - i / k))
        o = _uv(mesh("Tail", v, [(i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j) for i in range(k) for j in range(8)], mat), uv)
        o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.007
        out.append(o)
    at(out, 0, 0, high)
    wire = [(-0.34, 0.55, 0.02), (-0.20, 0.06, high + 0.3), (0.20, 0.06, high + 0.3), (0.34, 0.55, 0.02)]
    return out + [tubes([rounded(wire, 0.10)], 0.022, brass("#a98238", 0.3, 0.0), name="Easel")]


def team(photo="trophy_photo", lean=9, frame="#4a2c1c"):
    """The framed photograph of a team, 25.4 x 20.3 centimetres, standing on its edge and leaning back."""
    w, h, t, rim = *size("team photo"), 0.34, 0.32
    wood, out = mahogany(frame), []
    steps = [(0.0, -0.10), (0.0, 0.10), (0.02, 0.12), (0.10, 0.12), (0.12, 0.10), (0.20, 0.085), (0.27, 0.045), (0.29, 0.055), (0.32, 0.055), (t, 0.04), (t, -0.02)]
    corner = lambda q, z: [(x, y, z) for x, y in ((-w / 2 + q, -h / 2 + q), (w / 2 - q, -h / 2 + q), (w / 2 - q, h / 2 - q), (-w / 2 + q, h / 2 - q))]
    for i in range(4):  # Four lengths of moulding, mitred.
        v = [corner(q, z)[(i + e) % 4] for q, z in steps for e in (0, 1)]
        out.append(mesh("Frame", v, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(steps) - 1)], wood, smooth=False))
    a, b = w / 2 - t, h / 2 - t
    out.append(soft_box(-a, a, -b, b, -0.05, 0.0, Mat("Mount", "#e6dece", "Matte", 0.9), 0, name="Mount"))
    a, b = a - rim, b - rim
    for g, z in ((0.07, 0.0015), (0.0, 0.003)):  # The mount is cut slantwise, and its white core shows.
        o = _card(2 * a + 2 * g, 2 * b + 2 * g, Mat("Core", "#faf7ee", "Matte", 0.9) if g else printed(photo, "#ffffff", 0.22), 1, 1)
        out += at([o], 0, 0, z)
    out.append(soft_box(-0.35, 0.35, -h / 2, h * 0.28, -0.13, -0.10, wood, 0.01, 2, "Strut"))
    return at(at(at(out, 0, h / 2, 0), 0, 0, 0, tilt=90), 0, 0, 0.012, tilt=-lean)


# ---- small things that tell how big everything is ----------------------------------------------------------------------

def whistle():
    """The spare whistle of the Hall Monitor, 5 centimetres long, standing on its belly with its mouthpiece to the left, and its orange cord."""
    m = Mat("WhistleNickel", "#d3d5d6", "Metal", 0.34)
    m.b.inputs["Metallic"].default_value = 0.5  # A perfect mirror would show nothing but the bench, and nobody would see a whistle.
    r, n = 0.215, 40
    belly = [(0.28 + math.cos(a) * r, r + math.sin(a) * r) for a in np.linspace(math.radians(-150), math.radians(96), n)]
    outline = belly + [(0.16, 0.425), (-0.02, 0.420), (-0.50, 0.375), (-0.50, 0.215), (-0.05, 0.185), (0.06, 0.16)]
    k, v, rows = len(outline), [], [(0.03, -0.19), (0.0, -0.165), (0.0, 0.165), (0.03, 0.19)]
    mid = np.mean(outline, 0)
    for inset, y in rows:
        v += [(x + (mid[0] - x) * inset * 2.2, y, z + (mid[1] - z) * inset * 2.2) for x, z in outline]
    f = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(3) for i in range(k)] + [tuple(range(k)), tuple(range(3 * k, 4 * k))]
    body = mesh("Whistle", v, f, m)
    for q in body.data.polygons:
        q.use_smooth = len(q.vertices) == 4 and abs(q.normal.y) < 0.5
    hole = Mat("WhistleHole", "#14110e", "Matte", 0.9)
    out = [body, soft_box(0.02, 0.17, -0.13, 0.13, 0.40, 0.4285, hole, 0.004, 1, "Slot")]
    out.append(lathe([(0, 0.197), (0.13, 0.196), (0.15, 0.191)], m, sides=40, name="Boss"))
    at([out[-1]], 0.28, 0, r, tilt=90)
    out.append(tubes([[(0.53 + 0.075 * math.cos(a), 0.012 * math.sin(a), 0.20 + 0.075 * math.sin(a)) for a in np.linspace(0, TAU, 28, endpoint=False)]], 0.014, m, 8, True, "Ring"))
    # The cord: two strands out of the ring, a knot, and the loop that goes around a neck.
    cord = Mat("Cord", "#e0782a", "Matte", 0.85).mottle(0.06, 9)
    cord.bump(cord.noise((1, 1, 1), 42, 3, 0.7), 0.5, 0.006)
    loop = _curve([(0.60, 0.0, 0.16), (0.82, -0.02, 0.05), (1.10, 0.10, 0.04), (1.62, 0.36, 0.04), (2.12, 0.16, 0.04), (2.36, -0.30, 0.04), (1.98, -0.66, 0.04), (1.36, -0.60, 0.04), (0.82, -0.72, 0.04), (0.20, -0.62, 0.04), (-0.05, -0.42, 0.04), (0.35, -0.36, 0.05), (0.80, -0.22, 0.11), (1.02, 0.06, 0.12)], 10)
    return out + [_pipe(loop, 0.038, cord, 10, "Cord"), rooms.ball((1.05, 0.06, 0.09), (0.10, 0.08, 0.075), cord, 16)]


def coin(r=0.19):
    """A copper penny for the milk money, 1.9 centimetres across."""
    m = Mat("Copper", "#a8643c", "Metal", 0.36)
    n = m.noise((1, 1, 1), 9, 6, 0.7)
    m.paint(m.ramp(n, [(0.3, "#5e3522"), (0.52, "#a8643c"), (0.8, "#d89a6c")]))
    m.bump(n, 0.2, 0.006)
    print_ = text("1", r * 1.08, m, (0, 0, 0.026), "top", "Georgia Bold.ttf", 0.004)
    return [lathe([(0, 0.026), (r * 0.86, 0.026), (r * 0.89, 0.032), (r * 0.97, 0.032), (r, 0.028), (r, 0.004), (r * 0.98, 0), (0, 0)], m, sides=72, name="Coin"), print_]


def paper_clip():
    """4.6 centimetres of bent wire, lying flat."""
    w, d = size("paperclip")
    a, b, r = w / 2, d / 2, 0.018
    path = [(-a * 0.35, -b * 0.55, r), (a * 0.72, -b * 0.55, r), (a * 0.72, b * 0.62, r), (-a, b * 0.62, r), (-a, -b, r), (a, -b, r), (a, b, r), (-a * 0.62, b, r * 2.2)]
    return [tubes([rounded(path, 0.13, 8)], r, steel("#c8c6c0", 0.25), 10, name="Clip")]


def bits_left():
    """A pencil stub, as it lies where somebody had to write something a hundred times, a coin and a paper clip."""
    return at(pencil("#d9a02e", 1.25, thick=0.18), -0.55, 0.15, 0, -24) + at(coin(), 0.75, 0.45, 0, 30) + at(paper_clip(), 0.45, -0.45, 0, 38)


# ---- the case ----------------------------------------------------------------------------------------------------------

POST, TOP = 1.0, 7.5  # How wide its posts are, and how far up things are built. From there on nobody sees them.


def case(top=TOP):
    """The oak case, its glass and its light, in world coordinates."""
    x0, x1, y0, y1 = CASE
    oak_, back = "#8f5a34", "#a36d45"
    out, a, c, low = [], x0 + POST, x1 - POST, FLOOR + 0.84

    def b(x, y, d, e, f, g, mat=None, bevel=0.03, seg=3, name="Post"):
        out.append(soft_box(x, y, d, e, f, g, mat or joinery(x, y, oak_), bevel, seg, name))
    rail = lambda d, e, z, f, bevel=0.03, name="Rail", seed=0: out.append(stave(a, c, d, e, z, f, polished(int(a * 31 + z * 7) + seed, oak_, 1 / 27.0, 0.0, 3.0, 0.85, 0.5, 0.95), bevel, 3, name))
    for x, inner in ((x0, 1), (c, -1)):  # Posts of five centimetres, and a thin bead where the glass runs.
        b(x, x + POST, y0 - 0.10, WALL + 0.3, FLOOR - DROP, top, bevel=0.055, seg=4)
        edge = x + POST if inner > 0 else x
        b(edge - 0.12 if inner > 0 else edge - 0.05, edge + 0.05 if inner > 0 else edge + 0.12, y0 - 0.135, y0 - 0.06, low - 0.02, top, bevel=0.03, seg=4, name="Bead")
        b(min(edge, edge + inner * 0.08), max(edge, edge + inner * 0.08), y0 + 0.34, y1, FLOOR, top, joinery(edge, edge + 0.1, back), 0, name="Side")
    rail(y0 - 0.07, y0 + 0.34, FLOOR - DROP, low, 0.045)
    rail(y0 - 0.105, y0 - 0.05, low - 0.14, low - 0.05, 0.03, "Bead", 3)
    # Two sheets of glass slide past each other in a track of aluminium.
    track = steel("#a7a49c", 0.36)
    for y in (y0 + 0.02, y0 + 0.16, y0 + 0.30):
        b(a, c, y - 0.012, y + 0.012, low - 0.02, low + 0.05, track, 0.006, 2, "Track")
    middle, over, glass = 154.0, 0.30, pane(1.0, 0.17)
    for p, q, y, end in ((a, middle + over, y0 + 0.23, 1), (middle - over, c, y0 + 0.09, -1)):
        out.append(mesh("Glass", [(p, y, low), (q, y, low), (q, y, top), (p, y, top)], [(0, 1, 2, 3)], glass if end < 0 else pane(1.0, 0.0), smooth=False))
        e = q if end > 0 else p
        b(e - 0.008, e + 0.008, y - 0.045, y + 0.045, low, top, glass_edge(), 0.004, 2, "Edge")
    # The lock of every shop and every school: a toothed steel bar that hooks around the inner sheet, and a barrel on it.
    shine, z = steel("#c6c4bd", 0.22), low + 0.42
    teeth = [(middle - over - 1.1 + i * 0.08 + q, z - 0.06 + up) for i in range(12) for q, up in ((0.0, 0.0), (0.02, 0.035))]
    line = [(middle - over - 1.1, z + 0.06)] + [(middle - over - 0.1, z + 0.06)] + teeth[::-1]
    n = len(line)
    out.append(mesh("LockBar", [(x, y, h) for y in (y0 + 0.03, y0 + 0.06) for x, h in line], [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], shine, smooth=False))
    lock = at([lathe([(0, 0.20), (0.14, 0.20), (0.15, 0.19), (0.15, 0.17), (0.185, 0.165), (0.20, 0.15), (0.20, 0.0)], shine, sides=48, name="Lock")], middle - over - 0.15, y0 + 0.07, z, tilt=90)
    out += lock + [soft_box(middle - over - 0.165, middle - over - 0.135, y0 - 0.134, y0 - 0.12, z - 0.07, z + 0.07, Mat("Keyhole", "#15120f", "Matte", 0.9), 0.004, 1, "Keyhole")]
    out.append(stave(a, c, y0 + 0.34, y1, FLOOR, DECK, polished(5, "#a87443", 1 / 34.0, 0.0, 2.0, 1.2, 0.4), 0.01, 2, "Deck"))
    n = 11
    for i in range(n):  # The back is of boards nine centimetres wide, with a small bead between them.
        p, q = a + (c - a) * i / n, a + (c - a) * (i + 1) / n
        b(p + 0.006, q - 0.006, y1, y1 + 0.06, FLOOR, top, joinery(p, q, back), 0.018, 2, "Back")
    b(a, c, y1 + 0.05, y1 + 0.08, FLOOR, top, Mat("Gap", "#241208"), 0, name="Behind")
    # Slotted steel strips, 16 millimetres wide, carry the glass shelf above, which is far out of sight.
    s, hole = steel("#b9b6ad", 0.34), Mat("Slot", "#1a1410")
    for x in (a + 2.1, c - 1.55):
        b(x - 0.16, x + 0.16, y1 - 0.09, y1 + 0.01, DECK, top, s, 0.02, 3, "Strip")
        v, f = [], []
        for z in np.arange(DECK + 0.2, top - 0.3, 0.25):
            k = len(v)
            v += [(x - 0.022, y1 - 0.092, z), (x + 0.022, y1 - 0.092, z), (x + 0.022, y1 - 0.092, z + 0.16), (x - 0.022, y1 - 0.092, z + 0.16)]
            f.append((k, k + 1, k + 2, k + 3))
        out.append(mesh("Slots", v, f, hole, smooth=False))
    # A warm tube behind the top of the case lights what stands in it. Nobody sees it.
    lamp = Mat("Lamp", "#000000")
    lamp.b.inputs["Emission Color"].default_value = (*srgb("#ffd9a0"), 1)
    lamp.b.inputs["Emission Strength"].default_value = 30.0
    o = kit.box(a + 0.5, c - 0.5, y0 + 0.5, y0 + 0.75, top + 1.1, top + 1.16, lamp, 0, name="Lamp")
    o.visible_glossy = False
    return out + [o]


def trophies():
    """What stands in the case, in world coordinates. The middle stays empty, because in front of it lies the treasure."""
    out = []
    put = lambda o, x, y=10.08, turn=0.0: out.extend(at(o, x, y, DECK, turn))
    put(athlete("run", 2.5, "#274a86", words=2), 144.72, 10.2, 4)
    put(cup(7.0, 1.10, "tall", words=0), 147.35, 10.12, 3)
    put(team(), 151.45, 10.55, -2)
    put(athlete("ball", words=3), 151.55, 9.78, -5)
    put(rosette(), 158.45, 9.75, 4)
    put(cup(6.4, 1.04, "wing", "#cba556", (2.5, 2.2, 1.15), 1), 161.05, 10.12, -4)
    put(wreath(), 163.10, 9.95, -6)
    return out


def plaster(x0, x1, top=TOP, high=WALL):
    """The wall of the hallway, in world coordinates."""
    m = Photo("TrophyWall", "white_plaster_02", "#e9dcc4", 9.0, 0.45, 0.16, 0.9, tones=0.05, sat=0.4)
    return [soft_box(x0, x1, high, high + 0.3, FLOOR - DROP, top, m, 0, name="Plaster")]


def case_wall():
    """The case and the piece of wall at its right. MIDDLE is the middle of both, so they are photographed from where they are seen in the last fight."""
    return case() + trophies() + plaster(CASE[1], 2 * MIDDLE - CASE[0])


def case_shape(lv):
    """The case as the game has it: a box that is open to the front. What stands in it is on the photograph of its back."""
    x0, x1, y0, _ = CASE
    s, a, c, low = lv.slab, x0 + POST, x1 - POST, FLOOR + 0.84
    return [s(x, x + POST, y0 - 0.10, WALL, FLOOR - DROP, TOP) for x in (x0, c)] + [s(a, c, y0 - 0.07, y0 + 0.30, FLOOR - DROP, low), s(a, c, WALL - 0.04, WALL, low, TOP), s(x1, 2 * MIDDLE - x0, WALL, WALL + 0.1, FLOOR - DROP, TOP)]


def second_prize():
    """What did not fit into the case: a trophy, and the book with all the rules."""
    leaf = books.leaves("#cdbb95", "#8a7350", 24)
    book_ = books.hardback(2.95, 2.1, 0.5, "#3b4a5c", wear=0.7, seed=81, leaf=leaf, bands="fine") + books.spine_print(2.95, 2.1, 0.5, "HALL RULES", None, size=0.26)
    return at(cup(6.2, 0.96, "round", "#d8b468", (2.2, 1.9, 1.1), 5, 112), -1.45, 0.05, 0, 7) + at(book_, 1.35, 0.0, 0, -2)


# ---- the slip that flies -----------------------------------------------------------------------------------------------

def detention_slip():
    """A pink slip folded into a small glider, 1.3 long, its nose to -X. The origin is its middle, as with art.paper_plane."""
    m = printed("trophy_slip_glider", "#f6bfca", 0.75)
    t, mix = m.node("ShaderNodeBsdfTranslucent"), m.node("ShaderNodeMixShader")  # A little light comes through.
    t.inputs[0].default_value, mix.inputs[0].default_value = (*srgb("#f3a8ba"), 1), 0.25
    end = next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL")
    m.link(m.b.outputs[0], mix.inputs[1]); m.link(t.outputs[0], mix.inputs[2]); m.link(mix.outputs[0], end.inputs[0])
    k, out = 1.3 / 2.2, []

    def piece(points, lift, place):
        o = _uv(mesh("Fold", [(x * k, y * k * 1.12, (z + lift) * k) for x, y, z in points], [tuple(range(len(points)))], m, smooth=False), [place(*p) for p in points])
        s = o.modifiers.new("Paper", "SOLIDIFY")
        s.thickness, s.offset = 0.007, 0
        return o
    nose = (-1.1, 0.0, 0.0)
    for s in (-1, 1):
        root, keel = (1.04, 0.05 * s, 0.075), (1.0, 0.006 * s, -0.27)
        tip, corner = (0.78, 0.74 * s, 0.20), (1.1, 0.42 * s, 0.17)
        wing = lambda u, v: tuple(n + (r - n) * u + (e - n) * v for n, r, e in zip(nose, root, tip))
        over = lambda x, y, z: (0.5 + x / 2.3, 0.50 + y / 1.55)  # The print runs over both wings.
        out.append(piece([nose, root, corner, tip], 0, over))
        out.append(piece([nose, wing(0.60, 0), wing(0.30, 0.53), wing(0, 0.985)], 0.012, lambda x, y, z: (0.035 + 0.02 * abs(y), 0.5 + 0.3 * x)))  # The first folds show the empty margin.
        out.append(piece([nose, root, keel, (-1.06, 0.003 * s, -0.035)], 0, lambda x, y, z: (0.5 + x / 2.3, 0.30 + z)))
    return out


# ---- the hallway beyond ------------------------------------------------------------------------------------------------

def wall(width):
    """The wall behind the bench. The case is the same one that stands right behind the path, so nothing of it is seen twice; beside it there is only plaster with the light of the windows on it."""
    high = 14.0
    case(high), trophies(), plaster(LEFT - 3, CASE[0], high), plaster(CASE[1], LEFT + width + 3, high)
    for i in range(5):  # The bench goes on below it.
        stave(LEFT - 3, LEFT + width + 3, WALL - 1.92 * (i + 1), WALL - 1.92 * i - 0.01, FLOOR - 0.4, FLOOR - DROP, polished(300 + i, "#a67a51", 1 / 34.0, 0.8, 0.96), 0.012, 2, "Bench")
    at([o for o in bpy.context.scene.objects if o.type == "MESH"], -LEFT, -WALL, -FLOOR)
    rooms.dapple(width, 6, 9.0, 0.8)


# ---- all of it ---------------------------------------------------------------------------------------------------------

def _hall_floor():
    """The linoleum of zone 4 goes on in front of the bench, where one looks down on it from the steps."""
    import hall_fountain
    return hall_fountain.floor(LEFT, 149.5, -5.5, 0.5, 5)


def parts(lv):
    wall_, top = lv.WALL, FLOOR - DROP
    x0, x1, y0, y1 = BOARD
    for name, a, b in (("TrophyBenchA", LEFT, 149.0), ("TrophyBenchB", 149.0, 163.0), ("TrophyBenchC", 163.0, 172.0), ("TrophyBenchD", 172.0, RIGHT)):
        def shape(a=a, b=b):
            out = [lv.slab(a, b, FRONT, wall_, FLOOR - 0.335, top), lv.slab(a, b, FRONT - 1.1, 2.0, FLOOR - 0.95, FLOOR - 0.335), lv.slab(max(a, LEFT + 0.16), b, FRONT - 0.9, wall_, -0.05, FLOOR - 0.95)]
            return out + ([lv.slab(x0, x1, y0, y1, FLOOR - 0.33, FLOOR + 0.012)] if a < x0 < b else [])
        lv.part(name, a, b, lambda: bench(), share="trophybench", shape=shape, sides=a == LEFT)
    lv.part("TrophyFloor", LEFT, 149.5, _hall_floor, shape=lambda: [lv.slab(LEFT, 149.5, lv.APRON, 0.0, -0.05, 0.0)], sides=False)
    lv.part("TrophyCase", CASE[0], 2 * MIDDLE - CASE[0], case_wall, "set", CASE[2], origin=(MIDDLE, CASE[2], top), shape=lambda: case_shape(lv), sides=False, ppu=185, samples=96)
    lv.part("TrophyWall", LEFT, CASE[0], lambda: plaster(LEFT, CASE[0]), "set", WALL, origin=(LEFT, WALL, top), wide=True, ppu=112, shape=lambda: [lv.slab(LEFT, CASE[0], WALL, WALL + 0.1, top, TOP)], sides=False)
    lv.part("Stand", MIDDLE - 2.4, MIDDLE + 2.4, lambda: at(cushion(), MIDDLE, 7.7, FLOOR), "set", 7.7, origin=(MIDDLE, 7.7, FLOOR), ppu=180)
    for name, make, x, y, z, turn, half in (("TrophyLeft", second_prize, 142.35, 7.48, top, 0, 3.0), ("TrophyRight", lambda: team("trophy_photo2", frame="#5d3a20"), 169.4, 7.7, top, -6, 2.7), ("TrophyBitsLeft", bits_left, 152.3, 7.4, top, 0, 1.4), ("TrophyWhistle", whistle, 159.3, 7.72, top, -12, 2.6)):
        lv.part(name, x - half, x + half, lambda m=make, x=x, y=y, z=z, t=turn: at(m(), x, y, z, t), "set", y, origin=(x, y, z))
    lv.part("HallPass", -2, 2, lambda: at(hall_pass(), 0, 7.7, 1.0), "loose", origin=(0, 7.7, 1.0), alone=True, ppu=220)
    lv.part("DetentionSlip", -2, 2, lambda: at(detention_slip(), 0, 1.7, 0.8), "loose", origin=(0, 1.7, 0.8), alone=True, ppu=200)


BLOCKS = {"Yearbooks": lambda b: (lambda s=1 if b["x0"] < MIDDLE else -1: yearbooks(s), 0.0)}
