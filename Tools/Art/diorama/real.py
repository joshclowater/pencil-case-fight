"""The things of the classroom as they really are, all at one scale. Runs inside Blender, on top of kit.py.

ONE UNIT IS FIVE CENTIMETRES. A hero is a paper figure 10 cm tall. docs/level_design.md has the rules. Everything is measured with cm(). SIZES says how big
the usual things are, and every crayon, book or pencil in the level uses the same ones, so that they fit each other.

Materials are photographs of real surfaces (CC0, from polyhaven.com, fetched by fetch_materials.py) moved to the colours of
the mockups in docs/art_direction.md.
"""
import math
import os
import random
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

import kit
from kit import Mat, box, cylinder, lathe, mesh, move, srgb, text, wire

PHOTOS = Path(os.environ.get("PCF_MATERIALS", Path(__file__).resolve().parent / "materials"))


def cm(x):
    return x / 5.0


SIZES = {  # In centimetres: what a ruler would say.
    "pencil": (19, 0.8), "crayon": (9.2, 1.1), "marker": (14, 1.5), "brush": (18, 0.7), "chalk": (8, 1.0),
    "eraser": (6.5, 2.8, 1.25), "toy block": (5, 5, 5), "ruler": (31, 3.4, 0.4), "crayon box": (10.5, 7.5, 2.6),
    "storybook": (21, 15, 2.2), "textbook": (26.5, 18.5, 3), "dictionary": (22, 15.5, 3.25), "notepad": (25.5, 18.2, 1.3), "sketchbook": (21, 15, 2.0),
    "paint pot": (4.2, 4.6), "jam jar": (6.5, 8.5), "plant pot": (6.4, 5.4), "paperclip": (4.6, 1.3), "lunchbox": (23.5, 16.5, 7),
    "tape": (5.2, 1.9), "paint tray": (24, 12, 1.6), "pencil case": (21, 7, 6.5),
    # Level 2. Heroes are 10 cm tall, so most of these reach far beyond the edge of the screen, and that is how it should look.
    # Width, depth, height as they usually stand or lie.
    "pavement chalk": (10, 2.5), "felt eraser": (12.5, 5, 3.5), "chalk box": (10.5, 7.5, 6.7), "yardstick": (91.4, 2.9, 0.5), "ruler mark": (2.54,), "door post": (9, 2, 210),
    "school bag": (30, 16, 41), "coat hook": (4, 6, 12), "hook spacing": (17,), "hall pass tag": (7, 1, 13), "lanyard": (2, 0.2, 45), "mitten": (10, 2.5, 17), "scarf": (18, 2, 140), "lunch tin": (22, 16, 8),
    "water bottle": (7.5, 7.5, 24), "pushpin": (1.1, 1.1, 2.3), "pin box": (6, 10.5, 4.25), "flash cards": (9.5, 7.5, 6.5), "composition book": (19, 24.5, 1), "clipboard": (23, 32, 0.4), "drawing": (29.7, 21), "sticky note": (7.6, 7.6),
    "locker": (30, 45, 180), "locker louvre": (15, 1, 1.2), "locker handle": (6, 2, 14), "lever arch file": (28.5, 7.5, 32), "ring binder": (26.5, 3.5, 31.5), "planner": (10.5, 1.2, 14.8), "portfolio": (37, 2, 50), "instant photo": (8.8, 10.7),
    "locker mirror": (13, 0.6, 18), "round magnet": (2.5, 0.8), "horseshoe magnet": (10, 2.2, 10), "timetable": (21, 29.7),
    "floor tile": (30, 30), "base board": (1.5, 12), "standing fountain": (48, 35, 105), "paper cup": (6.6, 6.6, 6.7), "milk carton": (9.5, 7, 7), "mop bucket": (55, 38, 45), "mop head": (32, 32, 8), "broom handle": (2.5, 140),
    "cap": (19, 27, 13), "sneaker": (25, 9, 11), "tennis ball": (6.7,), "apple": (7.5,), "wet floor sign": (30, 2, 62), "paper lunch bag": (13, 8, 27),
    "trophy": (14, 14, 34), "small trophy": (8, 8, 18), "trophy shelf": (38,), "team photo": (25.4, 20.3), "rosette": (11, 2, 28), "yearbook": (22, 28.5, 3.2), "detention slip": (12.5, 9), "cushion": (20, 15, 5), "hall pass": (11.5, 1.8, 6.5),
    # Level 3. Width, depth, height as they usually stand or lie. Steel pans are 6.5 cm deep and crates 33 cm wide everywhere in the world.
    "lunchbox tin": (21, 8.5, 17), "soft lunch bag": (25, 15, 20), "juice box": (5.2, 3.9, 10.5), "straw": (0.45, 14), "foil sandwich": (12, 10.5, 3.3), "cracker box": (12.5, 7, 6.75), "cracker": (4.8, 4.8, 0.5),
    "banana": (18, 3.6, 3.6), "paper boat": (18.5, 13, 6), "squeeze bottle": (6, 18.5), "milk crate": (33, 33, 28), "paper napkin": (16, 8, 0.6), "jello": (7.5, 7.5, 4.4), "fork": (19, 2.5), "salt shaker": (4.3, 9.5),
    "steel pan": (17.6, 32.5, 6.5), "ladle": (9, 33), "serving spoon": (6, 30), "glass pane": (0.8,), "heat lamp": (20, 22), "dinner plate": (26, 2.5),
    "belt slat": (5,), "compartment tray": (25, 35.5, 2.2), "tray step": (0.9,), "dish rack": (50, 50, 10), "snack tray": (13, 10, 4), "tumbler": (7.5, 11), "cereal bowl": (15, 5.5),
    "cafeteria tray": (30, 40.5, 2.2), "cloche": (28, 19), "spork": (16, 3.6), "meatball": (4.5,), "menu board": (60, 45), "paper mat": (55, 35),
}


