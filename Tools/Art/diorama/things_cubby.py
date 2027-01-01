"""The things around the cubby shelf: lunchboxes, the rug, toy blocks, rulers, bins, the backpack. Runs inside Blender, on top of real.py.

Everything stands on Z = 0 with its middle at X = Y = 0 and is in the scale of real.py (one unit is five centimetres).
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import kit
from kit import Mat, lathe, mesh, move, srgb
from real import (CRAYONS, Photo, at, cached, card, cm, crayon, eraser, ink, paper, plastic, shade, size, soft_box, steel, veneer)

TAU = math.tau


# ---- materials ---------------------------------------------------------------------------------------------------------

def _maths(m, how, a, b, clamp=False):
    n = m.node("ShaderNodeMath", operation=how, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            m.link(v, n.inputs[i])
    return n.outputs[0]


def _range(m, v, a, b, c=0.0, d=1.0):
    n = m.node("ShaderNodeMapRange")
    for k, q in (("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)):
        n.inputs[k].default_value = q
    m.link(v, n.inputs[0])
    return n.outputs[0]


def _mix(m, k, a, b):
    """a and b: a colour name or an output."""
    n = m.node("ShaderNodeMix", data_type="RGBA")
    for i, v in ((0, k), (6, a), (7, b)):
        if isinstance(v, str):
            n.inputs[i].default_value = (*srgb(v), 1)
        elif isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            m.link(v, n.inputs[i])
    return n.outputs[2]


def _edges(m, width):
    """1 on edges and corners, 0 on flat parts."""
    b, g, d = m.node("ShaderNodeBevel", samples=6), m.node("ShaderNodeNewGeometry"), m.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    b.inputs["Radius"].default_value = width
    m.link(b.outputs[0], d.inputs[0])
    m.link(g.outputs["Normal"], d.inputs[1])
    return _range(m, d.outputs["Value"], 0.995, 0.90)


def _place(m, axis):
    c, s = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeSeparateXYZ")
    m.link(c.outputs["Object"], s.inputs[0])
    return s.outputs[axis]


@cached
def moulded(color, rough=0.36, grain=0.0):
    """Satin plastic of a lunchbox that has been to school: orange peel, a few hair scratches, paler edges. grain: how deep the fine leathery texture of the mould is, 1.5 mm from dimple to dimple."""
    m = Mat("Moulded%s%s" % (color, grain), color, "Satin", rough)
    m.b.inputs["Subsurface Weight"].default_value = 0.06
    m.b.inputs["Subsurface Radius"].default_value = (0.08, 0.05, 0.04)
    m.b.inputs["Specular IOR Level"].default_value = 0.36
    cuts = None
    for turn, far in ((34, 0.735), (-52, 0.75), (8, 0.755)):
        c, q = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeMapping")
        q.inputs["Rotation"].default_value = (0, 0, math.radians(turn))
        q.inputs["Scale"].default_value = (1.5, 60, 3)
        n = m.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.6, 2
        m.link(c.outputs["Object"], q.inputs[0])
        m.link(q.outputs[0], n.inputs[0])
        k = _range(m, n.outputs[0], far, far + 0.03)
        cuts = k if cuts is None else _maths(m, "MAXIMUM", cuts, k)
    soft = m.noise((1, 1, 1), 1.1, 4, 0.6)
    base = _mix(m, _range(m, soft, 0.3, 0.7, 0, 0.35), color, shade(color, -0.12))
    pale = _maths(m, "MAXIMUM", _maths(m, "MULTIPLY", cuts, 0.22), _maths(m, "MULTIPLY", _edges(m, 0.03), 0.16))
    m.paint(_mix(m, pale, base, shade(color, 0.45)))
    m.link(_maths(m, "ADD", _range(m, soft, 0.3, 0.7, rough - 0.05, rough + 0.07), _maths(m, "MULTIPLY", cuts, 0.2)), m.b.inputs["Roughness"])
    m.bump(m.noise((1, 1, 1), 42, 2), 0.05, 0.003)
    if grain:
        m.bump(m.noise((1, 1, 1), 34, 2, 0.5), 0.45 * grain, 0.006)
    return m


@cached
def maple(color="#dcb27a", turn=0.0, wide=2.6):
    return Photo("Maple" + color + str(turn), "oak_veneer_01", color, wide, 0.75, 0.12, 1.0, turn, "Satin", 0.05, sat=0.8)


@cached
def yarn(fibre=1.0):
    """Wool. Its colour is painted on the points as 'Yarn'; U runs along the thread and V around it."""
    m = Mat("Wool%s" % fibre, "#ffffff", "Matte", 0.95)
    m.b.inputs["Sheen Weight"].default_value = 0.25
    m.b.inputs["Sheen Roughness"].default_value = 0.5
    a, uv, s = m.node("ShaderNodeAttribute"), m.node("ShaderNodeUVMap"), m.node("ShaderNodeSeparateXYZ")
    a.attribute_name = "Yarn"
    m.link(uv.outputs[0], s.inputs[0])
    twist = m.node("ShaderNodeMath", operation="SINE")
    m.link(_maths(m, "ADD", _maths(m, "MULTIPLY", s.outputs[0], TAU), _maths(m, "MULTIPLY", s.outputs[1], 3 * TAU)), twist.inputs[0])
    fuzz = m.noise((1, 1, 1), 38, 4, 0.75)
    v = m.node("ShaderNodeVectorMath", operation="SCALE")
    m.link(a.outputs["Color"], v.inputs[0])
    m.link(_maths(m, "MULTIPLY", _range(m, fuzz, 0.38, 0.62, 0.76, 1.12), _range(m, twist.outputs[0], -1, 0.2, 1 - 0.16 * fibre, 1.0)), v.inputs["Scale"])
    m.paint(v.outputs[0])
    m.bump(twist.outputs[0], 0.6 * fibre, 0.014)
    return m.bump(fuzz, 0.9 * fibre, 0.016)


@cached
def milky(color="#e9ecee", veil=0.27):
    """Thin frosted polypropylene: things behind it are pale and soft, and the light still gets in."""
    m = Mat("Milky" + color + str(veil), color, "Satin", 0.35)
    t = m.t
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    see = m.node("ShaderNodeBsdfRefraction")
    see.inputs["Roughness"].default_value, see.inputs["IOR"].default_value = 0.22, 1.06
    see.inputs["Color"].default_value = (0.97, 0.975, 0.98, 1)
    m.bump(m.noise((1, 1, 1), 3, 3), 0.05, 0.01)
    glow = m.node("ShaderNodeBsdfTranslucent")
    glow.inputs["Color"].default_value = (*srgb(color), 1)
    a, b, c = (m.node("ShaderNodeMixShader") for _ in range(3))
    a.inputs[0].default_value = 0.5
    m.link(m.b.outputs[0], a.inputs[1]); m.link(glow.outputs[0], a.inputs[2])
    edge = m.node("ShaderNodeLayerWeight")
    edge.inputs["Blend"].default_value = 0.35
    m.link(_range(m, edge.outputs["Facing"], 0.0, 1.0, veil, min(1, veil + 0.45)), b.inputs[0])
    m.link(see.outputs[0], b.inputs[1]); m.link(a.outputs[0], b.inputs[2])
    path, clear = m.node("ShaderNodeLightPath"), m.node("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (0.86, 0.87, 0.88, 1)
    k = _maths(m, "MAXIMUM", path.outputs["Is Shadow Ray"], path.outputs["Is Diffuse Ray"])
    m.link(k, c.inputs[0]); m.link(b.outputs[0], c.inputs[1]); m.link(clear.outputs[0], c.inputs[2])
    m.link(c.outputs[0], out.inputs[0])
    return m


@cached
def felt(color):
    m = Mat("Felt" + color, color, "Matte", 0.95).mottle(0.07, 9)
    m.b.inputs["Sheen Weight"].default_value = 0.2
    return m.bump(m.noise((1, 1, 1), 55, 5, 0.8), 0.6, 0.008)


@cached
def jeans(color="#2c4c72"):
    """Washed denim with paler seams."""
    m = Photo("Jeans" + color, "denim_fabric_04", color, 1.3, 1.5, 0.6, 1.0, tones=0.16)
    wash = m.noise((2.2, 2.2, 0.8), 3.2, 6, 0.75, 0.4)  # Paler streaks where it was washed and creased.
    m.shade = _mix(m, _range(m, wash, 0.42, 0.72, 0, 0.20), m.shade, "#7f9dbc")
    m.bump(m.noise((1.4, 1.4, 0.7), 2.4, 3, 0.55, 0.5), 0.55, 0.05)
    return m.worn("#a9bfd4", 0.8, 0.06)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def soft(points, n=5):
    """Rounds the corners of a line of (a, b, radius)."""
    out = []
    for i, (x, y, r) in enumerate(points):
        if not r or i in (0, len(points) - 1):
            out.append((x, y))
            continue
        p, a, b = np.array((x, y)), np.array(points[i - 1][:2], float), np.array(points[i + 1][:2], float)
        da, db = a - p, b - p
        la, lb = np.linalg.norm(da), np.linalg.norm(db)
        k = min(r, la * 0.49, lb * 0.49)
        a, b = p + da / la * k, p + db / lb * k
        for t in np.linspace(0, 1, n + 1):
            out.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * p + t * t * b))
    return out


def rounded(w, d, r, n=6):
    """The outline of a rectangle with round corners, counterclockwise."""
    r = min(r, w / 2 - 1e-4, d / 2 - 1e-4)
    return [(sx * (w / 2 - r) + math.cos(q) * r, sy * (d / 2 - r) + math.sin(q) * r)
            for sx, sy, a in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for q in np.linspace(a * math.pi / 2, (a + 1) * math.pi / 2, n + 1)]


def loft(rings, mat, ends=(True, True), name="Loft", flat=True):
    """A skin over rings that all have the same number of points."""
    n = len(rings[0])
    v = [tuple(p) for r in rings for p in r]
    f = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n)]
    f += [tuple(range(n))] * ends[0] + [tuple(range((len(rings) - 1) * n, len(rings) * n))] * ends[1]
    o = mesh(name, v, f, mat)
    if flat:
        o.modifiers.new("Flat", "WEIGHTED_NORMAL").keep_sharp = True
    return o


def tub(w, d, r, profile, mat, ends=(True, True), n=7, name="Tub"):
    """A box with round corners seen from above. profile: (how far in from w and d, height) from one end to the other."""
    return loft([[(x, y, z) for x, y in rounded(w - 2 * a, d - 2 * a, max(r - a, 0.012), n)] for a, z in profile], mat, ends, name)


def plaque(x0, x1, z0, z1, back, front, r, bevel, mat):
    """A plate with round corners on something upright; it faces the player."""
    p = [(0, back)] + [(bevel * (1 - math.cos(q)), front + bevel * (1 - math.sin(q))) for q in np.linspace(0, math.pi / 2, 5)]
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    return loft([[(cx + x, y, cz + z) for x, z in rounded(x1 - x0 - 2 * a, z1 - z0 - 2 * a, max(r - a, 0.01), 5)] for a, y in p], mat, name="Plaque")


def tubes(paths, thick, sides=5, turns=0.0, up=None, closed=False):
    """Many round threads at once: paths is (threads, points, 3). up: a direction the threads never take. closed: rings. Returns points, faces and U V, for one()."""
    p = np.asarray(paths, float)
    m, n = p.shape[:2]
    t = np.roll(p, -1, 1) - np.roll(p, 1, 1) if closed else np.gradient(p, axis=1)
    t /= np.linalg.norm(t, axis=2, keepdims=True) + 1e-9
    if up is None:
        up = np.where(np.abs(t[..., 2:]).mean(1, keepdims=True) > 0.7, (1.0, 0, 0), (0, 0, 1.0))
    a = np.cross(t, np.asarray(up, float))
    a /= np.linalg.norm(a, axis=2, keepdims=True) + 1e-9
    b = np.cross(a, t)
    q = np.arange(sides) / sides * TAU
    thick = np.broadcast_to(np.asarray(thick, float), (m, n))[..., None, None]
    v = p[:, :, None] + thick * (a[:, :, None] * np.cos(q)[:, None] + b[:, :, None] * np.sin(q)[:, None])
    i = np.arange(m * n * sides).reshape(m, n, sides)
    if closed:
        i = np.concatenate([i, i[:, :1]], 1)
    f = np.stack([i[:, :-1], np.roll(i, -1, 2)[:, :-1], np.roll(i, -1, 2)[:, 1:], i[:, 1:]], -1).reshape(-1, 4)
    uv = np.stack(np.broadcast_arrays(np.linspace(0, 1, n)[None, :, None] * (turns or 1), (q / TAU)[None, None]), -1)
    return v.reshape(-1, 3), f, np.broadcast_to(uv, (m, n, sides, 2)).reshape(-1, 2)


def one(name, verts, faces, mat, uv=None, color=None):
    """One mesh from big arrays, in a moment. Faces all have the same number of corners."""
    d = bpy.data.meshes.new(name)
    v, f = np.asarray(verts, np.float32), np.asarray(faces, np.int32)
    k = f.shape[1]
    d.vertices.add(len(v)); d.vertices.foreach_set("co", v.ravel())
    d.loops.add(f.size); d.loops.foreach_set("vertex_index", f.ravel())
    d.polygons.add(len(f)); d.polygons.foreach_set("loop_start", np.arange(0, f.size, k, dtype=np.int32))
    d.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    if uv is not None:
        d.uv_layers.new().data.foreach_set("uv", np.asarray(uv, np.float32)[f.ravel()].ravel())
    if color is not None:
        c = np.concatenate([np.asarray(color, np.float32), np.ones((len(v), 1), np.float32)], 1)
        d.color_attributes.new("Yarn", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
    d.update(calc_edges=True)
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    d.materials.append(mat.m)
    return o


def stitches(path, mat, long=0.055, gap=0.035, thick=0.009, out=(0, -1, 0)):
    """Sewing thread along a line of points: short pieces that dive into the cloth at both ends."""
    p = np.asarray(path, float)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    n = int(far[-1] / (long + gap))
    s = np.arange(n)[:, None] * (long + gap) + np.linspace(0, long, 5)[None]
    q = np.stack([np.interp(s, far, p[:, i]) for i in range(3)], -1)
    q += np.asarray(out, float) * (np.array([-0.6, 0.6, 1, 0.6, -0.6]) * thick)[None, :, None]
    v, f, _ = tubes(q, thick, 5)
    return one("Thread", v, f, mat)


def letters(words, high, mat, font, depth=0.0, outline=0.0, fat=0.0, fine=5):
    """Print lying on Z = 0, readable from the front, its middle at the origin. high: of a capital letter. outline: only the line around it."""
    c = bpy.data.curves.new("Letters", "FONT")
    c.body, c.size, c.resolution_u, c.offset = words, 1, fine, fat
    c.font = bpy.data.fonts.load(str(kit.FONTS / font), check_existing=True)
    c.space_character = 1.04
    o = bpy.data.objects.new("Letters", c)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.update()
    k = high / (o.dimensions.y if len(words) == 1 and words.isalpha() else 0.70)
    if outline:
        c.fill_mode, c.bevel_depth, c.bevel_resolution = "NONE", outline / k, 1
    else:
        c.extrude = depth / k
    o.scale = (k,) * 3
    o = kit.to_mesh(o)
    v = np.array([p.co for p in o.data.vertices])
    mid = (v.min(0) + v.max(0)) / 2
    o.data.transform(Matrix.Translation((-mid[0], -mid[1], 0)))
    return kit._finish(o, mat, 0, 1, smooth=False)


# ---- lunchboxes --------------------------------------------------------------------------------------------------------

LUNCH = (("#1b4f94", "#b8231e"), ("#b81c0e", "#2a7f3c"))  # The box and its handle.


def _finer(o):
    """More points inside flat print, so that it can be bent."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for _ in range(3):
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.03], cuts=1)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    return o


