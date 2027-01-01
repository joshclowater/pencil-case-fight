"""Zone 2 of level 2: the bench under the coat hooks, X 33 to 62. Runs inside Blender, see hallway.py.

One unit is five centimetres, and everything here is as big as in real life. So the school bags, the raincoat and the drawings run off the
top of the picture, and one only sees where they end. The coat hooks that carry them are out of sight, high above; the ones that one sees
are on a low rail for small things. What is sewn, printed or woven is given in centimetres with cm(), because small details are what makes
big things look big.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import backdrops_room
import kit
import things_art as art
import things_boss as boss
import things_books as books
import things_cubby as cubby
from real import *
from backdrops_room import box as flat  # Without the false gradients that smooth shading draws over big faces.
from things_art import smooth

DRAWINGS = Path(__file__).resolve().parent / "drawings/hall"
LEFT, RIGHT, STEP = 33.0, 62.0, 58.5  # The bench, and where the step on it begins.
FLOOR, HIGH = 1.4, 1.0
FRONT, WALL = -0.6, 9.3  # The front edge of the bench, and the face of the wall behind it.
RAIL = 3.7  # How high the middle of the low rail is above the bench: 18 cm.
HAND = "Bradley Hand Bold.ttf"


# ---- materials ---------------------------------------------------------------------------------------------------------

@cached
def plaster(color="#efd6b3"):
    """Painted school wall: cream, a little uneven, with the marks of many coats and bags."""
    m = Photo("HallWall" + color, "white_plaster_02", color, 7.0, 0.55, 0.0, 1.3, tones=0.06, sat=0.25)
    m.shade = cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 0.9, 7, 0.7), 0.56, 0.78, 0, 0.35), m.shade, shade(color, -0.22))
    m.paint(m.shade)
    m.bump(m.noise((1, 1, 1), 2.2, 4, 0.55), 0.35, 0.05)
    return m.bump(m.noise((1, 1, 1), 16, 4, 0.6), 0.22, 0.012)  # The skin that a paint roller leaves.


@cached
def cork(color="#bd8750"):
    """Pressed cork: light and dark crumbs, each with its own tone."""
    m = Mat("Cork" + color, color, "Matte", 0.95)
    tones = [(0.0, shade(color, -0.42)), (0.22, shade(color, -0.16)), (0.5, color), (0.78, shade(color, 0.14)), (1.0, shade(color, 0.34))]
    out = None
    for size_, share in ((11, 1.0), (26, 0.45)):
        v = m.node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value, v.inputs["Randomness"].default_value = size_, 1.0
        m.link(m.coords((1, 1, 1.25)), v.inputs["Vector"])
        s = m.node("ShaderNodeSeparateColor")
        m.link(v.outputs["Color"], s.inputs[0])
        tone = m.ramp(s.outputs[0], tones)
        out = tone if out is None else cubby._mix(m, share, out, tone)
        m.bump(s.outputs[1], 0.35, 0.010 * share)
    out = cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 30, 3, 0.7), 0.62, 0.70, 0, 0.75), out, "#5a3517")
    m.paint(cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 0.7, 4, 0.6), 0.35, 0.7, 0, 0.3), out, shade(color, -0.2)))
    return m


@cached
def cloth(color, wide=3.2, weave=0.6, rub=0.35, foot=None, high=1.0):
    """The sturdy woven stuff of school bags, creased and a little faded where it rubs. One thread is 0.8 mm wide. foot: the colour of a strong lower part."""
    m = Photo("Bag%s%s" % (color, foot), "rough_linen", color, wide, 2.0, weave, 1.0, tones=0.07, sat=0.25)
    fade = m.noise((1.6, 1.6, 0.8), 2.4, 6, 0.7, 0.4)
    m.shade = cubby._mix(m, cubby._range(m, fade, 0.45, 0.75, 0, 0.22), m.shade, shade(color, 0.28))
    m.worn(shade(color, rub), 0.7, 0.05)
    m.b.inputs["Sheen Weight"].default_value = 0.08
    if foot:
        low = cubby._maths(m, "LESS_THAN", cubby._place(m, 2), high)
        grain = m.noise((1, 1, 1), 7, 6, 0.65)
        skin = cubby._mix(m, cubby._range(m, grain, 0.35, 0.7), shade(foot, -0.12), shade(foot, 0.05))
        m.paint(cubby._mix(m, low, m.color.links[0].from_socket, skin))
    return m.bump(m.noise((1.5, 1.5, 0.8), 2.0, 3, 0.55, 0.6), 0.5, 0.06)


@cached
def masonite(color="#946239"):
    """Pressed brown board, varnished and written on for years."""
    m = Photo("Masonite" + color, "white_plaster_02", color, 4.0, 0.30, 0.0, 1.0, tones=0.07, sat=0.1)
    m.shade = cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 55, 4, 0.8), 0.56, 0.70, 0, 0.40), m.shade, shade(color, -0.35))
    m.shade = cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 60, 3, 0.8), 0.62, 0.70, 0, 0.25), m.shade, shade(color, 0.3))
    for turn, far in ((28, 0.70), (-61, 0.72), (74, 0.72)):  # Scratches of years of pens and paper clips.
        c, q, n = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeMapping"), m.node("ShaderNodeTexNoise")
        q.inputs["Rotation"].default_value, q.inputs["Scale"].default_value = (0, 0, math.radians(turn)), (14, 420, 1)
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0, 2
        m.link(c.outputs["Object"], q.inputs[0]); m.link(q.outputs[0], n.inputs[0])
        m.shade = cubby._mix(m, cubby._range(m, n.outputs[0], far, far + 0.04, 0, 0.45), m.shade, shade(color, 0.4))
    m.paint(m.shade)
    m.link(cubby._range(m, m.noise((1, 1, 1), 1.0, 5, 0.6), 0.3, 0.7, 0.34, 0.58), m.b.inputs["Roughness"])
    return m


@cached
def knit(color, stripes=None, other="#e6cfa0", along="Object", wide=cm(0.62), high=cm(0.48)):
    """Chunky wool: columns of stitches like small V's, one above the other along Y and Z, or along V of a surface that bends.

    stripes: where along it the other colour begins and ends, as pairs."""
    m = Mat("Knit%s%s" % (color, stripes), color, "Matte", 0.95)
    k = lambda how, a, b=0.0: cubby._maths(m, how, a, b)
    if along == "UV":
        s = m.node("ShaderNodeSeparateXYZ")
        m.link(m.node("ShaderNodeTexCoord").outputs["UV"], s.inputs[0])
        x, far = s.outputs[0], s.outputs[1]
    else:
        x, y, z = (cubby._place(m, i) for i in range(3))
        far = k("ADD", y, z)
    swim = k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 2.0, 2), 0.5), 0.10)
    u = k("DIVIDE", k("ADD", x, swim), wide)
    half = k("PINGPONG", u, 0.5)  # 0 in the groove between two columns, 0.5 in the middle of a V.
    v = k("ADD", k("DIVIDE", far, high), k("MULTIPLY", half, 1.5))
    loop = k("ADD", k("MULTIPLY", k("SINE", k("MULTIPLY", v, math.tau)), 0.5), 0.5)
    yarn = k("MULTIPLY", loop, k("POWER", k("SINE", k("MULTIPLY", half, math.tau)), 0.6))
    wool = color
    if stripes:
        row = k("MULTIPLY", k("FLOOR", v), high)  # A colour changes between two rows, never in the middle of a stitch.
        here = 0.0
        for a, b in stripes:
            here = k("ADD", here, k("MULTIPLY", k("GREATER_THAN", row, a), k("LESS_THAN", row, b)))
        wool = cubby._mix(m, here, color, other)
    dark, light = (cubby._mix(m, 1.0, wool, wool) for _ in range(2))
    for out, by, how in ((dark, "#4a3c38", "MULTIPLY"), (light, "#ffffff", "SCREEN")):
        n = out.node
        n.blend_type = how
        n.inputs[0].default_value = 1.0 if how == "MULTIPLY" else 0.22
        for l in list(n.inputs[7].links):
            m.t.links.remove(l)
        n.inputs[7].default_value = (*srgb(by), 1)
    fuzz = m.noise((1, 1, 1), 45, 4, 0.8)
    base = cubby._mix(m, cubby._range(m, fuzz, 0.4, 0.7, 0, 0.5), wool, light)
    base = cubby._mix(m, cubby._range(m, m.noise((1, 1, 1), 1.6, 4, 0.6), 0.35, 0.7, 0, 0.16), base, dark)
    m.paint(cubby._mix(m, cubby._range(m, yarn, 0.0, 0.55, 0.85, 0), base, dark))
    m.b.inputs["Sheen Weight"].default_value = 0.25
    m.bump(yarn, 0.9, 0.035)
    return m.bump(fuzz, 0.5, 0.008)


@cached
def printed(name, rough=0.7):
    """Something from drawings/hall, laid on with the U and V of its shape."""
    m = Mat("Print" + name, "#ffffff", "Matte", rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.paint(t.outputs[0])
    return m.bump(m.noise((1, 1, 1), 1.3, 2), 0.10, 0.03)


@cached
def webbing(color):
    """Woven nylon strap."""
    m = Photo("Web" + color, "denim_fabric_04", color, 2.6, 1.4, 0.8, 0.8, 45, sat=0.1)
    return m.worn(shade(color, 0.3), 0.4, 0.03)


@cached
def nylon(color="#1f2023"):
    """The hard black plastic of buckles."""
    return plastic(color, 0.42)


@cached
def raincloth(color="#e8b21f"):
    """Cotton with a skin of rubber: smooth, a little shiny, with soft creases and dirt where it is touched."""
    m = Mat("Raincloth" + color, color, "Satin", 0.36)
    k = cubby._mix(m, cubby._range(m, m.noise((1, 1, 0.5), 1.1, 5, 0.6), 0.35, 0.72, 0, 0.5), color, shade(color, -0.20))
    m.paint(cubby._mix(m, cubby._range(m, m.noise((1, 1, 0.3), 5, 6, 0.75), 0.58, 0.75, 0, 0.35), k, shade(color, 0.35)))
    m.b.inputs["Subsurface Weight"].default_value = 0.05
    m.bump(m.noise((1, 1, 0.45), 1.5, 3, 0.5, 0.8), 0.45, 0.08)
    return m.bump(m.noise((1, 1, 1), 90, 2), 0.05, 0.003)


@cached
def clear():
    """Clear hard plastic. One sees through it, except where one looks along it or where the window mirrors in it."""
    m = Mat("ClearBox", "#eef4f6", "Gloss", 0.10)
    w = m.node("ShaderNodeLayerWeight")
    w.inputs[0].default_value = 0.35
    m.link(cubby._range(m, w.outputs["Facing"], 0.25, 1.0, 0.10, 0.75), m.b.inputs["Alpha"])
    return m


@cached
def chrome():
    """Nickel plate, dulled by many hands. It mirrors the bright room, which Blender's empty one does not have, so part of it is paint."""
    m = steel("#b4afa4", 0.30)
    m.b.inputs["Metallic"].default_value = 0.72
    return m


# ---- boards ------------------------------------------------------------------------------------------------------------

def _stand(o, x, y, z):
    """Turns a thing so that its own X, Y and Z point to these directions."""
    o.matrix_world = Matrix((x, y, z)).transposed().to_4x4()
    return o