def size(name):
    return tuple(cm(x) for x in SIZES[name])


# ---- photographs as materials ------------------------------------------------------------------------------------------

_means = {}


def _image(name, kind):
    path = PHOTOS / "tex" / ("%s_%s.jpg" % (name, kind))
    if not path.exists():
        return None
    im = bpy.data.images.load(str(path), check_existing=True)
    if kind != "color":
        im.colorspace_settings.name = "Non-Color"
    return im


def _mean(name):
    if name not in _means:
        im = _image(name, "color")
        a = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(-1, 4)[::97, :3]
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        _means[name] = a.mean(0)
    return _means[name]


class Photo(Mat):
    """A photographed surface, wrapped around from all sides.

    wide: how many units one copy of the photo covers. color: what its average should become. contrast: how much of the
    photo's own light and dark is left. turn: degrees around Z, for grain. gloss: roughness is multiplied by this.
    """

    def __init__(self, name, photo, color, wide=3.0, contrast=1.0, bump=0.4, gloss=1.0, turn=0.0, finish="Matte", tones=0.0, axes=(0, 0, 0), sat=1.0):
        super().__init__(name, color, finish)
        c = self.node("ShaderNodeTexCoord")
        m = self.node("ShaderNodeMapping")
        m.inputs["Scale"].default_value = (1 / wide,) * 3
        m.inputs["Rotation"].default_value = (math.radians(axes[0]), math.radians(axes[1]), math.radians(axes[2] + turn))
        m.inputs["Location"].default_value = (zlib.crc32(name.encode()) % 97 / 97, zlib.crc32(name.encode()) % 89 / 89, 0)
        self.link(c.outputs["Object"], m.inputs["Vector"])
        self.where = m.outputs["Vector"]

        def look(kind):
            im = _image(photo, kind)
            if im is None:
                return None
            t = self.node("ShaderNodeTexImage", projection="BOX", projection_blend=0.15)
            t.image = im
            self.link(self.where, t.inputs["Vector"])
            return t.outputs["Color"]

        # colour = target * (photo / its average) ^ contrast
        target, mean = srgb(color), _mean(photo)
        rel = self.node("ShaderNodeVectorMath", operation="DIVIDE")
        rel.inputs[1].default_value = tuple(float(x) for x in mean)
        self.link(look("color"), rel.inputs[0])
        grey = self.node("ShaderNodeMix", data_type="RGBA")
        bw = self.node("ShaderNodeRGBToBW")
        self.link(rel.outputs[0], bw.inputs[0])
        grey.inputs[0].default_value = sat
        self.link(bw.outputs[0], grey.inputs[6])
        self.link(rel.outputs[0], grey.inputs[7])
        g = self.node("ShaderNodeGamma")
        g.inputs[1].default_value = contrast
        self.link(grey.outputs[2], g.inputs[0])
        out = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
        out.inputs[1].default_value = target
        self.link(g.outputs[0], out.inputs[0])
        self.shade = out.outputs[0]
        self.paint(self.shade)
        if tones:  # Large soft differences, as sun and hands leave them.
            self.blotches(tones)
        r = look("rough")
        if r is not None:
            k = self.node("ShaderNodeMath", operation="MULTIPLY", use_clamp=True)
            k.inputs[1].default_value = gloss
            self.link(r, k.inputs[0])
            self.link(k.outputs[0], self.b.inputs["Roughness"])
        h = look("height") if _image(photo, "height") else look("color")
        if bump:
            self.bump(h, bump, 0.02)

    def blotches(self, amount, scale=0.6):
        n = self.noise((1, 1, 1), scale, 3, 0.5)
        k = self.node("ShaderNodeMapRange")
        k.inputs["From Min"].default_value, k.inputs["From Max"].default_value = 0.3, 0.7
        k.inputs["To Min"].default_value, k.inputs["To Max"].default_value = 1 - amount, 1 + amount
        self.link(n, k.inputs[0])
        out = self.node("ShaderNodeVectorMath", operation="MULTIPLY")
        self.link(self.shade, out.inputs[0])
        self.link(k.outputs[0], out.inputs[1])
        self.shade = out.outputs[0]
        return self.paint(self.shade)

    def worn(self, color, amount=0.6, width=0.02):
        """Lighter where edges have rubbed off."""
        bevel = self.node("ShaderNodeBevel", samples=6)
        bevel.inputs["Radius"].default_value = width
        geo = self.node("ShaderNodeNewGeometry")
        dot = self.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        self.link(bevel.outputs[0], dot.inputs[0])
        self.link(geo.outputs["Normal"], dot.inputs[1])
        rub = self.noise((1, 1, 1), 9, 5, 0.7)
        k = self.node("ShaderNodeMapRange")
        k.inputs["From Min"].default_value, k.inputs["From Max"].default_value = 0.995, 0.93
        k.inputs["To Min"].default_value, k.inputs["To Max"].default_value = 0, amount
        self.link(dot.outputs["Value"], k.inputs[0])
        both = self.node("ShaderNodeMath", operation="MULTIPLY", use_clamp=True)
        self.link(k.outputs[0], both.inputs[0])
        self.link(rub, both.inputs[1])
        mix = self.node("ShaderNodeMix", data_type="RGBA")
        self.link(both.outputs[0], mix.inputs[0])
        self.link(self.shade, mix.inputs[6])
        mix.inputs[7].default_value = (*srgb(color), 1)
        self.shade = mix.outputs[2]
        return self.paint(self.shade)