def _name_sticker(name):
    """A paper label, 6.4 x 3.4 cm, on which somebody has written a name."""
    w, d = cm(6.4), cm(3.4)
    slip = lambda a, z, mat: tub(w - 2 * a, d - 2 * a, 0.07, [(0, z - 0.003), (0, z)], mat, name="Sticker")
    out = [slip(0, 0.003, paper("#e6dcc6")), slip(cm(0.18), 0.0042, ink("#5f86a8")), slip(cm(0.26), 0.0054, paper("#ebe2ce"))]
    pen = ink("#3b3f56")
    out += move([letters("My name is", cm(0.24), ink("#5f86a8"), "Arial Rounded Bold.ttf")], (-w * 0.25, d * 0.27, 0.0062))
    out += move([letters(name, cm(0.95), pen, "Bradley Hand Bold.ttf", fat=0.02)], (0.02, -d * 0.06, 0.0062), turn=3)
    out.append(soft_box(-w * 0.38, w * 0.38, -d * 0.31 - 0.004, -d * 0.31 + 0.004, 0.005, 0.0062, ink("#9fb0bd"), 0, 1, "Line"))
    return out


def _star_sticker():
    """A star of 3.4 cm from a sheet of stickers, a little rubbed."""
    star = lambda r, z, mat: mesh("Star", [(math.sin(k * math.pi / 5) * r * (1 if k % 2 == 0 else 0.62), math.cos(k * math.pi / 5) * r * (1 if k % 2 == 0 else 0.62), z) for k in range(10)] + [(0, 0, z)], [(k, (k + 1) % 10, 10) for k in range(10)], mat, smooth=False)
    return [star(cm(1.7), 0.002, paper("#e2d6bd")), star(cm(1.35), 0.0032, Mat("StarPrint", "#d6a63c", "Satin", 0.45).mottle(0.08, 12))]


def lunchbox(color, grip, name=None):
    """A hard plastic lunchbox, 23.5 x 16.5 x 7 cm, from Y = -0.85 (the handle) to 2.45. It is made for a child's hand: the grip is 9.5 cm wide and 1.1 thick. Whoever gave it no name has put a star on it."""
    m, g, grained = moulded(color), moulded(grip), moulded(color, 0.42, 1.0)
    w, front, back = size("lunchbox")[0], -0.70, 2.45
    d, y = back - front, (back + front) / 2
    seam, r = 1.0, 0.34
    base = soft([(0.30, 0.0, 0), (0.10, 0.0, 0.07), (0.040, seam - 0.075, 0.02), (0.004, seam - 0.062, 0.016), (0.004, seam - 0.012, 0.014), (0.05, seam - 0.004, 0)], 4)
    lid = soft([(0.05, seam - 0.004, 0), (0.0, seam + 0.006, 0.014), (0.0, seam + 0.060, 0.016), (0.026, seam + 0.066, 0.008), (0.030, seam + 0.085, 0.02), (0.045, 1.386, 0.13), (0.19, 1.388, 0.016),
                (0.205, 1.366, 0.012), (0.232, 1.366, 0.012), (0.25, 1.395, 0.018), (0.34, 1.395, 0)], 5)
    out = [tub(w, d, r, base, grained, name="Tub"), tub(w, d, r, lid, m, name="Lid"), tub(w, d, r, [(0.285, 1.39), (0.285, 1.397), (0.29, 1.4)], grained, name="Panel")]
    out += move(_name_sticker(name), (w * 0.24, d * 0.20, 1.4), turn=-5) if name else move(_star_sticker(), (w * 0.31, d * 0.24, 1.4), turn=9)
    move(out, (0, y, 0))
    # Two latches: a plate over the seam with its button in a square hole.
    dark = Mat("Gap" + color, shade(color, -0.6), "Matte", 0.8)
    for s in (-1, 1):
        out += move([plaque(-0.27, 0.27, 0.60, 1.21, front + 0.06, front - 0.055, 0.07, 0.028, m),
                     plaque(-0.155, 0.155, 0.675, 0.945, front - 0.03, front - 0.066, 0.03, 0.012, m),
                     plaque(-0.115, 0.115, 0.712, 0.908, front - 0.04, front - 0.083, 0.025, 0.018, m),
                     plaque(-0.132, 0.132, 0.696, 0.924, front - 0.05, front - 0.0675, 0.02, 0.001, dark)], (s * 1.68, 0, 0))
    # Hinges and the handle that hangs from them.
    hx, hz = 1.085, 0.70
    for s in (-1, 1):
        out.append(plaque(s * hx - 0.13, s * hx + 0.13, hz - 0.105, hz + 0.105, front + 0.06, front - 0.105, 0.045, 0.035, m))
    gx = hx - 0.215
    out += [kit.cylinder(0.036, gx - 0.04, hx - 0.06, g, (front - 0.066, hz + 0.005), 20, bevel=0.01, axis="X"), kit.cylinder(0.036, -hx + 0.06, -gx + 0.04, g, (front - 0.066, hz + 0.005), 20, bevel=0.01, axis="X")]
    line = soft([(-gx, hz + 0.09, 0), (-gx, 0.265, 0.17), (gx, 0.265, 0.17), (gx, hz + 0.09, 0)], 9)
    p = np.array(line)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    s = np.linspace(0, far[-1], 90)
    p = np.stack([np.interp(s, far, p[:, i]) for i in (0, 1)], 1)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    rings = []
    for (x, z), (tx, tz) in zip(p, t):
        k = 1 / (1 + math.exp((abs(x) - 0.62) * 22))  # The grip is thicker and sags a little.
        wide, deep = 0.145 + 0.075 * k, 0.092 + 0.076 * k
        rings.append([(x - tz * a, front - 0.066 + b, z - 0.022 * k + tx * a) for a, b in rounded(wide, deep, 0.036 + 0.03 * k, 4)])
    out.append(loft(rings, g, name="Handle"))
    return out