def board(x0, x1, y0, y1, z0, z1, along="X", seed=1, tone="honey", bevel=0.03):
    """A board of real varnished oak with its grain along X (lying or standing) or Z."""
    rng = random.Random(seed)
    if along == "Z":
        return _stand(soft_box(x0, x1, z0, z1, -y1, -y0, boss._board(x0, x1, rng, tone), bevel, 3, "Board"), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    if z1 - z0 > y1 - y0:
        return _stand(soft_box(z0, z1, x0, x1, y0, y1, boss._board(z0, z1, rng, tone), bevel, 3, "Board"), (0, 0, 1), (1, 0, 0), (0, 1, 0))
    return _stand(soft_box(y0, y1, -x1, -x0, z0, z1, boss._board(y0, y1, rng, tone), bevel, 3, "Board"), (0, 1, 0), (-1, 0, 0), (0, 0, 1))


# ---- the bench ---------------------------------------------------------------------------------------------------------

THICK = 0.52
NOSE = [(0.30, 0.0)] + [(0.17 - 0.17 * math.sin(a), -0.17 + 0.17 * math.cos(a)) for a in np.linspace(0.0, math.pi / 2, 7)] + [(0.0, -THICK + 0.10)] + [(0.10 - 0.10 * math.cos(a), -THICK + 0.10 - 0.10 * math.sin(a)) for a in np.linspace(0.25, math.pi / 2, 5)]
POSTS = [33.3 + 5.68 * i for i in range(6)]


def bench(x0, x1, y1=WALL, seed=21, openings=True, y0=FRONT):
    """The worktop from x0 to x1, its top on Z = 0, glued together from four long boards, its front edge rounded by many legs."""
    rng = random.Random(seed)
    cuts = [y0, y0 + 2.55, y0 + 5.5, y0 + 7.8, y1]
    out = []
    # The front board is made with its edge to the right, because the grain of _board() goes on around that side.
    b = cuts[1] - 0.004
    m = boss._board(-cuts[1] - 2, -y0 + THICK, rng, "honey", True)
    rub = cubby._maths(m, "MULTIPLY", cubby._edges(m, 0.16), cubby._range(m, m.noise((1, 0.4, 1), 3.0, 5, 0.7), 0.35, 0.65, 0.15, 0.75))
    m.paint(cubby._mix(m, rub, m.color.links[0].from_socket, "#bd8d5b"))
    rings = []
    for x in np.linspace(x0, x1, max(2, round((x1 - x0) / 0.14)) + 1):
        # Knocked and sat on: the edge is not equally round everywhere.
        dent = lambda k: 0.034 * max(0.0, noise.noise(Vector((x * 0.55, k * 0.3, 3.1)))) + 0.05 * max(0.0, noise.noise(Vector((x * 1.9, k * 0.25, 9.7))) - 0.4)
        ring = [(-b, x, -THICK), (-b, x, 0.0), (-y0 - 1.2, x, 0.0)]
        ring += [(-y0 - y - dent(i) * (i > 0) * 0.8, x, z - dent(i + 5) * (0 < i < 7) * 0.6) for i, (y, z) in enumerate(NOSE)]
        rings.append(ring)
    out.append(_stand(cubby.loft(rings, m, name="Edge"), (0, -1, 0), (1, 0, 0), (0, 0, 1)))
    for a, c in zip(cuts[1:], cuts[2:]):
        out.append(_stand(soft_box(a + 0.003, c - 0.003, -x1, -x0, -THICK, rng.uniform(-0.006, 0), boss._board(a - 2, c + 2, rng, "honey"), 0.008, 2, "Top"), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    if openings:
        dark = oak("#8f5c30", 0, 9.0)
        for i, x in enumerate(POSTS):
            out.append(board(max(x0, x - 0.22), min(x1, x + 0.22), y0 + 0.16, 6.0, -7.0, -THICK, "Z", seed + i, "oak", 0.02))
        out += [flat(x0, x1, 5.9, 6.1, -7.0, -THICK, dark, 0, name="Back"), flat(x0, x1, y0 + 0.2, 6.0, -7.2, -7.0, dark, 0, name="Low")]
    return out


def bench_shape(x0, x1):
    """The same with few faces: a rounded top, and what is under it as one flat picture."""
    edge = [(WALL, 0.0)] + [(FRONT + y, z) for y, z in NOSE[1::2]] + [(FRONT + 0.16, -THICK), (FRONT + 0.16, -3.0)]
    v = [(x, y, FLOOR + z) for x in (x0, x1) for y, z in edge]
    n = len(edge)
    return [mesh("Shape", v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], None, smooth=False)]


# ---- small shapes ------------------------------------------------------------------------------------------------------

def plate(w, d, thick, mat, r=0.08, edge=None, corners=(1, 1, 1, 1)):
    """A card with round corners on Z = 0, its picture on top. corners: which are round, from the far right one counterclockwise."""
    line = []
    for (sx, sy, q), on in zip(((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)), corners):
        k = r if on else 0.01
        line += [(sx * (w / 2 - k) + math.cos(a) * k, sy * (d / 2 - k) + math.sin(a) * k) for a in np.linspace(q * math.pi / 2, (q + 1) * math.pi / 2, 7)]
    n = len(line)
    o = mesh("Plate", [(x, y, z) for z in (0.0, thick) for x, y in line], [tuple(range(n, 2 * n)), tuple(range(n))[::-1]] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, smooth=False)
    uv = o.data.uv_layers.new()
    for l in o.data.loops:
        p = o.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = (p.x / w + 0.5, p.y / d + 0.5)
    if edge:
        o.data.materials.append(edge.m)
        for f in o.data.polygons[1:]:
            f.material_index = 1
    return o


def page(w, d, name, curl=0.05, seed=1):
    """A sheet with something printed on it, which does not lie quite flat."""
    o = books._flat_sheet(w, d, printed(name), curl, seed)
    uv = o.data.uv_layers.new()
    for l in o.data.loops:
        p = o.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = (p.x / w + 0.5, p.y / d + 0.5)
    return o


def ribbon(points, wide, thick, mat, out=(0, -1, 0), name="Strap"):
    """A flat strap along the points. out: where its flat side looks, one direction or one for each point."""
    p = np.asarray(points, float)
    g = np.gradient(p, axis=0)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    o = np.broadcast_to(np.asarray(out, float), p.shape)
    side = np.cross(g, o)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    o = np.cross(side, g)
    return cubby.loft([[tuple(c + s * a + n * b) for a, b in cubby.rounded(wide, thick, thick * 0.45, 2)] for c, s, n in zip(p, side, o)], mat, name=name)


def tube(points, thick, mat, sides=12):
    """A rod through the points, as thick at each as said, with round ends."""
    p = smooth(points, 7)
    r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(thick)), thick)
    v, f, _ = cubby.tubes(p[None], r[None], sides)
    return cubby.one("Rod", v, f, mat)


def ball(x, y, z, r, mat, n=10):
    return lathe([(math.sin(math.pi * i / n) * r, -math.cos(math.pi * i / n) * r) for i in range(n + 1)], mat, (x, y, z), 20, "Ball")


def screw(x, y, z, mat, r=cm(0.4)):
    """A round head with a cross in it, on something upright."""
    out = [lathe([(0, 0.045), (r * 0.5, 0.040), (r * 0.9, 0.020), (r, 0.0)], mat, sides=20, name="Screw")]
    dark = Mat("Slot", "#26221e", "Matte", 0.8)
    out += [kit.box(-a, a, -b, b, 0.03, 0.047, dark, 0, name="Slot") for a, b in ((r * 0.5, r * 0.10), (r * 0.10, r * 0.5))]
    return at(out, x, y, z, tilt=90)


PINS = ("#c8281f", "#e6b41f", "#1f5fae", "#22854a", "#d9641f", "#7a3f9c", "#e9e6df")


def pushpin(color, needle=True, sides=32):
    """A plastic pushpin standing on its point, 2.3 cm high. Without needle: for pins that are stuck in, from their collar up."""
    low, r = cm(1.0) if needle else 0.0, cm(0.55)
    line = [(0.0, 0.0), (0.86, 0.0), (1.0, 0.025), (0.97, 0.06), (0.66, 0.10), (0.50, 0.18), (0.46, 0.36), (0.52, 0.66), (0.80, 0.76), (0.92, 0.82), (0.90, 0.95), (0.70, 1.0), (0.0, 1.0)]
    out = [lathe([(a * r, low + b * cm(1.3)) for a, b in line], plastic(color, 0.22), sides=sides, name="Pin")]
    if needle:
        out.append(lathe([(0.0, 0.0), (cm(0.055), cm(0.25)), (cm(0.055), low + 0.01)], steel("#c9c6bf", 0.18), sides=8, name="Needle"))
    return out


def pin(x, y, z, color):
    """One that is stuck into something upright."""
    return move(pushpin(color, False), (x, y, z), tilt=78)


def fallen_pin(x, y, color, turn):
    """One that lies on its side: on the rim of its collar and on that of its top."""
    return at(move(pushpin(color), (0, 0, cm(0.55)), tilt=90, about=(0, 0, cm(1.65))), x, y - cm(1.65), 0, turn)


# ---- what lies flat on the bench ---------------------------------------------------------------------------------------

def penny():
    m = Mat("Copper", "#a8623a", "Metal", 0.38).mottle(0.18, 7)
    r = cm(0.95)
    return [lathe([(0, 0.028), (r * 0.86, 0.028), (r * 0.89, 0.034), (r * 0.98, 0.034), (r, 0.028), (r, 0.0)], m, sides=48, name="Penny"), ball(0, 0.0, 0.012, 0.022, m)] + at([cubby.letters("1", 0.15, m, "Georgia Bold.ttf", 0.008)], 0, 0, 0.030)


def button(color="#3c6f9c"):
    r, m = cm(0.8), plastic(color, 0.3)
    out = [lathe([(0, 0.030), (r * 0.62, 0.030), (r * 0.72, 0.050), (r * 0.90, 0.050), (r, 0.030), (r * 0.96, 0.0)], m, sides=40, name="Button")]
    hole = Mat("ButtonHole", "#1c2730", "Matte", 0.9)
    return out + [lathe([(0, 0.032), (cm(0.11), 0.032), (cm(0.11), 0.02)], hole, (sx * cm(0.19), sy * cm(0.19), 0), 12, "Hole") for sx in (-1, 1) for sy in (-1, 1)]


def paperclip():
    """An ordinary one, 3.2 cm long."""
    a, b = cm(3.2), cm(0.75)
    turn = lambda x, y, r, q0, q1: [(x + math.cos(q) * r, y + math.sin(q) * r, 0.02) for q in np.linspace(q0, q1, 9)]
    line = [(a * 0.16, -b / 2, 0.02)] + turn(-a / 2 + b / 2, 0, b / 2, -math.pi / 2, -math.pi * 1.5) + turn(a / 2 - b * 0.42, b * 0.08, b * 0.42, math.pi / 2, -math.pi / 2) + turn(-a / 2 + b * 0.62, 0, b * 0.31, -math.pi / 2, -math.pi * 1.5) + [(a * 0.22, b * 0.31, 0.02)]
    return [wire(line, cm(0.05), chrome(), resolution=3, name="Paperclip")]


def litter():
    """Flat little things that were lost on the bench. One simply walks over them, and they tell how big everything is."""
    out = at([page(cm(12), cm(9), "hooks_pass", 0.06, 1)], 38.7, 1.55, 0.002, -13)
    yellow = [books._flat_sheet(cm(7.6), cm(7.6), paper("#f0dc8e"), 0.10, 2)] + at([cubby.letters("be good!", cm(1.2), ink("#3b4a6b"), HAND, 0.0005, fat=0.01)], 0, 0.25, 0.014, 3)
    out += at(yellow, 52.4, 2.5, 0.002, 19)
    lines = [books._flat_sheet(cm(12.7), cm(7.6), paper("#eee7d6"), 0.02, 3), books.strokes([[(-1.22, 0.46), (1.22, 0.46)]], 0.010, ink("#c8605c"), 0.013), books.strokes([[(-1.22, q), (1.22, q)] for q in np.arange(0.46 - cm(0.64), -0.72, -cm(0.64))], 0.007, ink("#9db4cf"), 0.013)]
    for i, words in enumerate(("3 + 4 = 7", "8 - 2 = 6", "5 + 5 = 10")):
        lines += at([cubby.letters(words, cm(0.95), ink("#4a4642"), HAND, 0.0005, fat=0.008)], -0.45 + 0.05 * i, 0.46 - cm(1.28) * (i + 1) + 0.10, 0.021)
    out += at(lines, 56.2, 3.35, 0.002, -9)
    out += at(penny(), 43.1, 3.35, 0.0, 30) + at(button(), 50.2, 1.35, 0.0, 20) + at(paperclip(), 39.9, 3.1, 0.0, 35) + at(paperclip(), 54.7, 1.5, 0.0, -50) + at(penny(), 34.2, 2.9, 0.0, -70) + at(button("#b8433a"), 46.9, 2.3, 0.0, 50)
    rng, crumb = random.Random(3), Mat("Crumb", "#c08a4a", "Matte", 0.95)
    for x, y in ((48.9, 0.7), (57.6, 2.2), (36.0, 3.2)):  # Somebody ate a biscuit here.
        for _ in range(14):
            r = abs(rng.gauss(0, 0.022)) + 0.010
            out.append(at([kit.box(-r, r, -r * 0.8, r * 0.8, -r * 0.3, r, crumb, r * 0.4, 2, "Crumb")], x + rng.gauss(0, 0.28), y + rng.gauss(0, 0.20), 0, rng.uniform(0, 90))[0])
    return out


