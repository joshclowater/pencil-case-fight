"""Zone 5 of the cafeteria, the Mystery Meat Counter: brushed steel, a checkered paper mat, trays and a silver dome over the golden spork.

Runs inside Blender, on top of real.py. One unit is five centimetres. In this fight the screen stands still and shows X 152 to
168, so most of the work went into that one picture. What is written here is drawn by drawings_cafe_counter.py. The kitchen that
one sees through the hatch in the far wall is out of focus. It is a photograph of its own little scene, taken with

    blender -b --factory-startup -P cafe_counter.py -- kitchen
"""
import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import backdrops_room as rooms
import cafe_shared as cafe
import kit
import real
import things_art as art
from hall_fountain import _xyz, brushed, curve, dark, pipe, plaster
from hall_trophy import _card, _uv
from kit import Mat, lathe, mesh, srgb
from real import Photo, at, cached, cm, shade, size, soft_box, steel
from things_boss import _grey, _math, _mix
from things_sill import bits, span, tubes

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/cafe"
LEFT, RIGHT, TOP, MIDDLE = 144.8, 184.0, 2.0, 160.0  # Where the counter begins and ends, how high it is, and where the treasure stands.
EDGE, ROLL = -1.25, 0.35  # The front of the counter, and how round it is bent down there.
MAT = (155.0, 165.2, 0.4, 5.6)  # The paper: left, right, front, back.
LIP, FLOOR = 0.235, 0.050  # One tray: how high its rim is, and its inside.
FACING = 62.0  # How far the spork is tipped up towards the player, who looks down 30 degrees.

# In centimetres, for things that are not in real.SIZES.
SIZES = {"napkin dispenser": (11, 8.5, 13.5), "service bell": (8.0, 6.0), "order spike": (7.5, 15.0), "order slip": (7.0, 12.0), "oven mitt": (17, 30), "serving plate": (32.5, 15.5), "dome": (28, 13.5, 19),
         "sesame seed": (0.32, 0.19), "parsley leaf": (3.6,), "masking tape": (2.5, 7.5), "table knife": (21, 1.9), "wall board": (48, 26), "heat lamp shade": (20, 17)}


def real_size(name):
    return tuple(cm(x) for x in SIZES[name])


# ---- materials ---------------------------------------------------------------------------------------------------------

def _picture(m, name, vector=None, extend="EXTEND", plain=False):
    t = m.node("ShaderNodeTexImage", extension=extend, interpolation="Cubic")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    if plain:
        t.image.colorspace_settings.name = "Non-Color"
    m.link(vector or m.node("ShaderNodeUVMap", uv_map="UV").outputs[0], t.inputs[0])
    return t.outputs[0]


def _wear(m, kind="Object", scale=1 / 12, shift=(0, 0)):
    """Scratches, dried water and the arcs of a cloth, from counter_steel.jpg."""
    c = m.node("ShaderNodeNewGeometry").outputs["Position"] if kind == "World" else m.node("ShaderNodeTexCoord").outputs["Object"]
    p = m.node("ShaderNodeMapping")
    p.inputs["Scale"].default_value, p.inputs["Location"].default_value = (scale,) * 3, (*shift, 0)
    m.link(c, p.inputs["Vector"])
    s = m.node("ShaderNodeSeparateColor")
    m.link(_picture(m, "counter_steel", p.outputs[0], "REPEAT", True), s.inputs[0])
    return s.outputs


@cached
def counter_steel():
    """The top of the counter: brushed along X, scratched by trays, wiped with a damp cloth, and with the soft light of the high windows in it."""
    m = brushed("#a5a4a0", "X", 0.25)  # A colour that nobody else uses, or the marks would get onto the other counters too.
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    scratch, water, wipe = _wear(m, "World")
    place = m.node("ShaderNodeNewGeometry").outputs["Position"]
    x, y, _ = _xyz(m, place)
    on_top = span(m, y, EDGE + 0.08, EDGE + ROLL)
    scratch, water, wipe = (k("MULTIPLY", q, on_top) for q in (scratch, water, wipe))
    paint = m.color.links[0].from_socket
    # Brushed metal draws every reflection out towards the player, so a window becomes a broad soft stripe.
    glow = None
    for c, wide, much in ((147.2, 0.9, 0.5), (151.6, 1.2, 0.7), (155.6, 0.8, 0.55), (159.9, 1.4, 0.8), (164.6, 1.0, 0.65), (168.4, 1.3, 0.75), (173.5, 1.1, 0.6), (179.0, 1.3, 0.6)):
        g = k("MULTIPLY", span(m, k("ABSOLUTE", k("SUBTRACT", x, c)), wide * 1.5, wide * 0.25), much)
        glow = g if glow is None else k("MAXIMUM", glow, g)
    glow = k("MULTIPLY", glow, k("MULTIPLY", span(m, y, -2.2, 0.8, 0.45, 1.0), span(m, y, 9.0, 4.0, 0.35, 1.0)))
    cloudy = m.node("ShaderNodeTexNoise")
    cloudy.inputs["Scale"].default_value, cloudy.inputs["Detail"].default_value = 0.35, 4
    m.link(place, cloudy.inputs["Vector"])
    paint = _mix(m, 1.0, paint, _grey(m, k("ADD", k("MULTIPLY", cloudy.outputs["Fac"], 0.60), 0.58)), "MULTIPLY")
    lines = _mix(m, 0.5, _grey(m, m.noise((0.10, 9, 1), 2.0, 5, 0.75)), _grey(m, m.noise((0.05, 3.2, 1), 2.0, 4, 0.7)))
    paint = _mix(m, 1.0, paint, _grey(m, span(m, lines, 0.34, 0.66, 0.80, 1.12)), "MULTIPLY")  # The marks of the brush that one can see from afar.
    paint = _mix(m, k("MULTIPLY", glow, 0.55), paint, "#fff1d6")
    paint = _mix(m, k("MULTIPLY", wipe, 0.16), paint, "#8c857a")
    paint = _mix(m, k("MULTIPLY", water, 0.34), paint, "#ece4d2")
    paint = _mix(m, k("MULTIPLY", scratch, 0.85), paint, "#fbf6ea")
    m.paint(paint)
    down = span(m, _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Normal"])[1], -0.15, -0.75)
    m.paint(_mix(m, down, paint, _mix(m, 1.0, paint, "#d9cbb4", "MULTIPLY")))  # The rolled edge looks at the floor of the hall, which is warm and darker.
    rough = m.b.inputs["Roughness"].links[0].from_socket
    m.link(k("ADD", k("ADD", rough, k("MULTIPLY", scratch, 0.25)), k("MULTIPLY", wipe, 0.10), True), m.b.inputs["Roughness"])
    m.b.inputs["Metallic"].default_value = 0.86  # Real steel shows no shadows at all, and here one has to see where the sun falls.
    dents = m.node("ShaderNodeTexNoise")
    dents.inputs["Scale"].default_value, dents.inputs["Detail"].default_value = 0.30, 1
    m.link(place, dents.inputs["Vector"])
    m.bump(dents.outputs["Fac"], 0.25, 0.10)
    return m.bump(scratch, -0.10, 0.006)


@cached
def tray_top(name):
    """Hard plastic in the colours of cafe_shared: pebbled like an orange, and scratched by forks."""
    color = shade(cafe.PASTELS[name], -0.07)  # The sun bleaches them enough.
    m = Mat("Pebbled" + name, color, "Satin", 0.36)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    n = sum(map(ord, name))
    scratch, water, wipe = _wear(m, scale=1 / 9, shift=(n % 7 / 7, n % 11 / 11))
    tone = m.ramp(m.noise((1, 1, 1), 0.7, 4), [(0.32, shade(color, -0.07)), (0.52, color), (0.72, shade(color, 0.10))])
    tone = _mix(m, k("MULTIPLY", scratch, 0.85), tone, shade(color, 0.70))
    tone = _mix(m, k("MULTIPLY", span(m, m.noise((0.3, 1, 1), 6, 7, 0.8), 0.60, 0.74), 0.22), tone, shade(color, -0.32))
    m.paint(_mix(m, k("MULTIPLY", water, 0.38), tone, shade(color, 0.6)))
    m.b.inputs["Subsurface Weight"].default_value = 0.06
    m.b.inputs["Subsurface Radius"].default_value = (0.05, 0.04, 0.04)
    m.link(k("ADD", span(m, m.noise((1, 1, 1), 1.3, 5), 0.35, 0.7, 0.30, 0.44), k("MULTIPLY", scratch, 0.2), True), m.b.inputs["Roughness"])
    flat = span(m, _xyz(m, m.node("ShaderNodeNewGeometry").outputs["True Normal"])[2], 0.985, 0.999)  # The rim is smooth and shines.
    inside = k("MULTIPLY", flat, span(m, _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])[2], FLOOR + 0.06, FLOOR + 0.02))
    m.link(k("SUBTRACT", m.b.inputs["Roughness"].links[0].from_socket, k("MULTIPLY", k("SUBTRACT", 1.0, inside), 0.13), True), m.b.inputs["Roughness"])
    v = m.node("ShaderNodeTexVoronoi", feature="SMOOTH_F1")
    v.inputs["Scale"].default_value = 27
    m.link(m.coords(), v.inputs["Vector"])
    m.bump(k("MULTIPLY", inside, span(m, v.outputs["Distance"], 0.10, 0.62, 1.0, 0.0)), 0.42, 0.010)
    return m.bump(scratch, -0.25, 0.006)


