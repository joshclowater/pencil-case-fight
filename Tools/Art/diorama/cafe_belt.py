"""Zone 4 of the cafeteria: the belt that carries dirty dishes to the kitchen, and the hatch of the dishwasher. Runs inside Blender, on top of real.py.

One unit is five centimetres, and everything is as big as in a real school kitchen: a lunch tray is five units wide, a wall tile
three, and the rack for the dishwasher eleven. Every function returns objects standing on Z = 0, which is the top of the belt.
What belongs to the wall is made with its face at Y = WALL_Y.

The belt moves in the game. BeltTile is one piece of it, LONG units long, and the game lays copies of it side by side and slides
them to the left. The same belt lies still in the photograph of the ground, a little lower, so that there is never a hole.
"""
import json
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, noise

import backdrops_room as rooms
import cafe_shared as shared
import hall_fountain as fountain
import hall_hooks as hooks
import kit
import things_art as art
from hall_fountain import brushed, dark, drop, pipe, screw, smear, smudge, trickle
from kit import Mat, lathe, mesh, text
from real import at, cached, cm, plastic, shade, size, soft_box, steel
from things_boss import _math, _mix
from things_sill import bits, span, tubes

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/cafe"
SIZES = {  # In centimetres, for what is not in real.py: things in every school kitchen.
    "wall tile": (15, 15), "grout": (0.3,), "tray rail": (2.5,), "door strip": (10, 0.2), "spray bottle": (9, 6, 24), "juice glass": (6.5, 8), "notice": (13, 17), "dial": (6,), "cheese cube": (1.5,), "grape": (1.9, 2.3), "cookie": (4.6, 0.9),
    "pea": (0.8,),
}
mine = lambda name: tuple(cm(x) for x in SIZES[name])

FLOOR = 0.8  # How high the belt is in the level.
LEFT, END, RIGHT = 108.4, 138.9, 145.3  # The belt begins under the chute, ends at the trays, and those end at the last counter.
NEAR, FAR_ = -0.25, 6.15  # The belt lies between the two rails.
MID, HALF, LONG = (NEAR + FAR_) / 2, (FAR_ - NEAR) / 2, 6.0
SUNK = 0.06  # So much lower the belt lies in the photograph of the ground.
WALL_Y, DEEP = 7.6, 11.3  # The face of the tiled wall, and the back of its recesses.
WALL_X, HATCH, WALL_END = 108.5, (120.5, 135.5), 143.5
STAIR = (139.0, 142.0)
COUNTER = 144.8  # Where the last counter begins, as in cafe_counter.py.


# ---- materials ---------------------------------------------------------------------------------------------------------

def own_noise(m, scale, size_, detail=5, rough=0.65):
    """Noise that is different on every object, so that no two slats or tiles look the same."""
    n = m.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = size_, detail, rough
    m.link(rooms.apart(m, scale), n.inputs["Vector"])
    return n.outputs["Fac"]


@cached
def belt_rubber(part="slat"):
    """Dark grey rubber, scuffed by thousands of trays along the way they go, with splashes that dried on it. part: slat, or rib for the raised line, which is rubbed paler."""
    color = {"slat": "#2e3034", "rib": "#3c3f43"}[part]
    m = Mat("Belt" + part, color, "Satin", 0.5)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    base = m.ramp(own_noise(m, (1, 1, 1), 2.2), [(0.3, shade(color, -0.16)), (0.5, color), (0.72, shade(color, 0.10))])
    base = _mix(m, span(m, own_noise(m, (0.35, 9, 1), 2.0, 6, 0.75), 0.54, 0.74, 0.0, 0.34), base, "#77767a")
    base = _mix(m, span(m, own_noise(m, (1, 1, 1), 3.4, 3, 0.5), 0.68, 0.72, 0.0, 0.22), base, "#8b857a")
    base = _mix(m, span(m, own_noise(m, (1, 1, 1), 26, 2, 0.5), 0.72, 0.76, 0.0, 0.40), base, "#a39a88")
    m.paint(base)
    m.link(span(m, own_noise(m, (1, 1, 1), 1.6, 5), 0.35, 0.7, 0.36, 0.66), m.b.inputs["Roughness"])
    m.bump(own_noise(m, (1, 1, 1), 42, 3, 0.7), 0.25, 0.006)
    return m


@cached
def glaze(color="#f4e5c0", rough=0.13, grimy=True):
    """A glazed wall tile: no two have quite the same cream, and their shine swims a little."""
    m = Mat("Glaze" + color, color, "Gloss", rough)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    r = m.node("ShaderNodeObjectInfo").outputs["Random"]
    base = m.ramp(r, [(0.0, shade(color, -0.085)), (0.35, color), (0.75, shade(color, 0.12)), (1.0, shade(color, -0.05))])
    base = _mix(m, span(m, own_noise(m, (1, 1, 1), 0.9, 5), 0.42, 0.72, 0.0, 0.35), base, shade(color, -0.10))
    base = _mix(m, span(m, own_noise(m, (1, 1, 1), 30, 2), 0.72, 0.76, 0.0, 0.35), base, "#b79f78")
    # Where the cloth never gets: a darker film along the lower edge of the wall.
    z = m.node("ShaderNodeSeparateXYZ")
    m.link(m.node("ShaderNodeNewGeometry").outputs["Position"], z.inputs[0])
    low = k("MULTIPLY", span(m, z.outputs[2], FLOOR + 2.2, FLOOR, 0.0, 1.0), span(m, m.noise((1, 1, 0.35), 1.7, 6, 0.7), 0.38, 0.70))
    m.paint(_mix(m, k("MULTIPLY", low, 0.55), base, "#b39a72") if grimy else base)
    m.link(span(m, own_noise(m, (1, 1, 1), 2.0, 5), 0.35, 0.75, rough - 0.03, rough + 0.14), m.b.inputs["Roughness"])
    m.b.inputs["Specular IOR Level"].default_value = 0.6
    return m.bump(own_noise(m, (1, 1, 1), 0.8, 2, 0.4), 0.22, 0.06)


@cached
def grout():
    m = Mat("Grout", "#b3ab9b", "Matte", 0.92)
    return m.paint(m.ramp(m.noise((1, 1, 1), 2.2, 6, 0.7), [(0.32, "#978e7e"), (0.52, "#b3ab9b"), (0.75, "#c6bfaf")])).bump(m.noise((1, 1, 1), 40, 3), 0.3, 0.01)


@cached
def strip_plastic():
    """The soft clear plastic of a strip curtain: one sees through it, except along its edges and where water dried on it."""
    m = Mat("StripPlastic", "#e3e9e4", "Gloss", 0.14)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    f = m.node("ShaderNodeLayerWeight")
    f.inputs["Blend"].default_value = 0.42
    scum = span(m, own_noise(m, (2.2, 2.2, 0.35), 1.5, 6, 0.7), 0.46, 0.76, 0.0, 0.26)
    m.link(k("ADD", span(m, f.outputs["Facing"], 0.10, 0.95, 0.09, 0.85), scum, True), m.b.inputs["Alpha"])
    m.bump(own_noise(m, (1, 1, 0.3), 1.1, 3), 0.25, 0.05)
    return art.gleam(m, 0.9, wide=0.5, high=0.6)


@cached
def strip_edge():
    """Where one looks into the cut edge of the plastic it is milky."""
    m = Mat("StripEdge", "#e9efe9", "Gloss", 0.2)
    m.b.inputs["Alpha"].default_value = 0.5
    return m


@cached
def film():
    """Cling film over a snack: nearly nothing, and bright where it is creased."""
    m = Mat("SnackFilm", "#f6f8f8", "Gloss", 0.06)
    f = m.node("ShaderNodeLayerWeight")
    f.inputs["Blend"].default_value = 0.35
    m.link(span(m, f.outputs["Facing"], 0.20, 0.95, 0.03, 0.60), m.b.inputs["Alpha"])
    m.bump(m.noise((1, 1, 1), 3.2, 4, 0.55, 0.8), 0.55, 0.05)
    return art.gleam(m, 1.5, wide=0.5, high=0.5)


@cached
def printed(name, rough=0.55, tint="#ffffff"):
    """One of the prints, laid on with the U and V of its shape."""
    m = Mat("Print" + name, tint, "Satin", rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.paint(t.outputs[0] if tint == "#ffffff" else _mix(m, 1.0, t.outputs[0], tint, "MULTIPLY"))
    return m.bump(m.noise((1, 1, 1), 1.3, 2), 0.06, 0.03)


rubber_black = lambda: plastic("#2b2a29", 0.5)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def decal(name, w, h, x, y, z, thick=0.02, r=0.05, turn=0.0, edge=None, rough=0.5, flat=False):
    """A printed plate on a wall at Y = y, or flat on something level."""
    o = hooks.plate(w, h, thick, printed(name, rough), r, edge)
    return at([o], x, y, z, turn=turn) if flat else at(at([o], turn=turn), x, y, z, tilt=90)


def extrude(profile, x0, x1, mat, name="Rail"):
    """A profile of (Y, Z), pulled along X and closed at both ends."""
    n = len(profile)
    v = [(x, y, z) for x in (x0, x1) for y, z in profile]
    return mesh(name, v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))], mat, 0.03, 3)


