"""The things of the art table: jars of brushes, watercolours, crumpled kraft paper, spilt paint, crayons, chalk and paper.

Runs inside Blender, on top of real.py: one unit is five centimetres. Every function returns a list of objects.
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, geometry

import light
from kit import FONTS, Mat, lathe, mesh, srgb, text, wire
from real import CRAYONS, Photo, at, cached, card, cm, crayon, ink, paper, pencil, plastic, shade, size, soft_box, steel


# ---- materials ---------------------------------------------------------------------------------------------------------

def gleam(m, strength=2.5, way=(-0.66, -0.36, 0.66), wide=0.36, high=0.46, soft=0.05, color="#fff6e4"):
    """The bright window in a wet or polished surface: a pane with a cross, seen wherever the surface mirrors that direction."""
    d = Vector(way).normalized()
    side = d.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(d)
    seen = m.node("ShaderNodeTexCoord").outputs["Reflection"]

    def math_(op, a, b=None, clamp=False):
        n = m.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                m.link(v, n.inputs[i])
        return n.outputs[0]

    def dot(v):
        n = m.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        n.inputs[1].default_value = v
        m.link(seen, n.inputs[0])
        return n.outputs["Value"]
    front = dot(d)
    x, y = math_("DIVIDE", dot(side), front), math_("DIVIDE", dot(up), front)
    inside = lambda v, half: math_("DIVIDE", math_("SUBTRACT", half, math_("ABSOLUTE", v)), soft, True)
    bar = lambda v: math_("DIVIDE", math_("SUBTRACT", math_("ABSOLUTE", v), 0.02), soft, True)
    k = math_("MULTIPLY", math_("MULTIPLY", inside(x, wide), inside(y, high)), math_("MULTIPLY", bar(x), bar(y)))
    k = math_("MULTIPLY", k, math_("GREATER_THAN", front, 0.05))
    m.b.inputs["Emission Color"].default_value = (*srgb(color), 1)
    m.link(math_("MULTIPLY", k, strength), m.b.inputs["Emission Strength"])
    return m


def stain(m, below, at, radius, color, amount=0.7, wobble=0.35):
    """A soft uneven spot of colour over what is below. Returns the new colour."""
    c, move_, d, n = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeVectorMath", operation="SUBTRACT"), m.node("ShaderNodeVectorMath", operation="LENGTH"), m.noise((1, 1, 1), 2.6 / max(radius, 0.05), 5, 0.65, 0.6)
    move_.inputs[1].default_value = at
    m.link(c.outputs["Object"], move_.inputs[0]); m.link(move_.outputs[0], d.inputs[0])
    far = m.node("ShaderNodeMath", operation="MULTIPLY_ADD")
    far.inputs[1].default_value = -radius * wobble * 4
    far.inputs[2].default_value = radius * wobble * 2
    m.link(n, far.inputs[0])
    total = m.node("ShaderNodeMath", operation="ADD")
    m.link(d.outputs["Value"], total.inputs[0]); m.link(far.outputs[0], total.inputs[1])
    k = m.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    k.inputs["From Min"].default_value, k.inputs["From Max"].default_value = radius, radius * 0.15
    k.inputs["To Max"].default_value = amount
    m.link(total.outputs[0], k.inputs[0])
    mix = m.node("ShaderNodeMix", data_type="RGBA")
    m.link(k.outputs[0], mix.inputs[0])
    if isinstance(below, str):
        mix.inputs[6].default_value = (*srgb(below), 1)
    else:
        m.link(below, mix.inputs[6])
    mix.inputs[7].default_value = (*srgb(color), 1)
    return mix.outputs[2]


@cached
def glass(tint="#eef4ee"):
    m = Mat("Glass", tint, "Gloss", 0.0)
    m.b.inputs["Transmission Weight"].default_value = 1.0
    m.b.inputs["IOR"].default_value = 1.45
    m.bump(m.noise((1, 1, 0.4), 2.2, 2, 0.4), 0.10, 0.02)
    gleam(m, 1.3, wide=0.42, high=0.42)
    # Glass throws only a faint shadow.
    path, clear, mix = m.node("ShaderNodeLightPath"), m.node("ShaderNodeBsdfTransparent"), m.node("ShaderNodeMixShader")
    clear.inputs[0].default_value = (0.90, 0.92, 0.90, 1)
    out = next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL")
    m.link(path.outputs["Is Shadow Ray"], mix.inputs[0])
    m.link(m.b.outputs[0], mix.inputs[1]); m.link(clear.outputs[0], mix.inputs[2]); m.link(mix.outputs[0], out.inputs[0])
    return m


@cached
def lacquer(color):
    """A brush handle: a thick coat of varnish, a little dirty."""
    m = Mat("Lacquer" + color, color, "Gloss", 0.22).mottle(0.10, 3, (0.3, 3, 3))
    return gleam(m.bump(m.noise((0.4, 3, 3), 8, 3), 0.04, 0.004), 0.7)


@cached
def thin(color="#f4f1ea", through=0.35, grain=0.10):
    """Paper that lets some light through."""
    m = Mat("Thin" + color, color, "Matte", 0.7).mottle(0.012, 2)
    m.bump(m.noise((1, 1, 1), 70, 4, 0.6), grain, 0.004)
    t, mix = m.node("ShaderNodeBsdfTranslucent"), m.node("ShaderNodeMixShader")
    t.inputs[0].default_value = (*srgb(color), 1)
    mix.inputs[0].default_value = through
    out = next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL")
    m.link(m.b.outputs[0], mix.inputs[1]); m.link(t.outputs[0], mix.inputs[2]); m.link(mix.outputs[0], out.inputs[0])
    return m


# ---- shapes ------------------------------------------------------------------------------------------------------------

def rounded(w, d, r, n=8):
    """The corners of a rounded rectangle, counter-clockwise."""
    r = max(min(r, w / 2, d / 2), 1e-4)
    return [(sx * (w / 2 - r) + math.cos(a) * r, sy * (d / 2 - r) + math.sin(a) * r)
            for sx, sy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in np.linspace(q * math.pi / 2, (q + 1) * math.pi / 2, n + 1)]


def loft(w, d, r, steps, mat, where=(0, 0), n=8, cap=True, name="Loft"):
    """Rounded rectangles one after the other, each (inset, z), with a skin around them. Used for rims, trays and hollows."""
    v, f = [], []
    k = 4 * (n + 1)
    for i, z in steps:
        v += [(x + where[0], y + where[1], z) for x, y in rounded(w - 2 * i, d - 2 * i, r - i, n)]
    for j in range(len(steps) - 1):
        f += [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for i in range(k)]
    if cap:
        f.append(tuple(range(len(v) - k, len(v))))
    return mesh(name, v, f, mat)


def sheet(outline, holes, z, mat, thick=0.0, name="Sheet"):
    """A flat piece with holes, cut from something thick (downwards)."""
    bm = bmesh.new()
    edges = []
    for loop in [outline] + list(holes):
        vs = [bm.verts.new((*p[:2], z)) for p in loop]
        edges += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=edges)
    if thick:
        g = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        bmesh.ops.translate(bm, vec=(0, 0, -thick), verts=[q for q in g["geom"] if isinstance(q, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not thick:
        for q in bm.faces:
            if q.normal.z < 0:
                q.normal_flip()
    d = bpy.data.meshes.new(name)
    bm.to_mesh(d)
    bm.free()
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    d.materials.append(mat.m)
    return o


def smooth(points, n=6, closed=False):
    """A soft line through the points (Catmull-Rom)."""
    p = np.asarray(points, float)
    q = np.vstack([p[-1:], p, p[:2]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)]
    return np.vstack(out + ([] if closed else [p[-1:]]))


def lay(objects, start, way, back):
    """Puts a thing that lies along X so that the end at x = back comes to start, and it points this way."""
    turn = Vector((1, 0, 0)).rotation_difference(Vector(way).normalized()).to_matrix().to_4x4()
    m = Matrix.Translation(Vector(start)) @ turn @ Matrix.Translation((-back, 0, 0))
    for o in objects:
        o.matrix_world = m @ o.matrix_world
    return objects


def field(xs, ys, z, mat, name="Field"):
    """A surface over a grid; xs, ys and z are arrays of the same shape."""
    h, w = z.shape
    i = np.arange(h * w).reshape(h, w)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    d = bpy.data.meshes.new(name)
    d.vertices.add(h * w)
    d.vertices.foreach_set("co", np.stack([xs, ys, z], -1).astype(np.float32).ravel())
    d.loops.add(q.size)
    d.loops.foreach_set("vertex_index", q.astype(np.int32).ravel())
    d.polygons.add(len(q))
    d.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    d.polygons.foreach_set("use_smooth", np.ones(len(q), bool))
    d.update(calc_edges=True)
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    d.materials.append(mat.m)
    return o


# ---- brushes and jars --------------------------------------------------------------------------------------------------

def brush(color="#3d7fae", kind="round", hair="#8a4f28", dipped=None, seed=1):
    """A paint brush, lying along X around the X axis, its hairs to the right and its middle at the origin."""
    rng = random.Random(seed)
    long, thick = size("brush")
    r = thick / 2 * {"round": 0.92, "fine": 0.72, "flat": 1.1}[kind]
    x0 = -long / 2
    hairs = cm({"round": 2.0, "fine": 1.7, "flat": 1.7}[kind])
    a = long - hairs - cm(3.0)  # Where the handle goes into the steel.
    b = long - hairs
    wide = {"round": 1.0, "fine": 0.9, "flat": 1.55}[kind]
    prof = smooth([(0.001, 0), (r * 0.42, 0.02), (r * 0.55, long * 0.12), (r * 0.72, long * 0.38), (r * 1.02, a - cm(2.2)), (r * 1.0, a - cm(0.7)), (r * 0.80, a + 0.03)], 7)
    out = [lathe([tuple(p) for p in prof], lacquer(color), sides=28)]
    rim = [(r * 0.86, a), (r * 0.90, a + 0.008)]
    for k in (0.10, 0.17):  # Two crimped rings hold the wood.
        rim += [(r * 0.90, a + k - 0.03), (r * 0.80, a + k - 0.012), (r * 0.80, a + k + 0.012), (r * 0.90, a + k + 0.03)]
    rim += [(r * 0.90, a + 0.24), (r * 0.98, b - 0.05), (r * 1.0, b), (r * 0.9, b)]
    out.append(lathe(rim, gleam(steel("#cfccc4", 0.2), 0.0), sides=32))
    # A core with many single hairs on it.
    tone = Mat("Hair" + hair, hair, "Satin", 0.5)
    streak = tone.noise((9, 9, 0.5), 7, 4, 0.7)
    tone.paint(tone.ramp(streak, [(0.30, shade(hair, -0.45)), (0.5, hair), (0.72, shade(hair, 0.22))])).bump(streak, 0.4, 0.01)
    belly = [(1.0, 0), (1.16, 0.22), (1.10, 0.5), (0.72, 0.78), (0.10, 1.0)] if kind != "flat" else [(1.0, 0), (1.06, 0.3), (1.06, 0.7), (1.0, 0.93), (0.6, 0.98)]
    width = lambda t: float(np.interp(t, [q for _, q in belly], [w for w, _ in belly])) * r * 0.93
    out.append(lathe([(width(t) * 0.94, b - 0.01 + t * hairs * 0.98) for t in np.linspace(0, 1, 9)] + [(0, long - (0.004 if kind != "flat" else 0.03))], tone, sides=26))
    v, f = [], []
    for _ in range(170):
        q, t0, t1 = rng.uniform(0, math.tau), rng.uniform(0, 0.4), rng.uniform(0.8, 1.02)
        k, w = rng.uniform(0.95, 1.05), rng.uniform(0.0025, 0.005)
        n = len(v)
        for t in np.linspace(t0, t1, 5):
            s = width(min(t, 1)) * k + 0.001
            for e in (-1, 1):
                p = q + e * w / max(s, 0.012)
                v.append((math.cos(p) * s, math.sin(p) * s, b + t * hairs))
        f += [(n + 2 * i, n + 2 * i + 1, n + 2 * i + 3, n + 2 * i + 2) for i in range(4)]
    out.append(mesh("Hairs", v, f, tone))
    if dipped:
        wet = Mat("Dipped" + dipped, dipped, "Satin", 0.35).mottle(0.15, 9)
        out.append(lathe([(width(t) * 1.03, b + t * hairs) for t in np.linspace(0.55, 0.97, 6)] + [(0, long + 0.004)], wet, sides=26))
    if wide != 1:
        flat = Matrix.Diagonal((wide, 1.0, 1.0, 1.0))
        for o in out[1:]:
            for p in o.data.vertices:
                k = min(1, max(0, (p.co.z - a - 0.2) / (b - a - 0.2)))
                p.co = p.co.lerp(flat @ p.co, k)
                p.co.y *= 1 - 0.45 * k if kind == "flat" else 1
    return at(out, x0, 0, 0, roll=90)


def _gap(p, q):
    """How near two straight sticks (start, end) come to each other."""
    t = np.linspace(0, 1, 40)[:, None]
    a, b = p[0] + (p[1] - p[0]) * t, q[0] + (q[1] - q[0]) * t
    return np.sqrt(((a[:, None] - b[None]) ** 2).sum(-1)).min()


def jam_jar(kind="brushes", seed=3):
    """A clear glass jar full of brushes, crayons or pencils. The one for crayons is lower, or they would drown in it."""
    rng, swing, longs = random.Random(seed + len(kind)), 0.8, None  # swing: how freely they lean.
    w, h = size("jam jar")
    if kind == "crayons":
        w, h = w * 1.06, h * 0.80
    R, neck = w / 2, w / 2 * 0.86
    s = h - 0.47  # Where the shoulder begins.
    outer = smooth([(R * 0.80, 0.0), (R * 0.92, 0.02), (R * 0.99, 0.09), (R, 0.2), (R, s * 0.6), (R, s), (R * 0.975, s + 0.08), (neck * 1.02, s + 0.155), (neck * 0.985, s + 0.19), (neck, s + 0.21),
                    (neck * 1.05, s + 0.235), (neck, s + 0.262), (neck, s + 0.285), (neck * 1.05, s + 0.31), (neck, s + 0.337), (neck * 0.99, s + 0.37), (neck * 1.045, s + 0.40), (neck * 1.045, h - 0.02), (neck * 1.0, h)], 5)
    t = 0.045
    inner = smooth([(neck - t * 0.6, h - 0.004), (neck - t, h - 0.04), (neck - t, s + 0.18), (R * 0.95 - t, s + 0.07), (R - t, s - 0.02), (R - t, s * 0.5), (R - t, 0.24), (R * 0.93 - t, 0.14), (R * 0.6, 0.105), (0.001, 0.12)], 5)
    out = [lathe([(0.001, 0.03), (R * 0.70, 0.03), (R * 0.75, 0.005)] + [tuple(p) for p in outer] + [tuple(p) for p in inner], glass(), sides=96, name="Jar")]
    if kind == "brushes":
        sorts = [("#7a3a22", "flat", "#5a3a22"), ("#3f7fae", "round", "#8a4a24"), ("#a8433c", "round", "#a0703c"), ("#d9a55c", "round", "#9a5a2c"), ("#4a2c20", "fine", "#7c3f1e"), ("#3c6e8c", "flat", "#6a4426"), ("#8a3f26", "fine", "#9c5526")]
        make, long, r = [lambda c=c, i=i: brush(c[0], c[1], c[2], seed=i) for i, c in enumerate(sorts)], size("brush")[0], 0.085
    elif kind == "crayons":
        make, (long, r) = [lambda c=c: at(crayon(c), z=-size("crayon")[1] / 2) for c in ("#e3b72e", "#5d3f97", "#d0567f", "#2f6fb4", "#4f9a46")], size("crayon")
        r *= 0.52
    else:
        # Two have been sharpened more often than the others, and two stand on their heads.
        (long, r), swing = size("pencil"), 2.8
        sorts = [("#e2a32c", 19, 0), ("#c23a34", 19, 0), ("#3a78b4", 17.5, 0), ("#4d9a50", 19, 0), ("#e2a32c", 19, 180), ("#e07a30", 19, 0), ("#4a4f66", 16, 0), ("#e2a32c", 19, 0), ("#b8433c", 19, 180)]
        make, longs = [lambda c=c, q=q, turn=turn: at(pencil(c, cm(q)), z=-size("pencil")[1] / 2 * 0.87, turn=turn) for c, q, turn in sorts], [cm(q) for _, q, _ in sorts]
        r *= 0.52
    placed = []
    for i, new in enumerate(make):
        best, tall = None, longs[i] if longs else long
        for _ in range(1500):
            q = math.tau * (i * 0.618 + rng.uniform(-0.25, 0.25))
            p = q + math.pi + rng.uniform(-swing, swing)
            foot = (R - t - r - 0.04) * rng.uniform(0.55, 1.0)
            a = np.array([math.cos(p) * foot, math.sin(p) * foot, 0.12 + r * 0.6])
            top = (neck - t - r - 0.01) * rng.uniform(0.86, 1.0)
            b = np.array([math.cos(q) * top, math.sin(q) * top, h])
            e = a + (b - a) / np.linalg.norm(b - a) * tall
            room = min([_gap((a, e), o) for o in placed] or [1]) - 2 * r
            score = min(room, 0.02) * 10 + rng.uniform(0, 0.05) - 0.25 * max(0, abs(e[1]) - 0.7)
            if best is None or score > best[0]:
                best = (score, a, e)
        placed.append(best[1:])
        out += lay(new(), best[1], best[2] - best[1], -tall / 2)
    return out


# ---- watercolours ------------------------------------------------------------------------------------------------------

PANS = (("#26242a", "#c4246e", "#e2571c", "#ecb41c"), ("#5a2c94", "#1f5cb0", "#0c8a74", "#3c9430"))


def _pan(color, r, z, rng):
    """Used paint in its pan: hollowed out by the brush, with a wet pool and swirls."""
    color = shade(color, -0.22)
    m = Mat("Pan" + color, color, "Gloss", 0.16)
    swirl = m.noise((1, 1, 1), 5, 4, 0.6, 2.5)
    m.paint(m.ramp(swirl, [(0.28, shade(color, -0.35)), (0.48, color), (0.62, color), (0.80, shade(color, 0.22))]))
    m.bump(swirl, 0.12, 0.02)
    wet = m.node("ShaderNodeMapRange")
    wet.inputs["From Min"].default_value, wet.inputs["From Max"].default_value = 0.42, 0.60
    wet.inputs["To Min"].default_value, wet.inputs["To Max"].default_value = 0.06, 0.42
    m.link(m.noise((1, 1, 1), 2.4, 2), wet.inputs[0])
    m.link(wet.outputs[0], m.b.inputs["Roughness"])
    m.b.inputs["Coat Weight"].default_value = 0.6
    m.b.inputs["Coat Roughness"].default_value = 0.05
    gleam(m, 0.55, way=(0.30, 0.80, 0.55), wide=0.24, high=0.20)
    a, q = np.meshgrid(np.linspace(0, math.tau, 41), np.linspace(0.0001, 1, 13))
    ox, oy, turn = rng.uniform(-0.25, 0.25), rng.uniform(-0.2, 0.2), rng.uniform(0, 6)
    x, y = np.cos(a) * q, np.sin(a) * q
    hollow = np.exp(-((x - ox) ** 2 + (y - oy) ** 2) / 0.22)
    ridge = 0.010 * np.sin(3 * np.hypot(x - ox, y - oy) * 4 + a * 1.0 + turn) * q * (1 - q ** 6)
    creep = 0.018 * np.clip((q - 0.82) / 0.18, 0, 1) ** 2  # The paint climbs a little up the wall.
    return field(x * r, y * r, z - 0.055 * hollow * (1 - q ** 4) + ridge + creep, m, "Paint")


def paint_tray(seed=5):
    """The white watercolour tray: two rows of pans in front, three mixing wells behind a hinge line."""
    rng = random.Random(seed)
    w, d, h = size("paint tray")
    white = Mat("Tray", "#e3dfd7", "Gloss", 0.26)
    white.b.inputs["Subsurface Weight"].default_value = 0.10
    white.b.inputs["Subsurface Radius"].default_value = (0.08, 0.07, 0.06)
    look = "#e3dfd7"
    for c, row in zip(PANS, (0, 1)):  # Smears around the pans, as children leave them.
        for i, one in enumerate(c):
            if rng.random() < 0.7:
                x, y = _spot(i, row)
                look = stain(white, look, (x + rng.uniform(-0.45, 0.45), y + rng.choice((-1, 1)) * rng.uniform(0.30, 0.38), h), rng.uniform(0.07, 0.13), one, 0.30, 0.6)
    white.paint(look)
    white.bump(white.noise((1, 1, 1), 40, 3), 0.03, 0.003)
    hinge = d / 2 - 0.83
    out = []
    lip, top = 0.022, h
    h -= 0.018  # The rings around the pans stand up to the full height.
    # The outside: the tray in front and the folded back part behind, with a groove between them.
    for y0, y1 in ((-d / 2, hinge - 0.012), (hinge + 0.012, d / 2)):
        deep, mid = y1 - y0, (y0 + y1) / 2
        curve = [(0.05 + lip * 1.8 * (1 - math.cos(a)), h - lip * 1.8 * (1 - math.sin(a))) for a in np.linspace(0, math.pi / 2, 6)]
        curve = [(0.035, 0.0), (0.0, 0.0), (0.0, 0.035), (0.012, 0.045), (0.030, 0.05)] + [(i - 0.018, z) for i, z in curve]
        out.append(loft(w, deep, 0.17, curve, white, (0, mid), 8, False, "Side"))
        rim = curve[-1][0]
        edge = [(x, y + mid) for x, y in rounded(w - 2 * rim, deep - 2 * rim, 0.17 - rim, 8)]
        if y0 < -1:
            holes = []
            for row in (0, 1):
                for i in range(4):
                    x, y = _spot(i, row)
                    R = 0.335
                    holes.append([(x + math.cos(a) * R * OVAL, y + math.sin(a) * R) for a in np.linspace(0, math.tau, 48, endpoint=False)])
                    c = PANS[row][i]
                    # Every pan has its own raised ring, a wall and the paint in it.
                    out.append(lathe([(R, h - 0.004), (R - 0.004, top - 0.004), (R - 0.010, top), (R - 0.020, top)] + [(R - 0.028 - 0.018 * math.sin(a), h - 0.004 - 0.018 * (1 - math.cos(a)) * 1.5) for a in np.linspace(0, math.pi / 2, 5)] + [(R - 0.062, h - 0.14), (R - 0.075, h - 0.19)], white, sides=48, name="Ring"))
                    _widen(out[-1], x, y)
                    out.append(_pan(c, R - 0.052, h - 0.078, rng))
                    _widen(out[-1], x, y)
            for x in (-0.55, 0.55):  # Little notches in the front edge.
                out.append(soft_box(x - 0.014, x + 0.014, y0 + 0.022, y0 + 0.05, 0.05, h - 0.05, white, 0.004, 1, "Seam"))
        else:
            holes = []
            for i, stains in enumerate(((("#e9a24a", 0.30), ("#e8c84c", 0.18)), (("#e2558c", 0.30), ("#a070c0", 0.18)), (("#5fa8d8", 0.28), ("#8cc46a", 0.22)))):
                a, b = w / 3 - 0.13, deep - 0.18
                x = (i - 1) * (w / 3 - 0.045)
                holes.append([(p + x, q + mid) for p, q in rounded(a, b, 0.13, 8)])
                pool = Mat("Well%d" % i, "#e3dfd7", "Gloss", 0.16)
                look = "#e3dfd7"
                for c, big in stains:
                    look = stain(pool, look, (x + rng.uniform(-0.4, 0.4), mid + rng.uniform(-0.10, 0.10), h - 0.10), big * 1.7, c, 0.75, 0.45)
                    look = stain(pool, look, (x + rng.uniform(-0.5, 0.5), mid + rng.uniform(-0.15, 0.15), h - 0.10), big * 0.9, c, 0.6, 0.5)
                pool.paint(look)
                gleam(pool, 0.3, way=(0.25, 0.80, 0.55), wide=0.30, high=0.16)
                out.append(loft(a, b, 0.13, [(0, h), (0.012, h - 0.003), (0.022, h - 0.014), (0.036, h - 0.07), (0.055, h - 0.10), (0.09, h - 0.112), (0.2, h - 0.118)], pool, (x, mid), 8, True, "Well"))
        out.append(sheet(edge, holes, h, white, name="Top"))
    out.append(soft_box(-w / 2 + 0.05, w / 2 - 0.05, hinge - 0.05, hinge + 0.05, 0.02, h - 0.06, white, 0.01, 2, "Hinge"))
    for x in (-1.6, 1.6):  # The two hinges.
        out.append(soft_box(x - 0.22, x + 0.22, hinge - 0.03, hinge + 0.03, h - 0.09, h - 0.012, white, 0.012, 3, "Hinge"))
    return out


OVAL = 1.36  # The pans are wider than deep.


def _widen(o, x, y):
    for v in o.data.vertices:
        v.co.x, v.co.y = v.co.x * OVAL + x, v.co.y + y


def _spot(i, row):
    """The middle of a pan. The first row is the one behind, black on its left."""
    w, d, _ = size("paint tray")
    return (i - 1.5) * 1.13, -d / 2 + (1.13 if row == 0 else 0.42)


# ---- kraft paper -------------------------------------------------------------------------------------------------------

def _dice(i, j, salt):
    """The same random number for the same place, wherever the paper begins."""
    q = np.sin(i * 127.1 + j * 311.7 + salt * 74.7) * 43758.5453
    return q - np.floor(q)


def _soft(x, y, wave, salt):
    """Smooth noise between -1 and 1."""
    a, b = x / wave, y / wave
    i, j = np.floor(a), np.floor(b)
    u, v = a - i, b - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return 2 * ((_dice(i, j, salt) * (1 - u) + _dice(i + 1, j, salt) * u) * (1 - v) + (_dice(i, j + 1, salt) * (1 - u) + _dice(i + 1, j + 1, salt) * u) * v) - 1


def _facets(x, y, gap, salt, sharp, share):
    """Flat pieces between random points. Returns their height (-1 to 1) and the ridges along some of their edges."""
    lo, hi = (x.min() - 2 * gap, y.min() - 2 * gap), (x.max() + 2 * gap, y.max() + 2 * gap)
    i, j = np.meshgrid(np.arange(math.floor(lo[0] / gap), math.ceil(hi[0] / gap) + 1), np.arange(math.floor(lo[1] / gap), math.ceil(hi[1] / gap) + 1))
    i, j = i.ravel().astype(float), j.ravel().astype(float)
    p = np.stack([(i + _dice(i, j, salt)) * gap, (j + _dice(i, j, salt + 1)) * gap], 1)
    high = 2 * _dice(i, j, salt + 2) - 1
    got = geometry.delaunay_2d_cdt([Vector(q) for q in p], [], [], 0, 1e-6)
    p = np.array([tuple(q) for q in got[0]])
    high = high[[o[0] for o in got[3]]]
    z, ridge = np.zeros_like(x), np.zeros_like(x)
    order = np.argsort(x.ravel(), kind="stable")
    fx, fy = x.ravel()[order], y.ravel()[order]
    oz, oridge = np.zeros(len(fx)), np.zeros(len(fx))
    for t in got[2]:
        a, b, c = p[list(t)]
        s, e = np.searchsorted(fx, (min(a[0], b[0], c[0]), max(a[0], b[0], c[0])))
        if s == e:
            continue
        sx, sy = fx[s:e], fy[s:e]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-9:
            continue
        u = ((b[0] - sx) * (c[1] - sy) - (c[0] - sx) * (b[1] - sy)) / area
        v = ((c[0] - sx) * (a[1] - sy) - (a[0] - sx) * (c[1] - sy)) / area
        w = 1 - u - v
        k = np.nonzero((u >= 0) & (v >= 0) & (w >= 0))[0]
        if not len(k):
            continue
        bary = (u[k], v[k], w[k])
        oz[s + k] = sum(q * high[n] for q, n in zip(bary, t))
        for m in range(3):  # The edge across from each corner.
            m1, m2 = (m + 1) % 3, (m + 2) % 3
            n1, n2 = t[m1], t[m2]
            mid = (p[n1] + p[n2]) / 2
            luck = float(_dice(np.round(mid[0], 3), np.round(mid[1], 3), salt + 5))
            if luck > share:
                continue
            far = bary[m] * abs(area) / np.hypot(*(p[n1] - p[n2]))
            along = bary[m2] / np.maximum(bary[m1] + bary[m2], 1e-6)
            fade = np.clip(np.sin(math.pi * np.clip(along, 0, 1)) * 1.6, 0, 1)
            # A fold falls off steeply on one side and slowly on the other.
            steep = 0.6 if (p[t[m]] - mid) @ (math.cos(luck * 99), math.sin(luck * 99)) > 0 else 4.5
            oridge[s + k] = np.maximum(oridge[s + k], np.exp(-far / (sharp * steep)) * fade * (0.45 + 0.55 * luck / share))
    z.ravel()[order], ridge.ravel()[order] = oz, oridge
    return z, ridge


def crumple(x, y):
    """The height of the paper at a place of the world, the height that the light sees, and how much it is creased there."""
    wx = x + 0.20 * _soft(x, y, 1.3, 3) + 0.09 * _soft(x, y, 0.45, 5) + 0.02 * _soft(x, y, 0.15, 6)
    wy = y + 0.20 * _soft(x, y, 1.3, 7) + 0.09 * _soft(x, y, 0.45, 9) + 0.02 * _soft(x, y, 0.15, 10)
    a, ra = _facets(wx, wy, 1.6, 11, 0.022, 0.75)
    b, rb = _facets(wx, wy * 1.0, 0.66, 23, 0.015, 0.50)
    c, rc = _facets(wx, wy, 0.27, 37, 0.012, 0.16)
    calm = np.clip(0.55 + 0.75 * _soft(x, y, 2.3, 41), 0.12, 1)  # Some places have been smoothed by hand.
    fold = 0.0170 * ra + 0.0100 * rb * (0.4 + 0.6 * calm) + 0.0034 * rc * calm
    flat = 0.040 * a + 0.0180 * b * (0.45 + 0.55 * calm) + 0.0036 * c * calm
    # The light sees the folds deeper than they are, as the feet of heroes have to stay on the ground.
    return flat + fold, 3.6 * flat + 1.9 * fold, np.clip(ra * 0.9 + rb * 0.7 * calm + rc * 0.4 * calm, 0, 1)


def kraft(x0, x1, y0=-5.5, y1=6.8, step=0.026, flat=(), torn=True):
    """Crumpled brown paper on the table, for this part of the world. flat: places (x, y, half width, half depth) where
    something lies on it and has pressed it down. A bigger step gives a light version of the same shape."""
    nx, ny = max(2, int(round((x1 - x0) / step)) + 1), int(round((y1 - y0) / step)) + 1
    xs, ys = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
    if torn:  # The end is torn by hand.
        rip = 0.16 + 0.10 * _soft(ys * 0 + 3, ys, 0.9, 51) + 0.045 * _soft(ys * 0 + 7, ys, 0.22, 52) + 0.018 * _soft(ys * 0 + 9, ys, 0.06, 53)
        near = np.clip((xs - (x1 - 1.2)) / 1.2, 0, 1)
        xs = xs - rip * near
    h, deep, crease = crumple(xs, ys)
    h = h - h.mean()
    for cx, cy, rx, ry in flat:
        k = np.clip(1.6 - np.hypot((xs - cx) / rx, (ys - cy) / ry), 0, 0.6) / 0.6
        k = 1 - k * k * (3 - 2 * k) * 0.95
        h, deep = h * k, deep * k
    if torn:
        lift = np.clip(near * 1.6 - 0.6, 0, 1) ** 2
        curl = lift * (0.026 + 0.022 * _soft(xs, ys, 1.6, 61))
        h, deep = h * (1 - 0.6 * lift) + curl, deep * (1 - 0.6 * lift) + curl * 2
    h = np.where(h > 0, 0.069 * np.tanh(h / 0.069), 0.049 * np.tanh(h / 0.049))
    m = _brown()
    o = field(xs, ys, h, m, "Kraft")
    gy, gx = np.gradient(deep, step)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1).reshape(-1, 3)
    o.data.normals_split_custom_set_from_vertices(n / np.linalg.norm(n, axis=1, keepdims=True))
    a = o.data.color_attributes.new("Crease", "FLOAT_COLOR", "POINT")
    pale = np.zeros((h.size, 4), np.float32)
    pale[:, 0] = crease.ravel()
    if torn:
        pale[:, 1] = np.clip((near.ravel() - 0.965) / 0.03, 0, 1) * (0.6 + 0.4 * _soft(xs, ys, 0.08, 71).ravel())
    pale[:, 3] = 1
    a.data.foreach_set("color", pale.ravel())
    return [o]


@cached
def _brown(color="#ab8364"):
    """Kraft paper: short fibres in all directions, darker specks, and paler where it was folded or torn."""
    m = Mat("Kraft" + color, color, "Matte", 0.78)
    base = m.noise((1, 1, 1), 0.7, 4, 0.55)
    look = m.ramp(base, [(0.32, shade(color, -0.09)), (0.5, color), (0.70, shade(color, 0.10))])
    fibres = [m.noise(s, 16, 4, 0.75) for s in ((0.6, 2.0, 1), (1.7, 0.8, 1))] + [m.noise((1, 1, 1), 34, 5, 0.8)]
    for f, k in zip(fibres, (0.26, 0.24, 0.5)):
        r = m.ramp(f, [(0.30, "#b08c66"), (0.46, "#f4ede4"), (0.60, "#ffffff"), (0.78, "#fffaf0")])
        mix = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mix.inputs[0].default_value = k
        m.link(look, mix.inputs[6]); m.link(r, mix.inputs[7])
        look = mix.outputs[2]
    split = m.node("ShaderNodeSeparateColor")
    m.link(m.node("ShaderNodeVertexColor", layer_name="Crease").outputs[0], split.inputs[0])
    for i, (c, k) in enumerate((("#ecd0a8", 0.26), ("#efdcbc", 0.9))):
        s = m.node("ShaderNodeMath", operation="MULTIPLY")
        s.inputs[1].default_value = k
        m.link(split.outputs[i], s.inputs[0])
        mix = m.node("ShaderNodeMix", data_type="RGBA")
        m.link(s.outputs[0], mix.inputs[0])
        m.link(look, mix.inputs[6])
        mix.inputs[7].default_value = (*srgb(c), 1)
        look = mix.outputs[2]
    m.paint(look)
    m.bump(m.noise((1, 1, 1), 7, 5, 0.6), 0.06, 0.02)
    return m.bump(fibres[2], 0.16, 0.004)


# ---- spilt paint -------------------------------------------------------------------------------------------------------

# Outlines traced from the mockups, seen from above: across, and away from the player.
SPILLS = {
    "blue": ("#1a60ac", [(110, 150), (135, 118), (200, 100), (270, 75), (330, 55), (420, 52), (480, 62), (530, 78), (600, 75), (650, 85), (690, 115), (700, 138), (728, 158), (715, 180), (670, 195), (630, 208), (600, 235), (540, 247), (480, 240), (430, 235), (390, 245), (320, 258), (250, 255), (215, 240), (200, 215), (190, 190), (150, 183), (115, 170)], [(88, 233, 44)]),
    "pink": ("#c41a58", [(1085, 190), (1105, 160), (1160, 143), (1205, 125), (1225, 95), (1290, 75), (1370, 70), (1450, 78), (1560, 84), (1640, 100), (1665, 135), (1655, 165), (1680, 190), (1715, 215), (1718, 240), (1690, 270), (1630, 285), (1560, 285), (1500, 280), (1440, 290), (1370, 300), (1310, 296), (1275, 285), (1240, 255), (1200, 240), (1140, 235), (1095, 215)], [(1065, 270, 38)]),
    "glue": ("#d9d6d0", [(195, 250), (230, 205), (300, 185), (370, 160), (420, 110), (490, 80), (600, 75), (690, 85), (760, 110), (830, 130), (920, 138), (1010, 130), (1090, 128), (1150, 145), (1172, 175), (1165, 205), (1190, 230), (1205, 262), (1190, 300), (1130, 325), (1060, 345), (1000, 380), (920, 395), (830, 398), (740, 405), (660, 425), (560, 438), (460, 435), (380, 415), (340, 380), (325, 340), (290, 315), (230, 300), (205, 280)], [(145, 390, 70), (1215, 100, 46)]),
}


@cached
def _wet(kind, color):
    m = Mat("Wet" + kind, color, "Gloss", 0.07)
    streak = m.noise((1, 2.0, 1), 0.75, 2, 0.4, 2.0)
    dark = shade(color, -0.14 if kind != "glue" else -0.05)
    m.paint(m.ramp(streak, [(0.30, dark), (0.42, color), (0.52, color), (0.545, dark), (0.57, color), (0.75, dark)]))
    m.b.inputs["Subsurface Weight"].default_value = 0.5 if kind == "glue" else 0.12
    m.b.inputs["Subsurface Radius"].default_value = (0.10, 0.09, 0.08)
    m.b.inputs["Coat Weight"].default_value = 0.5
    m.b.inputs["Coat Roughness"].default_value = 0.02
    m.bump(m.noise((1, 1, 1), 1.6, 2, 0.4), 0.05, 0.05)
    return gleam(m, 1.9 if kind != "glue" else 1.1, wide=0.40, high=0.30)


def _drop(ring, thick, mat, rim=0.12, sink=0.35):
    """Thick liquid within an outline: a steep round edge, swollen, and lower towards the middle."""
    p = np.asarray(ring, float)
    mid = (p.min(0) + p.max(0)) / 2
    steps = np.concatenate([1 - np.linspace(0, 1, 9) ** 1.6 * 0.16, np.linspace(0.80, 0.0002, 13)])
    v = (mid + (p[None] - mid) * steps[:, None, None])
    far = np.sqrt(((v[:, :, None] - p[None, None]) ** 2).sum(-1)).min(-1)
    far[0] = 0
    t = np.clip(far / rim, 0, 1)
    z = thick * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)) * (1 - sink * np.clip((far - rim * 0.8) / 0.40, 0, 1) ** 1.0 * (3 - 2 * np.clip((far - rim * 0.8) / 0.40, 0, 1)) * np.clip((far - rim * 0.8) / 0.40, 0, 1))
    close = np.concatenate([v, v[:, :1]], 1)
    z = np.concatenate([z, z[:, :1]], 1)
    o = field(close[..., 0], close[..., 1], z, mat, "Spill")
    return o, lambda x, y: float(z.ravel()[np.argmin((close[..., 0].ravel() - x) ** 2 + (close[..., 1].ravel() - y) ** 2)])


def puddle(kind="blue"):
    """Spilt glue or paint. It fills its box, and its drops are part of that."""
    w, d = {"glue": (3.4, 1.7)}.get(kind, (3.6, 1.9))
    color, line, drops = SPILLS[kind]
    p = np.array(line, float) * (1, -2)
    q = [np.array([(x + math.cos(a) * r, -2 * y + math.sin(a) * r * 1.0) for a in np.linspace(0, math.tau, 40, endpoint=False)]) for x, y, r in drops]
    every = np.vstack([p] + q)
    lo, hi = every.min(0), every.max(0)
    fit = lambda a: ((a - lo) / (hi - lo) - 0.5) * (w, d)
    m = _wet(kind, color)
    body = smooth(fit(p), 7, True)
    main, high = _drop(body, 0.1, m)
    out = [main] + [_drop(fit(a), 0.062, m, 0.13, 0.0)[0] for a in q]
    rng = random.Random(7)
    mid = (body.min(0) + body.max(0)) / 2
    for _ in range(9):  # Tiny bubbles near the edge.
        e = body[rng.randrange(len(body))]
        x, y = mid + (e - mid) * rng.uniform(0.60, 0.86)
        r = rng.uniform(0.010, 0.022)
        out.append(lathe([(r * math.cos(a), r * 0.55 * math.sin(a)) for a in np.linspace(0, math.pi / 2 - 0.01, 5)], m, (x, y, high(x, y) - 0.002), 14, "Bubble"))
    return out


# ---- crayons in and out of their carton --------------------------------------------------------------------------------

def printed(color, turn=0.0, seed=1):
    """The crayon of real.py with the maker's squiggle on its paper."""
    rng = random.Random(seed)
    long, d = size("crayon")
    r = d / 2 * 1.006
    out = crayon(color)
    black = ink("#2b2524", 0.6)
    for k in (-1, 1):  # Two long swooshes around the name.
        pts = []
        for a in np.linspace(0.15, math.pi - 0.15, 12):
            x, q = -0.13 + math.cos(a) * 0.40, k * math.sin(a) * 0.55 + math.pi / 2 + turn
            pts.append((x, math.cos(q) * r, math.sin(q) * r + d / 2))
        out.append(wire(pts, 0.006, black, resolution=2))
    pts = []
    for i in range(40):  # And something like a name.
        x = -0.40 + 0.54 * i / 39
        q = math.pi / 2 + turn + 0.20 * math.sin(i * 1.25) * rng.choice((0.7, 0.8, 1.5)) * (1.5 if i < 5 else 0.8)
        pts.append((x + 0.020 * math.cos(i * 1.25), math.cos(q) * r, math.sin(q) * r + d / 2))
    out.append(wire(pts, 0.006, black, resolution=1))
    return out


