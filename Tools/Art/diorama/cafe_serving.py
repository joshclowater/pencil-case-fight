"""Zone 3 of the cafeteria: the serving line. A steel counter with its tray rails, hot food under a sheet of glass, and the slide for dirty trays.

Runs inside Blender, on top of real.py. One unit is five centimetres, and everything is as big as in a real school kitchen: a steel
pan is almost two heroes wide, a dinner plate as wide as two and a half of them are tall, and a heat lamp hangs half out of the picture.
Every function returns objects standing on Z = 0. What belongs to a wall has the wall at Y = 0 and comes forward to -Y.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

import backdrops_room as rooms
import kit
import real
import things_art as art
import things_boss as boss
from cafe_shared import STEEL, WALL as TILES
from hall_fountain import _bead, _louvre, _xyz, brushed, coin, curve, dark, drop, pipe, screw, smear, smudge, solidly
from kit import Mat, lathe, mesh, srgb, text
from real import at, cached, cm, ink, plastic, shade, size, soft_box, steel
from things_boss import _grey, _math, _mix
from things_sill import bits, span, tint, tinted, tubes

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/cafe"
MINE = {  # In centimetres, what real.SIZES does not have: across, or width, depth and height.
    "stock pot": (26.4, 28), "side bowl": (15, 5.5), "tongs": (24, 3.4, 2.6), "dish card": (10.5, 14.8), "tray rail": (2.2,), "pan label": (8.4, 2.5), "wall tile": (10,), "turner": (8, 33),
    "skimmer": (11, 33), "whisk": (6.5, 28), "skillet": (24, 43), "pea": (0.85,), "corn kernel": (1.0, 0.85, 0.5), "carrot slice": (2.5, 0.5), "macaroni": (2.4, 0.65), "vent": (11,), "lunch ticket": (9.5, 5.5),
}
my = lambda name: tuple(cm(x) for x in MINE[name])
LEFT, SLIDE, RIGHT, TOP, LOW = 68.2, 102.0, 110.0, 3.4, 0.8  # Where the counter begins, where the slide does, where that ends, and how high they are.
EDGE, NOSE = -0.45, 0.22  # The front of the counter, and how round it is. Right in front of it are the rails.
VENTS = ((79.0, 2.2), (85.0, 1.7), (94.0, 2.4))
DISHES = ("macaroni", "peas", "carrots", "mash", "meatballs", "corn")
PITCH, PANE = 3.62, 2.70  # From one pan to the next, and how deep the glass is. Behind it the pans are open for the cook.
TILT = math.degrees(math.atan2(TOP - LOW, RIGHT - SLIDE))


# ---- materials ---------------------------------------------------------------------------------------------------------

def _spot(m, where, radius, soft):
    """1 near this place of the level, 0 away from it."""
    x, y, _ = where
    d = lambda q, c: _math(m, "POWER", _math(m, "SUBTRACT", q, c), 2)
    return lambda cx, cy: span(m, _math(m, "SQRT", _math(m, "ADD", d(x, cx), d(y, cy)), 0), radius + soft, radius)


@cached
def clean_steel(color="#bcbcb9", along="X", rough=0.26):
    """Like the brushed steel of the shared file, but wiped every day: finer hair, and hardly any clouds in its shine."""
    m = Mat("CleanSteel" + color + along, color, "Metal", rough)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    s = {"X": (0.16, 34, 34), "Z": (34, 34, 0.16), "Y": (34, 0.16, 34)}[along]
    hair, thread = m.noise(s, 2.0, 4, 0.7), m.noise(tuple(q * (2.2 if q > 1 else 0.6) for q in s), 3.0, 3, 0.7)
    tone = m.ramp(hair, [(0.25, shade(color, -0.13)), (0.5, color), (0.8, shade(color, 0.16))])
    m.paint(_mix(m, span(m, thread, 0.60, 0.72, 0.0, 0.30), tone, shade(color, 0.5)))
    m.link(k("ADD", k("MULTIPLY", hair, 0.14), span(m, m.noise((0.5, 1, 1), 0.7, 3, 0.5), 0.3, 0.7, rough - 0.09, rough - 0.04), True), m.b.inputs["Roughness"])
    m.b.inputs["Anisotropic"].default_value = 0.4
    return m.bump(hair, 0.05, 0.004)


@cached
def worktop(color="#bcbdbb", rough=0.25):
    """The top of the counter: brushed along, with the scratches of a thousand pans, rings where wet things stood, smears of a cloth, and breath of steam around the vents."""
    m = clean_steel(color, "X", rough)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    place = m.node("ShaderNodeNewGeometry").outputs["Position"]
    x, y, z = _xyz(m, place)
    paint, r = m.color.links[0].from_socket, m.b.inputs["Roughness"].links[0].from_socket

    def wear(wide, shift, turn):
        p, t, c = m.node("ShaderNodeMapping"), m.node("ShaderNodeTexImage", interpolation="Cubic"), m.node("ShaderNodeSeparateColor")
        p.inputs["Scale"].default_value, p.inputs["Location"].default_value, p.inputs["Rotation"].default_value = (1 / wide,) * 3, (shift, shift * 0.7, 0), (0, 0, turn)
        t.image = boss._wear().m
        m.link(place, p.inputs["Vector"]); m.link(p.outputs[0], t.inputs[0]); m.link(t.outputs[0], c.inputs[0])
        return c.outputs
    broad, fine = wear(13.0, 0.31, 0.2), wear(5.5, 0.77, 1.1)
    scratch = k("ADD", k("MULTIPLY", broad[0], 0.8), k("MULTIPLY", fine[0], 0.45), True)
    paint = _mix(m, k("MULTIPLY", scratch, 0.55), paint, shade(color, 0.55))
    paint = _mix(m, k("MULTIPLY", broad[1], 0.6), paint, shade(color, -0.55))
    # Where the cloth went in big arcs, and where nobody wiped.
    wipe = m.noise((0.35, 1.3, 1), 0.9, 5, 0.62, 1.4)
    paint = _mix(m, span(m, wipe, 0.50, 0.75, 0.0, 0.16), paint, shade(color, 0.35))
    r = k("ADD", r, span(m, wipe, 0.32, 0.72, -0.03, 0.07))
    r = k("ADD", r, k("MULTIPLY", scratch, 0.16))
    # Rings of wet cups and bowls, dried to lime.
    for cx, cy, size_, much in ((71.9, 4.3, 0.78, 0.5), (82.3, 0.75, 0.70, 0.45), (90.6, 1.0, 0.74, 0.5), (91.25, 1.75, 0.74, 0.35), (100.3, 3.3, 1.4, 0.35), (76.5, 0.6, 0.72, 0.3)):
        far = k("SQRT", k("ADD", k("POWER", k("SUBTRACT", x, cx), 2), k("POWER", k("SUBTRACT", y, cy), 2)))
        ring = k("MULTIPLY", span(m, k("ABSOLUTE", k("SUBTRACT", far, size_)), 0.045, 0.0), span(m, m.noise((1, 1, 1), 1.7, 4, 0.6), 0.38, 0.58, 0.0, much))
        paint = _mix(m, ring, paint, "#efece3")
        r = k("ADD", r, k("MULTIPLY", ring, 0.3))
    fog = None
    for cx, cy in VENTS:
        one = _spot(m, (x, y, z), 1.1, 1.3)(cx, cy)
        fog = one if fog is None else k("MAXIMUM", fog, one)
    fog = k("MULTIPLY", fog, span(m, m.noise((1, 1, 1), 2.2, 5, 0.6), 0.3, 0.6, 0.35, 1.0))
    paint = _mix(m, k("MULTIPLY", fog, 0.28), paint, "#f3efe6")
    r = k("ADD", r, k("MULTIPLY", fog, 0.22), True)
    m.paint(paint)
    m.link(r, m.b.inputs["Roughness"])
    return m.bump(m.noise((0.5, 1, 1), 0.55, 2, 0.4), 0.10, 0.05)  # No sheet is perfectly flat, so what it mirrors swims a little.


@cached
def front_steel():
    return clean_steel("#b4b2ac", "X", 0.33)


@cached
def slide_steel():
    """Polished bright by all the trays that went down it: long fine scratches, all one way."""
    m = clean_steel("#d2d6d9", "X", 0.22)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    streak = m.noise((0.10, 7, 1), 2.4, 6, 0.75)
    worn = span(m, streak, 0.56, 0.66)
    m.paint(_mix(m, k("MULTIPLY", worn, 0.45), m.color.links[0].from_socket, "#ece7dc"))
    m.link(k("ADD", m.b.inputs["Roughness"].links[0].from_socket, k("MULTIPLY", worn, 0.14)), m.b.inputs["Roughness"])
    return m


@cached
def chrome(color="#cfcac0", rough=0.13):
    """Drawn tube and polished rims, with the window in their shine."""
    m = Mat("ServingChrome%s%.2f" % (color, rough), color, "Metal", rough)
    m.link(span(m, m.noise((1, 1, 1), 1.6, 4, 0.6), 0.3, 0.72, rough * 0.8, rough * 1.5), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 12, 3), 0.02, 0.005)
    return art.gleam(m, 0.9, wide=0.30, high=0.5, soft=0.10, color="#ffe9c6")


@cached
def pan_steel():
    """Pressed steel, a bit dull and a bit stained on its inner walls."""
    m = Mat("PanSteel", "#c3beb3", "Metal", 0.24)
    m.link(span(m, m.noise((1, 1, 1), 2.0, 5, 0.65), 0.3, 0.7, 0.16, 0.36), m.b.inputs["Roughness"])
    m.paint(m.ramp(m.noise((1, 1, 1), 1.6, 5), [(0.3, "#aaa498"), (0.55, "#c6c1b6"), (0.8, "#d3cec3")]))
    return m.bump(m.noise((1, 1, 1), 16, 3), 0.03, 0.005)


@cached
def sheet_glass(middle=87.0):
    """The sheet that one walks on: clear, a little green, with the lamps and the windows lying on it and the marks of a cloth and of fingers.

    Glass that bends the light would only bring grain, for the photograph looks straight through it.
    """
    m = Mat("SheetGlass", "#ffffff", "Gloss", 0.03)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    clear, shine, film, mix, both, add, glow = (m.node("ShaderNode" + n) for n in ("BsdfTransparent", "BsdfGlossy", "BsdfDiffuse", "MixShader", "MixShader", "AddShader", "Emission"))
    clear.inputs[0].default_value = (0.90, 0.97, 0.93, 1)
    shine.inputs["Roughness"].default_value = 0.05
    film.inputs[0].default_value = (*srgb("#e9efe9"), 1)
    f, path = m.node("ShaderNodeFresnel"), m.node("ShaderNodeLightPath")
    f.inputs[0].default_value = 1.50
    eye = k("SUBTRACT", 1.0, path.outputs["Is Shadow Ray"])
    m.link(k("MULTIPLY", k("MULTIPLY", f.outputs[0], 1.9, True), eye), mix.inputs[0])
    m.link(clear.outputs[0], mix.inputs[1]); m.link(shine.outputs[0], mix.inputs[2])
    x, y, _ = _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Position"])
    # Smears: thin arcs of a cloth that dried, more of them towards the front, where the hands are.
    wipe = m.noise((0.5, 2.6, 1), 1.5, 7, 0.72, 2.2)
    haze = k("ADD", span(m, wipe, 0.50, 0.72, 0.015, 0.17), k("MULTIPLY", span(m, y, 4.5, 3.95), span(m, m.noise((1, 1, 1), 5, 5, 0.7), 0.50, 0.66, 0, 0.22)))
    m.link(k("MULTIPLY", haze, eye), both.inputs[0])
    m.link(mix.outputs[0], both.inputs[1]); m.link(film.outputs[0], both.inputs[2])
    # A window with bars lies on it in slanted pieces, and each heat lamp as a soft round glow.
    u = k("SUBTRACT", x, k("MULTIPLY", y, 0.55))
    total = None
    for a, b, much in ((75.4, 76.5, 0.7), (76.75, 77.6, 0.5), (82.6, 84.3, 1.0), (84.55, 85.1, 0.7), (90.0, 90.9, 0.55), (91.1, 92.9, 0.95)):
        one = k("MULTIPLY", k("MULTIPLY", span(m, u, a - 0.05, a + 0.05), span(m, u, b + 0.05, b - 0.05)), much)
        total = one if total is None else k("ADD", total, one)
    total = k("MULTIPLY", total, k("MULTIPLY", span(m, k("ABSOLUTE", k("SUBTRACT", y, 5.28)), 0.05, 0.10), k("ADD", 0.45, k("MULTIPLY", m.noise((1, 1, 1), 0.7, 3), 0.9))))
    lamps = None
    for cx in LAMPS:
        far = k("SQRT", k("ADD", k("POWER", k("SUBTRACT", x, cx), 2), k("POWER", k("MULTIPLY", k("SUBTRACT", y, 5.55), 1.9), 2)))
        one = k("ADD", k("MULTIPLY", span(m, far, 0.46, 0.18), 0.75), k("MULTIPLY", span(m, far, 1.9, 0.2), 0.30))
        lamps = one if lamps is None else k("ADD", lamps, one)
    warm = _mix(m, k("DIVIDE", lamps, k("ADD", k("ADD", lamps, total), 0.001)), "#f6fbff", "#ffcf80")
    m.link(warm, glow.inputs[0])
    m.link(k("MULTIPLY", k("ADD", k("MULTIPLY", total, 0.13), k("MULTIPLY", lamps, 0.42)), path.outputs["Is Camera Ray"]), glow.inputs[1])
    m.link(both.outputs[0], add.inputs[0]); m.link(glow.outputs[0], add.inputs[1])
    m.link(add.outputs[0], next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    return m


@cached
def glass_edge():
    """Sawn and polished glass is green where one looks into its edge, and bright along its rims."""
    m = Mat("ServingGlassEdge", "#6fae97", "Gloss", 0.08)
    z = _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Position"])[2]
    body = m.ramp(m.noise((0.35, 1, 1), 2.5, 4, 0.6), [(0.3, "#3f8a72"), (0.55, "#6fbfa3"), (0.8, "#b4e6d2")])
    m.paint(_mix(m, span(m, z, 4.655, 4.69), body, "#e4fbf1"))
    m.link(m.color.links[0].from_socket, m.b.inputs["Emission Color"])
    m.b.inputs["Emission Strength"].default_value = 0.16
    return m


@cached
def tile(color=TILES["tile"]):
    """Glazed tiles. Each has its own tone, which comes with the mesh."""
    m = Mat("ServingTile" + color, color, "Gloss", 0.14)
    m.paint(_mix(m, 1.0, tinted(m), _grey(m, span(m, m.noise((1, 1, 1), 1.3, 5), 0.3, 0.7, 0.94, 1.0)), "MULTIPLY"))
    m.link(span(m, m.noise((1, 1, 1), 1.5, 5, 0.65), 0.35, 0.7, 0.08, 0.26), m.b.inputs["Roughness"])
    return m.bump(m.noise((1, 1, 1), 1.1, 2, 0.4), 0.25, 0.06)


@cached
def grout():
    m = Mat("Grout", TILES["grout"], "Matte", 0.95)
    m.paint(m.ramp(m.noise((1, 1, 1), 1.8, 6, 0.7), [(0.3, "#a8966f"), (0.5, "#c6b795"), (0.8, "#d8ccaf")]))
    return m.bump(m.noise((1, 1, 1), 24, 4, 0.7), 0.25, 0.01)


@cached
def porcelain(color="#f3eee2"):
    m = Mat("Porcelain" + color, color, "Gloss", 0.10).mottle(0.012, 1.5)
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = 0.4, 0.04
    return art.gleam(m, 0.7, wide=0.26, high=0.40)


@cached
def picture(name, rough=0.55):
    """Paper or plastic with one of the drawings on it."""
    m = Mat("ServingPicture" + name, "#ffffff", "Satin", rough)
    t = m.node("ShaderNodeTexImage", extension="EXTEND", interpolation="Cubic")
    t.image = bpy.data.images.load(str(DRAWINGS / ("serving_%s.jpg" % name)), check_existing=True)
    m.link(m.node("ShaderNodeUVMap", uv_map="Print").outputs[0], t.inputs[0])
    m.paint(t.outputs[0])
    return m.bump(m.noise((1, 1, 1), 50, 3), 0.04, 0.003)


@cached
def food(name, color, rough=0.35, gloss=0.5, soft=0.15, way=(0.06, 0.04, 0.02)):
    """Wet food that lets a little light in. Its colours come with the mesh."""
    m = Mat("Food" + name, color, "Gloss", rough)
    m.paint(tinted(m))
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = soft, way
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = gloss, 0.10
    return m.bump(m.noise((1, 1, 1), 16, 4, 0.6), 0.10, 0.01)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def _uv(o, place):
    """Gives a mesh the coordinates of its print. place: from a point to its spot on the picture."""
    layer = o.data.uv_layers.new(name="Print")
    for l in o.data.loops:
        layer.data[l.index].uv = place(o.data.vertices[l.vertex_index].co)
    return o


def sign(w, h, name, part=(0, 0, 1, 1), thick=0.02, bend=0.0, rough=0.45, n=10):
    """A printed card that stands with its middle on the origin and looks at the player. part: which piece of the picture it shows."""
    v = [((i / n - 0.5) * w, -bend * math.sin(i / n * math.pi), (j - 0.5) * h) for j in (0, 1) for i in range(n + 1)]
    o = mesh("Sign", v, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], picture(name, rough), smooth=False)
    _uv(o, lambda p: (part[0] + (p.x / w + 0.5) * (part[2] - part[0]), part[1] + (p.z / h + 0.5) * (part[3] - part[1])))
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = thick, 1 if o.data.polygons[0].normal.y > 0 else -1
    return [o]


def strip(profile, x0, x1, mat, name="Strip", n=1):
    """A bent sheet that runs along X. profile: [(y, z), ...]"""
    xs = np.linspace(x0, x1, n + 1)
    k = len(profile)
    return mesh(name, [(x, y, z) for x in xs for y, z in profile], [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(n) for j in range(k - 1)], mat)


def many(name, shape, places, mat):
    """One small thing many times, all in one mesh. shape: points and faces. places: (matrix, colour, or a colour for each point)"""
    v, f = np.array(shape[0], float), np.array([len(q) for q in shape[1]])
    points, faces, colors = [], [], []
    for i, (m, c) in enumerate(places):
        a = np.array(m)
        points.append(v @ a[:3, :3].T + a[:3, 3])
        faces += [tuple(q + i * len(v) for q in p) for p in shape[1]]
        colors += list(c) if len(c) == len(v) and len(v) != 3 else [c] * len(v)
    return tint(mesh(name, np.vstack(points).tolist(), faces, mat), colors)


def dome(r, sides=10, rings=3, squeeze=1.0, form=lambda a: 1.0, deep=1.9):
    """The upper part of a little ball. What lies below is never seen."""
    v, f = [(0, 0, r * squeeze)], []
    for j in range(1, rings + 1):
        b = j / rings * deep
        v += [(r * math.sin(b) * math.cos(a) * form(a), r * math.sin(b) * math.sin(a) * form(a), r * squeeze * math.cos(b)) for a in np.linspace(0, TAU, sides, endpoint=False)]
    f += [(0, 1 + i, 1 + (i + 1) % sides) for i in range(sides)]
    f += [(1 + j * sides + i, 1 + (j + 1) * sides + i, 1 + (j + 1) * sides + (i + 1) % sides, 1 + j * sides + (i + 1) % sides) for j in range(rings - 1) for i in range(sides)]
    return v, f


def heap(w, d, height, mat, color, step=0.06, name="Heap"):
    """The surface of something soft: height(x, y) over w x d, from Y = 0 on. color(x, y, z): a linear colour."""
    nx, ny = int(w / step) + 1, int(d / step) + 1
    xs, ys = np.linspace(-w / 2, w / 2, nx), np.linspace(0, d, ny)
    v = [(x, y, height(x, y)) for y in ys for x in xs]
    o = mesh(name, v, [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)], mat)
    return tint(o, [color(*p) for p in v])


def toned(o, color):
    """The whole thing in one colour, for materials that ask the mesh."""
    return tint(o, [srgb(color)] * len(o.data.vertices))


def wobble(x, y, k, seed=0.0):
    return noise.noise(Vector((x * k, y * k, seed)))


def blend(a, b, t):
    a, b = srgb(a) if isinstance(a, str) else a, srgb(b) if isinstance(b, str) else b
    return tuple(p + (q - p) * min(max(t, 0), 1) for p, q in zip(a, b))


def tiles(places, mat, gap=0.05, out=0.05, vary=0.05, seed=2):
    """Glazed tiles with soft edges on a wall at Y = 0. places: (x0, z0, x1, z1) with half a joint on every side."""
    rng, v, f, c = random.Random(seed), [], [], []
    for x0, z0, x1, z1 in places:
        n, tone = len(v), rng.gauss(0, vary)
        base = blend(shade(TILES["tile"], -0.10), shade(TILES["tile"], 0.25), 0.45 + tone * 4)
        lean = [rng.uniform(-0.006, 0.006) for _ in range(4)]  # Set by hand, so no two mirror the light the same way.
        for inset, y in ((gap / 2, 0.0), (gap / 2, -out * 0.55), (gap / 2 + 0.018, -out * 0.88), (gap / 2 + 0.05, -out), (0.35 * min(x1 - x0, z1 - z0), -out - 0.004)):
            for (x, z), q in zip(((x0 + inset, z0 + inset), (x1 - inset, z0 + inset), (x1 - inset, z1 - inset), (x0 + inset, z1 - inset)), lean):
                v.append((x, y + (q if y < -0.01 else 0), z))
        for j in range(4):
            f += [(n + j * 4 + i, n + j * 4 + (i + 1) % 4, n + j * 4 + 4 + (i + 1) % 4, n + j * 4 + 4 + i) for i in range(4)]
        f.append(tuple(range(n + 16, n + 20)))
        c += [base] * 20
    return tint(mesh("Tiles", v, f, mat), c)


def around(r, w, high, z, name, n=30, seed=3):
    """A strip of masking tape, torn off, around something round that stands on the origin."""
    rng, v = random.Random(seed), []
    for j in (0, 1):
        for i in range(n + 1):
            a = (i / n - 0.5) * w / r + (rng.uniform(-0.012, 0.012) if i in (0, n) else 0)
            v.append((math.sin(a) * r, -math.cos(a) * r, z + j * high + 0.04 * i / n))
    o = mesh("Tape", v, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], picture(name, 0.75))
    layer = o.data.uv_layers.new(name="Print")
    for l in o.data.loops:
        layer.data[l.index].uv = ((l.vertex_index % (n + 1)) / n, l.vertex_index // (n + 1))
    return o


def turned(objects, matrix):
    for o in objects:
        o.matrix_world = matrix @ o.matrix_world
    return objects


# ---- the counter -------------------------------------------------------------------------------------------------------

def vent():
    """A round steam vent of 11 cm, set flush into the steel: a ring with three screws, a slotted plate, and below it a warm dark well. Its rim is on Z = 0."""
    r, inner = my("vent")[0] / 2, my("vent")[0] / 2 - 0.15
    out = [lathe([(inner - 0.03, -0.07), (inner - 0.01, -0.012), (inner + 0.02, 0.004), (r - 0.03, 0.006), (r, -0.004), (r + 0.012, -0.02)], chrome("#c9c4ba", 0.16), sides=96, name="VentRing")]
    well = Mat("Well", "#3a2a20", "Metal", 0.45)
    z = _xyz(well, well.node("ShaderNodeTexCoord").outputs["Object"])[2]
    well.b.inputs["Emission Color"].default_value = (*srgb("#ff9a4a"), 1)
    well.link(span(well, z, -0.25, -1.5, 0.0, 0.22), well.b.inputs["Emission Strength"])
    out.append(lathe([(inner + 0.0, -0.05), (inner - 0.02, -0.4), (inner - 0.05, -1.7), (0, -1.75)], well, sides=48, name="Well"))
    ring = lambda q, n: [(math.cos(a) * q, math.sin(a) * q) for a in np.linspace(0, TAU, n, endpoint=False)]
    holes, high = [], 0.10
    for j in range(-3, 4):  # Seven rows of slots, a bar in the middle and one on each side.
        y = j * 0.245
        half = math.sqrt((inner - 0.14) ** 2 - (abs(y) + high / 2) ** 2)
        cuts = [(-half, -0.05), (0.05, half)] if j % 2 else [(-half, -half * 0.36), (-half * 0.36 + 0.1, half * 0.36 - 0.1), (half * 0.36, half)]
        for a, b in cuts:
            if b - a > 0.16:
                holes.append([((a + b) / 2 + p, y + q) for p, q in art.rounded(b - a, high, high / 2 * 0.99, 4)])
    out.append(art.sheet(ring(inner - 0.035, 72), holes, -0.004, brushed("#c2bdb2", "X", 0.26), 0.07, "VentPlate"))
    for a in (0.5, 0.5 + TAU / 3, 0.5 + 2 * TAU / 3):
        out += at(screw(0.045, chrome()), math.cos(a) * (r - 0.075), math.sin(a) * (r - 0.075), 0.0, turn=math.degrees(a) * 3)
    return out


def sheet_top(x0, x1, y0, y1, holes=()):
    """A piece of the counter top, with round holes for the vents."""
    edge = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    r = my("vent")[0] / 2 + 0.008
    return art.sheet(edge, [[(x + math.cos(a) * r, y + math.sin(a) * r) for a in np.linspace(0, TAU, 72, endpoint=False)] for x, y in holes], 0.0, worktop(), 0.0, "Top")


def nose(y=EDGE, r=NOSE, high=0.95):
    """Where the steel is rolled over the front edge and bent back under it."""
    return [(y + r, 0.0)] + [(y + r - math.sin(a) * r, -r + math.cos(a) * r) for a in np.linspace(0.15, math.pi / 2, 8)] + [(y, -high + 0.07), (y + 0.02, -high + 0.02), (y + 0.07, -high), (y + 0.16, -high)]


def seam(x, y0, y1, seed=1):
    """A weld that was ground flat again: a fine line, and a band of cross scratches."""
    rng = random.Random(seed)
    shine, line = brushed("#cdc8be", "Y", 0.30), dark("#6a645a")
    pts = [(x + rng.uniform(-0.004, 0.004), y) for y in np.arange(y0, y1, 0.25)]
    band = mesh("Seam", [(px + s, y, 0.0016) for px, y in pts for s in (-0.075 - rng.uniform(0, 0.02), 0.075 + rng.uniform(0, 0.02))], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], shine, smooth=False)
    hair = mesh("Weld", [(px + s, y, 0.0028) for px, y in pts for s in (-0.007, 0.007)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], line, smooth=False)
    return [band, hair]


RAILS, RAIL_Z = (EDGE - 0.43, EDGE - 1.33, EDGE - 2.23), -0.28  # Where the middle of each tube is.


def rails(x0, x1, sides=20):
    """Three steel tubes of 2.2 cm on brackets, where children push their trays along. The outer two are one bent tube."""
    r, tube, out, lines = my("tray rail")[0] / 2, chrome("#c8c3b9", 0.17), [], RAILS
    z, n = RAIL_Z, int((x1 - x0) / 1.5)
    bend = (lines[0] - lines[2]) / 2
    path = []
    left, right = x0 + bend, x1 - bend
    path += [(x, lines[0]) for x in np.linspace(left, right, n)]
    path += [(right + math.sin(a) * bend, lines[1] + math.cos(a) * bend) for a in np.linspace(0.12, math.pi - 0.12, 18)]
    path += [(x, lines[2]) for x in np.linspace(right, left, n)]
    path += [(left - math.sin(a) * bend, lines[1] - math.cos(a) * bend) for a in np.linspace(0.12, math.pi - 0.12, 18)]
    out.append(tubes([[(x, y, z) for x, y in path]], r, tube, sides, True, "Rail"))
    out.append(tubes([[(x, lines[1], z) for x in np.linspace(x0 + 0.06, x1 - 0.06, n)]], r, tube, sides, name="Rail"))
    flat = brushed("#b3aea3", "Y", 0.32)
    for x in np.arange(x0 + 5.0, x1 - 2.5, 11.0):
        out.append(soft_box(x - 0.30, x + 0.30, lines[2] - 0.12, EDGE + 0.12, z - r - 0.13, z - r - 0.01, flat, 0.02, 2, "Bracket"))
        out.append(mesh("Gusset", [(x + s, y, q) for s in (-0.03, 0.03) for y, q in ((EDGE + 0.10, z - r - 0.1), (lines[2] + 0.1, z - r - 0.1), (EDGE + 0.10, z - r - 1.7))], [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (0, 2, 5, 3)], flat, 0.008, 2, False))
        for y in lines if sides > 10 else ():
            out.append(soft_box(x - 0.16, x + 0.16, y - 0.13, y + 0.13, z - r - 0.02, z - r + 0.05, flat, 0.03, 2, "Weld"))
    return out


def panels(x0, x1, top=-0.95, low=-6.0, wide=6.0):
    """The front below the edge: sheets of steel 30 cm wide, with a dark joint between them and a screw in each corner."""
    out, y = [], EDGE + 0.16
    n = max(1, round((x1 - x0) / wide))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        out.append(soft_box(a + 0.02, b - 0.02, y, y + 0.2, low, top - 0.02, front_steel(), 0.03, 3, "Panel"))
        for x in (a + 0.28, b - 0.28):
            out += at(screw(0.06), x, y, top - 0.3, tilt=90)
    return out + [kit.box(x0, x1, y + 0.05, y + 0.1, low, top + 0.3, dark("#2a2621"), 0, name="Joint")]


def litter(places, seed=1):
    """What fell off the spoons: a few peas, kernels of corn, crumbs. Squashed a little, because on the photograph of the ground nothing can stand up."""
    rng, out = random.Random(seed), []
    kinds = {"pea": [], "corn": [], "crumb": []}
    for kind, x, y in places:
        turn = Matrix.Rotation(rng.uniform(0, 6), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.3, 0.3), 4, "X")
        kinds[kind].append((Matrix.Translation((x, y, {"pea": 0.022, "corn": 0.022, "crumb": 0.008}[kind])) @ turn @ Matrix.Diagonal((1.10, 1.10, {"pea": 0.30}.get(kind, 0.5), 1)), x, y))
    if kinds["pea"]:
        out.append(many("Peas", dome(my("pea")[0] / 2, 18, 7, 0.95, deep=2.6), [(m, blend("#5f8f2c", "#86ad45", rng.random())) for m, _, _ in kinds["pea"]], food("Peas", "#6f9c38", 0.3, 0.5)))
    if kinds["corn"]:
        out.append(many("Corn", kernel(14, 5), [(m, blend("#e9ae2c", "#f5cb55", rng.random())) for m, _, _ in kinds["corn"]], food("Corn", "#f0bd3c", 0.28, 0.5)))
    if kinds["crumb"]:
        out.append(bits([(tuple(m.translation), rng.choice((0.015, 0.022, 0.032))) for m, _, _ in kinds["crumb"]], Mat("ServingCrumb", "#c08d4f", "Matte", 0.9).mottle(0.25, 20), "Crumbs", seed))
    return out


def wet(places, seed=1):
    """Drops of water on the steel, all in one mesh."""
    rng = random.Random(seed)
    v, f = [], []
    for x, y, r in places:
        flat, n = rng.uniform(0.20, 0.32), len(v)
        form = [1 + 0.10 * math.sin(2 * a + x * 9) + 0.06 * math.sin(3 * a + y * 7) for a in np.linspace(0, TAU, 16, endpoint=False)]
        for j, b in enumerate((0.0, 0.35, 0.7, 1.05, 1.35)):
            q = math.cos(b)
            v += [(x + math.cos(a) * r * q * k, y + math.sin(a) * r * q * k, 0.001 + math.sin(b) * r * flat) for a, k in zip(np.linspace(0, TAU, 16, endpoint=False), form)]
        f += [(n + j * 16 + i, n + j * 16 + (i + 1) % 16, n + j * 16 + 16 + (i + 1) % 16, n + j * 16 + 16 + i) for j in range(4) for i in range(16)] + [tuple(range(n + 64, n + 80))]
    return [mesh("Drops", v, f, _bead())]


def ticket(seed):
    """A lunch ticket of 9.5 x 5.5 cm that was folded once."""
    w, d = my("lunch ticket")
    n = 16
    lift = lambda a, b: 0.012 + 0.05 * abs(a - 0.5) ** 1.5 + 0.02 * max(0, wobble(a * 2, b * 2, 1.5, seed)) + (0.05 * (a + b - 1.6) if a + b > 1.6 else 0)
    o = mesh("Ticket", [((i / n - 0.5) * w, (j / 8 - 0.5) * d, lift(i / n, j / 8)) for j in range(9) for i in range(n + 1)], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(8) for i in range(n)], picture("ticket" if seed == 1 else "ticket2", 0.7))
    return [_uv(o, lambda p: (p.x / w + 0.5, p.y / d + 0.5))]


def dew(x, y, count, seed):
    """Condensation around a vent: many tiny drops, fewer and bigger ones farther out."""
    rng, out = random.Random(seed), []
    for _ in range(count):
        a, far = rng.uniform(0, TAU), 1.14 + abs(rng.gauss(0, 0.42))
        out.append((x + math.cos(a) * far, y + math.sin(a) * far * 0.95, rng.choice((0.010, 0.013, 0.018, 0.026, 0.040 if far > 1.35 else 0.02))))
    return out


def counter():
    """34 units of counter, 1.7 metres of it: the steel that heroes walk on, from X 68.2 to the slide. Its top is Z = 0."""
    cuts = [LEFT, 81.9, 91.9, SLIDE]
    out, rng = [], random.Random(8)
    for a, b in zip(cuts, cuts[1:]):
        out.append(sheet_top(a, b, EDGE + NOSE, 9.4, [q for q in VENTS if a < q[0] < b]))
        out.append(strip(nose(), a, b, worktop(), "Nose", 12))
    for i, x in enumerate(cuts[1:-1]):
        out += seam(x, EDGE + NOSE, 9.4, i)
    for x, y in VENTS:
        out += at(vent(), x, y, 0)
    out += panels(LEFT + 0.06, SLIDE)
    drops = [q for i, (x, y) in enumerate(VENTS) for q in dew(x, y, 150, i)]
    for cx, cy, n, wide in ((72.6, 2.4, 16, 0.9), (82.9, 2.9, 12, 0.7), (88.3, 1.1, 18, 1.0), (97.6, 1.6, 14, 0.9), (99.6, 5.0, 14, 0.8), (70.4, 5.3, 8, 0.5), (90.3, 3.2, 7, 0.5)):
        drops += [(cx + rng.gauss(0, wide), cy + rng.gauss(0, wide * 0.5), rng.choice((0.02, 0.03, 0.03, 0.045, 0.075))) for _ in range(n)]
    out += wet(drops, 3)
    place = lambda kind, n, x0, x1, y0, y1: [(kind, rng.uniform(x0, x1), rng.uniform(y0, y1)) for _ in range(n)]
    # Flat things on the way, which tell how big the rest is.
    for x, y, turn, seed in ((71.3, 1.35, 16, 1), (98.7, 1.15, -21, 2)):
        out += at(ticket(seed), x, y, 0.004, turn=turn)
    out += at(coin(), 100.9, 4.35, 0, turn=35)
    return out + litter([("pea", 80.55, 3.62), ("pea", 81.1, 3.3), ("pea", 83.9, 3.55), ("pea", 78.3, -0.08), ("corn", 95.9, 3.45), ("corn", 96.3, 3.6), ("corn", 96.05, 3.1), ("corn", 98.6, 5.9), ("corn", 89.9, -0.1), ("pea", 75.5, 5.3)]
                        + place("crumb", 26, 69, 101.5, -0.1, 3.6) + place("crumb", 12, 74.5, 76, 4.5, 6.2) + place("crumb", 10, 97.9, 101, 4.8, 6.4), 5)


def counter_shape(a, b):
    """A simple sheet that takes the photograph of the counter: over the edge and down the front, straight past what the edge hides from the camera."""
    return [strip([(9.4, 0.0), (6.0, 0.0), (3.0, 0.0)] + nose()[:-3] + [(EDGE, -0.92), (EDGE + 0.16, -1.03), (EDGE + 0.16, -3.0), (EDGE + 0.16, -6.0)], a, b, None, "Shape", 4)]


def rails_shape(a, b):
    """The same tubes with fewer sides, as far as this piece goes. They are photographed on their own, so that there is steel behind them and no hole."""
    return solid_between(rails(LEFT + 0.35, SLIDE - 0.25, 10), a, b)


def solid_between(objects, a, b):
    """What is left of things between two X."""
    out = solidly(objects, right=b)
    for o in out:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(a, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
        bm.to_mesh(o.data)
        bm.free()
    return [o for o in out if o.data.polygons]


def counter_end():
    """The left end of the counter, which goes down beside the milk crate."""
    line = nose()[:-3] + [(EDGE + 0.02, -6.0), (9.4, -6.0), (9.4, 0.0)]
    n = len(line)
    return [mesh("End", [(x, y, z - 0.003) for x in (LEFT - 0.01, LEFT + 0.05) for y, z in line], [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], front_steel(), smooth=False)]


# ---- the slide ---------------------------------------------------------------------------------------------------------

def _down(x):
    """How high the slide is at this X of the level."""
    return TOP - (TOP - LOW) * (x - SLIDE) / (RIGHT - SLIDE)


DEEP = 6.20  # Where the slide ends behind, and the lip begins.


def slide():
    """The slide for dirty trays, 40 cm long, in the coordinates of the level: a polished sheet between two rolled lips, a roller at each end. Behind it the counter goes on."""
    out, bright, edge = [], slide_steel(), chrome("#cbc6bc", 0.18)
    long, lip = math.hypot(RIGHT - SLIDE, TOP - LOW), 0.34
    # The sheet lies slanted, made level around its own middle so that the brushing runs along it.
    n = 16
    flat = mesh("Slide", [(x, y, 0) for y in (EDGE + 0.1, DEEP) for x in np.linspace(-long / 2, long / 2, n)], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], bright, smooth=False)
    parts = [flat]
    for y, s in ((EDGE + 0.1, -1), (DEEP, 1)):  # The sheet turns up at its sides, and a tube runs along on top.
        up = [(y, 0.0), (y + s * 0.03, 0.01), (y + s * 0.05, 0.04), (y + s * 0.055, lip)]
        parts.append(strip(up, -long / 2, long / 2, bright, "Lip", 6))
        parts.append(tubes([[(x, y + s * 0.07, lip) for x in np.linspace(-long / 2 + 0.02, long / 2 - 0.05, 12)]], 0.085, edge, 14, name="LipTube"))
        for x in np.arange(-long / 2 + 0.6, long / 2, 1.2):
            parts += at([lathe([(0, 0.030), (0.03, 0.026), (0.05, 0.010), (0.055, 0)], edge, sides=14, name="Rivet")], x, y + s * 0.05 - s * 0.0, 0.20, tilt=90 * s)
    at(parts, (SLIDE + RIGHT) / 2, 0, (TOP + LOW) / 2, roll=TILT)
    out += parts
    for x in (SLIDE + 0.55, RIGHT - 0.55):  # Rollers help the trays over both bends. They stick out by a millimetre and a half.
        z, r = _down(x), 0.32
        slot = soft_box(-0.175, 0.175, EDGE + 0.45, DEEP - 0.35, -0.02, 0.004, dark("#26221d"), 0.0, name="Slot")
        roll = at([kit.cylinder(r, EDGE + 0.5, DEEP - 0.4, chrome("#b9b4aa", 0.22), (0, -r + 0.036), 40, bevel=0.02, axis="Y", name="Roller")], 0, 0, 0)
        rims = [soft_box(s * 0.19 - 0.025, s * 0.19 + 0.025, EDGE + 0.42, DEEP - 0.32, -0.01, 0.014, edge, 0.008, 2, "SlotRim") for s in (-1, 1)]
        out += at([slot] + roll + rims, x, 0, z, roll=TILT)
    # Where it leaves the counter the sheet is bent over a round edge, and where it ends a flat tongue lies on the belt.
    out.append(soft_box(SLIDE, SLIDE + 0.10, EDGE + 0.05, DEEP + 0.05, TOP - 0.05, TOP + 0.006, edge, 0.02, 3, "Joint"))
    out.append(soft_box(RIGHT - 0.08, RIGHT + 0.30, EDGE + 0.12, DEEP, LOW + 0.004, LOW + 0.034, bright, 0.012, 2, "Tongue"))
    # Below it, towards the player: a sheet with a slanted upper edge.
    y, low = EDGE + 0.04, -2.4
    skirt = front_steel()
    for a, b in ((SLIDE, 106.0), (106.0, RIGHT)):
        v = [(x, q, z) for q in (y, y + 0.2) for x, z in ((a + 0.015, low), (b - 0.015, low), (b - 0.015, _down(b) + 0.03), (a + 0.015, _down(a) + 0.03))]
        out.append(mesh("Skirt", v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], skirt, 0.02, 2, False))
    out.append(kit.box(SLIDE, RIGHT, y + 0.05, y + 0.15, low, LOW, dark("#2a2621"), 0, name="Joint"))
    out.append(soft_box(SLIDE + 0.005, SLIDE + 0.25, EDGE - 0.02, y + 0.24, low, TOP - 0.03, edge, 0.03, 3, "Corner"))  # Covers the joint with the counter.
    for x in np.arange(SLIDE + 0.5, RIGHT - 0.2, 0.95):
        out += at([lathe([(0, 0.030), (0.03, 0.026), (0.05, 0.010), (0.055, 0)], edge, sides=14, name="Rivet")], x, y, _down(x) - 0.28, tilt=90)
    w = 2.9
    out += at(sign(w, w * 0.4, "return", thick=0.012), SLIDE + 2.15, y - 0.012, 1.72)
    for sx in (-1, 1):
        for sz in (-1, 1):
            out += at(screw(0.045), SLIDE + 2.15 + sx * (w / 2 - 0.12), y - 0.02, 1.72 + sz * (w * 0.2 - 0.11), tilt=90)
    out += smear(1.8, 0.4, smudge("#3a332b", 21, much=0.5), 106.9, y - 0.006, 1.2, 10)
    # Behind the slide the counter goes on at its old height, as a shelf.
    back, end = DEEP + 0.16, SHELF
    out.append(mesh("ShelfTop", [(x, q, TOP) for q in (back + NOSE, 9.4) for x in (SLIDE, end)], [(0, 1, 3, 2)], worktop(), smooth=False))
    out.append(at([strip(nose(back), SLIDE, end, worktop(), "ShelfNose", 6)], 0, 0, TOP)[0])
    out.append(soft_box(SLIDE, end, back + 0.16, back + 0.3, LOW - 1, TOP - 0.93, front_steel(), 0.02, 2, "ShelfFront"))
    out.append(soft_box(end - 0.06, end, back + 0.02, 9.4, LOW - 1, TOP - 0.004, front_steel(), 0.02, 2, "ShelfEnd"))
    return out


SHELF = 108.45  # Where the counter behind the slide ends, in the corner that the wall of zone 4 makes.


def slide_shape():
    y0, y1, back = EDGE + 0.04, DEEP, DEEP + 0.16
    xs = np.linspace(SLIDE, RIGHT, 9)
    row = lambda y, up: [(x, y, _down(x) + up) for x in xs]
    out = []
    for a, b in ((row(y0 + 0.06, 0), row(y1, 0)), (row(y0 - 0.02, 0.42), row(y0 + 0.06, 0)), (row(y0 - 0.02, 0.42), [(x, y0, -2.4) for x in xs]), (row(y1, 0), row(y1 + 0.06, 0.42)), (row(y1 + 0.06, 0.42), row(y1 + 0.14, 0.42)), (row(y1 + 0.14, 0.42), row(y1 + 0.14, -0.3))):
        out.append(mesh("Shape", a + b, [(i, i + 1, 9 + i + 1, 9 + i) for i in range(8)], None, smooth=False))
    out += [strip([(9.4, TOP), (back + NOSE, TOP)] + [(y, z + TOP) for y, z in nose(back)[1:]] + [(back + 0.16, LOW - 1)], SLIDE, SHELF, None, "Shape", 3)]
    out.append(mesh("Shape", [(SHELF, y, z) for y in (back + 0.05, 9.4) for z in (LOW - 0.3, TOP)], [(0, 2, 3, 1)], None, smooth=False))
    return out + [real.box(RIGHT - 0.05, RIGHT + 0.30, EDGE + 0.12, DEEP, LOW, LOW + 0.034, None, 0, name="Shape")]


# ---- food --------------------------------------------------------------------------------------------------------------
# Every dish fills a pan whose inside is w wide and d deep, from Y = 0 on. level(y): how high it is filled.

def kernel(sides=10, rings=3):
    """A kernel of corn: square shoulders, a narrow foot, and a dimple."""
    a, b, c = my("corn kernel")
    v, f = dome(0.5, sides, rings, form=lambda q: (math.cos(q) ** 4 + math.sin(q) ** 4) ** -0.2)
    return [(x * a * (1 if x > 0 else 1.1), y * b * (1.0 + 0.75 * x), (z if abs(x) + abs(y) > 0.05 else z * 0.85) * c * 1.15) for x, y, z in v], f


def elbow(sides=7, parts=6):
    """A noodle bent to a half circle, with open ends."""
    long, thick = my("macaroni")
    r, tube, v, f = long * 0.34, thick / 2, [], []
    for j in range(parts + 1):
        a = -0.15 + (math.pi + 0.3) * j / parts
        v += [(math.cos(a) * (r + tube * math.cos(b)), math.sin(a) * (r + tube * math.cos(b)), tube * math.sin(b)) for b in np.linspace(0, TAU, sides, endpoint=False)]
    f += [(j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i) for j in range(parts) for i in range(sides)]
    ends = []
    for j, s in ((0, 1), (parts, -1)):  # A little way in it is dark.
        a = -0.15 + (math.pi + 0.3) * j / parts
        n = len(v)
        c = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        v += [tuple(c + (Vector(v[j * sides + i]) - c) * 0.58) for i in range(sides)]
        f += [(j * sides + i, j * sides + (i + 1) % sides, n + (i + 1) % sides, n + i) for i in range(sides)]
        ends += list(range(n, n + sides))
        v += [tuple(c + Vector((-math.sin(a), math.cos(a), 0)) * 0.05 * s)]
        ends.append(len(v) - 1)
        f += [(n + i, n + (i + 1) % sides, len(v) - 1) for i in range(sides)]
    return (v, f), set(ends)


def slice_():
    """A carrot slice with a crinkled face, lighter in its heart."""
    r, thick = my("carrot slice")[0] / 2, my("carrot slice")[1]
    sides, rings = 20, ((0.0, 0.0), (0.50, 0.003), (0.90, 0.0), (0.965, -0.006), (1.0, -0.022), (0.99, -thick))
    v, f = [(0, 0, 0)], []
    for q, z in rings[1:]:
        v += [(math.cos(a) * r * q * (1 + 0.035 * math.cos(10 * a) * (q > 0.8)), math.sin(a) * r * q * (1 + 0.035 * math.cos(10 * a) * (q > 0.8)), z) for a in np.linspace(0, TAU, sides, endpoint=False)]
    f += [(0, 1 + i, 1 + (i + 1) % sides) for i in range(sides)]
    f += [(1 + j * sides + i, 1 + (j + 1) * sides + i, 1 + (j + 1) * sides + (i + 1) % sides, 1 + j * sides + (i + 1) % sides) for j in range(len(rings) - 2) for i in range(sides)]
    return v, f


def strewn(w, d, gap, rng, loose=0.35):
    """Places that are about this far apart and fill the pan."""
    rows = int(d / (gap * 0.87))
    for j in range(rows):
        for i in range(int(w / gap) + 1):
            x, y = (i + 0.5 * (j % 2)) * gap - w / 2 + rng.gauss(0, gap * loose * 0.5), (j + 0.5) * gap * 0.87 + rng.gauss(0, gap * loose * 0.5)
            if abs(x) < w / 2 - gap * 0.35 and 0.03 < y < d - 0.02:
                yield x, y


def flecks(w, d, level, rng, n=26, colors=("#4c7a2c", "#6f9a3c")):
    """Chopped parsley."""
    leaf = ([(-0.04, 0, 0), (0, -0.022, 0.012), (0.045, 0, 0), (0, 0.026, 0.006)], [(0, 1, 2, 3)])
    spots = [(rng.uniform(-w / 2 + 0.2, w / 2 - 0.2), rng.uniform(0.15, d - 0.2)) for _ in range(n)]
    return many("Parsley", leaf, [(Matrix.Translation((x, y, level(x, y) + 0.014)) @ Euler((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 6))).to_matrix().to_4x4() @ Matrix.Scale(rng.uniform(0.6, 1.3), 4), blend(colors[0], colors[1], rng.random())) for x, y in spots], food("Parsley", "#55832f", 0.5, 0.2))


def peas(w, d, level, rng):
    lie = lambda x, y: level(x, y) + 0.05 * wobble(x, y, 2.4, 3)
    out = [heap(w, d, lambda x, y: lie(x, y) - 0.07, food("PeasBelow", "#33521a", 0.4, 0.3), lambda *p: srgb("#3a5c1c"), 0.16)]
    spots = []
    for x, y in strewn(w, d, 0.158, rng):
        k = rng.uniform(0.86, 1.1)
        spots.append((Matrix.Translation((x, y, lie(x, y) + rng.uniform(-0.035, 0.035))) @ Euler((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 6))).to_matrix().to_4x4() @ Matrix.Scale(k, 4),
                      blend("#57872a", "#8db24a", 0.5 + 0.28 * rng.gauss(0, 1))))
    return out + [many("Peas", dome(my("pea")[0] / 2, 10, 3, 0.96), spots, food("Peas", "#6f9c38", 0.3, 0.5))]


def corn(w, d, level, rng):
    lie = lambda x, y: level(x, y) + 0.05 * wobble(x, y, 2.1, 9)
    out = [heap(w, d, lambda x, y: lie(x, y) - 0.05, food("CornBelow", "#a86f16", 0.4, 0.3), lambda *p: srgb("#a8701a"), 0.16)]
    spots = [(Matrix.Translation((x, y, lie(x, y) + rng.uniform(-0.03, 0.03))) @ Euler((rng.gauss(0, 0.5), rng.gauss(0, 0.5), rng.uniform(0, 6))).to_matrix().to_4x4() @ Matrix.Scale(rng.uniform(0.9, 1.15), 4),
              blend("#e3a11f", "#f8d365", 0.5 + 0.25 * rng.gauss(0, 1))) for x, y in strewn(w, d, 0.168, rng)]
    return out + [many("Corn", kernel(), spots, food("Corn", "#f0bd3c", 0.28, 0.5))]


def carrots(w, d, level, rng):
    shape = slice_()
    lie = lambda x, y: level(x, y) + 0.04 * wobble(x, y, 1.7, 5)
    out = [heap(w, d, lambda x, y: lie(x, y) - 0.14, food("Glaze", "#a8480f", 0.12, 0.8), lambda *p: srgb("#a84a10"), 0.16)]
    spots = []
    for lift, gap in ((-0.07, 0.44), (0.02, 0.50)):
        for x, y in strewn(w - 0.12, d - 0.05, gap, rng, 0.9):
            deep = blend("#e0701a", "#f08a2c", rng.random())
            heart = blend(deep, "#f7b04e", 0.65)
            c = [heart] + [blend(heart, deep, 0.35)] * 20 + [deep] * 80
            spots.append((Matrix.Translation((x, max(y, 0.28), lie(x, y) + lift + rng.uniform(-0.02, 0.03))) @ Euler((rng.gauss(0, 0.20), rng.gauss(0, 0.24), rng.uniform(0, 6))).to_matrix().to_4x4() @ Matrix.Diagonal((rng.uniform(0.78, 1.08),) * 2 + (1, 1)), c))
    return out + [many("Carrots", shape, spots, food("Carrots", "#e87c22", 0.22, 0.8, 0.2)), flecks(w, d, lambda x, y: lie(x, y) + 0.06, rng, 30)]


def macaroni(w, d, level, rng):
    (v, f), ends = elbow()
    lie = lambda x, y: level(x, y) + 0.05 * wobble(x, y, 1.9, 7)
    cheese = lambda x, y, z: blend("#e08a18", "#f3b13a", 0.5 + wobble(x, y, 2.5, 2))
    out = [heap(w, d, lambda x, y: lie(x, y) - 0.05 + 0.03 * wobble(x, y, 6, 1), food("Cheese", "#eda42c", 0.16, 0.7, 0.2), cheese, 0.08)]
    spots = []
    for x, y in strewn(w - 0.1, d, 0.285, rng, 0.8):
        base = blend("#f0ae3a", "#f9d274", 0.5 + 0.25 * rng.gauss(0, 1))
        c = [blend(base, "#8a4c0e", 0.75) if i in ends else base for i in range(len(v))]
        spots.append((Matrix.Translation((x, max(y, 0.2), lie(x, y) + rng.uniform(-0.02, 0.05))) @ Euler((rng.gauss(0, 0.45), rng.gauss(0, 0.45), rng.uniform(0, 6))).to_matrix().to_4x4() @ Matrix.Scale(rng.uniform(0.9, 1.1), 4), c))
    return out + [many("Macaroni", (v, f), spots, food("Macaroni", "#f6c65c", 0.2, 0.8, 0.2))]


def mash(w, d, level, rng):
    def lie(x, y):
        """Strokes of a big spoon, and soft peaks."""
        q = Vector((x * 1.1, y * 0.9, 1.3))
        bend = x + 0.5 * noise.noise(q) + 0.25 * y
        ridge = abs(math.sin(bend * 2.6 + 1.2 * math.sin(y * 1.7)))
        return level(x, y) - 0.02 + 0.17 * (ridge - 0.55) + 0.07 * wobble(x, y, 2.6, 4) + 0.030 * wobble(x, y, 9, 6) + 0.008 * wobble(x, y, 26, 6)
    pat = (0.35, 3.6)
    melt = lambda x, y: math.hypot(x - pat[0], (y - pat[1]) * 0.9) + 0.25 * wobble(x, y, 2.2, 8) + 0.10 * wobble(x, y, 6, 8)
    def tone(x, y, z):
        cream = blend("#c9ae70", "#eddcae", 0.50 + (z - level(x, y)) * 5)
        return blend(cream, "#e8ae2c", 0.8 * max(0, min(1, (0.95 - melt(x, y)) / 0.30)))
    m = food("Mash", "#e8d9ac", 0.45, 0.10, 0.2)
    out = [heap(w, d, lambda x, y: lie(x, y) - 0.05 * max(0, min(1, (0.8 - melt(x, y)) / 0.3)), m, tone, 0.045, "Mash")]
    butter = Mat("Butter", "#f7d468", "Gloss", 0.2)
    butter.b.inputs["Subsurface Weight"].default_value, butter.b.inputs["Subsurface Radius"].default_value = 0.4, (0.2, 0.15, 0.05)
    out += at([soft_box(-0.30, 0.30, -0.24, 0.24, -0.1, 0.12, butter, 0.055, 5, "Butter")], pat[0], pat[1], lie(*pat) + 0.02, turn=24, tilt=5, roll=-7)
    return out + [flecks(w, d, lie, rng, 46)]


def meatballs(w, d, level, rng):
    r = size("meatball")[0] / 2
    spots = [(-1.02, 0.75), (0.02, 0.58), (1.05, 0.82), (-0.52, 1.62), (0.60, 1.75), (-1.12, 2.50), (-0.02, 2.62), (1.06, 2.75), (-0.62, 3.52), (1.12, 4.72), (-1.08, 4.45), (-0.10, 4.55)]
    lie = lambda x, y: level(x, y) - 0.13 + 0.04 * wobble(x, y, 2.5, 2) + 0.022 * wobble(x, y, 9, 2) + sum(0.10 * math.exp(-((x - a) ** 2 + (y - b) ** 2 - r * r) * 9) for a, b in spots if (x - a) ** 2 + (y - b) ** 2 > r * r)
    sauce = food("Sauce", "#b32d14", 0.14, 0.9, 0.12)
    out = [heap(w, d, lie, sauce, lambda x, y, z: blend("#961c0c", "#c9441c", 0.5 + 0.9 * wobble(x, y, 3.2, 5)), 0.055, "Sauce")]
    meat = Mat("Meat", "#6f3d22", "Satin", 0.38)
    base = meat.ramp(meat.noise((1, 1, 1), 4.5, 6, 0.75), [(0.28, "#3f2012"), (0.50, "#774426"), (0.75, "#a06a3e")])
    up = _xyz(meat, meat.node("ShaderNodeNewGeometry").outputs["Normal"])[2]
    coat = _math(meat, "MULTIPLY", span(meat, meat.noise((1, 1, 1), 2.1, 5, 0.6), 0.52, 0.60), span(meat, up, -0.1, 0.6))  # Sauce was poured over some of them.
    meat.paint(_mix(meat, coat, base, "#8f2410"))
    meat.link(_math(meat, "SUBTRACT", 0.46, _math(meat, "MULTIPLY", coat, 0.32)), meat.b.inputs["Roughness"])
    meat.bump(meat.noise((1, 1, 1), 5, 6, 0.75), 0.6, 0.05)
    for i, (x, y) in enumerate(spots):
        o = rooms.ball((0, 0, 0), (r, r, r * 0.93), meat, 24)
        for v in o.data.vertices:
            v.co *= 1 + 0.10 * noise.noise(v.co * 3.2 + Vector((i * 3.7, 0, 0))) + 0.04 * noise.noise(v.co * 9 + Vector((0, i * 2.1, 0)))
        o.name = "Meatball"
        # Under the glass there is room for what 1.1 units let through, so they lie deep in the sauce.
        out += at([o], x, y, min(level(x, y) + 0.05, 1.09 - r) if y < PANE else level(x, y) + 0.08, turn=i * 50)
    return out + [flecks(w, d, lambda x, y: max(lie(x, y), 0), rng, 34)]


# ---- spoons and ladles -------------------------------------------------------------------------------------------------
# They hang: the end of the handle is the origin, they go down to -Z and show their bowl to the player.

@cached
def spoon_steel():
    return chrome("#cdc8be", 0.2)


def handle(long, wide=0.34, thick=0.055, neck=0.20, bend=0.10, mat=None):
    """A flat handle with round edges, a hole to hang it by, and a narrow neck."""
    n, m = 22, mat or spoon_steel()
    rows = []
    for i in range(n + 1):
        t = i / n
        z = -long * t
        w = wide / 2 * (math.sqrt(max(0.0, 1 - (1 - t / 0.05) ** 2)) if t < 0.05 else 1) * (1 - (1 - neck / wide) * max(0, (t - 0.25) / 0.75) ** 0.8)
        y = -bend * math.sin(t * math.pi * 0.9) * long * 0.10
        rows.append([(a * max(w, 0.004), y + b * thick / 2, z) for a, b in ((-0.9, -1), (0.9, -1), (1, -0.4), (1, 0.4), (0.9, 1), (-0.9, 1), (-1, 0.4), (-1, -0.4))])
    out = [rooms.loft(rows, m, True, True, name="Handle")]
    hole = lathe([(0.055, 0.0), (0.072, 0.012), (0.09, 0.0)], m, sides=20, name="Eye")
    out += at([hole, lathe([(0, 0.004), (0.055, 0.004)], dark("#2d2822"), sides=16, name="Hole")], 0, -thick / 2, -0.24, tilt=90)
    return out, Vector((0, -bend * math.sin(math.pi * 0.9) * long * 0.10, -long))


def bowl(a, b, deep, mat, thick=0.035, holes=0):
    """An oval bowl, open to -Y, its middle at the origin and its long side along Z."""
    rows = []
    for t in np.linspace(0.02, 1, 12):
        rows.append([(math.cos(q) * a * math.sin(t * math.pi / 2), deep * math.cos(t * math.pi / 2), math.sin(q) * b * math.sin(t * math.pi / 2)) for q in np.linspace(0, TAU, 40, endpoint=False)])
    for t in np.linspace(1, 0.02, 12):
        k = math.sin(t * math.pi / 2)
        rows.append([(math.cos(q) * (a - thick) * k, (deep - thick) * math.cos(t * math.pi / 2) - (0.01 if t == 1 else 0), math.sin(q) * (b - thick) * k) for q in np.linspace(0, TAU, 40, endpoint=False)])
    return [rooms.loft(rows, mat, True, True, name="Bowl")]


def spoon():
    """A serving spoon, 30 cm long, its bowl 6 wide."""
    wide, long = size("serving spoon")
    b = wide * 0.72
    out, foot = handle(long - 2 * b + 0.08)
    return out + at(bowl(wide / 2, b, 0.30, spoon_steel()), foot.x, foot.y - 0.02, -long + b, tilt=-6)


def ladle():
    """33 cm long, its bowl 9 across. The bowl stands off to the front, as it does when one hangs by its hook."""
    wide, long = size("ladle")
    r, m = wide / 2, spoon_steel()
    out, foot = handle(long - r * 1.1, neck=0.24)
    cup = [(0.02, -r * 0.80), (r * 0.45, -r * 0.72), (r * 0.78, -r * 0.48), (r * 0.95, -r * 0.18), (r, 0.0), (r + 0.03, 0.02), (r - 0.02, 0.025), (r * 0.92, -r * 0.16), (r * 0.74, -r * 0.44), (r * 0.42, -r * 0.67), (0.0, -r * 0.74)]
    return out + at([lathe(cup, m, sides=56, name="Cup")], foot.x, foot.y - r * 0.92, -long + r * 0.80, tilt=12)


def turner():
    """A spatula with slots, 33 cm long, its blade 8 x 10."""
    wide, long = my("turner")
    high, m = 2.0, brushed("#c9c4ba", "Z", 0.24)
    out, foot = handle(long - high + 0.15, mat=None)
    edge = [(x, y) for x, y in art.rounded(wide, high, 0.22, 6)]
    edge = [(x * (0.90 if y > 0 else 1.0), y) for x, y in edge]
    slots = [[(sx + p, q - 0.1) for p, q in art.rounded(0.13, 1.25, 0.06, 4)] for sx in (-0.45, -0.15, 0.15, 0.45)]
    blade = at([art.sheet(edge, slots, 0.0, m, 0.035, "Blade")], 0, 0, 0, tilt=90)
    return out + at(blade, foot.x, foot.y - 0.03, -long + high / 2, tilt=-8)


def skimmer():
    """A flat round sieve of 11 cm on a long handle."""
    wide, long = my("skimmer")
    r, m = wide / 2, brushed("#c6c1b6", "Z", 0.24)
    out, foot = handle(long - wide + 0.12)
    ring = lambda q, n, x=0, y=0: [(x + math.cos(a) * q, y + math.sin(a) * q) for a in np.linspace(0, TAU, n, endpoint=False)]
    holes = [ring(0.058, 12, math.cos(a) * q, math.sin(a) * q) for q, n in ((0.0, 1), (0.22, 6), (0.44, 12), (0.66, 18), (0.87, 24)) for a in np.linspace(0, TAU, n, endpoint=False)]
    disc = at([art.sheet(ring(r - 0.04, 64), holes, 0.0, m, 0.03, "Sieve"), lathe([(r - 0.06, -0.03), (r - 0.02, 0.02), (r, 0.03), (r + 0.015, 0.0), (r, -0.04)], spoon_steel(), sides=64, name="SieveRim")], 0, 0, 0, tilt=90)
    return out + at(disc, foot.x, foot.y - 0.05, -long + r, tilt=-7)


def whisk():
    wide, long = my("whisk")
    m, high = spoon_steel(), 3.1
    out = [lathe([(0, 0), (0.10, -0.02), (0.15, -0.12), (0.16, -0.6), (0.19, -1.4), (0.15, -long + high - 0.1), (0.10, -long + high)], brushed("#bdb8ad", "Z", 0.28), sides=28, name="Grip")]
    loops = []
    for i in range(7):
        a = math.pi * i / 7
        side = Vector((math.cos(a), math.sin(a), 0))
        p = [(0.06, 0.0), (0.30, 0.16), (0.78, 0.45), (1.0, 0.72), (0.72, 0.95), (0.0, 1.0)]
        half = curve([(x, z, 0) for x, z in p], 5)
        loops.append([tuple(side * (x * wide / 2) + Vector((0, 0, -long + high - z * high))) for x, z, _ in half] + [tuple(side * (-x * wide / 2) + Vector((0, 0, -long + high - z * high))) for x, z, _ in half[-2::-1]])
    return out + [tubes(loops, 0.022, m, 6, name="Wires")]


def skillet(color="#b9693c"):
    """A pan of 24 cm with its bottom to the player, hanging by its handle."""
    wide, long = my("skillet")
    r = wide / 2
    copper = Mat("Copper" + color, color, "Metal", 0.24)
    copper.paint(copper.ramp(copper.noise((1, 1, 1), 1.4, 6, 0.65), [(0.28, shade(color, -0.2)), (0.50, color), (0.74, shade(color, 0.15))]))
    copper.link(span(copper, copper.noise((1, 1, 1), 2.2, 5, 0.7), 0.3, 0.7, 0.16, 0.42), copper.b.inputs["Roughness"])
    out, foot = handle(long - wide + 0.5, 0.42, 0.07, 0.34, 0.3, brushed("#a8a297", "Z", 0.3))
    body = lathe([(0, 0.02), (r * 0.25, 0.018), (r * 0.76, 0.02), (r * 0.82, 0.0), (r * 0.95, -0.55), (r, -0.90), (r + 0.03, -0.92)], copper, sides=72, name="Skillet")
    grooves = [lathe([(q, 0.021), (q + 0.012, 0.026), (q + 0.024, 0.021)], copper, sides=72, name="Groove") for q in np.linspace(0.3, r * 0.72, 6)]
    return out + at([body] + grooves, 0, -0.95, -long + r, tilt=90)


# ---- the glass over the food --------------------------------------------------------------------------------------------

LAMPS = (80.4, 87.0, 93.6)


def pan(w, d):
    """A steel pan of 17.6 x 32.5 cm and 6.5 deep, its front at Y = 0 and the top of its rim at Z = 0. Cut off behind, where the shelf of the cook hides it."""
    rim, high = 0.11, size("steel pan")[2]
    o = art.loft(w, size("steel pan")[1], 0.40, [(0.02, -0.05), (0.0, -0.035), (0.0, -0.012), (0.015, 0.0), (rim, 0.0), (rim + 0.025, -0.012), (rim + 0.035, -0.05), (rim + 0.06, -0.55), (rim + 0.09, -high + 0.18), (rim + 0.14, -high + 0.06), (rim + 0.26, -high)], pan_steel(), n=8, cap=True, name="SteelPan")
    outer = art.loft(w, size("steel pan")[1], 0.40, [(0.02, -0.05), (rim - 0.02, -0.055), (rim, -0.09), (rim + 0.05, -high + 0.2), (rim + 0.12, -high + 0.04), (rim + 0.24, -high - 0.01)], brushed("#c0bbb0", "X", 0.27), n=8, cap=True, name="SteelPan")
    at([o, outer], 0, size("steel pan")[1] / 2, 0)
    out = []
    for p in solidly([o, outer]):
        bm = bmesh.new()
        bm.from_mesh(p.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, d, 0), plane_no=(0, 1, 0), clear_outer=True)
        bm.to_mesh(p.data)
        bm.free()
        out.append(p)
    return out


def sneeze_guard(w=22.0, h=1.3):
    """A sheet of glass 110 cm long and 8 mm thick on steel feet, over six steel pans of hot food. Its front is Y = 0, and its top is good to walk on."""
    rng, out = random.Random(12), []
    thick, post, label = size("glass pane")[0], chrome("#c6c1b7", 0.2), my("pan label")
    under, rim, deep = h - thick, h - thick - 0.055, 5.35
    wide, half = size("steel pan")[0], w / 2
    first = -PITCH * (len(DISHES) - 1) / 2
    # The glass: its flat top and its bright edges are two things.
    r = 0.10
    ring = lambda inset, z: [(x, y + PANE / 2, z) for x, y in art.rounded(w - 2 * inset, PANE - 2 * inset, r, 6)]
    k = len(ring(0, 0))
    out.append(mesh("Glass", ring(0.022, h), [tuple(range(k))], sheet_glass(), smooth=False))
    steps = [ring(0.022, under), ring(0.0, under + 0.022), ring(0.0, h - 0.022), ring(0.022, h)]
    out.append(mesh("GlassEdge", sum(steps, []), [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(3) for i in range(k)], glass_edge(), smooth=False))
    # The frame: a tray that holds the pans, feet between them, and the shelf of the cook behind.
    body = front_steel()
    out.append(soft_box(-half + 0.02, half - 0.02, 0.10, deep + 0.1, -0.02, 0.13, body, 0.035, 3, "Sill"))
    out.append(kit.box(-half + 0.1, half - 0.1, 0.34, deep, -0.02, 0.15, dark("#1d1a17"), 0, name="Under"))
    for s in (-1, 1):  # Both ends are closed.
        out.append(soft_box(s * (half - 0.03) - 0.03, s * (half - 0.03) + 0.03, 0.14, deep + 0.1, 0.1, under - 0.02, body, 0.02, 2, "Side"))
    for i in range(len(DISHES) + 1):
        x = first + (i - 0.5) * PITCH
        x = min(max(x, -half + 0.16), half - 0.16)
        out.append(soft_box(x - 0.06, x + 0.06, 0.16, deep, 0.1, rim - 0.015, body, 0.015, 2, "Rib"))
        for y in (0.20, PANE - 0.24):  # Round feet with a rubber pad under the glass.
            out.append(lathe([(0.10, 0.05), (0.10, under - 0.16), (0.13, under - 0.14), (0.13, under - 0.05), (0.11, under - 0.04)], post, (x, y, 0), 24, "Foot"))
            out.append(lathe([(0, under - 0.001), (0.115, under - 0.001), (0.12, under - 0.02), (0.115, under - 0.045)], real.rubber("#4a4744"), (x, y, 0), 24, "Pad"))
    out.append(soft_box(-half + 0.02, half - 0.02, deep - 0.02, deep + 0.10, 0.0, 1.46, body, 0.03, 3, "BackPanel"))
    # Its front in small pieces: each takes its picture from where no spoon is in the way. The bent edge on top gives it a depth, or its brushed shine would be black.
    xs, zs = np.linspace(-half + 0.1, half - 0.1, 200), np.linspace(0.8, 1.44, 7)
    front_ = mesh("PanelFront", [(x, deep - 0.06, z) for z in zs for x in xs] + [(x, deep - 0.01, 1.445) for x in xs], [(j * 200 + i, j * 200 + i + 1, (j + 1) * 200 + i + 1, (j + 1) * 200 + i) for j in range(7) for i in range(199)], body, smooth=False)
    if front_.data.polygons[0].normal.y > 0:
        front_.data.flip_normals()
    out.append(front_)
    for s in (-1, 1):  # Covers the slit beside the first and the last pan.
        out.append(kit.box(min(s * (half - 0.03), s * (half - 0.26)), max(s * (half - 0.03), s * (half - 0.26)), 0.2, deep, rim - 0.05, rim - 0.018, body, 0, name="Cover"))
    out.append(soft_box(-half + 0.0, half - 0.0, deep - 0.10, deep + 0.42, 1.44, 1.52, brushed("#c6c1b7", "X", 0.25), 0.03, 3, "CookShelf"))
    # A thin strip of lamps behind the edge of the glass, so that one sees what is in the pans.
    light = Mat("Strip", "#ffe2ae")
    light.b.inputs["Emission Color"].default_value, light.b.inputs["Emission Strength"].default_value = (*srgb("#ffd08a"), 1), 9
    out += [soft_box(-half + 0.3, half - 0.3, 0.05, 0.13, under - 0.055, under - 0.004, post, 0.012, 2, "StripHolder"), kit.box(-half + 0.35, half - 0.35, 0.07, 0.15, under - 0.066, under - 0.05, light, 0, name="Strip")]
    inner = wide - 0.34
    makers = {"macaroni": macaroni, "peas": peas, "carrots": carrots, "mash": mash, "meatballs": meatballs, "corn": corn}
    for i, name in enumerate(DISHES):
        x, front = first + i * PITCH, 0.30
        out += at(pan(wide, deep - front), x, front, rim)
        d = deep - front - 0.16
        # Filled to just under the glass, and heaped up behind it.
        high = {"meatballs": 0.05, "macaroni": 0.30, "mash": 0.55}.get(name, 0.38)
        level = lambda px, y, high=high, s=i: 0.90 + high * math.exp(-((y - 3.75) / 0.72) ** 2 - ((px - 0.15 * math.sin(s * 2)) / 1.5) ** 2) - 0.06 * max(0, abs(px) / (inner / 2) - 0.75) / 0.25 + 0.015 * math.sin(y * 2 + s)
        out += at(makers[name](inner, d, level, rng), x, front + 0.16, 0)
        # The card with its name, in a clip on the front.
        b = (len(DISHES) - 1 - i) / len(DISHES)
        out += at(sign(label[0], label[1], "labels", (0, b + 0.003, 1, b + 1 / len(DISHES) - 0.003), 0.012, 0.0, 0.3), x + rng.uniform(-0.04, 0.04), 0.385, 0.40, tilt=-4, roll=rng.uniform(-0.8, 0.8))
        out.append(soft_box(x - label[0] / 2 - 0.08, x + label[0] / 2 + 0.08, 0.34, 0.46, 0.12, 0.19, post, 0.02, 2, "Clip"))
    # What the cook serves with. Each stands in its dish and leans against the shelf.
    for name, make, dx, lean, roll in (("peas", spoon, 0.25, 31, -9), ("mash", spoon, -0.55, 33, 8), ("meatballs", ladle, 0.45, 27, -7), ("corn", spoon, -0.1, 32, 10), ("macaroni", spoon, 0.1, 32, 12), ("carrots", turner, -0.2, 32, -11)):
        long = {spoon: size("serving spoon")[1], ladle: size("ladle")[1], turner: my("turner")[1]}[make]
        things = at(make(), 0, 0, long)
        out += at(things, first + DISHES.index(name) * PITCH + dx, 3.72 if make is not ladle else 3.72, 0.72, tilt=-lean, roll=roll)
    return out


# ---- what stands behind the path ----------------------------------------------------------------------------------------

def heat_lamp():
    """One of the lamps that keep the food warm: a copper shade of 20 cm on a steel pipe that goes up and out of the picture. Its rim is Z = 0."""
    r, h = size("heat lamp")[0] / 2, size("heat lamp")[1]
    copper = Mat("LampCopper", "#b4683a", "Metal", 0.26)
    copper.paint(copper.ramp(copper.noise((1, 1, 1), 1.2, 6, 0.65), [(0.28, "#a95f37"), (0.50, "#b86e3f"), (0.74, "#c67c4c")]))
    art.gleam(copper, 1.0, wide=0.3, high=0.5, soft=0.08, color="#ffe2b4")
    white = Mat("LampInside", "#f6e7c8", "Satin", 0.35)
    bulb = Mat("Bulb", "#ffdca0")
    bulb.b.inputs["Emission Color"].default_value, bulb.b.inputs["Emission Strength"].default_value = (*srgb("#ffc878"), 1), 17
    out = [lathe([(r - 0.03, 0.02), (r, -0.0), (r + 0.03, 0.03), (r, 0.10), (r * 0.94, 0.45), (r * 0.78, 1.15), (r * 0.52, 1.75), (0.42, 2.10), (0.36, 2.3), (0.36, h - 0.3), (0.28, h)], copper, sides=96, name="Shade")]
    out.append(lathe([(r - 0.03, 0.02), (r * 0.91, 0.45), (r * 0.75, 1.12), (r * 0.49, 1.70), (0.2, 1.98), (0, 2.0)], white, sides=72, name="ShadeInside"))
    out.append(lathe([(0, 0.18), (0.25, 0.21), (0.48, 0.36), (0.60, 0.62), (0.56, 0.95), (0.34, 1.3), (0.26, 1.9)], bulb, sides=40, name="Bulb"))
    return out + [lathe([(0.11, h - 0.1), (0.11, h + 5)], chrome(), sides=20, name="Pipe")]


def stock_pot():
    """A pot of 26 cm, 28 high: a thick brushed wall, two handles on rivets, and a strip of tape that says what is in it."""
    wide, h = my("stock pot")
    r = wide / 2
    m = clean_steel("#c0bdb6", "X", 0.26)
    out = [lathe([(0, 0.0), (r - 0.20, 0.0), (r - 0.06, 0.03), (r, 0.16), (r, 0.42), (r - 0.012, 0.44), (r - 0.012, 0.47), (r, 0.49), (r, h - 0.12), (r + 0.05, h - 0.09), (r + 0.07, h - 0.03), (r + 0.03, h), (r - 0.04, h - 0.02), (r - 0.05, h - 0.2), (r - 0.05, h - 1.2), (0, h - 1.2)], m, sides=128, name="Pot")]
    for a in (-28, 152):
        arm = curve([(-0.75, -0.02, 0), (-0.74, -0.35, 0.02), (-0.55, -0.62, 0.04), (0, -0.70, 0.05), (0.55, -0.62, 0.04), (0.74, -0.35, 0.02), (0.75, -0.02, 0)], 6)
        grip = [pipe(arm, 0.11, chrome(), 16, 1.0, "Grip")]
        for s in (-1, 1):
            grip.append(soft_box(s * 0.75 - 0.24, s * 0.75 + 0.24, -0.06, 0.06, -0.26, 0.26, chrome(), 0.05, 3, "Plate"))
            for z in (-0.14, 0.14):
                grip += at([lathe([(0, 0.045), (0.04, 0.038), (0.065, 0.01), (0.068, 0)], chrome(), sides=14, name="Rivet")], s * 0.75, -0.06, z, tilt=90)
        out += at(at(grip, 0, -r + 0.01, h * 0.66), turn=a)
    out += at([around(r + 0.008, 2.55, 0.58, 1.55, "tape")], turn=6)
    return out


def squeeze_bottle(color="#c47a16"):
    """A kitchen squeeze bottle of soft plastic, 18.5 cm high with its nozzle. Honey shines through its wall."""
    wide, h = size("squeeze bottle")
    r = wide / 2
    m, top = Mat("HoneyBottle", color, "Gloss", 0.24), plastic("#f0dfae", 0.3)
    z = _xyz(m, m.coords())[2]
    m.paint(_mix(m, span(m, _math(m, "ADD", z, _math(m, "MULTIPLY", m.noise((1, 1, 1), 1.5, 2), 0.2)), 1.95, 2.03), m.ramp(m.noise((1, 1, 1), 1.0, 3), [(0.3, "#b56a10"), (0.7, "#d58d24")]), "#ecd6a0"))  # Filled up to here.
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.5, (0.5, 0.25, 0.06)
    out = [lathe([(0, 0.02), (r - 0.10, 0.0), (r - 0.03, 0.03), (r, 0.10), (r, 0.9), (r - 0.018, 0.95), (r - 0.018, 1.15), (r, 1.2), (r, 2.15), (r - 0.05, 2.35), (r - 0.20, 2.50), (r - 0.20, 2.58)], m, sides=64, name="Bottle")]
    cap = [(r - 0.14, 2.52), (r - 0.14, 2.56)] + [(r - 0.13, 2.58), (r - 0.13, 2.80), (r - 0.17, 2.86), (0.20, 2.94), (0.15, 3.0), (0.075, h - 0.02), (0.055, h), (0.03, h - 0.02), (0.0, h - 0.05)]
    out.append(lathe(cap, top, sides=48, name="Cap"))
    ribs = [[(math.cos(a) * (r - 0.125), math.sin(a) * (r - 0.125), 2.60), (math.cos(a) * (r - 0.125), math.sin(a) * (r - 0.125), 2.79)] for a in np.linspace(0, TAU, 36, endpoint=False)]
    out.append(tubes(ribs, 0.014, top, 5, name="Ribs"))
    drip = pipe([(0.02, -0.06, h - 0.03), (0.03, -0.115, h - 0.16), (0.03, -0.15, h - 0.34)], [0.02, 0.03, 0.045], food("Honey", color, 0.10, 0.9), 10, 0.7, "Drip")
    return out + [toned(drip, "#c07a1a"), around(r + 0.004, 1.15, 0.42, 1.02, "honey")]


def dinner_plate(seed=1):
    """A heavy cafeteria plate: 26 cm across, with two red lines around its rim."""
    r, h = size("dinner plate")[0] / 2, size("dinner plate")[1]
    white, red = porcelain(), Mat("PlateLine", "#b5473a", "Gloss", 0.14)
    prof = [(0, 0.06), (r * 0.52, 0.06), (r * 0.54, 0.0), (r * 0.60, 0.0), (r * 0.62, 0.07), (r * 0.80, 0.20), (r - 0.05, h - 0.13), (r, h - 0.06), (r - 0.01, h - 0.01), (r - 0.07, h), (r * 0.80, h - 0.16), (r * 0.66, h - 0.30), (r * 0.58, 0.14), (0, 0.13)]
    out = [lathe(prof, white, sides=128, name="Plate")]
    for q, t in ((0.945, 0.03), (0.905, 0.012)):
        z = lambda p: np.interp(p, [r * 0.80, r - 0.07], [h - 0.16, h]) + 0.003
        out.append(lathe([(r * q - t, z(r * q - t)), (r * q + t, z(r * q + t))], red, sides=128, name="Line"))
    return out


def plates(n=7):
    """Stacked as the dishwasher left them. Each sits 1.1 cm higher than the one below."""
    r = size("dinner plate")[0] / 2
    rng, out = random.Random(6), []
    shade_ = Mat("PlateShade", "#a89e8f", "Satin", 0.6)
    for i in range(n):
        if i < n - 1:  # So that one never looks between two of them and out on the other side.
            out.append(lathe([(r * 0.93, 0.38 + i * 0.235), (r * 0.935, 0.50 + i * 0.235), (r * 0.93, 0.62 + i * 0.235)], shade_, sides=96, name="Shade"))
        out += at(dinner_plate(), rng.uniform(-0.05, 0.05) * (i > 0), rng.uniform(-0.05, 0.05) * (i > 0), i * 0.235, turn=i * 40)
    return out


def bowls(n=5):
    """Cereal bowls of 15 cm, one in the other, in the colours of the trays."""
    wide, h = my("side bowl")
    r, rng, out = wide / 2, random.Random(4), []
    for i in range(n):
        m = porcelain(("#a9c4de", "#f3eee2", "#a9d3bd", "#f3eee2", "#eebba6")[i % 5])
        prof = [(0, 0.05), (r * 0.42, 0.05), (r * 0.44, 0.0), (r * 0.52, 0.0), (r * 0.54, 0.08), (r * 0.80, 0.34), (r * 0.95, 0.74), (r, h - 0.03), (r - 0.015, h), (r - 0.05, h - 0.01), (r * 0.90, 0.74), (r * 0.74, 0.40), (r * 0.48, 0.14), (0, 0.12)]
        if i < n - 1:  # As with the plates, nobody should look through between them.
            out.append(lathe([(r * 0.95, 0.98 + i * 0.36), (r * 0.955, 1.06 + i * 0.36), (r * 0.95, 1.14 + i * 0.36)], Mat("BowlShade", "#a89e8f", "Satin", 0.6), sides=96, name="Shade"))
        out += at([lathe(prof, m, sides=96, name="SideBowl")], rng.uniform(-0.03, 0.03) * (i > 0), rng.uniform(-0.03, 0.03) * (i > 0), i * 0.36, tilt=rng.uniform(-1, 1) * (i > 0))
    return out


def tongs():
    """Steel tongs of 24 cm, lying on their side, a little open. Their tips point to the right."""
    long, _, _ = my("tongs")
    m, out = brushed("#c9c4ba", "X", 0.22), []
    for s in (-1, 1):
        rows = []
        for t in np.linspace(0, 1, 30):
            y = s * (0.06 + 0.30 * t ** 0.8)
            high = 0.34 * (1 - 0.30 * abs(t - 0.45) * 2) if t < 0.86 else 0.24 + 0.20 * math.sin((t - 0.86) / 0.14 * math.pi * 0.8)
            dent = 0.05 * math.sin(min(t / 0.85, 1) * math.pi)
            rows.append([(t * long, y + s * (dent if abs(q) < 0.5 else 0), 0.03 + high * (q + 1) / 2) for q in (-1, -0.45, 0.45, 1)] + [(t * long, y + s * (0.03 + (dent if abs(q) < 0.5 else 0)), 0.03 + high * (q + 1) / 2) for q in (1, 0.45, -0.45, -1)])
        out.append(rooms.loft(rows, m, True, True, name="Arm"))
        for k in range(4):  # Teeth.
            out.append(soft_box(long - 0.40 + k * 0.10, long - 0.35 + k * 0.10, s * 0.36 - 0.06 * (s > 0), s * 0.36 + 0.06 * (s < 0), 0.06, 0.32, m, 0.012, 2, "Tooth"))
    out.append(kit.cylinder(0.11, 0.0, 0.40, chrome(), (0.06, 0), 24, bevel=0.02, name="Pin"))
    ring = [(-0.28 + math.cos(a) * 0.26, math.sin(a) * 0.20, 0.06) for a in np.linspace(0, TAU, 28, endpoint=False)]
    return at(out + [tubes([ring], 0.028, chrome(), 8, True, "Ring")], -long / 2, 0, 0)


def dish_card():
    """The dish of the day on a card of 10.5 x 14.8 cm, in a block of beech."""
    w, h = my("dish card")
    wood = real.veneer("#c99b63", 0, 2.5)
    out = [soft_box(-1.1, 1.1, -0.40, 0.40, 0, 0.46, wood, 0.05, 4, "Block"), kit.box(-1.06, 1.06, -0.05, 0.03, 0.44, 0.464, dark("#3b2a1a"), 0, name="Slot")]
    return out + at(sign(w, h, "dish", bend=0.05, thick=0.018, rough=0.35), 0, 0, 0.36 + h / 2, tilt=-9)


def pillar(w=2.1, d=2.7, h=13.0):
    """Where the dining room ends: a tiled pillar with steel on its corners. Its front is Y = 0. Behind it the far wall changes."""
    t, guard, g = 1.9, 0.30, brushed("#bcb7ac", "Z", 0.3)
    out = [kit.box(0.02, w - 0.02, 0.03, d, 0, h, grout(), 0, name="Core")]
    rows = np.arange(0, h, t)
    out.append(tiles([(guard, a, w - guard, min(a + t, h)) for a in rows], tile(), seed=3))
    side = [tiles([(a, z, a + t, min(z + t, h)) for z in rows for a in (guard, guard + t)], tile(), seed=5)]
    turned(side, Matrix.Translation((w, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    out += side
    other = [tiles([(-a - t, z, -a, min(z + t, h)) for z in rows for a in (guard, guard + t)], tile(), seed=6)]
    out += turned(other, Matrix.Rotation(-math.pi / 2, 4, "Z"))
    for x, s in ((0, 1), (w, -1)):
        out.append(soft_box(min(x, x + s * (guard + 0.02)), max(x, x + s * (guard + 0.02)), -0.075, -0.02, 0, h, g, 0.02, 2, "Guard"))
        out.append(soft_box(min(x - s * 0.075, x - s * 0.02), max(x - s * 0.075, x - s * 0.02), -0.075, guard, 0, h, g, 0.02, 2, "Guard"))
        for z in np.arange(1.3, h, 2.6):
            out += at(screw(0.05), x + s * 0.17, -0.075, z, tilt=90)
    # An enamelled sign, 8.5 cm wide.
    teal, pale = Mat("Enamel", "#2f6e78", "Gloss", 0.16).mottle(0.04, 3), Mat("EnamelWhite", "#f2eee2", "Gloss", 0.2)
    plate = [art.loft(1.46, 0.90, 0.12, [(0, -0.01), (0, 0.02), (0.02, 0.035)], pale, n=6, name="Plaque"), art.loft(1.34, 0.78, 0.08, [(0, 0.03), (0, 0.040)], teal, n=6, name="Plaque")]
    out += at(at(plate, tilt=90) + [text("KITCHEN", 0.29, pale, (0, -0.043, 0.12), depth=0.002), text("STAFF ONLY", 0.165, pale, (0, -0.043, -0.19), depth=0.002)], w / 2, -0.06, 5.55)
    for sx in (-1, 1):
        out += at(screw(0.04), w / 2 + sx * 0.66, -0.088, 5.55, tilt=90)
    return out + smear(1.1, 0.35, smudge("#5b4f3e", 31, much=0.5), w / 2, -0.07, 3.3, 8)


# ---- the far wall ------------------------------------------------------------------------------------------------------

def hanging(things, x0, x1, z):
    """A steel rail on the wall with everything that hangs from it. things: (x, what, how long its hook is)"""
    y, out = -0.75, [kit.cylinder(0.11, x0, x1, chrome(), (-0.75, z), 20, bevel=0.03, axis="X", name="WallRail")]
    for x in (x0 + 0.5, (x0 + x1) / 2, x1 - 0.5):
        out += [soft_box(x - 0.2, x + 0.2, -0.05, 0.1, z - 0.3, z + 0.3, chrome(), 0.04, 3, "Mount"), kit.cylinder(0.08, -0.72, 0, chrome(), (x, z), 16, axis="Y", bevel=0.01, name="Arm")]
    for i, (x, make, swing) in enumerate(things):
        hook = [(x, y + math.sin(a) * 0.15, z + math.cos(a) * 0.15) for a in np.linspace(-2.4, 1.5, 12)] + [(x, y + 0.13, z - 0.3), (x, y + 0.02, z - 0.55), (x, y - 0.08, z - 0.5)]
        out.append(tubes([hook], 0.032, chrome(), 8, name="Hook"))
        out += at(make(), x, y - 0.02, z - 0.28, roll=swing)
    return out


def range_guard(x0, x1, high=2.5):
    """The back of a steel range: a panel with slits that stands up behind the burners, 12.5 cm high, and the maker's plate."""
    m, out = clean_steel("#b8b3a8", "X", 0.3), []
    out.append(soft_box(x0, x1, -0.9, 0, -1, high, m, 0.07, 4, "RangeBack"))
    out.append(soft_box(x0 - 0.04, x1 + 0.04, -1.15, 0, high - 0.05, high + 0.10, m, 0.04, 4, "RangeShelf"))
    n = 5
    for i in range(n):
        a = x0 + 0.8 + (x1 - x0 - 1.6) * i / n
        for k in range(3):
            out += at(_louvre(a + 0.15, a + (x1 - x0 - 1.6) / n - 0.15, 0.0, m, 0.15, 0.07, 0.06), 0, -0.9, 1.25 + k * 0.28)
    plate = at([art.loft(1.9, 0.56, 0.06, [(0, 0), (0, 0.02), (0.015, 0.03)], steel("#d6d1c6", 0.3), n=4, name="MakersPlate")], tilt=90) + [text("HEARTHWELL", 0.25, ink("#8c2f22"), (0, -0.034, 0.0), depth=0.002)]
    return out + at(plate, (x0 + x1) / 2, -0.9, 0.72)