# ---- the step ----------------------------------------------------------------------------------------------------------

@cached
def inlay(tone, n):
    """The veneer of one square of a chess board."""
    return Photo("Inlay%s%d" % (tone, n), "oak_veneer_01", {"light": ("#c8975c", "#c08e52", "#ce9f66"), "dark": ("#764a2a", "#6c4326", "#7f5230")}[tone][n], 3.4, 0.55, 0.05, 0.85, 90, "Satin", 0.04, sat=0.5)


def chess_box(h=HIGH):
    """A folded wooden chess board, which is the box for its men at the same time: 17 cm wide, 33 cm deep and 5 cm high, with half of its squares on top.

    Two hollow halves lie on each other, their hinges on the right and two little brass hooks on the left. Its front edge is at Y = 0."""
    q, rim = cm(4.0), cm(0.65)
    w, d = 4 * q + 2 * rim, 8 * q + 2 * rim
    rng, walnut, pale = random.Random(4), veneer("#5d3820", 0, 3.0, 0.7), Mat("Stringing", "#dcb47c", "Satin", 0.5)
    out = []
    for z0, z1 in ((0.0, h / 2 - 0.008), (h / 2 + 0.008, h - 0.006)):
        out.append(soft_box(-w / 2, w / 2, 0, d, z0, z1, walnut, 0.022, 3, "Half"))
    out.append(kit.box(-w / 2 + 0.02, w / 2 - 0.02, 0.02, d - 0.02, h / 2 - 0.02, h / 2 + 0.02, Mat("Gap", "#1d120b"), 0, name="Gap"))
    out.append(flat(-2 * q - 0.025, 2 * q + 0.025, rim - 0.025, d - rim + 0.025, h - 0.02, h - 0.0045, pale, 0, name="Stringing"))
    for i in range(4):
        for j in range(8):
            x, y = (i - 2) * q, rim + j * q
            out.append(flat(x + 0.003, x + q - 0.003, y + 0.003, y + q - 0.003, h - 0.02, h - rng.uniform(0.0, 0.0025), inlay("dark" if (i + j) % 2 == 0 else "light", rng.randrange(3)), 0, name="Square"))
    brass = books.brushed("#b8924c", 0.3)
    for y in (d * 0.22, d * 0.78):  # An eye above, a pin below, and a hook that reaches from one to the other.
        hook_ = [lathe([(0, 0.05), (0.03, 0.045), (0.045, 0.0)], brass, sides=16, name="Stud")]
        both = at(hook_, 0, 0, h * 0.30) + at([o.copy() for o in hook_], 0, 0, h * 0.72)
        for o in both[1:]:
            bpy.context.collection.objects.link(o)
        for o, z in zip(both, (h * 0.30, h * 0.72)):
            o.matrix_world = Matrix.Translation((-w / 2, y, z)) @ Matrix.Rotation(-math.pi / 2, 4, "Y")
        out += both + [wire([(-w / 2 - 0.04, y, h * 0.74), (-w / 2 - 0.05, y + 0.02, h * 0.55), (-w / 2 - 0.045, y - 0.01, h * 0.34), (-w / 2 - 0.04, y - 0.06, h * 0.27), (-w / 2 - 0.04, y - 0.10, h * 0.33)], cm(0.09), brass, name="Latch")]
    # Whose it is, on a strip of tape.
    tag = [books.tape(cm(7.5), cm(1.9), books.masking("#d9c594"), 4)] + at([cubby.letters("chess club", cm(0.95), ink("#33302f"), HAND, 0.0005, fat=0.012)], 0, 0, 0.008)
    return out + move(tag, (-0.35, -0.004, h * 0.52), tilt=90, roll=1.5)


# ---- the wall ----------------------------------------------------------------------------------------------------------

TOP = 8.6
SEAM = 47.9
HOOK = 41.7  # The only hook of the low rail that nothing hides.
RAIL_END = 47.3


def hook():
    """A coat hook of brushed metal, 12 cm high: a long prong that reaches up and two short ones below. Screwed on at Y = 0, its middle at Z = 0."""
    m = books.brushed("#a8a196", 0.30)
    out = [cubby.plaque(-cm(0.95), cm(0.95), -cm(4.6), cm(2.6), 0.0, -cm(0.35), cm(0.9), 0.03, m)]
    out.append(tube([(0, -0.19, -0.16), (0, -0.40, -0.22), (0, -0.82, 0.10), (0, -0.92, 0.62), (0, -1.06, 1.12)], (0.17, 0.125, 0.105, 0.095, 0.085), m))
    out.append(ball(0, -1.07, 1.16, cm(0.75), m))
    for s in (-1, 1):
        out.append(tube([(s * 0.05, -0.15, -0.52), (s * 0.16, -0.24, -0.72), (s * 0.34, -0.48, -0.76), (s * 0.48, -0.62, -0.55), (s * 0.53, -0.68, -0.28)], (0.13, 0.10, 0.085, 0.078, 0.072), m))
        out.append(ball(s * 0.535, -0.69, -0.24, cm(0.6), m))
    return out + screw(0, -cm(0.35), cm(1.7), m) + screw(0, -cm(0.35), -cm(3.8), m)


def hall_pass(color="#2b5fae", seed=1, long=TOP):
    """A wooden paddle, 7 x 13 cm, on a lanyard that comes down from far above. The lower edge of the paddle is at Z = 0, its back at Y = 0."""
    rng = random.Random(seed)
    w, h, _ = (cm(x) for x in (7, 13, 1))
    wood = Photo("Tag%d" % (seed % 3), "oak_veneer_01", ("#c99658", "#c08c50", "#cf9f63")[seed % 3], 3.6, 0.9, 0.12, 0.9, 0, "Satin", 0.06, sat=0.7).worn("#8a5a2e", 0.7, 0.04)
    burnt, metal = Mat("Burnt", "#3a2414", "Matte", 0.85), chrome()
    out = [cubby.plaque(-w / 2, w / 2, 0, h, 0.0, -cm(0.9), cm(1.1), cm(0.12), wood)]
    y = -cm(0.9) - 0.001
    for words, z in (("HALL", h * 0.53), ("PASS", h * 0.27)):
        out += move([cubby.letters(words, cm(1.35), burnt, "Arial Rounded Bold.ttf", 0.0006, fat=0.004)], (rng.uniform(-0.02, 0.02), y, z), tilt=90)
    out.append(books.strokes([cubby.rounded(w - cm(1.1), h - cm(1.1), cm(0.8)) + cubby.rounded(w - cm(1.1), h - cm(1.1), cm(0.8))[:1]], cm(0.13), burnt))
    move(out[-1:], (0, y, h / 2), tilt=90)
    eye = h - cm(1.5)
    out += at([lathe([(0, 0.002), (cm(0.35), 0.002), (cm(0.36), 0.010), (cm(0.55), 0.012), (cm(0.6), 0.0)], metal, sides=28, name="Eyelet")], 0, y, eye, tilt=90)
    out += at([lathe([(0, 0.004), (cm(0.34), 0.004)], Mat("Hole", "#1d130b"), sides=20, name="Hole")], 0, y, eye, tilt=90)
    # A split ring through the eye, the swivel of the lanyard, and the two halves of its strap.
    r, my = cm(1.25), -cm(0.5)
    out.append(wire([(math.cos(a) * r * 0.35, my + math.cos(a) * r * 0.80 * -1, eye + r * 0.85 + math.sin(a) * r) for a in np.linspace(0, math.tau, 18, endpoint=False)], cm(0.11), metal, True, "Ring"))
    z = eye + r * 1.8
    out.append(wire([(0.0, my, z - 0.03), (-cm(0.45), my, z + 0.10), (-cm(0.42), my, z + 0.34), (0, my, z + 0.44), (cm(0.42), my, z + 0.34), (cm(0.42), my, z + 0.12), (cm(0.08), my, z - 0.03)], cm(0.13), metal, name="Swivel"))
    out.append(lathe([(0, 0.42), (cm(0.3), 0.42), (cm(0.36), 0.48), (cm(0.3), 0.56), (cm(0.2), 0.60), (cm(0.2), 0.68)], metal, (0, my, z), 20, "Joint"))
    out.append(soft_box(-cm(0.95), cm(0.95), my - cm(0.3), my + cm(0.3), z + 0.66, z + 0.66 + cm(1.2), metal, 0.03, 2, "Crimp"))
    strap = webbing(color)
    for s in (-1, 1):
        lean = rng.uniform(0.4, 0.75)
        p = [(0, my - s * 0.02, z + 0.80), (s * lean * 0.10, my - s * 0.05, z + 1.3), (s * lean * 0.45, my - s * 0.05, z + 2.6), (s * lean, my, long)]
        out.append(ribbon(smooth(p, 9), cm(1.5), cm(0.14), strap, (0.25 * s, -1, 0), "Lanyard"))
    return move(out, roll=rng.uniform(-2.5, 2.5), about=(0, 0, long))


def sticky(words, color, seed, pin_=None):
    """A sticky note, 7.6 cm wide, on something upright. It hangs from its upper edge and curls away below. Its middle is at the origin."""
    rng, w, n = random.Random(seed), cm(7.6), 12
    curl = rng.uniform(0.16, 0.30)
    bow = lambda b: -0.006 - curl * max(0, 1 - b * 1.35) ** 2
    v = [((a / n - 0.5) * w, bow(b / n), (b / n - 0.5) * w) for b in range(n + 1) for a in range(n + 1)]
    out = [mesh("Note", v, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)], paper(color))]
    for i, line in enumerate(words.split("|")):
        z = w * 0.24 - i * cm(1.9)
        out += move([cubby.letters(line, cm(0.95), ink("#3f4a63"), HAND, 0.0005, fat=0.008)], (rng.uniform(-0.04, 0.04), bow(z / w + 0.5 - 0.06) - 0.008, z), tilt=90)
    return out + (pin(0, -0.01, w * 0.42, pin_) if pin_ else [])


def taken(make, *a, **k):
    """For the functions of backdrops_room.py that put things down themselves: whatever they add."""
    before = set(bpy.data.objects)
    make(*a, **k)
    bpy.context.view_layer.update()  # Or the new things would forget where they are.
    return [o for o in bpy.data.objects if o not in before]


def drawn(name, x, low, turn, seed, wide=cm(29.7), pins=("#c23b34", "#3d6fb0")):
    """One of the drawings of drawings/room on a big sheet, pinned up with its lower corners coming away. low: its lower edge."""
    size_ = bpy.data.images.load(str(backdrops_room.DRAWINGS / (name + ".jpg")), check_existing=True).size
    high = wide * size_[1] / size_[0]
    out = taken(backdrops_room.sheet, name, 0, 0, wide, 0.0, 0.0, 0.16, seed)
    for c, s in zip(pins, (-1, 1)):
        out += pin(s * (wide / 2 - 0.25), -0.04, high / 2 - 0.25, c)
    return at(out, x, 0, low + high / 2, roll=turn)


def hook_wall(x0, x1):
    """The wall from x0 to x1 as it stands in the level, with what hangs flat on it."""
    out = [flat(x0, x1, 0, 0.5, 0, TOP, plaster(), 0, name="Plaster")]
    a, b = x0 + 0.8, min(x1, RAIL_END)
    if b > a:
        out.append(board(a, b, -cm(1.8), 0.0, RAIL - cm(5), RAIL + cm(5), "X", 5, "honey", 0.045))
        for x in (34.0, 40.2, 46.6):
            out += screw(x, -cm(1.8), RAIL + 0.1, Mat("Screw", "#8d8678", "Metal", 0.4), cm(0.45))
        out += at(sticky("lost:|1 mitten", "#f4e08a", 4), 41.55, -0.01, 1.55, roll=-3)
    # From here to the right, the raincoat and the two big bags hide the wall.
    # A strip of oak ends the wall on both sides, where the next zone begins.
    out.append(board(x0, x0 + 0.75, -0.30, 0.02, 0.0, TOP, "Z", 3, "oak", 0.05) if x0 == LEFT else board(x1 - 0.5, x1, -0.24, 0.02, 0.0, TOP, "Z", 4, "oak", 0.05))
    return at(out, 0, WALL, FLOOR)