@cached
def mat_paper():
    """The checkered mat: printed a little unevenly, worn white along its folds, with one spot of grease that lets the steel shine through."""
    m = cafe.checker_squares(0.5002)  # Its own copy, for the other zones have clean paper.
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, _ = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    paint = m.color.links[0].from_socket
    paint = _mix(m, 1.0, paint, _grey(m, span(m, m.noise((1, 1, 1), 0.8, 5), 0.3, 0.7, 0.80, 0.94)), "MULTIPLY")
    paint = _mix(m, span(m, m.noise((1, 1, 1), 17, 5, 0.75), 0.54, 0.74, 0.0, 0.30), paint, "#f3e4d4")  # Ink does not reach every fibre.
    ragged = k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 7, 5, 0.7), 0.5), 0.10)
    for q, far, much in ((x, 0.0, 0.62), (y, 0.0, 0.62), (x, 2.55, 0.40), (x, -2.55, 0.40)):
        paint = _mix(m, span(m, k("ABSOLUTE", k("ADD", k("SUBTRACT", q, far), ragged)), 0.050, 0.004, 0.0, much), paint, "#f7efe2")
    spots = None
    for cx, cy, r in ((-3.15, 1.15, 0.52), (-2.50, 0.66, 0.13), (-3.75, 0.72, 0.09), (-2.72, 1.72, 0.07), (2.9, -1.75, 0.20), (3.25, -1.52, 0.07)):
        far = k("SQRT", k("ADD", k("POWER", k("SUBTRACT", x, cx), 2), k("POWER", k("SUBTRACT", y, cy), 2)))
        far = k("ADD", far, k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 3.2, 4), 0.5), r * 0.9))
        s = k("MAXIMUM", span(m, far, r, r * 0.90, 0.0, 0.62), k("MULTIPLY", span(m, k("ABSOLUTE", k("SUBTRACT", far, r * 0.96)), r * 0.10, 0.0), 0.85))
        spots = s if spots is None else k("MAXIMUM", spots, s)
    m.paint(_mix(m, spots, paint, _mix(m, 1.0, paint, "#c79a5c", "MULTIPLY")))
    m.link(span(m, spots, 0.0, 0.6, 0.60, 0.32), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 0.9, 2, 0.4), 0.45, 0.12)
    return m.bump(m.noise((1, 1, 1), 2.6, 4, 0.5), 0.25, 0.03)


@cached
def crepe():
    """Masking tape: thin crinkled paper, and one sees a little of what is below it."""
    m = Mat("Crepe", "#e6d6ab", "Matte", 0.68).mottle(0.06, 4)
    wrinkle = m.noise((9, 0.8, 1), 5, 5, 0.75)
    m.link(_math(m, "ADD", _math(m, "MULTIPLY", wrinkle, 0.25), 0.72, True), m.b.inputs["Alpha"])
    return m.bump(wrinkle, 0.5, 0.012)


@cached
def silver(color="#dedad2", rough=0.10, kind="plain"):
    """Polished by hand for many years: it mirrors the room, but a little softly, and with the lines of the cloth."""
    m = Mat("Silver" + color + kind, color, "Metal", rough)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    lines = m.noise((0.6, 0.6, 30) if kind == "dome" else (0.4, 26, 26), 2.0, 4, 0.7)
    smear = m.noise((1, 1, 1), 1.5, 6, 0.65)
    m.paint(_mix(m, span(m, m.noise((1, 1, 1), 2.6, 7, 0.75), 0.58, 0.74, 0.0, 0.35), color, shade(color, -0.35)))
    m.link(k("ADD", k("MULTIPLY", lines, 0.10), span(m, smear, 0.35, 0.68, rough - 0.05, rough + 0.10), True), m.b.inputs["Roughness"])
    return m.bump(lines, 0.035, 0.004)


@cached
def gold():
    m = Mat("SporkGold", "#eab765", "Metal", 0.12)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    lines, smear = m.noise((0.5, 24, 24), 2.0, 4, 0.7), m.noise((1, 1, 1), 2.2, 6, 0.65)
    m.paint(_mix(m, span(m, m.noise((1, 1, 1), 3.2, 7, 0.75), 0.56, 0.72, 0.0, 0.35), m.ramp(smear, [(0.35, "#e0a550"), (0.65, "#f0c278")]), "#a8691c"))
    m.link(k("ADD", k("MULTIPLY", lines, 0.08), span(m, smear, 0.35, 0.68, 0.07, 0.19), True), m.b.inputs["Roughness"])
    return m.bump(lines, 0.03, 0.003)


@cached
def damask(color="#cbc5b8"):
    """A cotton napkin, washed a hundred times."""
    m = Photo("Napkin" + color, "rough_linen", color, 0.9, 0.7, 0.40, 1.1, tones=0.04, sat=0.3)
    m.b.inputs["Subsurface Weight"].default_value = 0.10
    m.b.inputs["Subsurface Radius"].default_value = (0.05, 0.045, 0.04)
    return m


@cached
def printed(name, rough=0.75):
    m = Mat("Counter" + name, "#ffffff", "Matte", rough)
    m.paint(_picture(m, name))
    m.b.inputs["Specular IOR Level"].default_value = 0.3
    return m.bump(m.noise((1, 1, 1), 60, 4, 0.6), 0.08, 0.004)


@cached
def clear(color="#eef3ee"):
    """Pressed glass: one sees through it, except along its edges."""
    m = Mat("ShakerGlass", color, "Gloss", 0.06)
    w = m.node("ShaderNodeLayerWeight")
    w.inputs[0].default_value = 0.35
    m.link(span(m, w.outputs["Facing"], 0.2, 1.0, 0.16, 0.85), m.b.inputs["Alpha"])
    return m


@cached
def clean_steel(along, color="#b5b0a5"):
    """Steel on a wall, where nobody puts anything down: only the marks of the brush, and no stains."""
    m = Mat("Clean" + along + color, color, "Metal", 0.30)
    hair = m.noise({"X": (0.15, 30, 30), "Z": (30, 30, 0.15)}[along], 1.0, 4, 0.7)
    m.paint(m.ramp(hair, [(0.3, shade(color, -0.12)), (0.7, shade(color, 0.08))]))
    m.b.inputs["Metallic"].default_value = 0.85
    return m.bump(hair, 0.06, 0.004)


@cached
def lit_by(color, strength):
    m = Mat("Lit%s%.2f" % (color, strength), "#000000")
    m.b.inputs["Emission Color"].default_value, m.b.inputs["Emission Strength"].default_value = (*srgb(color), 1), strength
    return m


# ---- shapes ------------------------------------------------------------------------------------------------------------

def oval(rings, mat, n=128, cap=True, name="Oval"):
    """A skin over ovals, one after the other: (half its width, half its depth, height)."""
    return rooms.loft([[(math.cos(t) * a, math.sin(t) * b, z) for t in np.linspace(0, TAU, n, endpoint=False)] for a, b, z in rings], mat, False, cap, name=name)


def solid(o, thick, bevel=0.012, segments=2):
    """Gives a sheet its thickness, and takes the sharpness off its edges."""
    s = o.modifiers.new("Solid", "SOLIDIFY")
    s.thickness, s.offset = thick, 0.0
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = bevel, segments, "ANGLE", math.radians(50)
    return o


def cutlery(half, height, tines, root, gap, ends, mat, dish=None, thick=0.045, name="Cutlery"):
    """A fork or a spork, lying along X from 0 on, its handle at 0.

    half: (x, half its width) along the handle. height: (x, z) of its middle line. tines: how many. root: where the gaps
    between them begin. ends: where each of them ends. dish: (x, how deep it is hollowed).
    """
    w, h = curve([(x, y) for x, y in half], 10), curve([(x, y) for x, y in height], 10)
    d = curve(dish, 10) if dish else None
    long = max(ends)
    wide = lambda x: np.interp(x, w[:, 0], w[:, 1]) * math.sqrt(max(0.0, 1 - max(0.0, 1 - x / 0.16) ** 2) + 1e-5)
    s = np.unique(np.concatenate([0.16 * (1 - np.cos(np.linspace(0, math.pi / 2, 10))), np.linspace(0.16, root, 90), np.linspace(root, root + gap * 1.5, 10), np.linspace(root, long, 56)]))
    out, across = [], 11
    v, f = [], []
    for i in range(tines):
        first = len(v)
        for x in s:
            b = wide(x)
            a0, a1 = -b + 2 * b * i / tines, -b + 2 * b * (i + 1) / tines
            p = x
            if x > root:
                g = gap / 2 * math.sqrt(min(1.0, (x - root) / (gap * 0.9)))
                a0, a1 = a0 + g * (i > 0), a1 - g * (i < tines - 1)
                p = root + (x - root) * (ends[i] - root) / (long - root)
                tip = (x - root) / (long - root)
                c, q = (a0 + a1) / 2, (a1 - a0) / 2 * (1 - 0.42 * tip) * math.sqrt(max(1 - max(0.0, (tip - 0.72) / 0.28) ** 2.0, 0.004))
                a0, a1 = c - q, c + q
            z = np.interp(p, h[:, 0], h[:, 1])
            for t in np.linspace(0, 1, across):
                y = a0 + (a1 - a0) * t
                deep = np.interp(p, d[:, 0], d[:, 1]) * (1 - (y / max(b, 1e-3)) ** 2) if d is not None else 0.0
                v.append((p, y, z - deep))
        f += [(first + j * across + t, first + j * across + t + 1, first + (j + 1) * across + t + 1, first + (j + 1) * across + t) for j in range(len(s) - 1) for t in range(across - 1)]
    o = mesh(name, v, f, mat)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return solid(o, thick, thick * 0.34, 3)


# ---- the counter -------------------------------------------------------------------------------------------------------

def _counter_line(back):
    """The edge of the sheet from the back to the front, down around the roll, and the cupboard below it: (depth, height)."""
    roll = [(EDGE + ROLL - math.sin(a) * ROLL, TOP - ROLL + math.cos(a) * ROLL) for a in np.linspace(0, math.pi / 2, 13)]
    return [(back, TOP - 0.3), (back, TOP), (4.0, TOP), (EDGE + ROLL + 0.02, TOP)] + roll + [(EDGE, 1.12), (EDGE + 0.04, 1.02), (EDGE + 0.14, 0.98), (EDGE + 0.42, 0.98)]


def counter_sheet(x0, x1, back, mat=None):
    p = _counter_line(back)
    n = len(p)
    v = [(x, y, z) for x in (x0, x1) for y, z in p]
    return mesh("Counter", v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], mat)


def counter(back):
    """The steel from LEFT to RIGHT, its rolled edge and the cupboards below. Everything lies where it is in the level."""
    top = counter_sheet(LEFT, RIGHT, back, counter_steel())
    for q in top.data.polygons:
        q.use_smooth = abs(q.normal.z) < 0.9999 and q.normal.y < 0.01
    out, front = [top], EDGE + 0.42
    out.append(soft_box(LEFT, LEFT + 0.03, EDGE + ROLL, back, 0.98, TOP - 0.004, brushed(cafe.STEEL, "Y", 0.34), 0.004, 1, "End"))
    wide = cm(45)
    for i in range(math.ceil((RIGHT - LEFT) / wide)):
        a, b = LEFT + i * wide, min(LEFT + (i + 1) * wide, RIGHT)
        out.append(soft_box(a + 0.03, b - 0.03, front, front + 0.3, -4.0, 0.92, brushed(cafe.STEEL, "X", 0.33), 0.03, 2, "Door"))
    return out + [kit.box(LEFT + 0.02, RIGHT, front + 0.2, back, -4.0, 0.99, dark("#2a2520"), 0, name="Inside")]