def lunchboxes():
    """Two lunchboxes side by side, 9.5 x 3.3 x 1.4, with the front at Y = -0.85."""
    (a, b), (c, d) = LUNCH
    return move(lunchbox(a, b, name="Milo"), (-2.4, 0, 0)) + move(lunchbox(c, d), (2.4, 0, 0))


# ---- wood --------------------------------------------------------------------------------------------------------------

@cached
def _blockwood(color):
    """Maple whose front is painted: the paint stops at the edges and is chipped there."""
    m = Photo("Block" + color, "oak_veneer_01", "#cf9d66", 2.4, 0.9, 0.14, 1.0, 0.0, "Satin", 0.05, axes=(0, 90, 0), sat=0.8)
    y = _place(m, 1)
    chip = m.noise((1, 1, 1), 7, 6, 0.75)
    fine = m.noise((1, 1, 1), 40, 3, 0.7)
    reach = _maths(m, "ADD", y, _maths(m, "MULTIPLY", _range(m, chip, 0.35, 0.72, -0.004, 0.012), 1.0))
    k = _range(m, reach, -0.470, -0.476)
    rub = _maths(m, "MULTIPLY", _edges(m, 0.02), _range(m, chip, 0.55, 0.63))
    k = _maths(m, "MULTIPLY", k, _maths(m, "SUBTRACT", 1.0, _maths(m, "MULTIPLY", rub, 0.85)))
    k = _maths(m, "MULTIPLY", k, _range(m, fine, 0.72, 0.66, 0.6, 1.0))
    tone = _mix(m, _range(m, chip, 0.3, 0.7), shade(color, -0.10), shade(color, 0.05))
    m.shade = _mix(m, k, m.shade, tone)
    return m.paint(m.shade)


def toy_block(letter="A", color="#c5281f"):
    """A maple cube of 1.0 with a raised, painted frame and letter in front and burnt outlines on the top and the right."""
    m = _blockwood(color)
    r, k, deep = 0.055, 0.115, -0.462
    prof = [(r * (1 - math.sin(q)), 0.5 - r * (1 - math.cos(q))) for q in np.linspace(0, math.pi / 2, 6)]
    prof += [(r * (1 - math.cos(q)), -0.5 + r * (1 - math.sin(q))) for q in np.linspace(0, math.pi / 2, 6)]
    rings = [[(x, y, 0.5 + z) for x, z in rounded(1 - 2 * a, 1 - 2 * a, max(0.05, 0.075 - a * 0.5), 5)] for a, y in prof]
    rings += [[(x, y, 0.5 + z) for x, z in rounded(1 - 2 * a, 1 - 2 * a, q, 5)] for a, y, q in ((k, -0.5, 0.045), (k + 0.006, -0.494, 0.042), (k + 0.012, deep - 0.004, 0.04), (k + 0.02, deep, 0.036))]
    out = [loft(rings, m, name="Block")]
    # The sunk field has the lines of the cutter.
    lines, z = [], k + 0.045
    rng = random.Random(3)
    while z < 1 - k - 0.03:
        lines.append([(-0.5 + k + 0.015, deep + 0.0015, z), (0, deep + 0.0015, z + rng.uniform(-0.004, 0.004)), (0.5 - k - 0.015, deep + 0.0015, z)])
        z += rng.uniform(0.028, 0.05)
    v, f, _ = tubes(lines, 0.0035, 5)
    out.append(one("Grooves", v, f, Mat("Groove", "#b98a52", "Matte", 0.8)))
    paint = Mat("BlockPaint" + color, color, "Satin", 0.45).mottle(0.10, 9)
    paint.paint(_mix(paint, _maths(paint, "MULTIPLY", _edges(paint, 0.012), _range(paint, paint.noise((1, 1, 1), 16, 5, 0.7), 0.45, 0.6)), color, "#e0a78a"))
    paint.bump(paint.noise((1, 1, 1), 30, 4), 0.08, 0.004)
    a = letters(letter, 0.54, paint, "SuperClarendon.ttc", 0.018, fat=0.012)
    a.data.transform(Matrix.Diagonal((1.04, 1, 1, 1)))
    b = a.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method = 0.006, 2, "ANGLE"
    out += move([a], (0, deep - 0.016, 0.5), tilt=90)
    burnt = Mat("Burnt", "#8a4326", "Matte", 0.75).mottle(0.25, 12)
    out += move([letters(letter, 0.46, burnt, "SuperClarendon.ttc", outline=0.0065)], (0, 0.02, 1.0))
    side = letters(letter, 0.46, burnt, "SuperClarendon.ttc", outline=0.0065)
    move([side], tilt=90)
    out += move([side], (0.5, 0, 0.5), turn=90)
    return out


def ruler(length=6.2, seed=1, color="#cd9a64"):
    """A wooden school ruler along X on Z = 0. Centimetres on the thin front edge, inches along the back, both readable from the front."""
    w, t = cm(3.4), cm(0.4)
    a, b = -w / 2, w / 2
    lip, slope = cm(0.13), a + cm(0.75)
    prof = soft([(a, lip * 0.5, 0), (a, lip, 0.006), (slope, t, 0.02), (b, t, 0.014), (b, 0, 0.012), (a, 0, 0.008), (a, lip * 0.5, 0)], 3)[:-1]
    m = Photo("Ruler" + color, "oak_veneer_01", color, 2.6, 1.15, 0.14, 0.95, 0.0, "Satin", 0.07, sat=0.8)
    x0, x1 = -length / 2, length / 2
    out = [loft([[(x, y + (0 if e else 0), z) for y, z in prof] for x, e in ((x0, 0), (x1, 0))], m, name="Ruler")]
    b_ = out[0].modifiers.new("Bevel", "BEVEL")
    b_.width, b_.segments, b_.limit_method, b_.angle_limit = 0.008, 2, "ANGLE", math.radians(60)
    out[0].modifiers.move(1, 0)
    rng = random.Random(seed)
    n = int((length - cm(1.0)) / cm(1) + 1e-6)
    s = -n * cm(1) / 2
    top = lambda y: (t if y >= slope else lip + (y - a) / (slope - a) * (t - lip)) + 0.0016
    v, f = [], []

    def tick(x, y0, y1, thick):
        ys = sorted({y0, y1} | ({slope} if y0 < slope < y1 else set()))
        for p, q in zip(ys, ys[1:]):
            i = len(v)
            v.extend([(x - thick, p, top(p)), (x + thick, p, top(p)), (x + thick, q, top(q)), (x - thick, q, top(q))])
            f.append((i, i + 1, i + 2, i + 3))

    for i in range(n * 10 + 1):  # Millimetres, half and whole centimetres.
        long = 0.42 if i % 10 == 0 else 0.30 if i % 5 == 0 else 0.19
        tick(s + i * cm(0.1), a + 0.012, a + 0.012 + w * long * rng.uniform(0.97, 1.03), 0.0030 if i % 5 else 0.0046)
    e = cm(2.54) / 16
    for i in range(int(n * cm(1) / e) + 1):  # Sixteenths, eighths, quarters, halves and inches.
        long = 0.36 if i % 16 == 0 else 0.28 if i % 8 == 0 else 0.21 if i % 4 == 0 else 0.15 if i % 2 == 0 else 0.10
        tick(s + i * e, b - 0.012 - w * long * rng.uniform(0.97, 1.03), b - 0.012, 0.0036)
    dark = Mat("RulerBurn", "#3c2415", "Matte", 0.8).mottle(0.35, 14)
    out.append(mesh("Ticks", v, f, dark, smooth=False))
    font = "Georgia.ttf"
    for i in range(1, n + 1):
        if s + i * cm(1) < x1 - 0.10:
            out += move([letters(str(i), 0.08, dark, font, fat=0.012, fine=2)], (s + i * cm(1) - 0.002, a + w * 0.42 + 0.058, t + 0.001), turn=rng.uniform(-1.5, 1.5))
    for i in range(1, int(n * cm(1) / (16 * e)) + 1):
        if s + i * 16 * e < x1 - 0.12:
            out += move([letters(str(i), 0.10, dark, font, fat=0.012, fine=2)], (s + i * 16 * e + 0.055, b - w * 0.28, t + 0.001))
    out += move([letters("cm", 0.05, dark, font, fine=2)], (s + 0.05, a + w * 0.42 + 0.05, t + 0.001))
    out += move([letters("in", 0.055, dark, font, fine=2)], (s + 0.06, b - w * 0.44, t + 0.001))
    return out


def _brick(color, w, d, h):
    """A painted building block, worn at the edges."""
    m = Mat("Brick" + color, color, "Satin", 0.42).mottle(0.05, 3)
    rub = _maths(m, "MULTIPLY", _edges(m, 0.10), _range(m, m.noise((1, 1, 1), 9, 5, 0.7), 0.44, 0.52))
    m.paint(_mix(m, _range(m, rub, 0.30, 0.42), color, "#c08a50"))
    m.bump(m.noise((1, 12, 12), 3, 4, 0.7), 0.35, 0.010)
    return soft_box(-w / 2, w / 2, -d / 2, d / 2, 0, h, m, 0.05, 4, "Brick")


