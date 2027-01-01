"""Zone 1 of level 2, the Chalkboard Tray: an aluminium chalk rail below a school's blackboard, and the way down to the coat bench.

Runs inside Blender, on top of real.py: one unit is five centimetres. See hallway.py for what a zone offers. What is written on
the blackboard and the dust on the rail are drawn by drawings_hall_tray.py. Everything that stands still is built right where it is
in the level, so that wood and metal run on from one part into the next.
"""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, noise

import backdrops_room as walls
import hall_hooks as hooks
import things_books as books
import things_boss as boss
import things_cubby as cubby
from kit import Mat, box, lathe, mesh, move, srgb
from real import Photo, at, cached, cm, shade, soft_box, steel
from things_art import sheet
from things_cubby import _edges, _maths, _mix, _place, _range, letters, loft, one, rounded, tub, tubes

DRAWINGS = Path(__file__).resolve().parent / "drawings/hall"
WIDE, HIGH, LONG, DEEP = 43.0, 6.9, 46.0, 4.6  # The slate and the rail, as drawings_hall_tray.py draws them.
STRIP = (-0.9, 1.1)  # Its front edge, as far down and as far back as drawings_hall_tray.py draws that.
TOP = 3.0  # Where heroes walk on the rail.
LIP, FACE, BACK = 0.45, 0.80, 4.95  # The front of the rail, how high that is, and where the blackboard stands.
WALL = 0.95  # The plaster below the rail.
LEFT, END = -20.6, 26.0  # The rail.
SLATE = (-20.3, 4.10)  # The lower left corner of the slate. Its frame is 5.5 centimetres wide.
FOOT = 1.06  # The ledge behind and below the ramp.
NOSING = cm(0.5)  # The strip of oak along its front,
FRONT = WALL - 0.95 - NOSING  # and where that is.


# ---- materials ---------------------------------------------------------------------------------------------------------

def _shown(m, name, u, v, color=True):
    """A drawing, laid over two of the thing's own directions. u, v: (axis, where it begins, how long it is)."""
    at_ = m.node("ShaderNodeCombineXYZ")
    for i, (axis, start, long) in enumerate((u, v)):
        m.link(_range(m, _place(m, axis), start, start + long), at_.inputs[i])
    t = m.node("ShaderNodeTexImage", interpolation="Cubic", extension="EXTEND")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    if not color:
        t.image.colorspace_settings.name = "Non-Color"
    m.link(at_.outputs[0], t.inputs[0])
    return t.outputs[0]


def _edge_marks(m):
    """Scratches, dents and chalk on the lip and the front of the rail. Their drawing is bent over the edge: it is as far along as Y and Z together."""
    at_ = m.node("ShaderNodeCombineXYZ")
    along = _maths(m, "ADD", _place(m, 1), _maths(m, "SUBTRACT", _place(m, 2), TOP + LIP))
    m.link(_range(m, _place(m, 0), -20.0, -20.0 + LONG), at_.inputs[0])
    m.link(_range(m, along, *STRIP), at_.inputs[1])
    t, s = m.node("ShaderNodeTexImage", interpolation="Cubic", extension="EXTEND"), m.node("ShaderNodeSeparateColor")
    t.image = bpy.data.images.load(str(DRAWINGS / "tray_face.jpg"), check_existing=True)
    t.image.colorspace_settings.name = "Non-Color"
    m.link(at_.outputs[0], t.inputs[0])
    m.link(t.outputs[0], s.inputs[0])
    fade = _range(m, along, STRIP[1] - 0.05, STRIP[1] - 0.45)  # Further back is the drawing of the dust.
    return [_maths(m, "MULTIPLY", o, fade) for o in (s.outputs[0], s.outputs[1], s.outputs[2])]


@cached
def aluminium(dusty=True):
    """Brushed along X, dulled by years of chalk. Dust makes it white and rough, fingers make it dark and greasy, and the front edge is scratched and dented.

    The brushing is three pixels wide and short. Finer or longer hair is lost with the noise of the photograph, and what stays looks like motion blur.
    """
    m = Mat("Aluminium%d" % dusty, "#b9b6af", "Metal", 0.40)
    hair = m.noise((0.30, 4.2, 4.2), 14, 5, 0.75)
    broad = m.noise((0.05, 1.2, 1.2), 2.4, 3, 0.6)
    line = _maths(m, "ADD", _maths(m, "MULTIPLY", hair, 0.85), _maths(m, "MULTIPLY", broad, 0.15))
    paint = m.ramp(line, [(0.37, "#9d9a93"), (0.52, "#c0bdb6"), (0.67, "#dcd9d1")])
    rough = _range(m, line, 0.35, 0.65, 0.50, 0.34)
    metal = 0.78
    if dusty:
        s = m.node("ShaderNodeSeparateColor")
        m.link(_shown(m, "tray_dust", (0, -20.0, LONG), (1, 0.45, DEEP), False), s.inputs[0])
        flat = m.node("ShaderNodeNewGeometry")
        n = m.node("ShaderNodeSeparateXYZ")
        m.link(flat.outputs["Normal"], n.inputs[0])
        up = _range(m, n.outputs[2], 0.55, 0.95)
        lies = _maths(m, "MULTIPLY", _maths(m, "MULTIPLY", _maths(m, "POWER", s.outputs[0], 1.5), up), 0.50)
        paint = _mix(m, _maths(m, "MULTIPLY", s.outputs[2], 0.34), paint, "#77736b")
        paint = _mix(m, _maths(m, "MULTIPLY", s.outputs[1], _maths(m, "MULTIPLY", up, 0.9)), paint, "#e4e2da")
        paint = _mix(m, lies, paint, "#dedad0")
        metal = _maths(m, "MULTIPLY", _maths(m, "SUBTRACT", 1.0, lies), metal)
        rough = _maths(m, "ADD", rough, _maths(m, "ADD", _maths(m, "MULTIPLY", lies, 0.6), _maths(m, "MULTIPLY", s.outputs[2], 0.10)), True)
        m.bump(s.outputs[0], 0.25, 0.010)
        m.bump(_maths(m, "SUBTRACT", 1.0, s.outputs[1]), 0.25, 0.006)
        bare, dent, chalky = _edge_marks(m)
        paint = _mix(m, _maths(m, "MULTIPLY", dent, 0.55), paint, "#5f5b54")
        paint = _mix(m, _maths(m, "MULTIPLY", bare, 0.85), paint, "#f1efe9")
        paint = _mix(m, _maths(m, "MULTIPLY", chalky, 0.8), paint, "#e9e6dd")
        metal = _maths(m, "MULTIPLY", _maths(m, "SUBTRACT", 1.0, chalky), metal)
        m.link(metal, m.b.inputs["Metallic"])
        m.bump(_maths(m, "SUBTRACT", 1.0, dent), 0.6, 0.02)
    else:
        m.b.inputs["Metallic"].default_value = metal
    # Knocks along the edges, where the metal is bare.
    paint = _mix(m, _maths(m, "MULTIPLY", _edges(m, 0.05), _range(m, m.noise((1, 1, 1), 5, 5, 0.7), 0.5, 0.7, 0, 0.5)), paint, "#dcdad4")
    m.paint(paint)
    m.link(rough, m.b.inputs["Roughness"])
    m.bump(hair, 0.10, 0.004)
    return m.bump(m.noise((0.25, 1, 1), 0.8, 2, 0.4), 0.10, 0.05)  # Long sheets of metal are never quite flat.