def paper_mat():
    """55 x 35 cm of paper would not fit between the trays, so this is the smaller kind, 51 x 26 cm. It was folded twice, and it lies almost flat."""
    x0, x1, y0, y1 = MAT
    w, d = x1 - x0, y1 - y0
    xs, ys = np.meshgrid(np.unique(np.concatenate([np.linspace(-w / 2, w / 2, 205), np.linspace(-0.16, 0.16, 17)])), np.unique(np.concatenate([np.linspace(-d / 2, d / 2, 96), np.linspace(-0.16, 0.16, 17)])))
    soft = np.array([[noise.noise((a * 0.8, b * 0.8, 2.0)) + 0.5 * noise.noise((a * 2.1, b * 2.1, 5.0)) for a, b in zip(p, q)] for p, q in zip(xs, ys)])
    z = 0.010 + 0.008 * np.clip(soft + 0.3, 0, 1)
    z += 0.030 * np.exp(-np.abs(xs) / 0.05) + 0.022 * np.exp(-(xs / 0.9) ** 2) - 0.022 * np.exp(-np.abs(ys) / 0.045) + 0.030 * np.exp(-(ys / 0.6) ** 2)
    for q in (-w / 4, w / 4):
        z += 0.016 * np.exp(-np.abs(xs - q) / 0.05) + 0.014 * np.exp(-((xs - q) / 0.5) ** 2)
    edge = np.minimum(w / 2 - np.abs(xs), d / 2 - np.abs(ys))
    z += 0.035 * np.exp(-edge / 0.10) * np.clip(soft * 1.6 + 0.35, 0, 1)  # Here and there its rim has come up a little,
    z += 0.045 * np.clip(1 - ((w / 2 - np.abs(xs)) + (d / 2 - np.abs(ys))) / 0.55, 0, 1) ** 1.6  # and its corners most of all.
    sheet = art.field(xs, ys, z, mat_paper(), "Mat")
    for q in sheet.data.polygons:
        q.use_smooth = True
    out = at([sheet], (x0 + x1) / 2, (y0 + y1) / 2, TOP)
    wide, long = real_size("masking tape")
    for i, (sx, sy, turn) in enumerate(((-1, -1, -43), (1, -1, 47), (1, 1, -48), (-1, 1, 44))):
        out += at([tape(long * (0.92, 1.0, 0.95, 1.05)[i], wide, i)], (x0 + x1) / 2 + sx * (w / 2 - 0.13), (y0 + y1) / 2 + sy * (d / 2 - 0.13), TOP, turn=turn)
    return out


def tape(long, wide, seed):
    """Torn off by hand, so both ends are ragged. Lies along X, its middle over the corner of the paper."""
    rng = np.random.default_rng(seed)
    n, m = 60, 14
    ends = [np.cumsum(rng.normal(0, 0.022, m + 1)) for _ in (0, 1)]
    xs, ys, z = np.zeros((m + 1, n + 1)), np.zeros((m + 1, n + 1)), np.zeros((m + 1, n + 1))
    for j in range(m + 1):
        xs[j] = np.linspace(-long / 2 + ends[0][j], long / 2 + ends[1][j], n + 1)
        ys[j] = (j / m - 0.5) * wide
    for j in range(m + 1):
        for i in range(n + 1):
            z[j, i] = 0.016 + 0.085 * math.exp(-((ys[j, i] / 0.30) ** 2 + (xs[j, i] / 0.45) ** 2) ** 2) + 0.012 * noise.noise((xs[j, i] * 5, ys[j, i] * 1.5, seed * 3.0)) + 0.035 * max(0, abs(xs[j, i]) / (long / 2) - 0.86) * (seed % 2)
    o = art.field(xs, ys, z, crepe(), "Tape")
    for q in o.data.polygons:
        q.use_smooth = True
    return o


def seed_(x, y, z, turn, rng):
    """A sesame seed, 3 mm long and pointed at one end."""
    long, wide = real_size("sesame seed")
    rings = [[(math.cos(t) * wide / 2 * q, -long / 2 + long * s, math.sin(t) * wide * 0.28 * q + wide * 0.26) for t in np.linspace(0, TAU, 10, endpoint=False)] for s, q in ((0.0, 0.25), (0.08, 0.62), (0.25, 0.93), (0.45, 1.0), (0.65, 0.84), (0.85, 0.46), (1.0, 0.08))]
    return at([rooms.loft(rings, sesame(), True, True, name="Sesame")], x, y, z, turn, rng.uniform(-8, 8))


@cached
def sesame():
    return Mat("Sesame", "#e9d3a0", "Satin", 0.45).mottle(0.10, 30)


@cached
def bread():
    return Mat("BreadCrumb", "#c8955a", "Matte", 0.9).mottle(0.25, 18)


def crumbs():
    """What fell off somebody's bun. They lie flat on the mat and the steel, and are on the photograph of the counter."""
    rng, out, places = random.Random(7), [], []
    for cx, cy, n, wide in ((158.1, 1.55, 15, 0.42), (162.9, 4.55, 9, 0.35), (153.1, 0.9, 10, 0.5), (167.6, 1.5, 8, 0.45), (157.6, 5.95, 6, 0.3), (147.3, 3.4, 9, 0.5), (174.4, 2.6, 8, 0.5), (161.6, -0.55, 6, 0.4)):
        on = TOP + (0.03 if MAT[0] < cx < MAT[1] and MAT[2] < cy < MAT[3] else 0.006)
        places += [((cx + rng.gauss(0, wide), cy + rng.gauss(0, wide * 0.6), on + 0.010), rng.choice((0.014, 0.02, 0.026, 0.045, 0.06))) for _ in range(n)]
    out.append(bits(places[::2], bread(), "Crumbs", 2))
    out.append(bits(places[1::2], Mat("BreadCrust", "#96602f", "Matte", 0.85).mottle(0.25, 18), "Crumbs", 3))
    for x, y, n, wide in ((158.6, 1.95, 5, 0.5), (154.1, 0.55, 3, 0.4), (161.9, 0.0, 3, 0.35), (164.3, 5.0, 2, 0.3), (168.8, 1.0, 3, 0.4)):
        for _ in range(n):
            p, q = x + rng.gauss(0, wide), y + rng.gauss(0, wide * 0.5)
            out += seed_(p, q, TOP + (0.022 if MAT[0] < p < MAT[1] and MAT[2] < q < MAT[3] else 0.0), rng.uniform(0, 360), rng)
    return out


# ---- trays -------------------------------------------------------------------------------------------------------------

def tray(name, w=size("cafeteria tray")[0], d=size("cafeteria tray")[1], r=0.72):
    """A cafeteria tray as it stands on a table, its middle at the origin. The low kind: its rim is 1 cm higher than the food."""
    line = [(0.42, 0.0), (0.37, 0.004), (0.33, 0.02), (0.17, LIP - 0.062), (0.13, LIP - 0.052), (0.055, LIP - 0.056), (0.035, LIP - 0.088), (0.012, LIP - 0.092), (0.0, LIP - 0.072), (0.0, LIP - 0.030), (0.012, LIP - 0.010), (0.035, LIP),
            (0.115, LIP), (0.145, LIP - 0.008), (0.168, LIP - 0.030), (0.275, FLOOR + 0.030), (0.305, FLOOR + 0.008), (0.345, FLOOR), (0.60, FLOOR)]
    return [art.loft(w, d, r, line, tray_top(name), n=10, name="Tray")]


ORDERS = {0: "blue mint cream pink peach pink mint cream mint".split(), 1: "blue peach mint cream pink peach blue pink mint".split(), 2: "mint blue mint pink cream peach".split(), 3: "pink mint cream peach blue".split()}


def stack(kind=0, high=1.3, seed=1, w=5.58, d=7.9, rough=1.0):
    """Trays in each other. high: how high the inside of the top one is. The front is at Y = 0, and X = 0 is the middle."""
    names, rng, out = ORDERS[kind], random.Random(seed), []
    step = (high - FLOOR) / (len(names) - 1)
    out.append(bits([((rng.uniform(-2.1, 2.1), rng.uniform(0.7, 6.0), high + 0.010), rng.choice((0.012, 0.018, 0.03, 0.045))) for _ in range(13)], bread(), "Crumbs", seed))
    for _ in range(3):
        out += seed_(rng.uniform(-2.0, 2.0), rng.uniform(0.8, 3.5), high, rng.uniform(0, 360), rng)
    for i, name in enumerate(names):
        last = i == len(names) - 1
        out += at(tray(name, w, d), rng.uniform(-0.035, 0.035) * rough, d / 2 + 0.035 + rng.uniform(-0.03, 0.035) * rough, i * step, turn=(0.0 if last else rng.uniform(-0.35, 0.35)) * rough)
    return out


# ---- the prize ---------------------------------------------------------------------------------------------------------

def stand():
    """An oval silver plate with a folded napkin on it, which has a soft roll for the spork to lean against. The middle of the plate is the origin."""
    w, d, _ = (*real_size("serving plate"), 0)
    a, b = w / 2, d / 2
    n = 480
    rim = lambda t: 1 + 0.006 * math.cos(64 * t)  # A rope around its edge.
    rings = [(0.45, 0.80, 0.0), (0.42, 0.66, 0.0), (0.36, 0.30, 0.035), (0.05, 0.05, 0.11), (0.012, 0.012, 0.145), (0.0, 0.0, 0.165), (0.010, 0.008, 0.185), (0.035, 0.028, 0.19), (0.06, 0.05, 0.172), (0.22, 0.13, 0.115), (0.28, 0.16, 0.085), (0.34, 0.20, 0.07), (1.2, 0.6, 0.065), (a - 0.05, b - 0.03, 0.065)]
    skin = [[(math.cos(t) * (a - i) * (rim(t) if 3 < q < 9 else 1), math.sin(t) * (b - j) * (rim(t) if 3 < q < 9 else 1), z + (0.008 * math.cos(64 * t) if 3 < q < 9 else 0)) for t in np.linspace(0, TAU, n, endpoint=False)] for q, (i, j, z) in enumerate(rings)]
    return [rooms.loft(skin, silver(rough=0.13), True, True, name="Plate")] + napkin()


RIDGE = (0.40, 0.17, 0.34)  # The roll in the napkin: where its crest is, how wide and how high.