def pieces(x0, x1, z0, z1, holes, lines=((), ())):
    """The rectangles that are left of a wall with holes in it. lines: where it has joints in X and Z; what lies between two of them stays in as few pieces as possible."""
    xs, zs, out = sorted({x0, x1} | {q for q in lines[0] if x0 < q < x1}), sorted({z0, z1} | {q for q in lines[1] if z0 < q < z1}), []
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(zs, zs[1:]):
            cut = [h for h in holes if h[0] < b - 1e-6 and h[1] > a + 1e-6 and h[2] < d - 1e-6 and h[3] > c + 1e-6]
            px = sorted({a, b} | {q for h in cut for q in h[:2] if a < q < b})
            pz = sorted({c, d} | {q for h in cut for q in h[2:] if c < q < d})
            for e, f in zip(px, px[1:]):
                run = None
                for g, i in zip(pz, pz[1:]):
                    free = not any(h[0] < f - 1e-6 and h[1] > e + 1e-6 and h[2] < i - 1e-6 and h[3] > g + 1e-6 for h in cut)
                    if free and run:
                        run[3] = i
                    elif free:
                        run = [e, f, g, i]
                        out.append(run)
                    else:
                        run = None
    return out


def relief(w, d, r, h, wells, mat, deep, slope=0.13, step=0.062, soft=0.20, name="Relief"):
    """The top of something moulded: a rounded rectangle at height h with hollows. wells: (x0, x1, y0, y1), or with their own depth behind."""
    nx, ny = max(2, int(w / step)), max(2, int(d / step))
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, nx + 1), np.linspace(-d / 2, d / 2, ny + 1))
    # Whatever lies outside the round corners moves onto them.
    cx, cy = np.clip(x, -w / 2 + r, w / 2 - r), np.clip(y, -d / 2 + r, d / 2 - r)
    far = np.hypot(x - cx, y - cy)
    k = np.where(far > r, r / np.maximum(far, 1e-9), 1.0)
    x, y = cx + (x - cx) * k, cy + (y - cy) * k
    z = np.full(x.shape, float(h))
    for a, b, c, e, *own in wells:
        q = min(soft * 1.4, (b - a) / 2, (e - c) / 2)
        u, v = np.abs(x - (a + b) / 2) - (b - a) / 2 + q, np.abs(y - (c + e) / 2) - (e - c) / 2 + q
        inside = -(np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - q)
        t = np.clip(inside / slope, 0, 1)
        z -= (own[0] if own else deep) * t * t * (3 - 2 * t)
    rim = np.minimum.reduce([w / 2 - np.abs(x), d / 2 - np.abs(y)])
    z -= 0.018 * np.clip(1 - rim / 0.05, 0, 1) ** 2
    n = nx + 1
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(ny) for i in range(nx)]
    return mesh(name, [tuple(p) for p in v], f, mat)


# ---- lunch trays -------------------------------------------------------------------------------------------------------

TRAY_D, TRAY_W = size("compartment tray")[:2]  # As it lies in front of a child: 35.5 cm wide and 25 deep.


def compartments(w=TRAY_W, d=TRAY_D):
    """Two large hollows in front, three small ones behind them."""
    a, b, rib = w / 2 - 0.24, d / 2 - 0.24, 0.17
    y = -b + (2 * b) * 0.56
    third = (2 * a - 2 * rib) / 3
    return [(-a, a * 0.16, -b, y), (a * 0.16 + rib, a, -b, y)] + [(-a + i * (third + rib), -a + i * (third + rib) + third, y + rib, b) for i in range(3)]


def tray(color, h=0.40, well=0.20, whole=True, w=TRAY_W, d=TRAY_D):
    """A compartment tray of hard plastic. whole: with its top; without, for those inside a stack, of which one only sees the rim."""
    m, r = shared.tray_plastic(color), 0.38
    out = [art.loft(w, d, r, [(0.10, h - 0.030), (0.02, h - 0.026), (0.0, h - 0.034), (-0.008, h - 0.045), (0.0, h - 0.075), (0.035, h - 0.082), (0.05, h - 0.085), (0.065, h - 0.11), (0.22, 0.03), (0.26, 0.0), (0.45, 0.0)], m, n=10, cap=True, name="TraySkirt")]
    if whole:
        out.append(relief(w, d, r, h, compartments(w, d), m, well, name="TrayTop"))
    else:
        out.append(art.loft(w, d, r, [(0.0, h - 0.020), (0.02, h - 0.004), (0.05, h), (0.16, h), (0.26, h - 0.1)], m, n=8, cap=False, name="TrayRim"))
    return out


def stack(colors, high, h=0.40, well=0.20, seed=1, loose=0.02, turn=0.5):
    """Nested trays, the first colour at the bottom. The rim of the last one is exactly at high."""
    rng, out, n = random.Random(seed), [], len(colors)
    pitch = (high - h) / max(1, n - 1)
    for i, c in enumerate(colors):
        last = i == n - 1
        out += at(tray(c, h, well, last), 0 if last else rng.uniform(-loose, loose), 0 if last else rng.uniform(-loose, loose) * 1.5, i * pitch, turn=0 if last else rng.uniform(-turn, turn))
    return out


# ---- the belt ----------------------------------------------------------------------------------------------------------

LEAN = 0.42  # How far the V of a slat leans back for each unit to the side.


def slat():
    """One slat of the belt, 5 cm wide, bent into a V that points to the left, with a raised line along it and steel clips at its ends. Its top is Z = 0.

    All of them are the same shape and fit into each other, so a piece of the belt ends in a V too, and the next piece fits into it.
    """
    bend = lambda y: LEAN * (math.sqrt(y * y + 0.05) - math.sqrt(0.05))
    ys = [s * q for s in (-1, 1) for q in (HALF, HALF - 0.02)] + list(np.linspace(-HALF + 0.3, HALF - 0.3, 13)) + [-0.45, -0.3, -0.18, -0.08, 0.08, 0.18, 0.3, 0.45]
    ys = sorted(set(round(float(y), 4) for y in ys))

    def along(section, y0=-HALF, y1=HALF):
        q = [y for y in ys if y0 < y < y1]
        return [[(x + bend(y), y, z) for x, z in section] for y in [y0] + q + [y1]]
    w, low = 0.474, -0.035
    body = [(-w, -0.12), (-w, low - 0.018), (-w + 0.006, low - 0.006), (-w + 0.018, low), (w - 0.018, low), (w - 0.006, low - 0.006), (w, low - 0.018), (w, -0.12)]
    out = [rooms.loft(along(body), belt_rubber(), True, True, name="Slat")]
    for c, half in ((-0.36, 0.022), (0.0, 0.20), (0.36, 0.022)):
        rib = [(c - half - 0.018, low - 0.01), (c - half, -0.008), (c - half + 0.014, 0.0), (c + half - 0.014, 0.0), (c + half, -0.008), (c + half + 0.018, low - 0.01)]
        out.append(rooms.loft(along(rib, -HALF + 0.42, HALF - 0.42), belt_rubber("rib"), True, True, name="Rib"))
    metal = brushed("#a9a498", "Y", 0.34)
    for s in (-1, 1):  # The clips, each with its rivet.
        a, b = sorted((s * (HALF - 0.01), s * (HALF - 0.27)))
        clip = [(-w + 0.03, low - 0.02), (-w + 0.035, low + 0.018), (w - 0.035, low + 0.018), (w - 0.03, low - 0.02)]
        out.append(rooms.loft(along(clip, a, b), metal, True, True, name="Clip"))
        y = s * (HALF - 0.14)
        out.append(lathe([(0, 0.022), (0.035, 0.018), (0.052, 0.0)], steel("#c4beb2", 0.3), (bend(y), y, low + 0.016), 14, "Rivet"))
    gap = [(-0.5, -0.125), (-0.5, -0.10), (0.5, -0.10), (0.5, -0.125)]  # What one sees between two slats: the joints, black with grease.
    out.append(rooms.loft(along(gap), dark("#211f1d"), True, True, name="Joint"))
    return out


def belt(n, x0):
    """n slats one behind the other. The first begins at X = x0, at its V."""
    shape = rooms.proto(slat())
    return [at([rooms.put(shape, (0, 0, 0))], x0 + 0.5 + i, 0, 0)[0] for i in range(n)]


def belt_tile():
    """A piece of the belt for the game. Its slats interlock with those of the next piece, LONG further on."""
    return belt(int(LONG), -LONG / 2)


# ---- the machine -------------------------------------------------------------------------------------------------------

GATES = ((111.9, 117.9), (122.0, 134.0))  # Where the back rail is open, for the trays and for the rack.