def hook_wall_shape(x0, x1):
    slab = lambda a, b, y0, z0, z1: kit.box(a, b, WALL - y0, WALL + 0.5, FLOOR + z0, FLOOR + z1, None, 0, name="Shape")
    return [slab(x0, x1, 0, 0, TOP)] + ([slab(x0 + 0.8, RAIL_END, cm(1.8), RAIL - cm(5), RAIL + cm(5)), slab(x0, x0 + 0.75, 0.30, 0, TOP)] if x0 == LEFT else [slab(x1 - 0.5, x1, 0.24, 0, TOP)])


# ---- clothes -----------------------------------------------------------------------------------------------------------

def raincoat(color="#e6ad1c", high=7.0, seed=3):
    """The lower half of a child's raincoat, 34 cm wide, that hangs from a hook far above: its hem at Z = 0, its back at Y = 0, and the end of its left sleeve.

    Its right edge is squeezed flat, because it hangs behind the blue bag, and the other sleeve is out of sight there."""
    m, inside = raincloth(color), Mat("Lining", "#8c97a3", "Matte", 0.9).mottle(0.1, 3)
    thread, metal = Mat("CoatThread", shade(color, -0.35), "Matte", 0.8), chrome()
    rng = np.random.default_rng(seed)
    waves = [(f, rng.uniform(0, math.tau), s) for f, s in ((4, 0.9), (7, 1.0), (11, 0.55), (18, 0.22))]

    def spot(t, z, lift=0.0):
        """A point of the cloth: t goes around it, 0 on the right and pi in front."""
        t = np.asarray(t, float)
        k = z / high
        a, b = 3.4 - 0.45 * k - 0.35 * min(1, max(0, z - 4) / 2), 0.42 + 0.05 * k
        fold = sum(s * np.sin(f * t + p + 0.35 * f * 0.3 * math.sin(k * 2.2 + p)) for f, p, s in waves) * (0.24 - 0.06 * k)
        deep = np.where(np.sin(t) > 0, fold, fold * 0.15)  # The back hangs almost flat, or it would come through the folds of the front.
        x = a * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.8 * (1 + fold * 0.10)
        y = -0.55 - b * np.sin(t) * (1 + deep) - 0.48 * np.sin(t) * deep
        y = np.maximum(y, -1.6 + np.clip((x - 1.9) / 0.8, 0, 1) * (0.84 + 0.14 * z))  # The bag leans against it.
        n = np.stack([np.cos(t) * 0.35, -np.sin(t), 0 * t], -1)
        return np.stack([x, np.minimum(y, -0.03), np.full(t.shape, z) + 0.06 * np.sin(2 * t + 1)], -1) + n * lift
    t = np.linspace(0, math.tau, 220, endpoint=False)
    steps = [0.0] + list(np.linspace(0.10, high, 30))
    within = np.stack([-0.03 * np.cos(t) ** 9, 0.04 * np.sin(t), 0 * t], -1)
    out = [cubby.loft([[tuple(p) for p in spot(t, z)] for z in steps], m, (False, True), "Coat", False),
           cubby.loft([[tuple(p) for p in spot(t, z) + within] for z in steps[:6]], inside, (False, True), "Lining", False)]  # As many steps as the coat, or it would cut through the folds.
    v, f, _ = cubby.tubes(spot(t, 0.0, -0.015)[None], 0.026, 7, 0, (0, 0, 1), True)
    out.append(cubby.one("Hem", v, f, m))
    half = np.linspace(0.05, math.pi - 0.05, 220)
    for z in (cm(2.0), cm(2.4)):
        out.append(cubby.stitches(spot(half, z, 0.006), thread, cm(0.32), cm(0.18), cm(0.035)))

    def patch(t0, t1, z0, z1, lift, name):
        """Another layer of the same cloth, sewn on."""
        ts, zs = np.linspace(t0, t1, 14), np.linspace(z0, z1, 12)
        rows = [[*spot(ts, z, lift), *spot(ts[::-1], z, 0.0)] for z in zs]
        out.append(cubby.loft([[tuple(p) for p in r] for r in rows], m, name=name))
        for q in (t0 + (t1 - t0) * 0.07, t1 - (t1 - t0) * 0.07):
            out.append(cubby.stitches(np.array([spot(q, z, lift + 0.006) for z in np.linspace(z0, z1, 24)]), thread, cm(0.32), cm(0.18), cm(0.035)))
    mid = math.pi / 2 - 0.10
    patch(mid - 0.094, mid + 0.094, 0.02, high, 0.05, "Placket")
    for z in np.arange(0.8, high, cm(7.5)):  # Snaps.
        x, y, _ = spot(mid, z, 0.05)
        out += at([lathe([(0, 0.05), (cm(0.35), 0.045), (cm(0.55), 0.06), (cm(0.72), 0.03), (cm(0.75), 0.0)], metal, sides=28, name="Snap")], x, y, z, tilt=90)
    patch(0.62, 1.22, 1.55, 1.55 + cm(6), 0.07, "Flap")
    # The sleeve: a flat tube with a wide cuff, and one sees a little way into it.
    path = smooth([(-3.00, -1.02, 1.05), (-2.93, -1.06, 2.2), (-2.75, -1.0, 4.2), (-2.50, -0.85, high)], 8)
    q = np.linspace(0, math.tau, 48, endpoint=False)
    crease = lambda k, e: 1 + 0.05 * np.sin(5 * e + k * 5.1) + 0.05 * np.sin(k * 23 + 2 * e)
    ring = lambda c, k, grow: [(c[0] + math.cos(e) * (0.90 * g + grow), c[1] - math.sin(e) * (0.46 * g + grow), c[2] + 0.05 * math.sin(e + 1)) for e, g in zip(q, crease(k, q))]
    far = np.linspace(0, 1, len(path))
    out.append(cubby.loft([ring(c, k, 0.03 if c[2] < 1.05 + cm(4.5) else 0.0) for c, k in zip(path, far)], m, (False, True), "Sleeve", False))
    out.append(cubby.loft([ring(c, k, -0.03) for c, k in zip(path[:9], far)], inside, (False, True), "SleeveLining", False))
    v, f, _ = cubby.tubes(np.array(ring(path[0], 0, 0.0))[None], 0.035, 7, 0, (0, 0, 1), True)
    out.append(cubby.one("Cuff", v, f, m))
    for z in (0.10, cm(4.2)):
        i = int(np.argmin(abs(path[:, 2] - 1.05 - z)))
        line = np.array(ring(path[i], far[i], 0.038))[:25]
        line[:, 2] += 1.05 + z - path[i][2]
        out.append(cubby.stitches(line, thread, cm(0.32), cm(0.18), cm(0.035)))
    return out


# ---- school bags -------------------------------------------------------------------------------------------------------

SEEN = 6.4  # Nobody ever sees the seams above this height.


def zipper(path, out, across, teeth, tape):
    """A strong zip along a line of points: cloth tape and two rows of teeth, 8 mm wide together, one tooth every 2.5 mm."""
    p = np.asarray(path, float)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    out, across = np.broadcast_to(np.asarray(out, float), p.shape), np.broadcast_to(np.asarray(across, float), p.shape)
    half = cm(0.95)
    strip = mesh("ZipTape", [tuple(q) for a, c in zip(p + out * 0.006, across) for q in (a - c * half, a + c * half)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(p) - 1)], tape)
    s = np.arange(0.02, far[-1], cm(0.25))
    q, across = (np.stack([np.interp(s, far, a[:, i]) for i in range(3)], 1) for a in (p + out * 0.022, across))
    side = np.where(np.arange(len(s)) % 2 == 0, 1.0, -1.0)[:, None]
    v, f, _ = cubby.tubes(np.stack([q + across * side * cm(0.40), q - across * side * cm(0.10)], 1), cm(0.085), 5)
    return [strip, cubby.one("Teeth", v, f, teeth)]


def slope(a, b):
    """The direction from each point of one line to the same point of the other."""
    d = b - a
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def keys(x, y, z):
    """A split ring, 2.5 cm wide, whose top is here, with the key of a house, 5.5 cm long, and that of a bicycle lock."""
    r, ring = cm(1.25), steel("#b4b1a9", 0.25)
    out = [wire([(x + math.cos(a) * r, y - 0.012 * math.sin(3 * a), z - r + math.sin(a) * r) for a in np.linspace(0, math.tau, 24, endpoint=False)], cm(0.11), ring, True, "KeyRing")]
    hole = Mat("KeyHole", "#1d1a17", "Matte", 0.9)
    for turn, color, wide, long, dy in ((9, "#b8924c", 2.3, 5.5, 0.03), (-24, "#a9a79f", 1.7, 3.8, -0.03)):
        m, w, h, t = books.brushed(color, 0.3), cm(wide), cm(long), cm(0.2)
        key = [cubby.plaque(-w / 2, w / 2, -w * 0.9, 0, t / 2, -t / 2, w * 0.42, 0.01, m), cubby.plaque(-w * 0.17, w * 0.17, -h, -w * 0.8, t / 2, -t / 2, 0.03, 0.01, m)]
        for i, far in enumerate((0.5, 1.0, 0.65, 0.9, 0.4)):  # Its teeth.
            key.append(kit.box(w * 0.15, w * (0.17 + 0.16 * far), -t / 2, t / 2, -h + 0.05 + i * cm(0.42), -h + 0.05 + (i + 1) * cm(0.42), m, 0.006, 1, "Tooth"))
        key.append(kit.box(-w * 0.04, w * 0.02, -t / 2 - 0.002, 0, -h + 0.05, -w * 0.9, hole, 0, name="Groove"))
        key += at([lathe([(0, 0.0), (cm(0.3), 0.0)], hole, sides=20, name="Hole")], 0, -t / 2 - 0.002, -cm(0.55), tilt=90)
        out += at(key, x, y + dy, z - 2 * r + cm(0.55), roll=turn)
    return out


def zip_pull(x, y, z, mat, cord=None):
    """The slider and its tab, hanging down; with a cord through the tab, if wanted."""
    out = [cubby.plaque(x - cm(0.55), x + cm(0.55), z - cm(0.7), z + cm(0.7), y, y - cm(0.45), cm(0.25), 0.02, mat), cubby.plaque(x - cm(0.4), x + cm(0.4), z - cm(3.4), z - cm(0.4), y - cm(0.35), y - cm(0.55), cm(0.35), 0.012, mat),
           kit.wire([(x - cm(0.25), y - cm(0.45), z - 0.05), (x - cm(0.2), y - cm(0.8), z), (x + cm(0.2), y - cm(0.8), z), (x + cm(0.25), y - cm(0.45), z - 0.05)], cm(0.12), mat)]
    if cord:
        k = Mat("Cord" + cord, cord, "Satin", 0.55).mottle(0.08, 12)
        out.append(wire([(x, y - cm(0.6), z - cm(3.0)), (x - 0.05, y - cm(0.75), z - cm(4.2)), (x - 0.03, y - cm(0.7), z - cm(6.0)), (x + 0.04, y - cm(0.7), z - cm(6.0)), (x + 0.05, y - cm(0.8), z - cm(4.2)), (x, y - cm(0.65), z - cm(3.0))], cm(0.14), k, name="Cord"))
    return out