@cached
def plaster(color="#b9976f"):
    """Painted school plaster: a roller's fine skin, a few filled cracks and dirt."""
    m = Photo("Plaster" + color, "white_plaster_02", color, 7.0, 0.55, 0.22, 1.2, tones=0.07)
    return m.bump(m.noise((1, 1, 1), 16, 4, 0.6), 0.16, 0.02)


def _around(m, wide):
    """Lets the photograph of a board run along X and around its edges, the way a veneer does, instead of taking it up anew on every side."""
    at_ = m.node("ShaderNodeCombineXYZ")
    along, across = _place(m, 0), _maths(m, "SUBTRACT", _place(m, 2), _maths(m, "MULTIPLY", _place(m, 1), -1.0))
    m.link(_maths(m, "ADD", _maths(m, "DIVIDE", along, wide), 0.37), at_.inputs[1])
    m.link(_maths(m, "ADD", _maths(m, "DIVIDE", across, wide), 0.21), at_.inputs[0])
    for n in m.t.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "FLAT"
            m.link(at_.outputs[0], n.inputs["Vector"])
    return m


@cached
def frame_oak(color="#a8693a"):
    """Varnished oak of a school's blackboard: straight open grain along X, darker in the pores, rubbed along its edges. What stands is built lying down and then set up, and its grain with it."""
    m = Photo("FrameOak" + color, "oak_veneer_01_8k", color, 9.0, 1.25, 0.28, 0.80, 0.0, "Satin", 0.10, sat=0.85)
    _around(m, 9.0)
    pore = m.noise((0.10, 7, 7), 5, 5, 0.75)
    m.shade = _mix(m, _range(m, pore, 0.44, 0.34, 0, 0.6), m.shade, shade(color, -0.55))
    m.paint(m.shade)
    m.bump(pore, 0.16, 0.008)
    return m.worn("#d8a870", 0.55, 0.045)


@cached
def slate():
    m = Mat("Slate", "#3a5445", "Matte", 0.62)
    m.paint(_shown(m, "tray_board", (0, SLATE[0], WIDE), (2, SLATE[1], HIGH)))
    m.b.inputs["Specular IOR Level"].default_value = 0.35
    m.bump(m.noise((1, 1, 1), 55, 3, 0.6), 0.10, 0.004)
    return m.bump(m.noise((1, 1, 1), 0.35, 2, 0.4), 0.15, 0.10)


@cached
def chalk(color):
    """Pressed powder: dry, pitted, whiter where it has rubbed against the others."""
    m = Mat("Chalk" + color, color, "Matte", 0.96)
    rub = _range(m, m.noise((1, 1, 1), 4, 6, 0.7), 0.42, 0.72, 0, 0.65)
    paint = _mix(m, rub, color, shade(color, 0.45))
    paint = _mix(m, _range(m, m.noise((1, 1, 1), 24, 4, 0.7), 0.40, 0.30, 0, 0.55), paint, shade(color, -0.25))
    m.paint(paint)
    m.b.inputs["Specular IOR Level"].default_value = 0.15
    m.bump(m.noise((1, 1, 1), 7, 4, 0.6), 0.45, 0.04)
    m.bump(_range(m, m.noise((1, 1, 1), 15, 3, 0.6), 0.36, 0.30), 0.35, 0.02)  # Little holes where air was in the mould.
    return m.bump(m.noise((1, 1, 1), 46, 5, 0.75), 0.85, 0.014)


@cached
def carton():
    """Brown board for boxes: fibres, a little shine on the outside, pale worn folds."""
    m = Photo("ChalkCarton", "white_plaster_02", "#a97b4e", 2.6, 0.5, 0.05, 1.0, tones=0.08)
    m.shade = _mix(m, _range(m, m.noise((1, 1, 1), 42, 3, 0.7), 0.60, 0.72, 0, 0.35), m.shade, "#6f4c2c")
    m.paint(m.shade)
    m.bump(m.noise((1, 6, 6), 9, 4, 0.7), 0.10, 0.005)
    return m.worn("#d8b88c", 0.8, 0.03)


# ---- the rail ----------------------------------------------------------------------------------------------------------