def cached(make):
    """One material of a kind is enough."""
    kept = {}

    def get(*a, **k):
        key = (a, tuple(sorted(k.items())))
        m = kept.get(key)
        try:
            m and m.m.name
        except ReferenceError:  # From a scene that is gone.
            m = None
        if m is None:
            m = kept[key] = make(*a, **k)
        return m
    return get


@cached
def oak(color="#b9793f", turn=0.0, wide=7.0, gloss=0.75, contrast=1.15):
    return Photo("Oak" + color + str(turn), "oak_wood_planks", color, wide, contrast, 0.25, gloss, turn, "Satin", 0.08, sat=0.75)


@cached
def tabletop(color="#b8793f", turn=0.0):
    """Varnished oak: one wide board with its grain, open pores and a satin shine."""
    m = Photo("Table" + color + str(turn), "oak_veneer_01", color, 12.0, 1.15, 0.30, 0.66, turn, "Satin", 0.12, sat=0.6)
    pores = m.noise((14, 0.5, 1) if abs(math.cos(math.radians(turn))) > 0.5 else (0.5, 14, 1), 2.6, 5, 0.75)
    r = m.ramp(pores, [(0.30, "#5a3218"), (0.42, "#ffffff"), (1.0, "#ffffff")])
    mix = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mix.inputs[0].default_value = 0.45
    m.link(m.shade, mix.inputs[6]); m.link(r, mix.inputs[7])
    m.shade = mix.outputs[2]
    return m.paint(m.shade)


@cached
def veneer(color="#d2a56c", turn=0.0, wide=4.0, gloss=0.9, contrast=1.0):
    return Photo("Veneer" + color + str(turn), "oak_veneer_01", color, wide, contrast, 0.12, gloss, turn, "Satin", 0.05)


@cached
def linen(color, wide=1.6, rub="#d9cbb0", bump=0.35):
    """Book cloth, with rubbed corners."""
    return Photo("Linen" + color, "rough_linen", color, wide, 1.6, bump, 1.0, finish="Matte", tones=0.10).worn(rub, 0.75, 0.03)


