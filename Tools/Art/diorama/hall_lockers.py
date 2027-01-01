"""Zone 3 of the hallway: a row of open steel lockers, and the big red art portfolio that leads down to the hallway floor.

Six lockers of 30 cm stand in a row from X 62 to 98. Their fronts are cut away, and so is the wall between each two of them,
which has left its folded edge. They are 180 cm high, so heroes only see the lowest sixth, and whatever big thing stands or
hangs in there runs off the top of the screen. Below their feet are the flaps of a row of boxes for shoes. See hallway.py for
what every zone offers. The pictures that stick to the walls, and the map of how worn the paint is, come from
drawings_hall_lockers.py. Sizes are in units of 5 cm like everywhere; cm() is used where a real measure says more.
"""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit
from kit import Mat, lathe, mesh, move
from real import at, cached, card, cm, crayon, ink, linen, paper, pencil, plastic, rubber, shade, size, soft_box as _soft_box, steel
from things_cubby import _edges, _maths, _mix, _range, letters, plaque
from things_sill import bits, rounded, tubes

DRAWINGS = Path(__file__).resolve().parent / "drawings/hall"
LEFT, RIGHT, FLOOR, BAY, ONE = 62.0, 98.0, 3.4, 12.0, 6.0  # Two lockers make a bay, and every bay is one picture.
FRONT, BACK, WALL = -0.6, 6.2, 9.4  # The lip of the locker floor, the steel the magnets stick to, and where the far wall stands.
HIGH = 7.6  # How much of the lockers is built, from their floor up. The camera never sees more.
RIVET = cm(0.4)  # Half as wide as the head of a rivet.
BLUE, PALE = "#4b5f6d", "#566a77"
RED, YELLOW, GREEN, NAVY = "#c0211d", "#e3ab1c", "#1f7a45", "#2c4f7c"


def soft_box(*a, **k):
    """Like the one of real.py. Without rounded edges its sides are simply flat, or print and paper would seem bent in the light."""
    o = _soft_box(*a, **k)
    if not o.modifiers:
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
    return o


# ---- materials ---------------------------------------------------------------------------------------------------------

def _wear(m, wide=16.0):
    """Scratches, chips and dull spots, each from 0 to 1. They follow the place in the world, so nothing repeats from part to part."""
    c, q, t, s = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeMapping"), m.node("ShaderNodeTexImage", projection="BOX", projection_blend=0.05), m.node("ShaderNodeSeparateColor")
    q.inputs["Scale"].default_value = (1 / wide,) * 3
    t.image = bpy.data.images.load(str(DRAWINGS / "lockers_wear.jpg"), check_existing=True)
    t.image.colorspace_settings.name = "Non-Color"
    m.link(c.outputs["Object"], q.inputs[0])
    m.link(q.outputs[0], t.inputs[0])
    m.link(t.outputs[0], s.inputs[0])
    return s.outputs[0], s.outputs[1], s.outputs[2]


@cached
def enamel(color=BLUE, used=1.0):
    """Stove enamel on sheet steel: a little orange peel, not quite flat, rubbed through on the edges. used: how hard its life was."""
    m = Mat("Enamel%s%.1f" % (color, used), color, "Satin", 0.4)
    cut, chip, dull = _wear(m)
    cut, chip = _maths(m, "MULTIPLY", cut, min(1, used)), _maths(m, "MULTIPLY", chip, min(1, used))
    base = _mix(m, _range(m, m.noise((1, 1, 1), 0.45, 3, 0.55), 0.3, 0.7), shade(color, -0.09), shade(color, 0.05))
    base = _mix(m, _maths(m, "MULTIPLY", dull, 0.26 * used), base, "#8b9aa2")
    rust = _mix(m, _range(m, m.noise((1, 1, 1), 14, 4, 0.7), 0.35, 0.65), "#3b2c25", "#6b584b")
    edge = _maths(m, "MULTIPLY", _edges(m, 0.03 if used < 1.2 else 0.09), _range(m, m.noise((1, 1, 1), 3.2, 8, 0.78), 0.56 - 0.14 * (used - 0.6), 0.63 - 0.14 * (used - 0.6), 0.0, 0.95))
    base = _mix(m, _maths(m, "MULTIPLY", _edges(m, 0.05), 0.20), base, "#a9b6bd")
    base = _mix(m, edge, base, _mix(m, _range(m, m.noise((1, 1, 1), 9, 3), 0.42, 0.58), "#a7a7a2", rust))
    base = _mix(m, _maths(m, "MULTIPLY", cut, 0.8), base, "#c3c6c6")
    m.paint(_mix(m, chip, base, rust))
    m.link(_maths(m, "MULTIPLY", _maths(m, "MAXIMUM", cut, edge), 0.6), m.b.inputs["Metallic"])
    m.link(_maths(m, "ADD", _range(m, dull, 0, 1, 0.33, 0.56), _maths(m, "MULTIPLY", chip, 0.3)), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 0.55, 2), 0.35, 0.05)
    m.bump(m.noise((1, 1, 1), 38, 2), 0.05, 0.004)
    return m.bump(_maths(m, "MULTIPLY", chip, -1.0), 0.5, 0.012)


@cached
def vinyl(color, used=1.0):
    """The plastic skin of a ring binder: a fine grain, dull where hands hold it, pale along its edges."""
    m = Mat("Vinyl%s%.1f" % (color, used), color, "Satin", 0.42)
    m.b.inputs["Specular IOR Level"].default_value = 0.42
    cut, _, dull = _wear(m, 9.0)
    soft = m.noise((1, 1, 1), 0.8, 4, 0.6)
    base = _mix(m, _range(m, soft, 0.3, 0.7), shade(color, -0.10), shade(color, 0.04))
    base = _mix(m, _maths(m, "MULTIPLY", dull, 0.09 * used), base, shade(color, 0.45))
    base = _mix(m, _maths(m, "MULTIPLY", cut, 0.5 * used), base, shade(color, 0.6))
    m.paint(_mix(m, _maths(m, "MULTIPLY", _edges(m, 0.03), _range(m, m.noise((1, 1, 1), 6, 5, 0.7), 0.4, 0.65, 0.05, 0.5)), base, shade(color, 0.5)))
    m.link(_range(m, dull, 0, 1, 0.36, 0.58), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 0.9, 2), 0.25, 0.03)
    return m.bump(m.noise((1, 1, 1), 46, 3, 0.6), 0.10, 0.005)


@cached
def drawn(name, rough=0.6, glow=0.0):
    """One of the drawings, over the whole of a thing that carries its own places in it."""
    m = Mat("Drawn" + name, "#ffffff", "Satin", rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / ("lockers_%s.jpg" % name)), check_existing=True)
    m.link(m.node("ShaderNodeUVMap").outputs[0], t.inputs[0])
    m.paint(t.outputs[0])
    if glow:
        m.color.default_value = (0, 0, 0, 1)
        m.t.links.remove(m.color.links[0])
        m.link(t.outputs[0], m.b.inputs["Emission Color"])
        m.b.inputs["Emission Strength"].default_value = glow
    return m


@cached
def marbled(color):
    """The printed paper on the covers of an art portfolio: veins and clouds of the same red, scuffed where it was carried."""
    m = Mat("Marbled" + color, color, "Satin", 0.55)
    _, _, dull = _wear(m, 11.0)
    cloud = m.noise((1, 1, 1), 1.9, 7, 0.68, 1.6)
    vein = _maths(m, "ABSOLUTE", _maths(m, "SUBTRACT", m.noise((1, 1, 1), 2.6, 6, 0.62, 2.2), 0.5), 0)
    base = _mix(m, _range(m, cloud, 0.34, 0.66), shade(color, -0.32), shade(color, 0.05))
    base = _mix(m, _range(m, vein, 0.0, 0.035, 0.55, 0.0), base, shade(color, -0.55))
    base = _mix(m, _maths(m, "MULTIPLY", dull, 0.16), base, shade(color, 0.5))
    m.paint(_mix(m, _maths(m, "MULTIPLY", _edges(m, 0.03), _range(m, m.noise((1, 1, 1), 6, 5, 0.7), 0.4, 0.62, 0.05, 0.8)), base, "#d9a79a"))
    m.link(_range(m, dull, 0, 1, 0.45, 0.68), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 0.5, 2), 0.25, 0.04)
    return m.bump(m.noise((1, 1, 1), 40, 4, 0.65), 0.10, 0.005)