def buckle(x, y, z):
    """A plastic buckle for a 2.5 cm strap: its two prongs show in the windows at its sides."""
    m, dark = nylon(), Mat("BuckleGap", "#0a0a0b", "Matte", 0.9)
    w, h = cm(1.9), cm(2.9)
    out = [cubby.plaque(x - w, x + w, z - h, z + h * 0.25, y, y - cm(0.9), cm(0.5), 0.03, m), cubby.plaque(x - w * 0.92, x + w * 0.92, z + h * 0.30, z + h, y, y - cm(0.8), cm(0.4), 0.03, m)]
    for s in (-1, 1):
        out.append(cubby.plaque(x + s * w * 0.78 - cm(0.32), x + s * w * 0.78 + cm(0.32), z - h * 0.48, z + h * 0.16, y - cm(0.9) + 0.002, y - cm(0.9) - 0.002, cm(0.3), 0.001, dark))
        out.append(cubby.plaque(x + s * w * 0.84 - cm(0.24), x + s * w * 0.84 + cm(0.24), z - h * 0.40, z + h * 0.10, y - cm(0.85), y - cm(0.95), cm(0.22), 0.01, m))
    for q in (-0.86, 0.72):
        out.append(cubby.plaque(x - w * 0.72, x + w * 0.72, z + q * h - cm(0.14), z + q * h + cm(0.14), y - cm(0.8), y - cm(0.97), cm(0.13), 0.01, dark))
    return out


def school_bag(color, w=cm(29), h=cm(41), deep=cm(16), seed=1, pocket="zip", foot=None, hang=False, thread=None, lean=0.0):
    """A school bag, 29 cm wide, 41 high and 16 deep. Its back is at Y = 0, its front at Y = -deep, and it stands on Z = 0.

    pocket: "zip" has a straight zip and a shining strip, "flap" closes with a strap and a buckle, "arch" has its zip along its round top.
    foot: the colour of a lower part of leather. hang: with the ends of its shoulder straps hanging below it. lean: how far its top falls back to the wall.
    Nobody sees its top, so the handle is missing."""
    high = cm(5.5)
    m, dark = cloth(color, foot=foot, high=high), cloth(shade(color, -0.30))
    line_ = thread or shade(color, 0.25)
    thread = Mat("BagThread" + line_, line_, "Matte", 0.8)
    tape, teeth = Mat("BagZip" + color, shade(color, -0.55), "Matte", 0.9), Mat("Teeth" + color, shade(color, -0.50), "Satin", 0.35)
    metal, sew = steel("#a7a299", 0.32), (cm(0.32), cm(0.16), cm(0.035))
    a, c, puff, bulge = w / 2, h * 0.42, 0.55, {"zip": 0.34, "flap": 0.45, "arch": 0.40}[pocket]
    line = cubby._arch(a, 0.05, h * 0.42, h, 2.9, 5.0, 64)
    front, back = -deep + puff + bulge + 0.08, -0.06
    body = cubby._Pillow(line, (0, c), front, puff, 2.8, 0.10, seed)
    out = [body.skin(m, 30)]
    # The side that goes around it, fuller in the middle, and creased where the bag has sunk down.
    crease = cubby._wave(line[:, 0] * 1.3, line[:, 1] * 1.3, seed + 7, 0.5)
    sag = lambda s: 1 + 0.035 * math.sin(s * math.pi)
    rings = [[(x * (sag(s) + 0.010 * q * math.sin(s * math.pi)), front + (back - front) * s, max(0.0, c + (z - c) * (1 + 0.020 * math.sin(s * math.pi) + 0.008 * q * math.sin(s * math.pi)))) for (x, z), q in zip(line, crease)] for s in np.linspace(0, 1, 13)]
    out.append(cubby.loft(rings, m, (False, True), "Side", False))
    low = [i for i in range(len(line)) if line[i, 1] < SEEN + 0.6]
    low = sorted(low, key=lambda i: math.atan2(line[i, 0], -(line[i, 1] - c)))  # From the top left down around the foot to the top right.
    seam = np.stack([line[low, 0] * 1.003, np.full(len(low), front - 0.006), c + (line[low, 1] - c) * 1.003], 1)
    v, f, _ = cubby.tubes(seam[None], cm(0.22), 8, 0, (0, 1, 0))
    out.append(cubby.one("Piping", v, f, dark))
    edge = body.ring(0.95, 0.006)[low]
    out.append(cubby.stitches(edge[edge[:, 2] > high if foot else edge[:, 2] > 0], thread, *sew))
    # The long zip of the bag goes up on both sides, in the middle of its side.
    share = 0.40
    for s in (-1, 1):
        mine = [i for i in low if line[i, 0] * s > a * 0.6 and line[i, 1] > h * 0.24]
        mine = sorted(mine, key=lambda i: line[i, 1])
        p = np.stack([line[mine, 0] * sag(share), np.full(len(mine), front + (back - front) * share), line[mine, 1]], 1)
        out += zipper(p, (s * 1.5, 0, 0), (0, 1, 0), teeth, tape)
    if foot:
        x = np.linspace(-a * 0.985, a * 0.985, 70)
        v, f, _ = cubby.tubes(body.at(x, np.full(70, high), 0.004)[None], cm(0.16), 7)
        out.append(cubby.one("FootSeam", v, f, dark))
        out.append(cubby.stitches(body.at(x, np.full(70, high - cm(0.5)), 0.010), thread, *sew))
    # The pocket.
    px, p0, p1, round_ = {"zip": (a * 0.76, cm(2.2), cm(17.5), 5.0), "flap": (a * 0.72, cm(3.0), cm(18.5), 6.0), "arch": (a * 0.78, cm(2.5), cm(21.0), 2.5)}[pocket]
    pc = (p0 + p1) / 2
    pl = cubby._arch(px, p0, pc, p1, round_, 5.0, 52)
    py = float(min(body.at(0, pc)[1], body.at(pl[:, 0], pl[:, 1])[:, 1].min()))  # In front of the bag everywhere, or its seam would sink into the cloth.
    pk = cubby._Pillow(pl, (0, pc), py - 0.06, bulge, 3.0, 0.06, seed + 3)
    out.append(pk.skin(m, 20))
    ring = pk.ring(1.0)
    rings = [ring * (1 - s) + (body.at(pl[:, 0] * 1.01, pc + (pl[:, 1] - pc) * 1.01) + (0, 0.04, 0)) * s + np.stack([pl[:, 0], 0 * pl[:, 0], pl[:, 1] - pc], 1) * 0.02 * math.sin(s * math.pi) for s in np.linspace(0, 1, 5)]
    out.append(cubby.loft(rings, m, (False, False), "PocketSide", False))
    v, f, _ = cubby.tubes(ring[None], cm(0.18), 7, 0, (0, 1, 0), True)
    out.append(cubby.one("PocketSeam", v, f, dark))
    inner = pk.ring(0.95, 0.006)
    out.append(cubby.stitches(np.concatenate([inner, inner[:1]]), thread, *sew))
    side = -1 if seed % 2 else 1
    if pocket == "zip":
        x = np.linspace(-px * 0.90, px * 0.90, 60)
        z = p1 - cm(3.2) + 0.03 * np.cos(x * 1.1 + seed)
        out += zipper(pk.at(x, z, 0.012), (0, -1, 0.15), slope(pk.at(x, z - 0.15), pk.at(x, z + 0.15)), teeth, tape)
        for dz in (cm(1.0), -cm(1.0)):
            v, f, _ = cubby.tubes(pk.at(x, z + dz, 0.008)[None], cm(0.17), 7)
            out += [cubby.one("Welt", v, f, m), cubby.stitches(pk.at(x, z + dz * 1.45, 0.008), thread, *sew)]
        q = pk.at(side * px * 0.72, p1 - cm(3.2))
        out += zip_pull(q[0], q[1] - 0.03, q[2], metal, "#e6b42c")
        # A strip that shines in the light of cars.
        x = np.linspace(-px * 0.955, px * 0.955, 50)
        z = p0 + cm(3.6)
        grid = [[tuple(p) for p in pk.at(x, np.full(50, z + e), 0.014)] for e in np.linspace(-cm(1.0), cm(1.0), 5)]
        n = len(x)
        out.append(mesh("Strip", [p for r in grid for p in r], [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(4) for i in range(n - 1)], Mat("Reflecting", "#c9ccca", "Satin", 0.30).mottle(0.05, 20)))
        for e in (-cm(0.8), cm(0.8)):
            out.append(cubby.stitches(pk.at(x, np.full(50, z + e), 0.018), thread, *sew))
    elif pocket == "arch":
        up = [i for i in range(len(pl)) if pl[i, 1] > pc - 0.35]
        up = sorted(up, key=lambda i: -math.atan2(pl[i, 1] - pc + 1.0, pl[i, 0]))
        k = 0.86
        p = pk.m + (pl[up] - pk.m) * k
        path = pk.at(p[:, 0], p[:, 1], 0.012)
        near, far = (pk.m + (pl[up] - pk.m) * q for q in (k - 0.06, k + 0.06))
        across = slope(pk.at(near[:, 0], near[:, 1]), pk.at(far[:, 0], far[:, 1]))
        out += zipper(path, (0, -1, 0.1), across, teeth, tape)
        for e in (-1, 1):
            out.append(cubby.stitches(path + across * e * cm(1.35) + (0, -0.002, 0), thread, *sew))
        q = path[-len(path) // 7]
        out += zip_pull(q[0], q[1] - 0.03, q[2], metal)
        low = [pk.at(q[0] + dx, q[2] - cm(dz))[1] for dx in (-0.2, 0.2) for dz in (4, 7, 10)]
        out += keys(q[0], min(q[1] - 0.10, min(low) - 0.06), q[2] - cm(2.9))
        # A leather patch in the middle.
        q = pk.at(0, pc - 0.1)
        out += [cubby.plaque(-cm(3.2), cm(3.2), q[2] - cm(2), q[2] + cm(2), q[1] + 0.03, q[1] - 0.055, cm(0.5), 0.012, Mat("Patch", "#9a6434", "Satin", 0.55).mottle(0.12, 9))]
        box_ = cubby.rounded(cm(5.6), cm(3.2), cm(0.35))
        out.append(cubby.stitches([(x, q[1] - 0.056, q[2] + z) for x, z in box_ + box_[:1]], Mat("PatchThread", "#e2cfa4", "Matte", 0.8), *sew))
        out += move([cubby.letters("explorer", cm(0.85), Mat("Pressed", "#5a3518", "Matte", 0.8), "Georgia Bold.ttf", 0.0006)], (0, q[1] - 0.0565, q[2]), tilt=90)
    else:
        # The flap lies over the upper half, and a strap goes from it down to the foot of the pocket.
        z0, z1 = pc - cm(0.5), p1 + cm(1.2)
        fl = cubby._arch(px * 1.03, z0, (z0 + z1) / 2, z1, 9.0, 4.0, 48)
        mid = np.array((0, (z0 + z1) / 2))
        on = lambda k, lift: pk.at(*(mid + (fl - mid) * k).T, lift)
        rings = [on(1.0, 0.01), on(1.0, 0.075), on(0.985, 0.095), on(0.93, 0.10)] + [on(k, 0.10) for k in (0.75, 0.5, 0.25, 0.03)]
        for r in rings:  # Above the pocket it goes back to the bag.
            r[:, 1] = np.where(r[:, 2] > p1 - 0.2, np.maximum(r[:, 1], pk.at(r[:, 0] * 0.98, np.full(len(r), p1 - 0.2), 0.10)[:, 1]), r[:, 1])
        out.append(cubby.loft(rings, m, (False, True), "Flap", False))
        v, f, _ = cubby.tubes(on(1.0, 0.07)[None], cm(0.18), 7, 0, (0, 1, 0), True)
        out.append(cubby.one("FlapSeam", v, f, dark))
        out.append(cubby.stitches(np.concatenate([on(0.935, 0.104), on(0.935, 0.104)[:1]]), thread, *sew))
        web = webbing(shade(color, -0.45))
        z = np.linspace(p1 + 0.1, z0 - cm(0.5), 20)
        out.append(ribbon(pk.at(np.zeros(20), np.minimum(z, p1 - 0.1), 0.125) + np.stack([0 * z, 0 * z, z - np.minimum(z, p1 - 0.1)], 1), cm(2.5), cm(0.2), web))
        z = np.linspace(z0 - cm(1.5), p0 + cm(0.6), 14)
        out.append(ribbon(pk.at(np.zeros(14), z, 0.03), cm(2.5), cm(0.2), web))
        end = pk.at(np.full(8, 0.06), np.linspace(z0 - cm(4.0), p0 + cm(1.5), 8), 0.075) + np.linspace((0, 0, 0), (0.10, -0.10, 0), 8)
        out.append(ribbon(end, cm(2.5), cm(0.2), web))  # Its loose end.
        q = pk.at(0, z0 - cm(1.2), 0.03)
        out += buckle(0, q[1], q[2])
        out += bag_patch(pk, -px * 0.60, pc + cm(4.6), 0.104)
    if hang:
        for s in (-1, 1):
            p = smooth([(s * a * 0.60, -0.15, 0.6), (s * a * 0.62, -0.22, 0.0), (s * a * (0.60 + 0.03 * s), -0.30, -0.18), (s * a * (0.58 + 0.05 * s), -0.34, -0.20 - 0.06 * (2 + s))], 7)
            out.append(ribbon(p, cm(2.5), cm(0.2), webbing(shade(color, -0.45)), (0.2 * s, -1, 0)))
    if lean:
        move(out, tilt=-lean, about=(0, 0, 0))
    return out


def bag_patch(on, x, z, lift, r=cm(2.6)):
    """A round patch that somebody ironed on: a yellow star on dark felt."""
    q = np.linspace(0, math.tau, 48, endpoint=False)
    disc = lambda k, e: on.at(x + np.cos(q) * r * k, z + np.sin(q) * r * k, e)
    out = [cubby.loft([disc(k, e) for k, e in ((1, lift - 0.01), (1, lift + 0.025), (0.97, lift + 0.032), (0.6, lift + 0.032), (0.05, lift + 0.032))], cubby.felt("#1f2f4d"), (False, True), "Patch", False)]
    edge = disc(0.95, lift + 0.03)
    v, f, _ = cubby.tubes(edge[None], cm(0.16), 7, 0, (0, 1, 0), True)
    out.append(cubby.one("PatchEdge", v, f, Mat("PatchRim", "#e9bb3f", "Matte", 0.8)))
    star = cubby.soft([(math.sin(i * math.pi / 5) * r * (0.72 if i % 2 == 0 else 0.34), math.cos(i * math.pi / 5) * r * (0.72 if i % 2 == 0 else 0.34), 0) for i in range(11)], 3)[:-1]
    star = np.array([(p[0], p[1]) for p in star])
    out.append(cubby.loft([[tuple(p) for p in on.at(x + star[:, 0] * k, z + star[:, 1] * k, e)] for k, e in ((1, lift + 0.03), (1, lift + 0.05), (0.9, lift + 0.055), (0.5, lift + 0.055), (0.05, lift + 0.055))], cubby.felt("#e9bb3f"), (False, True), "Star", False))
    return out


def bottle(color="#2f8f8a", r=cm(3.7), long=cm(24)):
    """A drinking bottle of painted steel, 24 cm high, standing on Z = 0."""
    paint = Mat("BottlePaint" + color, color, "Satin", 0.30).mottle(0.04, 3)
    paint.bump(paint.noise((1, 1, 1), 55, 3), 0.10, 0.004)
    black, bare = plastic("#2b2c30", 0.4), steel("#b9b7b1", 0.25)
    out = [lathe([(0, 0), (r * 0.88, 0.0), (r * 0.95, 0.02), (r * 0.97, 0.05), (r * 0.97, 0.16), (0, 0.16)], bare, sides=64, name="Bottle")]
    out.append(lathe([(r * 0.97, 0.15), (r, 0.18), (r, long * 0.70), (r * 0.985, long * 0.735), (r * 0.92, long * 0.77), (r * 0.78, long * 0.805), (r * 0.72, long * 0.82)], paint, sides=64, name="Bottle"))
    out.append(lathe([(r * 0.70, long * 0.81), (r * 0.70, long * 0.84)], bare, sides=48, name="Bottle"))
    out.append(lathe([(r * 0.70, long * 0.84), (r * 0.80, long * 0.842), (r * 0.82, long * 0.85), (r * 0.82, long * 0.955), (r * 0.78, long * 0.97), (r * 0.5, long * 0.975), (0, long * 0.975)], black, sides=48, name="BottleCap"))
    for i in range(40):  # Grooves for the fingers.
        out += move([soft_box(r * 0.81, r * 0.835, -0.018, 0.018, long * 0.86, long * 0.945, black, 0.008, 1, "Rib")], turn=i * 9)
    wrap = lambda a, z: (math.sin(a / r) * (r + 0.006), -math.cos(a / r) * (r + 0.006), z)
    # A star that somebody got for good work, and a strip of tape with a name.
    star = cubby.soft([(math.sin(i * math.pi / 5) * cm(1.9 if i % 2 == 0 else 0.95), math.cos(i * math.pi / 5) * cm(1.9 if i % 2 == 0 else 0.95), 0.03) for i in range(11)], 3)[:-1]
    fine = [tuple(np.array(star[i]) * (1 - t) + np.array(star[(i + 1) % len(star)]) * t) for i in range(len(star)) for t in (0, 0.5)]
    out.append(cubby.loft([[wrap(p[0] * k - 0.12, long * 0.52 + p[1] * k) for p in fine] for k in (1, 0.8, 0.6, 0.4, 0.2, 0.02)], Mat("StarSticker", "#e9bb3f", "Satin", 0.4), (False, True), "Sticker", False))
    return out


# ---- obstacles ---------------------------------------------------------------------------------------------------------

def clipboard():
    """The bare board of a brown clipboard, its corners and where its top is."""
    with bpy.data.libraries.load(str(PHOTOS / "mod/clipboard/clipboard.blend")) as (_, there):
        there.objects = ["clipboard"]
    o = there.objects[0]
    bpy.context.collection.objects.link(o)
    d = o.data
    d.materials.clear()
    d.materials.append(masonite().m)
    v = np.array([p.co for p in d.vertices])
    # The board is the lowest few millimetres; whatever reaches higher is the clip.
    top = v[:, 2].min() + 0.0045
    bm = bmesh.new()
    bm.from_mesh(d)
    bmesh.ops.delete(bm, geom=[p for p in bm.verts if p.co.z > top + 0.0006], context="VERTS")
    # Beyond its straight end there is a loop to hang it up by, which would stick in the notebooks.
    end = -v[:, 1].min()
    cut = bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, end, 0), plane_no=(0, 1, 0), dist=1e-5, clear_outer=True)["geom_cut"]
    bmesh.ops.holes_fill(bm, edges=[e for e in cut if isinstance(e, bmesh.types.BMEdge) and e.is_boundary])
    bm.to_mesh(d)
    bm.free()
    for f in d.polygons:
        f.material_index = 0
    return o, v[v[:, 1] <= end + 1e-5], top