def covered_pot(r=2.8, h=4.6, lid=True):
    """A pot on the range, with its lid or with soup in it."""
    m = clean_steel("#bfbab0", "X", 0.26)
    prof = [(0, 0), (r - 0.1, 0), (r, 0.12), (r, h - 0.1), (r + 0.06, h - 0.06), (r + 0.05, h), (r - 0.03, h - 0.02), (r - 0.05, h - 0.6), (0, h - 0.6)]
    out = [lathe(prof, m, sides=96, name="RangePot")]
    for a in (-55, 125):
        arm = curve([(-0.6, 0, 0), (-0.58, -0.35, 0.02), (0, -0.55, 0.04), (0.58, -0.35, 0.02), (0.6, 0, 0)], 6)
        out += at(at([pipe(arm, 0.10, chrome(), 12, 1.0, "Grip")], 0, -r, h * 0.72), turn=a)
    if lid:
        out.append(lathe([(r + 0.10, h - 0.02), (r + 0.11, h + 0.03), (r + 0.02, h + 0.06), (r * 0.8, h + 0.20), (r * 0.4, h + 0.38), (0.2, h + 0.44), (0.14, h + 0.5), (0.14, h + 0.62), (0.36, h + 0.68), (0.40, h + 0.78), (0.30, h + 0.86), (0, h + 0.88)], m, sides=96, name="Lid"))
    else:
        out.append(toned(lathe([(0, h - 0.5), (r - 0.05, h - 0.5)], food("Soup", "#c4561f", 0.12, 0.9), sides=48, name="Soup"), "#c4561f"))
    return out