def tray_rails(x0, x1):
    """What is in front of the conveyor from x0 to x1: a rubber bumper, and the steel tubes on which one slides one's tray, 2.5 cm thick. Only the first tube is ever seen well."""
    body, panel, r, out = brushed(shared.STEEL, "X", 0.30), brushed("#b2aea4", "X", 0.34), mine("tray rail")[0] / 2, []
    out.append(soft_box(x0, x1, -0.70, -0.60, -0.46, -0.20, rubber_black(), 0.045, 4, "BumperStrip"))
    rows = ((-1.10, -0.13, 125.0), (-2.05, -0.17, 122.0), (-3.00, -0.21, 128.0))
    for y, z, cut in rows:
        for a, b in ((x0, cut - 0.06), (cut + 0.06, x1)) if x0 < cut < x1 else ((x0, x1),):
            out.append(kit.cylinder(r, a, b, body, (y, z), 32, bevel=0.03, axis="X", name="TrayRail"))
    for x in np.arange(LEFT + 3.4, RIGHT, 6.1):  # And what carries them.
        if x0 < x < x1:
            out.append(soft_box(x - 0.13, x + 0.13, -3.4, -0.60, -0.62, -0.50, panel, 0.02, 2, "Bracket"))
            out.append(soft_box(x - 0.36, x + 0.36, -0.66, -0.60, -1.1, -0.30, panel, 0.02, 2, "Foot"))
            out += [soft_box(x - 0.13, x + 0.13, y - 0.12, y + 0.12, -0.52, z - r * 0.8, panel, 0.02, 2, "Saddle") for y, z, _ in rows]
    return out


def machine():
    """The steel body of the conveyor: rails on both sides, the tubes in front on which one slides one's tray, and the steel deck behind."""
    body, top, panel, black = brushed(shared.STEEL, "X", 0.30), brushed("#c6c2b8", "X", 0.28), brushed("#b2aea4", "X", 0.34), rubber_black()
    out = []
    joints = (LEFT, 117.1, 126.1, 135.1, END)
    front = [(-0.62, -2.5), (-0.62, -0.16), (-0.72, -0.13), (-0.74, -0.05), (-0.74, 0.07), (-0.70, 0.10), (-0.31, 0.10), (-0.275, 0.07), (-0.275, -0.3), (-0.5, -0.3), (-0.5, -2.5)]
    for a, b in zip(joints, joints[1:]):
        out.append(extrude(front, a + 0.008, b - 0.008, top, "FrontRail"))
    for x in joints[1:-1]:  # A cover over the joint, with two screws.
        out.append(soft_box(x - 0.34, x + 0.34, -0.755, -0.262, -0.09, 0.112, top, 0.02, 3, "Cover"))
        for k in (-1, 1):
            out += at(screw(0.055), x + k * 0.21, -0.51, 0.112, turn=33 * k + x)
    for x in np.arange(LEFT + 1.9, END, 3.0):
        if all(abs(x - j) > 0.6 for j in joints) and not 118.2 < x < 120.2 and not 130.3 < x < 131.5:
            out += at(screw(0.065), x, -0.51, 0.100, turn=x * 57 % 90)
    out += tray_rails(LEFT, END)
    # The back rail. It is open where the trays and the rack come out, and its ends there are of black rubber.
    edge = [(6.17, -0.3), (6.17, 0.10), (6.205, 0.14), (6.66, 0.14), (6.70, 0.10), (6.70, -0.3)]
    ends = [LEFT] + [q for g in GATES for q in g] + [END]
    for a, b in zip(ends[::2], ends[1::2]):
        out.append(extrude(edge, a, b, top, "BackRail"))
        for x in (a, b):
            if x not in (LEFT, END):
                out.append(soft_box(x - 0.14, x + 0.14, 6.145, 6.74, -0.02, 0.19, black, 0.07, 4, "Bumper"))
        for x in np.arange(a + 0.6, b - 0.3, 1.9):
            out += at(screw(0.065), x, 6.43, 0.14, turn=x * 91 % 90)
    out.append(soft_box(LEFT, END, 6.14, DEEP + 0.1, -0.3, -0.004, body, 0.01, 2, "Deck"))
    for x in (119.95, 134.75):
        out.append(kit.box(x - 0.006, x + 0.006, 6.74, WALL_Y, -0.01, -0.001, dark("#4a453d"), 0, name="Seam"))
    out.append(kit.box(LEFT, END, NEAR - 0.02, FAR_ + 0.02, -0.5, -0.2, dark("#24211f"), 0, name="Bed"))
    # The maker's plate lies on the rail, where one can read it.
    w, h = cm(8) * 1.0, cm(2.0)
    out += decal("belt_plate", w, h, 119.2, -0.505, 0.10, 0.012, 0.03, flat=True, rough=0.35, edge=steel("#c4beb2", 0.3))
    out += decal("belt_fingers", cm(4.0), cm(2.0), 130.9, -0.505, 0.100, 0.004, 0.04, flat=True, turn=-1.5, rough=0.45)
    return out


def collar(print_=True):
    """Steel as thin as a coin around the well in which the rack stands. It lies over the edge of the belt, which runs on under it. The middle of the rack's front is the origin."""
    a, d, metal = 5.5, 6.16 - 4.3, brushed(shared.STEEL, "X", 0.28)
    ring = [(-a - 0.42, d), (-a - 0.42, -0.10), (-a - 0.18, -0.36), (a + 0.05, -0.36), (a + 0.42, 0.04), (a + 0.42, d), (a + 0.06, d), (a + 0.06, -0.06), (-a - 0.06, -0.06), (-a - 0.06, d)]
    out = [art.sheet(ring, [], 0.045, metal, 0.045, "Collar")]
    if print_:
        b = out[0].modifiers.new("Bevel", "BEVEL")
        b.width, b.limit_method = 0.012, "ANGLE"
        for x, y in ((-a - 0.05, -0.215), (-a / 3, -0.215), (a / 3, -0.215), (a - 0.1, -0.215), (-a - 0.24, 1.2), (a + 0.24, 1.2)):
            out += at(screw(0.055), x, y, 0.045, turn=x * 40)
    return out


def litter():
    """What is left on a dish return: crumbs, drops of water, peas that got away, and a spork. Nothing lies on the belt, for that moves."""
    rng, out = random.Random(12), []
    deck = lambda: (rng.choice((rng.uniform(108.8, 111.7), rng.uniform(118.2, 121.6), rng.uniform(134.3, 138.6))), rng.uniform(6.8, 7.5))
    crumb = Mat("Crumb", "#c99a5e", "Matte", 0.9).mottle(0.2, 20)
    places = [((*deck(), 0.008), rng.choice((0.012, 0.02, 0.03))) for _ in range(46)] + [((rng.uniform(LEFT, END), -0.5 + rng.uniform(-0.17, 0.17), 0.108), rng.choice((0.010, 0.014, 0.022))) for _ in range(34)]
    places += [((rng.uniform(LEFT, END), 6.43 + rng.uniform(-0.2, 0.2), 0.148), rng.choice((0.010, 0.014, 0.022))) for _ in range(26)]
    out.append(bits(places, crumb, "Crumbs", 3))
    for _ in range(34):
        x, y = deck()
        if x > 117:
            out += drop(x, y, -0.004, rng.choice((0.02, 0.03, 0.045, 0.07)), 0.35)
    for _ in range(26):
        out += drop(rng.gauss(128, 5.5) if rng.random() < 0.7 else rng.uniform(LEFT + 1, END - 1), -0.5 + rng.uniform(-0.16, 0.16), 0.098, rng.choice((0.014, 0.02, 0.03)), 0.35)
    green, r = Mat("Pea", "#7fa33c", "Satin", 0.35).mottle(0.12, 8), mine("pea")[0] / 2
    green.b.inputs["Subsurface Weight"].default_value = 0.2
    for x, y, z in ((110.9, 7.15, 0), (111.25, 6.95, 0), (134.9, 7.25, 0), (119.6, 7.3, 0), (113.9, -0.47, 0.10), (114.25, -0.58, 0.10)):
        o = rooms.ball((0, 0, 0), (r, r * 0.97, r * 0.93), green, 20)
        for v in o.data.vertices:
            v.co *= 1 + 0.05 * noise.noise(v.co * 20 + Vector((x, 0, 0)))
        out += at([o], x, y, z + r * 0.92)
    return out + at(spork(), 119.9, 7.02, 0.0, turn=7)


def spork():
    """White throwaway plastic, 16 cm long, lying along X."""
    long, wide = size("spork")
    m = plastic("#efece3", 0.28)
    xs = np.linspace(-long / 2, long / 2, 60)
    half = np.interp(xs, [-long / 2, -long / 2 + 0.1, -0.2, 0.55, 0.95, 1.25, 1.45, long / 2], [0.10, 0.145, 0.095, 0.085, 0.26, wide / 2, wide / 2 - 0.01, 0.26])
    rows = []
    for x, h in zip(xs, half):
        bowl = max(0.0, math.sin(np.clip((x - 0.55) / (long / 2 - 0.55), 0, 1) * math.pi * 0.86)) * 0.13
        up = 0.05 + 0.10 * math.exp(-((x - 0.55) / 0.5) ** 2) + 0.10 * max(0, (x - 1.2)) ** 1.5
        rows.append([(x, h * t, up + bowl * (t * t - 0.55) + (0.035 if bowl < 0.02 else 0.0) * (abs(t) > 0.85)) for t in np.linspace(-1, 1, 15)])
    o = rooms.loft(rows, m, closed=False, name="Spork")
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness = 0.022
    gaps = [kit.box(long / 2 - 0.26, long / 2 + 0.02, y - 0.014, y + 0.014, 0.10, 0.16, dark("#55504a"), 0, name="Gap") for y in (-0.09, 0.09)]
    return [o] + gaps