def napkin(w=4.1, d=1.86):
    """Folded three times, so its front shows the layers, and crumpled a little on its way out of the cupboard."""
    cloth, out = damask(), []

    def crease(p, q, k):  # Sharp folds between soft fields.
        return -abs(noise.noise((p * 0.9 + k, q * 1.5, k * 3.1))) - 0.45 * abs(noise.noise((p * 2.3 - q * 0.8, q * 2.9 + k, k)))

    def layer(w, d, base, high, k, roll):
        nu, nv = 240, 130
        u, v = np.meshgrid(-np.cos(np.linspace(0, math.pi, nu)), -np.cos(np.linspace(0, math.pi, nv)))
        x, y = w / 2 * u * np.sqrt(1 - 0.10 * v ** 10), d / 2 * v * np.sqrt(1 - 0.16 * u ** 16)
        x = x + 0.035 * np.sin(y * 3.1 + k) * u ** 2
        y = y + 0.045 * np.sin(x * 1.7 + k * 2) * v ** 2 + 0.02 * np.sin(x * 4.3 + k) * v ** 2
        edge = np.clip((1 - np.abs(u) ** 50) * (1 - np.abs(v) ** 24), 0, 1) ** 0.5
        wave = np.array([[crease(a, b, k) for a, b in zip(r, s)] for r, s in zip(x, y)])
        flat = np.exp(-np.clip(np.abs(y + 0.04) - 0.16, 0, 9) ** 2 / 0.012) * (np.abs(x) < 1.7) * roll  # Under the spork it is pressed down.
        z = base + edge * (high + 0.16 * (wave + 0.16) * (1 - 0.9 * flat))
        if roll:
            pleats = 1 + 0.16 * np.sin(x * 7 + 2.5 * np.sin(x * 1.9)) * np.exp(-((y - RIDGE[0] + 0.12) / 0.16) ** 2)
            z += edge * RIDGE[2] * np.exp(-((y - RIDGE[0] - 0.05 * np.sin(x * 1.3)) / RIDGE[1]) ** 2) * (1 - 0.45 * np.abs(u) ** 3) * pleats
        else:
            z = np.minimum(z, base + high)
        o = art.field(x, y, z, cloth, "Napkin")
        for q in o.data.polygons:
            q.use_smooth = True
        return o, x, y, z
    for i, (base, high, grow) in enumerate(((0.07, 0.075, 0.16), (0.14, 0.075, 0.07))):
        out += at([layer(w + grow, d + grow * 0.5, base, high, 4.0 + i, 0)[0]], (0.03, -0.03)[i], 0, 0, turn=(0.5, -0.6)[i])
    o, x, y, z = layer(w, d, 0.21, 0.135, 1.7, 1)
    hem = []
    for t in np.linspace(0, TAU, 330, endpoint=False):
        p, q = [f(t) * k for f, k in ((lambda t: math.copysign(abs(math.cos(t)) ** 0.16, math.cos(t)), w / 2 * 0.945), (lambda t: math.copysign(abs(math.sin(t)) ** 0.16, math.sin(t)), d / 2 * 0.86))]
        hem.append((p, q, z.ravel()[np.argmin((x - p) ** 2 + (y - q) ** 2)] + 0.003))
    return out + [o, tubes([hem[i:i + 2] for i in range(0, 330, 3)], 0.006, cloth, 5, name="Hem")]


def mirrored(x=0.0, y=0.0, z=0.0):
    """A bright school kitchen around a shining thing that is photographed alone. Only mirrors see it, and it is no part of the thing.

    Names that begin with WindowShade are left alone by shoot.py, so the camera does not get to see it either.
    """
    def quad(a, b, c, d, color, strength):
        o = mesh("WindowShadeMirror", [Vector(p) + Vector((x, y, z)) for p in (a, b, c, d)], [(0, 1, 2, 3)], lit_by(color, strength) if strength else color, smooth=False)
        o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = False
    front, side, up, down = -42.0, 40.0, 30.0, -14.0
    sheet = lambda q, x0, x1, z0, z1, *c: quad((x0, q, z0), (x1, q, z0), (x1, q, z1), (x0, q, z1), *c)
    wall = lambda q, y0, y1, z0, z1, *c: quad((q, y0, z0), (q, y1, z0), (q, y1, z1), (q, y0, z1), *c)
    sheet(front, -60, 60, down, up, "#c9ad80", 0.34)  # The dining hall behind the player,
    for i in range(-3, 4):  # its high windows,
        for j in (0, 1):
            sheet(front + 0.3, i * 15 - 5.5, i * 15 - 0.3, 4 + j * 11, 14 + j * 11, "#fff3dc", 3.4)
            sheet(front + 0.3, i * 15 + 0.3, i * 15 + 5.5, 4 + j * 11, 14 + j * 11, "#fff3dc", 3.4)
    sheet(front + 0.5, -60, 60, down, -1.5, "#553820", 0.20)  # and its tables.
    wall(-side, -44, 30, down, up, "#c8b490", 0.36)
    for i in range(3):
        wall(-side + 0.3, -34 + i * 19, -20 + i * 19, 3, 24, "#ffe9c4", 4.6)
    wall(side, -44, 30, down, up, "#a8957a", 0.26)
    wall(side - 0.3, -30, -12, down, 20, "#6f6a62", 0.5)
    sheet(26.0, -60, 60, down, up, "#d8c49c", 0.50)
    quad((-60, front, up), (60, front, up), (60, 30, up), (-60, 30, up), "#e6d6b8", 0.55)
    for i in (-1, 0, 1):
        quad((i * 24 - 3, front + 6, up - 0.3), (i * 24 + 3, front + 6, up - 0.3), (i * 24 + 3, 20, up - 0.3), (i * 24 - 3, 20, up - 0.3), "#fffaf0", 3.2)
    low = -0.004
    quad((-40, -9, low), (40, -9, low), (40, 4, low), (-40, 4, low), "#857d70", 0.40)
    x0, x1, y0, y1 = MAT[0] - MIDDLE, MAT[1] - MIDDLE, MAT[2] - 7.7, MAT[3] - 7.7
    for i in range(round((x1 - x0) / 0.5)):
        for j in range(round((y1 - y0) / 0.5)):
            a, b = x0 + i * 0.5, y0 + j * 0.5
            quad((a, b, low + 0.002), (a + 0.5, b, low + 0.002), (a + 0.5, b + 0.5, low + 0.002), (a, b + 0.5, low + 0.002), *(("#b8302c", 0.62) if (i + j) % 2 else ("#f1e6d4", 0.80)))


def lid():
    """The dome: 28 cm wide and 19 cm high. It is an oval one, for a fish or a roast, because a round one of this width would stand in the heroes' way. Its rim is on Z = 0."""
    w, d, h = real_size("dome")
    a, b, metal = w / 2, d / 2, silver("#dedad2", 0.085, "dome")
    line = [(0.16, 0.012), (0.03, 0.0), (0.008, 0.012), (0.0, 0.032), (0.008, 0.056), (0.03, 0.068), (0.10, 0.072), (0.135, 0.085), (0.15, 0.115), (0.152, 0.33), (0.140, 0.345), (0.128, 0.365), (0.128, 0.385), (0.140, 0.405), (0.155, 0.418)]
    rings = [(a - i, b - i, z) for i, z in line]
    a0, b0, z0, high = a - 0.158, b - 0.158, 0.425, h - 0.70
    for t in np.linspace(0.0, math.pi / 2, 56):
        k = max(math.cos(t), 0.0) ** 0.86
        rings.append((max(a0 * k, 0.004), max(b0 * k, 0.003), z0 + (high - z0) * math.sin(t) ** 1.04))
    out = [oval(rings, metal, 200, name="Dome")]
    knob = [(0.34, -0.055), (0.345, -0.02), (0.33, 0.005), (0.27, 0.02), (0.20, 0.045), (0.125, 0.09), (0.098, 0.15), (0.095, 0.20), (0.115, 0.235), (0.17, 0.262), (0.178, 0.285), (0.165, 0.305), (0.18, 0.325), (0.245, 0.385), (0.275, 0.455), (0.268, 0.53), (0.225, 0.60), (0.155, 0.655), (0.08, 0.69), (0.03, 0.70), (0.0, 0.70)]
    return out + [lathe([(r, high + z) for r, z in knob], silver("#dedad2", 0.085, "dome"), sides=72, name="Knob")]


def spork():
    """The golden spork, 16 cm long and 3.6 cm wide. It lies along X with its bowl to the right, and is tipped up so that the player looks right into it. Z = 0 is the napkin."""
    long, wide = size("spork")
    h = wide / 2
    half = [(0.0, 0.19), (0.30, 0.205), (0.85, 0.150), (1.40, 0.088), (1.72, 0.085), (1.90, 0.140), (2.05, 0.245), (2.22, 0.325), (2.42, h), (2.70, h * 0.96), (2.95, h * 0.87), (long, h * 0.76)]
    height = [(0.0, 0.015), (0.5, 0.035), (1.2, 0.050), (1.8, 0.030), (2.2, 0.0), (2.7, -0.005), (long, 0.055)]
    dish = [(0.0, -0.016), (1.4, -0.022), (1.72, 0.0), (1.95, 0.06), (2.30, 0.175), (2.60, 0.145), (2.85, 0.06), (long, 0.0)]
    metal = gold()
    out = [cutlery(half, height, 3, 2.74, 0.055, (long - 0.06, long, long - 0.06), metal, dish, 0.060, "Spork")]
    # The engraving: a star in a sunken field, and a fine line around the handle.
    deep, x, z = Mat("Engraved", "#6e3c0a", "Metal", 0.45), 0.37, 0.030 + 0.016 + 0.030
    out.append(mesh("Star", [(x + p * 0.9, q * 0.9, z + 0.004) for p, q in rooms.star_outline(0.135, 0.46, 90, False)], [tuple(range(10))], deep, smooth=False))
    ring = [(x + math.cos(t) * 0.172, math.sin(t) * 0.160, z + 0.001 + 0.012 * max(0.0, math.cos(t))) for t in np.linspace(0, TAU, 60, endpoint=False)]
    out.append(tubes([ring], 0.006, deep, 6, True, "Ring"))
    for s in (-1, 1):
        line = curve([(0.66, s * 0.120, 0.082), (1.0, s * 0.088, 0.092), (1.38, s * 0.048, 0.090), (1.62, s * 0.014, 0.080)], 8)
        out.append(tubes([[tuple(p) for p in line]], 0.0055, deep, 6, name="Line"))
    at(out, -long / 2, 0, 0)
    at(out, 0, 0, 0, tilt=FACING)
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for o in out for v in o.data.vertices)
    return at(out, 0, 0, 0.02 - low)


# ---- what else stands behind the path ----------------------------------------------------------------------------------