dark = cached(lambda: Mat("LockerDark", "#171c20", "Matte", 0.9))


# ---- steel shapes ------------------------------------------------------------------------------------------------------

def fold(path, x0, x1, mat, thick=0.05, name="Fold"):
    """Sheet steel bent along (y, z), and as long as from x0 to x1. The path is its outside, from the back over the top to the front."""
    p = [Vector(q) for q in path]
    off = []
    for i, q in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        off.append(q - Vector((t.y, -t.x)) * thick)
    ring = p + off[::-1]
    n, steps = len(ring), max(1, round((x1 - x0) / 2))
    v = [(x0 + (x1 - x0) * i / steps, y, z) for i in range(steps + 1) for y, z in ring]
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(steps) for k in range(n)]
    m = len(p)
    f += [(a + i, a + i + 1, a + n - 2 - i, a + n - 1 - i) for a in (0, steps * n) for i in range(m - 1)]
    o = mesh(name, v, f, mat)
    o.modifiers.new("Flat", "WEIGHTED_NORMAL")
    o.data.set_sharp_from_angle(angle=math.radians(35))
    return o


def domes(places, r, high, mat, sides=12, name="Rivets"):
    """Heads of rivets: (x, y, z) of each, looking at the player."""
    v, f = [], []
    for x, y, z in places:
        a = len(v)
        for q, h in ((1.0, 0), (0.92, 0.45), (0.68, 0.82), (0.32, 0.98)):
            v += [(x + math.cos(t) * r * q, y - high * h, z + math.sin(t) * r * q) for t in np.arange(sides) / sides * math.tau]
        f += [(a + k * sides + i, a + k * sides + (i + 1) % sides, a + k * sides + sides + (i + 1) % sides, a + k * sides + sides + i) for k in range(3) for i in range(sides)]
        f.append(tuple(range(a + 3 * sides, a + 4 * sides)))
    return mesh(name, v, f, mat)


