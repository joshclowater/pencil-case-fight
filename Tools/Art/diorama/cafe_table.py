"""Zone 2 of the cafeteria: a laminate table with spilled milk, paper food trays and squeeze bottles. Runs inside Blender, on top of real.py.

One unit is five centimetres, and everything is as big as on a real table: a squeeze bottle is almost two heroes high, a fork as
long as two of them, and a milk crate is so big that one only sees its bottom, which is where heroes walk, for it stands on
its head. Every function returns objects standing on Z = 0.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import cafe_shared as cafe
import hall_fountain as fountain
import kit
import things_art as art
import things_cubby as cubby
from hall_fountain import _xyz, dark, pipe, solidly
from kit import Mat, lathe, mesh, srgb, text
from real import Photo, at, cached, cm, shade, size, soft_box, steel
from things_boss import _grey, _math, _mix, _wear
from things_sill import bits, span

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/cafe"
LEFT, RIGHT, END = 31.4, 61.6, 68.2  # The table begins under the tray of zone 1. Then comes the crate, and then the counter of zone 3.
EDGE, THICK = -1.3, cm(3.2)  # How far the table reaches towards the player, and how thick its top is.
MIDDLE = 46.6  # Where the table is cut into two photographs.
DECK = 1.2  # How high the paper trays are.
REAL = {  # In centimetres, as far as they are not in real.SIZES.
    "napkin box": (19, 11, 14.5), "ketchup bag": (7.5, 3.8), "salt bag": (4.6, 2.6), "french fry": (7, 0.9), "bread slice": (11, 10, 1.3), "pea": (0.8,), "lunch bag": (13, 8, 27),
    "pepper shaker": (4.3, 9.5), "half pint": (7, 7, 10), "squeeze cap": (5.6, 2.2), "nozzle": (2.4, 3.9),
}


def real_size(name):
    return tuple(cm(x) for x in REAL[name])


# ---- materials ---------------------------------------------------------------------------------------------------------

RINGS = ((34.6, 4.4, 0.66), (40.9, 0.35, 0.62), (43.1, 2.9, 0.72), (51.3, 3.0, 0.62), (59.9, 3.6, 0.70), (57.2, 2.9, 0.66))  # Where wet cups stood: across, back, and how wide.


@cached
def laminate(color="#d9c7a8"):
    """The top of a cafeteria table: cream plastic laminate with a print of stone chips, a satin polish and the scratches of a thousand forks."""
    m = Mat("Laminate", color, "Satin", 0.24)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    place = m.node("ShaderNodeNewGeometry").outputs["Position"]
    flat = m.node("ShaderNodeVectorMath", operation="MULTIPLY")
    flat.inputs[1].default_value = (1, 1, 0)  # Or chips would come and go with the height.
    m.link(place, flat.inputs[0])

    def cloud(size, detail=4, rough=0.6, source=flat.outputs[0]):
        n = m.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = size, detail, rough
        m.link(source, n.inputs["Vector"])
        return n.outputs
    bend = m.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    bend.inputs[1].default_value = (0.07, 0.07, 0)
    m.link(cloud(9, 2)["Color"], bend.inputs[0]); m.link(flat.outputs[0], bend.inputs[2])
    paint = m.ramp(cloud(2.6)["Fac"], [(0.30, shade(color, -0.035)), (0.52, color), (0.72, shade(color, 0.20))])
    # Chips of 1 to 5 mm in tan, rust and grey, and pale ones between them.
    for many, few, big, colors, much in ((5.2, 0.62, 0.34, ("#b98f63", "#a8a093", "#c9a67c", "#9c7654"), 0.62), (9.5, 0.50, 0.40, ("#a67c55", "#8f887d", "#c49c70", "#b5ada0"), 0.68), (8.0, 0.55, 0.42, ("#f6eedd",) * 4, 0.60), (19.0, 0.50, 0.44, ("#8d6a4b", "#857e74", "#b48a60", "#9d958a"), 0.66)):
        v = m.node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = many
        v.inputs["Randomness"].default_value = 1.0
        m.link(bend.outputs[0], v.inputs["Vector"])
        c = m.node("ShaderNodeSeparateColor")
        m.link(v.outputs["Color"], c.inputs[0])
        r = k("MULTIPLY", k("DIVIDE", k("SUBTRACT", c.outputs[0], few, True), 1 - few), big)
        fleck = k("MULTIPLY", k("DIVIDE", k("SUBTRACT", r, v.outputs["Distance"]), 0.07, True), much)
        pick = m.ramp(c.outputs[1], [(0.0, colors[0]), (0.25, colors[1]), (0.5, colors[2]), (0.75, colors[3])])
        pick.node.color_ramp.interpolation = "CONSTANT"
        paint = _mix(m, fleck, paint, pick)
    x, y, z = _xyz(m, place)
    # Scratches: the same picture that the desk of level 1 has.
    spot = m.node("ShaderNodeCombineXYZ")
    m.link(k("MULTIPLY", x, 1 / 13), spot.inputs[0]); m.link(k("MULTIPLY", y, 1 / 13), spot.inputs[1])
    t = m.node("ShaderNodeTexImage", interpolation="Cubic")
    t.image = _wear().m
    m.link(spot.outputs[0], t.inputs[0])
    w = m.node("ShaderNodeSeparateColor")
    m.link(t.outputs[0], w.inputs[0])
    paint = _mix(m, k("MULTIPLY", w.outputs[0], 0.34), paint, "#a48e70")
    # Rings that wet cups have left, never closed all the way around.
    wet = None
    rough = cloud(1.7, 5, 0.7)["Fac"]
    for cx, cy, r in RINGS:
        far = k("SQRT", k("ADD", k("POWER", k("SUBTRACT", x, cx), 2), k("POWER", k("SUBTRACT", y, cy), 2)))
        line = span(m, k("ABSOLUTE", k("SUBTRACT", far, r)), 0.055, 0.012)
        one = k("ADD", k("MULTIPLY", line, span(m, rough, 0.36, 0.56)), k("MULTIPLY", span(m, far, r, r - 0.05), 0.10))
        wet = one if wet is None else k("MAXIMUM", wet, one)
    paint = _mix(m, k("MULTIPLY", wet, 0.46), paint, "#a0845e")
    smear = span(m, cloud(0.55, 6, 0.72)["Fac"], 0.50, 0.72)
    paint = _mix(m, k("MULTIPLY", smear, 0.16), paint, "#bfa57f")
    m.paint(paint)
    hand = cloud(0.9, 7, 0.7)["Fac"]
    m.link(k("ADD", k("ADD", span(m, hand, 0.32, 0.70, 0.13, 0.30), k("MULTIPLY", w.outputs[0], 0.2)), k("MULTIPLY", wet, 0.15), True), m.b.inputs["Roughness"])
    m.b.inputs["Coat Weight"].default_value = 0.35
    m.b.inputs["Coat Roughness"].default_value = 0.10
    # The tall windows on the other side of the room, seen again in the polish: soft, with their bars, and fading towards the player.
    sway = k("MULTIPLY", k("SUBTRACT", cloud(0.8, 2)["Fac"], 0.5), 0.9)
    step = 7.6
    u = k("SUBTRACT", k("PINGPONG", k("ADD", k("ADD", x, k("MULTIPLY", y, 0.10)), sway), step / 2), step / 4)
    pane = k("MULTIPLY", span(m, k("ABSOLUTE", k("SUBTRACT", u, 0.5)), 1.15, 0.75), span(m, k("ABSOLUTE", k("SUBTRACT", u, 0.5)), 0.04, 0.20))
    fade = k("MULTIPLY", span(m, y, -0.5, 8.5), span(m, hand, 0.25, 0.60, 0.55, 1.0))
    m.b.inputs["Emission Color"].default_value = (*srgb("#fff3de"), 1)
    only_top = span(m, _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Normal"])[2], 0.9, 0.99)
    m.link(k("MULTIPLY", k("MULTIPLY", k("MULTIPLY", pane, fade), only_top), 0.26), m.b.inputs["Emission Strength"])
    m.bump(cloud(1.1, 2)["Fac"], 0.06, 0.03)
    return m.bump(w.outputs[0], -0.25, 0.006)


@cached
def edge_band(color="#b39a78"):
    """The strip of soft vinyl around a table top, grey where bags and belts have rubbed along it."""
    m = Mat("EdgeBand", color, "Satin", 0.42).mottle(0.05, 1.5)
    base = m.color.links[0].from_socket
    rub = span(m, m.noise((0.25, 1, 3), 3.0, 7, 0.75), 0.54, 0.72, 0.0, 0.5)
    m.paint(_mix(m, rub, base, "#7d6b56"))
    return m.bump(m.noise((1, 1, 1), 40, 3), 0.05, 0.003)


@cached
def milk(reach=None):
    """Milk: opaque, a little warm, and as smooth as glass. reach: half the width and depth of a puddle, which then mirrors the windows of the room."""
    m = Mat("MilkSpill%s" % (reach,), "#e6e0d2", "Gloss", 0.06)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.5, (0.09, 0.08, 0.065)
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = 0.6, 0.02
    m.bump(m.noise((1, 1, 1), 1.1, 2, 0.4), 0.06, 0.05)
    art.gleam(m, 0.9, wide=0.42, high=0.34)
    if reach:
        # Two tall windows with their bars, bent a little by the milk, and paler towards the player.
        x, y, _ = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
        sway = k("MULTIPLY", k("SUBTRACT", m.noise((0.5, 1.4, 1), 1.1, 2, 0.4), 0.5), 0.50)
        flat = span(m, _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Normal"])[2], 0.965, 0.995)
        total = m.b.inputs["Emission Strength"].links[0].from_socket
        for cx, cy, wide, deep, much in ((0.34, 0.10, 0.20, 0.52, 0.20), (-0.20, 0.16, 0.17, 0.56, 0.16), (-0.66, 0.05, 0.09, 0.38, 0.10)):
            v = k("DIVIDE", k("SUBTRACT", y, cy * reach[1]), deep * reach[1])
            u = k("DIVIDE", k("SUBTRACT", k("SUBTRACT", x, cx * reach[0]), k("ADD", k("MULTIPLY", y, 0.28), sway)), wide * reach[0])
            inside = k("MULTIPLY", span(m, k("ABSOLUTE", u), 1.0, 0.88), span(m, k("ABSOLUTE", v), 1.0, 0.90))
            bars = k("MULTIPLY", span(m, k("ABSOLUTE", u), 0.05, 0.13), span(m, k("ABSOLUTE", k("SUBTRACT", v, 0.1)), 0.04, 0.09))
            total = k("ADD", total, k("MULTIPLY", k("MULTIPLY", k("MULTIPLY", inside, bars), k("MULTIPLY", flat, span(m, v, -1.7, 1.0))), much))
        m.link(total, m.b.inputs["Emission Strength"])
    return m


@cached
def sauce(color):
    """Ketchup or mustard: thick and wet."""
    m = Mat("Sauce" + color, color, "Gloss", 0.14).mottle(0.10, 9)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.2, (0.06, 0.02, 0.01)
    return art.gleam(m.bump(m.noise((1, 1, 1), 7, 3), 0.10, 0.02), 0.9)


@cached
def squeezy(color, lie=False):
    """Soft polyethylene of a squeeze bottle: it glows a little, has fine scratches, and is never quite clean."""
    m = Mat("Squeezy%s%d" % (color, lie), color, "Satin", 0.27)
    m.b.inputs["Subsurface Weight"].default_value = 0.22
    m.b.inputs["Subsurface Radius"].default_value = (0.16, 0.06, 0.03)
    m.b.inputs["Specular IOR Level"].default_value = 0.45
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    soft = m.noise((1, 1, 1), 1.0, 5, 0.65)
    cuts = span(m, m.noise((30, 30, 1.2), 1.5, 2), 0.70, 0.74)
    grime = span(m, m.noise((1, 1, 1), 2.4, 7, 0.75), 0.56, 0.76)
    paint = m.ramp(soft, [(0.32, shade(color, -0.12)), (0.55, color), (0.75, shade(color, 0.05))])
    paint = _mix(m, k("MULTIPLY", cuts, 0.20), paint, shade(color, 0.5))
    m.paint(_mix(m, k("MULTIPLY", grime, 0.20), paint, shade(color, -0.45)))
    m.link(k("ADD", span(m, soft, 0.3, 0.7, 0.20, 0.34), k("MULTIPLY", grime, 0.25), True), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 1.3, 2), 0.16, 0.05)
    m.bump(m.noise((1, 1, 1), 46, 2), 0.05, 0.003)
    # A window, blurred by the satin plastic. What lies along X can only mirror what is above it.
    return art.gleam(m, 0.26, (-0.10, -0.62, 0.78), 0.9, 0.62, 0.34) if lie else art.gleam(m, 0.36, wide=0.20, high=0.60, soft=0.16)


@cached
def boat_paper(inside=False, seed=1):
    """Waxed board of a food tray: a net of one thick and one thin red line on white, pale along its folds, with spots of grease. In U and V, which are units."""
    m = Mat("BoatPaper%d%d" % (inside, seed), cafe.CREAM, "Satin", 0.40)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    u, v, _ = _xyz(m, m.node("ShaderNodeTexCoord").outputs["UV"])
    shake = k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 16, 3), 0.5), 0.010)  # Ink runs a little on paper.
    lines = None
    for way in (1, -1):
        d = k("ADD", k("ADD", k("MULTIPLY", u, 0.788), k("MULTIPLY", v, 0.616 * way)), shake)
        q = k("FLOORED_MODULO", d, 0.285)
        one = k("MAXIMUM", span(m, k("ABSOLUTE", k("SUBTRACT", q, 0.10)), 0.033, 0.026), span(m, k("ABSOLUTE", k("SUBTRACT", q, 0.205)), 0.0135, 0.008))
        lines = one if lines is None else k("MAXIMUM", lines, one)
    white = m.ramp(m.noise((1, 1, 1), 2.2, 5), [(0.3, "#ece3d0"), (0.5, cafe.CREAM), (0.75, "#fbf8f0")])
    press = m.ramp(m.noise((1, 1, 1), 26, 5, 0.7), [(0.25, "#d2605a"), (0.42, cafe.RED), (0.8, "#b92a27")])
    paint = _mix(m, k("MULTIPLY", lines, 0.14 if inside else 0.94), white, press)  # From behind the print only shines through.
    paint = _mix(m, k("MULTIPLY", cubby._edges(m, 0.022), 0.5), paint, "#fbf7ee")
    own = m.node("ShaderNodeObjectInfo").outputs["Random"]
    c = m.node("ShaderNodeVectorMath", operation="ADD")
    shift = m.node("ShaderNodeCombineXYZ")
    for i, n in enumerate((31.0, 57.0, 83.0)):
        m.link(k("MULTIPLY", own, n), shift.inputs[i])
    m.link(m.node("ShaderNodeNewGeometry").outputs["Position"], c.inputs[0]); m.link(shift.outputs[0], c.inputs[1])
    n = m.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.5, 5, 0.62
    m.link(c.outputs[0], n.inputs["Vector"])
    fat = span(m, n.outputs["Fac"], 0.600, 0.635)  # Grease makes paper dark and see-through, with a sharp rim.
    paint = _mix(m, k("MULTIPLY", fat, 0.55), paint, "#c99d5c")
    m.paint(paint)
    m.link(k("SUBTRACT", 0.44, k("MULTIPLY", fat, 0.20)), m.b.inputs["Roughness"])
    m.bump(n.outputs["Fac"], 0.10, 0.04)
    return m.bump(m.noise((1, 1, 1), 50, 4, 0.6), 0.06, 0.003)


@cached
def tissue(emboss=True):
    """A paper napkin: soft white, pressed all over with little dots, and with a border of lines. In U and V, which are units."""
    m = Mat("Tissue%d" % emboss, "#e7e2d8", "Matte", 0.92).mottle(0.02, 2.0)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.15, (0.05, 0.045, 0.04)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    if emboss:
        u, v, _ = _xyz(m, m.node("ShaderNodeTexCoord").outputs["UV"])
        cell = 0.066
        dots = k("MULTIPLY", k("SINE", k("MULTIPLY", k("ADD", u, v), TAU / cell / 1.414)), k("SINE", k("MULTIPLY", k("SUBTRACT", u, v), TAU / cell / 1.414)))
        rim = k("MINIMUM", k("MINIMUM", v, k("SUBTRACT", 1.6, v)), u)  # Three lines of bars run along the edges.
        border = k("MULTIPLY", span(m, rim, 0.34, 0.33), span(m, rim, 0.07, 0.08))
        bars = k("MULTIPLY", span(m, k("SINE", k("MULTIPLY", rim, TAU / 0.085)), -0.2, 0.4), span(m, k("SINE", k("MULTIPLY", k("ADD", u, v), TAU / 0.05)), -0.3, 0.3, 0.5, 1.0))
        high = k("ADD", k("MULTIPLY", k("SUBTRACT", 1.0, border), span(m, dots, 0.1, 0.7)), k("MULTIPLY", border, bars))
        m.bump(high, 0.55, 0.010)
    m.bump(m.noise((1, 1, 1), 2.2, 4), 0.16, 0.04)
    return m.bump(m.noise((1, 1, 1), 60, 4, 0.7), 0.16, 0.004)


@cached
def drawn(name, rough=0.5, finish="Satin"):
    """Something from drawings/cafe, laid on with the U and V of its shape."""
    m = Mat("Print" + name, "#ffffff", finish, rough)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    m.paint(t.outputs[0])
    return m.bump(m.noise((1, 1, 1), 3.5, 3), 0.10, 0.02)


@cached
def crate_plastic(color="#2e62a8"):
    """The hard plastic of a milk crate that was dragged over many floors: deep scratches, white scars on all its edges, and dirt."""
    m = Mat("Crate" + color, color, "Satin", 0.42)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.06, (0.05, 0.06, 0.09)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    place = m.node("ShaderNodeNewGeometry").outputs["Position"]
    x, y, z = _xyz(m, place)
    broad = m.noise((1, 1, 1), 0.9, 5, 0.65)
    paint = m.ramp(broad, [(0.30, shade(color, -0.14)), (0.5, color), (0.72, shade(color, 0.10))])
    spot = m.node("ShaderNodeCombineXYZ")
    m.link(k("MULTIPLY", x, 1 / 8), spot.inputs[0]); m.link(k("MULTIPLY", k("ADD", y, z), 1 / 8), spot.inputs[1])
    t = m.node("ShaderNodeTexImage", interpolation="Cubic")
    t.image = _wear().m
    m.link(spot.outputs[0], t.inputs[0])
    w = m.node("ShaderNodeSeparateColor")
    m.link(t.outputs[0], w.inputs[0])
    paint = _mix(m, k("MULTIPLY", w.outputs[0], 0.85), paint, shade(color, 0.62))
    scuff = span(m, m.noise((1, 1, 1), 6, 7, 0.78), 0.53, 0.68)
    paint = _mix(m, k("MULTIPLY", scuff, 0.36), paint, shade(color, 0.42))
    paint = _mix(m, k("MULTIPLY", cubby._edges(m, 0.03), k("ADD", 0.15, k("MULTIPLY", scuff, 0.6))), paint, shade(color, 0.60))
    dirt = span(m, m.noise((1, 1, 1), 1.7, 8, 0.75), 0.54, 0.74)
    m.paint(_mix(m, k("MULTIPLY", dirt, 0.42), paint, "#4a4436"))
    m.link(k("ADD", span(m, broad, 0.3, 0.7, 0.32, 0.46), k("MULTIPLY", scuff, 0.15), True), m.b.inputs["Roughness"])
    m.bump(w.outputs[0], -0.3, 0.008)
    return m.bump(m.noise((1, 1, 1), 30, 3), 0.06, 0.004)


@cached
def jelly(color, deep, dense=1.5, mist_=0.3):
    """Gelatine dessert. Light goes all the way through it, and the longer its way is, the darker the colour: bright edges around a deep heart.

    color: what is left of white light after one unit of it. dense: how quickly.
    """
    m = Mat("Jelly" + color, "#ffffff", "Gloss", 0.035)
    m.b.inputs["Transmission Weight"].default_value, m.b.inputs["IOR"].default_value = 1.0, 1.34
    m.bump(m.noise((1, 1, 1), 2.3, 2, 0.4), 0.16, 0.05)
    m.bump(m.noise((1, 1, 1), 11, 2, 0.5), 0.05, 0.012)
    art.gleam(m, 1.9, wide=0.46, high=0.40)
    out = next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL")
    # The sun shines through it onto whatever it stands on. Glass would hold it up, for a path of light hardly ever finds the sun behind a lens.
    path, clear, mix = m.node("ShaderNodeLightPath"), m.node("ShaderNodeBsdfTransparent"), m.node("ShaderNodeMixShader")
    m.link(path.outputs["Is Shadow Ray"], mix.inputs[0])
    m.link(m.b.outputs[0], mix.inputs[1]); m.link(clear.outputs[0], mix.inputs[2]); m.link(mix.outputs[0], out.inputs[0])
    # Gelatine is a little cloudy, and so it glows from inside where the sun hits it.
    soak, mist, both = m.node("ShaderNodeVolumeAbsorption"), m.node("ShaderNodeVolumeScatter"), m.node("ShaderNodeAddShader")
    soak.inputs["Color"].default_value, soak.inputs["Density"].default_value = (*srgb(color), 1), dense
    mist.inputs["Color"].default_value, mist.inputs["Density"].default_value = (*srgb(deep), 1), mist_
    m.link(soak.outputs[0], both.inputs[0]); m.link(mist.outputs[0], both.inputs[1]); m.link(both.outputs[0], out.inputs["Volume"])
    return m


@cached
def clear_plastic():
    return art.glass("#f3f5f2")


@cached
def fried():
    """Potato, fried to a golden crust."""
    m = Mat("Fried", "#dfa444", "Satin", 0.46)
    n = m.noise((1, 1, 1), 5, 7, 0.75)
    m.paint(m.ramp(n, [(0.28, "#b26a1f"), (0.42, "#d99a3a"), (0.60, "#e8b75a"), (0.80, "#f0cd80")]))
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.25, (0.08, 0.05, 0.02)
    m.bump(m.noise((1, 1, 1), 4, 4), 0.25, 0.03)
    return m.bump(m.noise((1, 1, 1), 28, 4, 0.7), 0.35, 0.008)


@cached
def crumb_():
    """The inside of white bread: full of holes."""
    m = Mat("BreadInside", "#ecd6ac", "Matte", 0.95).mottle(0.05, 4)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.25, (0.07, 0.05, 0.03)
    for many, deep in ((20, 0.35), (44, 0.35)):
        v = m.node("ShaderNodeTexVoronoi", feature="SMOOTH_F1")
        v.inputs["Scale"].default_value = many
        m.link(m.coords((1, 1, 1)), v.inputs["Vector"])
        m.bump(span(m, v.outputs["Distance"], 0.10, 0.42), deep, 0.022)
    return m


@cached
def crust():
    m = Mat("Crust", "#a9642a", "Satin", 0.55)
    m.paint(m.ramp(m.noise((1, 1, 1), 3, 6, 0.7), [(0.3, "#8a4c1d"), (0.55, "#b06c30"), (0.8, "#cd9250")]))
    return m.bump(m.noise((1, 1, 1), 26, 4, 0.7), 0.3, 0.008)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def skin(patches, mats, name="Skin", thick=0.0, sharp=35, outward=None):
    """One surface sewn together from patches. Each is (place, uv, nu, nv) or has the number of its material as a fifth: place(s, t) says where a point is, uv(s, t) what is printed there.

    thick: it grows by this much to the inside, where it gets the second material. outward: a point that is inside, to tell which side is which.
    """
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("Print")
    for p in patches:
        place, uv, nu, nv, which = (*p, 0)[:5]
        grid = [[bm.verts.new(place(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv):
            for i in range(nu):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.material_index, f.smooth = which, True
                for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    l[layer].uv = uv(a / nu, b / nv)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if outward is not None:
        mid = Vector(outward)
        if sum(f.normal.dot(f.calc_center_median() - mid) * f.calc_area() for f in bm.faces) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(sharp):
            e.smooth = False
    d = bpy.data.meshes.new(name)
    bm.to_mesh(d)
    bm.free()
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    for m in mats:
        d.materials.append(m.m)
    if thick:
        s = o.modifiers.new("Thick", "SOLIDIFY")
        s.thickness, s.offset, s.use_even_offset = thick, -1, False
        s.material_offset = 1 if len(mats) > 1 else 0
        s.material_offset_rim = 1 if len(mats) > 1 else 0
    return o


def label(w, h, mat, place, nu=12, nv=4, name="Label"):
    """A thin printed piece that follows a shape. place(x, y): where the point is that lies this far from its middle."""
    return skin([(lambda s, t: place((s - 0.5) * w, (t - 0.5) * h), lambda s, t: (s, t), nu, nv)], [mat], name)


def blob(x, y, r, mat, high=0.03, seed=1, long=1.0, turn=0.0):
    """A flat drop of something thick."""
    a = np.linspace(0, TAU, 40, endpoint=False)
    k = np.array([1 + 0.16 * noise.noise(Vector((math.cos(q) * 1.4, math.sin(q) * 1.4, seed * 3.7))) for q in a])
    p = np.stack([np.cos(a) * r * k * long, np.sin(a) * r * k], 1)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return art._drop(p @ np.array([[c, s], [-s, c]]) + (x, y), high, mat, min(r * 0.8, 0.10), 0.1)[0]


# ---- the table ---------------------------------------------------------------------------------------------------------

def table():
    """The whole top, from under the tray of zone 1 to the crate, with a vinyl band along its front."""
    top, band, out = laminate(), edge_band(), []
    sink = lambda x: -max(0.0, 32.1 - x) / 7 - 0.035 * min(1, max(0.0, 32.1 - x) / 0.1)  # It dips under the tray of zone 1, which comes up like a ramp.
    xs = [LEFT, 31.7, 31.9, 32.0, 32.1] + list(np.arange(33, RIGHT, 1.0)) + [RIGHT + 0.045]  # Right up to the wall of the crate.
    ys = [EDGE + 0.05] + list(np.linspace(-1, 9.4, 12))
    x, y = np.meshgrid(xs, ys)
    out.append(art.field(x, y, np.vectorize(sink)(x), top, "TableTop"))
    # Front: the laminate is glued on a board, and the band covers both, a hair higher than neither.
    r, a = 0.05, np.linspace(0, math.pi / 2, 6)
    line = [(EDGE + 0.055, -0.004)] + [(EDGE + r - math.sin(q) * r, -0.004 - r + math.cos(q) * r) for q in a]
    line += [(EDGE, -THICK * 0.42), (EDGE + 0.016, -THICK * 0.45), (EDGE + 0.016, -THICK * 0.55), (EDGE, -THICK * 0.58)] + [(EDGE + r - math.cos(q) * r, -THICK + r - math.sin(q) * r) for q in a] + [(EDGE + 0.5, -THICK)]
    v = [(q, p[0], p[1] + (sink(q) if p[0] < 0 else 0)) for q in xs for p in line]
    n = len(line)
    out.append(mesh("Band", v, [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(len(xs) - 1) for j in range(n - 1)], band))
    for q, k in ((LEFT + 0.001, -1), (RIGHT + 0.044, 1)):
        out.append(mesh("End", [(q, EDGE + 0.01, sink(q) - 0.02), (q, 9.4, sink(q) - 0.02), (q, 9.4, -THICK), (q, EDGE + 0.01, -THICK)], [(0, 1, 2, 3)], band, smooth=False))
    # Below it is the steel frame, and the shade under a big table.
    out.append(soft_box(LEFT, RIGHT, EDGE + 0.75, EDGE + 1.0, -THICK - cm(5), -THICK - 0.001, cafe.brushed("#8d8a84", "X", 0.4), 0.05, 3, "Frame"))
    shadow = Mat("UnderTable", "#4b3d30", "Matte", 0.95)
    _, _, z = _xyz(shadow, shadow.node("ShaderNodeNewGeometry").outputs["Position"])
    shadow.paint(_mix(shadow, span(shadow, z, 1.5, -2.5), "#2c231a", "#120e0b"))
    out.append(soft_box(LEFT, RIGHT, EDGE + 1.0, EDGE + 1.2, -4, -THICK - 0.1, shadow, 0, name="Under"))
    return out


def crumbs():
    """What is left on the table after many lunches, lying flat."""
    rng, out = random.Random(8), []
    place = lambda a, b, c, d, z: (rng.uniform(a, b), rng.uniform(c, d), z)
    dust = [(place(32, RIGHT, -1.4, 9.0, 0.003), rng.choice((0.006, 0.008, 0.012))) for _ in range(190)]
    out += [bits(dust[::2], dark("#8c7458"), "Dust", 1), bits(dust[1::2], dark("#c2a67c"), "Dust", 2)]
    bread = Mat("TableCrumb", "#b58f62", "Matte", 0.9).mottle(0.25, 18)
    bread.bump(bread.noise((1, 1, 1), 30, 4), 0.5, 0.01)
    heaps = ((34.2, -0.9, 0.7, 20), (39.8, 5.4, 0.8, 20), (47.3, 3.2, 0.5, 9), (52.0, -0.85, 0.9, 26), (58.9, 4.7, 0.6, 20), (60.6, 1.2, 0.5, 9), (44.0, 0.7, 0.5, 8))
    lie = []
    for x, y, r, n in heaps:
        for _ in range(n):
            s = rng.choice((0.012, 0.018, 0.026, 0.040))
            lie.append(((x + rng.gauss(0, r * 0.5), y + rng.gauss(0, r * 0.28), s * 0.6), s))
    out.append(bits(lie, bread, "Crumbs", 3))
    grains = [((49.9 + rng.gauss(0, 0.55), -0.95 + rng.gauss(0, 0.11), 0.006), 0.008) for _ in range(90)]  # Salt next to its bag.
    return out + [bits(grains, Mat("SaltGrain", "#ffffff", "Gloss", 0.2), "Salt", 4)]


SPILLS = {  # How far the milk reaches beyond the slippery oval of the rules, all around it, beginning at the right and going to the back.
    0: (1.06, 1.24, 1.48, 1.40, 1.16, 1.05, 1.05, 1.10, 1.14, 1.08, 1.05, 1.28, 1.50, 1.42, 1.15, 1.05, 1.18, 1.36, 1.24, 1.05),
    1: (1.10, 1.08, 1.12, 1.07, 1.05, 1.18, 1.38, 1.52, 1.44, 1.16, 1.05, 1.10, 1.28, 1.22, 1.05, 1.06, 1.30, 1.50, 1.42, 1.20),
}


def puddle(half_x, half_z, seed):
    """Spilt milk. It covers the whole oval where heroes slip."""
    rng, m = random.Random(seed + 3), milk((half_x, half_z))
    reach = SPILLS[seed % 2]
    a = np.linspace(0, TAU, len(reach), endpoint=False)
    line = art.smooth(np.stack([np.cos(a) * half_x * reach, np.sin(a) * half_z * reach], 1), 9, True)
    body, high = art._drop(line, 0.075, m, 0.12, 0.30)
    out = [body]
    for _ in range(13):  # Drops that flew further.
        q, r = rng.uniform(0, TAU), rng.choice((0.03, 0.05, 0.07, 0.11, 0.17))
        k = float(np.interp(q, a, reach, period=TAU)) * (1 + rng.uniform(0.05, 0.20)) + r / half_z
        out.append(blob(math.cos(q) * half_x * k, math.sin(q) * half_z * k, r, m, 0.042 if r > 0.06 else 0.03, rng.random() * 9, rng.uniform(1.0, 1.3), rng.uniform(0, 180)))
    for _ in range(11):  # Bubbles gather along the edge.
        e = line[rng.randrange(len(line))] * rng.uniform(0.90, 0.95)
        r = rng.uniform(0.012, 0.030)
        out.append(lathe([(r * math.cos(t), r * 0.6 * math.sin(t)) for t in np.linspace(0, math.pi / 2 - 0.01, 6)], m, (e[0], e[1], high(*e) - 0.003), 18, "Bubble"))
    return out


# ---- paper trays -------------------------------------------------------------------------------------------------------

def boat(long=None, deep=None, high=None, lean=cm(1.25), over=True, seed=1, name="Boat"):
    """A paper food tray: 18.5 x 13 cm at its rim and 6 cm high. lean: how much narrower it is at its bottom, on each side. over: whether it lies on its face, so that one can stand on its bottom."""
    a, b, c = size("paper boat")
    long, deep, high = long or a, deep or b, high or c
    rng = random.Random(seed)
    print_, plain = boat_paper(), boat_paper(True)
    bulge = [rng.uniform(-0.035, 0.02) for _ in range(4)]
    slope = math.hypot(high, lean)
    corners = [(1, -1), (1, 1), (-1, 1), (-1, -1)]
    sides = [(3, 0, long, (0, -1)), (0, 1, deep, (1, 0)), (1, 2, long, (0, 1)), (2, 3, deep, (-1, 0))]
    start = np.cumsum([0] + [q[2] for q in sides])

    def wall(k, s, t, off=0.0):
        """On side k: s along it, t from its bottom to its rim."""
        i, j, w, out = sides[k]
        hx, hy = long / 2 - lean * (1 - t), deep / 2 - lean * (1 - t)
        x = corners[i][0] * hx + (corners[j][0] * hx - corners[i][0] * hx) * s
        y = corners[i][1] * hy + (corners[j][1] * hy - corners[i][1] * hy) * s
        soft = math.sin(math.pi * s)
        q = bulge[k] * soft * (0.3 + t) + 0.012 * noise.noise(Vector((s * w * 1.6, t * 2, seed * 5 + k))) * soft + off
        return x + out[0] * q, y + out[1] * q, high * t

    def printed(k, s, t):
        w = sides[k][2]
        return start[k] + lean * (1 - t) + (w - 2 * lean * (1 - t)) * s + seed * 0.37, t * slope
    patches = [(lambda s, t, k=k: wall(k, s, t), lambda s, t, k=k: printed(k, s, t), 20, 6) for k in range(4)]
    bx, by = long / 2 - lean, deep / 2 - lean
    flat = lambda s, t: 0.010 * (noise.noise(Vector((s * 3, t * 3, seed))) - 1) * min(1, 12 * min(s, 1 - s, t, 1 - t)) if min(s, 1 - s, t, 1 - t) > 0 else 0.0
    patches.append((lambda s, t: ((2 * s - 1) * bx, (2 * t - 1) * by, -flat(s, t)), lambda s, t: (lean + 2 * bx * s + seed * 0.37, (t - 1) * 2 * by), 20, 14))
    out = [skin(patches, [print_, plain], name, 0.012, 30, (0, 0, high * 0.6))]
    # Where it was folded and glued: the ends of the long sides go around the corner.
    for k in (1, 3):
        for m in (0, 1):
            wide = rng.uniform(0.48, 0.56)
            s = lambda s_, t, m=m, wide=wide: (lambda q: q if m == 0 else 1 - q)((0.002 + s_ * (wide * (0.55 + 0.45 * t))) / sides[k][2])
            out.append(skin([(lambda s_, t, k=k, s=s: wall(k, s(s_, t), 0.03 + 0.965 * t, 0.014 * min(1, s_ * 12) + 0.006 * s_ * t), lambda s_, t, m=m: (s_ * wide + 5.1 + m, t * slope + 0.11), 8, 6)], [print_, plain], "GluedFlap", 0.011, 60, (0, 0, high / 2)))
    if over:
        at(out, 0, 0, high, tilt=180)
    return out


def _nested(seed, turn=0.0):
    """Two trays, one over the other, as high as one."""
    a, b, c = size("paper boat")
    return at(boat(a - 0.05, b - 0.05, c - 0.10, seed=seed + 20) + at(boat(a - 0.03, b - 0.03, c - 0.13, seed=seed), 0, 0, 0.13, turn=0.5), turn=turn)


def _places():
    """Where the trays of the deck stand, from left to right: (middle, turned crosswise). Together they are as long as the block."""
    a, b, _ = size("paper boat")
    x, out = -6.5 + 0.01, []
    for long in (True, False, True, False):
        w = a if long else b
        out.append((x + w / 2 + (13 - 0.02 - 2 * (a + b)) / 3 * len(out), long))
        x += w
    return out


def tray_deck():
    """Paper trays on their faces, lengthwise and crosswise by turns, and two rows deep. 65 cm long."""
    a, b, _ = size("paper boat")
    out = []
    for i, (x, long) in enumerate(_places()):
        if long:
            out += at(_nested(i + 1) if i == 2 else boat(seed=i + 1), x, b / 2, 0)
            out += at(boat(seed=i + 11) if i == 2 else _nested(i + 11), x + 0.04, b * 1.5 + 0.03, 0)
        else:
            out += at(_nested(i + 1, 90) if i == 1 else boat(seed=i + 1), x, a / 2, 0, turn=0 if i == 1 else 90)
    return out


def napkin_ramp(run=3.2, rise=DECK, d=1.6):
    """A paper napkin folded to a strip of 17 x 8 cm, leaning on the first tray, its end bent over the edge of it."""
    rng, soft, out, leaves, t = random.Random(6), tissue(), [], 5, 0.021
    lip = 0.50

    def top(x):
        """The line heroes walk up, from the table to the tray."""
        return rise * (x + run / 2) / run if x < run / 2 else rise
    for n in range(leaves):
        # Every leaf is one sheet, folded along the front. The upper ones are longer at the foot, the lower ones end below the edge of the tray.
        x0, x1 = -run / 2 + 0.02 + n * 0.075, run / 2 + (lip if n == 0 else 0.10 - 0.02 * n if n < 2 else -0.02 * n)
        down, r = n * 2.25 * t, t * 0.95
        seed = rng.uniform(0, 50)

        def place(s, u, x0=x0, x1=x1, down=down, seed=seed, n=n):
            x = x0 + (x1 - x0) * s
            front = -d / 2 + 0.018 + 0.030 * (noise.noise(Vector((x * 0.9, seed, 0))) + 0.5) + 0.012 * n * (n % 2)
            back = d / 2 - 0.02
            if u < 0.44:
                y, h = back + (front + r - back) * (u / 0.44), 0.0
            elif u < 0.56:
                q = (u - 0.44) / 0.12 * math.pi
                y, h = front + r - math.sin(q) * r, -r + math.cos(q) * r
            else:
                y, h = front + r + (back - front - r) * ((u - 0.56) / 0.44), -2 * r
            wave = 0.010 * noise.noise(Vector((x * 1.4, y * 1.4, seed))) if n else 0.005 * noise.noise(Vector((x * 1.4, y * 1.2, seed)))
            z = top(x) + 0.008 - down + h + wave
            curl = 0.05 * max(0, 1 - (x - x0) / 0.25) ** 2 * max(0, (-y - 0.45) / 0.35) if n == 0 else 0
            return x, y, max(z, 0.003 + (leaves - n) * 0.005 + h * 0.1) + curl
        out.append(skin([(place, lambda s, u, x0=x0, x1=x1: ((x1 - x0) * s * 1.07, 1.6 * u / 0.44 if u < 0.5 else 1.6 * (1 - u) / 0.44), 60, 36)], [soft], "Napkin", 0.006, 80))
    return out


# ---- bottles -----------------------------------------------------------------------------------------------------------

RED, YELLOW = "#c3150f", "#eeb00d"


def _bottle(color, seed=1, lie=False, tape=None):
    """A squeeze bottle of 6 x 18.5 cm standing up. lie: a little flattened at +Y, where somebody will stand when it lies on its side."""
    w, high = size("squeeze bottle")
    cap_w, cap_h = real_size("squeeze cap")
    tip_w, tip_h = real_size("nozzle")
    r, soft, rng = w / 2, squeezy(color, lie), random.Random(seed)
    foot = high - cap_h - tip_h
    body = cubby.soft([(0, 0.05, 0), (r * 0.72, 0.05, 0.03), (r * 0.80, 0.0, 0.03), (r, 0.0, 0.13), (r, foot * 0.5, 0), (r, foot, 0.20), (r * 0.80, foot + 0.045, 0.03), (r * 0.80, foot + 0.12, 0)], 8)
    fine = [body[0]]
    for p, q in zip(body, body[1:]):  # Long pieces get more rings, for the dents.
        n = max(1, int(abs(q[1] - p[1]) / 0.10))
        fine += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(1, n + 1)]
    o = lathe(fine, soft, sides=96, name="Bottle")
    for v in o.data.vertices:
        p = v.co
        k = max(0, math.sin(math.pi * min(1, max(0, p.z / foot))))
        # It was squeezed for years.
        q = 1 - 0.035 * k * max(0, noise.noise(Vector((p.x * 0.9, p.y * 0.9, p.z * 0.6 + seed * 7)))) * (1 if not lie else 0.6)
        p.x, p.y = p.x * q, p.y * q
    out = [o]
    z = foot + 0.035
    n, rings = 168, []
    cr = cap_w / 2
    for h, k, rib in ((0, 0.985, 0), (0.012, 1.0, 1), (cap_h - 0.10, 0.985, 1), (cap_h - 0.07, 0.965, 0.2), (cap_h - 0.055, 0.93, 0), (cap_h - 0.05, 0.60, 0), (cap_h - 0.045, 0.50, 0)):
        rings.append([(math.cos(a) * cr * k * (1 - 0.028 * rib * (math.cos(a * 42) > 0.2)), math.sin(a) * cr * k * (1 - 0.028 * rib * (math.cos(a * 42) > 0.2)), z + h) for a in np.linspace(0, TAU, n, endpoint=False)])
    cap = cubby.loft(rings, soft, (False, True), "Cap")
    out.append(cap)
    t, tr = z + cap_h - 0.05, tip_w / 2
    hole = 0.045
    cone = cubby.soft([(tr * 1.12, t, 0), (tr * 1.12, t + 0.05, 0.02), (tr * 0.92, t + 0.065, 0.03), (hole + 0.030, high - 0.02, 0.02), (hole + 0.028, high, 0.006), (hole, high, 0.006), (hole * 0.9, high - 0.12, 0), (0, high - 0.13, 0)], 4)
    out.append(lathe(cone, soft, sides=48, name="Nozzle"))
    wet = sauce("#9c1409" if color == RED else "#d39a0b")
    out.append(lathe([(0, high - 0.035), (hole * 0.98, high - 0.03)], wet, sides=24, name="Inside"))
    # Dried sauce around the nozzle and a run down the cap.
    for i in range(9):
        a, q = rng.uniform(0, TAU), rng.uniform(0.0, 1.0) ** 1.6
        h = high - 0.03 - q * tip_h * 0.8
        k = hole + 0.030 + (tr * 0.92 - hole - 0.03) * (high - h) / (tip_h - 0.06)
        b = rooms_ball((0, 0, 0), (rng.uniform(0.018, 0.045), rng.uniform(0.018, 0.035), 0.014), wet)
        way = Vector((math.cos(a), math.sin(a), 0.28))
        b.matrix_world = Matrix.Translation((math.cos(a) * k, math.sin(a) * k, h)) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()
        out.append(b)
    if tape:
        tw, th = cm(6.6), cm(2.5)
        edge = [rng.uniform(-0.02, 0.02) for _ in range(9)]

        def on(x, y):
            a = -math.pi / 2 + x / r
            u = abs(x) > tw / 2 - 1e-6
            jag = (0.025 * (1 if int(round((y / th + 0.5) * 8)) % 2 else -1) / r) if u else 0  # Torn off, not cut.
            return math.cos(a + jag) * (r + 0.006), math.sin(a + jag) * (r + 0.006), foot * 0.56 + y + 0.03 * x
        out.append(label(tw, th, drawn(tape, 0.75, "Matte"), on, 26, 8, "Tape"))
    return out


def rooms_ball(where, radii, mat, sides=16):
    return fountain.rooms.ball(where, radii, mat, sides)


def lying_bottle(color, left, seed):
    """On its side along X, 18.5 cm long and 6 cm high, its nozzle to the left or to the right, with a drip at the tip."""
    w, high = size("squeeze bottle")
    out = solidly(_bottle(color, seed, True))
    k = -1 if left else 1
    for o in out:
        for v in o.data.vertices:
            x, y, z = v.co
            r = math.hypot(x, y)
            if r > 1e-6 and o.name.startswith(("Bottle", "Cap")):
                up = y / r  # Broader at the top than a circle, and as high as the rules have it.
                y = r * (abs(up) ** (0.62 if up > 0 else 0.82)) * (1 if up > 0 else -1)
            v.co = (k * (z - high / 2), k * x, y + w / 2)
        o.data.update()
    wet = sauce("#9c1409" if color == RED else "#d39a0b")
    tip = k * (high / 2)
    drop = [(0, -0.13), (0.028, -0.125), (0.046, -0.10), (0.050, -0.07), (0.040, -0.03), (0.026, 0.01), (0.014, 0.04), (0, 0.05)]
    out += at([lathe(drop, wet, sides=24, name="Drip")], tip + k * 0.004, 0, w / 2 - 0.05)
    return out


# ---- jello -------------------------------------------------------------------------------------------------------------

def _syrup(w, d, mat, seed):
    """The little puddle a jello stands in."""
    a = np.linspace(0, TAU, 150, endpoint=False)
    sup = lambda q: (abs(math.cos(q)) ** 4 + abs(math.sin(q)) ** 4) ** -0.25
    ring = [(math.cos(q) * w / 2 * sup(q) * (1.06 + 0.06 * noise.noise(Vector((math.cos(q) * 1.5, math.sin(q) * 1.5, seed)))), math.sin(q) * d / 2 * sup(q) * (1.06 + 0.07 * noise.noise(Vector((math.cos(q) * 1.5, math.sin(q) * 1.5, seed + 4))))) for q in a]
    return [art._drop(ring, 0.035, mat, 0.06, 0.0)[0]]


def _bubbles(places):
    """Air in it, close under the surface."""
    m = Mat("JellyAir", "#ffffff", "Gloss", 0.0)
    m.b.inputs["Transmission Weight"].default_value, m.b.inputs["IOR"].default_value = 1.0, 0.75
    return [rooms_ball(p, (r, r, r * 0.9), m, 18) for p, r in places]


def jello_red():
    """Cherry, from a mould with flutes: 7.5 x 7 cm and 4 cm high."""
    w, d, h, m = 1.50, 1.40, 0.80, jelly("#f5180e", "#ff3018", 4.4)
    flutes, n, rings = 12, 264, []

    def ring(t, inset, z, deep):
        out = []
        for a in np.linspace(0, TAU, n, endpoint=False):
            q = (abs(math.cos(a)) ** 3.2 + abs(math.sin(a)) ** 3.2) ** (-1 / 3.2)
            lobe = abs(math.cos(a * flutes / 2)) ** 0.75  # Round columns with a narrow groove between them.
            k = q * (1 - deep * (1 - lobe))
            wob = 1 + 0.010 * noise.noise(Vector((math.cos(a) * 1.5, math.sin(a) * 1.5, t * 2)))
            out.append((math.cos(a) * (w / 2 - inset) * k * wob + 0.015 * t, math.sin(a) * (d / 2 - inset) * k * wob, z))
        return out
    for t in np.linspace(0, 1, 18):  # Widest just above the plate, where its own weight pushes it out.
        rings.append(ring(t, 0.012 + 0.165 * t ** 1.15 + 0.030 * (1 - min(1, t / 0.08)), 0.004 + t * (h - 0.13), 0.145 - 0.02 * t))
    for q in np.linspace(0.15, math.pi / 2, 9):
        rings.append(ring(1, 0.177 + 0.125 * (1 - math.cos(q)), h - 0.126 + 0.118 * math.sin(q), 0.125 * (1 - 0.35 * q)))
    for k, z in ((0.36, -0.004), (0.44, -0.018), (0.55, -0.026), (0.68, -0.028)):
        rings.append(ring(1, k, h - 0.008 + z, 0.05))
    rings.append([(0.015 + math.cos(a) * 0.01, math.sin(a) * 0.01, h - 0.036) for a in np.linspace(0, TAU, n, endpoint=False)])
    body = cubby.loft(rings, m, (True, True), "Jello", False)
    rng = random.Random(4)
    air = []
    for _ in range(16):
        a, z = rng.uniform(0, TAU), rng.uniform(0.12, 0.62)
        q = (abs(math.cos(a)) ** 3.2 + abs(math.sin(a)) ** 3.2) ** (-1 / 3.2) * rng.uniform(0.55, 0.74)
        air.append(((math.cos(a) * 0.68 * q, math.sin(a) * 0.62 * q, z), rng.choice((0.012, 0.018, 0.028))))
    return [body] + _bubbles(air) + _syrup(w - 0.05, d - 0.05, jelly("#f5180e", "#ff3018", 26.0), 2)


def jello_lime():
    """Lime, a cut cube that has begun to slump: 7.5 x 7 cm and 4 cm high."""
    w, d, h, m = 1.50, 1.40, 0.80, jelly("#a2ee12", "#b4ff28", 3.0)
    n = 24

    def ring(iw, id_, r, z, t):
        out = []
        for x, y in cubby.rounded(w - 2 * iw, d - 2 * id_, r, n // 2):
            p = Vector((x, y, z))
            s = 0.020 * noise.noise(p * 1.9 + Vector((3, 0, 0)))
            out.append((x * (1 + s) + 0.045 * t + 0.02 * noise.noise(Vector((z * 3, 1, 0))), y * (1 + s) - 0.02 * t, z + (0.024 * noise.noise(Vector((x * 1.3, y * 1.3, 9))) - 0.030 * max(0, x) * t - 0.012) * t))
        return out
    rings = []
    for t in np.linspace(0, 1, 20):
        inset = 0.006 + 0.20 * t ** 0.85 - 0.045 * math.sin(math.pi * min(1, t * 1.9)) * (t < 0.53) + 0.028 * (1 - min(1, t / 0.07))
        rings.append(ring(max(0, inset), max(0, inset * 0.94), 0.17 - 0.03 * t, 0.004 + t * (h - 0.11), t))
    for q in np.linspace(0.15, math.pi / 2, 9):
        c = 0.10 * (1 - math.cos(q))
        rings.append(ring(0.206 + c, 0.194 + c, 0.14, h - 0.106 + 0.106 * math.sin(q), 1))
    for k in (0.36, 0.46, 0.58, 0.668):
        rings.append(ring(k, k * 0.98, 0.10 * (0.75 - k), h - 0.012 * (k > 0.4), 1))
    body = cubby.loft(rings, m, (True, True), "Jello", False)
    rng, air = random.Random(9), []
    for _ in range(18):
        s, z = rng.choice((-1, 1)), rng.uniform(0.12, 0.66)
        far = 0.66 - 0.18 * z
        x, y = (rng.uniform(-far, far) * 0.9, -far * 0.90) if rng.random() < 0.6 else (s * far * 0.92, rng.uniform(-far, far) * 0.8)
        air.append(((x + 0.02, y, z), rng.choice((0.012, 0.018, 0.026, 0.034))))
    return [body] + _bubbles(air) + _syrup(w - 0.06, d - 0.06, jelly("#a2ee12", "#b4ff28", 18.0), 7)


# ---- the crates --------------------------------------------------------------------------------------------------------

def lattice(w, d, r, holes, z, thick, mat, name="Lattice"):
    """A plate with round corners and rows of square holes. holes: (x, y, wide, deep), from its middle."""
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution = "2D", "BOTH", thick / 2 - 0.012, 0.012, 1

    def ring(points):
        s = c.splines.new("POLY")
        s.points.add(len(points) - 1)
        for p, q in zip(s.points, points):
            p.co = (*q, 0, 1)
        s.use_cyclic_u = True
    ring(art.rounded(w, d, r, 8))
    for x, y, a, b in holes:
        ring([(x + p, y + q) for p, q in art.rounded(a, b, cm(1.45) if a > 1.5 else cm(0.35), 8 if a > 1.5 else 2)])
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    o.location = (0, 0, z - thick / 2)
    return kit._finish(kit.to_mesh(o), mat, 0, 1, smooth=False)


def _panel_holes(w, h):
    """The openings in the side of a crate, from its lower left corner, as (x, z, wide, high): a lattice, a plate for the name in the middle and a slot for the hand near the rim."""
    out, step = [], cm(3.15)
    nx = int((w - cm(5)) / step)
    x0 = (w - nx * step) / 2 + step / 2
    for j in range(7):
        z = cm(4.1) + j * step
        for i in range(nx):
            x = x0 + i * step
            name, hand = 2 <= j <= 3 and 1 <= i < nx - 1, j >= 6 and 2 <= i < nx - 2
            if not name and not hand:
                out.append((x, z, step - cm(0.75), step - cm(0.75)))
    return out + [(w / 2, cm(23.2), cm(10.5), cm(3.0))]


def crate(over=True, deep=None, seed=1, color="#2e62a8", name=True):
    """A milk crate of 33 x 33 x 28 cm. over: it stands on its head, and its bottom with the lattice is on top, at Z = 0. Else it stands on Z = 0. Its front is at Y = 0."""
    w, d, h = size("milk crate")
    full, d = d, deep or d
    m, out, t = crate_plastic(color), [], cm(0.9)
    # The bottom: a broad frame, a lattice, a cross of stronger bars and a round plate in the middle.
    step, n = cm(2.9), 10
    x0 = (w - n * step) / 2 + step / 2
    holes = []
    for i in range(n):
        for j in range(n):
            x, y = x0 + i * step, x0 + j * step
            if math.hypot(x - w / 2, y - w / 2) < cm(4.6) or y > d - cm(1.5):
                continue
            holes.append((x - w / 2, y - d / 2, step - cm(0.72), step - cm(0.72)))
    floor = at([lattice(w - 0.06, d - 0.06, cm(1.4), holes, 0.0, cm(0.7), m, "CrateFloor")], w / 2, d / 2, 0)
    for i in range(1, n):  # Each bar is a thin wall that goes down a little.
        q = (w - n * step) / 2 + i * step
        thick = cm(0.45) if i != n // 2 else cm(0.9)
        floor.append(soft_box(q - thick / 2, q + thick / 2, 0.1, d - 0.1, -cm(1.7), -cm(0.5), m, 0.01, 1, "Rib"))
        if q < d - 0.1:
            floor.append(soft_box(0.1, w - 0.1, q - thick / 2, q + thick / 2, -cm(1.7), -cm(0.5), m, 0.01, 1, "Rib"))
    if deep is None:
        floor.append(at([lathe(cubby.soft([(cm(3.95), -0.03, 0), (cm(3.9), 0.016, 0.01), (cm(3.6), 0.016, 0.01), (cm(3.55), -0.03, 0)], 3), m, sides=72, name="Ring")], w / 2, d / 2, 0)[0])
        floor.append(at([text("16 QT", cm(1.9), m, (0, 0, 0.0), "top", "Arial Rounded Bold.ttf", 0.016)], w / 2, d / 2, 0.0)[0])
    # Four sides between round corner posts.
    hole = _panel_holes(w, h)
    sides = [((w / 2, 0.03, 0), 0, w), ((0.03, d / 2, 0), -90, d), ((w - 0.03, d / 2, 0), 90, d)] + ([((w / 2, d - 0.03, 0), 180, w)] if deep is None else [])
    walls = []
    for (x, y, _), turn, wide in sides:
        cut = [(a - w / 2, b - h / 2, p, q) for a, b, p, q in hole] if abs(wide - w) < 1e-6 else [(a - wide / 2, b - h / 2, p, q) for a, b, p, q in hole if a + p / 2 < wide - 0.1]
        o = lattice(wide - 0.1, h - 0.04, 0.05, cut, 0.0, cm(0.55), m, "CrateWall")
        plate_ = [o]
        # A raised rim along the top and the foot, and the name.
        for z, high in ((h / 2 - cm(1.0), cm(2.0)), (-h / 2 + cm(1.1), cm(2.2)), (h / 2 - cm(7.0), cm(0.8))):
            plate_.append(soft_box(-wide / 2 + 0.05, wide / 2 - 0.05, z - high / 2, z + high / 2, -0.01, 0.052, m, 0.02, 2, "Rim"))
        at(plate_, tilt=90)
        if name and abs(wide - w) < 1e-6 and turn == 0:
            white = Mat("CratePrint", "#e9e7dd", "Satin", 0.55)
            white.paint(_mix(white, span(white, white.noise((1, 1, 1), 7, 7, 0.75), 0.60, 0.66), "#e9e7dd", shade(color, 0.05)))
            z = cm(4.1) + 2.5 * cm(3.15) - h / 2
            plate_ += [text("WIGGLE CREEK", cm(2.35), white, (0, -0.062, z + cm(0.95)), "front", "Arial Rounded Bold.ttf", 0.012), text("DAIRY  /  RETURN THIS CRATE", cm(0.98), white, (0, -0.060, z - cm(1.55)), "front", "Arial Rounded Bold.ttf", 0.010)]
        walls += at(plate_, x, y, h / 2, turn)
    for cx, cy in ((cm(1.5), cm(1.5)), (w - cm(1.5), cm(1.5))) + (((cm(1.5), d - cm(1.5)), (w - cm(1.5), d - cm(1.5))) if deep is None else ()):
        walls.append(soft_box(cx - cm(1.5), cx + cm(1.5), cy - cm(1.5), cy + cm(1.5), 0.05, h, m, cm(1.1), 6, "Post"))
    if over:
        for o in walls:  # What was up is down, and the front stays in front.
            o.matrix_world = Matrix.Diagonal((1, 1, -1, 1)) @ o.matrix_world
        return floor + walls
    return at(floor, 0, 0, cm(1.7)) + walls


def crate_stack():
    """The crate heroes walk on, the one below it and one behind it, all on their heads. Its top is on Z = 0."""
    w, d, h = size("milk crate")
    out = at(crate(True, seed=1, name=False), 0, 0.0, 0)
    out += [soft_box(0.1, w - 0.1, 0.1, d - 0.1, -h - 0.1, -h - 0.02, dark("#131c2b"), 0, name="Dark")]
    out += at(crate(True, 9.4 - 0.6 - d - 0.66, 2, "#2b5c9e", False), 0.02, d + 0.06, 0)
    out += [soft_box(0.1, w - 0.1, d + 0.1, 9.4 + 0.6, -3.0, -2.9, dark("#131c2b"), 0, name="Dark")]
    return out


def standing_milk():
    """A closed half pint of milk, standing: 7 x 7 x 10 cm. It is the carton of level 2."""
    w, long, roof, seam = fountain.CARTON
    out = at(fountain.milk_carton(), (long + roof + seam) / 2, 0, -w / 2)  # Its bottom is at X = 0 now, and it lies along X.
    return at(out, 0, 0, 0, roll=-90)


def full_crate():
    """A crate full of milk for the whole school, standing as it should. Its front half is in front of the wall."""
    w, _, h = size("milk crate")
    out = crate(False, 3.1, 5, "#264d85")
    step = (w - 0.34) / 4
    rng = random.Random(3)
    one = kit.join(standing_milk(), "HalfPint")
    for layer in range(2):
        for i in range(4):
            o = bpy.data.objects.new("HalfPint", one.data)
            bpy.context.collection.objects.link(o)
            o.matrix_world = Matrix.Translation((0.17 + step * (i + 0.5), 0.12 + 0.75 + rng.uniform(0, 0.03), cm(1.8) + layer * 2.14)) @ Matrix.Rotation(math.radians(rng.uniform(-3, 3)), 4, "Z")
            out.append(o)
    bpy.data.objects.remove(one)
    return out + [soft_box(0.12, w - 0.12, 1.75, 1.85, 0.1, h - 0.7, dark("#1a2638"), 0, name="Dark")]


# ---- what stands behind the path ---------------------------------------------------------------------------------------

def napkin_box():
    """A steel napkin dispenser, 19 x 11 x 14.5 cm, with the next napkin hanging out of it."""
    w, d, h = real_size("napkin box")
    m, side, out = cafe.brushed("#c2beb5", "X", 0.24), cafe.brushed("#b3afa6", "Z", 0.28), []
    body = cubby.loft([[(x, y, z) for x, y in cubby.rounded(w - 2 * a, d - 2 * a, 0.16 - a * 0.5, 8)] for a, z in ((0.05, 0.06), (0.0, 0.10), (0.0, h - 0.14), (0.02, h - 0.06), (0.06, h - 0.015), (0.13, h))], side, (True, True), "Box")
    out.append(body)
    out.append(soft_box(-w / 2 + 0.1, w / 2 - 0.1, -d / 2 + 0.1, d / 2 - 0.1, 0, 0.07, dark("#24211e"), 0.02, 2, "Foot"))
    # The face is a plate with a round window, in which the napkins are pressed against it by a spring.
    face = -d / 2 - 0.035
    outline = art.rounded(w - 0.16, h - 0.22, 0.16, 8)
    hole = [(x, y - 0.10) for x, y in art.rounded(w - 1.05, h - 1.25, 0.34, 10)]
    plate_ = art.sheet(outline, [hole], 0, m, 0.045, "Face")
    b = plate_.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method = 0.014, 3, "ANGLE"
    out += at([plate_], 0, face, h / 2 + 0.01, tilt=90)
    soft = tissue()
    zc = h / 2 - 0.09
    pile = lambda y, seed: skin([(lambda s, t: ((s - 0.5) * (w - 0.7), y + 0.05 * noise.noise(Vector((s * 3, t * 3, seed))) + 0.07 * (2 * s - 1) ** 2, zc + (t - 0.5) * (h - 0.9)), lambda s, t: (s * 3, t * 1.6), 24, 12)], [soft], "Napkins", 0.006)
    out.append(pile(face + 0.15, 1))

    def hanging(s, t):
        """Somebody pulled at it and let go: it comes out of the window and hangs down in front."""
        x = (s - 0.5) * 1.75 * (1 - 0.10 * t) + 0.10 * t
        q = t * 1.55
        out_ = 0.16 + 0.30 * math.sin(min(1, t * 1.4) * math.pi * 0.62) + 0.05 * math.sin(s * 7 + 1) * t
        return x, face + 0.14 - out_, zc + 0.42 - q * (0.25 + 0.60 * t) + 0.05 * math.sin(s * 5) * (1 - t) + 0.02 * noise.noise(Vector((s * 4, t * 4, 0)))
    out.append(skin([(hanging, lambda s, t: (s * 1.75, t * 1.6), 30, 26)], [soft], "Napkin", 0.007))
    lw, lh = cm(7) * 0.93, cm(2.6) * 0.93
    out.append(label(lw, lh, drawn("table_dispenser", 0.4), lambda x, y: (x + 0.9, face - 0.048, h - 0.40 + y), 2, 2, "Sticker"))
    return at(out, turn=0)


def shaker(kind):
    """Salt or pepper in a glass with eight faces and a steel cap: 4.3 x 9.5 cm."""
    w, h = size("salt shaker")
    r, n, out = w / 2, 8, []
    facet = lambda q, k: [(math.cos(a) * q * (1 - k * (1 - math.cos(math.pi / n) / math.cos((a % (TAU / n)) - math.pi / n))) / 1.0, math.sin(a) * q * (1 - k * (1 - math.cos(math.pi / n) / math.cos((a % (TAU / n)) - math.pi / n)))) for a in np.linspace(0, TAU, 96, endpoint=False)]
    top = h - 0.48
    glass = clear_plastic()
    line = ((r * 0.90, 0.0, 0.6), (r, 0.03, 1), (r, 0.10, 1), (r * 0.80, top * 0.90, 1), (r * 0.74, top, 0.2))
    out.append(cubby.loft([[(x, y, z) for x, y in facet(q, k)] for q, z, k in line], glass, (True, False), "Glass"))
    full = 0.70 if kind == "salt" else 0.52
    grain = Mat("Grains" + kind, "#f7f5f0" if kind == "salt" else "#3c3229", "Matte", 0.9)
    if kind != "salt":
        grain.paint(grain.ramp(grain.noise((1, 1, 1), 46, 2), [(0.35, "#1d1815"), (0.5, "#4a3c2f"), (0.66, "#a08c6c")]))
    grain.bump(grain.noise((1, 1, 1), 50, 2), 0.6, 0.012)
    s = lambda z: 0.90 - 0.19 * z / top
    fill = [[(x, y, z + (0.05 * x if i == 3 else 0)) for x, y in facet(r * s(z), 1)] for i, z in enumerate((0.12, 0.14, top * full * 0.5, top * full))]
    out.append(cubby.loft(fill, grain, (True, True), "Grains"))
    chrome = steel("#c9c6be", 0.18)
    cap = cubby.soft([(r * 0.80, top - 0.02, 0), (r * 0.86, top - 0.02, 0.01), (r * 0.86, top + 0.20, 0.02), (r * 0.80, top + 0.23, 0.02), (r * 0.80, top + 0.27, 0.02), (r * 0.66, h - 0.05, 0.12), (r * 0.25, h, 0.1), (0, h + 0.005, 0)], 6)
    out.append(lathe(cap, chrome, sides=64, name="Cap"))
    hole = dark("#14110f")
    spots = [(0, 0)] + [(math.cos(a) * 0.13, math.sin(a) * 0.13) for a in np.linspace(0, TAU, 6 if kind == "salt" else 4, endpoint=False)]
    for x, y in spots:
        out += at([kit.cylinder(0.020, 0, 0.004, hole, sides=14, bevel=0)], x, y, h + 0.004 - 0.75 * (x * x + y * y))
    return out


def _bread(outline, z, thick, seed, whole):
    """A slice cut to this outline. whole: how many of its first edges still have their crust."""
    n = len(outline)
    rings = []
    mid = np.mean(outline, 0)
    for k, h in ((0.02, 0.0), (0.0, 0.025), (-0.012, thick * 0.5), (0.0, thick - 0.025), (0.02, thick)):
        rings.append([(p[0] + (mid[0] - p[0]) * k, p[1] + (mid[1] - p[1]) * k, z + h + 0.018 * noise.noise(Vector((p[0] * 2, p[1] * 2, seed)))) for p in outline])
    o = cubby.loft(rings, crumb_(), (True, True), "Bread")
    o.data.materials.append(crust().m)
    for f in o.data.polygons[:4 * n]:
        if f.index % n < whole:
            f.material_index = 1
    return o


def sandwich():
    """Half of a ham and cheese sandwich, cut across, with its cut side to the player and two bites gone at its right end. 14 cm long."""
    a, b, t = real_size("bread slice")
    a, b = a * 1.32, b * 0.62
    # Up over the two crusts, and back along the cut.
    line = [(-a / 2 + 0.06 + (a / 2 - 0.10) * s, -b / 2 + 0.05 + (b - 0.05) * s) for s in np.linspace(0, 1, 16)]
    line += [(0.06 + 0.61 * s, b / 2 - (b / 2 - 0.10) * s) for s in np.linspace(0.0, 1, 10)]
    whole = len(line) - 1
    for cx, cy, r, p, q in ((0.98, 0.05, 0.31, 172, 240), (1.05, -0.50, 0.34, 128, 192)):
        line += [(cx + math.cos(math.radians(g)) * r * (1 + 0.04 * math.sin(g * 0.45)), cy + math.sin(math.radians(g)) * r) for g in np.linspace(p, q, 14)[1:]]
    x0, y0 = line[-1]
    line += [(x0 + (-a / 2 + 0.05 - x0) * s, y0 + (-b / 2 - y0) * s + 0.008 * math.sin(s * 40)) for s in np.linspace(0.06, 0.98, 20)]
    out = [_bread(line, 0.0, t, 3, whole)]
    grow = lambda k, wave, seed: [(x * k + wave * noise.noise(Vector((x * 5, y * 5, seed))), y * k + wave * noise.noise(Vector((x * 5, y * 5, seed + 9)))) for x, y in line]

    def layer(k, wave, seed, z, thick, mat, name, drop):
        o = art.sheet(grow(k, wave, seed), [], z + thick, mat, thick, name)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.2], cuts=2)
        for v in bm.verts:
            far = max(abs(v.co.x) / (a * 0.5), abs(v.co.y) / (b * 0.45))
            v.co.z += drop * noise.noise(Vector((v.co.x * 4, v.co.y * 4, seed))) - 0.3 * max(0, far - 1.0)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = e.calc_face_angle(0) < math.radians(50)
        bm.to_mesh(o.data)
        bm.free()
        out.append(o)
    ham = Mat("Ham", "#d98a82", "Satin", 0.35)
    ham.paint(ham.ramp(ham.noise((1, 1, 2), 4, 4), [(0.35, "#c9706b"), (0.55, "#dd938a"), (0.8, "#edb9ac")]))
    ham.b.inputs["Subsurface Weight"].default_value, ham.b.inputs["Subsurface Radius"].default_value = 0.3, (0.06, 0.03, 0.02)
    cheese = Mat("Cheese", "#f0ae2c", "Satin", 0.33)
    cheese.b.inputs["Subsurface Weight"].default_value, cheese.b.inputs["Subsurface Radius"].default_value = 0.3, (0.08, 0.05, 0.01)
    leaf = Mat("Lettuce", "#76a838", "Satin", 0.38)
    leaf.paint(leaf.ramp(leaf.noise((1, 1, 1), 5, 5, 0.7), [(0.3, "#4f8423"), (0.55, "#7eb13e"), (0.8, "#bcd680")]))
    leaf.b.inputs["Subsurface Weight"].default_value, leaf.b.inputs["Subsurface Radius"].default_value = 0.3, (0.04, 0.08, 0.02)
    layer(1.05, 0.10, 4, t + 0.03, 0.018, leaf, "Lettuce", 0.07)
    layer(1.02, 0.05, 7, t + 0.075, 0.035, ham, "Ham", 0.03)
    layer(1.02, 0.06, 2, t + 0.125, 0.035, ham, "Ham", 0.03)
    layer(1.03, 0.015, 5, t + 0.175, 0.045, cheese, "Cheese", 0.02)
    out.append(_bread([(x * 0.985 + 0.01, y * 0.985) for x, y in line], t + 0.225, t, 8, whole))
    return out


def fry(rng, long=None):
    """One french fry along X, square and a little bent, 0.9 cm thick."""
    l, k = real_size("french fry")
    l = long or l * rng.uniform(0.75, 1.3)
    bend, n = rng.uniform(-0.10, 0.10), 12
    rings = []
    for i in range(n + 1):
        t = i / n
        r = k / 2 * (0.82 if i in (0, n) else 1) * (1 + 0.10 * math.sin(t * 9 + l))
        rings.append([((t - 0.5) * l, y * r / (k / 2) * 0.96 + bend * (1 - (2 * t - 1) ** 2), z * r / (k / 2) * 0.96) for y, z in cubby.rounded(k, k, k * 0.22, 3)])
    return [cubby.loft(rings, fried(), (True, True), "Fry", False)]


def boat_of_fries():
    """A paper tray the right way up, full of french fries, with some ketchup."""
    rng = random.Random(12)
    a, b, h = size("paper boat")
    out = boat(over=False, seed=31, lean=cm(2.0))
    low = Mat("FryShade", "#8f5c22", "Matte", 0.9)
    out.append(soft_box(-a / 2 + 0.48, a / 2 - 0.48, -b / 2 + 0.48, b / 2 - 0.48, 0.05, h * 0.52, low, 0.05, 2, "Fill"))
    for layer in range(4):
        for _ in range((15, 15, 12, 8)[layer]):
            s = 1 - layer * 0.14
            x, y = rng.uniform(-1.05, 1.05) * s, rng.uniform(-0.70, 0.70) * s
            out += at(fry(rng, rng.uniform(1.0, 1.7)), x, y, h * 0.62 + layer * 0.16 + rng.uniform(0, 0.08), rng.gauss(10, 38), rng.uniform(0, 90), rng.uniform(-16, 16))
    red = sauce("#a3150a")
    pile = rooms_ball((0, 0, 0), (0.46, 0.36, 0.15), red, 40)
    for v in pile.data.vertices:
        v.co *= 1 + 0.22 * noise.noise(v.co * 3.2)
    return out + at([pile], 0.55, -0.15, h * 0.62 + 0.62)


def boat_with_sandwich():
    """A paper tray with what somebody left of a sandwich, on a napkin."""
    out = boat(over=False, seed=44, lean=cm(2.0))

    def rumpled(s, t):
        x, y = (s - 0.5) * 2.9, (t - 0.5) * 1.95
        far = max(abs(x) / 1.45, abs(y) / 0.97)
        return x, y, 0.70 + 0.16 * noise.noise(Vector((x * 1.9, y * 1.9, 3))) + 0.10 * abs(noise.noise(Vector((x * 4, y * 4, 8)))) - 0.30 * max(0, far - 0.62)
    out.append(skin([(rumpled, lambda s, t: (s * 2.9, t * 1.95), 70, 50)], [tissue()], "Napkin", 0.006))
    crumbs_ = bits([((random.Random(i).uniform(-1.1, 1.2), random.Random(i + 50).uniform(-0.8, -0.3), 0.90), 0.025) for i in range(26)], crumb_(), "Crumbs", 2)
    return out + [crumbs_] + at(sandwich(), 0.0, -0.05, 0.86, turn=-5, tilt=7)


def cookie():
    """A chocolate chip cookie of 7.5 cm with a bite gone, and a smaller piece next to it, on an unfolded napkin."""
    rng, r = random.Random(7), cm(3.75)
    dough = Mat("Cookie", "#b97d3f", "Matte", 0.75)
    dough.paint(dough.ramp(dough.noise((1, 1, 1), 4, 6, 0.7), [(0.28, "#8e5524"), (0.48, "#bb8041"), (0.72, "#d6a663")]))
    dough.bump(dough.noise((1, 1, 1), 5, 5, 0.7), 0.6, 0.05)
    dough.bump(dough.noise((1, 1, 1), 26, 4, 0.7), 0.5, 0.012)
    chip = Mat("Chocolate", "#35190f", "Satin", 0.35).mottle(0.15, 9)
    out = []
    soft = tissue()
    w = cm(12.5)
    out.append(skin([(lambda s, t: ((s - 0.5) * w, (t - 0.5) * w * 0.9, 0.012 + 0.05 * abs(noise.noise(Vector((s * 2.5, t * 2.5, 5)))) + 0.035 * abs(s - 0.5) * (abs(s - 0.5) < 0.02) + 0.20 * max(0, s + t - 1.72) ** 1.3), lambda s, t: (s * w, t * 1.6), 50, 40)], [soft], "Napkin", 0.006))

    def one(r, bites, seed):
        rings = []
        angles = np.linspace(0, TAU, 110, endpoint=False)
        edge = []
        for a in angles:
            k = r * (1 + 0.05 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, seed))))
            for ba, far, br in bites:  # How far one gets before the bite begins.
                bx, by = math.cos(ba) * far - 0, math.sin(ba) * far
                along = math.cos(a) * bx + math.sin(a) * by
                off = along * along - (bx * bx + by * by - br * br)
                if along > 0 and off > 0:
                    k = min(k, along - math.sqrt(off))
            edge.append(k)
        for q, z in ((0.93, 0.0), (0.985, 0.03), (1.0, 0.08), (0.975, 0.13), (0.90, 0.165), (0.75, 0.19), (0.5, 0.20), (0.25, 0.205), (0.02, 0.21)):
            rings.append([(math.cos(a) * k * q, math.sin(a) * k * q, z + 0.035 * noise.noise(Vector((math.cos(a) * k * q * 3, math.sin(a) * k * q * 3, seed))) * (z > 0.1)) for a, k in zip(angles, edge)])
        got = [cubby.loft(rings, dough, (True, True), "Cookie", False)]
        for _ in range(int(26 * r / 0.75)):
            a, q = rng.uniform(0, TAU), math.sqrt(rng.random()) * 0.88
            k = float(np.interp(a, angles, edge, period=TAU)) * q
            got += at([rooms_ball((0, 0, 0), (rng.uniform(0.045, 0.085), rng.uniform(0.04, 0.07), 0.045), chip, 12)], math.cos(a) * k, math.sin(a) * k, 0.195 - 0.05 * max(0, q - 0.7) * 3, rng.uniform(0, 180), rng.uniform(-15, 15))
        return got
    out += at(one(r, ((-0.5, 0.86, 0.26), (0.10, 0.90, 0.25)), 2), -0.12, 0.05, 0.075, turn=10, tilt=3)
    lie = [((rng.uniform(0.5, 1.15), rng.uniform(-0.6, 0.25), 0.07), rng.choice((0.02, 0.03, 0.045))) for _ in range(22)]
    return out + [bits(lie, dough, "Crumbs", 4)]


def paper_bag():
    """A brown lunch bag, 13 x 8 x 27 cm, its top rolled down once, with a name on it."""
    w, d, h = real_size("lunch bag")
    h -= 0.7
    m = Photo("BagPaper", "white_plaster_02", "#b98a58", 2.6, 0.35, 0.05, 1.25, tones=0.06)
    fibre = m.noise((7, 7, 0.8), 9, 4, 0.7)
    m.bump(fibre, 0.10, 0.004)
    t = m.node("ShaderNodeTexImage", extension="EXTEND")
    t.image = bpy.data.images.load(str(DRAWINGS / "table_bag.jpg"), check_existing=True)
    m.link(m.node("ShaderNodeUVMap", uv_map="Print").outputs[0], t.inputs[0])
    bw = m.node("ShaderNodeRGBToBW")
    m.link(t.outputs[0], bw.inputs[0])
    m.paint(_mix(m, span(m, bw.outputs[0], 0.75, 0.35, 0.0, 0.92), m.shade, "#1b1a1f"))
    rng = random.Random(3)
    folds = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.7, 0.7))).normalized(), rng.uniform(-1.6, 1.6), rng.uniform(0.02, 0.05)) for _ in range(18)]

    def rumple(x, y, z, way):
        """Paper breaks along straight lines."""
        p = Vector((x, y * 1.3, z - h / 2))
        q = sum(c * (1 - min(1, abs(p.dot(n) - a) / 0.55)) * (1 if i % 2 else -1) for i, (n, a, c) in enumerate(folds))
        k = q * min(1, z / 0.5) + 0.04 * noise.noise(Vector((x * 1.1, y, z * 1.1))) * min(1, z)
        return x + way[0] * k, y + way[1] * k, z

    def side(k, s, t):
        z = h * t
        pinch = max(0, (t - 0.35) / 0.65) ** 1.5  # It is pressed flat towards its top.
        hx, hy = w / 2, d / 2 * (1 - 0.86 * pinch)
        if k in (0, 2):
            m_ = -1 if k == 0 else 1
            return rumple((s * 2 - 1) * hx * -m_, m_ * hy, z, (0, m_))
        m_ = 1 if k == 1 else -1
        gusset = 1 - abs(2 * s - 1)  # The narrow sides fold inwards.
        return rumple(m_ * (hx - gusset * 0.55 * pinch), (s * 2 - 1) * hy * m_, z, (m_ * 0.4, 0))
    pu, pv = cm(11), cm(7)
    uv = lambda k: (lambda s, t: (((s - 0.5) * w + 0.05) / pu + 0.5, (t * h - 1.55) / pv + 0.5)) if k == 0 else (lambda s, t: (0.0, 0.0))
    out = [skin([(lambda s, t, k=k: side(k, s, t), uv(k), 46, 60) for k in range(4)], [m], "Bag", 0.012, 22, (0, 0, h / 2))]
    # The roll at its top.
    n, rings = 10, []
    for i in range(41):
        x = (i / 40 - 0.5) * (w + 0.03)
        ry, rz = 0.13 + 0.012 * math.sin(x * 5), 0.33 + 0.02 * math.sin(x * 3 + 1)
        rings.append([(x, math.cos(q) * ry + 0.02 * noise.noise(Vector((x * 2, q, 3))), h + 0.02 + math.sin(q) * rz + 0.03 * noise.noise(Vector((x * 1.5, 0, 7)))) for q in np.linspace(0, TAU, 20, endpoint=False)])
    roll = cubby.loft(rings, m, (True, True), "Roll", False)
    layer = roll.data.uv_layers.new(name="Print")
    for l in layer.data:
        l.uv = (0, 0)
    return out + [roll]


def open_milk():
    """A half pint on its side, its top pulled wide open and to the right, and the last of the milk running out of it. Its bottom is at the left."""
    w, long, roof, seam = fountain.CARTON
    h, high = w / 2, roof + seam
    dent = lambda p: p + Vector((0, 0.03 * noise.noise(p * 1.4 + Vector((2, 0, 0))), 0.0))
    out = fountain._carton_body(dent)

    def side(k, s, t):
        """The four pieces of the roof, unfolded: they stand on around the opening and lean outwards a little. The upper one remembers its fold."""
        q, x = (1 - 2 * s) * h, long + high * t * (0.97 if k % 2 else 1.0)
        open_ = 0.10 * t + 0.03 * math.sin(s * math.pi) * t
        fold = -0.30 * max(0, 1 - abs(2 * s - 1) * 1.3) * math.sin(t * math.pi * 0.62) if k == 0 else 0.0
        far, across = h + open_ + fold, q * (1 + open_ / h)
        y, z = {0: (across, far), 1: (-far, across), 2: (-across, -far), 3: (far, -across)}[k]
        return x, y, max(z, -h + 0.004) + (0.05 * noise.noise(Vector((x * 2, y * 2, z * 2 + k))) * t if k != 2 else 0)
    for k, way in enumerate(((0, 0, 1), (0, -1, 0), (0, 0, -1), (0, 1, 0))):
        out.append(fountain._panel(lambda s, t, k=k: side(k, s, t), k, 6.2, 11.4, 18, 14, dent, way))
    for o in out:
        m = o.modifiers.new("Thick", "SOLIDIFY")
        m.thickness, m.offset, m.material_offset, m.material_offset_rim = 0.012, -1, 1, 1  # Plain board inside.
        o.data.materials.append(Mat("MilkInside", "#e9e5da", "Satin", 0.4).m)
    out = at(out, 0, 0, h + 0.012)
    # What is left in it, and what ran out onto the table.
    a = long + high - 0.05
    ring = [(0.10, 0.60), (a * 0.5, 0.62), (a, 0.62), (a + 0.30, 0.66), (a + 0.58, 0.46), (a + 0.92, 0.42), (a + 1.02, 0.10), (a + 0.80, -0.16), (a + 0.88, -0.50), (a + 0.60, -0.70), (a + 0.30, -0.58), (a, -0.62), (a * 0.5, -0.62), (0.10, -0.60)]
    return out + at([art._drop(art.smooth(np.array(ring), 8, True), 0.060, milk(), 0.09, 0.2)[0]], 0, 0, 0.026)


def lunch_apple():
    return at(fountain.apple(), 0, 0, size("apple")[0] / 2 * 0.93, turn=-20)


# ---- what lies in front ------------------------------------------------------------------------------------------------

@cached
def cutlery():
    """Stainless steel that went through the dishwasher a thousand times."""
    m = Mat("Cutlery", "#cbc8c0", "Metal", 0.16)
    m.link(span(m, m.noise((1, 1, 1), 3, 6, 0.7), 0.3, 0.7, 0.10, 0.28), m.b.inputs["Roughness"])
    m.bump(m.noise((0.6, 14, 1), 7, 4, 0.7), 0.04, 0.004)
    return art.gleam(m, 0.5, soft=0.12)


def fork():
    """A steel fork of 19 cm along X, its tines to the right and down."""
    l, w = size("fork")
    m, out = cutlery(), []
    line = ((0.0, 0.06, 0.05), (0.02, 0.10, 0.055), (0.10, 0.145, 0.055), (0.30, 0.125, 0.07), (0.46, 0.065, 0.11), (0.62, 0.052, 0.16), (0.68, 0.075, 0.155), (0.73, 0.17, 0.12), (0.77, w / 2 - 0.02, 0.085), (0.80, w / 2, 0.065), (0.82, w / 2, 0.055))
    t = np.array([p[0] for p in line])
    path = lambda s: (float(np.interp(s, t, [p[1] for p in line])), float(np.interp(s, t, [p[2] for p in line])))
    rings = []
    for s in np.linspace(0, 0.82, 60):
        half, z = path(s)
        e = max(0.006, 0.020 if s > 0.02 else 0.012)
        bowl = 0.06 * max(0, (s - 0.70) / 0.12)
        # Flat below and softly domed above, so that light runs along it.
        rings.append([((s - 0.5) * l, math.cos(q) * half, z + math.sin(q) * (e * 1.7 if math.sin(q) > 0 else e * 0.8) + bowl * (math.cos(q) * half / (w / 2)) ** 2) for q in np.linspace(0, TAU, 28, endpoint=False)])
    out.append(cubby.loft(rings, m, (True, True), "Handle"))
    for i in range(4):
        y0 = (i - 1.5) * w * 0.262
        spine = [((0.805 + 0.195 * q - 0.5) * l, y0 * (1 - 0.04 * q), 0.062 + 0.05 * math.sin(q * math.pi * 0.9) - 0.030 * q + 0.03 * (abs(y0) / (w / 2)) ** 2 * (1 - q)) for q in np.linspace(0, 1, 12)]
        out.append(pipe(spine, [0.040 * (1 - 0.35 * q ** 2) if q < 0.95 else 0.014 for q in np.linspace(0, 1, 12)], m, 10, 0.55, "Tine"))
    return out


def crumpled(r=0.56, seed=3):
    """A used napkin, pressed to a ball: flat pieces between sharp folds, some of them deep."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)
    rng = random.Random(seed)
    way = lambda: Vector([rng.gauss(0, 1) for _ in range(3)]).normalized()
    flats = [(way(), rng.uniform(0.70, 1.0)) for _ in range(46)]
    cuts = [(way(), rng.uniform(-0.5, 0.7), rng.uniform(0.08, 0.22), rng.uniform(0.05, 0.12)) for _ in range(13)]
    for v in bm.verts:
        p = v.co.copy()
        far = min(d / max(0.05, p.dot(n)) for n, d in flats)
        for n, a, deep, wide in cuts:  # Folds that go in run only part of the way around.
            far -= deep * max(0, 1 - abs(p.dot(n) - a + 0.10 * noise.noise(p * 2.5)) / wide) * max(0, 0.35 + noise.noise(p * 1.7 + n * 5))
        far += 0.05 * noise.noise(p * 2.0) + 0.030 * (1 - 2 * abs(noise.noise(p * 5)))
        v.co = Vector((p.x * 1.18, p.y * 0.85, p.z * 0.72)) * max(0.4, far) * r
    low = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z = max(0.0, v.co.z - low - 0.06)
    for e in bm.edges:
        e.smooth = e.calc_face_angle(0) < math.radians(28)
    d = bpy.data.meshes.new("Crumpled")
    bm.to_mesh(d)
    bm.free()
    d.polygons.foreach_set("use_smooth", np.ones(len(d.polygons), bool))
    o = bpy.data.objects.new("Crumpled", d)
    bpy.context.collection.objects.link(o)
    d.materials.append(tissue(False).m)
    # A corner of it stands out.
    flap = lambda s, t: (0.30 + s * 0.55, -0.20 + (t - 0.5) * 0.6 * (1 - 0.75 * s) + 0.05 * math.sin(s * 5), 0.05 + 0.24 * (1 - s) + 0.05 * math.sin(t * 6 + s * 3))
    return [o, skin([(flap, lambda s, t: (s, t), 20, 20)], [tissue(False)], "Corner", 0.007)]