def steps():
    """How high the two steps are, from level3.json: the belt, the first stack and the counter."""
    y = [g["y"] for g in json.loads((Path(__file__).resolve().parent / "level3.json").read_text())["ground"] if g["kind"] in ("Conveyor", "TrayStair", "MeatCounter")]
    levels = sorted(set(y))
    return levels[1] - levels[0], levels[2] - levels[1]


def stairs(whole=True):
    """Two stacks of trays. The upper one stands on the lower one, so each tray runs on under the next. whole: without, two plain blocks that take the photograph, for thin rims would fray."""
    low, high = STAIR
    body, panel = brushed(shared.STEEL, "X", 0.30), brushed("#b2aea4", "X", 0.34)
    out = [soft_box(END + 0.01, RIGHT, -0.70, 6.9, -0.35, -0.01, body, 0.03, 3, "Table"), soft_box(END + 0.01, RIGHT, -0.60, 6.8, -2.5, -0.3, panel, 0.03, 3, "TableFront"),
           soft_box(WALL_END + 0.02, RIGHT, 6.62, DEEP + 0.1, -0.3, 1.17, body, 0.05, 3, "Corner"), soft_box(END + 0.01, WALL_END + 0.02, 6.8, DEEP + 0.1, -0.3, -0.004, body, 0.01, 2, "DeckEnd")]
    out += tray_rails(END, RIGHT)
    first, second = steps()
    pile = (lambda colors, seed, tall: stack(colors, tall, 0.36, 0.15, seed)) if whole else (lambda _, __, tall: [art.loft(TRAY_W, TRAY_D, 0.38, [(0.03, 0.0), (0.0, 0.05), (0.0, tall - 0.03), (0.02, tall)], body, n=10)])
    place = lambda colors, seed, x, y, z, tall: at(at(pile(colors, seed, tall), turn=90), x + TRAY_D / 2 + 0.01, y + TRAY_W / 2, z)
    out += place(("blue", "peach", "mint"), 4, low, -0.57, 0.0, first)
    return out + fountain.solidly(place(("cream", "blue", "pink"), 6, high, -0.55, first, second), right=COUNTER)  # Their rims are as high as the counter, so they end where it begins, or the two would flicker.


# ---- obstacles ---------------------------------------------------------------------------------------------------------

def pastel_trays(h):
    """Six trays with their short side to the player, 25 cm wide. They are deeper than the path and run on into the slot behind the belt."""
    return at(at(stack(("pink", "cream", "blue", "peach", "pink", "mint"), h, 0.40, 0.22, 2, 0.03, 0.7), turn=90), 0, TRAY_W / 2, 0)


def tumbler(color, r=None, h=None, seed=0):
    """A plastic glass, upside down."""
    r, h = r or mine("juice glass")[0] / 2, h or mine("juice glass")[1]
    m = plastic(color, 0.25)
    return [lathe([(0, h - 0.045), (r * 0.55, h - 0.04), (r * 0.66, h - 0.01), (r * 0.74, h), (r * 0.80, h - 0.02), (r * 0.83, h * 0.72), (r * 0.90, h * 0.70), (r * 0.975, 0.10), (r, 0.07), (r, 0.0)], m, sides=36, name="Tumbler")]


def dish_plate(r=size("dinner plate")[0] / 2):
    """A white canteen plate, lying on its foot."""
    m = Mat("China", "#f0eee6", "Gloss", 0.1).mottle(0.012, 2)
    m.b.inputs["Coat Weight"].default_value = 0.4
    return [lathe([(0, 0.07), (r * 0.56, 0.07), (r * 0.64, 0.10), (r * 0.72, 0.20), (r * 0.96, 0.335), (r * 0.99, 0.35), (r, 0.335), (r * 0.985, 0.31), (r * 0.72, 0.15), (r * 0.60, 0.03), (r * 0.58, 0.0), (r * 0.52, 0.0), (r * 0.50, 0.04), (0, 0.04)], m, sides=96, name="Plate")]


RACK = "#56789c"


def rack(w, h, d=DEEP - 4.3 - 0.15):
    """A rack for the dishwasher, half a metre wide, with clean dishes under the grid that holds them down. Its front is Y = 0 and its rim is at h.

    It is 10 cm high. The lowest 4 cm are down in a well beside the belt, whose steel collar belongs to the ground, and its back is in the dishwasher.
    """
    m, grid, low = plastic(RACK, 0.34), plastic("#6f90b2", 0.34), -0.30
    a, t, out = w / 2, 0.17, []
    out.append(kit.box(-a - 0.07, a + 0.07, -0.07, d, 0.0, 0.012, dark("#211f1d"), 0, name="Well"))  # Or one would see the belt through it.

    def side(long, handle=True):
        """One wall along X, its outside at Y = 0: a rim with a lip, a band, and a lattice of upright and level bars."""
        out = [soft_box(0.2, long - 0.2, 0.03, t - 0.02, h - 0.62, h - 0.52, m, 0.02, 2, "Band"), soft_box(0.2, long - 0.2, 0.03, t - 0.02, h - 1.06, h - 0.94, m, 0.02, 2, "Band"), soft_box(0.2, long - 0.2, 0.03, t - 0.02, low, h - 1.36, m, 0.02, 2, "Band")]
        n = round(long / 0.5)
        for i in range(1, n):
            x = long * i / n
            out.append(soft_box(x - 0.05, x + 0.05, 0.015, t - 0.01, low, h - 0.1, m, 0.018, 2, "Bar"))
        if handle:  # The bars make room for a hand.
            c = long / 2
            out.append(soft_box(c - 1.55, c + 1.55, -0.012, t + 0.01, h - 1.04, h - 0.02, m, 0.05, 4, "HandlePlate"))
            out += at([art.loft(2.3, 0.56, 0.27, [(-0.06, -0.01), (-0.055, 0.022), (-0.02, 0.030), (0.0, 0.012), (0.03, -0.05)], m, n=10, cap=False, name="HandleLip")], c, -0.012, h - 0.50, tilt=90)
            out += at([art.loft(2.3, 0.56, 0.27, [(0.0, 0.0), (0.0, 0.004)], dark("#1d2833"), n=10, name="HandleHole")], c, -0.012, h - 0.50, tilt=90)
        return out
    out += at(side(w), -a, 0, 0) + at(side(d, False), a, 0, 0, turn=90) + at(side(d, False), -a + t, 0, 0, turn=90)
    out.append(art.loft(w, d, 0.22, [(0.0, h - 0.20), (0.0, h - 0.035), (0.012, h - 0.010), (0.035, h), (t - 0.035, h), (t - 0.012, h - 0.010), (t, h - 0.035), (t, h - 0.20), (0.0, h - 0.20)], m, (0, d / 2), n=8, cap=False, name="Rim"))
    for x in (-a, a):  # Round corner posts.
        out.append(kit.cylinder(0.20, low, h - 0.05, m, (x - math.copysign(0.215, x), 0.215), 28, bevel=0.0, name="Post"))
    # Clean dishes: glasses upside down on the left, plates on the right.
    rng, r = random.Random(3), mine("juice glass")[0] / 2
    colors = ("#f1ede2", "#a9c9de", "#f1ede2", "#efd9a0", "#a8d0bb", "#f1ede2", "#e9b3a2")
    for i in range(4):
        for j in range(4):
            out += at(tumbler(rng.choice(colors)), -a + 0.34 + r + i * 1.34 + rng.uniform(-0.02, 0.02), 0.36 + r + j * 1.36, h - 0.15 - mine("juice glass")[1] - rng.uniform(0, 0.03))
    for k in range(5):
        out += at(dish_plate(), a - 0.30 - size("dinner plate")[0] / 2 + rng.uniform(-0.05, 0.05), 0.32 + size("dinner plate")[0] / 2 + k * 0.03, h - 0.15 - 0.36 - k * 0.15, turn=k * 50)
    # The grid lies inside the rim, level with it.
    x0, x1, y0, y1 = -a + t + 0.02, a - t - 0.02, t + 0.02, d
    for z0, z1, mat in ((h - 0.10, h - 0.004, grid),):
        nx, ny = round((x1 - x0) / 0.52), round((y1 - y0) / 0.52)
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            out.append(soft_box(x - 0.045, x + 0.045, y0, y1, z0, z1, mat, 0.02, 2, "Grid"))
        for i in range(ny + 1):
            y = y0 + (y1 - y0) * i / ny
            out.append(soft_box(x0, x1, y - 0.045, y + 0.045, z0 + 0.01, z1 - 0.006, mat, 0.02, 2, "Grid"))
    for _ in range(60):  # Still wet.
        x, y = x0 + (x1 - x0) * rng.randrange(nx + 1) / nx + rng.uniform(-0.02, 0.02), rng.uniform(y0, 3.2)
        out += drop(x, y, h - 0.006, rng.choice((0.014, 0.02, 0.028)), 0.5)
    return out


SNACK = size("snack tray")


def snack_wells():
    return [(-1.16, -0.02, -0.86, 0.02), (0.14, 1.16, -0.86, 0.02), (-1.16, 0.20, 0.16, 0.86), (0.36, 1.16, 0.16, 0.86)]


def snack_shell(h):
    m = plastic("#4a9c96", 0.34)
    w, d = SNACK[:2]
    return [art.loft(w, d, 0.24, [(0.07, h - 0.030), (0.02, h - 0.026), (0.0, h - 0.034), (0.02, h - 0.05), (0.10, h - 0.055), (0.17, 0.05), (0.21, 0.0), (0.4, 0.0)], m, n=8, name="SnackSkirt"), relief(w, d, 0.24, h, snack_wells(), m, min(h - 0.10, 0.50), 0.10, 0.032, 0.13, "SnackTop")]