def flap(long, wide, mat, thick=0.022, corner=0.10):
    """A tongue of card with two round corners. Its fold lies along Y at x = 0."""
    c = min(corner, long * 0.45)
    ends = [(long - c + math.cos(a) * c, wide / 2 - c + math.sin(a) * c) for a in np.linspace(math.pi / 2, 0, 7)]
    o = sheet([(0, wide / 2)] + ends + [(x, -y) for x, y in ends[::-1]] + [(0, -wide / 2)], [], thick, mat, thick, "Flap")
    b = o.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments = 0.006, 2
    return [o]


CARTON = (size("crayon box")[0], size("crayon box")[1] - 0.10, size("crayon box")[2], 0.022)  # Wide, deep (with room for the flap that is folded back along the front), high, and how round the folds are.
AROUND = 2 * (CARTON[1] + CARTON[2]) - (8 - math.tau) * CARTON[3]
SIDE = CARTON[1] / 2 - CARTON[3] + math.pi / 2 * CARTON[3] + CARTON[2] / 2 - CARTON[3]  # From the middle of the top to the middle of the front, around the fold.
BARE = (0.95, 0.52)  # A spot of the print with nothing but red.


def _artwork(dense=400):
    """What the printer put on the flat card, as a picture: the top in the middle, the front below it and the back, head down, above."""
    red, cream, blue = "#bf1d10", "#f2ddb4", "#23509a"
    k = 2 * dense
    wide, high = int(CARTON[0] * dense) * 2, int(AROUND * dense) * 2
    page = np.ones((high, wide, 3), np.float32) * [int(red[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    col, row = (lambda x: (x / CARTON[0] + 0.5) * wide), (lambda y: (y / AROUND + 0.5) * high)

    def stripe(y0, y1, color):
        page[int(row(y0)):int(row(y1))] = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    def words(what, x, y, long, tall, color, flip=1):
        o = text(what, 1.0, None, (0, 0, 0), "top", depth=0)
        o.data.calc_loop_triangles()
        v = np.array([q.co[:2] for q in o.data.vertices])
        lo, hi = v.min(0), v.max(0)
        v = (v - (lo + hi) / 2) / (hi - lo) * (long, tall) * flip + (x, y)
        v = np.stack([col(v[:, 0]), row(v[:, 1])], 1)
        for t in o.data.loop_triangles:
            c = v[list(t.vertices)]
            (x0, y0), (x1, y1) = np.floor(c.min(0)).astype(int), np.ceil(c.max(0)).astype(int) + 1
            px, py = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            e = [(b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0]) for a, b in zip(c, np.roll(c, -1, 0))]
            page[y0:y1, x0:x1][(np.minimum.reduce(e) >= -0.01) | (np.maximum.reduce(e) <= 0.01)] = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        bpy.data.objects.remove(o)
    rainbow = ("#eeae1c", "#3c9440", "#2a69b0", "#5c3a92")
    stripe(-0.16, 0.38, cream)
    for i, c in enumerate(rainbow):
        stripe(-0.16 - 0.06 * (i + 1), -0.16 - 0.06 * i, c)
        for s in (-1, 1):
            a, b = sorted((s * (SIDE + 0.11 + 0.03 * i), s * (SIDE + 0.14 + 0.03 * i)))
            stripe(a, b, c)
    words("CRAYONS", -0.505, 0.11, 0.92, 0.25, red)
    words("10", 0.745, 0.11, 0.30, 0.36, blue)  # Right of the window.
    words("BRIGHT WAX COLORS", -0.505, -0.49, 0.86, 0.10, cream)
    words("CRAYONS", -0.17, -SIDE + 0.075, 1.50, 0.25, cream)
    words("CRAYONS", 0, SIDE - 0.075, 1.50, 0.25, cream, -1)
    page = page.reshape(high // 2, 2, wide // 2, 2, 3).mean((1, 3))
    im = bpy.data.images.new("CartonPrint", wide // 2, high // 2)
    im.pixels.foreach_set(np.concatenate([page, np.ones((high // 2, wide // 2, 1))], 2).astype(np.float32).ravel())
    im.pack()
    return im


@cached
def _carton():
    """Printed card: satin colour that has rubbed off along the folds."""
    m = Photo("CartonPrint", "white_plaster_02", "#ffffff", 3.0, 0.35, 0.05, 0.62, finish="Satin", tones=0.04)
    pic, mul = m.node("ShaderNodeTexImage", extension="REPEAT"), m.node("ShaderNodeVectorMath", operation="MULTIPLY")
    pic.image = _artwork()
    m.link(m.node("ShaderNodeUVMap", uv_map="Print").outputs[0], pic.inputs["Vector"])
    m.link(pic.outputs[0], mul.inputs[0]); m.link(m.shade, mul.inputs[1])
    m.shade = mul.outputs[0]
    m.worn("#f0dcc0", 1.35, 0.020)
    return m.bump(m.noise((1, 7, 7), 14, 4, 0.7), 0.05, 0.004)


def _print(o, place=lambda x, y, z: BARE, way=None):
    """Lays the carton's print on a piece of card. place: from its own coordinates to those of _artwork. way: which side is printed; the rest is raw card."""
    d = o.data
    d.materials.clear()
    d.materials.append(_carton().m); d.materials.append(card("#c3b397").m)
    uv = d.uv_layers.new(name="Print").data
    for f in d.polygons:
        f.material_index = int(way is not None and f.normal.dot(Vector(way)) < 0.7)
        for l in f.loop_indices:
            x, y = place(*d.vertices[d.loops[l].vertex_index].co)
            uv[l].uv = (x / CARTON[0] + 0.5, y / AROUND + 0.5)
    return [o]


def _window(x0, x1, y, r):
    return [(cx + math.cos(a) * r, cy + math.sin(a) * r) for cx, cy, s in ((x1 - r, y - r, 0), (x0 + r, y - r, 1), (x0 + r, r - y, 2), (x1 - r, r - y, 3)) for a in np.linspace(s * math.pi / 2, (s + 1) * math.pi / 2, 7)]


def _tube(w, d, h, mat, t=0.022, r=0.022):
    """The folded body of a carton with a window in its top, open at both ends."""
    prof = [(p, q + h / 2) for p, q in rounded(d, h, r, 4)]
    front = prof
    top = [i for i, (p, q) in enumerate(front) if q > h - 1e-6]
    # From the fold behind the top, down the back, below and up the front to the other fold.
    a, b = min(top, key=lambda i: front[i][0]), max(top, key=lambda i: front[i][0])
    n = len(front)
    order = [front[(a + i) % n] for i in range((b - a) % n + 1)]
    v, f = [], []
    for x in np.linspace(-w / 2, w / 2, 9):
        v += [(x, p, q) for p, q in order]
    m = len(order)
    f = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(8) for i in range(m - 1)]
    body = mesh("Carton", v, f, mat)
    far = np.cumsum([0] + [math.dist(p, q) for p, q in zip(order, order[1:])])  # How far around, from the fold in front.
    _print(body, lambda x, p, q: (x, r - d / 2 - far[min(range(m), key=lambda i: math.dist((p, q), order[i]))]))
    s = body.modifiers.new("Card", "SOLIDIFY")
    s.thickness, s.offset, s.material_offset, s.material_offset_rim = t, -1, 1, 1
    y = d / 2 - r
    lid = sheet([(w / 2, y), (-w / 2, y), (-w / 2, -y), (w / 2, -y)], [_window(w * 0.02, w * 0.02 + 0.40, d / 2 - 0.13, 0.16)], h, mat, t, "Lid")
    _print(lid, lambda x, p, q: (x, p), (0, 0, 1))
    b = lid.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments = 0.005, 2
    return [body, lid]


def crayon_carton(seed=2):
    """A red printed carton of crayons lying down, open to the right, with crayons sliding out of it."""
    w, d, h = CARTON[:3]
    m, t = _carton(), 0.022
    long, thick = size("crayon")
    out = _tube(w, d, h, m)
    out += _print(soft_box(-w / 2 + 0.012, -w / 2 + 0.034, -d / 2 + 0.02, d / 2 - 0.02, 0.02, h - 0.02, m, 0.006, 2, "End"), way=(-1, 0, 0))
    tongue = lambda *a, **k: _print(*flap(*a, m, **k), way=(0, 0, -1))  # Folded open, they show the raw inside of the card.
    out += at(tongue(0.36, d - 0.10), w / 2 - 0.012, 0, 0.0, roll=-1.5)
    for s, turn in ((-1, -171), (1, 3)):
        out += at(at(tongue(0.34, h - 0.06, corner=0.06), tilt=90 * s), w / 2 - 0.006, s * (d / 2 - 0.013), h / 2, turn=turn)
    rng = random.Random(seed)
    for low, colors, z in ((True, ("#d0567f", "#8a4a2a", "#c22f33", "#4f9a46", "#e2682c"), t), (False, ("#4f9a46", "#e3b72e", "#2f6fb4", "#e2682c", "#5d3f97"), t + thick * 0.93)):
        for i, c in enumerate(colors):
            y = (i - 2) * 0.262 + (0.05 if low else 0.0) * (1 if i < 4 else 0.2)
            slide = rng.uniform(0.02, 0.12) if low else rng.uniform(0.38, 0.57)
            out += at(crayon(c) if low else printed(c, rng.uniform(-0.5, 0.3), i), w / 2 - long / 2 + slide, y, z, turn=rng.uniform(-1.8, 1.8))
    return at(out, 0, 0.045)


def carton_broken(seed=4):
    """The same carton after a blow: torn, trodden flat, and its crayons around it."""
    m, t = _carton(), 0.022
    rng = random.Random(seed)

    def torn(x0, x1, y0, y1, side, place, up=1):
        """A piece of card with one ragged end. place: which piece of the print it has. up: whether that is above or below."""
        n = 26
        rag = [(x1 + rng.uniform(-0.05, 0.05) + 0.10 * math.sin(i * 0.8 + side), y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        o = sheet([(x0, y1), (x0, y0)] + rag, [], 0, m, t, "Torn")
        return _print(o, lambda x, y, z: (x + place[0], y * up + place[1]), (0, 0, up))
    out = at(torn(-0.72, 0.62, -0.62, 0.62, 0, BARE, -1), -0.40, 0.06, 0.03, turn=4)  # The floor of the box.
    out += at(torn(-0.72, 0.34, -0.58, 0.58, 2, (-0.33, 0)), -0.46, 0.17, 0.315, turn=-6, tilt=3.4, roll=2.4)  # Its lid, sunk in.
    out += at(torn(-0.70, 0.40, -0.10, 0.10, 1, (-0.35, -SIDE - 0.16)), -0.42, -0.62, 0.12, turn=4, tilt=50)  # What is left of the front.
    out += at(torn(-0.30, 0.20, -0.18, 0.18, 3, (0.70, 0)), 0.86, 0.66, 0.045, turn=-152, tilt=4, roll=-3)
    for i, (c, x, y, z, turn, roll) in enumerate((("#c22f33", 0.30, -0.45, 0.04, -3, 0), ("#e3b72e", 0.30, -0.79, 0.0, 3, 0), ("#5d3f97", 0.31, 0.46, 0.045, 12, 0), ("#2f6fb4", 0.26, 0.12, 0.04, 3, 0), ("#e2682c", 0.38, -0.25, 0.175, -1, 12))):
        out += at(printed(c, rng.uniform(-0.6, 0.6), i), x, y, z, turn=turn, roll=roll)
    return out


# ---- paper, marker, chalk ----------------------------------------------------------------------------------------------

def paper_plane():
    """A dart folded from a sticky note of 7.6 x 7.6 cm: 8.3 long with the corners that stick out behind, 5 wide. Its nose to -X; the origin is its middle."""
    L, yellow, glue = cm(7.6), thin("#f2e290", 0.30, 0.2), thin("#dcc873", 0.30, 0.1)
    bend = math.atan(cm(0.9) / L)  # Where the wings are folded down: a line from the nose to 0.9 cm above the keel.
    c, s_ = math.cos(bend), math.sin(bend)

    def piece(points, s, mat, lift=0.0, loose=0.0, thick=0.005):
        """points: on the flat note, x from the nose and y from its middle line, in lengths of the note. loose: how far folded paper springs up, away from its fold."""
        bm = bmesh.new()
        bm.faces.new([bm.verts.new((x * L, y * L, 0)) for x, y in points])
        for at_, way in [((0, 0, 0), (-s_, c, 0))] + [((x, 0, 0), (1, 0, 0)) for x in np.arange(0.1, 1.7, 0.1)] + [((0, y, 0), (-s_, c, 0)) for y in np.arange(0.08, 0.6, 0.08)]:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=at_, plane_no=way)
        for v in bm.verts:
            x, y, _ = v.co
            along, out_, gap = x * c + y * s_, y * c - x * s_, 0.008 + 0.045 * x / L
            up = lift + loose * max(0, x * 0.4142 - y)
            if out_ > 1e-6:
                v.co = (along, s * (gap + out_), out_ * (0.12 + 0.03 * s) + 0.10 * out_ * out_ + up)
            else:
                v.co = (along, s * max(0.001, gap * y / max(x * s_ / c, 1e-6) - up), out_)
        d = bpy.data.meshes.new("Fold")
        bm.to_mesh(d)
        bm.free()
        o = bpy.data.objects.new("Fold", d)
        bpy.context.collection.objects.link(o)
        d.materials.append(mat.m)
        if thick:
            k = o.modifiers.new("Paper", "SOLIDIFY")
            k.thickness, k.offset = thick, 0
        return o
    over = lambda x, y: ((x + y) * math.sqrt(0.5), (x - y) * math.sqrt(0.5))  # The second fold, which lays what is outside of 22.5 degrees back over the wing.
    out, edge = [], math.tan(math.pi / 8)
    for s in (-1, 1):
        out.append(piece([(0, 0), (1, 0), (1, edge)], s, yellow))
        out.append(piece([(0, 0), over(0.5, 0.5), over(1, 0.5), (1, edge)], s, yellow, 0.006, 0.05))
    # The strip with the glue, 1.3 cm wide, was along one side of the note, so now it crosses one wing.
    q = 0.5 - 1.3 / 7.6
    out.append(piece([over(q, q), over(0.5, 0.5), over(1, 0.5), (1, edge), over(q / edge, q)], 1, glue, 0.0095, 0.05, 0))
    return at(out, -0.55 * L)


def _around(o, r):
    """Bends flat print (x across, y along) around the Y axis; z lifts it off."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for x in np.arange(-0.3, 0.301, 0.03):  # Fine enough strips to follow the curve.
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x + 0.001, 0, 0), plane_no=(1, 0, 0))
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.vertices:
        q, up = p.co.x / r, r + p.co.z
        p.co = (math.sin(q) * up, p.co.y, math.cos(q) * up)
    return o


def big_marker(color="#1f66b8"):
    """A dot marker, the fat kind for small hands, 15 x 3.5 cm: bottle, neck and a smooth cap. It lies along Y, its cap to the player. The origin is its middle."""
    r, half = 0.35, 1.5
    bottle, cap = gleam(plastic(shade(color, 0.16), 0.30), 0.5), gleam(plastic(shade(color, -0.12), 0.24), 0.8)
    turned = lambda p, mat: lathe([tuple(q) for q in smooth(p, 2)], mat, sides=72)
    # Turned around Z here and laid down afterwards: z = 0 is the end of the cap.
    out = [turned([(0, 0.0), (0.10, 0.006), (0.19, 0.032), (0.255, 0.085), (0.296, 0.16), (0.314, 0.25), (0.32, 0.36), (0.32, 0.55), (0.32, 0.735), (0.315, 0.752), (0.30, 0.758), (0.24, 0.758)], cap),
           lathe([(0.232, 0.74), (0.232, 0.79), (0.262, 0.796), (0.266, 0.81), (0.262, 0.826), (0.232, 0.832), (0.232, 0.87)], plastic("#eeeae2", 0.30), sides=72),
           turned([(0.226, 0.852), (0.25, 0.862), (0.296, 0.892), (0.328, 0.945), (0.342, 1.01), (r - 0.006, 1.09), (r - 0.006, 1.6), (r - 0.006, 2.2), (r - 0.006, 2.87), (r - 0.012, 2.925), (r - 0.032, 2.97), (r - 0.075, 2.997), (0.22, 3.0), (0.18, 2.985), (0.10, 2.975), (0, 2.975)], bottle)]
    out = at(out, 0, -half, 0, tilt=-90)
    # A paper label with words and dots, all around.
    b = r - 0.0055
    ring = lambda y0, y1, mat, lift=0.002: at([lathe([(b, y0), (b + lift, y0 + 0.002), (b + lift, y1 - 0.002), (b, y1)], mat, sides=72)], tilt=-90)
    blue = Mat("Label" + color, color, "Satin", 0.38).mottle(0.03, 4)
    out += ring(-0.32, 1.22, Mat("Print", "#f2ecdd", "Satin", 0.45)) + ring(-0.28, -0.235, blue, 0.003) + ring(1.135, 1.18, blue, 0.003)
    mid = 0.45
    for q, lines in ((0.0, (("DOT", 0.34, -0.10, ink("#2b2a30", 0.5)), ("MARKER", 0.215, 0.14, blue))), (math.pi, (("washable", 0.19, -0.06, blue), ("60 ml", 0.10, 0.12, blue)))):
        for words, tall, x, mat in lines:
            o = text(words, tall, mat, (0, 0, 0), "top", "Arial Rounded Bold.ttf", 0.002, turn=90)
            o.data.transform(Matrix.Translation((x, mid, 0.002)))
            out += at([_around(o, b)], roll=math.degrees(q))
    for side in (-1, 1):  # What it paints, at both sides, so that it can be seen to roll.
        for x, y, big, tone in ((0.0, 0.0, 0.19, color), (-0.13, 0.42, 0.10, "#d2453d"), (0.12, 0.38, 0.075, "#e5b233"), (0.11, -0.40, 0.11, "#4f9a46"), (-0.14, -0.36, 0.07, "#8a5aa8")):
            dot = [(x + math.sin(a) * big, mid + side * y + e * max(math.cos(a), 0.01) * big, 0.0035) for a in np.linspace(-1, 1, 25) * math.pi / 2 for e in (-1, 1)]
            out += at([_around(mesh("Dot", dot, [(i, i + 2, i + 3, i + 1) for i in range(0, 48, 2)], Mat("Dot" + tone, tone, "Satin", 0.4)), b)], roll=side * 90)
    return out


def chalk_stick(color="#dcd8ce", long=cm(7.5)):
    """A used piece of blackboard chalk, 1.05 cm thick, along X around the origin."""
    r = cm(1.05) / 2
    m = Mat("Chalk" + color, color, "Matte", 0.97).mottle(0.05, 9)
    m.bump(m.noise((1, 1, 1), 45, 5, 0.75), 0.8, 0.014).bump(m.noise((1, 1, 1), 9, 3), 0.18, 0.02)
    o = lathe([(0, 0.004), (r * 0.55, 0.0), (r * 0.80, 0.008), (r * 0.90, 0.035)] + [(r * (0.92 + 0.08 * t), 0.05 + (long - 0.13) * t) for t in np.linspace(0, 1, 10)] + [(r * 0.97, long - 0.05), (r * 0.80, long - 0.022), (r * 0.45, long - 0.004), (0, long)], m, sides=40)
    rng = random.Random(3)
    for v in o.data.vertices:  # One end is written off at a slant.
        if v.co.z > long - 0.09:
            v.co.z = max(long - 0.10, v.co.z - max(0, v.co.x + 0.03) * 0.55)
        v.co.x *= 1 + rng.uniform(-0.012, 0.012)
    return at([o], -long / 2, 0, 0, roll=90)


def scatter(seed=1, count=8, w=5.0, d=3.0):
    """Loose crayons and pencils on the table, none on top of another."""
    rng = random.Random(seed)
    out, placed = [], []
    for i in range(count):
        for _ in range(400):
            long, thick = size("crayon" if i % 5 not in (1, 4) else "pencil")
            q = rng.uniform(0, math.tau)
            way = np.array([math.cos(q), math.sin(q), 0]) * long / 2
            if 2 * abs(way[0]) > w - thick or 2 * abs(way[1]) > d - thick:
                continue
            m = np.array([rng.uniform(-1, 1) * (w - thick - 2 * abs(way[0])) / 2, rng.uniform(-1, 1) * (d - thick - 2 * abs(way[1])) / 2, 0])
            if all(_gap((m - way, m + way), o) > 0.235 for o in placed):
                placed.append((m - way, m + way))
                c = CRAYONS[(i * 3 + seed) % len(CRAYONS)]
                one = printed(c, rng.uniform(-1, 1), i) if long < 2.5 else pencil(rng.choice(("#e2a32c", "#c23a34", "#3a78b4", "#4d9a50")))
                out += at(one, m[0], m[1], 0, turn=math.degrees(q))
                break
    return out


# ---- children's drawings -----------------------------------------------------------------------------------------------

PAGE = (cm(30), cm(22))


def _sun(dense=150):
    """A smiling crayon sun over a meadow. Its lines are about 0.5 cm wide, as a real crayon leaves them."""
    wide, high = (int(round(q * dense)) for q in PAGE)
    rng = np.random.default_rng(8)
    noise = rng.random((high, wide), np.float32)
    tooth = (noise + np.roll(noise, 1, 0) + np.roll(noise, 1, 1) + np.roll(noise, (1, 1), (0, 1))) / 4
    page = np.ones((high, wide, 3), np.float32) * (250, 245, 233) / 255
    y, x = np.mgrid[0:high, 0:wide].astype(np.float32)
    x, y = (x - wide / 2) / dense, (y - high / 2) / dense

    def line(p, color, press=0.8, width=0.046):
        p = np.asarray(p, float) + rng.normal(0, 0.012, (len(p), 2))
        lo, hi = [np.clip(((q + np.array(PAGE) / 2) * dense).astype(int), 0, (wide, high)) for q in (p.min(0) - 0.1, p.max(0) + 0.1)]
        cut = np.s_[lo[1]:hi[1], lo[0]:hi[0]]
        X, Y = x[cut], y[cut]
        far = np.full(X.shape, 9.0, np.float32)
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
            far = np.minimum(far, np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]))
        k = np.clip((np.clip(1.25 - far / width, 0, 1) * (0.55 + press) - tooth[cut] * 0.95 + 0.12) * 3.2, 0, 0.93)[..., None]
        page[cut] = page[cut] * (1 - k) + np.array([int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]) * k
    arc = lambda r, a0, a1, cx=0, cy=0, n=40: [(cx + math.cos(a) * r, cy + math.sin(a) * r) for a in np.linspace(a0, a1, n)]
    cx, cy, R = -0.35, 0.90, 0.80  # High up, for the players see only the upper edge of the sheet.
    zig, c, s = [], math.cos(0.5), math.sin(0.5)
    for i, q in enumerate(np.arange(-R + 0.06, R - 0.03, 0.10)):  # Scribbled to and fro.
        e = math.sqrt(max(R * R - q * q, 0)) * 0.97
        zig += [(-e, q), (e, q + 0.05)] if i % 2 == 0 else [(e, q), (-e, q + 0.05)]
    line([(cx + a * c - b * s, cy + a * s + b * c) for a, b in zig], "#f2c23c", 0.62)
    line(arc(R, 0, math.tau + 0.2, cx, cy, 60), "#e2902c", 0.85)
    for i in range(14):
        a = math.tau * i / 14 + 0.1
        line([(cx + math.cos(a + 0.04 * k) * q, cy + math.sin(a + 0.04 * k) * q) for k, q in enumerate(np.linspace(0.95, 1.27 if i % 2 else 1.16, 5))], "#e2902c" if i % 2 else "#ecb234")
    for e in (-0.29, 0.29):
        line(arc(0.045, 0, math.tau, cx + e, cy + 0.18, 8), "#4a3e3e", 0.9)
        line(arc(0.08, 0, math.tau, cx + e * 1.8, cy - 0.10, 10), "#e47a72", 0.45)
    line(arc(0.36, math.pi + 0.45, math.tau - 0.45, cx, cy + 0.02, 16), "#4a3e3e", 0.9)
    for x0, y0, k in ((2.0, 1.35, 1.0), (-2.35, 0.75, 0.75)):  # Clouds, each in one go.
        line([(x0 + k * (q[0] + 0.52 * math.cos(a) * 0.5), y0 + k * (q[1] + 0.52 * math.sin(a) * 0.5)) for q, a0, a1 in (((-0.42, 0), 1.3, 4.2), ((-0.05, -0.10), 3.9, 5.6), ((0.38, 0), 4.3, 7.8), ((0.0, 0.20), 0.1, 3.1)) for a in np.linspace(a0, a1, 12)] + [(x0 - k * 0.36, y0 + k * 0.25)], "#6fa3cc", 0.7)
    for x0, y0 in ((-2.35, 1.62), (-1.85, 1.34)):  # Birds.
        line([(x0 - 0.22, y0 + 0.07), (x0 - 0.13, y0 + 0.12), (x0 - 0.03, y0), (x0 + 0.07, y0 + 0.13), (x0 + 0.21, y0 + 0.09)], "#4a3e3e", 0.75, 0.036)
    blades = [(q, -2.06 + (0.30 + 0.10 * math.sin(q * 5)) * (i % 2)) for i, q in enumerate(np.arange(-2.88, 2.9, 0.085))]
    line(blades, "#4f9a46", 0.75)
    for x0, y0, tone in ((1.55, -0.72, "#d0567f"), (2.35, -1.05, "#5d3f97"), (-2.05, -0.95, "#c22f33")):
        line([(x0 + 0.06, -1.85), (x0 - 0.03, (y0 - 1.85) / 2), (x0, y0)], "#4f9a46")
        line(arc(0.16, 0.2, 2.4, x0 + 0.12, -1.62, 8), "#4f9a46")
        for i in range(6):
            line(arc(0.095, 0, math.tau, x0 + math.cos(i * math.tau / 6) * 0.19, y0 + math.sin(i * math.tau / 6) * 0.19, 9), tone, 0.75)
        line(arc(0.04, 0, math.tau, x0, y0, 7), "#ecb234", 0.9)
    im = bpy.data.images.new("Sun", wide, high)
    im.pixels.foreach_set(np.concatenate([page, np.ones((high, wide, 1))], 2).astype(np.float32).ravel())
    im.pack()
    return im


PICTURES = {"sun": _sun}


def drawing(kind="sun"):
    """A sheet of thick drawing paper, 30 x 22 cm, with a child's crayon picture. Its corners curl a little."""
    (w, d), t = PAGE, 0.018
    m = Mat("Drawing" + kind, "#f4eee0", "Matte", 0.85)
    c, k, mul = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeMapping"), m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    k.inputs["Scale"].default_value = (1 / w, 1 / d, 1)
    k.inputs["Location"].default_value = (0.5, 0.5, 0)
    m.link(c.outputs["Object"], k.inputs["Vector"])
    pic = m.node("ShaderNodeTexImage", extension="EXTEND")
    pic.image = PICTURES[kind]()
    m.link(k.outputs[0], pic.inputs["Vector"])
    mul.inputs[0].default_value = 1
    mul.inputs[6].default_value = (0.88, 0.865, 0.83, 1)
    m.link(pic.outputs[0], mul.inputs[7])
    m.paint(mul.outputs[2])
    m.bump(m.noise((1, 1, 1), 26, 4, 0.65), 0.28, 0.008)
    x, y = np.meshgrid(np.linspace(-w / 2, w / 2, 121), np.linspace(-d / 2, d / 2, 89))
    z = np.full(x.shape, t)
    for sx, sy, k_, reach in ((1, -1, 0.16, 0.9), (-1, -1, 0.07, 0.7), (1, 1, 0.12, 0.9), (-1, 1, 0.09, 0.8)):
        far = (w / 2 - sx * x) * 0.75 + (d / 2 - sy * y)
        z += k_ * np.clip(1 - far / reach, 0, 1) ** 2
    z += 0.006 * (1 + np.sin(x * 1.7 + 0.6) * np.cos(y * 1.3))
    o = field(x, y, z, m, "Drawing")
    s = o.modifiers.new("Paper", "SOLIDIFY")
    s.thickness, s.offset = t, -1
    return [o]