def ruler_ramp(down=False):
    """Three rulers next to each other from the floor at X = -1.5 to 1.4 high at X = 1.5, leaning on two building blocks. 3.0 x 2.05."""
    angle = math.atan2(1.4, 3.0)
    t, w, toe = cm(0.4), cm(3.4), -1.41  # The lower end sinks a little into what it stands on.
    s = -1 if down else 1
    long = (1.5 - toe) / math.cos(angle)
    out = []
    rng = random.Random(5)
    for i, tone in enumerate(("#cd9a64", "#b58150", "#d6a87a")):
        slip = (-0.025, -0.07, -0.04)[i]
        one_ = ruler(long + slip, seed=i, color=tone)
        # The middle of its upper side lies on the line of the ramp.
        mid = (toe + (1.5 + slip * math.cos(angle))) / 2
        x, z = mid, (mid + 1.5) / 3.0 * 1.4
        up = np.array([-math.sin(angle), math.cos(angle)]) * t
        move(one_, (s * (x - up[0]), -0.85 + w / 2 + i * (w + 0.003), z - up[1]), turn=0, roll=-s * math.degrees(angle))
        out += move(one_, turn=rng.uniform(-0.25, 0.25))
    h = 0.80
    x = (h + t / math.cos(angle)) / 1.4 * 3.0 - 1.5
    for y, d, c, q in ((-0.33, 0.94, "#2f6fb0", 0.0), (0.68, 0.94, "#d8a52c", 0.03)):
        out += move([_brick(c, 0.95, d, h)], (s * (x + 0.475 + 0.02 + q), y, 0), turn=s * q * 20)
    return out


# ---- the rug -----------------------------------------------------------------------------------------------------------

CHECK = 1.15
WOOL = {"cream": "#eadcc5", "pink": "#e39b94", "blue": "#96b6c5", "yellow": "#e8c581", "mint": "#a2c9ae", "lilac": "#b9a4bb"}
CHECKS = (("pink", "blue"), ("yellow", "pink"), ("mint", "pink"), ("blue", "yellow"), ("pink", "mint"), ("mint", "blue"), ("yellow", "pink"))


def _wool(names):
    return np.array([srgb(WOOL[n]) for n in names])


def _knots(x, y, z, rng, color, a, b, c, slant):
    """Plump half knots of yarn at these places, as arrays for one()."""
    n, nu, nv = len(x), 9, 8
    u, v = np.linspace(-1, 1, nu), np.linspace(-0.15, 1.15, nv) * math.pi
    r = np.sqrt(np.maximum(1 - np.abs(u) ** 3.0, 0.004))
    px = np.broadcast_to(u[:, None], (nu, nv))
    py, pz = r[:, None] * np.cos(v), r[:, None] * np.sin(v)
    q = slant + rng.normal(0, 0.10, n)
    g = 1 + np.clip(rng.normal(0, 0.055, (3, n)), -0.12, 0.05)
    X, Y, Z = (px[None] * (a * g[0])[:, None, None], py[None] * (b * g[1])[:, None, None], pz[None] * (c * g[2])[:, None, None])
    co, si = np.cos(q)[:, None, None], np.sin(q)[:, None, None]
    P = np.stack([x[:, None, None] + X * co - Y * si, y[:, None, None] + X * si + Y * co, z[:, None, None] + Z], -1)
    i = np.arange(n * nu * nv).reshape(n, nu, nv)
    f = np.stack([i[:, :-1, :-1], i[:, 1:, :-1], i[:, 1:, 1:], i[:, :-1, 1:]], -1).reshape(-1, 4)
    uv = np.stack([px * 0.45, np.broadcast_to(v / TAU * 1.7, (nu, nv))], -1)
    uv = np.broadcast_to(uv, (n, nu, nv, 2)).reshape(-1, 2)
    return P.reshape(-1, 3), f, uv, np.repeat(color, nu * nv, 0)


def _wave(x, y, seed, size=1.0):
    """Smooth unevenness between about -1 and 1."""
    r = np.random.default_rng(seed)
    return sum(np.sin((x * math.cos(k) + y * math.sin(k)) * f / size + p) for k, f, p in zip(r.uniform(0, TAU, 5), r.uniform(1.0, 5.0, 5), r.uniform(0, TAU, 5))) / 3