def shaker(kind="salt"):
    """The glass kind with a steel cap, 4.3 cm wide and 9.5 cm high."""
    w, h = size("salt shaker")
    r, cap = w / 2, h - 0.52
    sides = 10
    def ring(k, z, flute=0.0):
        return [(math.cos(t) * r * k * (1 - flute * abs(math.cos(t * sides / 2)) ** 3), math.sin(t) * r * k * (1 - flute * abs(math.cos(t * sides / 2)) ** 3), z) for t in np.linspace(0, TAU, 120, endpoint=False)]
    body = [ring(0.80, 0.0), ring(0.93, 0.01), ring(1.0, 0.06), ring(0.995, 0.10, 0.03), ring(0.95, 0.28, 0.09), ring(0.86, cap - 0.24, 0.09), ring(0.83, cap - 0.08, 0.03), ring(0.78, cap, 0.0)]
    fill = {"salt": ("#f6f3ea", 0.62), "pepper": ("#5b4c3c", 0.50)}[kind]
    grains = Mat("Fill" + kind, fill[0], "Matte", 0.9).mottle(0.05 if kind == "salt" else 0.45, 26)
    grains.bump(grains.noise((1, 1, 1), 40, 3), 0.5, 0.01)
    full = [(0.0, 0.10), (r * 0.80, 0.10), (r * 0.885, 0.16), (r * 0.80, cap * fill[1]), (r * 0.5, cap * fill[1] + 0.05), (0.0, cap * fill[1] + 0.02)]
    metal = brushed("#c8c4ba", "X", 0.26)
    top = [(r * 0.88, cap - 0.05), (r * 0.94, cap - 0.045), (r * 0.95, cap + 0.02), (r * 0.91, cap + 0.035), (r * 0.91, cap + 0.16), (r * 0.94, cap + 0.18), (r * 0.94, cap + 0.21), (r * 0.90, cap + 0.235)]
    top += [(r * 0.90 * math.cos(t), cap + 0.235 + 0.285 * math.sin(t)) for t in np.linspace(0.1, math.pi / 2, 12)]
    out = [rooms.loft(body, clear(), True, False, name="Shaker"), lathe(full, grains, sides=48, name="Fill"), lathe(top, metal, sides=72, name="Cap")]
    for n, k in ((1, 0.0), (6, 0.34), (10, 0.60)):
        for i in range(n):
            t = i / n * TAU + n
            q = math.acos(min(1, k / 0.90))
            out += at([kit.cylinder(0.019, -0.01, 0.006, dark(), sides=10, bevel=0)], math.cos(t) * r * k, math.sin(t) * r * k, cap + 0.235 + 0.285 * math.sin(q))
    return out


def salt():
    rng = random.Random(3)
    spilt = [((0.12 + max(-0.5, min(0.7, rng.gauss(0, 0.28))), -0.60 + max(-0.2, min(0.2, rng.gauss(0, 0.12))), 0.008), rng.choice((0.008, 0.011))) for _ in range(46)]
    return shaker("salt") + [bits(spilt, Mat("Grain", "#f4f0e6", "Satin", 0.5), "Salt", 1)]


def bell():
    """The one that one hits to call a waiter, 8 cm across."""
    w, h = real_size("service bell")
    r = w / 2
    metal, out = silver("#d6d1c6", 0.10, "dome"), []
    out.append(lathe([(r * 0.96, 0.0), (r, 0.02), (r, 0.10), (r * 0.95, 0.15), (r * 0.80, 0.17), (r * 0.5, 0.17)], real.painted("#2b2826", 0.3), sides=72, name="Foot"))
    line = [(r * 0.90, 0.215), (r * 0.935, 0.205), (r * 0.945, 0.225), (r * 0.915, 0.255)] + [(r * 0.90 * math.cos(t) ** 0.85, 0.26 + 0.60 * math.sin(t)) for t in np.linspace(0.04, math.pi / 2 - 0.12, 26)]
    out.append(lathe(line, metal, sides=96, name="Bell"))
    top = 0.26 + 0.60
    return out + [lathe([(0.15, top - 0.02), (0.15, top + 0.02), (0.07, top + 0.045), (0.065, top + 0.15), (0.14, top + 0.17), (0.17, top + 0.215), (0.16, h - 0.05), (0.10, h), (0.0, h + 0.005)], metal, sides=40, name="Button")]


def slip(number, seed):
    """One order slip with the hole of the spike in its middle. It hangs down a little on both sides."""
    w, d = real_size("order slip")
    rng = random.Random(seed)
    fall, twist = rng.uniform(0.25, 0.5), rng.uniform(-0.12, 0.12)
    o = _card(w, d, printed("counter_slips"), 12, 26, lambda a, b: -fall * (abs(b - 0.52) * 2) ** 1.8 * 0.7 + twist * (a - 0.5) * (b - 0.5) * 4 + 0.05 * math.sin(a * 5 + seed), "Slip")
    for l in o.data.uv_layers[0].data:
        l.uv = ((number + 0.005 + l.uv[0] * 0.99) / 4, l.uv[1])
    return at([o], 0, -d * 0.02, 0)


def spike():
    """A heavy steel foot with a needle, on which the kitchen keeps the orders it has cooked."""
    w, h = real_size("order spike")
    out = [lathe([(w / 2 * 0.97, 0), (w / 2, 0.03), (w / 2, 0.09), (w / 2 * 0.94, 0.13), (w / 2 * 0.3, 0.17), (0.07, 0.20), (0.0, 0.20)], real.painted("#33302d", 0.35), sides=64, name="Foot"),
           lathe([(0.028, 0.15), (0.028, h - 0.22), (0.0, h)], steel("#cfccc4", 0.2), sides=14, name="Needle")]
    for i, (number, z, turn, tilt) in enumerate(((2, 1.00, 16, 20), (1, 1.18, -10, 24), (3, 1.36, 8, 27), (0, 1.56, -4, 32))):
        out += at(slip(number, i + 1), 0, 0, z, turn, tilt)
    return out


def dispenser():
    """Chrome, for paper napkins, 11 cm wide and 13.5 cm high. One napkin is half out of it."""
    w, d, h = real_size("napkin dispenser")
    metal, out = silver("#cfcbc1", 0.14), []
    def side(k, y):
        r = 0.34
        line = [(w / 2 - k, 0.10), (w / 2 - k, h - r)] + [(w / 2 - r + math.cos(t) * (r - k), h - r + math.sin(t) * (r - k)) for t in np.linspace(0, math.pi / 2, 9)]
        return [(x, y, z) for x, z in line] + [(-x, y, z) for x, z in line[::-1]]
    out.append(rooms.loft([side(0.05, -d / 2 + 0.02), side(0.0, -d / 2 + 0.06), side(0.0, d / 2 - 0.06), side(0.05, d / 2)], metal, True, True, name="Case"))
    out.append(soft_box(-w / 2 - 0.05, w / 2 + 0.05, -d / 2 - 0.06, d / 2 + 0.04, 0.0, 0.11, real.painted("#2b2826", 0.35), 0.03, 2, "Foot"))
    out += at([art.sheet(art.rounded(w - 0.42, 1.10, 0.16), [art.rounded(w - 0.78, 0.62, 0.20)], 0.0, metal, 0.05, "Mouth")], 0, -d / 2 - 0.01, 1.22, tilt=90)
    out += at([art.sheet(art.rounded(w - 0.72, 0.70, 0.20), [], 0.0, dark("#3a342d"), 0.0, "Dark")], 0, -d / 2 + 0.012, 1.22, tilt=90)
    paper = damask("#e6e1d6")
    for i in range(7):
        out.append(soft_box(-w / 2 + 0.44, w / 2 - 0.44, -d / 2 - 0.02 + i * 0.01, d / 2 - 0.2, 0.98 + i * 0.052, 1.025 + i * 0.052, paper, 0.014, 2, "Napkins"))
    xs, ts = np.meshgrid(np.linspace(-0.62, 0.62, 30), np.linspace(0, 1, 26))
    ys = -d / 2 - 0.02 - 0.62 * np.sin(ts * 1.5) + 0.03 * np.sin(xs * 9)
    zs = 1.32 - 0.80 * ts ** 1.7 + 0.05 * np.sin(xs * 6 + ts * 3) * ts
    loose = art.field(xs * (1 - 0.06 * ts), ys, zs, paper, "Napkin")
    for q in loose.data.polygons:
        q.use_smooth = True
    out.append(solid(loose, 0.016, 0))
    lw, lh = cm(7), cm(3.5)
    return out + at([_card(lw, lh, printed("counter_label", 0.35), name="Label")], 0, -d / 2 + 0.014, 2.19, tilt=90)


def low_shelf(w, d, h):
    """A shelf of folded steel sheet that stands on the counter, so that there is room for more below it. X = 0 is its middle, Y = 0 its front."""
    metal = brushed(cafe.STEEL, "X", 0.30)
    sheet_, edge = 0.05, 0.22
    line = [(0.10, h - edge), (0.0, h - edge), (0.0, h - 0.05), (0.015, h - 0.015), (0.05, h), (d - 0.05, h), (d, h - 0.05), (d, h - edge)]
    n = len(line)
    top = mesh("Shelf", [(x, y, z) for x in (-w / 2, w / 2) for y, z in line], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], metal, smooth=False)
    out = [solid(top, 0.03, 0.01)]
    for sx in (-1, 1):
        out.append(soft_box(sx * (w / 2 - 0.02) - sheet_ / 2, sx * (w / 2 - 0.02) + sheet_ / 2, 0.16, d - 0.1, 0.0, h - 0.03, brushed(cafe.STEEL, "Z", 0.32), 0.015, 2, "Side"))
        for y in (0.45, d - 0.5):
            out += at([lathe([(0.0, 0.03), (0.05, 0.022), (0.065, 0.0)], metal, sides=16, name="Rivet")], sx * (w / 2 - 0.35), y, h)
    return out


@cached
def quilted(color="#3f6f86"):
    """Cotton with stitches in diamonds, and burnt a little where the thumb holds hot pans."""
    m = Photo("Quilt" + color, "rough_linen", color, 1.3, 0.7, 0.3, 1.0, tones=0.10)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, _, z = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    seam = None
    for s in (1, -1):
        q = k("PINGPONG", k("ADD", k("MULTIPLY", x, 1.35), k("MULTIPLY", z, 1.0 * s)), 0.5)
        seam = q if seam is None else k("MINIMUM", seam, q)
    puff = k("POWER", k("MULTIPLY", seam, 2.0), 0.45)
    m.paint(_mix(m, span(m, seam, 0.05, 0.0, 0.0, 0.45), m.shade, shade(color, -0.45)))
    return m.bump(puff, 0.9, 0.12)