def sachet(name, kind, seed=1, torn=False):
    """A little paper bag of ketchup or salt, lying flat, with its pressed edges."""
    w, h = real_size(kind)
    m = drawn(name, 0.34)
    fat = 0.10 if kind == "ketchup bag" else 0.035

    def place(s, t, side=1):
        x, y = (s - 0.5) * w, (t - 0.5) * h
        u, v = min(s, 1 - s) * w, min(t, 1 - t) * h
        puff = fat * (min(1, max(0, u - 0.13) / 0.34) * min(1, max(0, v - 0.06) / 0.26)) ** 0.7
        z = 0.012 + puff * (1 + 0.25 * noise.noise(Vector((x * 3, y * 3, seed)))) + 0.018 * noise.noise(Vector((x * 2, y * 2, seed + 5))) + 0.016
        return x, y, z + 0.004 * math.sin(s * w / 0.022) * (u < 0.13)
    return [skin([(place, lambda s, t: (s, t), 90, 30)], [m], "Sachet", 0.008)]


def peas(places):
    m = Mat("Pea", "#6f9f2c", "Satin", 0.32)
    m.paint(m.ramp(m.noise((1, 1, 1), 6, 4), [(0.3, "#557f1c"), (0.6, "#7bac35"), (0.85, "#a3c65e")]))
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.3, (0.03, 0.06, 0.01)
    r, out = real_size("pea")[0] / 2, []
    for i, (x, y) in enumerate(places):
        o = rooms_ball((0, 0, 0), (r, r, r * 0.94), m, 28)
        for v in o.data.vertices:  # Their skin wrinkles as they get cold.
            v.co *= 1 + 0.05 * noise.noise(v.co * 24 + Vector((i, 0, 0))) - 0.18 * math.exp(-((v.co - Vector((0.3, -0.5, 0.8)).normalized() * r).length / 0.035) ** 2)
        out += at([o], x, y, r * 0.93, turn=i * 70)
    return out


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    z = 2.2
    milks = [s for s in lv.RULES["surfaces"] if s["kind"] == "Milk" and LEFT < s["x"] < RIGHT]
    lying = {b["kind"]: b for b in lv.RULES["blocks"] if b["kind"] in ("Ketchup", "Mustard")}

    def ground():
        out = table() + crumbs()
        for i, s in enumerate(milks):
            out += at(puddle(s["halfX"], s["halfZ"], i), s["x"], s["z"], 0)
        # What ran and dripped from the carton behind the path, and never quite reached the big puddle.
        for i, (x, y, r) in enumerate(((38.55, 5.30, 0.16), (38.2, 4.85, 0.09), (38.45, 4.45, 0.20), (38.05, 4.10, 0.06), (38.95, 4.95, 0.05), (39.3, 5.5, 0.10))):
            out.append(blob(x, y, r, milk(), 0.045 if r > 0.08 else 0.03, i, 1.15, 60 + i * 40))
        for kind, left, color in (("Ketchup", True, "#a3150a"), ("Mustard", False, "#d79d0c")):
            b = lying[kind]
            x, y, k = b["x0"] if left else b["x1"], (b["z0"] + b["z1"]) / 2, -1 if left else 1
            for i, (dx, dy, r) in enumerate(((0.07, -0.02, 0.20), (0.36, 0.10, 0.07), (0.28, -0.26, 0.045), (0.58, -0.05, 0.035))):
                out.append(blob(x + k * dx, y + dy, r, sauce(color), 0.075 if i == 0 else 0.035, i + 3, 1.2, 20 * i))
        return at(out, 0, 0, z)
    shape = lambda a, b: lambda: [lv.slab(a, b, EDGE, lv.WALL, z - THICK, z)] + [lv.slab(a, b, EDGE + 0.75, EDGE + 1.0, z - THICK - 1.0, z - THICK), lv.slab(a, b, EDGE + 1.0, EDGE + 1.2, z - 4, z - THICK - 1.0)]

    def left_shape():
        """Its end lies under the tray of zone 1."""
        return shape(32.12, MIDDLE)() + [lv.slab(LEFT, 32.12, EDGE, lv.WALL, z - THICK, z - 0.14)]
    lv.part("TableTopA", LEFT, MIDDLE, ground, share="cafetable", shape=left_shape, sides=False)
    lv.part("TableTopB", MIDDLE, RIGHT, ground, share="cafetable", shape=shape(MIDDLE, RIGHT + 0.045), sides=False)
    w, d, h = size("milk crate")
    lv.part("TableCrate", RIGHT, END, lambda: at(crate_stack(), RIGHT, lv.FRONT, 2.8), shape=lambda: [lv.slab(RIGHT + 0.02, END - 0.02, lv.FRONT, lv.WALL, 2.8 - h, 2.8)])

    def put(name, half, make, x, y, high=z, turn=0.0, clear=False, order=None):
        lv.part(name, x - half, x + half, lambda: at(make(), x, y, high, turn), "set", order or y, origin=(x, y, high), clear=clear)
    put("TableNapkins", 2.2, napkin_box, 34.0, 7.85, turn=-4)
    put("TableMilk", 2.0, lambda: at(open_milk(), -1.0, 0, 0), 37.2, 7.3, turn=-52)
    put("TableKetchup", 0.8, lambda: _bottle(RED, 5, tape="table_tape_ketchup"), 40.15, 7.6, turn=3)
    put("TableMustard", 0.8, lambda: _bottle(YELLOW, 9, tape="table_tape_mustard"), 41.6, 7.15, turn=-6)
    put("TableSalt", 0.6, lambda: shaker("salt"), 42.9, 6.55, clear=True)
    put("TablePepper", 0.6, lambda: shaker("pepper"), 43.95, 6.95, clear=True)
    put("TableCookie", 1.4, cookie, 47.15, 7.85, z + DECK + 0.012, turn=8)
    put("TableFries", 2.2, boat_of_fries, 51.4, 7.85, z + DECK + 0.012, turn=-5)
    put("TableSandwich", 2.2, boat_with_sandwich, 55.9, 7.3, z + DECK + 0.012, turn=6)
    put("TableApple", 0.9, lunch_apple, 59.15, 6.75)
    put("TableBag", 1.6, paper_bag, 60.1, 8.45, turn=-5)
    put("TableCrateFull", 3.5, lambda: at(full_crate(), -w / 2, 0, 0), 64.9, 6.16, 2.8, turn=0.6)
    # In front of the path, flat.
    put("TableCrumpled", 0.9, crumpled, 36.0, -0.95, turn=20)
    put("TableFork", 2.1, fork, 43.1, -0.9, turn=3)
    put("TablePacket", 0.9, lambda: sachet("table_ketchup", "ketchup bag", 2), 53.6, -0.88, turn=-7)
    put("TableSaltBag", 0.6, lambda: sachet("table_salt", "salt bag", 5), 49.0, -0.9, turn=14)
    put("TablePeas", 0.9, lambda: peas(((0, 0), (0.42, 0.13), (-0.55, -0.10))), 57.6, -0.88)
    for name, make in (("JelloRed", jello_red), ("JelloLime", jello_lime)):
        lv.part(name, -2, 2, lambda make=make: at(make(), 0, 2.7, 0), "loose", origin=(0, 2.7, 0), alone=True, ppu=230, samples=160)


BLOCKS = {
    "NapkinRamp": lambda b: (lambda: napkin_ramp(b["x1"] - b["x0"], DECK, b["z1"] - b["z0"]), None),
    "TrayDeck": lambda b: (tray_deck, 0.0),
    "Ketchup": lambda b: (lambda: lying_bottle(RED, True, 2), None),
    "Mustard": lambda b: (lambda: lying_bottle(YELLOW, False, 4), None),
}