@cached
def denim(color="#4c6f92", wide=2.2):
    return Photo("Denim" + color, "denim_fabric_04", color, wide, 1.3, 0.5, 1.0, tones=0.10).worn("#a9bccb", 0.6, 0.03)


@cached
def card(color="#b98d5b"):
    """Brown cardboard, with short fibres."""
    m = Photo("Card" + color, "white_plaster_02", color, 3.0, 0.35, 0.05, 1.3, tones=0.05)
    f = m.noise((1, 7, 7), 14, 4, 0.7)
    return m.bump(f, 0.08, 0.004)


@cached
def paper(color="#f3ecdc", grain=0.10):
    m = Mat("Paper" + color, color, "Matte", 0.82).mottle(0.018, 1.2)
    return m.bump(m.noise((1, 1, 1), 70, 4, 0.6), grain, 0.004)


@cached
def sheets(color="#eee2c8", line="#c2ae86", lines=16.0, axis="Z"):
    """The cut edge of a block of pages: many fine uneven lines, darker towards the covers."""
    m = Mat("Sheets" + color, color, "Matte", 0.9)
    s = {"Z": (0.25, 0.25, lines), "Y": (0.25, lines, 0.25)}[axis]
    a, b = m.noise(s, 2.2, 2, 0.6), m.noise(s, 7.0, 3, 0.8)
    k = m.node("ShaderNodeMath", operation="ADD")
    h = m.node("ShaderNodeMath", operation="MULTIPLY")
    h.inputs[1].default_value = 0.8
    m.link(b, h.inputs[0]); m.link(a, k.inputs[0]); m.link(h.outputs[0], k.inputs[1])
    m.paint(m.ramp(k.outputs[0], [(0.66, line), (0.80, color), (0.95, color), (1.0, "#f8f0dd")]))
    return m.bump(k.outputs[0], 0.5, 0.012)


@cached
def steel(color="#b9b7b1", rough=0.28):
    m = Mat("Steel" + color, color, "Metal", rough)
    return m.bump(m.noise((1, 1, 1), 20, 3), 0.03, 0.004)


@cached
def gilt():
    m = Mat("Gilt", "#d8ac58", "Metal", 0.38)
    n = m.noise((1, 1, 1), 30, 4, 0.7)
    return m.paint(m.ramp(n, [(0.3, "#8a6430"), (0.5, "#d8ac58"), (0.8, "#e8c98a")]))


@cached
def plastic(color, rough=0.32, glow=0.0):
    m = Mat("Plastic" + color, color, "Gloss", rough)
    m.b.inputs["Subsurface Weight"].default_value = 0.08
    m.b.inputs["Subsurface Radius"].default_value = (0.1, 0.06, 0.04)
    n = m.noise((1, 1, 1), 60, 3)
    return m.bump(n, 0.03, 0.003)


@cached
def rubber(color="#c96f70", worn=0.0):
    """worn: how much desk dust and pencil lead has been rubbed into it."""
    m = Mat("Rubber%s%.2f" % (color, worn), color, "Matte", 0.78).mottle(0.06, 2.5)
    m.b.inputs["Subsurface Weight"].default_value = 0.08
    m.b.inputs["Subsurface Radius"].default_value = (0.06, 0.025, 0.02)
    if worn:
        out = m.color.links[0].from_socket
        # Broad grubby patches, and a few small marks.
        for size, detail, low, high, dirt, much in ((2.2, 5, 0.50, 0.72, "#9c514e", 0.5), (13, 3, 0.66, 0.74, "#8a5552", 0.6)):
            k = m.node("ShaderNodeMapRange")
            k.inputs["From Min"].default_value, k.inputs["From Max"].default_value = low, high
            k.inputs["To Max"].default_value = much * worn
            m.link(m.noise((1, 1, 1), size, detail, 0.65), k.inputs[0])
            mix = m.node("ShaderNodeMix", data_type="RGBA")
            mix.inputs[7].default_value = (*srgb(dirt), 1)
            m.link(k.outputs[0], mix.inputs[0])
            m.link(out, mix.inputs[6])
            out = mix.outputs[2]
        m.paint(out)
    m.bump(m.noise((1, 1, 1), 5, 4, 0.6), 0.14, 0.02)
    return m.bump(m.noise((1, 1, 1), 70, 3, 0.6), 0.16, 0.004)