def board_clip(x, wide=cm(12)):
    """The clip at the top end of the board, which is at this X: one bent sheet of nickel plate, 12 cm wide and 1 cm high, with its spring. Flat enough to walk over."""
    m = chrome()
    side = [(x - cm(3.6), 0.012), (x - cm(3.45), 0.055), (x - cm(3.1), 0.10), (x - cm(2.4), 0.155), (x - cm(1.7), 0.17), (x - cm(1.1), 0.145), (x - cm(0.7), 0.10), (x - cm(0.55), 0.03)]
    p = smooth([(a, 0, b) for a, b in side], 4)
    g = np.gradient(p, axis=0)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    rows = []
    for i, (a, t) in enumerate(zip(p, g)):
        half = wide / 2 - cm(0.9) * max(0.0, 1 - i / 7) ** 2 - cm(1.5) * max(0.0, (i - len(p) + 9) / 8) ** 2  # Round corners in front and behind.
        n = np.array((-t[2], 0, t[0])) * cm(0.07)
        rows.append([tuple(a + n * e + (0, half * s, 0)) for s, e in ((-1, 0), (-1, 1), (1, 1), (1, 0))])
    out = [cubby.loft(rows, m, name="Clip")]
    out.append(kit.cylinder(cm(0.28), -wide * 0.20, wide * 0.20, m, (x - cm(0.65), 0.05), 20, None, 0.01, "Y", "ClipSpring"))
    hole = Mat("ClipHole", "#2a2420", "Matte", 0.8)
    out += at([lathe([(0, 0.0), (cm(0.45), 0.0), (cm(0.5), 0.012), (cm(0.6), 0.0)], m, sides=28, name="ClipHole"), lathe([(0, 0.004), (cm(0.42), 0.004)], hole, sides=24, name="ClipHole")], x - cm(1.7), 0, 0.184)
    return out + [q for y in (-wide * 0.33, wide * 0.33) for q in at([lathe([(0, 0.035), (cm(0.25), 0.028), (cm(0.4), 0.0)], m, sides=20, name="Rivet")], x - cm(2.1), y, 0.175)]


def clipboard_ramp(run=6.2, rise=1.3, d=cm(23)):
    """A brown clipboard, 23 x 32 cm, that leans on the notebooks: its top rises from 0 to 1.3, its front edge is at Y = -0.8. The list under its clip is half filled in."""
    o, v, top = clipboard()
    even = v[v[:, 2] < top + 0.0004]
    lo, hi = even.min(0), even.max(0)
    a, long = math.atan2(rise, run), math.hypot(run, rise) - 0.06
    # Its own Y, with the clip at the far end, becomes our X.
    sx, sy = long / (hi[1] - lo[1]), d / (hi[0] - lo[0])
    s = 1 if v[v[:, 2] > top + 0.002][:, 1].mean() > (lo[1] + hi[1]) / 2 else -1
    m = Matrix(((0, s * sx, 0, 0), (-s * sy, 0, 0, 0), (0, 0, (sx + sy) / 2, 0), (0, 0, 0, 1)))
    o.matrix_world = Matrix.Translation((long / 2, 0, 0)) @ m @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -top))
    low = (top - lo[2]) * (sx + sy) / 2
    w, h = cm(21.6), cm(27.9)
    sheets_ = []
    for i, (turn, dy) in enumerate(((0.9, -0.03), (-0.7, 0.03), (0.0, 0.0))):
        sheets_ += at([page(w, h, "hooks_signout", 0.03 if i == 2 else 0.01, i)], long - cm(1.3) - h / 2, dy, 0.001 + 0.006 * i, -90 + turn)
    # Its lower edge rests on the bench, and so its top begins a little above it.
    return at([o] + sheets_ + board_clip(long), -run / 2, -0.8 + d / 2, low * 0.55, roll=-math.degrees(a) + 0.4)


def composition(cover, seed=1, spine="front", tape="#1f1d20", w=cm(24), d=cm(19), h=1.3 / 6):
    """A composition book lying on Z = 0: two marbled covers, two hundred pages and a taped spine, which faces the player or the wall."""
    rng, t = random.Random(seed), cm(0.11)
    s = 1 if spine == "front" else -1
    marble = printed("hooks_book%d" % cover, 0.45)
    edge = Mat("BoardEdge", "#3a3632", "Matte", 0.9)
    out = at([plate(w, d, t, marble, cm(1.1), edge, (1, 1, 0, 0))], 0, 0, h - t) + at([plate(w, d, t, edge, cm(1.1), edge, (1, 1, 0, 0))])
    # The pages were cut together with the covers, so they end where the covers do.
    leaves = sheets("#ece5d3", "#b9ad92", 34)
    out.append(plate(w - 0.02, d - 0.03, h - 2 * t, leaves, cm(1.1), leaves, (1, 1, 0, 0)))
    move(out[-1:], (0, 0.0, t))
    # A strip of black cloth, 2 cm wide on each cover, around the back.
    cloth_ = Photo("Spine" + tape, "rough_linen", tape, 2.4, 0.8, 0.5, 0.8, sat=0.1).worn(shade(tape, 0.3), 0.35, 0.02)
    wide, n = cm(2.1), 9
    line = [(-d / 2 + wide, h + 0.004)] + [(-d / 2 - 0.004 - math.sin(a) * 0.026, h / 2 + math.cos(a) * (h / 2 + 0.004)) for a in np.linspace(0, math.pi, n)] + [(-d / 2 + wide, -0.0)]
    out.append(mesh("Tape", [(x, y, z) for x in (-w / 2 + 0.004, w / 2 - 0.004) for y, z in line], [(i, i + 1, len(line) + i + 1, len(line) + i) for i in range(len(line) - 1)], cloth_))
    return at(out, turn=0 if s > 0 else 180)