@cached
def _baked(color, spots):
    m = Mat("Baked" + color, color, "Matte", 0.85)
    own = own_noise(m, (1, 1, 1), 2.4, 5)
    m.paint(_mix(m, span(m, own_noise(m, (1, 1, 1), 9, 4), 0.56, 0.72, 0.0, 0.6), m.ramp(own, [(0.3, shade(color, -0.18)), (0.5, color), (0.72, shade(color, 0.22))]), spots))
    return m.bump(own_noise(m, (1, 1, 1), 14, 5, 0.7), 0.6, 0.02)


def cracker(r=cm(2.0)):
    """A round cracker, 4 cm across, with a wavy edge and its pricks."""
    n, v, t = 64, [], 0.045
    edge = [r * (1 + 0.022 * math.cos(16 * a)) for a in np.linspace(0, TAU, n, endpoint=False)]
    rings = []
    for k, z in ((0.05, t * 1.9), (0.5, t * 2.1), (0.85, t * 1.9), (0.97, t * 1.4), (1.0, t), (0.97, 0.3 * t), (0.85, 0.0), (0.05, 0.0)):
        rings.append([(math.cos(a) * e * k, math.sin(a) * e * k, z + 0.006 * noise.noise(Vector((math.cos(a) * k * 5, math.sin(a) * k * 5, z)))) for a, e in zip(np.linspace(0, TAU, n, endpoint=False), edge)])
    out = [rooms.loft(rings, _baked("#d9a95f", "#a8692c"), True, True, name="Cracker")]
    hole = dark("#8a5a2c")
    return out + [lathe([(0, 0.004), (0.017, 0.003), (0.02, 0)], hole, (math.cos(a) * q, math.sin(a) * q, t * 2.02), 8, "Prick") for q, c in ((0.0, 1), (0.17, 5), (0.30, 8)) for a in np.linspace(0, TAU, c, endpoint=False)]


def cheese(seed=0):
    s = mine("cheese cube")[0] / 2
    m = Mat("Cheese", "#e3ae52", "Satin", 0.5).mottle(0.06, 4)
    m.b.inputs["Subsurface Weight"].default_value = 0.25
    m.b.inputs["Subsurface Radius"].default_value = (0.1, 0.05, 0.02)
    m.bump(own_noise(m, (1, 1, 1), 7, 4), 0.35, 0.02)
    return [soft_box(-s, s, -s * 0.95, s * 0.95, 0, 2 * s, m, 0.026, 3, "Cheese")]


def grape(seed=0):
    a, b = (q / 2 for q in mine("grape"))
    m = Mat("Grape", "#5d2348", "Gloss", 0.28)
    m.paint(m.ramp(own_noise(m, (1, 1, 1), 1.8, 4), [(0.3, "#47193a"), (0.52, "#64284c"), (0.72, "#8d4a66")]))
    m.b.inputs["Subsurface Weight"].default_value = 0.2
    return [rooms.ball((0, 0, 0), (b, a, a), m, 28), lathe([(0, 0.02), (0.02, 0.018), (0.028, 0)], dark("#6b5a35"), (0, 0, a * 0.99), 10, "Stem")]


def cookie(seed=5):
    """With chocolate chips, 4.6 cm across."""
    r, h = mine("cookie")[0] / 2, mine("cookie")[1]
    rng, rings = random.Random(seed), []
    for k, z in ((0.03, 1.0), (0.35, 1.0), (0.65, 0.95), (0.85, 0.80), (0.96, 0.52), (1.0, 0.25), (0.97, 0.03), (0.8, 0.0), (0.03, 0.0)):
        ring = []
        for a in np.linspace(0, TAU, 60, endpoint=False):
            p = Vector((math.cos(a) * k, math.sin(a) * k, 0))
            ring.append((p.x * r * (1 + 0.04 * noise.noise(p * 2.5)), p.y * r * (1 + 0.04 * noise.noise(p * 2.5)), h * z * (1 + 0.16 * noise.noise(p * 4 + Vector((seed, 0, 0))))))
        rings.append(ring)
    chip = Mat("Chip", "#3b2116", "Satin", 0.4).mottle(0.15, 10)
    out = [rooms.loft(rings, _baked("#b98145", "#8c5526"), True, True, name="Cookie")]
    for i in range(12):
        a, q = i * 2.4, r * 0.86 * math.sqrt((i + 0.5) / 12)
        out += at([rooms.ball((0, 0, 0), (0.045, 0.04, 0.035), chip, 12)], math.cos(a) * q, math.sin(a) * q, h * (0.97 - 0.25 * (q / r) ** 3), turn=i * 50)
    return out


def snack_tray(h):
    """A snack in a moulded tray, 13 x 10 x 4 cm, under film: crackers, cheese cubes, grapes and a cookie."""
    rng, out = random.Random(8), snack_shell(h - 0.03)
    for i in range(7):  # A row of crackers that lean on each other.
        out += at(at(cracker(), tilt=0, roll=-60), -0.80 + i * 0.105, -0.42, 0.385 + 0.003 * i)
    for i, (x, y, z, turn) in enumerate(((0.33, -0.66, 0.275, 8), (0.68, -0.66, 0.275, -8), (0.98, -0.28, 0.275, 14), (0.64, -0.22, 0.275, 20), (0.32, -0.27, 0.275, -6), (0.98, -0.66, 0.275, 3), (0.46, -0.48, 0.45, 35), (0.84, -0.46, 0.45, -20))):
        out += at(cheese(), x, y, z, turn=turn)
    a = mine("grape")[0] / 2
    for i, (x, y, k) in enumerate(((-0.96, 0.38, 0), (-0.56, 0.36, 0), (-0.14, 0.38, 0), (-0.92, 0.68, 0), (-0.48, 0.67, 0), (-0.04, 0.68, 0), (-0.72, 0.52, 1), (-0.28, 0.53, 1))):
        out += at(at(grape(), tilt=rng.uniform(-70, 20), roll=rng.uniform(-40, 40)), x, y, 0.27 + a + k * 0.10, turn=rng.uniform(-60, 60))
    out += at(at(at(cookie(), turn=40), tilt=12), 0.76, 0.52, 0.47)
    # The film is welded to the rim and sinks a little between the walls.
    w, d = SNACK[0] - 0.10, SNACK[1] - 0.10
    nx, ny = 52, 40
    v = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - 0.5) * w, (j / ny - 0.5) * d
            e = min(1, min(w / 2 - abs(x), d / 2 - abs(y)) / 0.25)
            far = math.hypot(max(0, abs(x) - w / 2 + 0.2), max(0, abs(y) - d / 2 + 0.2))  # Round corners, like the rim.
            if far > 0.2:
                x, y = [math.copysign(half - 0.2 + (abs(q) - half + 0.2) * 0.2 / far, q) for q, half in ((x, w / 2), (y, d / 2))]
            v.append((x, y, h - 0.022 + 0.022 * noise.noise(Vector((x * 1.9 + y * 2.2, y * 1.1, 2.0))) * e + 0.012 * abs(noise.noise(Vector((x * 5, y * 2.5, 7)))) * e))
    out.append(mesh("Film", v, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)], film()))
    out.append(art.loft(w, d, 0.20, [(0.0, h - 0.032), (0.0, h - 0.022), (0.07, h - 0.022), (0.07, h - 0.032)], plastic("#8fc4bf", 0.25), n=8, cap=False, name="Weld"))
    lid = at(decal("belt_snack", cm(4.2), cm(2.8), 0, 0, 0, 0.006, 0.10, flat=True, rough=0.4), -0.02, 0.08, h - 0.006, turn=5)
    tab = at([soft_box(-0.16, 0.16, -0.16, 0.16, 0, 0.012, film(), 0.005, 1, "Tab")], SNACK[0] / 2 - 0.09, -SNACK[1] / 2 + 0.09, h - 0.02, turn=45)
    return out + lid + tab