def mitt(color="#3f6f86"):
    """An oven mitt, 17 x 30 cm, lying on its back with the thumb to the left. Its opening is at Y = 0."""
    w, long = real_size("oven mitt")
    m, band = quilted(color), real.linen("#efe3cb", 1.1, bump=0.3)
    hand = rooms.smooth([(-1.28, 0.55), (-1.34, 1.7), (-1.30, 2.5), (-1.20, 3.6), (-1.05, 4.7), (-0.45, 5.65), (0.45, 5.85), (1.20, 5.20), (1.45, 4.0), (1.48, 2.5), (1.36, 1.3), (1.30, 0.55), (0.0, 0.50)], 9)
    thumb = rooms.smooth([(-0.95, 1.7), (-1.55, 2.25), (-2.0, 3.0), (-2.02, 3.85), (-1.65, 4.15), (-1.28, 3.75), (-0.95, 3.0)], 9)
    cuff = rooms.smooth([(-1.36, 0.08), (-1.38, 0.72), (0.0, 0.80), (1.40, 0.72), (1.38, 0.08), (0.0, 0.0)], 9)
    out = []
    for line, deep, mat in ((hand, 0.42, m), (thumb, 0.34, m), (cuff, 0.26, band)):
        out += [rooms.pillow(line, deep, mat, 0.0, 3.0), rooms.pillow(line, -0.10, mat, 0.0, 3.0)]
    at(out, 0, 0, 0.10, tilt=-90)
    at(out, 0, 0, 0)
    return at(out, 0, 0, 0, turn=0)


# ---- in front of the path ----------------------------------------------------------------------------------------------

def fork():
    """19 cm of pressed steel, as in every school. Lies along X, its middle at the origin."""
    long, wide = size("fork")
    h = wide / 2
    half = [(0.0, 0.17), (0.35, 0.18), (1.0, 0.14), (1.9, 0.075), (2.45, 0.072), (2.66, 0.14), (2.82, 0.225), (3.0, h), (3.3, h), (long, h * 0.92)]
    height = [(0.0, 0.03), (0.8, 0.045), (1.7, 0.11), (2.4, 0.15), (2.8, 0.095), (3.15, 0.05), (3.5, 0.075), (long, 0.155)]
    dish = [(0.0, -0.018), (1.5, -0.02), (2.5, -0.01), (2.8, 0.03), (3.1, 0.035), (long, 0.0)]
    metal = brushed("#d3cfc6", "X", 0.17)
    out = [cutlery(half, height, 4, 2.98, 0.062, (long - 0.02, long, long, long - 0.02), metal, dish, 0.05, "Fork")]
    return at(out, -long / 2, 0, 0.012)


@cached
def leaf_green():
    m = Mat("Parsley", "#3f7a24", "Satin", 0.42)
    m.paint(m.ramp(m.noise((1, 1, 1), 5, 5), [(0.30, "#264a16"), (0.52, "#39691f"), (0.75, "#588a34")]))
    m.b.inputs["Subsurface Weight"].default_value = 0.15
    m.b.inputs["Subsurface Radius"].default_value = (0.03, 0.06, 0.01)
    return m.bump(m.noise((1, 1, 1), 22, 4), 0.4, 0.012)


def parsley(seed=1):
    """A sprig with three leaves, each of them cut three times and toothed."""
    rng, green, out = random.Random(seed), leaf_green(), []
    wide = real_size("parsley leaf")[0]

    def leaf(x, y, turn, k):
        outline = []
        for t in np.linspace(-math.pi, math.pi, 90, endpoint=False):  # From the stalk around to the stalk again.
            lobe = max(math.exp(-((t - c) / s) ** 2) * q for c, s, q in ((0.0, 0.34, 1.0), (1.05, 0.30, 0.86), (-1.05, 0.30, 0.86), (1.95, 0.28, 0.55), (-1.95, 0.28, 0.55)))
            r = 0.20 + 0.34 * lobe + 0.085 * abs(math.sin(t * 11.5 + seed)) * (0.35 + lobe)
            outline.append((math.cos(t) * r, math.sin(t) * r))
        rings = []
        for s in (0.03, 0.2, 0.4, 0.6, 0.8, 0.92, 1.0):
            ring = []
            for (a, b), t in zip(outline, np.linspace(-math.pi, math.pi, 90, endpoint=False)):
                vein = 0.018 * math.cos(t * 6) * s
                ring.append((a * s, b * s, 0.05 + vein + 0.07 * s * s * noise.noise((a * 3 + seed, b * 3, k)) + 0.02 * s + 0.035 * s ** 3 * math.sin(t * 13 + seed)))
            rings.append(ring)
        o = solid(rooms.loft(rings, green, True, False, name="Leaf"), 0.010, 0)
        o.scale = (wide * k * 0.80,) * 3
        bpy.context.view_layer.update()
        return at([o], x, y, 0, turn)
    out += leaf(0.34, 0.0, rng.uniform(-10, 10), 1.0) + leaf(0.02, 0.22, 95 + rng.uniform(-15, 15), 0.72) + leaf(-0.02, -0.20, -98 + rng.uniform(-15, 15), 0.66)
    line = curve([(0.28, 0.0, 0.05), (0.0, 0.0, 0.045), (-0.35, 0.03, 0.035), (-0.75, -0.05, 0.03)], 7)
    return out + [pipe(line, np.linspace(0.016, 0.026, len(line)), Mat("ParsleyStalk", "#7fa04c", "Satin", 0.45), 8, name="Stalk")]


def garnish(seed, seeds=6, leaves=1):
    """Parsley and sesame that fell from the burger."""
    rng, out = random.Random(seed), []
    for i in range(leaves):
        out += at(parsley(seed + i), i * 1.35 - 0.3, -0.02 + 0.14 * i, 0, turn=rng.uniform(140, 215) if i == 0 else rng.uniform(-30, 30))
    for _ in range(seeds):
        out += seed_(rng.uniform(-1.5, 1.7), rng.uniform(-0.22, 0.30), 0.0, rng.uniform(0, 360), rng)
    return out


# ---- what flies --------------------------------------------------------------------------------------------------------

def meatball(r=0.5):
    """Round, juicy and a little bit mysterious, five centimetres across, its middle at the origin. The game lights it, so it only has colours and a normal map."""
    def lump(p):  # Minced meat: soft lumps with cracks between them.
        crack = lambda k, s: 1 - min(1.0, abs(noise.noise(p * k + Vector((s, 2 * s, 7)))) * 4.5)
        return 0.60 * noise.noise(p * 2.1 + Vector((3, 1, 7))) + 0.34 * noise.noise(p * 5.0 + Vector((9, 2, 0))) + 0.15 * noise.noise(p * 11) - 0.26 * crack(2.6, 3.0) ** 2 - 0.16 * crack(5.2, 8.0) ** 2

    def wet(p):
        return noise.noise(p * 1.45 + Vector((5.2, 0.4, 2.0))) + 0.28 * noise.noise(p * 4.2 + Vector((1, 8, 3))) + 0.08 * p.z
    grown = lambda p: r * (0.99 + max(-0.075, min(0.06, 0.095 * (lump(p) + 0.10)))) + 0.010 * min(1, max(0, (wet(p) - 0.27) / 0.08))

    def skin(name, finish, rough):
        """The same picture twice, once for the meat and once, with more shine, where sauce runs over it."""
        m = Mat(name, "#6e3d22", finish, rough)
        k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
        paint = m.ramp(m.noise((1, 1, 1), 4.6, 8, 0.74), [(0.32, "#7d4526"), (0.45, "#a86637"), (0.58, "#c5854f"), (0.74, "#dda873")])  # Lighter than real meat: in the light of the game it would be nearly black.
        paint = _mix(m, span(m, m.noise((1, 1, 1), 1.7, 4), 0.50, 0.68, 0.0, 0.55), paint, "#754023")  # Where it touched the pan.
        hollow = m.node("ShaderNodeVertexColor", layer_name="Lump")
        paint = _mix(m, span(m, _xyz(m, hollow.outputs[0])[0], 0.46, 0.10, 0.0, 0.62), paint, "#63341c")
        own = m.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")  # Herbs are torn, not punched.
        bend = m.node("ShaderNodeTexNoise")
        bend.inputs["Scale"].default_value = 14
        m.link(m.coords(), bend.inputs["Vector"])
        own.inputs[1].default_value = (0.10, 0.10, 0.10)
        m.link(bend.outputs["Color"], own.inputs[0]); m.link(m.coords(), own.inputs[2])
        for scale, few, near, color in ((7.5, 0.80, 0.24, "#6f9a35"), (10, 0.86, 0.25, "#8fb548"), (8.5, 0.88, 0.25, "#f0d3a2")):  # Parsley and onion.
            v, c, turn = m.node("ShaderNodeTexVoronoi"), m.node("ShaderNodeSeparateColor"), m.node("ShaderNodeMapping")
            v.inputs["Scale"].default_value, turn.inputs["Scale"].default_value, turn.inputs["Rotation"].default_value = scale, (1, 1.9, 1.1), (scale, 1, few * 9)
            m.link(own.outputs[0], turn.inputs["Vector"])
            m.link(turn.outputs[0], v.inputs["Vector"]); m.link(v.outputs["Color"], c.inputs[0])
            paint = _mix(m, k("MULTIPLY", k("GREATER_THAN", c.outputs[0], few), span(m, v.outputs["Distance"], near, near * 0.7, 0.0, 0.9)), paint, color)
        sauce = m.ramp(m.noise((1, 1, 1), 5, 5), [(0.32, "#b92c17"), (0.55, "#d8452a"), (0.75, "#ec6a3c")])
        cover = m.node("ShaderNodeVertexColor", layer_name="Wet")
        edge = k("ADD", _xyz(m, cover.outputs[0])[0], k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 11, 4), 0.5), 0.22))
        wets = span(m, edge, 0.46, 0.54)
        m.paint(_mix(m, wets, paint, sauce))
        rough_ = k("MULTIPLY", k("SUBTRACT", 1.0, wets), m.noise((1, 1, 1), 17, 5, 0.72))
        m.bump(rough_, 0.85, 0.040)
        return m.bump(k("MULTIPLY", k("SUBTRACT", 1.0, wets), m.noise((1, 1, 1), 44, 3, 0.6)), 0.45, 0.010)
    ball = rooms.ball((0, 0, 0), (r, r, r), skin("Meat", "Satin", 0.48), 120)
    ways = [v.co.normalized() for v in ball.data.vertices]
    for name, f in (("Lump", lambda p: 0.5 + 0.9 * lump(p)), ("Wet", lambda p: 0.5 + (wet(p) - 0.30) * 2.2)):
        a = ball.data.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.array([(*(min(1, max(0, f(p))),) * 3, 1) for p in ways], np.float32).ravel())
    for v, p in zip(ball.data.vertices, ways):
        v.co = p * grown(p)
    ball.data.materials.append(skin("Sauce", "Gloss", 0.2).m)
    for q in ball.data.polygons:
        q.material_index = int(sum(wet(ways[i]) for i in q.vertices) / len(q.vertices) > 0.30)
    return [ball]