@cached
def wax(color):
    m = Mat("Wax" + color, color, "Satin", 0.38).mottle(0.06, 6)
    m.b.inputs["Subsurface Weight"].default_value = 0.2
    m.b.inputs["Subsurface Radius"].default_value = (0.05, 0.03, 0.03)
    return m.bump(m.noise((1, 1, 1), 30, 4, 0.6), 0.08, 0.004)


@cached
def painted(color, rough=0.4):
    m = Mat("Painted" + color, color, "Satin", rough).mottle(0.04, 3)
    return m.bump(m.noise((1, 1, 1), 25, 4, 0.6), 0.05, 0.004)


@cached
def stamp(color="#7d2f35", under="#c96f70"):
    """Print on rubber: it soaks in unevenly and is rubbed off here and there."""
    m = Mat("Stamp" + color, color, "Matte", 0.78)
    return m.paint(m.ramp(m.noise((1, 1, 1), 9, 5, 0.7), [(0.46, color), (0.85, under)]))


@cached
def ink(color="#3a3330", rough=0.7):
    return Mat("Ink" + color, color, "Matte", rough)


# ---- things ------------------------------------------------------------------------------------------------------------

def soft_box(x0, x1, y0, y1, z0, z1, mat, bevel=0.03, segments=3, name="Box"):
    """Like kit.box, with flat sides that stay flat in the light."""
    o = box(x0, x1, y0, y1, z0, z1, mat, bevel, segments, name)
    if bevel:
        o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def at(objects, x=0, y=0, z=0, turn=0.0, tilt=0.0, roll=0.0):
    return move(objects, (x, y, z), turn, tilt, roll)


def pencil(color="#e2a32c", length=None, tip="#2c2a2c", eraser=True, thick=None, metal=1.4):
    """Lies along X on Z = 0, its point to the right, its middle at the origin."""
    long, d = size("pencil")
    d = thick or d
    long, r = length or long, d / 2
    x0, n, flat, slope, thin, e = -long / 2, 72, math.sqrt(0.75), 0.24, 0.020, d * metal  # e: the ring and the rubber are measured in this.
    start = x0 + (e * 1.2 if eraser else 0)
    turn = [i / n * math.tau for i in range(n)]
    six = [min(r * flat / math.cos((t % (math.pi / 3)) - math.pi / 6), r * 0.985) for t in turn]  # Edges are a little round.
    ring = lambda q, x: [(x(i) if callable(x) else x, math.cos(t) * q(i), r * flat + math.sin(t) * q(i)) for i, t in enumerate(turn)]
    cut = lambda i: long / 2 - six[i] / slope  # The painted edge has the arches that a sharpener cuts.
    sides = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)]
    body = ring(lambda i: six[i], start) + ring(lambda i: six[i], cut) + ring(lambda i: six[i] - 0.004, lambda i: cut(i) + 0.001)
    wood = ring(lambda i: six[i] - 0.003, cut) + ring(lambda i: thin, long / 2 - thin / slope)
    core = ring(lambda i: thin, long / 2 - thin / slope) + ring(lambda i: 0.006, long / 2 - 0.018) + ring(lambda i: 0.0005, long / 2 - 0.012)
    out = [mesh("Shaft", body, sides[:2 * n] + [tuple(range(n))], painted(color, 0.34), smooth=False), mesh("Wood", wood, sides[:n], veneer("#d8ae7c", 0, 1.0)),
           mesh("Lead", core, sides[:2 * n], Mat("Lead" + tip, tip, "Satin", 0.5).mottle(0.1, 20))]
    if eraser:
        band = [(r * 0.98, 0), (r * 1.04, 0.01), (r * 1.04, e * .28), (r * 0.98, e * .31), (r * 1.05, e * .36), (r * 1.05, e * .42), (r * .98, e * .46), (r * 1.05, e * .51), (r * 1.05, e * .9), (r * .98, e * .94), (r * 1.05, e * .99), (r * 1.05, e * 1.05), (r * 0.98, e * 1.1), (r * 1.04, e * 1.15), (r * 1.02, e * 1.25)]
        out += move([lathe(band, steel("#c4c1b8", 0.3), sides=36)], (x0 + e * 0.7, 0, r * 0.87), roll=90)
        rub = [(0, 0), (r * 0.7, 0.005), (r * 0.9, e * 0.08), (r * 0.95, e * 0.2), (r * 0.95, e * 0.8)]
        out += move([lathe(rub, rubber("#d9808a"), sides=36)], (x0, 0, r * 0.87), roll=90)
    return out


def shade(color, k):
    c = [int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x + (1 - x) * k if k > 0 else x * (1 + k) for x in c]
    return "#%02x%02x%02x" % tuple(int(round(x * 255)) for x in c)