def notebook_pile(w=9.6, d=cm(19), h=1.3):
    """Two piles of six composition books next to each other, 9.6 long, their front at Y = -0.8 and their flat tops at h."""
    rng = random.Random(8)
    out = []
    for pile, x in enumerate((-w / 4, w / 4)):
        for i in range(6):
            last = i == 5
            k = 0.25 if last else 1.0
            look = ("front", "back", "front", "front", "back", "front") if pile == 0 else ("back", "front", "front", "back", "front", "front")
            tape = ("#1f1d20", "#7d2a26", "#1f1d20", "#24406b", "#1f1d20", "#1f1d20")[(i + pile * 2) % 6] if not last else "#1f1d20"
            one = composition(1 + (i + pile + 1) % 2, i + 10 * pile, look[i], tape)
            out += at(one, x + rng.uniform(-0.07, 0.07) * k, -0.8 + d / 2 + 0.05 + rng.uniform(-0.05, 0.09) * k, i * h / 6, rng.uniform(-1.3, 1.3) * k)
    return out


def rubber_band(w, d, z0, z1, along, wide=cm(0.35), thick=cm(0.1), color="#b5713c"):
    """A flat rubber band around a pile of this size, at X = 0 or Y = 0 of it. along: "X" or "Y", the way it goes around."""
    far, r = (w if along == "X" else d), 0.03
    loop = [(a, b + (z0 + z1) / 2) for a, b in cubby.rounded(far + thick, z1 - z0 + thick, r, 4)]
    mid = np.array((0, (z0 + z1) / 2))
    rings = []
    for p in loop + loop[:1]:
        e = (np.array(p) - mid)
        e = np.array((math.copysign(1, e[0]) if abs(e[0]) > far / 2 - r else 0, math.copysign(1, e[1]) if abs(e[1]) > (z1 - z0) / 2 - r else 0)) * thick / 2
        q = []
        for s, k in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            a, b = p[0] + e[0] * k, p[1] + e[1] * k
            q.append((a, s * wide / 2, b) if along == "X" else (s * wide / 2, a, b))
        rings.append(q)
    m = Mat("Band" + color, color, "Satin", 0.55).mottle(0.06, 10)
    m.b.inputs["Subsurface Weight"].default_value = 0.1
    return cubby.loft(rings, m, (False, False), "RubberBand")


def flash_cards(top="a", seed=1, h=1.3):
    """A thick pile of flash cards with two rubber bands around it: 9.5 x 7.5 cm and 6.5 high. Its flat top is at h."""
    w, d = cm(9.5), cm(7.5)
    rng, n = random.Random(seed), 9
    t, out = h / n, []
    edges = [sheets(c, k, 40) for c, k in (("#f3ecdb", "#b5a888"), ("#ece3cc", "#a89a78"), ("#f6efd9", "#c2b48f"))]
    x, y = 0.0, 0.0
    for i in range(n):  # Packs of two dozen cards that stayed together. The single cards are only drawn on their sides: gaps as fine as that flicker in the game.
        x, y = x * 0.5 + rng.uniform(-0.035, 0.035), y * 0.5 + rng.uniform(-0.016, 0.016)
        last, m = i == n - 1, edges[rng.randrange(3)]
        out += at([plate(w, d, t, printed("hooks_card_" + top, 0.45) if last else m, cm(0.5), m)], x * (not last), y * (not last), i * t, rng.uniform(-0.5, 0.5) * (not last))
    return out + at([rubber_band(w + 0.03, d + 0.05, 0.01, h, "Y", color="#b5713c")], -0.80, 0, 0, 1.5) + at([rubber_band(w + 0.03, d + 0.05, 0.01, h, "Y", color="#3f6fa5")], 0.84, 0, 0, -2)


def broken_cards():
    """What is left of any of the piles: flash cards strewn flat, some of them face down, and the rubber band that snapped.

    The cards that were on top of the piles, a and b, lie far below, because they would tell that it is always the same heap."""
    rng = random.Random(11)
    w, d, t = cm(9.5), cm(7.5), cm(0.06)
    backs = [Mat("CardBack" + c, c, "Matte", 0.6).mottle(0.03, 2) for c in ("#dfc76b", "#d68f98", "#86aecb", "#93bd8c")]
    edge, out = paper("#e6dec9"), []
    spots = ((-0.62, 0.34, 24, 0), (0.55, 0.42, -15, "a"), (0.02, 0.40, 62, 1), (-0.72, -0.28, -12, "b"), (0.70, -0.20, 38, 2), (0.10, 0.10, -32, "e"), (-0.30, -0.12, 9, 3), (0.62, 0.10, 12, "m"), (0.16, -0.34, -7, "s"), (-0.58, 0.02, 31, "t"))
    for i, (x, y, turn, what) in enumerate(spots):
        mat = backs[what] if isinstance(what, int) else printed("hooks_card_" + what, 0.45)
        out += at([plate(w, d, t, mat, cm(0.5), edge)], x, y, 0.004 + i * 0.016, turn, rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5))
    # It lies on top of the cards, in the curls in which it jumped away, across their pictures and not across the words.
    band = smooth([(1.06, 0.02, 0.17), (0.90, -0.30, 0.175), (0.60, -0.38, 0.17), (0.40, -0.14, 0.175), (0.24, 0.10, 0.185), (-0.02, 0.14, 0.185), (-0.20, 0.36, 0.19), (-0.46, 0.34, 0.19), (-0.54, 0.60, 0.185), (-0.28, 0.80, 0.18)], 9)
    return out + [ribbon(band, cm(0.35), cm(0.1), Mat("Band#b5713c", "#b5713c", "Satin", 0.55), (0, 0.3, 1), "RubberBand")]


def pin_box(w, d, seed=0, h=cm(4.25)):
    """A clear plastic box full of pushpins, its lid closed, and a few pins that did not make it into the box."""
    rng = random.Random(seed + 5)
    see, t = clear(), cm(0.14)
    out = [kit.box(-w / 2 + t, w / 2 - t, -d / 2 + t, d / 2 - t, t, t + 0.01, paper("#e9e4d6"), 0, name="Insert"),
           kit.box(-w / 2 + t, w / 2 - t, d / 2 - t - 0.012, d / 2 - t, t, h - 0.03, paper("#2f62a8"), 0, name="Insert")]  # The card that the shop had put in, as high as the box, so that one never looks through two clear walls into nothing.
    kinds = []
    for c in PINS:
        both = pushpin(c, sides=14)
        kinds.append(both)
    far = Matrix.Translation((0, 0, -cm(1.3)))
    nx, ny, nz = 4, round((d - 0.3) / 0.27), 4
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                x = (i + 0.5) / nx * (w - 0.30) - (w - 0.30) / 2 + rng.uniform(-0.03, 0.03)
                y = (j + 0.5) / ny * (d - 0.32) - (d - 0.32) / 2 + rng.uniform(-0.03, 0.03)
                place = Matrix.Translation((x, y, 0.20 + k * 0.145 + rng.uniform(-0.01, 0.01))) @ Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau))).to_matrix().to_4x4() @ far
                for o in kinds[rng.randrange(len(kinds))]:
                    q = o.copy()
                    bpy.context.collection.objects.link(q)
                    q.matrix_world = place
                    out.append(q)
    for both in kinds:
        for o in both:
            bpy.data.objects.remove(o)
    # The box, its lid, which goes over it a little way, and its thick edges. They are pale, not clear, because what one sees through cannot be photographed sharply.
    rim = Mat("ClearEdge", "#dfe9ec", "Gloss", 0.15)
    lip = cm(1.1)
    out += [cubby.tub(w - 0.03, d - 0.03, cm(0.35), [(0.0, 0.0), (0.0, h - 0.06)], see, (False, False), 4, "Box"), cubby.tub(w, d, cm(0.4), [(0.0, h - lip), (0.0, h - 0.03), (0.025, h)], see, (False, True), 4, "Lid")]
    for z, r in ((0.02, 0.02), (h - lip, 0.018), (h - 0.022, 0.022)):
        line = [(x, y, z) for x, y in cubby.rounded(w - 0.02, d - 0.02, cm(0.4), 4)]
        v, f, _ = cubby.tubes(np.array(line)[None], r, 6, 0, (0, 0, 1), True)
        out.append(cubby.one("Edge", v, f, rim))
    # What it is, on the lid and read from the front.
    tag = [plate(cm(4.2), cm(3.0), 0.004, paper("#f6f1e4"), cm(0.3))] + at([plate(cm(4.2), cm(1.2), 0.005, Mat("TagRed", "#b8342c", "Satin", 0.5), cm(0.3))], 0, cm(0.9), 0.0005)
    tag += at([cubby.letters("PUSH PINS", cm(0.48), Mat("TagWhite", "#fbf7ec", "Satin", 0.5), "Arial Bold.ttf", 0.0005)], 0, cm(0.9), 0.007) + at([cubby.letters("100", cm(0.95), ink("#33302f"), "Arial Bold.ttf", 0.0005)], 0, -cm(0.5), 0.005)
    out += at(tag, 0.02, -d * 0.16, h + 0.001, 2)
    for x, y, c, turn in (((-0.92, -0.55, 0, 40), (0.95, -0.80, 2, -65), (0.86, 0.35, 1, 120)) if seed == 0 else ((-0.95, 0.40, 3, 150), (0.90, -0.60, 0, 25), (-0.86, -0.75, 4, -30))):
        out += fallen_pin(x, y, PINS[c], turn)
    return out


# ---- what lies in front of the big bag ---------------------------------------------------------------------------------

def scarf(x0=51.9, bend=54.7, seed=2):
    """A knitted scarf, 18 cm wide. It lies along the front edge of the bench, half of it hanging down, and at the right all of it slides over the edge and out of the picture.

    Made where it lies, with the top of the bench at Z = 0."""
    w, r = cm(18), 2.35
    y0 = 0.86 - w / 2
    path = [(x, y0) for x in np.arange(x0, bend, 0.07)] + [(bend + math.sin(a) * r, y0 - r + math.cos(a) * r) for a in np.linspace(0, math.pi / 2, 52)]
    path += [(bend + r, y) for y in np.arange(y0 - r - 0.07, -3.66, -0.07)]
    p = np.array(path)
    g = np.gradient(p, axis=0)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    left = np.stack([-g[:, 1], g[:, 0]], 1)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    nose = 0.17

    def lay(x, y, lift):
        """From a place on a flat table to the bench: what reaches beyond its front edge goes around that and down."""
        e = FRONT + nose - y
        if e <= 0:
            return (x, y, lift)
        a = min(e / nose, math.pi / 2)
        down = max(0.0, e - nose * math.pi / 2)
        return (x, FRONT + nose - math.sin(a) * (nose + lift), -nose + math.cos(a) * (nose + lift) - down)
    q = np.linspace(-1, 1, 53)
    v, uv = [], []
    for c, l, s in zip(p, left, far):
        for k in q:
            x, y = c + l * k * w / 2
            # Long soft folds, deepest where it bends, and edges that roll in and lie on the wood.
            bent = math.exp(-((s - 4.4) / 2.2) ** 2)
            fold = 0.07 * (1 + math.sin(k * 5.2 + 0.5 * math.sin(s * 0.8) + 0.9)) * (0.45 + 1.3 * bent) + 0.05 * noise.noise(Vector((x * 0.9, y * 0.9, 4.0)))
            end = min(1.0, (s / 0.12 + 0.02)) ** 0.5
            lift = (0.15 + max(0.0, fold)) * max(0.0, 1 - abs(k) ** 9) ** 0.5 * end + 0.012
            v.append(lay(x, y, lift))
            uv.append((k * w / 2, s))
    n, t = len(q), len(p)
    f = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(t - 1) for j in range(n - 1)]
    bands = ((0.45, 0.95), (1.25, 1.75), (2.05, 2.55), (6.6, 7.1), (7.4, 7.9))
    wool = knit("#a93a2c", bands, "#e3cda2", "UV")
    out = [cubby.one("Scarf", v, np.array(f)[:, ::-1], wool, uv)]
    # The fringe: bundles of eight threads, knotted right at the edge. Those beyond the edge of the bench hang down.
    rng, yarn = random.Random(seed), Mat("Fringe", "#a93a2c", "Matte", 0.95).mottle(0.18, 14)
    threads, knots = [], []
    for j in range(13):
        k = -0.94 + 1.88 * j / 12
        y = y0 + k * w / 2
        knots.append(lay(x0 - 0.05, y, 0.07))
        for i in range(8):
            sway, long, phase = rng.uniform(-0.20, 0.20), cm(7.0) * rng.uniform(0.75, 1.1), rng.uniform(0, math.tau)
            line = []
            for u in np.linspace(0, 1, 22):
                wave = 0.030 * math.sin(u * 15 + phase) * u
                a, b = x0 - u * long, y + (i - 3.5) * (0.010 + 0.028 * min(1, u * 3)) + sway * u ** 1.5 + wave
                if y < FRONT:  # Gravity.
                    a, b = x0 - long * 0.30 * (1 - (1 - u) ** 2), b - long * 0.85 * u ** 1.6
                line.append(lay(a, b, 0.022 + 0.035 * (i % 3) * (1 - u * 0.6) + 0.03 * abs(math.sin(u * 5 + phase)) * u))
            threads.append(line)
    vv, ff, _ = cubby.tubes(np.array(threads), cm(0.10), 6)
    out.append(cubby.one("Fringe", vv, ff, yarn))
    return out + [ball(*c, cm(0.36), yarn, 8) for c in knots]