# ---- the far wall ------------------------------------------------------------------------------------------------------

HATCH = (3.0, 15.2, 2.35, 13.0)  # The opening into the kitchen: left, right, bottom, top, from X 144 on.
SEEN = (1300, 830)  # The picture of the kitchen.


def kitchen():
    """Takes the photograph of the kitchen behind the hatch, out of focus, into counter_kitchen.jpg."""
    s = kit.reset(5)
    white = Mat("Tile", "#efe9dc", "Gloss", 0.2).mottle(0.03, 2)
    metal = brushed("#c5c0b5", "X", 0.28)
    t = 2.0
    for i in range(-16, 17):
        for j in range(0, 24):
            soft_box(i * t + 0.03, (i + 1) * t - 0.03, -0.1, 0.1, 16 + j * t + 0.03, 16 + (j + 1) * t - 0.03, white, 0.03, 2)
    kit.box(-40, 40, 0.0, 0.3, 0, 64, Mat("Grout", "#c6baa4"), 0)
    top = 18.0
    for a, b in ((-36, -9.5), (9.5, 40)):  # Worktops, and between them the range.
        soft_box(a, b, -12.5, 0, top - 0.8, top, metal, 0.12, 3)
        for k in range(int((b - a) // 9)):
            soft_box(a + k * 9 + 0.1, a + k * 9 + 8.9, -12.2, -11, 2, top - 1.0, metal, 0.1, 2)
            soft_box(a + k * 9 + 2.5, a + k * 9 + 6.5, -12.9, -12.5, top - 3.0, top - 2.6, steel("#d8d4ca", 0.2), 0.1, 2)
    soft_box(-9.4, 9.4, -13, 0, 1, top + 0.1, brushed("#b7b2a8", "X", 0.26), 0.15, 3)
    black = Mat("Iron", "#23211f", "Satin", 0.45)
    soft_box(-8.8, 8.8, -12.2, -0.8, top + 0.1, top + 0.25, black, 0.05, 2)
    for x in (-6, 0, 6):
        for y in (-9.4, -3.8):
            lathe([(1.5, 0.3), (1.6, 0.5), (1.0, 0.7), (0.0, 0.7)], black, (x, y, top), 30)
            for a in range(4):
                at([soft_box(0.6, 2.7, -0.12, 0.12, 0.75, 1.0, black, 0.04, 1)], x, y, top, turn=a * 90 + 45)
    for i in range(6):
        at([kit.cylinder(0.75, 0, 0.9, Mat("Knob", "#2a2826", "Satin", 0.3), sides=24)], -7.5 + i * 3, -13, top - 1.6, tilt=90)
    soft_box(-8, 8, -13.3, -13, 3, top - 3.6, brushed("#a9a49a", "X", 0.25), 0.1, 2)
    at([kit.cylinder(0.28, -7.2, 7.2, steel("#dedad0", 0.2), sides=16, axis="X")], 0, -14.0, top - 4.3)
    pot = lambda x, y, r, h, c="#cfcac0": (lathe([(r * 0.95, 0), (r, 0.2), (r, h), (r * 1.05, h + 0.1), (r * 1.05, h + 0.3), (r * 0.7, h + 0.7), (0.3, h + 0.9), (0.25, h + 1.3), (0.5, h + 1.6), (0, h + 1.8)], brushed(c, "Z", 0.22), (x, y, top + 1.0), 60), [pipe(curve([(x + k * r, y, top + h * 0.75), (x + k * (r + 0.9), y, top + h * 0.8), (x + k * r, y, top + h * 0.95)], 6), 0.15, black) for k in (-1, 1)])
    pot(6.0, -5.5, 2.9, 5.0); pot(-5.6, -8.8, 2.2, 2.6, "#c98a5a"); pot(0.4, -4.0, 2.0, 3.0)
    shelf = top + 11
    for z in (shelf, shelf + 9):
        soft_box(-34, 34, -5.5, 0, z - 0.3, z, metal, 0.08, 2)
    rng = random.Random(4)
    china = Mat("China", "#f6f1e6", "Gloss", 0.2)
    for x in (-25, -19.5):
        for i in range(9):
            lathe([(1.2, 0), (2.5, 0.25), (2.55, 0.32), (1.2, 0.1), (0, 0.1)], china, (x, -3, shelf + i * 0.33), 40)
    for i, c in enumerate(("#b5472f", "#d9a63d", "#e9dcc0", "#6f8b4a", "#8a5a34", "#e9dcc0", "#c9843c")):
        x = -14 + i * 3.1 + rng.uniform(-0.2, 0.2)
        lathe([(1.0, 0), (1.1, 0.2), (1.1, 3.0), (0.8, 3.3), (0, 3.3)], Mat("Jar%d" % i, c, "Satin", 0.35).mottle(0.1, 3), (x, -2.8, shelf), 30)
        lathe([(0.9, 3.3), (0.95, 3.9), (0, 3.9)], steel("#c5c0b5", 0.3), (x, -2.8, shelf), 30)
    for x, r, c in ((12, 2.3, "#c5c0b5"), (17.5, 2.8, "#b9773f"), (24, 2.5, "#c5c0b5")):
        lathe([(r * 0.9, 0), (r, 0.3), (r, 3.2), (r * 0.95, 3.2)], brushed(c, "X", 0.25), (x, -3, shelf), 50)
    for i, (x, r) in enumerate(((13.5, 1.7), (18, 2.1), (23, 1.5))):  # Ladles and a pan on hooks.
        at([kit.cylinder(r, 0, 0.5, brushed("#8d8880", "X", 0.3), sides=40)], x, -0.9, shelf - 5.2, tilt=90)
        soft_box(x - 0.2, x + 0.2, -0.9, -0.6, shelf - 4, shelf - 1, steel("#8d8880", 0.3), 0.05, 1)
    soft_box(15, 21, -8, -2, top, top + 4.5, Mat("Board", "#c08a4e", "Satin", 0.5), 0.3, 3)
    lathe([(2.2, 0), (3.0, 2.0), (2.95, 2.1), (2.0, 0.3), (0, 0.3)], china, (-16, -7, top), 50)
    for p, r, c in (((-16.8, -7.2, top + 2.0), 1.2, "#c23a24"), ((-15.2, -6.6, top + 2.1), 1.15, "#c9452a"), ((-16.0, -8.2, top + 2.2), 1.1, "#c23a24")):
        rooms.ball(p, (r, r, r), Mat("Tomato" + c, c, "Gloss", 0.2), 30)
    soft_box(-35.5, -23, -0.5, 0.2, 21, 27.6, lit_by("#f0ffe2", 3.0), 0)  # A window to the school garden.
    a = bpy.data.lights.new("Lamp", "AREA")
    a.shape, a.size, a.size_y, a.energy, a.color = "RECTANGLE", 60, 14, 70000, srgb("#ffe7bd")
    o = bpy.data.objects.new("Lamp", a)
    s.collection.objects.link(o)
    o.location, o.rotation_euler = (-8, -26, 52), (math.radians(-22), 0, 0)
    w = s.world = bpy.data.worlds.new("Kitchen")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (*srgb("#ffeccc"), 1)
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 0.75
    c = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    s.collection.objects.link(c)
    s.camera = c
    c.data.lens, c.data.sensor_width = 52, 36
    c.location = (-3.5, -70, 43)
    c.rotation_euler = (Vector((-3.5, 0, 24.5)) - c.location).to_track_quat("-Z", "Y").to_euler()
    c.data.dof.use_dof, c.data.dof.focus_distance, c.data.dof.aperture_fstop = True, 24.0, 0.13  # Sharp is the hatch, not the range behind it.
    s.render.resolution_x, s.render.resolution_y = SEEN
    s.cycles.samples, s.cycles.max_bounces = 160, 6
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.filepath = str(Path(bpy.app.tempdir) / "kitchen.exr")
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(s.render.filepath)
    q = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(q)
    import light
    kit._save(kit._to_srgb(light.curve(q.reshape(SEEN[1], SEEN[0], -1)[..., :3], 1.0)), DRAWINGS / "counter_kitchen.jpg", 92)


def heat_lamp(x, y, z):
    """Hangs over the hatch and keeps the plates warm. z: its lower rim. 20 cm across."""
    w, h = real_size("heat lamp shade")
    r, metal = w / 2, silver("#d2ccc0", 0.14, "dome")
    line = [(r * 0.985, 0.03), (r, 0.0), (r * 1.01, 0.03), (r * 1.0, 0.10), (r * 0.97, 0.35), (r * 0.88, 0.85), (r * 0.70, 1.45), (r * 0.46, 1.95), (r * 0.30, 2.25), (r * 0.28, 2.9), (r * 0.20, h - 0.1), (0.10, h)]
    lathe(line, metal, (x, y, z), 90, "Shade")
    lathe([(r * 0.975, 0.03), (r * 0.94, 0.35), (r * 0.85, 0.85), (r * 0.67, 1.4), (0, 1.8)], lit_by("#ffdca0", 1.6), (x, y, z), 60, "Inside")
    rooms.ball((x, y, z + 0.35), (0.62, 0.62, 0.72), lit_by("#fff0cf", 9.0), 30)
    kit.cylinder(0.07, z + h - 0.1, 30, dark("#3a342e"), at=(x, y), sides=12)
    l = bpy.data.lights.new("Warm", "SPOT")
    l.energy, l.color, l.spot_size, l.spot_blend, l.shadow_soft_size = 110, srgb("#ffc676"), math.radians(105), 0.7, 0.6
    o = bpy.data.objects.new("Warm", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = (x, y, z - 0.35)


def menu_board(x, z):
    """A slate in an oak frame on a string. x: its middle, z: the lower edge of the slate."""
    w, h = real_size("wall board")
    m = Mat("MenuSlate", "#2c2f2e", "Matte", 0.6)
    m.paint(_picture(m, "counter_board"))
    m.b.inputs["Specular IOR Level"].default_value = 0.3
    out = at([_card(w, h, m, name="Slate")], 0, -0.12, h / 2, tilt=90)
    rim, deep, wood = 0.52, 0.34, [rooms.oak("MenuOak%s" % a, "#a06a37", "#74441f", a, 0.45) for a in "XZ"]
    for s in (-1, 1):
        out.append(soft_box(-w / 2 - rim, w / 2 + rim, -deep, 0, (h if s > 0 else -rim), (h + rim if s > 0 else 0), wood[0], 0.05, 3, "Frame"))
        out.append(soft_box(s * w / 2 - (rim if s < 0 else 0), s * w / 2 + (rim if s > 0 else 0), -deep + 0.015, 0, 0.0, h, wood[1], 0.05, 3, "Frame"))
        out.append(tubes([[(s * (w / 2 - 1.2), -0.2, h + rim - 0.05), (0, -0.12, h + 2.6)]], 0.045, Mat("String", "#a78a5f", "Matte", 0.9), 8, name="String"))
    return at(out, x, -0.02, z, roll=0.5)


def wall(width):
    """Behind the counter: cream plaster, the hatch into the kitchen, the menu board and a steel door. X = 0 is X 144 in the level, and Z = 0 is as high as the counter."""
    x0, x1, z0, z1 = HATCH
    cream, metal, upright = plaster("#e8decb"), clean_steel("X"), clean_steel("Z")
    door = 27.7
    for a, b, c, d in ((-6, x0, -14, 30), (x0, x1, -14, z0 - 0.1), (x0, x1, z1, 30), (x1, door, -14, 30)):
        rooms.box(a, b, 0, 1.0, c, d, cream, 0)
    # The kitchen stands a little behind the opening, and its picture is bright by itself.
    view = Mat("Kitchen", "#000000", "Matte", 1.0)
    view.b.inputs["Specular IOR Level"].default_value = 0.0
    view.link(_picture(view, "counter_kitchen"), view.b.inputs["Emission Color"])
    view.b.inputs["Emission Strength"].default_value = 0.92
    w = x1 - x0 + 1.6
    at([_card(w, w * SEEN[1] / SEEN[0] / math.cos(math.radians(30)), view, name="Kitchen")], (x0 + x1) / 2, 2.3, 1.0 + w * SEEN[1] / SEEN[0] / math.cos(math.radians(30)) / 2, tilt=90)
    for s, x in ((-1, x0), (1, x1)):
        soft_box(min(x, x + s * 0.75), max(x, x + s * 0.75), -0.26, 0.1, z0 - 0.1, z1 + 1, upright, 0.05, 3)
        soft_box(min(x, x - s * 0.06), max(x, x - s * 0.06), -0.22, 2.35, z0, z1, upright, 0.02, 2)
    # Its sill is a shelf of steel on which the cooks put the full plates.
    a, b, out = x0 - 1.25, x1 + 1.25, 2.3
    line = [(2.4, z0), (-out + 0.25, z0)] + [(-out + 0.25 - math.sin(t) * 0.25, z0 - 0.25 + math.cos(t) * 0.25) for t in np.linspace(0, math.pi / 2, 9)] + [(-out, z0 - 0.62), (-out + 0.06, z0 - 0.68), (-out + 0.4, z0 - 0.68)]
    n = len(line)
    sill = mesh("Sill", [(x, y, z) for x in (a, b) for y, z in line], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)] + [tuple(range(n)), tuple(range(n, 2 * n))], metal)
    for q in sill.data.polygons:
        q.use_smooth = abs(q.normal.x) < 0.5 and q.normal.y < -0.01 and len(q.vertices) == 4
    china = Mat("Plates", "#c4beb0", "Gloss", 0.16).mottle(0.02, 2)
    for i in range(6):
        lathe([(1.4, 0), (1.5, 0.05), (2.45, 0.30), (2.6, 0.36), (2.58, 0.40), (1.5, 0.14), (0, 0.12)], china, (6.4 + 0.03 * math.sin(i * 3), -0.7, z0 + i * 0.27), 80, "PlateStack")
        for q, high, thick in ((2.38, 0.352, 0.030), (2.24, 0.322, 0.014)):  # Two blue lines around the rim, as on every plate of the school.
            at([rooms.tube([(math.cos(t) * q, math.sin(t) * q, high) for t in np.linspace(0, TAU, 73)], thick, real.painted("#4f7f92", 0.2), 2)], 6.4 + 0.03 * math.sin(i * 3), -0.7, z0 + i * 0.27)
    lathe([(0.75, 0), (0.80, 0.05), (1.45, 1.05), (1.5, 1.1), (1.42, 1.1), (0.7, 0.15), (0, 0.15)], real.painted("#b9433a", 0.25), (13.4, -0.7, z0), 70, "Bowl")
    lathe([(0.75, 0), (0.80, 0.05), (1.45, 1.05), (1.5, 1.1), (1.42, 1.1), (0.7, 0.15), (0, 0.15)], real.painted("#d9a63d", 0.25), (13.42, -0.72, z0 + 0.36), 70, "Bowl")
    for x in (6.2, 11.9):
        heat_lamp(x, -0.5, 7.15)
    menu_board(21.6, 2.85)
    # A rail of steel, so that the trolleys do not scratch the wall, with its screws.
    rail = soft_box(x1 + 1.3, door - 0.9, -0.16, 0, 0.75, 1.55, metal, 0.05, 3, "Rail")
    for x in np.arange(x1 + 1.9, door - 1.0, 2.9):
        at([lathe([(0.0, 0.05), (0.07, 0.035), (0.10, 0.0)], steel("#c9c5bb", 0.25), sides=16)], x, -0.16, 1.15, tilt=90)
    # The way into the kitchen: a steel door with a window and a plate to push.
    soft_box(door - 0.75, door + 0.1, -0.40, 0.6, -14, 30, upright, 0.07, 3, "DoorPost")
    sheet_ = real.painted("#9b978c", 0.34)
    gx0, gx1, gz0, gz1 = door + 2.9, door + 9.5, 5.0, 15.0
    for a, b, c, d in ((door + 0.16, gx0, -14, 30), (gx0, gx1, -14, gz0), (gx0, gx1, gz1, 30), (gx1, width + 8, -14, 30)):
        rooms.box(a, b, 0.10, 0.5, c, d, sheet_, 0)
    for a, b, c, d in ((gx0 - 0.35, gx0 + 0.1, gz0 - 0.35, gz1 + 0.35), (gx1 - 0.1, gx1 + 0.35, gz0 - 0.35, gz1 + 0.35), (gx0, gx1, gz0 - 0.35, gz0 + 0.1), (gx0, gx1, gz1 - 0.1, gz1 + 0.35)):
        soft_box(a, b, -0.02, 0.3, c, d, upright, 0.05, 3, "Bead")
    behind = _card(gx1 - gx0, gz1 - gz0, view, name="Behind")
    for l in behind.data.uv_layers[0].data:
        l.uv = (0.02 + l.uv[0] * 0.20, 0.30 + l.uv[1] * 0.5)  # A piece with the window to the garden.
    at([behind], (gx0 + gx1) / 2, 0.42, (gz0 + gz1) / 2, tilt=90)
    soft_box(door + 0.85, door + 2.0, 0.02, 0.1, 2.6, 8.0, clean_steel("Z", "#c9c4b8"), 0.02, 2, "Push")
    for z in (2.85, 7.75):
        for x in (door + 1.05, door + 1.8):
            at([lathe([(0.0, 0.04), (0.05, 0.028), (0.07, 0.0)], steel("#c9c5bb", 0.25), sides=14)], x, 0.02, z, tilt=90)
    rooms.dapple(width, 9, 9.0, 0.9)


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    back = lv.WALL
    for name, a, b in (("MeatCounterA", LEFT, 154.8), ("MeatCounterB", 154.8, 165.5), ("MeatCounterC", 165.5, 175.0), ("MeatCounterD", 175.0, RIGHT)):  # The joints are where trays stand, and none is under the mat.
        lv.part(name, a, b, lambda: counter(back) + paper_mat() + crumbs(), share="meatcounter", shape=lambda a=a, b=b: [counter_sheet(a, b, back), lv.slab(a, b, EDGE + 0.42, 0.5, -1.5, 0.99)], sides=False)

    def put(name, make, x, y, turn=0.0, half=1.5, z=TOP, **k):
        lv.part(name, x - half, x + half, lambda: at(make(), x, y, z, turn), "set", y, origin=(x, y, z), **k)
    lv.part("Stand", MIDDLE - 3.3, MIDDLE + 3.3, lambda: at(stand(), MIDDLE, 7.7, TOP), "set", 7.7, origin=(MIDDLE, 7.7, TOP), ppu=180, samples=96)
    put("CounterSalt", salt, 154.92, 6.95, 11, half=0.9, ppu=170)
    put("CounterPepper", lambda: shaker("pepper"), 164.95, 8.55, 40, half=0.6, ppu=170)
    put("CounterBell", bell, 164.82, 6.95, half=0.9, ppu=170)
    put("CounterSpike", spike, 155.45, 8.62, half=1.0, ppu=170)
    put("CounterNapkins", lambda: at(low_shelf(3.0, 2.9, 1.15), 0, -1.0) + at(dispenser(), -0.05, 0.3, 1.15, turn=5), 146.9, 7.3, half=1.7)
    put("CounterShelf", lambda: low_shelf(8.2, 3.3, 1.7) + at(stack(2, 0.95, 5, 7.6, 5.4), 0.05, 0.0, 1.7), 175.8, 6.03, half=4.2)  # These lie across, or they would fall off behind.
    put("CounterMitt", lambda: at(mitt(), 0, 0, 0), 181.9, 6.3, turn=-14, half=2.4)
    for name, make, x, y, turn, half in (("CounterFork", fork, 157.0, -0.58, 2.5, 2.1), ("CounterParsley", lambda: garnish(4, 7, 2), 163.5, -0.72, 0, 2.0), ("CounterSesame", lambda: garnish(9, 9, 1), 151.9, -0.70, 0, 2.0)):
        put(name, make, x, y, turn, half)

    def alone(make):
        """The lid and the spork shine, so they are photographed with a kitchen around them."""
        def made():
            mirrored(0, 7.7, 0)
            return make()
        return made
    lv.part("Lid", -3, 3, alone(lambda: at(lid(), 0, 7.7, 0)), "loose", origin=(0, 7.7, 0), alone=True, ppu=200, samples=128)
    lv.part("Spork", -2, 2, alone(lambda: at(spork(), 0, 7.7, 0.35)), "loose", origin=(0, 7.7, 0.35), alone=True, ppu=260, samples=128)


BLOCKS = {"CounterTrays": lambda b: (lambda k=int(b["x0"] > MIDDLE), h=b["top0"] - TOP: stack(k, h, 3 + k), 0.0)}


if __name__ == "__main__" and sys.argv[-1] == "kitchen":
    kitchen()