def rug(x0, x1, y0=-0.6, y1=9.4):
    """The pastel rug, knot by knot: 155 x 50 cm, and it goes on under the cubby shelf. One mesh; the checks belong to world X, so that pieces of it fit together."""
    rng = np.random.default_rng(7)
    dx, dy = CHECK / 11, CHECK / 10
    i, j = np.meshgrid(np.arange(math.ceil(x0 / dx), math.floor(x1 / dx)), np.arange(round((y1 - y0) / dy)))
    i, j = i.ravel(), j.ravel()
    x = (i + 0.5) * dx + rng.normal(0, 0.006, len(i)) + 0.010 * _wave(i * dx, j * dy, 3)
    y = y0 + (j + 0.5) * dy + ((i * 0.36) % 1 - 0.4) * dy + rng.normal(0, 0.006, len(i)) + 0.014 * _wave(i * dx, j * dy, 4)
    z = -0.044 + 0.005 * _wave(i * dx, j * dy, 5, 1.6) + np.clip(rng.normal(0, 0.003, len(i)), -0.006, 0.005)
    ci, cj = np.floor_divide(i, 11), np.maximum((y - y0 - dy * 0.35) // CHECK, 0).astype(int)
    names = np.where((ci + cj) % 2 == 0, np.array([CHECKS[a % len(CHECKS)][(b // 2) % 2] for a, b in zip(cj, ci)]), "cream")
    color = _wool(names) * rng.normal(1, 0.045, (len(i), 1)) * (1 + 0.05 * _wave(i * dx, j * dy, 2, 0.8))[:, None]
    parts = [_knots(x, y, z, rng, color, dx * 0.70, dy * 0.50, 0.062, 0.36)]
    # The hem: yarn ends that turn down over the front edge.
    first = j == 0
    hx, hc = x[first], color[first]
    hx, hc = np.concatenate([hx - dx * 0.25, hx + dx * 0.25]), np.concatenate([hc, hc]) * 0.97
    s = np.linspace(0, 1, 7)
    lean = rng.normal(0, 0.022, len(hx))
    path = np.stack(np.broadcast_arrays(hx[:, None] + lean[:, None] * s, y0 + 0.05 - 0.075 * np.sin(s * 1.75) - 0.012 * s, -0.008 - 0.078 * s ** 1.6 + 0.012 * np.sin(s * math.pi)), -1)
    path = path + rng.normal(0, 0.003, path.shape)
    v, f, uv = tubes(path, 0.034 * np.minimum(1, (1 - s) * 5) ** 0.5, 7, 1, (1, 0, 0))
    parts.append((v, f, uv, np.repeat(hc, len(s) * 7, 0)))
    # Loose fibres that stand off the yarn.
    k = 9
    m = len(x) * k
    fx, fy = np.repeat(x, k) + rng.uniform(-0.05, 0.05, m), np.repeat(y, k) + rng.uniform(-0.05, 0.05, m)
    q, up, long = rng.uniform(0, TAU, m), rng.uniform(0.0, 0.7, m), rng.uniform(0.02, 0.055, m)
    start = np.stack([fx, fy, np.repeat(z, k) + 0.052], -1)
    way = np.stack([np.cos(q) * np.cos(up), np.sin(q) * np.cos(up), np.sin(up)], -1)
    bend = rng.normal(0, 0.012, (m, 3))
    side = np.cross(way, (0, 0, 1.0)) * 0.0010
    p = [start - way * long[:, None] * 0.4, start + bend, start + way * long[:, None] * 0.6 - (0, 0, 0.012)]
    v = np.stack([p[0] - side, p[0] + side, p[1] - side, p[1] + side, p[2] - side, p[2] + side], 1)
    v[..., 2] = np.minimum(v[..., 2], 0.04)
    b = np.arange(m)[:, None] * 6
    f = np.concatenate([b + (0, 1, 3, 2), b + (2, 3, 5, 4)])
    parts.append((v.reshape(-1, 3), f, np.zeros((m * 6, 2)), np.repeat(np.repeat(color, k, 0) * 1.04, 6, 0)))
    at_, V, F, U, C = 0, [], [], [], []
    for v, f, uv, c in parts:
        V.append(v); F.append(f + at_); U.append(uv); C.append(c)
        at_ += len(v)
    backing = Mat("RugBack", "#b79f7c", "Matte", 0.95)
    return [one("Rug", np.concatenate(V), np.concatenate(F), yarn(), np.concatenate(U), np.concatenate(C)),
            soft_box(x0, x1, y0 + 0.02, y1, -0.079, -0.03, backing, 0.01, 1, "Backing")]


def fringe(x0, x1, y=-0.6, z=-0.08, colors=("cream", "pink", "blue", "cream", "yellow", "pink", "mint", "cream", "lilac")):
    """Knotted tassels in front of the rug's edge, lying on the floor."""
    rng = np.random.default_rng(11)
    pitch = 0.2
    n = int((x1 - x0) / pitch)
    first = math.floor(x0 / pitch)
    cx = (np.arange(n) + first + 0.5) * pitch + rng.normal(0, 0.012, n) + (x0 - first * pitch) * 0
    names = [colors[(k + first) % len(colors)] for k in range(n)]
    base = _wool(names)
    strands, pts = 11, 12
    s = np.linspace(0, 1, pts)
    sway, long = rng.normal(0, 0.03, n), rng.uniform(0.42, 0.50, n)
    k = np.repeat(np.arange(n), strands)
    q, r = rng.uniform(0, TAU, len(k)), np.sqrt(rng.uniform(0, 1, len(k)))
    ox, oz = np.cos(q) * r, np.abs(np.sin(q)) * r
    spread = 0.036 + 0.044 * np.clip((s - 0.10) / 0.5, 0, 1) ** 0.8 - 0.012 * np.clip((s - 0.6) / 0.4, 0, 1)
    own = long[k] * rng.uniform(0.88, 1.05, len(k))
    X = cx[k][:, None] + ox[:, None] * spread + (sway[k] + rng.normal(0, 0.016, len(k)))[:, None] * s ** 1.6 + 0.006 * np.sin(s * 9 + q[:, None])
    Y = y + 0.01 - own[:, None] * s
    Z = z + 0.012 + (0.062 * np.exp(-s * 5) + 0.012)[None] + oz[:, None] * spread * 0.75 * (1 - 0.35 * s)
    path = np.stack([X, Y, Z], -1)
    v, f, uv = tubes(path, 0.019 * np.minimum(1, (1 - s) * 14) ** 0.5, 7, 6)
    c = np.repeat(base[k] * rng.normal(1, 0.06, (len(k), 1)), pts * 7, 0)
    parts = [(v, f, uv, c)]
    # The knot: three turns around the neck.
    a = np.linspace(-0.25, 1.25, 11) * math.pi
    for w in range(3):
        path = np.stack([cx[:, None] + np.cos(a) * 0.050, np.broadcast_to(y - 0.030 - 0.021 * w + 0.010 * np.cos(a), (n, 11)), np.broadcast_to(z + 0.055 + np.sin(a) * 0.050, (n, 11))], -1)
        v, f, uv = tubes(path + rng.normal(0, 0.002, path.shape), 0.0145, 6, 5, (0, 1, 0))
        parts.append((v, f, uv, np.repeat(base * 0.98, 11 * 6, 0)))
    at_, V, F, U, C = 0, [], [], [], []
    for v, f, uv, c in parts:
        V.append(v); F.append(f + at_); U.append(uv); C.append(c)
        at_ += len(v)
    return [one("Fringe", np.concatenate(V), np.concatenate(F), yarn(0.7), np.concatenate(U), np.concatenate(C))]


def floorboards(x0, x1, y0, y1, z=-0.08):
    """The classroom floor: varnished boards that run away from the player."""
    out = []
    wide = 2.35
    tones = ("#92602f", "#875629", "#996636", "#8d5a2c")
    for i in range(math.floor(x0 / wide), math.ceil(x1 / wide)):
        a, b = max(x0, i * wide + 0.012), min(x1, (i + 1) * wide - 0.012)
        if b - a > 0.02:
            rng = random.Random(i)
            m = Photo("Floor%d" % i, "oak_veneer_01", tones[i % 4], 7.0, 1.15, 0.18, 0.62, 90, "Satin", 0.12, sat=0.7)
            cut = y0 + rng.uniform(0.2, 0.8) * (y1 - y0) if y1 - y0 > 9 else y1
            out.append(soft_box(a, b, y0, cut - 0.01 * (cut < y1), z - 0.3, z, m, 0.012, 2, "Board"))
            if cut < y1:
                out.append(soft_box(a, b, cut + 0.01, y1, z - 0.3, z, m, 0.012, 2, "Board"))
    out.append(soft_box(x0, x1, y0, y1, z - 0.4, z - 0.05, Mat("FloorGap", "#2c1a0e", "Matte", 0.9), 0, 1, "Gap"))
    return out


# ---- small things ------------------------------------------------------------------------------------------------------

def tape_roll(color="#e58a8f", d=None, w=None, stand=False, stripes=True):
    """A roll of washi tape lying flat; stand: on its edge, its hole facing the player."""
    a, b = size("tape")
    d, w = d or a, w or b
    r, core = d / 2, max(d / 2 * 0.62, d / 2 - 0.20)
    m = Mat("Washi" + color, color, "Satin", 0.55).mottle(0.05, 5)
    side = Mat("WashiSide" + color, shade(color, 0.12), "Matte", 0.8)
    c, l = side.node("ShaderNodeTexCoord"), side.node("ShaderNodeVectorMath", operation="LENGTH")
    flat = side.node("ShaderNodeVectorMath", operation="MULTIPLY")
    flat.inputs[1].default_value = (1, 1, 0)
    side.link(c.outputs["Object"], flat.inputs[0]); side.link(flat.outputs[0], l.inputs[0])
    n = side.node("ShaderNodeTexNoise", noise_dimensions="1D")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 70, 3
    side.link(l.outputs["Value"], n.inputs["W"])
    side.paint(side.ramp(n.outputs[0], [(0.3, shade(color, -0.10)), (0.6, shade(color, 0.20))]))
    side.bump(n.outputs[0], 0.3, 0.006)
    k = card("#c9a677")
    out = [lathe(soft([(core + 0.03, 0.004, 0), (r - 0.012, 0.004, 0), (r, 0.018, 0)], 2), side, sides=72), lathe([(r, 0.018), (r, w - 0.018)], m, sides=72),
           lathe([(r, w - 0.018), (r - 0.012, w - 0.004), (core + 0.03, w - 0.004)], side, sides=72),
           lathe(soft([(core + 0.032, w - 0.006, 0), (core + 0.032, w, 0.004), (core, w, 0.006), (core, 0, 0.006), (core + 0.032, 0, 0.004), (core + 0.032, 0.006, 0)], 3), k, sides=72)]
    if stripes:
        pale = Mat("WashiPrint", "#f7efe2", "Satin", 0.55)
        out += [lathe([(r, w * q - w * 0.05), (r + 0.0022, w * q - w * 0.05 + 0.002), (r + 0.0022, w * q + w * 0.05 - 0.002), (r, w * q + w * 0.05)], pale, sides=72) for q in (0.24, 0.5, 0.76)]
    # The loose end.
    q = np.linspace(math.radians(-62), math.radians(-48), 6)
    rr = r + 0.004 + np.linspace(0, 0.03, 6) ** 1.2
    v = [(math.cos(a) * h, math.sin(a) * h, z) for a, h in zip(q, rr) for z in (0.02, w - 0.02)]
    out.append(mesh("End", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(5)], m))
    return move(out, (0, w / 2, r), tilt=90) if stand else out


def felt_marker(color="#c22f33"):
    """A felt pen with its cap on, along X on Z = 0, the cap to the right."""
    long, d = size("marker")
    r = d / 2
    body = plastic("#efe9de", 0.38)
    cap = plastic(color, 0.30)
    a, b = 0.0, long * 0.70
    out = [lathe(soft([(0, 0, 0), (r * 0.72, 0.0, 0.02), (r * 0.80, 0.07, 0.01), (r * 0.80, 0.09, 0), (r * 0.94, 0.10, 0.012), (r * 0.94, b + 0.1, 0)], 4), body, sides=48),
           lathe(soft([(0, -0.012, 0), (r * 0.60, -0.012, 0.012), (r * 0.60, 0.05, 0)], 4), cap, sides=48),
           lathe(soft([(r * 0.90, b, 0), (r, b, 0.010), (r, b + 0.05, 0), (r * 0.975, b + 0.056, 0), (r * 0.955, long - 0.16, 0.06), (r * 0.66, long, 0.05), (0, long, 0)], 5), cap, sides=48)]
    print_ = Mat("MarkerPrint" + color, color, "Satin", 0.45)
    out += [lathe([(r * 0.94, p), (r * 0.945, p + 0.002), (r * 0.945, q - 0.002), (r * 0.94, q)], print_, sides=48) for p, q in ((0.26, 0.34), (0.37, 0.39), (b - 0.42, b - 0.08))]
    word = _finer(letters("washable", 0.085, print_, "Arial Rounded Bold.ttf"))
    n = np.array([v.co for v in word.data.vertices])
    q = n[:, 1] / (r * 0.945)
    tilt = math.radians(38)  # Bent around the pen, a bit to the front.
    word.data.vertices.foreach_set("co", np.stack([-np.cos(q - tilt) * r * 0.958, np.sin(q - tilt) * r * 0.958, n[:, 0] + long * 0.33], 1).astype(np.float32).ravel())
    out.append(word)
    return move(out, (-long / 2, 0, r), roll=90)


def sharpener(color="#b9b7b1"):
    """A little metal wedge sharpener, along X, with its blade on top."""
    w, d, h = cm(2.5), cm(1.5), cm(1.1)
    m = steel(color, 0.36)
    prof = [(-d / 2, 0), (d / 2, 0), (d / 2, h * 0.72), (d * 0.30, h), (-d * 0.30, h), (-d / 2, h * 0.72)]
    pinch = lambda x: 1 - 0.16 * math.exp(-(x / (w * 0.22)) ** 2)
    out = [loft([[(x, y * pinch(x), z) for y, z in prof] for x in np.linspace(-w / 2, w / 2, 15)], m, name="Sharpener")]
    b = out[0].modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method, b.angle_limit = 0.012, 2, "ANGLE", math.radians(35)
    out[0].modifiers.move(1, 0)
    hole = Mat("Hole", "#1d1a18", "Matte", 0.9)
    out.append(kit.cylinder(cm(0.42), w / 2 - 0.02, w / 2 + 0.002, hole, (0, h * 0.5), 32, bevel=0, axis="X"))
    out += move([soft_box(-w * 0.40, w * 0.40, -0.075, 0.075, 0, 0.012, steel("#d9d8d4", 0.16), 0.003, 1, "Blade")], (0, -0.012, h), turn=7)
    out += move([lathe(soft([(0.034, 0, 0), (0.034, 0.014, 0.006), (0, 0.016, 0)], 3), steel("#a9a59c", 0.3), sides=24), soft_box(-0.028, 0.028, -0.004, 0.004, 0.013, 0.018, hole, 0, 1, "Slot")], (0.02, -0.01, h + 0.010), turn=30)
    return out


def low_row(w=10.5):
    """A loose row of small things lying along X, 0.75 deep, its front at Y = -0.375."""
    tape = cm(3.7)
    c = CRAYONS
    lie = lambda i, x, y, t, z=0.0, tilt=0.0: at(crayon(c[i]), x, y, z, t, tilt)
    pile = lambda a, b, d: lie(a, 0.0, -0.23, 1.5) + lie(b, 0.07, 0.045, -2.0) + lie(d, -0.05, 0.255, 1.0)
    items = [(1.98, pile(0, 4, 2)), (tape, tape_roll("#6fb3a6", tape, cm(1.5))),
             (2.8, at(felt_marker("#6a48a8"), 0, -0.19, 0, 1.2) + at(felt_marker("#2f8fc4"), -0.02, 0.19, 0, 180.8)),
             (0.5, at(sharpener(), 0, -0.05, 0, 12)), (1.3, at(eraser(), 0, 0.0, 0, -2.0)),
             (tape, tape_roll("#e58a8f", tape, cm(1.9))), (1.98, pile(3, 1, 6))]
    if w < 10:  # A shorter row leaves things out from the right.
        while sum(a for a, _ in items) + 0.05 * len(items) > w:
            for o in items.pop()[1]:
                bpy.data.objects.remove(o)
    free = w - sum(a for a, _ in items)
    weights = [1.0, 1.5, 0.7, 1.2, 0.8, 1.4][:len(items) - 1]
    x, out = -w / 2, []
    for i, (a, o) in enumerate(items):
        out += move(o, (x + a / 2, 0, 0))
        x += a + (free * weights[i] / sum(weights) if i < len(weights) else 0)
    return out


def glue_bottle():
    """White school glue, 2.6 high, with an orange twist cap."""
    white = Mat("GlueBottle", "#f3f1ea", "Satin", 0.33)
    white.b.inputs["Subsurface Weight"].default_value = 0.35
    white.b.inputs["Subsurface Radius"].default_value = (0.12, 0.10, 0.08)
    white.bump(white.noise((1, 1, 1), 2.2, 3), 0.12, 0.02)
    orange = plastic("#dd5f10", 0.33)
    rings = []
    for a, z in soft([(0.16, 0.0, 0), (0.05, 0.0, 0.05), (0.0, 0.07, 0.05), (0.0, 1.62, 0.22), (0.22, 1.86, 0.10), (0.31, 1.90, 0.02), (0.31, 1.97, 0)], 6):
        rings.append([(x, y, z) for x, y in rounded(1.15 - 2 * a, 0.72 - a * 1.05, max(0.33 - a * 0.35, 0.18), 10)])
    out = [loft(rings, white, name="Bottle")]
    out.append(lathe(soft([(0.0, 1.95, 0), (0.285, 1.95, 0.02), (0.285, 2.13, 0.03), (0.20, 2.17, 0.03), (0.13, 2.42, 0.03), (0.105, 2.58, 0.02), (0.06, 2.60, 0.01), (0, 2.60, 0)], 4), orange, sides=60))
    for i in range(30):
        q = i / 30 * TAU
        out.append(kit.cylinder(0.014, 1.97, 2.11, orange, (math.cos(q) * 0.286, math.sin(q) * 0.286), 8, bevel=0.004))
    # The label is bent around the front.
    wide, z0, z1, y = 1.02, 0.28, 1.42, -0.3605
    label = Mat("GlueLabel", "#2b63ad", "Satin", 0.42).mottle(0.04, 4)
    pale = Mat("GluePaper", "#f8f4e8", "Satin", 0.5)

    def around(x):
        """X on the paper to a place on the bottle."""
        f, r = 1.15 / 2 - 0.33, 0.33
        if abs(x) <= f:
            return x, 0.0
        a = (abs(x) - f) / r
        return math.copysign(f + math.sin(a) * r, x), r * (1 - math.cos(a))

    def stick(o, lift):
        for p in o.data.vertices:
            x, b = around(p.co.x)
            p.co = (x, y - lift - p.co.z * 0.4 + b, p.co.y)
        o.data.update()
        return o

    def panel(a, b, c, d, mat, lift):
        n = 40
        xs = np.linspace(a, b, n)
        o = mesh("Label", [(x, q, 0) for x in xs for q in (c, d)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)], mat)
        return stick(o, lift)

    out += [panel(-wide / 2, wide / 2, z0, z1, label, 0.002), panel(-wide / 2, wide / 2, z0 + 0.34, z0 + 0.86, pale, 0.004), panel(-wide / 2, wide / 2, z1 - 0.07, z1 - 0.045, orange, 0.004)]
    for words, high, z, mat in (("SCHOOL", 0.13, z0 + 0.72, label), ("GLUE", 0.22, z0 + 0.49, label), ("dries clear", 0.075, z0 + 0.17, pale)):
        o = _finer(letters(words, high, mat, "Arial Rounded Bold.ttf"))
        o.data.transform(Matrix.Translation((0, z, 0)))
        out.append(stick(o, 0.006))
    return out


def paint_pot(color):
    """A small pot of poster paint with a ridged white lid."""
    d, h = size("paint pot")
    r = d / 2
    m = plastic(color, 0.22)
    white = Mat("PotLid", "#efece4", "Satin", 0.42)
    white.b.inputs["Subsurface Weight"].default_value = 0.1
    out = [lathe(soft([(0, 0, 0), (r * 0.92, 0, 0.03), (r * 0.98, 0.05, 0.02), (r * 0.98, h * 0.56, 0.05), (r * 0.86, h * 0.64, 0.03), (r * 0.86, h * 0.72, 0)], 5), m, sides=72)]
    z0, n = h * 0.665, 72
    prof = soft([(r * 0.90, z0 + 0.004, 0), (r * 1.0, z0, 0.008), (r, z0 + 0.03, 0), (r, z0 + 0.034, 0), (r, h - 0.062, 0), (r, h - 0.058, 0), (r * 1.0, h - 0.0, 0.045), (r * 0.80, h, 0.012), (r * 0.78, h - 0.014, 0.01), (0, h - 0.012, 0)], 6)
    v, k = [], n * 4
    for i in range(k):  # Ridges all around its side.
        q = i / k * TAU
        for a, z in prof:
            on = 1 if a > r * 0.99 and z0 + 0.032 < z < h - 0.06 else 0
            b = a - on * 0.014 * (0.5 + 0.5 * math.cos(q * n))
            v.append((math.cos(q) * b, math.sin(q) * b, z))
    c = len(prof)
    out.append(mesh("PotLid", v, [(i * c + j, ((i + 1) % k) * c + j, ((i + 1) % k) * c + j + 1, i * c + j + 1) for i in range(k) for j in range(c - 1)], white))
    # A paper label around the front, turned a little.
    lab, q = paper("#e9dfc8"), np.linspace(math.radians(-128), math.radians(-38), 24)
    ring = lambda lift, a, b: [(math.cos(t) * (r * 0.98 + lift), math.sin(t) * (r * 0.98 + lift), z) for t in q for z in (a, b)]
    out.append(mesh("PotLabel", ring(0.003, h * 0.10, h * 0.48), [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(23)], lab))
    for words, high, z in (("PAINT", 0.085, h * 0.33), ("washable", 0.05, h * 0.20)):
        o = _finer(letters(words, high, ink("#5b4a3c"), "Futura.ttc"))
        for p in o.data.vertices:
            t = math.radians(-83) + p.co.x / r
            p.co = (math.cos(t) * (r * 0.98 + 0.005), math.sin(t) * (r * 0.98 + 0.005), z + p.co.y)
        out.append(o)
    return out


def paint_pots():
    """Green, yellow and magenta."""
    return at(paint_pot("#0f5747"), -1.02, 0.12, 0, -4) + at(paint_pot("#dcab10"), 0.0, -0.16, 0, 6) + at(paint_pot("#8f1b4d"), 1.0, 0.16, 0, 12)


# ---- bins --------------------------------------------------------------------------------------------------------------

def _tray(w=3.4, d=2.0, h=1.7):
    m = milky()
    t = 0.035
    low, wall = 0.33, 0.14  # How far in the wall is at its foot and under the rim.
    outer = [(low + 0.10, 0.0, 0), (low, 0.0, 0.10), (wall, h - 0.17, 0.01), (wall - 0.03, h - 0.165, 0.01), (0.012, h - 0.165, 0.01), (0.0, h - 0.155, 0.01), (0.0, h, 0.045), (wall + t - 0.01, h, 0.03),
             (wall + t, h - 0.06, 0.02), (low + t, t, 0.09), (low + 0.2, t, 0)]
    out = [tub(w, d, 0.30, soft(outer, 5), m, name="Bin")]
    # Short ribs under the rim.
    for x in (-w / 2 + 0.24, w / 2 - 0.24):
        out.append(soft_box(x - 0.06, x + 0.06, -d / 2 + 0.03, -d / 2 + 0.17, h - 0.33, h - 0.16, m, 0.02, 2, "Rib"))
    return out


def yarn_ball(color="#b79ad0", d=1.15, seed=1):
    """Wool wound around and around, with a loose end."""
    rng = np.random.default_rng(seed)
    n, k, r = 150, 44, d / 2
    a = rng.normal(size=(n, 3))
    if n > 30:  # Yarn is wound in bundles that go the same way.
        a = np.repeat(rng.normal(size=(n // 10, 3)), 10, 0) + rng.normal(0, 0.05, (n, 3))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(a, rng.normal(size=(n, 3)))
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    c = np.cross(a, b)
    off = np.tile(np.linspace(-0.32, 0.32, 10), n // 10) * r
    q = np.linspace(0, TAU, k)
    layer = np.repeat(np.linspace(0.90, 1.0, n // 10), 10)
    rad = np.sqrt(np.maximum((r * layer) ** 2 - off ** 2, 0.01)) - 0.03
    p = a[:, None] * off[:, None, None] + rad[:, None, None] * (b[:, None] * np.cos(q)[None, :, None] + c[:, None] * np.sin(q)[None, :, None])
    p[..., 2] += r
    v, f, uv = tubes(p, 0.032, 7, 30, a[:, None])
    tone = np.array(srgb(color)) * rng.normal(1, 0.05, (n, 1))
    core = kit.lathe([(r * 0.86 * math.sin(q), r - r * 0.86 * math.cos(q)) for q in np.linspace(0, math.pi, 14)], Mat("Core" + color, shade(color, -0.3)), sides=28)
    return [one("Yarn", v, f, yarn(0.8), uv, np.repeat(tone, k * 7, 0)), core]


def bin(kind="crayons"):  # noqa: A001 - the name the level uses.
    """A milky storage bin, 3.4 x 2.0 x 1.7, with real-size things in it."""
    out = _tray()
    rng = random.Random({"crayons": 6, "yarn": 3, "markers": 4}.get(kind, 1))
    if kind == "crayons":
        spots = [("#c22f33", 0.35, -0.42, 0.62, -28, 22), ("#2f6fb4", 0.15, -0.52, 0.06, 2, 0), ("#e2682c", -0.12, -0.45, 0.30, -6, 3), ("#d0567f", -0.05, 0.05, 0.55, 40, -14), ("#4f9a46", 0.50, 0.12, 0.42, 58, -8),
                 ("#c22f33", -0.35, -0.12, 0.34, 14, 6), ("#e3b72e", 0.30, 0.38, 0.12, -40, 0), ("#5d3f97", 0.35, 0.10, 0.72, 28, -16), ("#8a4a2a", -0.40, 0.30, 0.10, 8, 0), ("#e2682c", 0.0, 0.40, 0.36, -12, 5),
                 ("#2f6fb4", -0.10, 0.10, 0.08, 74, 0), ("#4f9a46", -0.25, 0.42, 0.62, -20, 10), ("#e3b72e", 0.10, -0.10, 0.10, 20, 0), ("#d0567f", 0.55, -0.20, 0.10, 64, 0)]
        for c, x, y, z, t, roll in spots:
            # Between the walls, which lean outwards.
            deep, wide = 0.56 + 0.10 * z, 1.20 + 0.10 * z
            t = math.copysign(min(abs(t), math.degrees(math.asin(deep / 0.94))), t)
            y = max(min(y, deep - abs(math.sin(math.radians(t))) * 0.92), abs(math.sin(math.radians(t))) * 0.92 - deep)
            x = max(min(x, wide - math.cos(math.radians(t)) * 0.92), math.cos(math.radians(t)) * 0.92 - wide)
            out += at(crayon(c), x, y, z, t, rng.uniform(0, 3), roll)
        for c, x, y, lean, back in (("#e2682c", -1.06, -0.40, -1, 4), ("#e3b72e", -0.80, -0.36, 1, 5), ("#4f9a46", 0.72, -0.38, 5, 4), ("#c22f33", 0.86, 0.05, 5, 0), ("#5d3f97", 1.02, -0.36, 6, 5), ("#2f6fb4", 1.10, 0.15, 4, -4), ("#8a4a2a", 1.0, 0.42, 6, -6)):
            out += move(move(crayon(c), roll=-90), (x, y, 0.985), tilt=-back, roll=lean)
    elif kind == "yarn":
        for c, x, y, z, d, s in (("#b79ad0", -0.72, -0.06, 0.05, 1.10, 1), ("#eb9a98", 0.42, -0.08, 0.05, 1.08, 2), ("#efcb7c", 1.02, 0.22, 0.62, 0.85, 3), ("#93bcd2", -0.42, 0.18, 0.92, 1.12, 4), ("#a3d3b4", 0.52, 0.10, 0.96, 1.02, 5)):
            out += move(yarn_ball(c, d, s), (x, y, z))
    else:
        for c, x, y, lean, back in (("#d8412f", -1.05, -0.2, -5, 3), ("#e9902b", -0.72, 0.25, 2, -4), ("#e8c42f", -0.40, -0.25, -3, 4), ("#46a04a", -0.05, 0.2, 4, -3), ("#2f7fc4", 0.30, -0.22, -2, 4), ("#6a48a8", 0.65, 0.2, 5, -4), ("#d5508c", 0.95, -0.15, 6, 3)):
            out += move(move(felt_marker(c), roll=-90), (x, y, 1.46), tilt=-back, roll=lean)
    return out


# ---- the backpack ------------------------------------------------------------------------------------------------------

class _Pillow:
    """A stuffed piece of cloth that faces the player: an outline, and how far it bulges. at(x, z) says where its surface is."""

    def __init__(self, outline, middle, y, puff, soft_=3.0, folds=0.03, seed=1):
        self.o, self.m, self.y, self.puff, self.p, self.folds, self.seed = np.array(outline), np.array(middle, float), y, puff, soft_, folds, seed
        d = self.o - self.m
        q = np.arctan2(d[:, 1], d[:, 0])
        k = np.argsort(q)
        self.q, self.r = q[k], np.hypot(d[:, 0], d[:, 1])[k]

    def bulge(self, s, x, z):
        return self.y - self.puff * (1 - np.clip(s, 0, 1) ** self.p) - self.folds * _wave(x, z, self.seed, 0.8) * np.clip(1.15 - s, 0, 1)

    def at(self, x, z, lift=0.0):
        x, z = np.asarray(x, float), np.asarray(z, float)
        d = np.hypot(x - self.m[0], z - self.m[1])
        s = d / np.interp(np.arctan2(z - self.m[1], x - self.m[0]), self.q, self.r, period=TAU)
        return np.stack([x, self.bulge(s, x, z) - lift, z], -1)

    def ring(self, s, lift=0.0):
        p = self.m + (self.o - self.m) * s
        return np.stack([p[:, 0], self.bulge(np.full(len(p), s), p[:, 0], p[:, 1]) - lift, p[:, 1]], 1)

    def skin(self, mat, steps=26):
        return loft([self.ring(s) for s in np.linspace(1, 0.03, steps)], mat, (False, True), "Cloth", False)


def _arch(a, z0, mid, z1, top=2.4, foot=6.0, n=72):
    """A rounded arch: the outline of a school bag."""
    q = np.linspace(0, TAU, 2 * n, endpoint=False)
    c, s = np.cos(q), np.sin(q)
    e = np.where(s >= 0, top, foot)
    return np.stack([a * np.sign(c) * np.abs(c) ** (2 / e), mid + np.where(s >= 0, z1 - mid, mid - z0) * np.sign(s) * np.abs(s) ** (2 / e)], 1)


def _zip(path, out, across, brass, tape, high=0.2):
    """A strong zip along a line of points: two rows of teeth, together 0.8 wide, on a cloth tape that is twice high wide."""
    p = np.asarray(path, float)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    out, across = np.broadcast_to(np.asarray(out, float), p.shape), np.asarray(across, float)
    strip = mesh("ZipTape", [tuple(q) for a in p + out * 0.004 for q in (a - across * high, a + across * high)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(p) - 1)], tape)
    s = np.arange(0.01, far[-1], 0.040)
    q = np.stack([np.interp(s, far, (p + out * 0.018)[:, i]) for i in range(3)], 1)
    side = np.where(np.arange(len(s)) % 2 == 0, 1.0, -1.0)[:, None]
    v, f, _ = tubes(np.stack([q + across * side * 0.070, q - across * side * 0.018], 1), 0.0150, 6)
    return [strip, one("Teeth", v, f, brass)]


def _pull(x, y, z, mat, long=0.70):
    """The slider and its tab, hanging down."""
    return [plaque(x - 0.085, x + 0.085, z - 0.11, z + 0.10, y, y - 0.06, 0.04, 0.014, mat), plaque(x - 0.058, x + 0.058, z - long, z - 0.05, y - 0.035, y - 0.065, 0.045, 0.010, mat),
            kit.wire([(x - 0.035, y - 0.055, z - 0.05), (x - 0.025, y - 0.10, z), (x + 0.025, y - 0.10, z), (x + 0.035, y - 0.055, z - 0.05)], 0.016, mat)]


def _strap(path, wide, thick, face, mat):
    """Flat webbing along a line of points. face: where its broad side looks."""
    p = np.asarray(path, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.cross(t, np.asarray(face, float))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    n = np.cross(a, t)
    return loft([[q + u * w + v * e for w, e in rounded(wide, thick, thick * 0.4, 3)] for q, u, v in zip(p, a, n)], mat, name="Strap")


def backpack():
    """The denim school bag, 31 wide, 35 high and 15 deep. Its pocket is 23 wide, with a felt star below the zip, for only the lower half of the bag is in the picture."""
    m, dark = jeans("#3d628c"), jeans("#223c5e")
    thread = Mat("Thread", "#b98a4c", "Matte", 0.8)
    brass, silver = Mat("Brass", "#c79c55", "Metal", 0.42), steel("#b7b2a8", 0.30)
    brass.b.inputs["Metallic"].default_value = 0.65
    tape = Mat("ZipCloth", "#3c4a62", "Matte", 0.9)
    web = Mat("Webbing", "#3b5272", "Matte", 0.9).mottle(0.10, 9)
    web.bump(web.noise((1, 1, 1), 40, 3, 0.6), 0.4, 0.008)
    line = _arch(2.98, 0.06, 3.3, 6.5)
    front, back, mid = -0.85, 1.05, 3.1
    body = _Pillow(line, (0, mid), front, 0.50, 3.2, 0.080, 2)
    out = [body.skin(m, 44)]
    # The side that goes around, a little fuller in the middle, with a seam on both edges.
    wrinkle = _wave(line[:, 0] * 2, line[:, 1] * 2, 9, 0.5)
    rings = [[(x * (1 + 0.035 * math.sin(s * math.pi) + 0.004 * w), front + (back - front) * s, mid + (z - mid) * (1 + 0.030 * math.sin(s * math.pi) + 0.004 * w)) for (x, z), w in zip(line, wrinkle)] for s in np.linspace(0, 1, 19)]
    out.append(loft(rings, m, (False, True), "Side", False))
    loop = np.stack([line[:, 0] * 1.004, np.full(len(line), front - 0.005), mid + (line[:, 1] - mid) * 1.004], 1)
    v, f, _ = tubes(loop[None], 0.050, 10, 0, (0, 1, 0), True)
    out.append(one("Piping", v, f, m))
    turn = lambda i: math.atan2(line[i, 1] - 1.85, line[i, 0])
    order = sorted((i for i in range(len(line)) if line[i, 1] > 0.9), key=lambda i: -turn(i))
    arch = line[order]
    n = arch - (0, 2.4)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    n3 = np.stack([n[:, 0], 0 * n[:, 0], n[:, 1]], 1)
    around = lambda y, s: np.stack([arch[:, 0] * s, np.full(len(arch), y), mid + (arch[:, 1] - mid) * s], 1)
    for y, s in ((front + 0.16, 1.012), (front + 0.96, 1.034)):
        out.append(stitches(around(y, s) + n3 * 0.006, thread, 0.070, 0.040, 0.0085, out=(0, -0.4, 0.8)))
    zy = front + 0.55
    out += _zip(around(zy, 1.034), n3 * 1.4, (0, 1, 0), brass, tape, 0.2)
    ring = body.ring(0.945, 0.006)
    out.append(stitches(ring[sorted((i for i in range(len(line)) if line[i, 1] > 0.5), key=turn)], thread, 0.070, 0.040, 0.0085))
    # The pocket: its own stuffed box with a zip near the top.
    pl, pm = _arch(2.30, 0.28, 1.45, 2.68, 5.5, 5.5), 1.45
    pocket = _Pillow(pl, (0, pm), float(body.at(0, pm)[1]) - 0.16, 0.30, 3.0, 0.045, 5)
    out.append(pocket.skin(m, 34))
    rings = []
    for s in np.linspace(0, 1, 7):
        q = body.at(pl[:, 0] * 1.01, pm + (pl[:, 1] - pm) * 1.01)
        rings.append(pocket.ring(1.0) * (1 - s) + (q + (0, 0.03, 0)) * s + np.stack([pl[:, 0], 0 * pl[:, 0], pl[:, 1] - pm], 1) * 0.022 * math.sin(s * math.pi))
    out.append(loft(rings, m, (False, False), "PocketSide", False))
    v, f, _ = tubes(pocket.ring(1.0)[None], 0.040, 8, 0, (0, 1, 0), True)
    out.append(one("PocketSeam", v, f, m))
    edge = pocket.ring(0.95, 0.006)
    out.append(stitches(np.concatenate([edge, edge[:1]]), thread, 0.070, 0.040, 0.0085))
    x = np.linspace(-2.08, 2.08, 90)
    zz = 2.14 + 0.04 * np.cos(x * 0.75)
    out += _zip(pocket.at(x, zz, 0.014), (0, -1, 0.15), (0, 0, 1), brass, tape, 0.14)
    for dz in (0.145, -0.145):
        v, f, _ = tubes(pocket.at(x, zz + dz, 0.012)[None], 0.034, 8)
        out += [one("Welt", v, f, m), stitches(pocket.at(x, zz + dz * 1.55, 0.008), thread, 0.070, 0.040, 0.0085)]
    p = pocket.at(-1.72, 2.15)
    out += _pull(p[0], p[1] - 0.02, p[2], silver)
    # The star, 7 wide, cut from thick felt and sewn on.
    star = [(math.sin(i * math.pi / 5 + 0.09) * (0.72 if i % 2 == 0 else 0.37), math.cos(i * math.pi / 5 + 0.09) * (0.72 if i % 2 == 0 else 0.37)) for i in range(10)]
    pts = np.array(soft([(*star[-1], 0)] + [(*p, 0.075) for p in star] + [(*star[0], 0)], 5)[1:-1])
    c = np.array((0.12, 1.10))
    rings = [pocket.at(c[0] + pts[:, 0] * k, c[1] + pts[:, 1] * k, h) for k, h in ((1.0, -0.01), (1.0, 0.030), (0.985, 0.045), (0.95, 0.052), (0.7, 0.052), (0.4, 0.052), (0.1, 0.052))]
    out.append(loft(rings, felt("#dfa232"), (False, True), "Star", False))
    inner = np.concatenate([pts, pts[:1]]) * 0.88
    out.append(stitches(pocket.at(c[0] + inner[:, 0], c[1] + inner[:, 1], 0.054), Mat("StarThread", "#a87423", "Matte", 0.8), 0.060, 0.040, 0.0080))
    # The loop on top and the shoulder straps behind. The end of one strap has come forward and lies on the shelf, with its slider.
    out.append(_strap([(math.cos(a) * 0.70, 0.35, 6.36 + 0.46 * math.sin(a) ** 0.7) for a in np.linspace(0, math.pi, 28)], 0.5, 0.06, (0, 1, 0), web))
    for s in (-1, 1):
        out.append(kit.wire([(s * 2.2, 1.2, 5.4), (s * 3.0, 1.35, 3.9), (s * 3.05, 1.32, 2.2), (s * 2.6, 1.2, 0.7)], 0.16, dark))
    path = [(2.75, 0.6, 0.42), (2.95, 0.1, 0.20), (2.98, -0.5, 0.05), (2.75, -1.05, 0.035), (2.30, -1.55, 0.035), (1.72, -1.80, 0.04), (1.20, -1.82, 0.10)]
    far = np.linspace(0, len(path) - 1, 50)
    smooth = np.stack([np.interp(far, range(len(path)), [q[i] for q in path]) for i in range(3)], 1)
    for _ in range(12):
        smooth[1:-1] = (smooth[:-2] + 2 * smooth[1:-1] + smooth[2:]) / 4
    out.append(_strap(smooth, 0.5, 0.035, (0, 0, 1), web))
    i, hard = 29, plastic("#2a2d33", 0.45)
    turned = math.degrees(math.atan2(*(smooth[i + 1] - smooth[i - 1])[1::-1]))
    out += move([soft_box(-0.20 + q, -0.13 + q, -0.34, 0.34, z, z + 0.07, hard, 0.02, 3, "Slider") for q, z in ((0, -0.02), (0.165, 0.02), (0.33, -0.02))]
                + [soft_box(-0.20, 0.20, q - 0.035, q + 0.035, -0.03, 0.05, hard, 0.02, 3, "Slider") for q in (-0.305, 0.305)], tuple(smooth[i]), turn=turned)
    for i in (44, 46):  # Where the end is folded over and sewn.
        side = np.cross(smooth[i + 1] - smooth[i - 1], (0, 0, 1))
        side *= 0.21 / np.linalg.norm(side)
        out.append(stitches([smooth[i] + side + (0, 0, 0.020), smooth[i] - side + (0, 0, 0.020)], thread, 0.060, 0.035, 0.0085, out=(0, 0, 1)))
    p = (3.085, zy, 1.9)
    out += move(_pull(0, 0, 0, silver), p, turn=90)
    return out


# ---- boxes -------------------------------------------------------------------------------------------------------------

@cached
def _sticky():
    """Clear tape gone a little yellow."""
    m = Mat("Sticky", "#e6cf98", "Satin", 0.28)
    out = next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL")
    clear, mix = m.node("ShaderNodeBsdfTransparent"), m.node("ShaderNodeMixShader")
    clear.inputs[0].default_value = (0.95, 0.89, 0.74, 1)
    m.link(_range(m, m.noise((1, 1, 1), 3, 4), 0.3, 0.7, 0.28, 0.50), mix.inputs[0])
    m.link(clear.outputs[0], mix.inputs[1]); m.link(m.b.outputs[0], mix.inputs[2]); m.link(mix.outputs[0], out.inputs[0])
    return m


@cached
def _board(color):
    """Box card that has been carried around: shallow dents, stains and rubbed edges."""
    m = Photo("Board" + color, "white_plaster_02", color, 3.0, 0.45, 0.05, 1.2, tones=0.06)
    fleck = m.noise((3, 9, 9), 9, 3, 0.8)
    m.shade = _mix(m, _range(m, fleck, 0.60, 0.72, 0, 0.35), m.shade, shade(color, -0.35))
    m.bump(m.noise((1, 1, 1), 0.9, 3, 0.5), 0.9, 0.07)
    m.bump(m.noise((1, 7, 7), 14, 4, 0.7), 0.10, 0.004)
    return m.worn("#d9bd92", 0.9, 0.045)


def _carton(w, d, h, label, color, z=0.0):
    k, lid = _board(color), _board(shade(color, 0.07))
    rng = random.Random(len(label or "") + int(w * 7))
    lap, over, t = 0.40, 0.045, 0.045
    out = [soft_box(-w / 2 + over, w / 2 - over, -d / 2 + over, d / 2 - over, z, z + h - 0.03, k, 0.02, 3, "Carton")]
    out.append(soft_box(-w / 2 + 0.004, w / 2 - 0.004, -d / 2 + 0.004, d / 2 - 0.004, z + h - 0.10, z + h, lid, 0.022, 3, "LidTop"))
    # Four sides of the lid, folded down and glued: they do not hang quite even.
    e = [rng.uniform(-0.02, 0.02) for _ in range(4)]
    out += [soft_box(-w / 2, w / 2, -d / 2, -d / 2 + t, z + h - lap + e[0], z + h - 0.006, lid, 0.012, 2, "Lap"), soft_box(-w / 2, w / 2, d / 2 - t, d / 2, z + h - lap + e[1], z + h - 0.006, lid, 0.012, 2, "Lap")]
    out += [soft_box(-w / 2 + 0.001, -w / 2 + t, -d / 2 + 0.012, d / 2 - 0.012, z + h - lap + e[2], z + h - 0.008, lid, 0.012, 2, "Lap"), soft_box(w / 2 - t, w / 2 - 0.001, -d / 2 + 0.012, d / 2 - 0.012, z + h - lap + e[3], z + h - 0.008, lid, 0.012, 2, "Lap")]
    # Tape over one corner of the lid and one old piece on top.
    s, y = _sticky(), -d / 2
    x = w * 0.36
    out += [soft_box(x - 0.19, x + 0.19, y + 0.0, y + 0.62, z + h + 0.0005, z + h + 0.003, s, 0, 1, "Tape"), soft_box(x - 0.19, x + 0.19, y - 0.004, y - 0.0005, z + h - lap - 0.02, z + h - 0.02, s, 0, 1, "Tape")]
    out += move([soft_box(-0.55, 0.55, -0.19, 0.19, 0, 0.003, s, 0, 1, "Tape")], (-w * 0.22, d * 0.22, z + h + 0.0005), turn=8)
    if label:  # A paper label on the front below the lid, written by hand.
        high = min(h - lap - 0.16, 0.62)
        wide = min(w * 0.62, 0.36 + len(label) * high * 0.42)
        face = -d / 2 + over
        zc = z + (h - lap) / 2
        tag = [soft_box(-wide / 2, wide / 2, -0.006, 0.004, -high / 2, high / 2, paper("#f5efdf"), 0.002, 1, "Label")]
        for a, b in ((-wide / 2 + 0.03, wide / 2 - 0.03),):
            red = Mat("LabelLine", "#c8433c", "Matte", 0.7)
            tag += [soft_box(a, b, -0.0075, -0.006, q - 0.007, q + 0.007, red, 0, 1, "Line") for q in (-high / 2 + 0.045, high / 2 - 0.045)]
        tag += move([letters(label, high * 0.46, ink("#2d3550"), "Bradley Hand Bold.ttf", 0.0006, fat=0.012)], (0, -0.0075, 0), tilt=90)
        out += move(tag, (-w * 0.10, face, zc), roll=-1.2)
    return out


def shoebox(w=4.0, d=7.4, h=1.3, label=None):
    """A storage box of card with a lid, its flat top exactly at h. Higher than 2: two boxes on top of each other."""
    if h < 2:
        return _carton(w, d, h, label, "#94683d")
    a = _carton(w, d, h / 2, "PAPER", "#b89a6e")
    b = _carton(w - 0.10, d - 0.10, h / 2, label, "#94683d")
    return a + move(b, (0.03, 0.05, h / 2), turn=-0.3)