def broken_snack():
    """What is left of it, flat and three units wide: two halves of the tray, the film, and a lunch that nobody gets."""
    rng, out = random.Random(21), []
    h = 0.34  # Trodden flat.
    left = fountain.solidly(at(snack_shell(h), turn=14), right=0.05)
    right = fountain.solidly(at(snack_shell(h), turn=191), right=-0.18)
    out += at(left, -0.28, 0.10, 0.0, turn=-9) + at(right, 0.55, 0.06, 0.03, turn=172, tilt=3)
    for x, y, z, turn, tilt in ((-1.15, -0.85, 0.02, 0, 0), (-0.62, -0.98, 0.02, 40, 0), (-0.98, -0.72, 0.09, 80, 10), (1.25, -0.72, 0.02, 20, 0), (0.35, -0.95, 0.02, 20, 0)):
        out += at(at(cracker(), tilt=tilt), x, y, z, turn=turn)
    out += at(fountain.solidly(at(cracker(), turn=30), right=0.06), 1.05, -0.95, 0.02, turn=35) + at(fountain.solidly(at(cracker(), turn=130), right=-0.02), 1.32, -1.02, 0.02, turn=205)
    for x, y, turn in ((-0.22, -0.92, 30), (0.82, -0.98, 12), (1.48, -0.25, 50), (-1.52, -0.30, -20), (0.02, -0.68, 65), (1.36, 0.72, 10), (-1.30, 0.78, 33)):
        out += at(cheese(), x, y, 0.0, turn=turn)
    a = mine("grape")[0] / 2
    for x, y in ((0.62, -0.72), (-1.48, 0.28), (1.78, -0.02), (0.15, 0.98), (-0.55, 0.96), (1.05, -0.45)):
        out += at(at(grape(), tilt=rng.uniform(-80, 80)), x, y, a * 0.95, turn=rng.uniform(0, 180))
    out += at(at(cookie(), tilt=4), 0.72, 0.62, 0.10)
    out.append(bits([((rng.gauss(0, 0.85), rng.gauss(-0.55, 0.40), 0.01), rng.choice((0.014, 0.022, 0.035))) for _ in range(120)], _baked("#d9a95f", "#a8692c"), "Crumbs", 2))
    # The film, crumpled, with its label still on it.
    nx, ny, v = 46, 34, []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - 0.5) * 1.9, (j / ny - 0.5) * 1.25
            p = Vector((x * 1.6, y * 1.6, 3.0))
            v.append((x + 0.10 * noise.noise(p * 1.7), y + 0.10 * noise.noise(p * 1.7 + Vector((9, 0, 0))), 0.40 + 0.13 * abs(noise.noise(p)) + 0.07 * abs(noise.noise(p * 2.7)) - 0.10 * (abs(x) / 0.95) ** 3))
    out += at([mesh("Film", v, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)], film())], -0.42, 0.18, 0, turn=18)
    return out + at(at(decal("belt_snack", cm(5.4), cm(3.6), 0, 0, 0, 0.006, 0.12, flat=True, rough=0.4), tilt=3, roll=-3), -0.50, 0.06, 0.535, turn=24)


# ---- the wall ----------------------------------------------------------------------------------------------------------

TILE, JOINT = mine("wall tile")[0], mine("grout")[0]


def tiled(x0, x1, z0, z1, holes=(), start=0.0, seed=1, mat=None):
    """Cream tiles of 15 cm on a wall whose face is Y = 0, one of them beginning at X = start and all at Z = 0."""
    rng, out = random.Random(seed), []
    lines = [start + TILE * i for i in range(math.floor((x0 - start) / TILE), math.ceil((x1 - start) / TILE) + 1)], [TILE * i for i in range(-2, 6)]
    for a, b, c, d in pieces(x0, x1, z0, z1, holes, lines):
        j = JOINT / 2
        if b - a < 0.1 or d - c < 0.1:
            continue
        w, h = (b - a) / 2 - j, (d - c) / 2 - j
        o = soft_box(-w, w, 0, 0.12, -h, h, mat or glaze(), 0.035, 4, "WallTile")
        out += at([o], (a + b) / 2, rng.uniform(-0.006, 0.004), (c + d) / 2, turn=rng.uniform(-0.12, 0.12), tilt=rng.uniform(-0.12, 0.12))
    return out


def tiled_side(y0, y1, z0, z1, facing, seed=1):
    """The same on the end of a wall, in the plane X = 0. facing: -1 looks to the left, 1 to the right."""
    if facing > 0:
        return at(tiled(0, y1 - y0, z0, z1, (), 0.0, seed), 0, y0, 0, turn=90)
    return at(tiled(0, y1 - y0, z0, z1, (), (y1 - y0) % TILE, seed), 0, y1, 0, turn=-90)


def wall_body(x0, x1, z0, z1, holes):
    """What the tiles are stuck to."""
    return [kit.box(a, b, WALL_Y + 0.02, DEEP + 0.1, c, d, grout(), 0, name="Body") for a, b, c, d in pieces(x0, x1, z0, z1, holes)]


def recess(x0, x1, z0, z1, seed):
    """A shelf let into the wall: tiles on its sides and its back, and a steel board to put things on."""
    out = at(tiled(x0, x1, z0, z1, (), HATCH[0] + 1.5, seed), 0, DEEP, 0)
    out += at(tiled_side(WALL_Y + 0.08, DEEP, z0, z1, 1, seed + 1), x0, 0, 0) + at(tiled_side(WALL_Y + 0.08, DEEP, z0, z1, -1, seed + 2), x1, 0, 0)
    back = kit.box(x0, x1, DEEP + 0.025, DEEP + 0.09, z0 - 0.1, z1, grout(), 0, name="Grout")
    sides = [kit.box(x + k * 0.02, x + k * 0.05, WALL_Y + 0.05, DEEP + 0.05, z0 - 0.1, z1, grout(), 0, name="Grout") for x, k in ((x0, -1), (x1, 1))]
    return out + sides + [back, kit.box(x0 - 0.06, x1 + 0.06, WALL_Y + 0.05, DEEP + 0.1, z1, z1 + 0.1, grout(), 0, name="Lintel")]


HIGH = 10.0
SHELF = (111.5, 120.5, 1.5, 6.0)  # Where the stacks of trays stand: from, to, its board and its top.
NICHE = (138.5, 142.5, 1.5, 6.0)


def wall_left():
    """A piece of tiled wall with a corner, and a wide recess with a steel counter, under which the dirty trays slide away."""
    a, b, z0, z1 = SHELF
    hole, steel_ = (a, b, -1, z1), brushed(shared.STEEL, "X", 0.28)
    out = at(tiled(WALL_X, b, 0, HIGH, [hole], HATCH[0], 1), 0, WALL_Y, 0) + wall_body(WALL_X + 0.05, b, 0, HIGH, [hole]) + recess(a, b - 0.11, z0, z1, 5)
    out += at(tiled_side(WALL_Y + 0.02, DEEP + 0.1, 0, HIGH, -1, 9), WALL_X, 0, 0)
    # The counter comes forward over the deck. Below it is a steel apron with a slot as wide as a tray.
    lip = [(6.46, 1.24), (6.46, 1.46), (6.50, 1.5), (DEEP, 1.5), (DEEP, 1.38), (6.62, 1.38), (6.62, 1.24)]
    out.append(extrude(lip, a - 0.10, b + 0.01, steel_, "Counter"))
    s0, s1, top = 112.0, 117.8, 1.22
    for p, q in ((a, s0), (s1, b)):
        out.append(soft_box(p, q, WALL_Y - 0.02, WALL_Y + 0.1, 0, 1.38, steel_, 0.02, 2, "Apron"))
    for x in (s0 - 0.02, s1 + 0.02):
        out.append(soft_box(x - 0.09, x + 0.09, WALL_Y - 0.07, WALL_Y + 0.1, 0, 1.38, steel_, 0.03, 3, "SlotFrame"))
        out.append(soft_box(x - 0.05, x + 0.05, WALL_Y + 0.05, DEEP, 0, 1.38, dark("#4a4640"), 0.0, 1, "SlotSide"))
    out.append(kit.box(s0, s1, DEEP - 0.1, DEEP, 0, 1.38, dark("#2b2825"), 0, name="SlotBack"))
    for x in (a + 0.25, 118.3, b - 0.3):
        out += at(screw(0.06), x, WALL_Y - 0.02, 0.9, tilt=90)
    rng = random.Random(5)
    for _ in range(16):
        out += drop(rng.uniform(119.2, b - 0.2), rng.uniform(6.6, 8.6), 1.498, rng.choice((0.02, 0.03, 0.045)), 0.35)
    for x, z, r in ((119.2, 1.27, 0.028), (114.6, 1.30, 0.024)):
        out += trickle(x, 6.46, 1.45, z, r)
    # The notice, in its plastic pouch, held by tape.
    w, h = mine("notice")
    x, z = 110.0, 2.72
    pouch = Mat("Pouch", "#f4f4ee", "Gloss", 0.12)
    out += at([soft_box(-w / 2 - 0.10, w / 2 + 0.10, -0.022, 0, -h / 2 - 0.10, h / 2 + 0.10, pouch, 0.008, 2, "Pouch")] + decal("belt_notice", w, h, 0, -0.022, 0, 0.004, 0.04, rough=0.22), x, WALL_Y - 0.004, z, roll=-1.6)
    tape = Mat("Tape", "#e9dfbf", "Satin", 0.3)
    tape.b.inputs["Alpha"].default_value = 0.62
    for k, turn in ((-1, 42), (1, -47)):
        out += at(at([soft_box(-0.36, 0.36, -0.006, 0, -0.15, 0.15, tape, 0.002, 1, "Tape")], roll=turn), x + k * (w / 2 + 0.02), WALL_Y - 0.032, z + h / 2 + 0.02 - k * 0.03)
    return out + smear(1.1, 0.8, smudge("#a08a63", 3, much=0.5), 109.3, WALL_Y, 0.45, 8) + smear(0.5, 1.3, smudge("#7d6642", 4, "Z", 0.5), 111.0, WALL_Y, 1.0)