def _profile(fine=True):
    """The rail seen from its end: (depth, height over the bed), from the back over the bed, around the front lip and back below."""
    n = 8 if fine else 3
    top = [(BACK, -0.10), (BACK, 0.0)]
    if fine:  # Two shallow grooves that the press left in the bed.
        for y, w, deep in ((4.05, 0.13, 0.045), (1.02, 0.07, 0.022)):
            top += [(y + w, 0.0), (y + w * 0.72, -deep * 0.25), (y + w * 0.45, -deep), (y - w * 0.45, -deep), (y - w * 0.72, -deep * 0.25), (y - w, 0.0)]
    r = 0.15
    top += [(LIP + 0.42, 0.0), (LIP + 0.34, 0.006), (LIP + 0.25, 0.022), (LIP + r, 0.03)]
    top += [(LIP + r - math.sin(a) * r, 0.03 - r + math.cos(a) * r) for a in np.linspace(0, math.pi / 2, n + 1)[1:]]
    low = 0.10
    top += [(LIP + 0.012, -FACE * 0.5), (LIP + 0.03, -FACE + low)] + [(LIP + 0.03 + low - math.cos(a) * low, -FACE + low - math.sin(a) * low) for a in np.linspace(0, math.pi / 2, n + 1)[1:]]
    return top + [(LIP + 0.40, -FACE), (LIP + 0.40, -FACE + 0.06), (LIP + 0.22, -FACE + 0.06), (LIP + 0.20, -0.14), (WALL + 0.1, -0.10)]


def _rail(x0, x1, mat, fine=True):
    p = _profile(fine)
    k = len(p)
    xs = np.linspace(x0, x1, 2 if not fine else max(2, int((x1 - x0) / 1.5)))
    v = []
    for x in xs:
        for y, z in p:
            bend = noise.noise(Vector((x * 0.5, y, 3.1))) * 0.010 if fine and z < 0.02 and y < LIP + 0.2 else 0  # The lip has met many elbows.
            v.append((x, y + bend, TOP + z))
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(len(xs) - 1) for j in range(k)]
    o = mesh("Rail", v, f + [tuple(range(k)), tuple(range((len(xs) - 1) * k, len(xs) * k))], mat)
    o.modifiers.new("Edges", "EDGE_SPLIT").split_angle = math.radians(38)
    return o


SEAMS = (-9.2, 9.6)  # Where one length of rail meets the next.


def _screw(x, y, turn, metal=None, z=TOP):
    """A slotted countersunk screw, its head eight millimetres wide. It lies in the bed of the rail, or wherever z says."""
    m, dark = metal or Mat("ScrewHead", "#b3afa6", "Satin", 0.35), Mat("Slot", "#2c2924", "Matte", 0.8)
    out = [lathe([(0, 0.006), (0.060, 0.006), (0.075, 0.002), (0.078, -0.01)], m, sides=28), lathe([(0.078, 0.0015), (0.092, 0.0015)], dark, sides=28)]
    out.append(box(-0.055, 0.055, -0.008, 0.008, 0.004, 0.0075, dark, 0))
    return at(out, x, y, z, turn)


def rail():
    """The whole chalk rail on its wall."""
    metal, dark = aluminium(), Mat("Seam", "#2a2824", "Matte", 0.9)
    out, x = [], LEFT
    for e in SEAMS + (END,):
        out.append(_rail(x + 0.006, e - 0.006, metal))
        x = e
    out.append(box(LEFT, END - 0.05, LIP + 0.05, BACK, TOP - 0.09, TOP - 0.05, dark, 0))
    for i, x in enumerate((-15.5, -8.9, -9.5, -3.0, 3.6, 9.3, 9.9, 16.0, 21.4)):
        out += _screw(x, 4.42, 25 + 47 * i)
    wall = plaster()
    out.append(soft_box(LEFT, END - 0.02, WALL, BACK + 0.46, -4.5, TOP - 0.11, wall, 0.02, 2, "Below"))
    return out


def rail_shape(a, b):
    return [_rail(a, b, None, False), box(a, b if b < END else END - 0.02, WALL, WALL + 0.3, -4.5, TOP - 0.3, None, 0)]


def ledge():
    """What is below the ramp: the wall goes on, with a doorstep of oak on it that leads out into the hallway. A strip along its front covers the ends of the boards."""
    out = [soft_box(END - 0.02, 33.0, WALL - 0.75, 9.4, -4.5, FOOT - 0.5, plaster(), 0.02, 2, "Below")]
    out += at(boss.planks(END, 33.0, WALL - 0.95, 9.4, seed=21, tone="oak") + boss.planks(END - 6.0, END, BACK + 0.5, 9.4, seed=22, tone="oak"), 0, 0, FOOT)
    return out + [hooks.board(END, 33.0, FRONT, FRONT + NOSING, FOOT - 0.6, FOOT, tone="oak", bevel=0.02)]


# ---- the ramp ----------------------------------------------------------------------------------------------------------

# Six school rulers of 31 centimetres, side by side from the front to the back: depth of the middle, how far it has slipped along the
# board, its turn, and its wood. They lie like a fan, because the way gets wider.
RULERS = ((1.02, 0.10, -4.2, "#cd9a64"), (1.80, -0.16, -2.6, "#b98552"), (2.58, 0.05, -0.9, "#d6a87a"), (3.36, 0.20, 0.8, "#c08c56"), (4.14, -0.06, 2.4, "#d2a16c"), (4.94, 0.12, 4.3, "#a97646"))
THICK = cm(0.4)  # Of a ruler.


def _strap(x, seed):
    """A strip of masking tape, 2.4 centimetres wide, that runs across all rulers at this X. It dips between them and sticks to the board beside them."""
    rng = random.Random(seed)
    lie = sorted((y + math.tan(math.radians(t)) * (x - slip), 0.5 * cm(3.4) / math.cos(math.radians(t))) for y, slip, t, _ in RULERS)
    low, high, half = lie[0][0] - lie[0][1] - 0.50, lie[-1][0] + lie[-1][1] + 0.42, cm(1.2)
    rows, n = [], 260
    for i in range(n + 1):
        y = low + (high - low) * i / n
        off = min(abs(y - c) - h for c, h in lie)  # How far beside the nearest ruler.
        inside = lie[0][0] < y < lie[-1][0]
        z = -min(0.022, max(0, off) * 0.35) if inside else -THICK * min(1, max(0, off) / 0.07) ** 0.7
        ragged = 0.03 if i in (0, n) else 0
        rows.append([(x + half * q + 0.012 * noise.noise(Vector((y * 0.6, q, seed))), y + rng.uniform(-ragged, ragged), z + 0.006 + 0.003 * noise.noise(Vector((y * 7, q * 2, seed)))) for q in np.linspace(-1, 1, 9)])
    k = len(rows[0])
    return mesh("Tape", [q for row in rows for q in row], [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(n) for j in range(k - 1)], books.masking("#d3b27e"))