def crayon(color="#c8323a", length=None, thick=None):
    """Lies along X on Z = 0, its point to the right. Paper sleeve, two black rings at each end and a darker wax tip."""
    long, d = size("crayon")
    d = thick or d
    long, r = length or long, d / 2
    x0 = -long / 2
    sleeve = Mat("Sleeve" + color, shade(color, 0.22), "Matte", 0.6).mottle(0.05, 5)
    sleeve.bump(sleeve.noise((1, 1, 1), 40, 4), 0.08, 0.004)
    band = Mat("Band", "#2b2524", "Matte", 0.6)
    tip = d * 1.25
    a, b = x0 + d * 0.12, long / 2 - tip - d * 0.28
    out = [lathe([(0, 0), (r * 0.86, 0.0), (r * 0.93, d * 0.05), (r * 0.93, long - tip - d * 0.02), (r * 0.9, long - tip), (r * 0.72, long - tip + 0.003), (r * 0.66, long - tip + d * 0.04), (r * 0.30, long - d * 0.06), (r * 0.18, long - d * 0.01), (0, long)], wax(color), sides=40),
           lathe([(r * 0.93, a - x0), (r, a - x0 + 0.004), (r, b - x0 - 0.004), (r * 0.93, b - x0)], sleeve, sides=40)]
    for p, w in ((0.05, 0.022), (0.105, 0.022), (0.90, 0.022), (0.955, 0.022)):
        c = a + (b - a) * p - x0
        out.append(lathe([(r, c - (b - a) * w / 2), (r * 1.012, c - (b - a) * w / 2 + 0.002), (r * 1.012, c + (b - a) * w / 2 - 0.002), (r, c + (b - a) * w / 2)], band, sides=40))
    return move(out, (x0, 0, r), roll=90)


CRAYONS = ("#c22f33", "#e2682c", "#e3b72e", "#4f9a46", "#2f6fb4", "#5d3f97", "#d0567f", "#8a4a2a")


def eraser(words="ERASER", w=None, d=None, h=None):
    """A pink block on Z = 0, low and wide, with slanted ends and edges that are rubbed round."""
    a, b, c = size("eraser")
    w, d, h = w or a, d or b, h or c
    slant, r = h, h * 0.23
    half = Vector(((w - slant) / 2, d / 2, h / 2))
    # A box with many lines close to its edges and few in between. Its edges are rounded first, and then it is pushed over.
    curve = [r * (1 - math.cos(i / 6 * math.pi / 2)) for i in range(7)]
    lines = [[-q + c for c in curve] + [(-1 + 2 * i / 6) * (q - r) for i in range(1, 6)] + [q - c for c in reversed(curve)] for q in half]
    v, f, found = [], [], {}

    def corner(p):
        key = tuple(round(x, 6) for x in p)
        if key not in found:
            p = Vector(p)
            core = Vector([max(-q + r, min(q - r, x)) for x, q in zip(p, half)])
            out = (p - core).normalized() * r
            worn = noise.noise(Vector((p.x * 2.6 + 3, p.y * 2.6, p.z * 2.6))) * h * 0.035
            q = core + out * (1 + (worn / r if sum(abs(x) > 1e-5 for x in out) > 1 else 0))  # Only edges wear; the faces stay flat for the print.
            found[key] = len(v)
            v.append((q.x + q.z / h * slant, q.y, q.z + h / 2))
        return found[key]
    for axis in range(3):
        i, j = [k for k in range(3) if k != axis]
        for end in (-half[axis], half[axis]):
            for a0, a1 in zip(lines[i], lines[i][1:]):
                for b0, b1 in zip(lines[j], lines[j][1:]):
                    quad = []
                    for x, y in ((a0, b0), (a1, b0), (a1, b1), (a0, b1)):
                        p = [0, 0, 0]
                        p[axis], p[i], p[j] = end, x, y
                        quad.append(corner(p))
                    f.append(quad)
    out = [mesh("Eraser", v, f, rubber(worn=1.0))]
    if words:
        out.append(text(words, min(d * 0.34, w * 0.165), stamp(), (slant * 0.4, 0, h - 0.004), "top", "Arial.ttf", 0.0055))
    return out