def strip(x, top, low, lean=0.0, twist=0.0, y=0.0, seed=0, wide=None):
    """One strip of the curtain, hanging from (x, top). lean: how far its foot is pushed to the side, twist: how far it has turned there, in degrees."""
    w, rng = wide or mine("door strip")[0], random.Random(seed)
    nu, nv, rows, a = 10, 34, [], rng.uniform(-1, 1)
    for j in range(nv + 1):
        t = j / nv
        q = math.radians(twist) * t ** 1.3 + 0.10 * a * math.sin(t * 2.6)
        mid = x + lean * t ** 1.5
        rows.append([])
        for i in range(nu + 1):
            u = i / nu - 0.5
            bow = 0.10 * (1 - 4 * u * u) * (0.35 + t) + 0.03 * math.sin(t * 7 + seed)
            rows[-1].append((mid + math.cos(q) * u * w - math.sin(q) * bow * 0.5, WALL_Y + 0.55 + y + math.sin(q) * u * w - bow * math.cos(q), top + (low - top) * t + 0.10 * lean * u * t))
    edges = [[Vector(row[k]) for row in rows] for k in (0, -1)]
    return [rooms.loft(rows, strip_plastic(), closed=False, name="Strip"), tubes(edges + [[Vector(q) for q in rows[-1]]], 0.016, strip_edge(), 6, name="StripEdge")]


OPENING = (121.75, 134.25, 4.75)  # Of the hatch: from, to, how high.


def curtain():
    """What strip() needs for each of them: eight, which overlap as they do in real life."""
    a, b, top = OPENING
    for i in range(8):
        x = (a + b) / 2 + (i - 3.5) * 1.55
        over = 1.24 if 122.2 < x < 133.8 else 0.25
        lean, twist = {4: (-1.25, 62), 3: (-0.35, 14), 5: (0.18, -9)}.get(i, (0.06 * (i % 3 - 1), 4 * (i % 2) - 2))
        yield x, top - 0.10, over + 0.04 * (i % 3) + (0.28 if i == 4 else 0), lean, twist, 0.07 * (i % 2) - (0.14 if i == 4 else 0), i + 2


def curtain_shape():
    """Two flat sheets that take the photograph of the strips, left and right of the gap. Strips that hang behind each other would fray."""
    rows, out = [], []
    for how in curtain():
        made = strip(*how)
        v = [q.co for q in made[0].data.vertices]
        rows.append([(min(v[k:k + 11], key=lambda q: q.x), max(v[k:k + 11], key=lambda q: q.x)) for k in range(0, len(v), 11)])
        for o in made:
            bpy.data.objects.remove(o)
    for part in (rows[:5], rows[5:]):
        line = [(q[0].x, q[0].z) for q in part[0]]
        for k, one in enumerate(part):  # Along the feet, each from the end of the last one.
            line += [(max(one[-1][0].x, line[-1][0]), one[-1][0].z), (one[-1][1].x, one[-1][1].z)] if k < len(part) - 1 else []
        line += [(q[1].x, q[1].z) for q in reversed(part[-1])]
        line = [(x, z + 0.17 if z < 1.8 else z) for x, z in line]  # The feet bow forward a little, and below them the photograph shows nothing.
        out.append(mesh("Curtain", [(x, WALL_Y + 0.50, z) for x, z in line], [tuple(range(len(line)))], None, smooth=False))
    return out


def hatch(strips=True):
    """The mouth of the dishwasher: a steel front with a strip curtain, through which the racks go in. It is dark and wet behind it."""
    x0, x1 = HATCH
    a, b, top = OPENING
    steel_, up, lip, inside = brushed("#c2beb4", "X", 0.30), brushed("#c0bcb2", "Z", 0.32), steel("#c9c4b9", 0.22), Mat("WetSteel", "#67655f", "Metal", 0.34)
    inside.paint(inside.ramp(inside.noise((1, 1, 0.3), 1.6, 5), [(0.3, "#3f3d3a"), (0.55, "#67655f"), (0.8, "#827f77")]))
    y = WALL_Y - 0.10
    out = [soft_box(x0 + 0.03, a, y, DEEP + 0.1, 0, HIGH, up, 0.045, 4, "Jamb"), soft_box(b, x1 - 0.03, y, DEEP + 0.1, 0, HIGH, up, 0.045, 4, "Jamb"), soft_box(a - 0.02, b + 0.02, y + 0.012, DEEP + 0.1, top, HIGH, steel_, 0.045, 4, "Header")]
    # A rolled edge around the opening.
    r = 0.11
    line = [(a, y + 0.02, 0.0), (a, y + 0.02, top), (b, y + 0.02, top), (b, y + 0.02, 0.0)]
    from things_sill import rounded
    out.append(tubes([rounded(line, 0.30, 7)], r, lip, 14, name="Edge"))
    # The dishwasher itself: wet walls, a pipe with nozzles, darkness.
    out += [kit.box(a, a + 0.03, y + 0.1, DEEP, 0, top, inside, 0, name="InnerSide"), kit.box(b - 0.03, b, y + 0.1, DEEP, 0, top, inside, 0, name="InnerSide"), kit.box(a, b, DEEP - 0.02, DEEP, 0, top, inside, 0, name="InnerBack")]
    for z, d in ((3.55, 9.4), (2.15, 10.6)):
        out.append(kit.cylinder(0.16, a, b, lip, (d, z), 20, bevel=0, axis="X", name="Pipe"))
        for x in np.arange(a + 0.7, b, 1.45):
            out.append(kit.cylinder(0.10, z - 0.36, z - 0.1, steel("#b39a62", 0.3), (x, d - 0.02), 14, top=0.13, bevel=0.01, name="Nozzle"))
    # The curtain on its rod. The strips lie on the rack; one is pushed aside where a hand just was.
    out.append(kit.cylinder(0.07, a, b, lip, (WALL_Y + 0.55, top - 0.14), 16, bevel=0, axis="X", name="Rod"))
    if strips:
        for how in curtain():
            out += strip(*how)
    else:
        out += curtain_shape()
    # On the left the thermometer, on the right the buttons.
    d = mine("dial")[0] / 2
    gx, gz = (x0 + a) / 2, 3.15
    out += at([lathe([(d * 0.86, 0.05), (d * 0.90, 0.10), (d * 0.98, 0.10), (d * 1.04, 0.06), (d * 1.06, 0.0)], lip, sides=48, name="DialRing")], gx, y, gz, tilt=90)
    face = hooks.plate(1.79 * d, 1.79 * d, 0.03, printed("belt_gauge", 0.25), 0.895 * d)
    out += at([face], gx, y, gz, tilt=90)
    bx = (x1 + b) / 2
    out += at([art.loft(0.80, 1.75, 0.10, [(0, 0), (0, 0.10), (0.03, 0.13)], plastic("#3b3d3f", 0.4), n=5, name="Box")], bx, y, 2.75, tilt=90)
    for z, color in ((3.20, "#2f9a57"), (2.45, "#c8352f")):
        out += at([lathe([(0, 0.14), (0.16, 0.135), (0.20, 0.11), (0.205, 0.03), (0.25, 0.03), (0.26, 0.0)], plastic(color, 0.25), sides=32, name="Button")], bx, y - 0.13, z, tilt=90)
    for words, z in (("START", 2.86), ("STOP", 2.11)):
        out.append(text(words, 0.115, Mat("White", "#ece9e0", "Matte", 0.6), (bx, y - 0.1315, z), "front", "DIN Alternate Bold.ttf", 0.0005))
    for x in (x0 + 0.30, x1 - 0.30):
        for z in (0.42, 1.55, 4.55, 5.6):
            out += at(screw(0.07), x, y, z, tilt=90)
    for x in (a + 0.9, b - 0.9):
        out += at(screw(0.07), x, y + 0.012, 5.05, tilt=90)
    out += decal("belt_sign", cm(24), cm(3.2), (a + b) / 2, y + 0.012, 5.13, 0.02, 0.06, rough=0.35)
    # Steam and splashes: drops on the steel, and some that run.
    rng = random.Random(4)
    for _ in range(70):
        x = rng.choice((rng.uniform(x0 + 0.15, a - 0.15), rng.uniform(b + 0.15, x1 - 0.15)))
        out += at(drop(0, 0, 0, rng.choice((0.014, 0.02, 0.03)), 0.5), x, y, rng.uniform(0.3, 5.2), tilt=90)
    for x, z1, z0, k in ((x0 + 0.95, 2.3, 1.1, 0.030), (x0 + 0.45, 1.9, 0.6, 0.026), (x1 - 0.36, 1.7, 0.7, 0.030), (x1 - 0.95, 1.5, 0.35, 0.026)):
        out += trickle(x, y, z1, z0, k)
    return out + smear(0.9, 1.6, smudge("#ecebe4", 4, "Z", 0.5), x0 + 0.6, y, 1.2) + smear(0.8, 1.4, smudge("#ecebe4", 5, "Z", 0.45), x1 - 0.6, y, 1.1)


def wall_right():
    """Tiles again, with a smaller recess for clean bowls, and the corner at the end."""
    out = at(tiled(HATCH[1], WALL_END, 0, HIGH, [NICHE], HATCH[1], 2), 0, WALL_Y, 0) + wall_body(HATCH[1], WALL_END - 0.05, 0, HIGH, [NICHE]) + recess(*NICHE, 15)
    out += at(tiled_side(WALL_Y + 0.02, DEEP + 0.1, 0, HIGH, 1, 19), WALL_END, 0, 0)
    a, b, z0, _ = NICHE
    out.append(soft_box(a - 0.12, b + 0.12, WALL_Y - 0.30, DEEP, z0 - 0.02, z0 + 0.10, brushed(shared.STEEL, "X", 0.28), 0.035, 3, "Sill"))
    return out + smear(1.6, 0.7, smudge("#8a6f45", 3), 136.5, WALL_Y, 0.6, -6)