def louvres(places, mat, wide=cm(15), high=cm(1.0), out=cm(0.7)):
    """Air slots pressed out of the sheet: (x, y, z) of the middle of each. The opening is underneath."""
    nu, nv, v, f, w, g = 30, 6, [], [], [], []
    for x, y, z in places:
        a = len(v)
        for i in range(nu + 1):
            u = (1 - math.cos(i / nu * math.pi)) / 2  # Closer together at the ends, where they are round.
            e = math.sin(min(1, min(u, 1 - u) * wide / 0.18) * math.pi / 2)
            for j in range(nv + 1):
                t = j / nv
                v.append((x + (u - 0.5) * wide, y - 0.003 - out * e * math.sin(t * 0.86 * math.pi / 2) ** 1.25, z + high * (0.5 - t) + 0.02 * (1 - e) * (t - 0.5)))
        f += [(a + i * (nv + 1) + j, a + (i + 1) * (nv + 1) + j, a + (i + 1) * (nv + 1) + j + 1, a + i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
        b = len(w)
        for i in range(nu + 1):
            q = v[a + i * (nv + 1) + nv]
            e = min(1, min(i, nu - i) / 5)
            w += [(q[0], q[1] + 0.004, q[2]), (q[0], y - 0.0015, q[2] - 0.13 * e)]  # Seen from above, the lip would hide the opening. So the shade under it reaches a little further down.
        g += [(b + 2 * i, b + 2 * i + 2, b + 2 * i + 3, b + 2 * i + 1) for i in range(nu)]
    return [mesh("Louvre", v, f, mat), mesh("Slot", w, g, Mat("LouvreShade", "#1e272d", "Matte", 0.9), smooth=False)]


def latch(x, y, z):
    """A cup of stainless steel let into the door, with the lever and the eye for a padlock."""
    s, (w, _, h) = steel("#8f989d", 0.36), size("locker handle")
    out = [plaque(x - w / 2, x + w / 2, z - h / 2, z + h / 2, y, y - 0.035, 0.16, 0.02, s), plaque(x - 0.40, x + 0.40, z - 0.98, z + 0.84, y - 0.03, y - 0.04, 0.12, 0.004, dark())]
    out += [plaque(x - 0.17, x + 0.17, z - 0.62, z + 0.56, y - 0.035, y - 0.22, 0.07, 0.04, s), soft_box(x - 0.035, x + 0.035, y - 0.42, y - 0.20, z - 0.30, z + 0.10, s, 0.02)]
    return out + [domes([(x, y - 0.035, z + e * 1.19) for e in (-1, 1)], cm(0.35), 0.03, s, 16)]


def plate(x, y, z, words):
    """The number of a locker, 5 x 2 cm of brushed steel."""
    w, h = cm(5), cm(2)
    return [plaque(x - w / 2, x + w / 2, z - h / 2, z + h / 2, y, y - 0.02, 0.03, 0.008, steel("#99a2a6", 0.42))] + move([letters(words, cm(1.0), ink("#23282c"), "Arial Bold.ttf", 0.001)], (x, y - 0.0215, z), tilt=90) + [domes([(x + e * 0.43, y - 0.02, z) for e in (-1, 1)], cm(0.15), 0.012, steel())]


def hinge(x, y, z, high=cm(6)):
    """Two leaves and a pin with its knuckles."""
    m = enamel("#6d828f")
    out = [soft_box(x - 0.26, x + 0.26, y - 0.02, y + 0.02, z - high / 2, z + high / 2, m, 0.01)]
    n = 5
    out += [kit.cylinder(cm(0.35), z - high / 2 + high * i / n + 0.006, z - high / 2 + high * (i + 1) / n - 0.006, m, (x, y - 0.06), 16, bevel=0.01, name="Knuckle") for i in range(n)]
    return out + [domes([(x + e * 0.17, y - 0.02, z + k * high * 0.33) for e in (-1, 1) for k in (-1, 1)], cm(0.3), 0.022, steel("#8d979b"), 12, "HingeRivets")]


def swung(w, h, slots):
    """An open door from inside: a pan with its rim towards the player. Its hinge is at X = 0 and it reaches to X = w, from Z = 0 to h. slots: how high its louvres are."""
    m = enamel(PALE)
    out = [soft_box(0.02, w - 0.02, 0, 0.05, 0.02, h - 0.02, m, 0.012, 2, "Pan")]
    rim = cm(1.6)
    for a, b, c, d in ((0, w, 0, rim), (0, rim, rim - 0.01, h), (w - rim, w, rim - 0.01, h)):
        out.append(soft_box(a, b, -cm(1.1), 0.05, c, d, m, 0.025, 3, "Rim"))
    out += louvres([(w / 2, 0, z) for z in slots], m)
    return out + [o for z in (1.2, 6.6) for o in hinge(0.02, -cm(1.1), z)]


# ---- what the children stuck on ----------------------------------------------------------------------------------------

def sheet(name, w, h, curl=0.05, rough=0.55):
    """A photo or a sheet, its middle at the origin, held near its top, its lower corners coming off the wall."""
    n, v = 10, []
    for i in range(n + 1):
        for j in range(n + 1):
            x, z = (i / n - 0.5), (j / n - 0.5)
            v.append((x * w, -0.006 - curl * (max(0, 0.35 - z) ** 2) * (0.6 + 1.8 * abs(x) + 0.5 * x), z * h))
    o = mesh("Sheet", v, [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1) for i in range(n) for j in range(n)], drawn(name, rough))
    layer = o.data.uv_layers.new(name="UVMap")
    for l in o.data.loops:
        p = o.data.vertices[l.vertex_index].co
        layer.data[l.index].uv = (p.x / w + 0.5, p.z / h + 0.5)
    o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.006
    return o


def button(x, y, z, color):
    """A round magnet of 2.5 cm."""
    r, k = (q / (2 - i) for i, q in enumerate(size("round magnet")))
    o = lathe([(0, k), (r * 0.60, k * 0.98), (r * 0.86, k * 0.88), (r * 0.97, k * 0.66), (r, k * 0.4), (r * 0.98, 0), (0, 0)], plastic(color, 0.22), sides=36, name="Button")
    return move([o], (x, y, z), tilt=90)


def stuck(name, x, z, color, turn=0, y=BACK, like="instant photo", curl=0.10):
    """A photo, or whatever it is like, with its magnet on the back wall."""
    w, h = size(like)
    a = math.radians(turn)
    return at([sheet(name, w, h, curl)], x, y, z, roll=turn) + button(x + math.sin(a) * h * 0.42, y - 0.012, z + math.cos(a) * h * 0.42, color)


def mirror():
    """A locker mirror with a rim of bright steel. Its foot is Z = 0."""
    w, d, h = size("locker mirror")
    y, edge = -d, cm(0.5)
    out = [plaque(-w / 2, w / 2, 0, h, 0, y, 0.20, 0.03, steel("#c9c8c4", 0.22)), plaque(-w / 2 + edge - 0.02, w / 2 - edge + 0.02, edge - 0.02, h - edge + 0.02, y + 0.004, y - 0.002, 0.14, 0.002, dark())]
    g = plaque(-w / 2 + edge, w / 2 - edge, edge, h - edge, y, y - 0.006, 0.13, 0.004, drawn("mirror", 0.1, 0.72))
    layer = g.data.uv_layers.new(name="UVMap")
    for l in g.data.loops:
        p = g.data.vertices[l.vertex_index].co
        layer.data[l.index].uv = (p.x / (w - 2 * edge) + 0.5, (p.z - edge) / (h - 2 * edge))
    return out + [g]


def paperclip():
    """A paper clip lying on Z = 0 along X, 4.6 cm long."""
    long, w = size("paperclip")
    r, t = w / 2, cm(0.055)
    bend = lambda x, y, q, a, b: [(x + math.cos(k) * q, y + math.sin(k) * q, t) for k in np.radians(np.linspace(a, b, 9))]
    a = long / 2
    path = [(a * 0.45, r - t, t)] + bend(-a + r, 0, r - t, 90, 270) + bend(a - r * 0.9, -r * 0.1, r * 0.9 - t, -90, 90) + bend(-a + r * 1.9, 0.0, r * 0.68, 90, 270) + [(a * 0.35, -r * 0.68, t * 1.6)]
    return [tubes([path], t, steel("#cfcdc6", 0.2), 8, name="PaperClip")]


def padlock():
    """A combination lock for a locker: a dial of 4 cm on a body of steel. Its foot is Z = 0 and its back Y = 0."""
    r, t = cm(2.4), cm(1.9)
    s = steel("#b9b9b6", 0.24)
    out = move([lathe([(0, t), (r * 0.90, t), (r * 0.97, t - 0.03), (r, t - 0.09), (r, 0.07), (r * 0.95, 0), (0, 0)], s, sides=56, name="LockBody")], (0, 0, r), tilt=90)
    out.append(tubes([[(-cm(1.3), -t / 2, r * 1.5)] + [(x, -t / 2, z) for x, z in ((cm(1.3) * math.cos(q), r * 1.5 + cm(2.2) + cm(1.3) * math.sin(q)) for q in np.linspace(math.pi, 0, 17))] + [(cm(1.3), -t / 2, r * 1.5)]], cm(0.35), s, 14, name="Shackle"))
    d = cm(1.95)
    out += move([lathe([(0, 0.02), (d * 0.97, 0.02), (d, 0.01), (d, 0), (0, 0)], Mat("LockDial", "#16181b", "Satin", 0.35), sides=56, name="Dial"), lathe([(0, 0.13), (cm(0.75), 0.13), (cm(0.85), 0.11), (cm(0.95), 0.02), (0, 0.02)], Mat("LockKnob", "#22252a", "Satin", 0.4), sides=30, name="Knob")], (0, -t, r), tilt=90)
    white = ink("#eeebe2")
    for i in range(40):
        q = i / 40 * math.tau
        long = cm(0.45 if i % 5 == 0 else 0.25)
        out += at([soft_box(-0.005, 0.005, -0.0225, -0.0205, d * 0.95 - long, d * 0.95, white, 0, name="Tick")], 0, -t, r, roll=math.degrees(q))
        if i % 5 == 0:
            out += move([letters(str(i), cm(0.32), white, "Arial Bold.ttf", 0.0005, fine=2)], (math.sin(q) * d * 0.60, -t - 0.0215, r + math.cos(q) * d * 0.60), tilt=90)
    return out


# ---- files, planners and the portfolio ---------------------------------------------------------------------------------

def lying(long, high, deep, color, words, seed=1, band="#3a6ea5"):
    """A ring binder lying flat with its back to the player, its middle at X = 0 and its back at Y = 0. deep: how much of it is built."""
    rng = random.Random(seed)
    path = rounded([(deep, high), (0, high), (0, 0), (deep, 0)], high * 0.12, 5)
    out = [fold(path, -long / 2, long / 2, vinyl(color), cm(0.25), "Case")]
    # The pages: many thin packs, none of them quite as long as the others.
    z, n = 0.06, 12
    for i in range(n):
        t, a = (high - 0.12) / n, rng.uniform(0.13, 0.19)
        out.append(soft_box(-long / 2 + a, long / 2 - rng.uniform(0.13, 0.19), 0.30, deep - 0.05, z, z + t * 0.93, paper(("#efe8d8", "#f5f0e4", "#e8dfcb")[i % 3]), 0, name="Pages"))
        z += t
    # The label on the back, 10 x 1.9 cm, in the middle of its clear pocket.
    y, mid, w, h = -0.001, high / 2, cm(10), cm(1.9)
    a = -long * 0.5 + 0.75
    label = [plaque(a - 0.04, a + w + 0.04, mid - h / 2 - 0.03, mid + h / 2 + 0.03, y, y - 0.004, 0.03, 0.002, vinyl(shade(color, 0.12))), plaque(a, a + w, mid - h / 2, mid + h / 2, y, y - 0.008, 0.02, 0.003, paper("#f1ecdf"))]
    label += [soft_box(a + 0.03, a + 0.15, y - 0.0095, y - 0.004, mid - h / 2 + 0.02, mid + h / 2 - 0.02, ink(band), 0, name="Band")]
    label += [soft_box(a + w - 0.46, a + w - 0.07, y - 0.0095, y - 0.004, mid + k * 0.085, mid + k * 0.085 + 0.006, ink("#8c8c8a"), 0, name="Line") for k in (-1, 0, 1)]
    text = letters(words, cm(0.85), ink("#2f3640"), "Arial Bold.ttf", 0.0005, fine=2)
    out += label + move([text], (a + 0.23 + text.dimensions.x / 2, y - 0.0095, mid), tilt=90)
    return out + [domes([(x, y, mid) for x in (-long * 0.5 + 0.33, long * 0.5 - 0.33)], RIVET, 0.03, steel("#c4c2bb"), 14)]


def standing(color, title):
    """A full ring binder that stands with its cover to the player, its back at Y = 0 and its foot on Z = 0."""
    w, t, h = size("ring binder")
    m, b = vinyl(color), cm(0.28)
    out = [soft_box(-w / 2, w / 2, y, y + b, 0, h, m, 0.022, 3, "Cover") for y in (-t, -b)] + [soft_box(-w / 2, -w / 2 + b, -t, 0, 0, h, m, 0.022, 3, "Spine")]
    rng = random.Random(6)
    for i in range(16):  # The pages are a little lower than the covers, and no pack is quite in line.
        y = -t + b + 0.02 + (t - 2 * b - 0.04) * i / 16
        out.append(soft_box(-w / 2 + 0.3, w / 2 - rng.uniform(0.16, 0.24), y, y + 0.020, 0.10, h - 0.16, paper(("#f1ead9", "#f7f2e6", "#e6dcc8")[i % 3]), 0, name="Pages"))
    out += [soft_box(-w / 2 + x, -w / 2 + x + 0.03, -t - 0.002, -t + 0.02, 0.02, h - 0.02, vinyl(shade(color, -0.35)), 0, name="Groove") for x in (0.52, 0.66)]
    # A label of 10 x 7 cm that somebody wrote on.
    x, z = 0.35, 3.1
    a, c = cm(10) / 2, cm(7) / 2
    out += [plaque(x - a, x + a, z - c, z + c, -t, -t - 0.006, 0.05, 0.002, paper("#f1ecdf")), soft_box(x - a + 0.03, x + a - 0.03, -t - 0.008, -t - 0.004, z + c - 0.34, z + c - 0.03, ink("#2d5b8c"), 0, name="Band")]
    out += [soft_box(x - a + 0.16, x + a - 0.16, -t - 0.008, -t - 0.004, z + k, z + k + 0.007, ink("#9aa0a4"), 0, name="Line") for k in (-0.10, -0.48)]
    out += move([letters(title[0], cm(0.9), paper("#f6f1e2"), "Arial Rounded Bold.ttf", 0.0005)], (x, -t - 0.0085, z + c - 0.185), tilt=90)
    for words, k in ((title[1], 0.03), (title[2], -0.35)):
        out += move([letters(words, cm(1.1), ink("#2b2f3c"), "Bradley Hand Bold.ttf", 0.0005)], (x - 0.1, -t - 0.0085, z + k), tilt=90)
    # Two stickers, of 3 and of 4 cm.
    out += at([star("#c8402f")], 1.75, -t - 0.001, 1.15, tilt=90)
    face = [lathe([(0, 0.004), (cm(2), 0.004), (cm(2), 0), (0, 0)], Mat("StickerSmile", "#3d83b8", "Satin", 0.35), sides=40, name="Smile")]
    face[0].data.polygons.foreach_set("use_smooth", [False] * len(face[0].data.polygons))
    face += [lathe([(0, 0.0055), (0.045, 0.0055), (0.045, 0)], ink("#f2eee2"), (e * 0.13, 0.10, 0), 16, "Eye") for e in (-1, 1)] + [tubes([[(math.cos(q) * 0.2, math.sin(q) * 0.2, 0.004) for q in np.linspace(math.pi * 1.12, math.pi * 1.88, 12)]], 0.018, ink("#f2eee2"), 6, name="Mouth")]
    return out + move(face, (-0.95, -t - 0.001, 1.0), tilt=90)


def spiral_book(color):
    """An A4 writing pad on a wire spiral, standing with its cover to the player. Its back is at Y = 0 and its foot on Z = 0."""
    w, h, t = cm(21), cm(29.7), cm(0.65)
    cover = card(color)
    out = [soft_box(-w / 2, w / 2, -t, -t + 0.012, 0, h, cover, 0.004, 1, "Cover"), soft_box(-w / 2, w / 2, -0.015, 0, 0, h, card("#9a8a70"), 0.004, 1, "Back")]
    rng = random.Random(3)
    out += [soft_box(-w / 2 + 0.02, w / 2 - rng.uniform(0.01, 0.05), y, y + 0.011, 0.01, h - 0.02, paper("#f4eee0"), 0, name="Pages") for y in np.linspace(-t + 0.016, -0.03, 8)]
    # The wire goes through a row of holes that are 8.5 mm apart.
    step, r = cm(0.85), cm(0.5)
    n = int((h - 0.3) / step)
    out.append(tubes([[(-w / 2 + 0.03 + math.cos(q) * r * 1.0, -t / 2 + math.sin(q) * r, 0.15 + step * q / math.tau) for q in np.linspace(0, n * math.tau, n * 14)]], cm(0.05), steel("#c9c7c0", 0.22), 6, name="Spiral"))
    out.append(domes([(-w / 2 + 0.15, -t + 0.002, 0.15 + step * (i + 0.25)) for i in range(n)], cm(0.2), 0.003, dark(), 10, "Holes"))
    white = ink("#efe9da")
    x, z = 0.15, 2.9
    out.append(plaque(x - 1.3, x + 1.3, z - 0.62, z + 0.62, -t, -t - 0.004, 0.10, 0.002, paper("#efe9da")))
    out += [soft_box(x - 1.1, x + 1.1, -t - 0.006, -t - 0.003, z + k, z + k + 0.006, ink("#8f9598"), 0, name="Line") for k in (-0.35, 0.0)]
    out += move([letters("Science", cm(1.6), ink("#2b2f3c"), "Bradley Hand Bold.ttf", 0.0005)], (x - 0.15, -t - 0.0065, z + 0.19), tilt=90)
    return out + move([letters("80 sheets   A4", cm(0.5), white, "Arial.ttf", 0.0005, fine=2)], (w / 2 - 0.75, -t - 0.001, 0.35), tilt=90)


def leaf(xs, y0, y1, top, thick, mat, bevel=0.0, name="Leaf"):
    """Something flat that follows a slope: at every X of xs it reaches from y0(x) to y1(x), and its upper side is at top(x)."""
    near, far = (q if callable(q) else (lambda x, q=q: q) for q in (y0, y1))
    v = [p for x in xs for p in ((x, near(x), top(x)), (x, far(x), top(x)), (x, far(x), top(x) - thick), (x, near(x), top(x) - thick))]
    n = len(xs)
    f = [(4 * i + k, 4 * i + (k + 1) % 4, 4 * i + 4 + (k + 1) % 4, 4 * i + 4 + k) for i in range(n - 1) for k in range(4)] + [(0, 1, 2, 3), tuple(range(4 * n - 4, 4 * n))]
    o = mesh(name, v, f, mat, bevel, 2)
    o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def planner(rise, run, color, words, down):
    """A hard-cover planner that leans with one end against the shelf. The top of its cover runs from (0, rise) to (run, 0), or the other way round."""
    deep, t, long = size("planner")
    skin, t, b = vinyl(color), t * 0.8, cm(0.22)  # A little thinner than most, so that one does not stumble over its end.
    d = deep / 2
    out = [soft_box(0, long, -d, d, z, z + b, skin, 0.016, 3, "Cover") for z in (-b, -t)] + [soft_box(0, long, d - b, d, -t, 0, skin, 0.016, 3, "Spine")]
    rng = random.Random(4 + down)
    for i in range(9):
        z = -t + b + (t - 2 * b) * i / 9
        out.append(soft_box(0.06, long - 0.06, -d + rng.uniform(0.055, 0.075), d - 0.05, z, z + (t - 2 * b) / 9 * 0.86, paper(("#f4eee0", "#ece3cf")[i % 2]), 0, name="Pages"))
    # An elastic band of 6 mm holds it shut.
    out.append(soft_box(-0.012, long + 0.012, -d + cm(1.0), -d + cm(1.6), -t - 0.012, 0.012, ink("#22252b", 0.85), 0.01, 2, "Elastic"))
    print_ = ink("#f4ecd9" if color == RED else "#3a2f22")
    title = letters(words, cm(1.5), print_, "Arial Rounded Bold.ttf", 0.0008)
    out += move([title], (long / 2, 0.42, 0.001), scale=min(1, 2.35 / title.dimensions.x))
    # Under the title is a box to tick for every day of the week.
    for i in range(7):
        x = long / 2 - 1.05 + 0.35 * i
        out += [soft_box(x - 0.09, x + 0.09, y - 0.008, y + 0.008, 0.0004, 0.0016, print_, 0, name="Tick") for y in (-0.19, -0.01)] + [soft_box(x + e * 0.09 - 0.008, x + e * 0.09 + 0.008, -0.19, -0.01, 0.0004, 0.0016, print_, 0, name="Tick") for e in (-1, 1)]
        out += move([letters("MTWTFSS"[i], cm(0.5), print_, "Arial Rounded Bold.ttf", 0.0008, fine=2)], (x, 0.10, 0.001))
    lean, cut = math.atan2(rise, run), 0.0
    at(out, cut, 0, rise - 0.01, roll=math.degrees(lean)) if down else at(out, run - cut - long * math.cos(lean), 0, rise - 0.01 - long * math.sin(lean), roll=-math.degrees(lean))
    # A ribbon marks the week, and its end lies on the floor.
    foot, way = (run, 1) if down else (0.0, -1)
    s = [(foot + way * (-0.15 + 0.08 * i), 0.35 + 0.05 * math.sin(i * 0.7), max(0.012, 0.09 - 0.03 * i)) for i in range(11)]
    return out + [_ribbon(s, cm(0.6), linen("#1d3f75" if color == RED else "#a3262a", 0.5, "#16305c" if color == RED else "#84191d", 0.25), (0, 1, 0), 0.005)]


def planner_ramp(block):
    """A planner that leans against the shelf. Its high side is where the shelf is. Behind the path it is as deep as it really is."""
    w, rise, down = block["x1"] - block["x0"], abs(block["top1"] - block["top0"]), block["top0"] > block["top1"]
    return lambda: at(planner(rise, w, RED if down else YELLOW, "HOMEWORK", down), -w / 2), size("planner")[0] / 2


def shelf(block):
    """A steel shelf on two layers of ring binders, three in a row. It reaches back to the wall of the lockers."""
    w, d, h = block["x1"] - block["x0"], block["z1"] - block["z0"], block["top0"] - FLOOR
    front, back = -d / 2, BACK - 0.02 - (block["z0"] + block["z1"]) / 2

    def make():
        m = enamel(PALE, 1.3)
        path = rounded([(back, h - 0.1), (back, h), (front, h), (front, h - cm(0.65)), (front + 0.08, h - cm(0.65))], 0.035, 5)
        out = [fold(path, -w / 2, w / 2, m, 0.04, "Shelf")]
        for x in (-w / 2 + 0.03, w / 2 - 0.03):  # Its feet, at both ends.
            out.append(soft_box(x - 0.025, x + 0.025, front + 0.06, back - 0.05, 0, h - 0.05, m, 0.012, name="Foot"))
        # Pushed in by many hands: none quite in line with the one below. The real ones are 26.5 cm deep, and go on where nobody sees them.
        rows = (((GREEN, "MATH"), (RED, "SCIENCE"), (NAVY, "MUSIC")), ((RED, "ENGLISH"), (YELLOW, "ART CLUB"), (GREEN, "READING")))
        long, high, rng = (w - 0.20) / 3, (h - 0.13) / 2, random.Random(8)
        for j, row in enumerate(rows):
            for i, (color, words) in enumerate(row):
                out += at(lying(long - 0.05, high - 0.006, back - front - 0.35, color, words, i * 2 + j, "#c9482f" if color in (NAVY, GREEN) else "#3a6ea5"), (i - 1) * long, front + 0.04 + rng.uniform(0, 0.06), 0.003 + j * high, turn=rng.uniform(-0.5, 0.5))
        return out
    return make, d / 2


def _ribbon(path, wide, mat, flat=(1, 0, 0), thick=0.012):
    """A cloth ribbon along points. flat: across it."""
    a = Vector(flat).normalized() * wide / 2
    v = [Vector(p) + a * e for p in path for e in (-1, 1)]
    o = mesh("Ribbon", v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(path) - 1)], mat)
    o.modifiers.new("Thick", "SOLIDIFY").thickness = thick
    return o