def _slope():
    run, drop = 33.0 - END, TOP - 1.4
    return math.hypot(run, drop), math.degrees(math.atan2(drop, run))


def ramp():
    """A drawing board of thin plywood from the end of the rail down to the coat bench, with a handful of rulers taped to it. Built where it lies."""
    long, angle = _slope()
    out = [books._round_board(-long / 2 + 0.03, long / 2 - 0.05, -0.50, 6.62, -THICK - 0.14, -THICK, 0.10, books.board_wood("#b98f60", "plywood", 6.5, 90, 0.85, 0.6, 0.8), books.ply_edge())]
    for i, (y, slip, turn, color) in enumerate(RULERS):
        out += at(cubby.ruler(cm(31), i + 1, color), slip, y, -THICK, turn)
    out += [_strap(-1.95, 3), _strap(1.85, 8)]
    return at(out, (END + 33.0) / 2, 0, (TOP + 1.4) / 2, roll=angle)


def ramp_shape():
    long, angle = _slope()
    return at([box(-long / 2, long / 2, -0.50, 6.62, -THICK - 0.14, 0, None, 0)], (END + 33.0) / 2, 0, (TOP + 1.4) / 2, roll=angle)


# ---- the blackboard ----------------------------------------------------------------------------------------------------

def _moulding(a, b, p, color="#a8693a"):
    """A strip of oak along X from a to b. p: its profile, (how far up, how far behind Y = 0)."""
    k = len(p)
    o = mesh("Frame", [(c, d, q) for c in (a, b) for q, d in p], [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)], frame_oak(color))  # Open at its ends, or its worn edges would show where two pieces meet.
    o.modifiers.new("Edges", "EDGE_SPLIT").split_angle = math.radians(25)
    return o


def _frame(w):
    """The profile of the blackboard's frame: flat in front, a round nose at 0 and a small step down to the slate at w."""
    return [(0, 0.34), (0, 0.045), (0.012, 0.014), (0.045, 0.0), (w - 0.30, 0.0), (w - 0.28, 0.012), (w - 0.24, 0.020), (w - 0.20, 0.018), (w - 0.10, 0.055), (w - 0.03, 0.085), (w, 0.12), (w, 0.34)]