def book(w, d, h, cloth, title=None, spine="front", foil=None, bands=True, rng=random, face=None, tilt=0.0):
    """A closed hardback lying flat, centred on X = Y = 0. The spine or the pages face the player ('front' or 'back').

    Real boards that stick out, a rounded spine with a groove beside it, a page block that is hollow at the front.
    """
    t, over = cm(0.28), cm(0.35)
    s = -1 if spine == "front" else 1
    m = linen(cloth) if isinstance(cloth, str) else cloth
    foil = foil or gilt()
    groove = cm(0.7)
    out = [soft_box(-w / 2, w / 2, min(-s * d / 2, s * (d / 2 - groove)), max(-s * d / 2, s * (d / 2 - groove)), z, z + t, m, t * 0.38, 3, "Board") for z in (0, h - t)]
    # The spine: a flattened half round, a little proud of the boards.
    n = 12
    prof = []
    for i in range(n + 1):
        a = -math.pi / 2 + math.pi * i / n
        prof.append((s * (d / 2 - groove * 0.45 + math.cos(a) * groove * 0.55), h / 2 + math.sin(a) * h / 2 * (0.985 + 0.015 * math.cos(a))))
    prof += [(s * (d / 2 - groove), h - t * 0.55), (s * (d / 2 - groove), t * 0.55)]
    k = len(prof)
    v = [(x, y, z) for x in (-w / 2, w / 2) for y, z in prof]
    out.append(mesh("Spine", v, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)] + [tuple(range(k)), tuple(range(k, 2 * k))], m, 0.012, 2))
    # Pages: hollow on the side away from the spine.
    y_in, y_out = s * (d / 2 - groove * 0.6), -s * (d / 2 - over)
    prof = [(y_in, t * 0.9), (y_in, h - t * 0.9)] + [(y_out + s * math.sin(math.pi * i / 8) * h * 0.10, h - t * 0.9 - (h - 1.8 * t) * i / 8) for i in range(9)]
    k = len(prof)
    x = w / 2 - over
    v = [(q, y, z) for q in (-x, x) for y, z in prof]
    out.append(mesh("Pages", v, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)] + [tuple(range(k)), tuple(range(k, 2 * k))], sheets(), 0.004, 1))
    front = s * (d / 2 + groove * 0.10)
    if spine == "front":
        if title:
            out.append(text(title, min(h * 0.46, w * 1.35 / max(4, len(title))), foil, (0, front - 0.004, h / 2 - 0.005), "front", "Times New Roman Bold.ttf", 0.004))
        if bands:
            for sx in (-1, 1):
                for q, b in ((0.055, 0.010), (0.075, 0.010), (0.105, 0.005)):
                    c = sx * w * (0.5 - q)
                    out.append(mesh("Band", *_wrap(c - w * b / 2, c + w * b / 2, s, d, h, groove, 0.004), foil))
    if face:
        out += face(w, d, h)
    return out


def _wrap(x0, x1, s, d, h, groove, lift, n=10, reach=0.92):
    """A strip that lies on a rounded spine."""
    v, f = [], []
    for i in range(n + 1):
        a = (-math.pi / 2 + math.pi * i / n) * reach
        y, z = s * (d / 2 - groove * 0.45 + math.cos(a) * (groove * 0.55 + lift)), h / 2 + math.sin(a) * (h / 2 + lift)
        v += [(x0, y, z), (x1, y, z)]
        if i:
            f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    return v, f


def rings(x0, x1, y, z, radius, count, mat=None, thick=None):
    """Double wire binding along X; the wires go around the edge at Y = y."""
    mat = mat or steel("#4c443e", 0.35)
    thick = thick or cm(0.09)
    out = []
    for i in range(count):
        x = x0 + (x1 - x0) * (i + 0.5) / count
        for k in (-1, 1):
            pts = [(x + k * cm(0.16) + 0.0 * j, y + math.cos(a) * radius, z + math.sin(a) * radius) for j, a in enumerate(np.linspace(math.radians(-60), math.radians(250), 14))]
            out.append(wire(pts, thick, mat, resolution=2))
    return out