def wall(width):
    """The kitchen behind the line: cream tiles of 10 cm, spoons, sieves and pans on two rails, a range with pots, and the warm light of the lamps.

    Only what is less than 6 units above its floor line is ever seen, so the rails hang low enough that the business end of everything is down there.
    """
    t = my("wall tile")[0]
    kit.box(-4, width + 4, 0.0, 0.4, -4, 14, grout(), 0, name="Bed")
    n = int((width + 8) / t)
    tiles([(-4 + i * t, -4 + j * t + 0.6, -4 + (i + 1) * t, -4 + (j + 1) * t + 0.6) for i in range(n) for j in range(9)], tile(), vary=0.06)
    # The worktop below the wall, bent up at the back.
    top = clean_steel("#bdb8ae", "X", 0.27)
    kit.box(-4, width + 4, -14, 0, -0.5, 0.0, top, 0, name="Worktop")
    strip([(-0.9, 0.0), (-0.45, 0.02), (-0.30, 0.10), (-0.24, 0.28), (-0.22, 0.95), (-0.18, 1.02), (-0.08, 1.04), (0.0, 1.04)], -4, width + 4, top, "Upstand", 10)
    hanging([(4.3, ladle, 1), (6.4, turner, -2), (8.4, ladle, 0), (10.5, skimmer, 2), (12.6, spoon, -1), (14.4, whisk, 1)], 3.0, 15.6, 7.9)
    at(sign(3.3, 2.2, "wash", thick=0.03, rough=0.5), 22.2, -0.09, 3.9)
    a, b = 24.4, 34.2
    range_guard(a, b)
    at(covered_pot(2.7, 4.3), 27.6, -3.9, 0.1, turn=14)
    at(covered_pot(2.0, 3.0, False), 32.2, -3.3, 0.1, turn=-20)
    hanging([(35.6, skillet, 1), (38.4, ladle, -1), (40.9, lambda: skillet("#a9a399"), 0)], 34.6, 42.6, 9.6)
    # The lamps hang above the picture, and their light falls down the tiles.
    for x in (9.0, 19.5, 27.5, 36.8):
        l = bpy.data.lights.new("KitchenLamp", "SPOT")
        l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = 1500, srgb("#ffbf73"), math.radians(105), 0.9, 0.45
        o = bpy.data.objects.new("KitchenLamp", l)
        bpy.context.scene.collection.objects.link(o)
        o.location = (x, -2.6, 9.4)
        o.rotation_euler = (math.radians(14), 0, 0)


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    line = lambda: at(counter(), 0, 0, TOP)
    for name, a, b in (("ServingCounterA", LEFT, 80.6), ("ServingCounterB", 80.6, 91.3), ("ServingCounterC", 91.3, SLIDE)):
        lv.part(name, a, b, line, share="serving", shape=lambda a=a, b=b: at(counter_shape(a, b + 0.06 * (b == SLIDE)), 0, 0, TOP), sides=False)
        lv.part(name.replace("Counter", "Rails"), a, b, lambda: at(rails(LEFT + 0.35, SLIDE - 0.25), 0, 0, TOP), share="servingrails", shape=lambda a=a, b=b: at(rails_shape(a, b), 0, 0, TOP), sides=a == LEFT or b == SLIDE)
    lv.part("ServingEnd", LEFT - 0.05, LEFT + 0.2, lambda: at(counter_end(), 0, 0, TOP))
    lv.part("TrayChute", SLIDE, RIGHT + 0.3, slide, shape=slide_shape)

    def put(name, make, x, y, turn=0.0, half=2.0, z=TOP, clear=False, **k):
        lv.part(name, x - half, x + half, lambda: at(make(), x, y, z, turn), "set", y, origin=(x, y, z), clear=clear, **k)
    put("ServingPillar", lambda: at(pillar(), -1.05), 69.43, 6.95, half=1.1, z=1.0)
    put("ServingPot", stock_pot, 73.275, 9.3, half=2.9)
    put("ServingTongs", tongs, 71.95, 5.97, half=2.9, turn=-1.5)
    put("ServingBottle", squeeze_bottle, 75.33, 6.4, half=0.7)
    for i, x in enumerate(LAMPS):
        put("ServingLamp%d" % (i + 1), heat_lamp, x, 7.55, half=2.1, z=TOP + 4.6)
    put("ServingCard", dish_card, 99.25, 6.12, half=1.2, turn=4)
    put("ServingPlates", plates, 101.65, 8.86, half=2.7)
    put("ServingBowls", bowls, 105.95, 8.1, half=1.6)


BLOCKS = {"SneezeGuard": lambda b: (lambda: sneeze_guard(b["x1"] - b["x0"], b["top0"] - TOP), 0.0)}