def _case(w):
    """The profile of a door's case, nine centimetres wide: a bead along the wall, a hollow, a broad flat, and a round edge towards the door at 0."""
    hollow = [(w - 0.34 - 0.12 * math.sin(a), 0.05 - 0.05 * math.cos(a) + 0.03) for a in np.linspace(0, math.pi / 2, 6)]
    bead = [(w - 0.11 + 0.10 * math.cos(a), 0.045 - 0.075 * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
    return [(0, 0.40), (0, 0.10), (0.012, 0.045), (0.045, 0.012), (0.09, 0.0), (w - 0.60, 0.0), (w - 0.585, 0.022), *hollow[::-1], *bead[::-1], (w, 0.40)]


RIGHT = SLATE[0] + WIDE  # Where the slate ends.
POST = RIGHT + 1.10
CASE = END - cm(9)  # Where the case of the door begins.
THROUGH = BACK + cm(12.5)  # The far side of the wall that the door is in.


def blackboard(a, b):
    """The piece of the board from a to b."""
    z = SLATE[1]
    last = b >= POST - 0.01
    e = RIGHT if last else b
    o = mesh("Slate", [(a, BACK + 0.10, z - 0.1), (e + (0.1 if last else 0), BACK + 0.10, z - 0.1), (e + (0.1 if last else 0), BACK + 0.10, 10.9), (a, BACK + 0.10, 10.9)], [(0, 1, 2, 3)], slate(), smooth=False)
    out = [o, box(a, b - 0.02, BACK + 0.2, BACK + 0.33, TOP, 10.9, Mat("BoardBack", "#4a3826"), 0), *at([_moulding(a, e + (0.02 if last else 0), _frame(z - TOP - 0.005))], 0, BACK, TOP + 0.005)]
    for i, x in enumerate(x for x in (-13.4, -3.7, 6.2, 16.6) if a < x < b):  # What holds it to the wall.
        out += at(_screw(0, 0, 30 + 65 * i, steel("#b08d4a", 0.34), 0), x, BACK, TOP + 0.38, tilt=90)
    if last:
        out += at([_moulding(0, 10.9 - TOP, _frame(POST - RIGHT - 0.004))], POST, BACK - 0.02, TOP + 0.005, roll=-90)
        out += at(_screw(0, 0, 110, steel("#b08d4a", 0.34), 0), POST - 0.40, BACK - 0.02, 6.35, tilt=90)
    return out


def board_shape(a, b):
    z = SLATE[1]
    e = RIGHT if b >= POST - 0.01 else b
    out = [box(a, e, BACK, BACK + 0.3, TOP, z, None, 0), box(a, e, BACK + 0.10, BACK + 0.3, z, 10.9, None, 0)]
    return out + ([box(e, POST, BACK - 0.02, BACK + 0.3, TOP, 10.9, None, 0)] if e == RIGHT else [])


def doorway():
    """The last of the classroom's wall, and one side of its open door. The doorway is 90 centimetres wide, so its other side is out of sight."""
    out = [soft_box(POST, CASE + 0.1, BACK + 0.12, BACK + 0.45, TOP - 0.02, 10.9, plaster("#c9ab82"), 0.0, 1, "Wall")]
    oak = frame_oak("#8f5630")
    out += at([_moulding(0, 10.9 - TOP, _case(END - CASE), "#8f5630")], END, BACK - 0.03, TOP, roll=-90)
    # The lining goes through the whole wall. Further back it has a step, where the door comes to rest.
    for x, y0, y1 in ((END - 0.04, BACK + 0.30, BACK + 1.25), (END - 0.26, BACK + 1.25, THROUGH)):
        out += at([soft_box(0, 10.9 - FOOT, y0, y1, 0, 0.5, oak, 0.022, 3, "Case")], x, 0, FOOT, roll=-90)
    # The plate that the latch falls into: ten centimetres high and three wide.
    brass, y, z = steel("#b08d4a", 0.34), BACK + 0.72, 6.1
    plate = [soft_box(END - 0.06, END - 0.032, y - 0.30, y + 0.30, z - 1.0, z + 1.0, brass, 0.006, 2, "Plate"), box(END - 0.04, END - 0.0305, y - 0.16, y + 0.16, z - 0.34, z + 0.34, Mat("Slot", "#2c2924", "Matte", 0.8), 0)]
    for i, h in enumerate((-0.78, 0.78)):
        plate += at(_screw(0, 0, 40 + 70 * i, brass, 0), END - 0.032, y, z + h, roll=90)
    return out + plate


def corner():
    """Where the hallway's wall with the coat hooks begins: bare plaster with a 12 centimetre base board, and around its corner the steel strip that keeps trolleys from knocking it off. It hides where one far wall ends and the next begins, and ends where the wall of the next zone begins."""
    x, y, w, t, end = 30.0, 9.10, cm(5), 0.03, 33.0  # The picture of the far wall leans towards the lens and crosses the floor at 9.2, so this stands before it.
    oak = frame_oak("#9a6236")
    out = [soft_box(x + t, end, y + t, y + 0.5, FOOT, 11.5, plaster("#dcc39b"), 0, 1, "Wall")]
    line = [(x + t, y + 0.5), (x + t, y + 0.10), (x + 0.10, y + t), (x + w, y + t), (x + w, y), (x + 0.10, y), (x + 0.05, y + 0.013), (x + 0.013, y + 0.05), (x, y + 0.10), (x, y + 0.5)]
    k = len(line)
    out.append(mesh("Guard", [(a, b, z) for z in (FOOT + 0.02, 11.5) for a, b in line], [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)], aluminium(False), 0.006, 2, smooth=False))
    out.append(soft_box(x + w + 0.02, end, y - cm(1.5), y + 0.1, FOOT, FOOT + cm(12), oak, 0.05, 4, "BaseBoard"))
    for i, z in enumerate((3.0, 7.5)):
        out += at(_screw(0, 0, 20 + 50 * i, None, 0), x + w * 0.62, y, z, tilt=90)
    return out


# ---- chalk -------------------------------------------------------------------------------------------------------------

WHITE, YELLOW, PINK, ORANGE, BLUE = "#e9e5da", "#e8d27c", "#de8f92", "#e6a468", "#8fb4cc"
VIOLET, TURQUOISE = "#9273c4", "#4aa39f"  # Only pavement chalk comes in these, so nobody takes it for a fat stick of the other kind.


def stick(color=WHITE, long=0.9, r=0.115, taper=0.06, worn=0.5, seed=1, sides=40):
    """A stick of blackboard chalk along X on Z = 0, its middle at the origin. Its right end is written off at a slant. worn: how much."""
    rng = random.Random(seed)
    c = r * 0.14
    prof = [(0, 0.0), (r * 0.6, 0.0), (r - c, 0.0), (r - c * 0.4, c * 0.25), (r, c)] + [(r * (1 - taper * t), c + (long - 2 * c) * t) for t in np.linspace(0, 1, 9)[1:]]
    q = r * (1 - taper)
    prof += [(q - c * 0.4, long - c * 0.3), (q - c, long), (q * 0.6, long), (0, long)]
    o = lathe(prof, chalk(color), sides=sides)
    a = rng.uniform(0, math.tau)
    for v in o.data.vertices:
        p = v.co
        if p.z > long * 0.7:
            p.z = min(p.z, long - worn * (p.x * math.cos(a) + p.y * math.sin(a) + r * 0.5) * 0.8)
        k = 1 + 0.030 * noise.noise(Vector((p.x * 3 / r * 0.3, p.y * 3 / r * 0.3, p.z * 2.2 + seed * 9)))
        end = 1 - 0.05 * max(0, noise.noise(Vector((p.x / r * 2.2, p.y / r * 2.2, seed * 3.7 + p.z * 4)))) * (p.z < c * 1.5)
        p.x *= k * end
        p.y *= k * end
    return at([o], -long / 2, 0, r * 0.985, roll=90)


def crumbs(places, color=WHITE, seed=1):
    """Small splinters of chalk. places: (x, y, size)."""
    rng = random.Random(seed)
    v, f = [], []
    for x, y, s in places:
        q = [Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() for _ in range(6)]
        q = [Vector((p.x * s, p.y * s, max(0, p.z * s * 0.7 + s * 0.4))) for p in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((-1, 0.2, 0)), Vector((0.1, -1, 0)), Vector((0, 0, 1)) + q[0] * 0.4, Vector((0, 0, -1)))]
        i = len(v)
        v += [(x + p.x, y + p.y, p.z) for p in q]
        f += [(i + a, i + b, i + 4) for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))]
    return [mesh("Crumbs", v, f, chalk(color), smooth=False)]


def big_stick(color):
    """Fat pavement chalk, 1.6 long and 0.6 high, used a little at one end and just flat enough on top to stand on."""
    o = stick(color, 1.585, 0.306, 0.05, 0.22, 5 if color == TURQUOISE else 2, 72)
    for v in o[0].data.vertices:  # It is laid down with its X pointing down, so that is its upper side too.
        v.co.x = max(-0.298, min(0.298, v.co.x))
    return o + crumbs([(0.62, -0.38, 0.035), (0.74, -0.31, 0.022), (-0.5, -0.40, 0.020), (0.3, -0.42, 0.014)], color)


def _card(outline, turn=0.0, tilt=0.0, roll=0.0, where=(0, 0, 0), thick=0.032):
    """A flat piece of carton lying in X and Y, folded into place."""
    o = sheet(outline, [], thick, carton(), thick, "Card")
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method = 0.008, 2, "ANGLE"
    return at([o], *where, turn, tilt, roll)