def _smooth(points, n=8):
    """A soft line through points."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        out += [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in np.arange(n) / n]
    return out + [p[-2]]


def portfolio(run, rise, deep):
    """An A3 art portfolio full of drawings that leans against the lockers, its back away from the player.

    The top of its cover runs exactly from (0, rise) to (run, 0), between Y = -deep / 2 and deep / 2. All of it is soft enough to bend
    where it meets the floor, and the sheets have slid down a little.
    """
    rng = random.Random(4)
    red, black, t = marbled("#b8231f"), linen("#24242a", 0.9, "#6d6a68"), cm(0.25)
    y0, y1, slope, full = -deep / 2, deep / 2, rise / run, cm(2.0) / math.cos(math.atan2(rise, run))
    top = lambda x: max(rise - slope * x, t + 0.012)
    low = lambda x: max(rise - full - slope * x, t + 0.002)
    xs = lambda a, b: sorted({*np.linspace(a, b, 24), *(x for x in (run - 0.16, run - 0.02, (rise - full) / slope) if a < x < b)})

    def board(a, b, h, name):
        """A cover with round corners at the lower end."""
        r = cm(1.0)
        ends = [b - r + math.sin(q) * r for q in np.linspace(0, math.pi / 2, 6)]
        cut = lambda x: r - math.sqrt(max(0, r * r - (x - b + r) ** 2)) if x > b - r else 0.0
        return leaf([x for x in xs(a, b - r)] + ends[1:-1] + [b - 0.002], lambda x: y0 + min(cut(x), r * 0.9), lambda x: y1 - min(cut(x), r * 0.9), h, t, red, 0.014, name)
    out = [board(0.0, run, top, "Cover"), board(0.05, (rise - full) / slope + 0.55, low, "Under")]
    # Sheets of every kind, mostly A3, between the covers. None lies straight.
    kinds = ("#f4efe2", "#ebe3d1", "#f8f4ea", "#f1e9d8", "#d9c49d", "#f6f1e5", "#e9e1d0", "#8fa9b8", "#f4efe2", "#f8f4ea", "#e3cf9a", "#f1eadb", "#efe6d4", "#f7f3e8")
    n = len(kinds)
    for i, color in enumerate(kinds):
        k = (i + 0.5) / n
        end = run - 0.10 - (1 - k) * 0.75 - rng.uniform(0, 0.25)
        out_by, turn = rng.uniform(-0.34, 0.16) + (0.14 if i % 4 == 2 else 0), rng.uniform(-0.018, 0.018)
        h = lambda x, k=k, i=i: low(x) + 0.012 + max(0.0, top(x) - t - low(x) - 0.03) * k + 0.007 * math.sin(i * 2.1 + x * 1.7) * min(1, max(0, (run - 1.2 - x)))
        near = lambda x, o=out_by, s=turn: y0 + 0.04 + o + s * (x - run / 2)
        out.append(leaf(list(np.linspace(0.18 + rng.uniform(0, 0.4), end, 20)), near, lambda x, s=turn: y1 - 0.5 + s * (x - run / 2), h, 0.010, paper(color), 0, "Paper"))
    # One big sheet has slid out at the lower end and lies on the floor there. Somebody painted on it.
    tail = lambda x: top(x) - t - 0.008 if x < run - 0.1 else max(0.014, t + 0.004 - (x - run + 0.1) * 0.12)
    for a, b, c, d, color, lift in ((run - 2.0, run + 0.62, -2.9, 1.7, "#f5f0e3", 0.0), (run - 0.3, run + 0.40, -2.3, -0.9, "#3f7fb0", 0.003), (run - 0.3, run + 0.47, -0.55, 0.75, "#d99a2b", 0.003)):
        out.append(leaf([x for x in np.linspace(a, b, 22)], lambda x, c=c, k=0.012 if lift else 0.0: c + 0.05 * (x - run) + k * (math.sin(x * 23) + 0.6 * math.sin(x * 61 + 1)), lambda x, d=d, k=0.012 if lift else 0.0: d + 0.05 * (x - run) + k * (math.sin(x * 19 + 2) + 0.6 * math.sin(x * 53)), lambda x, k=lift: tail(x) + k, 0.008 if not lift else 0.002, paper(color), 0, "Painting"))
    # Black book cloth holds the back together and saves the corners: 5 cm of it on each.
    over = lambda x: top(x) + 0.007
    out.append(leaf(xs(-0.006, run - cm(1.2)), y1 - cm(4), y1 + 0.010, over, 0.007 + t * 0.9, black, 0.006, "Back"))
    out.append(leaf(xs(0.0, (rise - full) / slope), y1 - 0.02, y1 + 0.012, lambda x: top(x), full + t - 0.01, black, 0.006, "Back"))
    c = cm(5)
    for a, b in ((-0.007, c), (run - c, run + 0.006)):
        high = a < 1
        reach = lambda x, high=high: (c - x if high else x - run + c)
        cut = lambda x, high=high: 0.0 if high or x < run - cm(1.0) else min(cm(0.9), cm(1.0) - math.sqrt(max(0, cm(1.0) ** 2 - (x - run + cm(1.0)) ** 2)))
        pts = list(np.linspace(a, b, 9)) if high else [*np.linspace(a + 0.001, run - cm(1.0), 6), *[run - cm(1.0) + math.sin(q) * cm(1.0) for q in np.linspace(0, math.pi / 2, 6)][1:-1], run + 0.006]
        out.append(leaf(pts, lambda x: y0 - 0.010 + cut(x), lambda x, r=reach: y0 + max(0.012, min(r(x), c)) + cut(x), lambda x: over(x) + 0.005, 0.012 + t + 0.004, black, 0.005, "Corner"))
        out.append(leaf(pts, lambda x, r=reach: y1 - max(0.012, min(r(x), c)) - cut(x), lambda x: y1 + 0.016 - cut(x), lambda x: over(x) + 0.005, 0.012 + t + 0.004, black, 0.005, "Corner"))
    # Ribbons of 1.2 cm to tie it: one pair in a bow, one pair hanging, as children leave them.
    cloth, wide = linen("#1f1f25", 0.5, "#4f4d50", 0.25), cm(1.2)
    for x in (2.5, 6.4):
        out += [leaf([x - 0.125, x + 0.125], y0 + cm(2.3), y0 + cm(2.45), over, 0.004, ink("#150f10"), 0, "Slit")]
        edge = [(x, y0 + cm(2.35), top(x) + 0.004), (x, y0 + 0.2, top(x) + 0.02), (x, y0 - 0.015, top(x) + 0.016)]
        if x < 4:
            z = top(x) - 0.20
            knot, y = Vector((x, y0 - 0.42, z)), y0 - 0.44
            out.append(_ribbon(_smooth(edge + [(x, y0 - 0.34, z + 0.10), tuple(knot)]), wide, cloth, (1, 0, -slope)))
            for e, l, q in ((-1, 0.95, 0.10), (1, 0.85, -0.06)):
                loop = [(x, y, z), (x + e * l * 0.5, y - 0.10, z + 0.20 + q), (x + e * l, y - 0.06, z + 0.02 + q), (x + e * l * 0.92, y + 0.03, z - 0.16 + q), (x + e * l * 0.45, y + 0.05, z - 0.12 + q * 0.5), (x, y, z)]
                out.append(_ribbon(_smooth(loop), wide, cloth, (0.1 * e, 0.5, 0.85)))
                out.append(_ribbon(_smooth([(x, y, z), (x + e * 0.22, y - 0.06, z - 0.35), (x + e * 0.34, y + 0.02, z - 0.8), (x + e * 0.52, y - 0.02, z - 1.2 - 0.15 * e)]), wide, cloth, (1, 0.3 * e, 0.2)))
            out += at([soft_box(-0.13, 0.13, -0.09, 0.07, -0.12, 0.12, cloth, 0.06, 4, "Knot")], x, y, z, roll=8)
        else:
            z = low(x)
            out.append(_ribbon(_smooth(edge + [(x + 0.01, y0 - 0.38, top(x) - 0.06), (x + 0.03, y0 - 0.46, top(x) - 0.35), (x + 0.12, y0 - 0.44, 0.22), (x + 0.24, y0 - 0.60, 0.03), (x + 0.55, y0 - 0.85, 0.02), (x + 1.0, y0 - 0.95, 0.02)]), wide, cloth, (1, 0.25, 0)))
            out.append(_ribbon(_smooth([(x - 0.5, y0 + 0.2, low(x - 0.5) - t - 0.01), (x - 0.5, y0 - 0.06, low(x - 0.5) - t - 0.02), (x - 0.55, y0 - 0.14, 0.25), (x - 0.7, y0 - 0.36, 0.03), (x - 1.1, y0 - 0.62, 0.02), (x - 1.5, y0 - 0.55, 0.02)]), wide, cloth, (1, -0.25, 0)))
    # A label of 10 x 7 cm.
    w, h = cm(10) / 2, cm(7) / 2
    flat = [soft_box(-w, w, -h, h, 0, 0.005, paper("#f2ecdd"), 0.002, 1, "Label"), soft_box(-w + 0.04, w - 0.04, h - 0.36, h - 0.04, 0.004, 0.0065, ink("#2d5b8c"), 0, name="Band")]
    flat += [soft_box(-w + 0.14, w - 0.14, k, k + 0.006, 0.004, 0.0065, ink("#9aa0a4"), 0, name="Line") for k in (-0.10, -0.50)]
    flat += move([letters("MY ART", cm(0.9), paper("#f6f1e2"), "Arial Rounded Bold.ttf", 0.0005)], (0, h - 0.20, 0.007))
    flat += move([letters("Lena", cm(1.3), ink("#2b2f3c"), "Bradley Hand Bold.ttf", 0.0005)], (-0.25, 0.06, 0.007), turn=1.5) + move([letters("Room 4B", cm(1.2), ink("#2b2f3c"), "Bradley Hand Bold.ttf", 0.0005)], (-0.1, -0.34, 0.007), turn=-1)
    long = math.hypot(run, rise)
    at(flat, 0.36 * long, -0.5, 0.0, turn=4)
    out += at(flat, 0, 0, rise + 0.001, roll=math.degrees(math.atan2(rise, run)))
    return out


# ---- the lockers -------------------------------------------------------------------------------------------------------

def star(color, r=cm(1.5)):
    """A sticker of 3 cm, flat on Z = 0."""
    p = [(math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.46), math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.46)) for i in range(10)]
    return mesh("Star", [(x, y, 0.004) for x, y in p] + [(0, 0, 0.004)], [(i, (i + 1) % 10, 10) for i in range(10)][::-1], Mat("Sticker" + color, color, "Satin", 0.35).mottle(0.10, 3), smooth=False)


def crumbs():
    """What falls out of lunch boxes and pencil cases, mostly where nobody sweeps. All of it so flat that one walks over it."""
    rng = random.Random(12)
    spot = lambda: (rng.uniform(LEFT + 0.3, RIGHT - 0.3), rng.choice((rng.uniform(5.55, 6.1), rng.uniform(5.3, 6.1), rng.uniform(-0.45, 5.5))))
    out = [bits([((*spot(), 0.01), rng.choice((0.010, 0.014, 0.022))) for _ in range(90)], Mat("Crumb" + c, c, "Matte", 0.9), "Crumbs", i) for i, c in enumerate(("#c99a5b", "#8a5f38", "#d8cdb8"))]
    out += at(paperclip(), 66.3, 3.3, 0.003, turn=34) + at(paperclip(), 90.1, 0.7, 0.003, turn=-18) + at([star("#e3b02c")], 78.2, 2.35, 0, turn=20) + at([star("#c9566a", cm(1.1))], 95.2, 3.2, 0, turn=-14)
    # A rubber band, and a chewing gum that many feet have pressed flat.
    ring = [(0.62 * math.cos(q) * (1 + 0.16 * math.sin(3 * q)), 0.30 * math.sin(q) * (1 + 0.2 * math.cos(2 * q)), 0.016) for q in np.linspace(0, math.tau, 49)[:-1]]
    out += at([tubes([ring], cm(0.09), rubber("#b5763a"), 6, True, "RubberBand")], 84.6, 3.0, 0.002, turn=25)
    return out + at([lathe([(0, 0.022), (0.10, 0.020), (0.17, 0.010), (0.19, 0)], rubber("#b98d94"), sides=22, name="Gum")], 75.6, 0.35, 0) + at([lathe([(0, 0.02), (0.12, 0.018), (0.16, 0)], rubber("#9a9c98"), sides=22, name="Gum")], 88.6, 2.7, 0)


def flap(x0, x1, z0, z1, y, number):
    """The closed flap of a box for shoes, 30 cm wide: its number, a lock of 2 cm and two slots for air. It lies in its frame with a dark gap around it."""
    m, mid = enamel(PALE), (x0 + x1) / 2
    out = [soft_box(x0 - 0.03, x1 + 0.03, y + 0.045, y + 0.06, z0 - 0.03, z1 + 0.03, dark(), 0, name="Gap"), soft_box(x0, x1, y, y + 0.10, z0, z1, m, 0.028, 3, "Flap")]
    out += louvres([(mid, y, z1 - 1.05 - 0.5 * i) for i in range(2)], m) + plate(mid, y, z1 - 0.235, number)  # Close to the edge, or the screen would end before it.
    x, z, r = x1 - 0.62, z1 - 0.62, cm(1.0)
    lock = [lathe([(0, 0.07), (r * 0.72, 0.07), (r * 0.80, 0.05), (r, 0.045), (r, 0), (0, 0)], steel("#b5b3ac", 0.28), sides=30, name="Lock")]
    return out + move(lock, (x, y, z), tilt=90) + [soft_box(x - 0.012, x + 0.012, y - 0.072, y - 0.06, z - 0.07, z + 0.07, dark(), 0, name="Keyhole")]


def deck(x0=LEFT, x1=RIGHT):
    """The steel floor heroes walk on, its rolled lip, and the row of boxes for shoes underneath."""
    top, body = enamel(PALE, 1.35), enamel(BLUE)
    out = crumbs()
    for i in range(6):
        a, b = x0 + ONE * i, x0 + ONE * (i + 1)
        path = rounded([(BACK + 0.3, 0), (FRONT, 0), (FRONT, -cm(1.5)), (FRONT + 0.14, -cm(1.5))], 0.075, 6)
        out.append(fold(path, a + 0.006, b - 0.006, top, 0.05, "Deck"))
        out.append(domes([(a + k, FRONT, -0.16) for k in (0.35, ONE - 0.35)], RIVET, 0.03, body))
        # Where the wall to the next locker was screwed on, its holes are left.
        v, f = [], []
        hole = lambda x, y, r, long=0.0: (f.append(tuple(range(len(v), len(v) + 16))), v.extend((x + e * long + math.cos(q) * r, y + math.sin(q) * r, 0.0015) for e, s in ((1, -90), (-1, 90)) for q in np.radians(np.linspace(s, s + 180, 8))))
        if i % 2 == 0:
            for y in (0.4, 2.4, 4.4):
                hole(b - 0.16, y, cm(0.25))
                hole(b + 0.16, y, cm(0.25))
        # Slots for the air near the back, where nobody treads.
        for k in range(6):
            for r in range(2):
                hole(a + 1.45 + k * 0.62 + 0.14 * r, 5.66 + r * 0.24, cm(0.2), cm(0.9))
        out.append(mesh("Vents", v, f, dark(), smooth=False))
    # The body below: a frame, and a flap under every locker.
    y = FRONT + 0.14
    out.append(soft_box(x0 + 0.01, x1 - 0.01, y, WALL, -FLOOR, -0.05, body, 0.03, name="Body"))
    for i in range(6):
        a = x0 + ONE * i
        out += flap(a + 0.16, a + ONE - 0.16, -2.95, -0.35, y - 0.035, str(214 + i))
        out += hinge(a + 0.15, y - 0.045, -1.35)
    out.append(soft_box(x0 + 0.05, x1 - 0.05, y - 0.06, y + 0.2, -FLOOR, -FLOOR + 0.3, enamel("#3c4a54"), 0.02, name="Plinth"))
    # The left side, which one sees on the way up.
    out += move([domes([(-yy, 0, zz) for yy in (0.1, 3.0, 5.9) for zz in (-0.28, -0.85)], RIVET, 0.03, body)], (x0 + 0.01, 0, 0), turn=-90)
    return out


def upright(x, y, foot=0.004):
    """A folded post with its front at Y = y, from foot up. Those between two bays are flat, because a planner leans in front of one of them."""
    m = enamel(PALE)
    return [soft_box(x - 0.05, x + 0.05, y + 0.06, BACK - 0.004, foot, HIGH, m, 0.012, name="Post"), soft_box(x - 0.19, x + 0.19, y, y + 0.07, foot, HIGH, m, 0.022, name="Post"), domes([(x, y, z) for z in (0.4, 2.9, 5.4) if z > foot], RIVET, 0.03, m)]


def seam(x, foot=0.004):
    """What is left of a wall that was cut out: the edge that was folded over and riveted to the back."""
    m = enamel(PALE)
    return [soft_box(x - 0.02, x + 0.27, BACK - 0.03, BACK + 0.01, foot, HIGH, m, 0.010, name="Seam"), soft_box(x - 0.03, x + 0.012, BACK - 0.05, BACK, foot, HIGH, m, 0.008, name="Seam"), domes([(x + 0.155, BACK - 0.03, 0.45 + 1.0 * i) for i in range(8) if 0.45 + i > foot], RIVET, 0.028, m)]


def back(i):
    """The back wall of two lockers with everything on it, at home on Z = 0, in the X of the game."""
    a, b, m, pale = LEFT + BAY * i + 0.004, LEFT + BAY * (i + 1) - 0.004, enamel(BLUE), enamel(PALE)
    out = [soft_box(a, b, BACK + 0.04, BACK + 0.12, 0.0, HIGH, dark(), 0, name="Dark")]
    # The lockers have no roof, or nobody could look in. This one is only there for the light, which it keeps off the upper part of the wall.
    roof = soft_box(a, b, 3.7, BACK + 0.3, FLOOR + HIGH, FLOOR + HIGH + 0.05, m, 0, name="WindowShadeRoof")
    roof.visible_camera = roof.visible_glossy = False
    for k in range(2):
        p, q = a + ONE * k + 0.006, a + ONE * (k + 1) - 0.014
        out.append(soft_box(p, q, BACK, BACK + 0.06, 0.0, HIGH, m, 0.022, 3, "Panel"))
        if (i, k) not in ((0, 0), (2, 1)):  # A big binder and a writing pad lean against these two, where the slots would stick through their covers.
            out += louvres([((p + q) / 2, BACK, 5.0 + cm(2.5) * j) for j in range(5)], m)
    shelf_ = 1.207  # Where the shelf of files is, posts and edges begin on top of it.
    out += seam((a + b) / 2, shelf_ if i else 0.004)
    out += upright(a, 6.02, shelf_ if i == 2 else 0.004) if i else upright(a + 0.19, 5.62)
    out += upright(b - 0.19, 5.62) if i == 2 else []
    near = BACK - 0.02
    if i == 0:
        out.append(soft_box(a, a + 0.05, 5.62, WALL, 0, HIGH, pale, 0.015, name="Side"))
        out += at(standing(YELLOW, ("HISTORY", "Lena", "Room 4B")), 64.92, near, 0.05, roll=1.0)
        out += stuck("photo1", 69.5, 2.75, "#2f7fc4", -5) + button(73.55, BACK, 3.2, "#3f9a4b")
        out += at(pencil("#d9952b", thick=cm(0.9)), 69.62, 5.84, 0, turn=1.0)
    elif i == 1:
        out += at(mirror(), 76.25, near, 1.205, tilt=-1.5) + stuck("photo2", 78.55, 3.35, "#d8352b", 4)
        out += stuck("week", 83.65, 4.30, "#3f9a4b", -0.6, BACK - 0.17, "timetable", 0.0) + button(85.35, BACK - 0.18, 1.62, "#e5b21f")  # It hangs over the louvres.
        out += at(crayon("#c8323a", thick=cm(0.85)), 82.6, 5.88, 1.203, turn=-9)
    else:
        out += stuck("photo3", 87.35, 3.0, "#e5b21f", -6) + at(padlock(), 89.0, 6.16, 1.203, tilt=-5) + button(92.65, BACK, 2.5, "#d8352b")
        out += at(spiral_book("#2c7a4a"), 95.72, BACK - 0.004, 0.05, roll=-1.5) + [soft_box(b - 0.05, b, 5.62, WALL, 0, HIGH, pale, 0.015, name="Side")]
    return out


def end_door():
    """The big door of the last locker, swung open towards the hallway. Its hinge is at X = 0, and it goes on far above the screen."""
    out = swung(ONE, 8.6, [0.85 + cm(2.5) * i for i in range(4)])
    return out + latch(5.05, 0.0, 4.15) + stuck("photo4", 1.75, 4.3, "#d8352b", -4, y=0) + button(4.0, 0, 3.4, "#2f7fc4")


def slide():
    return portfolio(9.0, FLOOR, 7.4)


def magnet():
    """A horseshoe magnet that sticks to the steel with its flat side, its ends down and a little to the left. Its foot is the floor below it."""
    R, r, t, leg = 0.97, 0.43, 0.45, 1.0
    red, bare = Mat("MagnetRed", "#c3201b", "Satin", 0.34), Mat("MagnetEnds", "#b4bcc4", "Satin", 0.33)
    bare.b.inputs["Metallic"].default_value = 0.45  # Dull zinc. Pure metal would only show the brown of the room in front of it.
    cut, _, dull = _wear(red, 5.0)
    base = _mix(red, _range(red, red.noise((1, 1, 1), 1.4, 3), 0.3, 0.7), "#a31413", "#c01d1a")
    base = _mix(red, _maths(red, "MULTIPLY", dull, 0.15), base, "#dd7a70")
    red.paint(_mix(red, _maths(red, "MULTIPLY", _edges(red, 0.03), _range(red, red.noise((1, 1, 1), 7, 6, 0.75), 0.48, 0.58, 0.08, 0.9)), base, "#b5a9a2"))
    red.link(_range(red, dull, 0, 1, 0.30, 0.5), red.b.inputs["Roughness"])
    red.bump(red.noise((1, 1, 1), 24, 3), 0.10, 0.006)
    bare.bump(bare.noise((1, 1, 1), 9, 5, 0.7), 0.08, 0.008)
    path = [((R + r) / 2 * math.cos(q), (R + r) / 2 * math.sin(q), math.cos(q), math.sin(q)) for q in np.linspace(0, math.pi, 41)]
    half = (R - r) / 2
    path = [((R + r) / 2, -leg * k / 6, 1, 0) for k in range(6, 0, -1)] + path + [(-(R + r) / 2, -leg * k / 6, -1, 0) for k in range(1, 7)]

    def body(pts, mat, grow=0.0):
        ring = [(u * (half + grow), v) for u, v in ((-1, 0), (1, 0), (1, -t - grow), (-1, -t - grow))]
        v = [(x + nx * u, y, z + nz * u) for x, z, nx, nz in pts for u, y in ring]
        k = len(pts)
        f = [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(k - 1) for j in range(4)] + [(0, 1, 2, 3), tuple(range(4 * k - 4, 4 * k))]
        o = mesh("Horseshoe", v, f, mat, 0.045, 4)
        o.modifiers["Bevel"].angle_limit = math.radians(50)
        o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
        return o
    tip = 0.42
    ends = [[(e * (R + r) / 2, -leg + 0.02 - k, e, 0) for k in (0, tip)] for e in (1, -1)]
    out = [body(path, red)] + [body(p, bare, -0.006) for p in ends]
    for o in out:
        o.data.transform(Matrix.Rotation(math.radians(-9), 4, "Y"))
    bpy.context.view_layer.update()
    p = np.array([o.matrix_world @ v.co for o in out for v in o.data.vertices])
    lo, hi = p.min(0), p.max(0)
    k = 2.1 / (hi[2] - lo[2]), 2.0 / (hi[0] - lo[0])
    for o in out:
        o.data.transform(Matrix.Translation((0, 0, 1.6)) @ Matrix.Diagonal((k[1], 1, k[0], 1)) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, 0, -lo[2])))
    return out


def lone_magnet():
    """The magnet for its photograph. It is taken far from the lockers, so their wall and roof come along, unseen.

    The roof is a little deeper than theirs: all three places are mostly in the shade, and a magnet in the sun would glow there.
    """
    wall_, roof = soft_box(-6, 6, BACK, BACK + 0.1, -0.1, 4.85, enamel(BLUE), 0, name="WindowShadeWall"), soft_box(-9, 9, 3.3, BACK + 0.3, 5.1, 5.15, enamel(BLUE), 0, name="WindowShadeRoof")
    below = soft_box(-9, 9, -6, BACK, 1.591, 1.595, Mat("MagnetFloor", "#4a6076", "Matte"), 0, name="WindowShadeFloor")  # Covers the pale floor of such photographs, which the silver ends would mirror.
    below.visible_camera = wall_.visible_camera = roof.visible_camera = roof.visible_glossy = False
    return at(magnet(), 0, BACK, 0)


# ---- the far wall ------------------------------------------------------------------------------------------------------

def wall(width):
    """The closed lockers of the next zone, which go on across the hallway. The locker floor of the game is at Z = 0, the hallway's at -3.4.

    All that is ever seen of it is the right end, past the open door and behind the portfolio. There the picture of hall_fountain.py
    takes over, so this is built with the same functions, and the doors and tiles of both meet in the same places.
    """
    from hall_fountain import floor, lockers, near_wall
    first, n = -1.0, math.ceil(width / ONE) + 1
    at(near_wall(width + 8, 1.0, 16.0), -4, 0, -FLOOR)
    at(lockers(n, h=16.0, seed=5), first, -0.35, -FLOOR)
    at(floor(first - ONE, width + 4, -10.4, 0.5, 8, -11, start=first), 0, 0, -FLOOR)


# ---- for hallway.py ----------------------------------------------------------------------------------------------------

BLOCKS = {"PlannerRamp": planner_ramp, "LockerShelf": shelf}


def parts(lv):
    for i, n in enumerate("ABC"):
        a, b = LEFT + BAY * i, LEFT + BAY * (i + 1)
        lv.part("LockersFloor" + n, a, b, lambda: at(deck(), 0, 0, FLOOR), share="lockerfloor", sides=i != 1, shape=lambda a=a, b=b: [lv.slab(a, b, FRONT, BACK + 0.3, FLOOR - 0.3, FLOOR), lv.slab(a, b, FRONT + 0.14, BACK + 0.3, 0, FLOOR - 0.3)] + ([lv.slab(b - 0.1, b, BACK + 0.3, WALL, 0, FLOOR - 0.05)] if b == RIGHT else []))
        lv.part("LockersBack" + n, a, b, lambda i=i: at(back(i), 0, 0, FLOOR), "set", BACK, origin=((a + b) / 2, BACK, FLOOR), wide=True, ppu=150)
    lv.part("LockersSlide", RIGHT, 107, lambda: at(slide(), RIGHT + 0.02, (lv.FRONT + lv.BACK) / 2, 0), origin=(0, 0, 0))
    lv.part("LockersDoor", RIGHT, 104, lambda: at(end_door(), RIGHT + 0.05, 5.8, FLOOR + 0.05, turn=7), "set", 6.3, origin=(RIGHT, 6.3, FLOOR + 0.05))
    lv.part("Magnet", -2, 2, lone_magnet, "loose", origin=(0, BACK, 0), alone=True)