def mitten(color="#2f7a6b", cuff="#e3d2ae", thumb=1):
    """A child's knitted mitten lying on its back, 17 cm long along Y and 2.5 cm high."""
    def pad(line, high, mat, z0=0.0, flat_=1.0):
        p = np.array(line)
        mid = p.mean(0)
        rings = []
        for s, z in [(0.93, 0.0), (0.975, 0.10), (1.0, 0.27), (0.995, 0.42), (0.965, 0.58), (0.91, 0.72), (0.82, 0.84), (0.68, 0.93), (0.50, 0.98), (0.3, 1.0), (0.1, 1.0), (0.02, 1.0)]:
            q = mid + (p - mid) * s
            rings.append([(x, y, z0 + z * high * (1 + 0.16 * noise.noise(Vector((x * 1.1, y * 1.1, 2.0))))) for x, y in q])
        return cubby.loft(rings, mat, (True, True), "Mitten", False)
    m, k = knit(color, wide=cm(0.55), high=cm(0.42)), knit(cuff, wide=cm(0.75), high=cm(0.42))
    f = lambda line, n: backdrops_room.smooth([(x * thumb, y) for x, y in line][::thumb], n)
    hand = f([(0.76, -0.62), (0.86, 0.1), (0.86, 0.9), (0.62, 1.52), (0.0, 1.74), (-0.62, 1.52), (-0.86, 0.9), (-0.86, 0.1), (-0.76, -0.62), (0.0, -0.70)], 8)
    thumb_ = f([(0.56, -0.28), (0.98, 0.0), (1.34, 0.42), (1.42, 0.82), (1.22, 0.98), (0.98, 0.82), (0.72, 0.5), (0.48, 0.2)], 8)
    wrist = f([(0.80, -1.62), (0.84, -1.1), (0.80, -0.54), (0.0, -0.50), (-0.80, -0.54), (-0.84, -1.1), (-0.80, -1.62), (0.0, -1.68)], 7)
    return [pad(hand, cm(2.4), m), pad(thumb_, cm(1.8), m), pad(wrist, cm(2.1), k)]


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    for name, a, b in (("HooksBenchA", LEFT, 48.0), ("HooksBenchB", 48.0, RIGHT)):
        lv.part(name, a, b, lambda: at(bench(LEFT, RIGHT) + litter(), 0, 0, FLOOR), share="hooksbench", shape=lambda a=a, b=b: bench_shape(a, b), sides=False)
    lv.part("HooksChessBox", STEP, RIGHT, lambda: at(chess_box(), (STEP + RIGHT) / 2, FRONT + 0.04, FLOOR), shape=lambda: [lv.slab(STEP + 0.02, RIGHT - 0.02, FRONT + 0.04, FRONT + 0.04 + cm(33.3), FLOOR, FLOOR + HIGH)])
    for name, a, b in (("HooksWallA", LEFT, SEAM), ("HooksWallB", SEAM, RIGHT)):
        lv.part(name, a, b, lambda a=a, b=b: hook_wall(a, b), "set", 9.4, origin=((a + b) / 2, WALL, FLOOR), wide=True, ppu=110, shape=lambda a=a, b=b: hook_wall_shape(a, b))

    def put(name, half, make, x, y, z=0.0, turn=0.0, roll=0.0, order=None, low=0.0):
        """low: how far it reaches below its own zero, for things that do not stand on something."""
        lv.part(name, x - half, x + half, lambda: at(make(), x, y, FLOOR + z, turn, roll=roll), "set", order or y, origin=(x, y, FLOOR + z + low), ppu=140)
    rail = WALL - cm(1.8) - 0.01  # Whatever hangs from above lies against the rail.
    put("HooksHook", 0.8, hook, HOOK, rail, RAIL, order=9.0, low=-0.92)
    put("HooksPassGreen", 0.9, lambda: hall_pass("#3c8a4c", 5), 34.5, rail - 0.12, 0.65, order=8.9)
    put("HooksPassBlue", 0.9, lambda: hall_pass("#2b5fae", 1), 42.5, WALL - 1.30, 1.45, order=7.9)
    put("HooksBagRed", 3.1, lambda: school_bag("#a3221f", deep=cm(15), seed=1, pocket="zip", hang=True), 38.0, rail, 1.75, roll=1.2, order=7.0, low=-0.46)
    put("HooksCoat", 3.8, raincoat, 47.2, rail - 0.06, 1.55, order=8.4)
    # The one on the bench pushes the way towards the player. The other stands behind the box with the chess men.
    put("HooksBagBlue", 3.1, lambda: school_bag("#33568c", deep=cm(17), seed=4, pocket="flap", foot="#7a4a26", thread="#c9a86a", lean=8), 53.05, 7.95, 0.0, 2, order=6.0)
    put("HooksBagGreen", 3.0, lambda: school_bag("#2a6540", w=cm(27.5), deep=cm(14), seed=3, pocket="arch"), 59.05, WALL - 0.26, 0.0, -1, order=7.5)
    put("HooksBottle", 0.9, bottle, 57.0, 5.45, turn=-14)
    lv.part("HooksScarf", 50.1, 58.6, lambda: at(scarf() + at(mitten(thumb=-1), 56.5, 0.0, 0.28, 76), 0, 0, FLOOR), "set", 0.0, origin=(54.4, 0.0, FLOOR - 3.59))
    put("HooksPencil", 2.0, lambda: pencil("#d9a02b", thick=cm(0.9)), 46.6, -0.33, 0.0, 1.5)
    lv.part("BrokenCards", -1.5, 1.5, lambda: at(broken_cards(), 0, 2.0, 0), "loose", origin=(0, 2.0, 0), alone=True)


BLOCKS = {
    "ClipboardRamp": lambda b: (clipboard_ramp, 0.8),
    "NotebookPile": lambda b: (notebook_pile, 0.8),
    "FlashCards": lambda b: (lambda s=int(b["x0"]): flash_cards("a" if s < 40 else "b", s), None),
    "PinBox": lambda b: (lambda w=b["x1"] - b["x0"], d=b["z1"] - b["z0"], s=int(b["x0"] > 45): pin_box(w, d, s), None),
}


# ---- the far wall ------------------------------------------------------------------------------------------------------

def cork_board(x0, x1, z0, z1, seed=1):
    """A cork board in an oak frame 3 cm wide, its back at Y = 0."""
    f, t = cm(3.0), cm(1.6)
    return [flat(x0 + 0.1, x1 - 0.1, -0.07, 0, z0 + 0.1, z1 - 0.1, cork(), 0, name="Cork"),
            board(x0, x1, -t, 0, z0, z0 + f, "X", seed, "honey", 0.035), board(x0, x1, -t, 0, z1 - f, z1, "X", seed + 1, "honey", 0.035),
            board(x0 + 0.004, x0 + f, -t + 0.006, 0, z0 + f + 0.004, z1 - f - 0.004, "Z", seed + 2, "honey", 0.03), board(x1 - f, x1 - 0.004, -t + 0.006, 0, z0 + f + 0.004, z1 - f - 0.004, "Z", seed + 3, "honey", 0.03)]


def flyer(title, color, seed, picture=None, w=cm(21), h=cm(29.7)):
    """A notice as schools print them: a big title on a band, perhaps a picture, and lines of print. Its middle is at the origin."""
    rng = random.Random(seed)
    bow = lambda b: -0.02 - 0.30 * max(0, 0.45 - b) ** 1.5
    out = [mesh("Flyer", [((a / 10 - 0.5) * w, bow(b / 10), (b / 10 - 0.5) * h) for b in range(11) for a in range(11)],
                [(j * 11 + i, j * 11 + i + 1, j * 11 + i + 12, j * 11 + i + 11) for j in range(10) for i in range(10)], paper(("#f6efdd", "#f3e7c4", "#eef0ea")[seed % 3]))]
    out.append(soft_box(-w / 2 + 0.25, w / 2 - 0.25, -0.030, -0.022, h / 2 - 1.15, h / 2 - 0.3, Mat("FlyerBand" + color, color, "Matte", 0.8), 0, 1, "Band"))
    out += move([cubby.letters(title, min(0.42, (w - 0.9) / len(title) / 0.80), Mat("FlyerPrint", "#fbf5e6", "Matte", 0.8), "Arial Rounded Bold.ttf", 0.0006)], (0, -0.032, h / 2 - 0.72), tilt=90)
    z = h / 2 - 1.4
    if picture:
        size_ = bpy.data.images.load(str(backdrops_room.DRAWINGS / (picture + ".jpg")), check_existing=True).size
        pw = min(w * 0.72, h * 0.40 * size_[0] / size_[1])
        out += at(taken(backdrops_room.sheet, picture, 0, 0, pw, 0.0, 0.0, 0.01, seed), 0, -0.02, z - pw * size_[1] / size_[0] / 2)
        z -= 0.2 + pw * size_[1] / size_[0]
    while z > -h / 2 + 0.5:  # Lines of print half a centimetre high.
        out.append(kit.box(-w * 0.40, w * 0.40 * rng.uniform(0.5, 1), bow(z / h + 0.5) - 0.014, bow(z / h + 0.5) - 0.010, z - 0.05, z + 0.05, ink("#6d6a68"), 0, name="Print"))
        z -= cm(1.3)
    return out + pin(0, -0.03, h / 2 - 0.15, PINS[seed % 4])


def wall(width):
    """More of the same wall: cream paint and two big cork boards, of which one sees the lower half. Stands on Z = 0 at Y = 0 for backdrops_hall.py."""
    flat(-3, width + 3, 0, 0.5, -0.5, 14, plaster(), 0, name="Plaster")
    bench(-3, width + 3, 0.02, 5, False, -8.0)
    board(-3, width + 3, -cm(1.5), 0, 0.0, cm(7), "X", 71, "honey", 0.05)
    edges = ((-1.0, 14.4), (16.2, width + 1.5))
    for i, (a, b) in enumerate(edges):
        at(cork_board(a, b, 1.9, 16.0, 60 + 5 * i), 0, 0, 0)
    for i, (name, x, low, turn) in enumerate((("HouseBlue", 3.0, 3.0, 2), ("CatOrange", 3.6, 8.2, -3), ("Family", 11.0, 3.3, -2), ("Boat", 11.3, 8.6, 2), ("TreeAutumn", 20.0, 3.1, 2), ("Fish", 19.9, 9.0, -2), ("Butterfly", 28.6, 3.4, -3), ("FlowerRed", 28.9, 9.1, 3))):
        at(drawn(name, x, low, turn, i, cm(21) if name in ("TreeAutumn", "CatOrange", "FlowerRed") else cm(29.7)), 0, -0.075)
    for i, (words, c, x, z, turn, what) in enumerate((("BOOK FAIR", "#b8473c", 7.0, 6.6, -2, None), ("SPRING SHOW", "#3c7a5a", 24.3, 6.3, 2, "FlowerPink"))):
        at(flyer(words, c, i, what), x, -0.075, z, roll=turn)
    for i, (words, c, x, z, turn, p) in enumerate((("milk money|due!", "#e9b7b0", 7.3, 11.0, 5, "#3d8a4e"), ("library|Tuesday", "#f0dd8a", 24.0, 10.9, -4, "#c23b34"))):
        at(sticky(words, c, i, p), x, -0.075, z, roll=turn)
    backdrops_room.dapple(width, 5)