def _tongue(long, wide, r=0.12):
    """Outline of a flap: folded along X at y = 0 and reaching forward, with two round corners."""
    arc = lambda cx, a: [(cx + math.cos(q) * r, -long + r + math.sin(q) * r) for q in np.linspace(math.radians(a), math.radians(a - 90), 7)]
    return [(wide / 2, 0), *[(x, y) for x, y in arc(wide / 2 - r, 0)], *[(x, y) for x, y in arc(r - wide / 2, -90)], (-wide / 2, 0)]


def chalk_box():
    """A brown carton lying on its back, open towards the player, with chalk sticks looking out. 2.1 x 1.5, its top at 1.35."""
    w, d, h, t = 2.06, 1.30, 1.35, 0.032
    x, y0, y1 = w / 2, -0.66, 0.64
    k = carton()
    out = [soft_box(-x, x, y0, y1, 0.0, t, k, 0.008, 2), soft_box(-x, x, y1 - t, y1, 0.002, h - 0.004, k, 0.014, 2), soft_box(-x, -x + t, y0, y1, 0.002, h - 0.006, k, 0.014, 2), soft_box(x - t, x, y0, y1, 0.002, h - 0.006, k, 0.014, 2)]
    # The top with the notch that lets a thumb in, and its glued seam.
    notch = [(0.40 - 0.02 + math.cos(q) * 0.34, y0 + math.sin(q) * 0.20) for q in np.linspace(0, math.pi, 13)]
    out += _card([(x, y1), (x, y0)] + notch + [(-x, y0), (-x, y1)], where=(0, 0, h - t))
    # Its flaps, bent open: one on the floor, one at each side.
    out += _card(_tongue(0.34, w - 0.10), tilt=2, where=(0, y0 + 0.01, 0.006))
    out += at(_card(_tongue(0.36, h - 0.10, 0.10), roll=90), -x + 0.02, y0 + 0.01, h / 2, turn=-24)
    out += at(_card(_tongue(0.34, h - 0.10, 0.10), roll=90), x - 0.02, y0 + 0.01, h / 2, turn=11)
    out.append(soft_box(-x + 0.05, x - 0.05, y1 - 0.25, y1 - 0.2, 0.05, h - 0.05, Mat("Inside", "#4e351f"), 0))
    rng = random.Random(8)
    r = 0.155
    for row, colors in enumerate(((WHITE, YELLOW, ORANGE, PINK, WHITE, BLUE), (YELLOW, WHITE, PINK, WHITE, YELLOW), (PINK, BLUE, None, YELLOW))):
        for i, c in enumerate(colors):
            if c:
                px = (i - (len(colors) - 1) / 2) * 0.325 + rng.uniform(-0.01, 0.01)
                out += at(stick(c, 1.05, r, 0.03, 0.25 * rng.random(), 30 + row * 7 + i, 30), px, -0.20 - rng.uniform(0.0, 0.16) + row * 0.10, t + row * r * 1.74, turn=90 + rng.uniform(-3, 3))
    stamp = Mat("CartonStamp", "#6a3f22", "Matte", 0.8)
    stamp.paint(stamp.ramp(stamp.noise((1, 1, 1), 8, 5, 0.75), [(0.42, "#a97b4e"), (0.55, "#6f4526")]))
    out += move([letters("CHALK", 0.26, stamp, "Rockwell.ttc", fine=3)], (-0.28, 0.16, h + 0.0012), turn=1.5)
    out += move([letters("24 STICKS", 0.10, stamp, "Rockwell.ttc", fine=3)], (-0.28, -0.10, h + 0.0012), turn=1.5)
    return out