def shelf_trays():
    """Clean ones, as they came out of the dishwasher: one stack of nine, a little askew."""
    a = at(stack(("blue", "mint", "pink", "mint", "cream", "peach", "blue", "mint", "pink"), 1.72, 0.40, 0.24, 7, 0.05, 1.2), 115.25, 6.46 + TRAY_D / 2 - 0.3, 1.504, turn=0.8)
    return a


def bowls():
    """Cereal bowls in each other, upside down."""
    r, h = size("cereal bowl")[0] / 2, size("cereal bowl")[1]
    out, rng = [], random.Random(2)
    for i, c in enumerate(("#f0ece0", "#a9c4de", "#f0ece0", "#ecb5bd", "#a9d3bd", "#f0ece0")):
        m = plastic(c, 0.22)
        line = [(0, h - 0.07), (r * 0.40, h - 0.07), (r * 0.43, h), (r * 0.48, h), (r * 0.50, h - 0.07), (r * 0.72, h * 0.72), (r * 0.90, h * 0.38), (r * 0.975, 0.08), (r, 0.05), (r * 1.005, 0.02), (r, 0.0), (r * 0.94, 0.0), (r * 0.85, h * 0.36)]
        out += at([lathe(line, m, sides=80, name="Bowl")], rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), i * 0.235)
    return out


def spray_bottle():
    """Cleaner for the belt, 24 cm high, its nozzle to the left."""
    w, d, h = mine("spray bottle")
    shell, white, blue = plastic("#eef1ee", 0.25), plastic("#f1efe8", 0.3), plastic("#2f74b5", 0.3)
    k, rings = 48, []

    def oval(rx, ry, z, x=0.0):
        return [(x + math.copysign(abs(math.cos(a)) ** 0.8, math.cos(a)) * rx, math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)) * ry, z) for a in np.linspace(0, TAU, k, endpoint=False)]
    for z, f in ((0.0, 0.90), (0.04, 0.96), (0.12, 1.0), (1.0, 1.0), (2.2, 1.0), (2.55, 0.97), (2.85, 0.84), (3.10, 0.62), (3.28, 0.42), (3.36, 0.36)):
        rings.append(oval(w / 2 * f, d / 2 * (f if f > 0.5 else 0.48), z))
    out = [rooms.loft(rings, shell, True, True, name="Bottle")]
    label = Mat("SprayLabel", "#ffffff", "Satin", 0.35)
    t = label.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / "belt_spray.jpg"), check_existing=True)
    label.paint(t.outputs[0])
    n = 40
    line = [(math.copysign(abs(math.cos(a)) ** 0.8, math.cos(a)) * (w / 2 + 0.006), math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a)) * (d / 2 + 0.006)) for a in np.linspace(math.pi * 0.98, math.pi * 2.02, n + 1)]
    far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(line), axis=0).T))])
    o = mesh("Label", [(x, y, z) for z in (0.42, 2.10) for x, y in line], [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], label)
    uv = o.data.uv_layers.new()
    for l in o.data.loops:
        i = l.vertex_index
        uv.data[l.index].uv = (far[i % (n + 1)] / far[-1], float(i > n))
    out.append(o)
    out.append(lathe([(0.30, 3.30), (0.36, 3.30), (0.37, 3.34), (0.37, 3.62), (0.34, 3.66), (0.2, 3.66)], blue, sides=36, name="Collar"))
    for i in range(18):
        a = i / 18 * TAU
        out.append(soft_box(-0.012, 0.012, -0.012, 0.012, 3.36, 3.60, blue, 0.004, 1, "Grip"))
        at(out[-1:], math.cos(a) * 0.372, math.sin(a) * 0.372)
    head = [(-0.80, 4.30), (-0.80, 4.56), (-0.55, 4.66), (0.20, 4.78), (0.62, 4.70), (0.72, 4.45), (0.50, 4.22), (0.22, 4.05), (0.20, 3.62), (-0.20, 3.62), (-0.22, 4.18), (-0.5, 4.26)]
    line = [tuple(p) for p in rooms.smooth(head, 5)]
    out.append(mesh("Head", [(x, y, z) for y in (-0.19, 0.19) for x, z in line], [tuple(range(len(line)))[::-1], tuple(range(len(line), 2 * len(line)))] + [(i, (i + 1) % len(line), len(line) + (i + 1) % len(line), len(line) + i) for i in range(len(line))], white, 0.05, 3))
    out.append(pipe([(-0.20, 0, 4.24), (-0.38, 0, 4.05), (-0.45, 0, 3.75), (-0.56, 0, 3.42)], [0.10, 0.11, 0.10, 0.07], blue, 14, 0.8, "Trigger"))
    return out + at([lathe([(0, 0.16), (0.07, 0.16), (0.10, 0.13), (0.15, 0.12), (0.16, 0.0)], blue, sides=24, name="Nozzle")], -0.78, 0, 4.43, roll=-90)


def wall(width):
    """The far wall, which hardly anybody sees: the same tiles, farther away."""
    tiled(-6, width + 6, -3, 15, (), 0.5, 31, glaze("#e6dcc8", 0.2, False))
    kit.box(-8, width + 8, 0.04, 0.5, -4, 16, grout(), 0, name="Body")
    rooms.dapple(width, 6)


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    down = lambda things, x=0.0, y=0.0: at(things, x, y, FLOOR)

    def ground():
        n = math.ceil(END - LEFT + 1.7)
        still = [o for o in at(belt(n, LEFT - 1.0), 0, MID, -SUNK)]
        return down(fountain.solidly(still, right=END + 0.4) + machine() + at(collar(), 128.0, 4.3, 0) + litter())

    def shape(a, b):
        """Simple boxes for what the photograph shows."""
        s = lambda x0, x1, *q: [lv.slab(max(a, x0), min(b, x1), q[0], q[1], FLOOR + q[2], FLOOR + q[3])] if min(b, x1) - max(a, x0) > 0.01 else []
        out = s(LEFT, END, NEAR, FAR_, -0.2, -SUNK) + s(LEFT, END, -0.74, -0.275, -0.16, 0.10) + s(LEFT, END, -0.62, -0.5, -2.5, -0.16) + s(LEFT, END, 6.70, DEEP, -0.1, -0.004)
        ends = [LEFT] + [q for g in GATES for q in g] + [END]
        for p, q in zip(ends[::2], ends[1::2]):
            out += s(p, q, 6.17, 6.70, -0.2, 0.14)
        for p, q in GATES:
            out += s(p, q, FAR_, 6.70, -0.1, -0.004)
        out += s(LEFT, END, -1.35, -0.85, -0.38, 0.12) + s(LEFT, END, -2.30, -1.80, -0.42, 0.08) + s(LEFT, END, -3.25, -2.75, -0.46, 0.04)
        return out + (down(collar(False), 128.0, 4.3) if a < 128 < b else [])
    for name, a, b in (("BeltFloorA", LEFT, 121.0), ("BeltFloorB", 121.0, 134.4), ("BeltFloorC", 134.4, END)):
        lv.part(name, a, b, ground, share="belt", shape=lambda a=a, b=b: shape(a, b), sides=False)
    lv.part("BeltStairs", END, RIGHT, lambda: down(stairs()), shape=lambda: down(stairs(False)))
    lv.part("BeltTile", -3, 3, lambda: at(belt_tile(), 0, MID, 0), "loose", origin=(0, MID, 0), alone=True)
    for name, make, a, b in (("BeltWallLeft", wall_left, WALL_X, HATCH[0]), ("BeltHatch", hatch, *HATCH), ("BeltWallRight", wall_right, HATCH[1], WALL_END)):
        x = (a + b) / 2
        lv.part(name, a, b, lambda m=make: down(m()), "set", 9.0, origin=(x, WALL_Y, FLOOR), ppu=120, shape=(lambda: down(hatch(False))) if make is hatch else None)

    def put(name, make, x, y, z=0.0, half=2.0, order=None):
        lv.part(name, x - half, x + half, make, "set", order or y, origin=(x, y, FLOOR + z))
    put("BeltShelfTrays", lambda: down(shelf_trays()), 115.25, 8.0, 1.5, 3.6)
    put("BeltBowls", lambda: down(at(bowls(), 140.4, 9.35, 1.604)), 140.4, 8.9, 1.6, 1.6)
    put("BeltSpray", lambda: down(at(spray_bottle(), turn=-8), 136.85, 6.93), 136.85, 6.93, 0, 1.0)
    lv.part("BrokenSnack", -2, 2, lambda: at(broken_snack(), 0, 2.0, 0), "loose", origin=(0, 2.0, 0), alone=True)


BLOCKS = {
    "PastelTrays": lambda b: (lambda: pastel_trays(b["top0"] - FLOOR), 0.0),
    "DishRack": lambda b: (lambda: rack(b["x1"] - b["x0"], b["top0"] - FLOOR), 0.0),
    "SnackTray": lambda b: (lambda: snack_tray(b["top0"] - FLOOR), None),
}