def notepad(w=None, d=None, h=None, side="back", lines=True):
    """A lined pad with wire along one long edge, lying on Z = 0. Its lines run across, from the wire to the other side."""
    a, b, c = size("notepad")
    w, d, h = w or a, d or b, h or c
    s = 1 if side == "back" else -1
    board = cm(0.18)
    out = [soft_box(-w / 2, w / 2, -d / 2, d / 2, 0, board, card("#b0824f"), 0.012, 2, "Back")]
    rng = random.Random(4)
    z = board
    layers = 7
    for i in range(layers):  # A few loose bundles, so that the edge is not one straight cut.
        t = (h - board) / layers
        j = [rng.uniform(-0.012, 0.012) for _ in range(4)]
        out.append(soft_box(-w / 2 + 0.03 + j[0], w / 2 - 0.03 + j[1], -d / 2 + 0.03 + j[2], d / 2 - 0.03 + j[3], z, z + t, sheets("#f1e9d6", "#cdbf9f", 30) if i < layers - 1 else paper("#f6f1e4"), 0.006, 1, "Sheets"))
        z += t
    if lines:
        blue = Mat("Line", "#a9bfd6", "Matte", 0.85)
        n = int(w / cm(0.95))
        for i in range(1, n):
            x = -w / 2 + w * i / n
            out.append(mesh("Line", [(x - 0.006, -d / 2 + 0.06, h + 0.002), (x + 0.006, -d / 2 + 0.06, h + 0.002), (x + 0.006, d / 2 - 0.30, h + 0.002), (x - 0.006, d / 2 - 0.30, h + 0.002)] if s > 0 else [(x - 0.006, -d / 2 + 0.30, h + 0.002), (x + 0.006, -d / 2 + 0.30, h + 0.002), (x + 0.006, d / 2 - 0.06, h + 0.002), (x - 0.006, d / 2 - 0.06, h + 0.002)], [(0, 1, 2, 3)], blue, smooth=False))
    out += rings(-w / 2 + 0.12, w / 2 - 0.12, s * (d / 2 - cm(0.35)), h * 0.55, cm(0.75), int(w / cm(1.55)))
    return out


def crayon_box(colors=CRAYONS[:5], out_by=0.42, lid=True, seed=1):
    """A brown card box lying on its back, open to the right, with crayons sliding out along X. Its middle is the origin."""
    w, d, h = size("crayon box")
    long, thick = size("crayon")
    k, t = card("#bb8f5e"), cm(0.10)
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
    parts = [soft_box(x0, x1, y0, y1, 0, t, k, 0.008, 2), soft_box(x0, x1, y0, y0 + t, 0, h, k, 0.012, 2), soft_box(x0, x1, y1 - t, y1, 0, h, k, 0.012, 2), soft_box(x0, x0 + t, y0, y1, 0, h, k, 0.012, 2)]
    # The top, with its long window.
    a, b, r = w * 0.05, w * 0.05 + cm(1.7), cm(0.85)
    hole = [(a + r + math.cos(q) * r, y + math.sin(q) * r) for y, qs in ((y1 - cm(1.7), np.linspace(0, math.pi, 13)), (y0 + cm(1.7), np.linspace(math.pi, math.tau, 13))) for q in qs]
    outer = [(x1, y1), (x0, y1), (x0, y0), (x1, y0)]
    import bmesh
    bm = bmesh.new()
    vo = [bm.verts.new((x, y, h - t)) for x, y in outer]
    vi = [bm.verts.new((x, y, h - t)) for x, y in hole]
    es = [bm.edges.new((vo[i], vo[(i + 1) % 4])) for i in range(4)] + [bm.edges.new((vi[i], vi[(i + 1) % len(vi)])) for i in range(len(vi))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=es)
    g = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    bmesh.ops.translate(bm, vec=(0, 0, t), verts=[q for q in g["geom"] if isinstance(q, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    data = bpy.data.meshes.new("Top")
    bm.to_mesh(data)
    top = bpy.data.objects.new("Top", data)
    bpy.context.collection.objects.link(top)
    top.data.materials.append(k.m)
    parts.append(top)
    if lid:  # Flaps at the open end: two at the sides folded outwards, one hanging down in front.
        f = cm(2.0)
        parts += move([soft_box(0, f, -t / 2, t / 2, 0.02, h - 0.03, k, 0.006, 2)], (x1, y1 - t / 2, 0), turn=38)
        parts += move([soft_box(0, f * 0.8, -t / 2, t / 2, 0.02, h - 0.03, k, 0.006, 2)], (x1, y0 + t / 2, 0), turn=-74)
        parts += move([soft_box(0, f, y0 + 0.05, y1 - 0.05, 0, t, k, 0.006, 2)], (x1 - 0.02, 0, 0.01), roll=3)
    rng = random.Random(seed)
    n = len(colors)
    for i, c in enumerate(colors):
        y = y0 + t + (d - 2 * t) * (i + 0.5) / n
        one = crayon(c)
        slide = out_by * rng.uniform(0.75, 1.2)
        parts += move(one, (x1 - long / 2 + slide * long, y, t), turn=rng.uniform(-2.5, 2.5))
    return parts