def chalk_broken():
    """What a blow leaves of the chalk box: torn, trodden flat, and its sticks rolling about. 2.6 x 1.8."""
    rng = random.Random(6)

    def torn(x0, x1, y0, y1, seed, *a, **k):
        n = 24
        wild = min(1, (y1 - y0) / 0.9)
        rag = [(x1 + (rng.uniform(-0.05, 0.05) + 0.12 * math.sin(i * 0.7 * wild + seed)) * wild, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        return at(_card([(x0, y1), (x0, y0)] + rag), *a, **k)
    out = torn(-0.95, 0.72, -0.66, 0.62, 0, -0.16, 0.08, 0.0, turn=5)  # The floor of the box.
    out += torn(-0.90, 0.30, -0.60, 0.56, 2, -0.28, 0.24, 0.20, turn=-8, tilt=5, roll=5)  # Its lid, fallen in.
    out += torn(-0.42, 0.30, -0.16, 0.18, 1, 0.92, 0.62, 0.02, turn=28, tilt=3, roll=-4)
    out += torn(-0.55, 0.36, -0.15, 0.17, 3, -0.66, -0.64, 0.02, turn=-9, tilt=10)
    for i, (c, x, y, z, turn, long, tilt) in enumerate(((WHITE, 0.47, -0.50, 0.0, 14, 0.95, 0), (YELLOW, 0.42, -0.10, 0.04, -7, 0.95, 0), (PINK, 0.78, 0.22, 0.03, 21, 0.62, 0), (ORANGE, -0.36, -0.74, 0.0, -22, 0.52, 0), (WHITE, -0.94, -0.22, 0.03, 64, 0.5, 0), (BLUE, 1.19, -0.28, 0.0, 78, 0.55, 0))):
        out += at(stick(c, long, 0.15, 0.03, 0.9, 50 + i, 32), x, y, z, turn)
    for i, c in enumerate((WHITE, YELLOW, PINK)):
        out += crumbs([(rng.uniform(-1.1, 1.2), rng.uniform(-0.85, -0.3), rng.uniform(0.015, 0.05)) for _ in range(12)], c, i)
    return out


# ---- the blackboard eraser ---------------------------------------------------------------------------------------------

def felt_eraser(w=2.3, d=1.28, h=0.85, hairs=2600, color="#1a1817"):
    """11.5 x 6.4 x 4.3 centimetres, a little wider than in a real classroom. A block of oak with a groove for the fingers, and below it thick black felt full of chalk. Stands on its felt."""
    wood = frame_oak("#b57b40")
    z0, z1 = h * 0.50, h
    r = 0.05
    side = [(0.055, z0), (0.012, z0 + 0.02), (0.0, z0 + 0.05), (0.0, z0 + 0.115), (0.018, z0 + 0.145), (0.050, z0 + 0.165), (0.060, z0 + 0.195), (0.050, z0 + 0.225), (0.016, z0 + 0.25), (0.0, z0 + 0.28), (0.0, z1 - 0.055), (0.010, z1 - 0.022), (0.030, z1 - 0.006), (0.065, z1)]
    out = [tub(w, d, r, side, wood, n=5, name="Handle")]
    # Felt: many thin sheets side by side, each a little longer or shorter than the next, and loose fibres.
    m = Mat("BlackFelt" + color, color, "Matte", 1.0)
    low = _range(m, _place(m, 2), z0 * 0.75, 0.0)
    chalky = _maths(m, "MULTIPLY", _range(m, m.noise((1, 1, 0.3), 5, 5, 0.75), 0.42, 0.72), _maths(m, "ADD", _maths(m, "MULTIPLY", low, 0.34), 0.05))
    m.paint(_mix(m, chalky, _mix(m, _range(m, m.noise((9, 9, 0.6), 6, 4, 0.7), 0.3, 0.7), shade(color, -0.35), shade(color, 0.16)), "#b9b4aa"))
    m.b.inputs["Specular IOR Level"].default_value = 0.1
    m.b.inputs["Sheen Weight"].default_value = 0.08
    m.bump(m.noise((3, 3, 0.5), 14, 4, 0.7), 0.9, 0.03)
    rng = np.random.default_rng(3)
    hw, hd = w / 2 - 0.05, d / 2 - 0.05
    n = 150
    base = np.array(rounded(2 * hw, 2 * hd, 0.09, 5))
    close = np.vstack([base, base[:1]])
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(close, axis=0).T))])
    s = np.linspace(0, far[-1], n * 2, endpoint=False)
    line = np.stack([np.interp(s, far, close[:, i]) for i in (0, 1)], -1)
    way = line / np.linalg.norm(line / np.array([hw, hd]), axis=1)[:, None] / np.array([hw, hd]) ** 2
    way /= np.linalg.norm(way, axis=1)[:, None]
    rows = []
    wave = rng.normal(0, 0.010, len(s)) + 0.012 * np.sin(s * 19) * np.sin(s * 3.1)
    for z, out_ in ((z0 + 0.01, -0.03), (z0 * 0.8, 0.0), (z0 * 0.55, 0.014), (z0 * 0.28, 0.028), (0.05, 0.034), (0.0, 0.012)):
        q = line + way * (out_ + wave * (1.25 - z / z0))[:, None]
        rows.append([(x, y, max(0.0, z + (rng.normal(0, 0.006) if 0 < z < 0.06 else 0))) for x, y in q])
    out.append(loft(rows, m, name="Felt", flat=False))
    i = rng.integers(0, len(s), hairs)
    z = rng.uniform(0.0, z0 * 0.96, hairs)
    long = rng.uniform(0.04, 0.11, hairs)
    p0 = line[i] + way[i] * rng.uniform(0.004, 0.03, hairs)[:, None]
    lean = rng.normal(0, 0.35, hairs)
    t = np.stack([-way[i][:, 1], way[i][:, 0]], -1)
    pts = []
    for k in (0.0, 0.5, 1.0):
        q = p0 + way[i] * (0.030 * k * k + 0.008) * rng.uniform(0.2, 1.2, hairs)[:, None] + t * (lean * long * k * 0.5)[:, None]
        pts.append(np.concatenate([q, np.maximum(0.003, z - long * k)[:, None]], 1))
    v, f, _ = tubes(np.stack(pts, 1), np.linspace(0.0045, 0.0025, 3), 3)
    out.append(one("Fibres", v, f, m))
    return out


def leaning_eraser():
    """Another one, thinner from use, that leans against the blackboard with its felt to the wall."""
    return at(felt_eraser(2.5, 1.0, 0.50, 700, "#3a3836"), 0, 0, 0.50, tilt=82)


# ---- the level ---------------------------------------------------------------------------------------------------------

def parts(lv):
    for name, a, b in (("TrayA", LEFT, -9.2), ("TrayB", -9.2, 2.3), ("TrayC", 2.3, 14.0), ("TrayD", 14.0, END)):
        lv.part(name, a, b, rail, share="tray", shape=lambda a=a, b=b: rail_shape(a, b), samples=160, sides=b == END)
    lv.part("TrayLedge", END - 6.0, 33.0, ledge, shape=lambda: [lv.slab(END, 33.0, FRONT, 9.4, FOOT - 0.5, FOOT), lv.slab(END - 6.0, END, BACK + 0.5, 9.4, FOOT - 0.5, FOOT), lv.slab(END, 33.0, WALL - 0.75, 2.0, -4.5, FOOT - 0.5)], sides=False)
    lv.part("TrayRamp", END, 33.0, ramp, shape=ramp_shape, sides=True)
    for name, a, b in (("TrayBoardA", LEFT, -9.0), ("TrayBoardB", -9.0, 2.0), ("TrayBoardC", 2.0, 13.0), ("TrayBoardD", 13.0, POST)):
        lv.part(name, a, b, lambda a=a, b=b: blackboard(a, b), "set", BACK, origin=((a + b) / 2, BACK, TOP), wide=True, ppu=132, sides=b == POST, shape=lambda a=a, b=b: board_shape(a, b))
    lv.part("TrayDoor", POST, END, doorway, "set", BACK + 0.1, origin=((POST + END) / 2, BACK + 0.1, FOOT), wide=True, ppu=132)
    lv.part("TrayCorner", 30.0, 34.2, corner, "set", 9.1, origin=(32.1, 9.1, FOOT), wide=True, ppu=132)
    n = [0]

    def lie(things, x, y, order="set"):
        """Small things that lie about. In front heroes may walk over them, and so they are a part of the ground."""
        n[0] += 1
        lv.part("TrayBits%02d" % n[0], x - 1, x + 1, lambda: at(things(), x, y, TOP), order, y, origin=(x, y, TOP), wide=False)
    a = lambda *s, turn=0, **k: (lambda: at(stick(*s, **k), 0, 0, 0, turn))
    both = lambda *f: (lambda: [o for g in f for o in g()])
    off = lambda f, x, y: (lambda: at(f(), x, y, 0))
    front, back = 0.86, 4.62
    lie(a(WHITE, 0.95, turn=-13, seed=3), -6.3, front - 0.02, "ground")
    lie(a(YELLOW, 0.62, turn=12, seed=4, worn=0.9), 1.3, back)
    lie(both(a(PINK, 0.50, turn=-8, seed=6, worn=0.9), off(a(WHITE, 0.24, turn=40, seed=7), 0.62, 0.02)), 7.6, back)
    lie(a(YELLOW, 0.78, turn=10, seed=8), 9.3, front, "ground")
    lie(leaning_eraser, 12.4, 4.85)
    lie(a(WHITE, 0.72, turn=-17, seed=9), 15.9, front, "ground")
    lie(both(a(WHITE, 1.6, turn=5, seed=10, worn=0.15), off(a(BLUE, 0.4, turn=-20, seed=11, worn=0.9), 1.2, -0.02)), 18.6, back)
    lie(a(YELLOW, 0.66, turn=14, seed=12), 22.4, front, "ground")
    lie(a(WHITE, 0.58, turn=8, seed=13, worn=0.9), -2.0, back)
    lie(a(PINK, 0.6, turn=-14, seed=14), -12.0, front, "ground")
    lv.part("FeltEraser", -2, 2, lambda: at(felt_eraser(), 0, 2.7, 0), "loose", origin=(0, 2.7, 0), alone=True)
    lv.part("BrokenChalk", -2, 2, lambda: at(chalk_broken(), 0, 2.7, 0), "loose", origin=(0, 2.7, 0), alone=True)


BLOCKS = {
    "ChalkStick": lambda b: ((lambda: at(big_stick(VIOLET if b["x0"] < 4 else TURQUOISE), turn=0)), None),
    "ChalkBox": lambda b: (chalk_box, None),
}


# ---- the far wall ------------------------------------------------------------------------------------------------------

def locker(x, far, body, dark):
    """The lower part of a hallway locker, 30 centimetres wide, with its middle at x and its front at far. Two metres up is out of the picture."""
    foot, half = 1.2, 3.0
    walls.box(x - half + 0.03, x + half - 0.03, far, far + 1, foot, 18, body, 0.05)  # The frame that the door lies in.
    walls.box(x - half + 0.26, x + half - 0.26, far - 0.02, far + 0.2, foot + 0.24, 18, dark, 0)
    walls.box(x - half + 0.30, x + half - 0.30, far - 0.07, far + 0.2, foot + 0.28, 18, body, 0.06)
    for i in range(6):  # Louvres: slits 15 centimetres long, each below a lip that is pressed out of the sheet.
        z = foot + 0.95 + i * 0.44
        walls.box(x - 1.5, x + 1.5, far - 0.075, far, z - 0.11, z, dark, 0)
        walls.box(x - 1.56, x + 1.56, far - 0.16, far - 0.06, z, z + 0.13, body, 0.045)
    for z in (foot + 1.5, foot + 11.5):  # Its hinges.
        walls.box(x - half + 0.20, x - half + 0.33, far - 0.13, far, z, z + 1.1, body, 0.04)


def wall(width):
    """What one sees through the open door: the hallway, its shining floor of 30 centimetre tiles and the feet of the lockers on its other side.

    The rest of this picture is behind the blackboard. It is 7.5 centimetres wider than its zone, see EDGES in backdrops_hall.py. The
    game mirrors its right end where it runs on behind the wall of the next zone, so a locker and a tile have their middle or their
    joint just there.
    """
    end = width + 1.5
    far, x0, x1 = 0.6, -6, end + 9
    floor = Mat("HallFloor", "#cdbb98", "Gloss", 0.20)
    floor.paint(floor.ramp(floor.noise((1, 1, 1), 0.8, 5, 0.6), [(0.3, "#bfae8c"), (0.7, "#d8c8a6")]))
    walls.box(x0, x1, -12, far + 1, -0.5, 0, floor, 0)
    seam = Mat("HallSeam", "#a08f70", "Satin")
    for i in range(3):  # Joints of three millimetres.
        walls.box(x0, x1, -1.6 - i * 6, -1.54 - i * 6, -0.1, 0.002, seam, 0)
    for i in range(int(width / 6) + 3):
        walls.box(end + 6 - i * 6 - 0.03, end + 6 - i * 6 + 0.03, -12, far, -0.1, 0.002, seam, 0)
    tones = [Mat("Locker%d" % i, c, "Satin", 0.42).mottle(0.06, 2) for i, c in enumerate(("#7398b8", "#7ca0bd", "#6b91b2"))]
    dark = Mat("LockerGap", "#3f5563")
    walls.box(x0, x1, far + 0.5, far + 1.5, 0, 18, dark, 0)
    walls.box(x0, x1, far + 0.35, far + 1, 0, 1.2, Mat("LockerFoot", "#4b5a63", "Satin", 0.5), 0)  # They stand on a low step.
    for i in range(int(width / 6) + 3):
        locker(end + 6 - i * 6, far, tones[i * 7 % 3], dark)
    l = bpy.data.lights.new("Hall", "AREA")  # Tall windows further down the hallway.
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", 5, 3, 420, srgb("#fff1d8")
    o = bpy.data.objects.new("Hall", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = (width - 3.8, -4.5, 9)
    o.rotation_euler = (Vector((width - 3.4, far, 2.5)) - o.location).to_track_quat("-Z", "Y").to_euler()
    walls.dapple(width, 4)
