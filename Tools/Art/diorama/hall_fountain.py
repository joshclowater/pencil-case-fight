"""Zone 4 of the hallway: the foot of the drinking fountain and the wet linoleum in front of it. Runs inside Blender, on top of real.py.

One unit is five centimetres, and everything is as big as in a real school: a floor tile is six units wide, a locker too, and
the base board is taller than a hero. Of all the big things one only sees the lowest 25 centimetres, so what makes them
recognisable has to be down there. Every function returns objects standing on Z = 0. What belongs to the wall has the wall at
Y = 0 and comes forward to -Y.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import backdrops_room as rooms
import kit
import real
import things_art as art
import things_boss as boss
from kit import Mat, lathe, mesh, srgb, text
from real import Photo, at, cached, cm, ink, plastic, shade, size, soft_box, steel
from things_boss import _grey, _math, _mix
from things_sill import bits, span, tubes

TAU = math.tau
DRAWINGS = Path(__file__).resolve().parent / "drawings/hall"
LEFT, RIGHT = 94.0, 139.0  # Where the floor begins (under the slide of the lockers) and where the trophy bench takes over.
WALL_X, WALL_Y = 117.6, 7.9  # The near wall begins here; to the left of it one looks across the hallway.
TILE, TEAL = size("floor tile")[0], 4.6  # How wide the floor tiles are, and how far back the teal ones begin.
JOINT = RIGHT - 7 * TILE  # Here two tiles meet, so that the next zone begins with a whole one.
STEEL = "#b4aea3"


# ---- materials ---------------------------------------------------------------------------------------------------------

def _xyz(m, vector):
    s = m.node("ShaderNodeSeparateXYZ")
    m.link(vector, s.inputs[0])
    return s.outputs


@cached
def linoleum(color, kind="cream"):
    """A polished floor tile: marbled, with flecks of other colours that are half a centimetre to a centimetre long, and with scuffs and dirt along its joints."""
    m = Mat("Lino" + color, color, "Satin", 0.2)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    own = rooms.apart(m)  # Every tile has its own piece of the pattern.
    bend = m.node("ShaderNodeTexNoise")
    bend.inputs["Scale"].default_value, bend.inputs["Detail"].default_value = 2.4, 3
    m.link(own, bend.inputs["Vector"])
    wander = m.node("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    wander.inputs[1].default_value = (0.35, 0.35, 0)
    m.link(bend.outputs["Color"], wander.inputs[0]); m.link(own, wander.inputs[2])

    def stretched(scale):
        p = m.node("ShaderNodeMapping")
        p.inputs["Scale"].default_value = scale
        m.link(wander.outputs[0], p.inputs["Vector"])
        return p.outputs["Vector"]

    def cloud(scale, size, detail=5):
        n = m.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = size, detail, 0.65
        m.link(stretched(scale), n.inputs["Vector"])
        return n.outputs["Fac"]
    marble = m.ramp(cloud((0.5, 2.2, 1), 3.4), [(0.30, shade(color, -0.10)), (0.48, color), (0.62, color), (0.76, shade(color, 0.16))])
    paint = _mix(m, 0.35, marble, m.ramp(cloud((1.2, 5, 1), 11.0), [(0.35, shade(color, -0.16)), (0.55, color), (0.75, shade(color, 0.22))]))
    darks = {"cream": ("#5d6058", "#8a6a4c", "#6f7f79", "#a98a66"), "teal": ("#3d5a55", "#8f9f92", "#4a5d58", "#b9bda9")}[kind]
    for size, scale, few, colors, much in ((8.5, (0.50, 1.6, 1), 0.60, darks, 0.80), (16.0, (0.42, 1.7, 1), 0.42, darks[::-1], 0.62), (11.5, (0.36, 1.9, 1), 0.52, (shade(color, 0.55),) * 4, 0.55), (25.0, (0.5, 1.5, 1), 0.45, darks, 0.45)):
        v = m.node("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = size
        m.link(stretched(scale), v.inputs["Vector"])
        c = m.node("ShaderNodeSeparateColor")
        m.link(v.outputs["Color"], c.inputs[0])
        r = k("MULTIPLY", k("SUBTRACT", c.outputs[0], few, True), 0.52)  # Most cells have no fleck at all.
        fleck = k("MULTIPLY", k("DIVIDE", k("SUBTRACT", r, v.outputs["Distance"]), 0.022, True), much)
        pick = m.ramp(c.outputs[1], [(0.0, colors[0]), (0.25, colors[1]), (0.5, colors[2]), (0.75, colors[3])])
        pick.node.color_ramp.interpolation = "CONSTANT"
        paint = _mix(m, fleck, paint, pick)
    # No two tiles have quite the same tone.
    r = m.node("ShaderNodeObjectInfo")
    paint = _mix(m, 1.0, paint, _grey(m, k("ADD", k("MULTIPLY", r.outputs["Random"], 0.07), 0.95)), "MULTIPLY")
    # Scuffs: the picture of scratches that the desk has, laid over the whole floor; and a dirty line where the mop never gets.
    place = m.node("ShaderNodeNewGeometry").outputs["Position"]
    x, y, _ = _xyz(m, place)
    spot = m.node("ShaderNodeCombineXYZ")
    m.link(k("MULTIPLY", x, 1 / 15), spot.inputs[0]); m.link(k("MULTIPLY", y, 1 / 15), spot.inputs[1])
    t = m.node("ShaderNodeTexImage", interpolation="Cubic")
    t.image = boss._wear().m
    m.link(spot.outputs[0], t.inputs[0])
    w = m.node("ShaderNodeSeparateColor")
    m.link(t.outputs[0], w.inputs[0])
    paint = _mix(m, k("MULTIPLY", w.outputs[0], 0.30), paint, shade(color, 0.45))
    paint = _mix(m, k("MULTIPLY", w.outputs[1], 0.35), paint, "#7a6a55")
    near = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    edge = k("SUBTRACT", TILE / 2, k("MAXIMUM", k("ABSOLUTE", near[0]), k("ABSOLUTE", near[1])))
    rough = m.noise((1, 1, 1), 5, 6, 0.75)
    paint = _mix(m, k("MULTIPLY", span(m, k("ADD", edge, k("MULTIPLY", rough, 0.10)), 0.16, 0.03), 0.45), paint, "#8d7a5e")
    big = m.node("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value, big.inputs["Detail"].default_value = 0.45, 5
    m.link(place, big.inputs["Vector"])
    paint = _mix(m, 1.0, paint, _grey(m, k("ADD", k("MULTIPLY", big.outputs["Fac"], 0.22), 0.89)), "MULTIPLY")
    m.paint(paint)
    # Polish, worn off where many feet have been.
    hand = m.node("ShaderNodeTexNoise")
    hand.inputs["Scale"].default_value, hand.inputs["Detail"].default_value = 1.1, 7
    m.link(place, hand.inputs["Vector"])
    m.link(k("ADD", span(m, hand.outputs["Fac"], 0.35, 0.70, 0.07, 0.22), k("MULTIPLY", w.outputs[0], 0.2), True), m.b.inputs["Roughness"])
    m.b.inputs["Specular IOR Level"].default_value = 0.8
    # A coat of wax, in which the things along the wall are seen again.
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat IOR"].default_value = 0.85, 1.75
    m.link(span(m, hand.outputs["Fac"], 0.32, 0.72, 0.045, 0.16), m.b.inputs["Coat Roughness"])
    swim = m.node("ShaderNodeTexNoise")
    swim.inputs["Scale"].default_value, swim.inputs["Detail"].default_value = 1.4, 2
    m.link(place, swim.inputs["Vector"])
    m.bump(swim.outputs["Fac"], 0.12, 0.04)
    return m.bump(bend.outputs["Fac"], 0.04, 0.01)


def water(reach, seed):
    """Clear water: the floor shows through it a little darker and cooler, its rim is a fine dark line with a glint, and it mirrors a window with its bars.

    reach: half its width and half its depth, so that the window is in the right half, whatever its size.
    """
    m = Mat("Water%d" % seed, "#ffffff", "Gloss", 0.02)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    ripple = m.noise((1, 1, 1), 1.3, 2, 0.4)
    m.bump(ripple, 0.22, 0.05)
    normal = _xyz(m, m.node("ShaderNodeNewGeometry").outputs["Normal"])
    steep = k("ABSOLUTE", normal[2])  # The sunlight that comes back up from the floor sees it from below.
    clear, shine, mix, add, glow = m.node("ShaderNodeBsdfTransparent"), m.node("ShaderNodeBsdfGlossy"), m.node("ShaderNodeMixShader"), m.node("ShaderNodeAddShader"), m.node("ShaderNodeEmission")
    rim = span(m, steep, 0.93, 0.45)
    m.link(_mix(m, rim, "#cfe0ee", "#74777b"), clear.inputs[0])
    shine.inputs["Roughness"].default_value = 0.015
    m.link(m.height, shine.inputs["Normal"])
    f = m.node("ShaderNodeFresnel")
    f.inputs[0].default_value = 1.42
    m.link(m.height, f.inputs["Normal"])
    # Only for the eye: from below, where the floor looks for the sun, water would be a closed mirror.
    m.link(k("MULTIPLY", k("MULTIPLY", f.outputs[0], 1.6, True), m.node("ShaderNodeLightPath").outputs["Is Camera Ray"]), mix.inputs[0])
    m.link(clear.outputs[0], mix.inputs[1]); m.link(shine.outputs[0], mix.inputs[2])
    # The window: a pane with sharp edges and a cross of bars, which the still water only bends a little, and a piece of the next one beside it.
    c = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    sway = k("MULTIPLY", k("SUBTRACT", m.noise((0.5, 1.6, 1), 1.5, 1, 0.3), 0.5), 0.34)
    total = None
    for x, y, wide, deep, much in ((0.30, 0.02, 0.21, 0.60, 1.0), (-0.24, 0.10, 0.12, 0.50, 0.55)):
        v = k("DIVIDE", k("SUBTRACT", c[1], y * reach[1]), deep * reach[1])
        u = k("DIVIDE", k("SUBTRACT", k("SUBTRACT", c[0], x * reach[0]), k("ADD", k("MULTIPLY", c[1], 0.30), sway)), wide * reach[0])
        bar = lambda q, half: span(m, k("ABSOLUTE", q), half, half + 0.05)
        inside = k("MULTIPLY", span(m, k("ABSOLUTE", u), 1.0, 0.94), span(m, k("ABSOLUTE", v), 1.0, 0.94))
        inside = k("MULTIPLY", k("MULTIPLY", inside, k("MULTIPLY", bar(u, 0.05), bar(v, 0.05))), k("MULTIPLY", span(m, v, -1.6, 1.0), much))  # Paler towards the player.
        total = inside if total is None else k("MAXIMUM", total, inside)
    total = k("MULTIPLY", total, span(m, steep, 0.80, 0.96))
    # Where the rim faces the sun and the player it glints.
    facing = k("ADD", k("ADD", k("MULTIPLY", normal[0], -0.47), k("MULTIPLY", normal[1], -0.66)), k("MULTIPLY", normal[2], 0.59))
    glow.inputs[0].default_value = (*srgb("#f4f8ff"), 1)
    m.link(k("ADD", k("MULTIPLY", total, 0.42), k("MULTIPLY", span(m, facing, 0.955, 0.985), 0.9)), glow.inputs[1])
    m.link(mix.outputs[0], add.inputs[0]); m.link(glow.outputs[0], add.inputs[1])
    m.link(add.outputs[0], next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    return m


@cached
def locker_paint(color="#536b79"):
    """Blue enamel on sheet steel, with the skin of an orange, rubbed to the metal at its edges."""
    m = Photo("LockerPaint" + color, "white_plaster_02", color, 5.0, 0.22, 0.05, 0.46, tones=0.07, sat=0.1).worn("#b3b7b3", 0.9, 0.03)
    return m.bump(m.noise((1, 1, 1), 38, 2, 0.5), 0.05, 0.004)


@cached
def brushed(color=STEEL, along="X", rough=0.30):
    """Stainless steel, brushed one way, with water marks and the smears of a cloth."""
    m = Mat("Brushed" + color + along, color, "Metal", rough)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    s = {"X": (0.25, 40, 40), "Z": (40, 40, 0.25), "Y": (40, 0.25, 40)}[along]
    hair, smear, spots = m.noise(s, 2.0, 4, 0.7), m.noise((1, 1, 1), 1.6, 6, 0.65), m.noise((1, 1, 1), 9, 4, 0.6)
    tone = m.ramp(hair, [(0.25, shade(color, -0.10)), (0.5, color), (0.8, shade(color, 0.12))])
    m.paint(_mix(m, span(m, spots, 0.60, 0.72, 0.0, 0.16), tone, shade(color, -0.3)))
    m.link(k("ADD", k("MULTIPLY", hair, 0.16), span(m, smear, 0.3, 0.7, rough - 0.14, rough + 0.06), True), m.b.inputs["Roughness"])
    m.b.inputs["Anisotropic"].default_value = 0.4
    return m.bump(hair, 0.05, 0.004)


@cached
def dark(color="#191715"):
    return Mat("Dark" + color, color, "Matte", 0.9)


@cached
def smudge(color, seed=0, along="X", much=0.85):
    """Something that rubbed off on a wall: streaks that fade out towards all sides. For a sheet whose size is in its own coordinates from -1 to 1."""
    m = Mat("Smudge%s%d%s" % (color, seed, along), color, "Matte", 0.8)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    p = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    far = k("SQRT", k("ADD", k("MULTIPLY", p[0], p[0]), k("MULTIPLY", p[2], p[2])))
    place = m.node("ShaderNodeCombineXYZ")
    for i, (q, s) in enumerate(zip((p[0], p[2]), (0.8, 9.0) if along == "X" else (9.0, 0.5))):
        m.link(k("MULTIPLY", q, s), place.inputs[i])
    place.inputs[2].default_value = seed * 7.3
    n = m.node("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.3, 6, 0.7
    m.link(place.outputs[0], n.inputs["Vector"])
    m.link(k("MULTIPLY", k("MULTIPLY", span(m, n.outputs["Fac"], 0.44, 0.66), span(m, far, 1.0, 0.25)), much), m.b.inputs["Alpha"])
    return m


# ---- shapes ------------------------------------------------------------------------------------------------------------

def pipe(points, radii, mat, sides=12, flat=1.0, name="Pipe"):
    """A round or flattened tube through the points, with its own thickness at each of them. flat: how high it is for its width; its broad side looks up."""
    p = [Vector(q) for q in points]
    v, f = [], []
    for i, q in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 0.02 else Vector((1, 0, 0))
        up = side.cross(t)
        r = radii[i] if hasattr(radii, "__len__") else radii
        v += [q + side * math.cos(a) * r + up * math.sin(a) * r * flat for a in np.linspace(0, TAU, sides, endpoint=False)]
    for i in range(len(p) - 1):
        f += [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for j in range(sides)]
    f += [tuple(range(sides)), tuple(range((len(p) - 1) * sides, len(p) * sides))]
    return mesh(name, v, f, mat)


def curve(points, n=6):
    """A smooth open path through a few points."""
    p = np.asarray(points, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2 + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3) for i in range(1, len(q) - 2)]
    return np.vstack(out + [p[-1:]])


def plate(w, h, r, steps, mat, x=0.0, z=0.0, y=0.0, n=8, cap=True):
    """Rounded rectangles on a wall, one after the other: (inset, how far it comes forward)."""
    return at([art.loft(w, h, r, steps, mat, n=n, cap=cap)], x, y, z, tilt=90)


def perforated(w, d, r, holes, z, thick, mat, name="Grate"):
    """A plate with rounded corners and rows of slots. holes: (x, y, length, width)."""
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution = "2D", "BOTH", thick / 2 - 0.008, 0.008, 0

    def ring(points):
        s = c.splines.new("POLY")
        s.points.add(len(points) - 1)
        for p, q in zip(s.points, points):
            p.co = (*q, 0, 1)
        s.use_cyclic_u = True
    ring(art.rounded(w, d, r, 8))
    for x, y, a, b in holes:
        ring([(x + p, y + q) for p, q in art.rounded(a, b, b / 2 * 0.999, 3)])
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    o.location = (0, 0, z - thick / 2)
    return kit._finish(kit.to_mesh(o), mat, 0, 1, smooth=False)


def smear(wide, high, mat, x=0.0, y=0.0, z=0.0, turn=0.0):
    """A sheet with a smudge on it, a hair in front of a wall."""
    o = mesh("Smear", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], mat, smooth=False)
    o.matrix_world = Matrix.Translation((x, y - 0.006, z)) @ Matrix.Rotation(math.radians(turn), 4, "Y") @ Matrix.Diagonal((wide / 2, 1, high / 2, 1))
    return [o]


def solidly(objects, scale=(1, 1, 1), right=None):
    """The same things with their bevels and places applied, stretched, and cut off where X = right."""
    bpy.context.view_layer.update()
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in objects:
        d = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        d.transform(Matrix.Diagonal((*scale, 1)) @ o.matrix_world)
        if right is not None:
            bm = bmesh.new()
            bm.from_mesh(d)
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(right, 0, 0), plane_no=(1, 0, 0), clear_outer=True)
            bm.to_mesh(d)
            bm.free()
        if d.polygons:  # Some things are cut off completely.
            n = bpy.data.objects.new(o.name, d)
            bpy.context.collection.objects.link(n)
            out.append(n)
        bpy.data.objects.remove(o)
    return out


def screw(r=0.075, mat=None):
    """A round screw with a cross in its head, looking up from Z = 0."""
    out = [lathe([(0, r * 0.45), (r * 0.6, r * 0.42), (r * 0.92, r * 0.2), (r, 0), (r, -0.02)], mat or steel("#c8c3b8", 0.25), sides=20, name="Screw")]
    return out + [kit.box(-a, a, -b, b, r * 0.44, r * 0.47, dark("#3a362f"), 0, name="Cross") for a, b in ((r * 0.5, r * 0.09), (r * 0.09, r * 0.5))]


# ---- the floor ---------------------------------------------------------------------------------------------------------

def floor(x0=LEFT, x1=RIGHT, y0=-5.5, y1=9.4, seed=3, border=TEAL, start=None):
    """Cream tiles of 30 cm, and teal ones along the wall, from Y = border on. Their top is on Z = 0. start: an X where two tiles meet, if not x0."""
    rng = random.Random(seed)
    cream, teal, out, gap = linoleum("#cdbb98"), linoleum("#789489", "teal"), [], cm(0.1)
    start = x0 if start is None else start
    lines = lambda a, b, first: [first + i * TILE for i in range(math.floor((a - first) / TILE + 1e-6), math.ceil((b - first) / TILE - 1e-6))]
    for i, a in enumerate(lines(x0, x1, start)):
        for j, c in enumerate(lines(y0, y1, TEAL)):
            # What the walls and the next zone cover is cut off, but every tile keeps its middle, and so the dirt along its joints.
            x, y = a + TILE / 2, c + TILE / 2
            p, q, r, s = max(a + gap, x0) - x, min(a + TILE - gap, x1) - x, max(c + gap, y0) - y, min(c + TILE - gap, y1) - y
            whole = min(-p, q, -r, s) > TILE / 2 - gap - 1e-4
            o = soft_box(p, q, r, s, -0.2, 0, teal if c > border - 0.01 else cream, 0.007, 2, "Tile")
            # The pattern of one tile runs across that of the next.
            at([o], x, y, rng.uniform(-0.006, 0.0), turn=(90 * ((i + j) % 2) + 180 * rng.randrange(2)) if whole else 0, tilt=rng.uniform(-0.03, 0.03))
            out.append(o)
    out.append(kit.box(x0, x1, y0, y1, -0.3, -0.03, dark("#857459"), 0, name="Joints"))
    # Dust and grains that came in under many shoes, and a few crumbs of somebody's lunch.
    place = lambda z: (rng.uniform(x0, x1), rng.uniform(max(y0, -1.6), min(y1, 7.0)), z)
    grains = [(place(0.003), rng.choice((0.006, 0.008, 0.012))) for _ in range(int((x1 - x0) * 7))]
    crumbs = [(place(0.012), rng.choice((0.014, 0.02, 0.03))) for _ in range(int((x1 - x0) * 0.5))]
    return out + [bits(grains[::2], dark("#6f5f4b"), "Dust", 1), bits(grains[1::2], dark("#a39078"), "Dust", 2), bits(crumbs, Mat("Crumb", "#c99a5e", "Matte", 0.9).mottle(0.2, 20), "Crumbs", 3)]


def fluff(x, y, r, seed):
    """A dust bunny: hair and lint that rolled itself up."""
    rng, threads = random.Random(seed), []
    for _ in range(70):
        p = Vector((rng.gauss(0, 0.4), rng.gauss(0, 0.4), rng.gauss(0, 0.25)))
        way, path = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.6))).normalized(), []
        for _ in range(12):
            path.append((x + p.x * r, y + p.y * r, max(0.004, r * (0.42 + p.z))))
            way = (way + Vector((rng.gauss(0, 0.45), rng.gauss(0, 0.45), rng.gauss(0, 0.35))) - p * 0.35).normalized()
            p = p + way * 0.16
        threads.append(path)
    return [tubes(threads, 0.0035, dark("#b5aea2"), 3, name="Fluff")]


def coin():
    """2.4 cm across, of brass."""
    brass = steel("#d9b165", 0.48)
    r = cm(1.2)
    out = [lathe([(0, 0.026), (r * 0.86, 0.026), (r * 0.88, 0.036), (r * 0.97, 0.036), (r, 0.030), (r, 0.004), (r * 0.97, 0)], brass, sides=72, name="Coin")]
    star = [(x, y, 0.033) for x, y in rooms.star_outline(r * 0.45, 0.5, 90, False)]
    out.append(mesh("Star", star + [(0, 0, 0.040)], [(i, (i + 1) % 10, 10) for i in range(10)], brass, smooth=False))
    return out + [bits([((math.cos(a) * r * 0.70, math.sin(a) * r * 0.70, 0.026), 0.010) for a in np.linspace(0, TAU, 13, endpoint=False)], brass, "Dots")]


def paper_clip():
    """4.6 cm of bent wire, lying flat along X."""
    r = cm(0.05)
    turn = lambda x, a, b, way: [(x + way * math.sin(t) * abs(a - b) / 2, (a + b) / 2 + math.cos(t) * (a - b) / 2) for t in np.linspace(0, math.pi, 11)]
    line = [(-0.16, 0.12)] + turn(0.34, 0.12, -0.12, 1) + turn(-0.36, -0.12, 0.08, -1) + turn(0.24, 0.08, -0.07, 1) + [(-0.20, -0.07)]
    return [tubes([[(x, y, r) for x, y in line]], r, steel("#b9b5ac", 0.25), 8, name="Clip")]


def hair_clip(color="#d2527e"):
    """A snap clip of enamelled sheet steel, 5 cm long."""
    m = Mat("Enamel" + color, color, "Gloss", 0.2)
    shape = lambda k: [(x * k, y * k) for x, y in art.smooth(np.array([(-0.5, 0.0), (-0.44, 0.09), (-0.2, 0.15), (0.15, 0.13), (0.42, 0.06), (0.5, 0.0), (0.42, -0.06), (0.15, -0.13), (-0.2, -0.15), (-0.44, -0.09)]), 5, True)]
    out = [art.sheet(shape(1.0), [[(x * 0.66 - 0.02, y * 0.58) for x, y in shape(1.0)]], 0.05, m, 0.016, "HairClip")]
    return out + [art.sheet([(x * 0.62 + 0.10, y * 0.26) for x, y in shape(1.0)], [], 0.062, m, 0.014, "Tongue")]


def raisin(x, y, seed):
    o = rooms.ball((0, 0, 0), (0.125, 0.085, 0.065), Mat("Raisin", "#3a201c", "Satin", 0.5).mottle(0.3, 14), 20)
    for v in o.data.vertices:
        v.co *= 1 + 0.28 * noise.noise(v.co * 22 + Vector((seed, 0, 0)))
    return at([o], x, y, 0.05, turn=seed * 77)


def please_walk():
    """A sticker on the floor, 20 cm across, with the one rule that nobody keeps here. Many shoes have been over it."""
    teal, white, r = Mat("Sticker", "#2d6b69", "Satin", 0.45), Mat("StickerWhite", "#e9e4d6", "Satin", 0.5), cm(10)
    for m, tone, dirt in ((teal, ("#285f5e", "#357672"), "#8f9a88"), (white, ("#ddd7c6", "#efeadd"), "#a99d84")):
        rub = span(m, m.noise((0.5, 1, 1), 2.6, 8, 0.78), 0.50, 0.70, 0.0, 0.62)
        m.paint(_mix(m, rub, m.ramp(m.noise((1, 1, 1), 0.9, 3), [(0.35, tone[0]), (0.65, tone[1])]), dirt))
    worn = lambda a: 1 + 0.012 * noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, 0))) - 0.10 * max(0, noise.noise(Vector((math.cos(a) * 1.6, math.sin(a) * 1.6, 4))) - 0.2)
    disc = lambda k, z, m: mesh("Disc", [(math.cos(a) * r * k * worn(a), math.sin(a) * r * k * worn(a), z) for a in np.linspace(0, TAU, 140, endpoint=False)], [tuple(range(140))], m, smooth=False)
    out = [disc(1.0, 0.004, teal), disc(0.935, 0.0055, white), disc(0.905, 0.007, teal)]
    for x, y, k in ((-0.42, 0.62, 1), (0.42, 0.94, -1)):  # Two soles, one a step ahead of the other.
        for cy, a, b in ((0.24, 0.235, 0.44), (-0.50, 0.175, 0.24)):
            p = [(x + 0.05 * k * (cy > 0) + math.cos(t) * a * (1 - 0.14 * math.sin(t) * (cy > 0)), y + cy + math.sin(t) * b) for t in np.linspace(0, TAU, 40, endpoint=False)]
            out.append(mesh("Sole", [(*q, 0.0085) for q in p], [tuple(range(40))], white, smooth=False))
    return out + [text("PLEASE", 0.30, white, (0, -0.34, 0.0085), "top", depth=0.0005), text("WALK", 0.74, white, (0, -0.90, 0.0085), "top", depth=0.0005)]


# The outlines of the two puddles, traced from the mockup: across, and away from the player.
# A line from the middle must not cross them twice, or the film folds over itself and shows a crack.
PUDDLES = {
    1: [(215, 510), (255, 465), (340, 440), (400, 410), (345, 375), (312, 345), (345, 310), (420, 285), (540, 250), (660, 236), (800, 230), (880, 198), (990, 192), (1110, 208), (1180, 222), (1128, 270), (1115, 305), (1160, 342), (1240, 362), (1312, 400), (1290, 450), (1228, 488), (1150, 498), (1055, 508), (985, 530), (950, 570), (880, 612), (760, 630), (640, 622), (570, 590), (500, 566), (400, 555), (290, 548)],
    2: [(90, 300), (130, 240), (230, 235), (290, 190), (300, 120), (380, 80), (500, 95), (580, 140), (690, 130), (780, 80), (900, 75), (990, 120), (985, 190), (1050, 230), (1120, 290), (1090, 360), (980, 380), (880, 365), (800, 400), (720, 450), (600, 455), (520, 410), (430, 395), (350, 430), (240, 425), (160, 380)],
}


def puddle(wide, deep, seed):
    """Spilt water that fills this box, with a few drops around it."""
    rng = random.Random(seed)
    p = art.smooth(np.array(PUDDLES[2 - seed % 2], float) * (1, -2), 7, True)
    lo, hi = p.min(0), p.max(0)
    p = ((p - lo) / (hi - lo) - 0.5) * (wide, deep)

    def film(ring, *how):
        o = art._drop(ring, *how)[0]
        if sum(f.normal.z for f in o.data.polygons) < 0:
            o.data.flip_normals()  # Seen from below, water would mirror everything.
        return o
    m = water((wide / 2, deep / 2), seed)
    out = [film(p, 0.045, m, 0.075, 0.25)]
    for _ in range(9):
        a, r = rng.uniform(0, TAU), rng.choice((0.03, 0.045, 0.07, 0.11))
        c = np.array((math.cos(a) * (wide / 2 + rng.uniform(0.05, 0.4)), math.sin(a) * (deep / 2 + rng.uniform(0.02, 0.22))))
        ring = np.array([(c[0] + math.cos(t) * r * (1.25 + 0.15 * math.sin(2 * t + a)), c[1] + math.sin(t) * r) for t in np.linspace(0, TAU, 28, endpoint=False)])
        out.append(film(ring, 0.030, m, min(0.06, r), 0.0))
    return out


def step(w=3.0, d=7.1, h=1.0):
    """A broad solid oak step: two thick treads over a riser, their noses rounded by many feet."""
    rng = random.Random(4)
    out, nose = [], 0.10

    def board(x0, x1, y0, y1, z0, z1, round_):
        """A board around its own middle, so that it is cut from one plank of the photograph."""
        a, b = (x1 - x0) / 2, (y1 - y0) / 2
        return at([soft_box(-a, a, -b, b, z0 - z1, 0, boss._board(-a, a, rng, "oak", True), round_, 5, "Board")], x0 + a, y0 + b, z1)
    out += board(0, w * 0.5 - 0.005, 0.165, d, h - 0.34, h, 0.055) + board(w * 0.5 + 0.005, w, 0.165, d, h - 0.34, h, 0.04)
    out += board(nose, w, 0.12, d, 0, h - 0.335, 0.02) + board(nose - 0.045, w, 0.10, d, 0, 0.13, 0.03)
    front = lambda y, z0, z1, r: at(at([soft_box(-0.035, 0.035, -w / 2 + nose / 2, w / 2 - nose / 2, z0, z1, boss._board(-1, 1, rng, "oak", True), r, 3, "Front")], turn=90), w / 2 + nose / 2, y, 0)
    out += front(0.085, 0, h - 0.335, 0.015) + front(0.045, 0, 0.13, 0.03)
    out += at(at([soft_box(-0.0775, 0.0775, -w / 2, w / 2, -0.34, 0, boss._board(-0.6, 0.6, rng, "oak", True), 0.055, 5, "Nose")], turn=90), w / 2, 0.08, h)
    for x in (0.36, 1.14, 1.88, 2.64):  # Wooden plugs over the screws.
        for y in (0.45, d - 0.9):
            out.append(at([lathe([(0, 0.0), (0.062, 0.0), (0.066, -0.004)], boss._board(-0.1, 0.1, rng, "honey"), sides=24)], x, y, h + 0.001)[0])
    return out


# ---- the wall ----------------------------------------------------------------------------------------------------------

@cached
def plaster(color, gloss=0.9):
    return Photo("Plaster" + color, "white_plaster_02", color, 7.0, 0.28, 0.09, gloss, tones=0.06, sat=0.4)


@cached
def rubber():
    """The rubber of a base board, scuffed pale by brooms and shoes."""
    m = Mat("BaseBoard", "#6c6155", "Satin", 0.42)
    base = m.ramp(m.noise((1, 1, 1), 1.4, 4), [(0.35, "#625849"), (0.65, "#746859")])
    m.paint(_mix(m, span(m, m.noise((0.22, 1, 2.2), 2.4, 7, 0.75), 0.56, 0.70, 0.0, 0.42), base, "#a2957f"))
    return m.bump(m.noise((1, 1, 1), 30, 3), 0.05, 0.004)


def near_wall(w, d=1.5, h=10.0, line=cm(120), round_=True):
    """The wall of the hallway from X 0 to w: glossy paint up to the line, as high as children reach, and a base board of 12 cm. Its face is Y = 0.

    round_: the base board goes on around the left end. Without it the end is one smooth face, for a corner where one would look along the top of the board.
    """
    thick, high = size("base board")
    out = [soft_box(0, w, 0, d, 0, min(line, h), plaster("#d9c49c", 0.5), 0.03, 3, "Dado")]
    if line < h:
        out.append(soft_box(0.008, w - 0.008, 0.010, d, line, h, plaster("#ead9ba"), 0.02, 3, "Wall"))
    out.append(soft_box(-0.10 if round_ else -0.002, w + 0.05, -0.10, d, 0, high, rubber(), 0.045 if round_ else 0.02, 4, "BaseBoard"))
    out.append(soft_box(-thick * 0.6 if round_ else -0.001, w + 0.05, -thick * 0.6, d, 0, 0.16, rubber(), 0.07, 4, "Toe"))
    return out + [soft_box(-0.112 if round_ else 0.015, w + 0.05, -0.112, d, high - 0.10, high - 0.085, dark("#4d453b"), 0, name="Groove")]


@cached
def _bead():
    m = Mat("Bead", "#e6eceb", "Gloss", 0.02)
    m.b.inputs["Transmission Weight"].default_value, m.b.inputs["IOR"].default_value = 0.85, 1.33
    return art.gleam(m, 1.6, wide=0.5, high=0.5)


def drop(x, y, z, r, flat=0.45):
    """A drop of water on something level."""
    return [lathe([(r * math.cos(a), r * flat * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)], _bead(), (x, y, z), 14, "Bead")]


def trickle(x, y, top, z, r):
    """A drop that runs down a front at Y = y, from top to z, and the thin wet line it leaves."""
    line = pipe([(x, y - 0.002, top), (x + 0.004, y - 0.004, (z + top) / 2), (x, y - 0.006, z)], [0.005, 0.009, r * 0.5], _bead(), 8, 0.5, "Trickle")
    return [line] + at(drop(0, 0, 0, r, 0.5), x, y, z, tilt=90)


def trough(w=11.0, d=1.8, h=1.3):
    """The foot of the fountain, 55 cm wide: brushed steel, its corners round, its top a drip grille that is good to stand on."""
    out = []
    steel_ = brushed("#b9b3a8")
    out.append(art.loft(w - 0.16, d - 0.16, 0.30, [(0, 0), (0, 0.16)], dark("#3c3833"), n=8, cap=False, name="Plinth"))
    out.append(art.loft(w, d, 0.36, [(0.10, 0.10), (0.02, 0.10), (0.0, 0.13), (0.0, 0.94), (-0.0, 0.955), (0.018, 0.965), (0.018, 0.985), (0, 0.995), (0, h - 0.05), (0.012, h - 0.018), (0.04, h), (0.15, h), (0.165, h - 0.01), (0.175, h - 0.04), (0.18, h - 0.14), (0.34, h - 0.22)], steel_, n=12, name="Trough"))
    # The grate lies a hair below the rim.
    holes, rng = [], random.Random(2)
    rows, long = 6, 0.58
    for j in range(rows):
        y = (j - (rows - 1) / 2) * 0.230
        n = 14 - (j % 2)
        for i in range(n):
            holes.append(((i - (n - 1) / 2) * 0.730, y, long, 0.092))
    out.append(perforated(w - 0.37, d - 0.37, 0.19, holes, h - 0.008, 0.05, brushed("#bdb7ac"), "Grate"))
    for x in (-w / 6, w / 6):  # Where the three sheets of the front meet.
        out.append(soft_box(x - 0.008, x + 0.008, -d / 2 - 0.002, -d / 2 + 0.01, 0.13, 0.94, dark("#4a453d"), 0, name="Joint"))
        for k in (-1, 1):
            for z in (0.26, 0.80):
                out += at([lathe([(0, 0.016), (0.022, 0.014), (0.034, 0.004), (0.036, -0.004)], steel("#c8c3b8", 0.25), sides=16)], x + k * 0.13, -d / 2, z, tilt=90)
    for x in (-w / 3, 0, w / 3):  # Long raised panels keep the sheets stiff.
        out += plate(w / 3 - 0.75, 0.42, 0.10, [(0, -0.01), (0.004, 0.012), (0.03, 0.022)], steel_, x, 0.53, -d / 2)
    for _ in range(60):
        x, y = rng.gauss(-0.4, 1.7), rng.uniform(-d / 2 + 0.06, d / 2 - 0.3)
        if abs(x) < w / 2 - 0.5:
            out += drop(x, y, h - 0.006, rng.choice((0.014, 0.02, 0.028, 0.04)), 0.4)
    for x, z, n in ((-1.1, 0.80, 0.030), (-0.35, 0.60, 0.035), (0.2, 0.86, 0.026), (1.9, 0.50, 0.030), (-2.6, 0.72, 0.026)):  # Some run down the front.
        out += trickle(x, -d / 2, 0.93, z, n)
    return out


# ---- the fountain ------------------------------------------------------------------------------------------------------

def cabinet(w=10.0, d=1.57, h=10.0):
    """The lowest half metre of a drinking fountain that stands on the floor: brushed steel, 50 cm wide. Its front is Y = 0, and it ends at the base board, Y = d.

    Everything that says what it is sits low enough to be seen: the grille of its cooler, a maker's plate, the sign for drinking
    water, and drops of water that missed the basin far above.
    """
    up, lip = brushed("#c6c2b8", "Z", 0.33), steel("#c9c4b9", 0.25)
    out = [soft_box(-w / 2, w / 2, 0.06, d, 0, h, up, 0.10, 4, "Cabinet"), soft_box(-w / 2 + 0.22, w / 2 - 0.22, 0.02, 0.2, 1.45, 1.66, dark("#2a2722"), 0, name="Gap")]
    out.append(soft_box(-w / 2 + 0.16, w / 2 - 0.16, 0.0, 0.2, 1.72, h, up, 0.05, 4, "FrontPanel"))
    out.append(soft_box(-w / 2 + 0.16, w / 2 - 0.16, 0.0, 0.2, 0, 1.56, up, 0.05, 4, "KickPanel"))
    for x in (-w / 2 + 0.48, w / 2 - 0.48):
        for z in (2.02, 6.6):
            out += at(screw(), x, 0, z, tilt=90)
    # The cooler breathes here: two rows of slats, one centimetre apart.
    x0, x1, z0, n = -4.05, -0.75, 2.35, 11
    out.append(soft_box(x0 - 0.12, x1 + 0.12, -0.012, 0.05, z0 - 0.14, z0 + n * 0.21 + 0.10, up, 0.012, 2, "GrilleFrame"))
    for a, b in ((x0, (x0 + x1) / 2 - 0.07), ((x0 + x1) / 2 + 0.07, x1)):
        for i in range(n):
            out += at(_louvre(a, b, 0.0, up, 0.125, 0.055, 0.05), 0, -0.012, z0 + i * 0.21)
    # The maker's plate, 6 cm wide, and a round sign of 9 cm.
    px, pz, black = 3.35, 2.42, ink("#37332e")
    out += at([art.loft(1.24, 0.62, 0.05, [(0, -0.01), (0, 0.010), (0.006, 0.014)], steel("#d2cdc2", 0.3), n=4, name="MakersPlate")], px, 0, pz, tilt=90)
    for words, high, x, z in (("CHILL", 0.17, -0.25, 0.16), ("MODEL 8-GS   SERIAL 04417", 0.055, 0.0, 0.02), ("115 V   60 Hz   4.2 A", 0.055, 0.0, -0.07), ("FOR INDOOR USE ONLY", 0.055, 0.0, -0.16)):
        out.append(text(words, high, black, (px + x, -0.0150, pz + z), "front", "DIN Alternate Bold.ttf", 0.0005))
    for a in (-0.55, 0.55):
        out += at([lathe([(0, 0.018), (0.016, 0.015), (0.022, 0.0)], lip, sides=12, name="Rivet")], px + a, -0.014, pz, tilt=90)
    out += at(drinking_water(), 3.35, -0.002, 3.85)
    # Kicked with a muddy shoe and a black sole, and lime where the water runs.
    out += smear(1.3, 0.30, smudge("#1f1c1a", 1), -2.6, 0, 0.95, -14) + smear(0.8, 0.16, smudge("#1f1c1a", 2), 2.9, 0, 0.62, 9) + smear(1.0, 0.5, smudge("#6b5c48", 3), 1.7, 0, 0.5, 5)
    out += smear(1.6, 1.1, smudge("#eef0ec", 4, "Z", 0.5), 0.9, 0, 2.15)
    return out + splashes(0.9, 0.0)


def drinking_water():
    """The blue sign for drinking water: a glass under a tap. 9 cm across, its back at Y = 0."""
    blue, white = Mat("SignBlue", "#1f5fa6", "Gloss", 0.3).mottle(0.05, 2), Mat("SignWhite", "#eef1ef", "Gloss", 0.3)
    disc = lambda r, y, m: mesh("Sign", [(math.cos(a) * r, y, math.sin(a) * r) for a in np.linspace(0, TAU, 72, endpoint=False)], [tuple(range(72))], m, smooth=False)
    flat = lambda points, m, y=-0.0135: mesh("Print", [(x, y, z) for x, z in points], [tuple(range(len(points)))], m, smooth=False)
    out = [lathe([(0, 0.006), (0.895, 0.006), (0.90, 0.004), (0.90, 0)], white, sides=72, name="Sign")]
    at(out, 0, 0, 0, tilt=90)
    out.append(disc(0.84, -0.010, blue))
    out.append(flat([(-0.50, 0.44), (0.16, 0.44), (0.16, 0.24), (0.02, 0.24), (0.02, 0.32), (-0.50, 0.32)], white))  # The tap.
    out += [flat([(-0.60, 0.22), (-0.50, 0.22), (-0.50, 0.54), (-0.60, 0.54)], white), flat([(-0.24, 0.44), (-0.16, 0.44), (-0.16, 0.56), (-0.24, 0.56)], white), flat([(-0.36, 0.56), (-0.04, 0.56), (-0.04, 0.62), (-0.36, 0.62)], white)]
    out.append(flat([(0.09 + 0.045 * math.sin(a) * (1 - 0.45 * math.cos(a)), 0.11 + 0.075 * math.cos(a)) for a in np.linspace(0, TAU, 24, endpoint=False)], white))
    out += [flat([(-0.16, -0.06), (0.34, -0.06), (0.27, -0.60), (-0.09, -0.60)], white), flat([(-0.10, -0.06), (0.28, -0.06), (0.26, -0.22), (-0.08, -0.22)], blue, -0.0145)]
    return out


def splashes(x, y, seed=5):
    """Water that missed the basin far above, on a front at Y = y: many small drops, and a few that run down."""
    rng, out = random.Random(seed), []
    for _ in range(40):
        out += at(drop(0, 0, 0, rng.choice((0.016, 0.024, 0.035)), 0.5), x + rng.gauss(0, 0.32), y, rng.uniform(1.75, 6.5), tilt=90)
    for px, top, z, r in ((-0.34, 5.9, 4.55, 0.030), (-0.10, 5.2, 2.72, 0.038), (0.16, 6.4, 3.70, 0.034), (0.40, 4.3, 2.10, 0.036), (0.05, 3.1, 1.95, 0.028)):
        out += trickle(x + px, y, top, z, r)
    return out


# ---- lockers -----------------------------------------------------------------------------------------------------------

def _louvre(x0, x1, z, mat, high, out, rim=0.10):
    """One pressed slat: it bulges towards the player and is open below."""
    nu, nv = 18, 6
    v = []
    for j in range(nv + 1):
        t = min(j / (nv - 1), 1)
        for i in range(nu + 1):
            u = i / nu
            e = min(1, min(u, 1 - u) * (x1 - x0) / rim)
            e = math.sqrt(max(0, 1 - (1 - e) ** 2))
            y = 0 if j == nv else -out * math.sin(t * math.pi / 2) * e
            v.append((x0 + (x1 - x0) * u, y + (0.004 if j in (0, nv) else 0), z + high * (1 - t)))
    f = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    o = mesh("Louvre", v, f, mat)
    under = mesh("Slot", [(x0 + rim / 2, -0.006, z - high * 0.18), (x1 - rim / 2, -0.006, z - high * 0.18), (x1 - rim / 2, -0.006, z + 0.004), (x0 + rim / 2, -0.006, z + 0.004)], [(0, 1, 2, 3)], dark("#1c2227"), smooth=False)
    return [o, under]


def lockers(n=2, w=size("locker")[0], d=5.0, h=10.0, seed=1):
    """The lowest part of a row of closed lockers from X 0 on, each 30 cm wide. Their doors are Y = 0 and the wall is at Y = d.

    Handles and numbers are 90 cm above the floor and higher, where no hero has ever been.
    """
    rng, paint, deep, sill = random.Random(seed), locker_paint(), dark("#1f2a31"), 1.15
    long, edge = n * w, 0.20
    out = [soft_box(0, long, 0.10, d, sill, h, paint, 0.03, 3, "Body"), kit.box(0.06, long - 0.06, 0.07, 0.11, sill + 0.1, h, deep, 0, name="Gap")]
    out.append(soft_box(0.02, long - 0.02, 0.42, d, 0, sill + 0.05, dark("#2b3338"), 0.02, 2, "Foot"))  # Set back, so that toes fit under the doors.
    out.append(soft_box(0, long, 0, 0.5, sill, sill + 0.30, paint, 0.025, 3, "Rail"))
    for i in range(n + 1):
        for a, b in ((i * w - edge, i * w - 0.008), (i * w + 0.008, i * w + edge)):
            if a > -0.01 and b < long + 0.01:
                out.append(soft_box(a, b, 0, 0.14, sill + 0.30, h, paint, 0.022, 3, "Stile"))
    for i in range(n):
        x0, x1, z0 = i * w + edge + 0.03, (i + 1) * w - edge - 0.03, sill + 0.34
        mid, sag = (x0 + x1) / 2, rng.uniform(-0.004, 0.012)
        out.append(soft_box(x0, x1, sag, 0.07, z0, h, paint, 0.030, 4, "Door"))
        slats, half = [], size("locker louvre")[0] / 2
        for k in range(6):
            slats += _louvre(mid - half, mid + half, z0 + 0.62 + k * 0.42, paint, 0.24, 0.13)
        out += at(slats, 0, sag)
        out.append(kit.cylinder(0.075, z0 + 1.2, z0 + 2.2, paint, (x1 + 0.02, -0.012), 16, bevel=0.012, name="Hinge"))
        for c in (0.33, 0.66):
            out.append(kit.cylinder(0.077, z0 + 1.2 + c, z0 + 1.212 + c, deep, (x1 + 0.02, -0.012), 16, bevel=0, name="Knuckle"))
        # Shoes have been at the lower edge, and so has the mop.
        out += smear(1.5, 0.32, smudge("#20242a", 5), x0 + rng.uniform(0.9, 1.8), sag, z0 + 0.28, rng.uniform(-9, 9)) + smear(2.2, 0.42, smudge("#b9b3a4", 6, much=0.5), x1 - 1.5, sag, z0 + 0.22, rng.uniform(-4, 4))
    return out


def recess(wide):
    """The lockers stand in a gap of the wall. This fills it from X 0 on: one and a part of the next, and then the wall comes back."""
    pier = 0.95
    out = solidly(lockers(2), right=wide - pier)
    return out + at(near_wall(pier, 5.2), wide - pier, -0.18, 0)


# ---- the caretaker's things ---------------------------------------------------------------------------------------------

@cached
def _yellow():
    """Thick yellow plastic that was pushed around for years: grey scuffs, and dirty water that ran down and dried."""
    m = plastic("#e2a90f", 0.36)
    z = _xyz(m, m.coords())[2]
    base = m.ramp(m.noise((1, 1, 1), 0.7, 4), [(0.35, "#d69c0b"), (0.65, "#e8b119")])
    low = span(m, z, 5.0, 1.4, 0.25, 1.0)
    paint = _mix(m, _math(m, "MULTIPLY", span(m, m.noise((3.2, 3.2, 0.22), 2.0, 6, 0.7), 0.54, 0.70, 0.0, 0.55), low), base, "#80693a")
    paint = _mix(m, _math(m, "MULTIPLY", span(m, m.noise((1, 1, 5), 2.2, 7, 0.75), 0.60, 0.68, 0.0, 0.6), low), paint, "#6f6248")
    return m.paint(paint)


def caster(turn):
    """A wheel of 6 cm in its steel fork. The top of its plate is 7 cm above the floor."""
    grey, hub, steel_ = Mat("Tyre", "#4b4a49", "Satin", 0.6).mottle(0.12, 5), plastic("#8d8f90", 0.4), steel("#9c968b", 0.35)
    r, z = cm(3), cm(7)
    out = at([lathe([(0, -0.20), (r * 0.55, -0.20), (r * 0.60, -0.15), (r * 0.62, -0.20), (r * 0.90, -0.20), (r, -0.12), (r, 0.12), (r * 0.90, 0.20), (r * 0.62, 0.20), (r * 0.60, 0.15), (r * 0.55, 0.20), (0, 0.20)], grey, sides=48, name="Wheel")], 0, 0, r, tilt=90)
    for k in (-1, 1):
        out.append(soft_box(-0.17, 0.17, k * 0.27 - 0.025, k * 0.27 + 0.025, r - 0.14, z - 0.10, steel_, 0.02, 2, "Fork"))
        out += at([lathe([(0, 0.22), (r * 0.52, 0.22), (r * 0.54, 0.205)], hub, sides=32, name="Hub"), lathe([(0, 0.40), (0.07, 0.40), (0.085, 0.38), (0.085, 0.30)], steel_, sides=6, name="Nut")], 0, 0, r, tilt=90 * k)
    out.append(soft_box(-0.24, 0.24, -0.31, 0.31, z - 0.15, z - 0.09, steel_, 0.02, 2, "Bridge"))
    out.append(lathe([(0, z), (0.34, z), (0.36, z - 0.02), (0.36, z - 0.07), (0.30, z - 0.10), (0, z - 0.10)], steel_, sides=32, name="Swivel"))
    return at(out, turn=turn)


def mop_bucket():
    """The caretaker's yellow bucket with its narrow side to the player: 38 wide, 55 deep and 45 cm high. The middle of its front edge is the origin."""
    long, w, h = size("mop bucket")
    yellow, black, low, lean = _yellow(), ink("#26211d", 0.5), cm(7), 0.62
    inset = lambda z: lean * (1 - (z - low) / (h - low))
    out = at([art.loft(w, long, 1.25, [(lean + 0.35, low + 0.04), (lean + 0.12, low), (lean + 0.03, low + 0.05), (lean, low + 0.16)] + [(inset(z), z) for z in (low + 0.34,)] + [(inset(low + 0.34) - 0.05, low + 0.38), (inset(low + 0.5) - 0.05, low + 0.48), (inset(low + 0.5), low + 0.52)]
                          + [(inset(z), z) for z in np.linspace(low + 1, h - 0.7, 8)] + [(0.02, h - 0.62), (-0.10, h - 0.60), (-0.14, h - 0.55), (-0.14, h - 0.06), (-0.10, h), (0.06, h), (0.10, h - 0.1), (0.45, h - 3.5)], yellow, n=12, cap=True, name="Bucket")], 0, long / 2, 0)
    for x in (-w / 2 + 1.35, w / 2 - 1.35):
        for y, turn in ((1.45, 20 * x), (long - 1.45, -25 * x)):
            out += at(caster(turn), x, y, 0)
    # Half a metre of warning: one sees the words, and the legs of somebody who did not read them.
    tip = math.degrees(math.atan2(lean, h - low))
    print_ = slipping(black, 1.75, 0.10, 1.02) + [_limb((a, 0.98 - 0.12 * k), (b, 0.98 - 0.12 * k), 0.030, 0.030, black, 3) for k, (a, b) in enumerate(((-0.95, 0.95), (-0.60, 0.60)))]
    for a, b in (((-2.1, 0.62), (2.1, 0.62)), ((2.1, 0.62), (0.0, 4.25)), ((0.0, 4.25), (-2.1, 0.62))):
        print_.append(_limb(a, b, 0.075, 0.075, black, 3))
    print_ += [text("CAUTION", 0.80, black, (0, 0, 0.14), "front", "DIN Condensed Bold.ttf", 0.001)]
    z = low + 0.85
    out += at(print_, 0, inset(z) - 0.012, z, tilt=tip)
    return out


@cached
def _cotton():
    """Mop yarn: greyish cotton, twisted, darker where it lies on the floor."""
    m = Mat("Cotton", "#d6cdb9", "Matte", 0.95)
    z = _xyz(m, m.coords())[2]
    base = m.ramp(m.noise((1, 1, 1), 3.5, 5), [(0.30, "#b9ae97"), (0.52, "#d8cfbc"), (0.75, "#e8e1d1")])
    m.paint(_mix(m, _math(m, "MULTIPLY", span(m, m.noise((1, 1, 1), 1.1, 4), 0.35, 0.65), span(m, z, 0.5, 0.0, 0.1, 0.65)), base, "#8b8171"))
    for s in (1, -1):  # Two threads wound around each other.
        w = m.node("ShaderNodeTexWave", bands_direction="DIAGONAL")
        w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = 4.2, 0.6
        m.link(m.coords((1, s, 1)), w.inputs["Vector"])
        m.bump(w.outputs["Fac"], 0.30, 0.02)
    return m


def mop():
    """A string mop that stands on its head: cords of 6 mm, and a handle that goes up and out of the picture. Made for its place between the bucket and the cap."""
    rng, strings = random.Random(6), []
    reach = lambda a: np.interp(a % TAU, [0, 0.8, 1.6, 2.4, math.pi, 3.9, 4.7, 5.5, TAU], [1.35, 1.4, 1.4, 2.6, 4.2, 2.6, 1.40, 1.35, 1.35])  # Pushed against the bucket, most of them lie to the left.
    for i in range(190):
        a = rng.uniform(0, TAU) if i % 3 else rng.gauss(math.pi + 0.35, 0.45)
        start, far = Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.16, 0.16), 1.15)), reach(a) * rng.uniform(0.62, 1.0)
        way, side, lie = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)), 0.06 + 0.52 * rng.random() ** 1.7
        curl, wave = rng.uniform(-0.45, 0.45), rng.uniform(0, 6)
        path = [start]
        for t in np.linspace(0.12, 1, 11):
            z = lie * (1 - 0.75 * t) + 0.055 + (1.15 - lie) * max(0, 1 - t / 0.42) ** 1.5
            path.append(start * (1 - t) ** 2 + way * (far * t ** 0.85) + side * (curl * t * t + 0.07 * math.sin(wave + t * 7)) + Vector((0, 0, z - 1.15 * (1 - t) ** 2)))
        strings.append([tuple(p) for p in curve([tuple(p) for p in path], 2)])
    grip, wood = plastic("#2f6aa5", 0.35), rooms.oak("Stick", "#c99a62", "#a3733f", "Z", 0.5)
    out = [tubes(strings, 0.052, _cotton(), 5, name="Strings")]
    out += [soft_box(-1.05, 1.05, -0.24, 0.24, 1.02, 1.42, grip, 0.08, 4, "Clamp"), soft_box(-0.95, 0.95, -0.27, 0.27, 1.14, 1.20, steel("#a8a299", 0.3), 0.02, 2, "Bar")]
    r = size("broom handle")[0] / 2
    lean = [lathe([(0.20, 1.30), (0.34, 1.42), (0.34, 2.55), (0.31, 2.62), (r, 2.62)], grip, sides=32, name="Socket"), lathe([(r, 1.5), (r, 14.0), (0, 14.0)], wood, sides=32, name="Stick")]
    lean += at([lathe([(0, 0.44), (0.07, 0.43), (0.09, 0.38), (0.09, 0.3)], steel("#b9b3a8", 0.3), sides=6, name="Bolt")], 0, 0, 2.1, tilt=90)
    return out + at(at(lean, 0, 0, -1.3), 0, 0, 1.3, tilt=-9, roll=-2)


def school_cap():
    """A child's blue cap, 27 cm long with its red peak, which points to -X. It lies as it fell."""
    blue, red, inside, seam = real.denim("#4c627b", 1.3), real.denim("#96594b", 1.3), real.denim("#3b5068", 1.3), Mat("CapThread", "#8fa3b6")
    a_, b_, high, out = 1.90, 1.68, 2.45, []

    def crown(q, t, off=0.0):
        """A place on the cloth: q around the head, t from the rim (0) to the button (1)."""
        t = t * math.pi / 2
        c = math.cos(t) ** 0.62
        c *= 1 + 0.010 * math.cos(6 * q) * math.sin(2 * t)
        p = Vector((math.cos(q) * (a_ + off) * c, math.sin(q) * (b_ + off) * c, 0.10 + (high + off) * math.sin(t)))
        dent = math.exp(-((p.x + 0.5) ** 2 + (p.y + 1.0) ** 2 + (p.z - 2.1) ** 2) / 0.55)  # Somebody stepped on it, and it has not quite come back.
        p += Vector((0.10, 0.22, -0.30)) * dent + Vector((0, 0, 0.05)) * noise.noise(p * 1.3) * t
        return p
    n, m = 84, 24
    out.append(rooms.loft([[tuple(crown(q, j / m * 0.995)) for q in np.linspace(0, TAU, n, endpoint=False)] for j in range(m + 1)], blue, False, True, name="Crown"))
    rim = [crown(q, 0) for q in np.linspace(0, TAU, n, endpoint=False)]
    out.append(rooms.loft([[(p.x * s, p.y * s, z) for p in rim] for s, z in ((0.97, 0.0), (1.006, 0.01), (1.008, 0.30), (0.995, 0.32))], inside, name="Band"))
    out += dashes([(p.x * 1.012, p.y * 1.012, 0.26) for p in rim + rim[:1]], 0.007, seam, 0.05, 0.03)
    for k in range(6):  # Six pieces of cloth, each seam sewn down on both sides.
        q = k * TAU / 6 + math.pi / 6
        out.append(pipe([crown(q, t, 0.004) for t in np.linspace(0.06, 0.985, 30)], 0.018, inside, 6, 0.6, "Seam"))
        for side in (-1, 1):
            out += dashes([crown(q + side * 0.05 / max(math.cos(t * math.pi / 2) ** 0.62, 0.2), t, 0.006) for t in np.linspace(0.07, 0.93, 34)], 0.006, seam, 0.05, 0.03)
        hole = crown(q + math.pi / 6, 0.60, 0.004)
        o = lathe([(0.0, -0.01), (0.035, -0.01), (0.040, 0.012), (0.065, 0.016), (0.085, 0.006), (0.09, -0.01)], inside, sides=20, name="Eyelet")
        o.matrix_world = (crown(q + math.pi / 6, 0.60, 0.1) - hole).to_track_quat("Z", "Y").to_matrix().to_4x4()
        o.matrix_world.translation = hole
        out.append(o)
    top = crown(0, 0.995)
    out += at([lathe([(0, 0.10), (0.08, 0.09), (0.12, 0.05), (0.13, 0.0), (0.13, -0.05)], red, sides=24, name="Button")], *top)
    # The peak, 7 cm long, bends down at its sides and is sewn through in rows.
    half = 1.12

    def peak(u, t, off=0.0):
        q = math.pi + u * half
        r0 = Vector((math.cos(q) * a_ * 0.985, math.sin(q) * b_ * 0.985, 0))
        long = 1.45 * max(0.0, math.cos(u * 1.35)) ** 0.55
        p = r0 + Vector((-1, math.sin(q) * 0.16, 0)) * (long * t)
        return Vector((p.x, p.y, 0.33 - 0.115 * p.y * p.y * (0.35 + 0.65 * t) + 0.10 * t + off))
    nu, nv = 40, 12
    v = [tuple(peak(i / nu * 2 - 1, j / nv)) for j in range(nv + 1) for i in range(nu + 1)]
    o = mesh("Peak", v, [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)], red)
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = 0.07, 0
    o.modifiers.new("Soft", "BEVEL").width = 0.02
    out.append(o)
    thread = Mat("PeakThread", "#c08a7c")
    for t in (0.16, 0.32, 0.48, 0.64, 0.80, 0.93):
        out += dashes([peak(u, t, 0.037) for u in np.linspace(-0.94, 0.94, 60)], 0.006, thread, 0.05, 0.03)
    return out


def _limb(a, b, r0, r1, mat, n=8):
    """A flat sausage between two points, for drawing signs."""
    a, b = np.array(a, float), np.array(b, float)
    long = np.linalg.norm(b - a)
    way = (b - a) / max(long, 1e-6)
    side = np.array((-way[1], way[0]))
    up, down = [], []
    for s in np.concatenate([-r0 * np.cos(np.linspace(0.02, math.pi / 2, 6)), np.linspace(0, long, n)[1:-1], long + r1 * np.sin(np.linspace(0, math.pi / 2 - 0.02, 6))]):
        t = min(max(s / max(long, 1e-6), 0), 1)
        h = math.sqrt(max(r0 ** 2 - s ** 2, 0)) if s < 0 else math.sqrt(max(r1 ** 2 - (s - long) ** 2, 0)) if s > long else r0 + (r1 - r0) * t
        p = a + way * s
        up.append(p + side * h); down.append(p - side * h)
    v = [(p[0], 0, p[1]) for p in up + down]
    k = len(up)
    return mesh("Limb", v, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], mat, smooth=False)


def slipping(mat, s=1.0, x=0.0, z=0.0):
    """Somebody whose feet fly out from under him, 1 high, flat."""
    p = lambda a, b: (x + a * s, z + b * s)
    line = lambda a, b, r0, r1: _limb(p(*a), p(*b), r0 * s, r1 * s, mat)
    return [line((0.235, 0.86), (0.245, 0.865), 0.105, 0.105), line((0.14, 0.64), (-0.03, 0.40), 0.085, 0.080),
            line((0.17, 0.66), (0.37, 0.53), 0.048, 0.044), line((0.37, 0.53), (0.47, 0.66), 0.044, 0.038), line((0.11, 0.66), (-0.12, 0.72), 0.048, 0.044), line((-0.12, 0.72), (-0.27, 0.86), 0.044, 0.036),
            line((-0.03, 0.40), (-0.27, 0.47), 0.066, 0.056), line((-0.27, 0.47), (-0.47, 0.33), 0.056, 0.046), line((-0.47, 0.33), (-0.55, 0.42), 0.046, 0.038),
            line((-0.02, 0.38), (0.06, 0.17), 0.066, 0.054), line((0.06, 0.17), (-0.18, 0.10), 0.054, 0.046), line((-0.18, 0.10), (-0.24, 0.18), 0.046, 0.036)]


# ---- what somebody lost -------------------------------------------------------------------------------------------------

def sneaker():
    """A child's red canvas sneaker, its toe to the left: 25 cm long, 9 wide and 11 high. Modelled at a bit more than a third of that, and then stretched."""
    red = kit.cloth("Canvas", "#a8241e", 190, amount=0.16)
    red.b.inputs["Roughness"].default_value = 0.85
    lining, white = kit.cloth("Lining", "#e2d3b6", 160, amount=0.06), Mat("Rubber", "#f0e9da", "Satin", 0.5).mottle(0.05, 4)
    lace, thread, line = kit.cloth("Lace", "#f6f2e8", 220, amount=0.04), Mat("Thread", "#f0dfc2"), Mat("Line", "#2e2a2c", "Satin", 0.5)
    # Dirt where the rubber meets the street.
    white.paint(_mix(white, span(white, white.noise((1, 1, 1), 4.5, 6, 0.7), 0.52, 0.72, 0.0, 0.55), white.color.links[0].from_socket, "#b5a27f"))
    tread, eye = Mat("Tread", "#b98a55", "Satin", 0.6).mottle(0.1, 8), Mat("Eyelet", "#d9d5cb", "Metal", 0.3)
    sole = 0.20
    grid = np.array([(-0.95, 0.0), (-0.945, 0.10), (-0.92, 0.195), (-0.86, 0.295), (-0.76, 0.385), (-0.62, 0.450), (-0.45, 0.475), (-0.25, 0.455), (0.0, 0.405), (0.25, 0.375), (0.48, 0.372), (0.65, 0.348), (0.77, 0.300), (0.86, 0.225), (0.915, 0.145), (0.941, 0.07), (0.948, 0.0)])
    plan, last = curve(grid, 6), curve([(-0.95, 0.10), (-0.92, 0.145), (-0.86, 0.195), (-0.75, 0.245), (-0.60, 0.285), (-0.45, 0.335), (-0.30, 0.41), (-0.10, 0.535), (0.10, 0.635), (0.30, 0.645), (0.6, 0.66), (0.80, 0.68), (0.95, 0.63)], 6)
    wide = lambda x: float(np.interp(x, plan[:, 0], plan[:, 1]))
    high = lambda x: float(np.interp(x, last[:, 0], last[:, 1]))
    spring = lambda x: 0.05 * max(0, (-x - 0.45) / 0.5) ** 2  # The toe is a little off the floor.

    def skin(x, s, off=0.0):
        """A place on the last: x along the foot, s from -1 (the near sole) over the top (0) to 1."""
        x_ = max(min(x, 0.948), -0.949)
        w, h = wide(x_) * 0.95 - 0.012 if abs(x) < 0.947 else -0.018, high(x_)  # Both sides meet at the heel and at the tip.
        a = (1 - abs(s)) * math.pi / 2
        y, z = math.cos(a) ** 0.72 * (w + off), math.sin(a) ** 0.80 * (h + off)
        y *= 1 - 0.20 * (z / max(h, 0.1)) ** 2 * (0.4 + 0.6 * min(1, max(0, (x + 0.4) / 0.6)))  # Higher up it leans in, as around an ankle.
        t = z / max(h, 0.1)
        back = max(0, (x - 0.55) / 0.4) ** 1.5 * (0.085 * t * t - 0.055 * math.sin(t * math.pi) * 0.5)  # The heel is hollowed above and full below.
        return Vector((x - back + off * (max(0, (x - 0.7) / 0.24) - max(0, (-x - 0.8) / 0.13)), math.copysign(y, s) if s else 0.0, sole - 0.02 + z + spring(x)))

    def panel(name, xs, ss, mat, off, thick=0.022, back=None):
        """Cloth over the last. xs(u, v) and ss(u, v) say where."""
        nu, nv = len(xs), len(xs[0])
        v = [skin(xs[i][j], ss[i][j], off) for i in range(nu) for j in range(nv)]
        o = mesh(name, v, [(i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j) for i in range(nu - 1) for j in range(nv - 1)], mat)
        t = o.modifiers.new("Thick", "SOLIDIFY")
        t.thickness, t.offset = thick, 0
        if back:
            o.data.materials.append(back.m)
            t.material_offset = 1
        return o
    out = []
    # Sole: a slab with a line around it, and a higher bumper in front.
    edge = np.vstack([[(x, -w) for x, w in grid], [(x, w) for x, w in grid[-2:0:-1]]])
    edge = art.smooth(edge, 3, True)
    ring = lambda k, z, up=1.0: [(x * (1 + k / 0.95), y * (1 + k / 0.45), z + spring(x) * up) for x, y in edge]
    out.append(rooms.loft([ring(-0.05, 0.0), ring(-0.02, 0.0), ring(-0.002, 0.018), ring(0, 0.035)], tread, True, name="Tread"))
    out.append(rooms.loft([ring(0, 0.035), ring(0.004, 0.06), ring(0.002, 0.17), ring(-0.004, 0.195), ring(-0.018, 0.205), ring(-0.09, 0.205)], white, name="Sole"))
    for z, t in ((0.150, 0.0085), (0.064, 0.006)):
        out.append(around(ring(0.006, z), t, line if z > 0.1 else tread, 8, 4, "Stripe"))
    front = [i for i, p in enumerate(edge) if p[0] < -0.46]
    front = sorted(front, key=lambda i: math.atan2(edge[i][1], -0.46 - edge[i][0]))
    band = []
    for k, z in ((0.006, 0.05), (0.020, 0.06), (0.022, 0.235), (0.010, 0.280), (-0.03, 0.300), (-0.07, 0.300)):
        r = ring(k, z)
        band.append([(r[i][0], r[i][1], 0.05 + (r[i][2] - 0.05) * (0.55 + 0.45 * min(1, max(0, (-0.46 - r[i][0]) / 0.14)))) for i in front])
    out.append(rooms.loft(band, white, closed=False, name="Bumper"))
    for n in range(1, len(front) - 1):  # Its ribs.
        a, b = Vector(band[1][n]), Vector(band[2][n])
        out.append(pipe([a.lerp(b, 0.15) + Vector((0, 0, 0)), a.lerp(b, 0.85)], 0.010, white, 5, name="Rib"))
    # The vamp and, under the laces, the tongue.
    u = lambda a, b, n: np.linspace(a, b, n)
    out.append(panel("Vamp", [[x] * 21 for x in u(-0.93, 0.02, 20)], [list(u(-1, 1, 21)) for _ in range(20)], red, 0.0, 0.016, lining))
    tongue = []
    for x, z_, half in ((-0.30, None, 0.16), (-0.15, None, 0.17), (0.0, None, 0.18), (0.07, 0.655, 0.185), (0.13, 0.745, 0.195), (0.185, 0.815, 0.200), (0.215, 0.850, 0.195), (0.232, 0.868, 0.165)):
        row = []
        for s in u(-1, 1, 11):
            base = (sole - 0.02 + high(x) + 0.022) if z_ is None else z_ + 0.04
            row.append((x + 0.05 * s * s, s * half, base - 0.05 * s * s))
        tongue.append(row)
    o = rooms.loft(tongue, red, closed=False, name="Tongue")
    o.data.materials.append(lining.m)
    t = o.modifiers.new("Thick", "SOLIDIFY")
    t.thickness, t.offset, t.material_offset = 0.035, -1, 1
    out.append(o)
    # Quarters: both sides and the heel in one piece. Each side ends at the eyelets in front and at the collar above.
    top = lambda x: float(np.interp(x, [0.0, 0.10, 0.28, 0.50, 0.70, 0.84, 0.94], [0.17, 0.25, 0.38, 0.40, 0.33, 0.20, 0.10]))
    gap = lambda x: float(np.interp(x, [-0.50, -0.42, -0.30, 0.02, 0.10], [0.62, 0.38, 0.34, 0.27, 0.25]))
    along = np.concatenate([u(-0.47, 0.06, 13), u(0.12, 0.72, 10), 0.72 + 0.2275 * np.sin(u(0.12, math.pi / 2, 9))])
    for k in (-1, 1):
        ends = [gap(x) if x < 0.08 else top(x) for x in along]
        out.append(panel("Quarter", [[x - 0.06 * (1 - q) * max(0, 1 - (x + 0.47) / 0.2) for q in u(0, 1, 9)] for x in along], [[k * (1 - (1 - e) * q) for q in u(0, 1, 9)] for e in ends], red, 0.022, 0.026, lining))
        # Two rows of stitches along the edges.
        for d in (0.035, 0.070):
            line_ = [skin(x, k * min(0.97, e + d * 1.5), 0.037) for x, e in zip(along, ends)]
            out += dashes(line_, 0.0026, thread, 0.018, 0.011)
        down = [skin(-0.47 + d_ - 0.055 * q, k * (1 - (1 - gap(-0.47)) * (1 - q)), 0.037) for d_ in (0.0,) for q in u(0, 0.94, 10)]
        out += dashes([p + Vector((0.030, 0, 0)) for p in down], 0.0026, thread, 0.018, 0.011)
        out.append(tubes([[skin(x, k * e, 0.022) + Vector((0, 0, 0.004)) for x, e in zip(along, ends) if x > 0.07]], 0.017, red, 7, name="Collar"))
    # The white cap over the toes (its blunt tip is hidden behind the bumper), and a strip up the heel.
    cap = [[-0.925 + q * (0.925 - 0.60 - 0.13 * abs(s) ** 2.0) for s in u(-1, 1, 23)] for q in u(0, 1, 12) ** 2.2]
    out.append(panel("ToeCap", cap, [list(u(-1, 1, 23))] * 12, white, 0.012, 0.022))
    nose = [tuple(skin(cap[0][0], s, 0.018)) for s in u(-1, 1, 23)]
    out.append(mesh("Nose", nose, [tuple(range(23))], white))
    seam = [skin(cap[-1][j] + 0.004, s, 0.020) for j, s in enumerate(u(-1, 1, 23))]
    out.append(tubes([seam], 0.0075, line, 5, name="CapLine"))
    strip = [[tuple(skin(0.935, t, 0.030) + Vector((0.014 - 0.018 * s * s, s * 0.085, 0))) for s in (-1, -0.5, 0, 0.5, 1)] for t in (1, 0.85, 0.7, 0.5, 0.35, 0.16)]
    o = rooms.loft(strip, white, closed=False, name="HeelStrip")
    o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.03
    out.append(o)
    # Where the foot goes: a pale insole deep inside.
    out.append(rooms.loft([[(x * 0.86 + 0.02, y * 0.80, 0.27) for x, y in edge if x > -0.9]], lining, False, True, name="Insole"))
    # Eyelets, laces across them, and a bow.
    holes = {k: [skin(x, k * (gap(x) + 0.085), 0.036) for x in u(-0.37, 0.03, 5)] for k in (-1, 1)}
    for k, ps in holes.items():
        for p in ps:
            way = Vector((-0.35, k * 0.75, 0.75)).normalized()
            o = lathe([(0.012, 0.0), (0.014, 0.008), (0.024, 0.010), (0.030, 0.004), (0.031, -0.004)], eye, sides=12, name="Eyelet")
            o.matrix_world = way.to_track_quat("Z", "Y").to_matrix().to_4x4()
            o.matrix_world.translation = p
            out.append(o)
    over = lambda a, b, rise: [a.lerp(b, t) + Vector((0, 0, rise * math.sin(t * math.pi) ** 0.7)) for t in u(0, 1, 8)]
    out.append(pipe(over(holes[-1][0], holes[1][0], 0.040), 0.026, lace, 6, 0.42, "Lace"))
    for i in range(4):
        out.append(pipe(over(holes[-1][i], holes[1][i + 1], 0.045), 0.026, lace, 6, 0.42, "Lace"))
        out.append(pipe(over(holes[1][i], holes[-1][i + 1], 0.068), 0.026, lace, 6, 0.42, "Lace"))
    knot = (holes[-1][4] + holes[1][4]) / 2 + Vector((-0.005, 0, 0.085))
    out.append(rooms.ball(tuple(knot), (0.045, 0.055, 0.038), lace, 12))
    for k in (-1, 1):
        loop = [knot, knot + Vector((-0.06, k * 0.13, 0.050)), knot + Vector((-0.10, k * 0.27, 0.0)), knot + Vector((-0.03, k * 0.30, -0.05)), knot + Vector((0.02, k * 0.17, -0.005)), knot]
        out.append(pipe(curve(loop, 4), 0.028, lace, 6, 0.42, "Bow"))
        end = [knot, knot + Vector((-0.08, k * 0.10, 0.0)), knot + Vector((-0.17, k * 0.235, -0.11)), knot + Vector((-0.19, k * 0.33, -0.25)), knot + Vector((-0.18, k * 0.375, -0.36 if k < 0 else -0.28))]
        out.append(pipe(curve(end, 4), 0.026, lace, 6, 0.45, "End"))
    long, wide_, tall = size("sneaker")
    return solidly(out, (long / 1.9, wide_ / 0.96, tall / 0.93))


def around(ring, thick, mat, pieces=8, sides=5, name="Piping"):
    """A cord along a closed line, in short pieces: a whole ring would take a large empty place in the baked picture."""
    p = [tuple(q) for q in ring] + [tuple(ring[0])]
    n = len(p) - 1
    cuts = [round(i * n / pieces) for i in range(pieces + 1)]
    return tubes([p[a:b + 1] for a, b in zip(cuts, cuts[1:])], thick, mat, sides, name=name)


def dashes(path, thick, mat, dash=0.05, gap=0.03):
    """Sewing thread in one mesh, which is lighter than rooms.stitches."""
    p = np.array([tuple(q) for q in path], float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    on = lambda s: tuple(np.interp(s, d, p[:, i]) for i in range(3))
    marks = [[on(s), on(s + dash)] for s in np.arange(0, d[-1] - dash, dash + gap)]
    return [tubes(marks, thick, mat, 4, name="Stitches")] if marks else []


# ---- the paper cup ------------------------------------------------------------------------------------------------------

@cached
def _cup_paper():
    """White waxed paper with two printed waves, which belong to a cup that stands on its rim."""
    m = Mat("CupPaper", "#f1eee6", "Satin", 0.38)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, z = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    turn = k("ARCTAN2", y, x)
    paint = m.ramp(m.noise((1, 1, 1), 3, 4), [(0.35, "#e9e5da"), (0.65, "#f4f1ea")])
    for many, phase, high, swing, wide, color in ((3, 0.0, 0.62, 0.085, 0.085, "#2f78bd"), (3, 1.3, 0.50, 0.070, 0.045, "#7db7dc"), (4, 0.4, 0.80, 0.05, 0.018, "#2f78bd")):
        line = k("ADD", high, k("MULTIPLY", k("SINE", k("ADD", k("MULTIPLY", turn, many), phase)), swing))
        # A brush stroke: it swells and thins out along the way.
        reach = k("MULTIPLY", wide, k("ADD", 0.75, k("MULTIPLY", k("SINE", k("ADD", k("MULTIPLY", turn, many), phase + 1.2)), 0.45)))
        paint = _mix(m, span(m, k("SUBTRACT", k("ABSOLUTE", k("SUBTRACT", z, line)), reach), 0.006, -0.006), paint, color)
    m.paint(paint)
    return m.bump(m.noise((1, 1, 1), 26, 3), 0.05, 0.004)


def paper_cup(seed=1):
    """A small paper cup from the water cooler, standing on its rolled rim: 6.6 cm wide, 6.7 high. Its bottom is a good place to stand on."""
    w, _, h = size("paper cup")
    r0, r1, h, rng = w / 2 - 0.02, 0.475, h + 0.005, random.Random(seed)
    n, paper = 120, _cup_paper()
    turn = rng.uniform(0, TAU)

    def side(a, z, off=0.0):
        t = z / h
        r = r0 - 0.030 + (r1 - r0 + 0.030) * t + off
        # It was squeezed once: a soft dent with a crease on either side.
        d = (a - turn - 4.4 + math.pi) % TAU - math.pi
        r -= 0.050 * math.exp(-(d / 0.34) ** 2 - ((z - 0.55) / 0.34) ** 2) - 0.014 * math.exp(-((abs(d) - 0.5) / 0.10) ** 2 - ((z - 0.55) / 0.30) ** 2)
        return (math.cos(a) * r, math.sin(a) * r, z)
    ring = lambda z, off=0.0: [side(a, z, off) for a in np.linspace(0, TAU, n, endpoint=False)]
    out = [rooms.loft([ring(z) for z in np.linspace(0.05, h - 0.012, 30)] + [ring(h, -0.008), ring(h, -0.026), ring(h - 0.010, -0.034), ring(h - 0.055, -0.036), [(x * 0.97, y * 0.97, h - 0.058) for x, y, _ in ring(h, -0.036)]], paper, False, True, name="Cup")]
    out.append(lathe([(r0 - 0.014 + 0.032 * math.cos(a), 0.032 + 0.032 * math.sin(a)) for a in np.linspace(-math.pi, math.pi, 17)], Mat("CupRim", "#f3f0e8", "Satin", 0.35), sides=96, name="RolledRim"))
    seam = turn + 5.3  # Where the sheet is glued together.
    out.append(mesh("Overlap", [side(seam + b, z, 0.006 - 0.004 * k) for z in np.linspace(0.09, h - 0.02, 16) for k, b in ((1, 0), (0, 0.006), (0, 0.10))], [(3 * j + i, 3 * j + i + 1, 3 * j + i + 4, 3 * j + i + 3) for j in range(15) for i in range(2)], paper))
    # Wet from the puddle next to it.
    for _ in range(16):
        a, z = rng.uniform(math.pi, TAU), rng.uniform(0.15, h - 0.2)
        p, way = Vector(side(a, z)), Vector((math.cos(a), math.sin(a), 0.15))
        o = drop(0, 0, 0, rng.choice((0.014, 0.020, 0.030)), 0.55)[0]
        o.matrix_world = Matrix.Translation(p) @ way.to_track_quat("Z", "Y").to_matrix().to_4x4()
        out.append(o)
    for _ in range(5):
        a, q = rng.uniform(0, TAU), rng.uniform(0.05, 0.36)
        out += drop(math.cos(a) * q, math.sin(a) * q, h - 0.058, rng.choice((0.015, 0.022, 0.032)), 0.3)
    return at(out, turn=math.degrees(-turn))


# ---- milk --------------------------------------------------------------------------------------------------------------

@cached
def _milk_card():
    """Printed board: outside what drawings_hall_fountain.py drew, inside plain white."""
    m = Mat("MilkCard", "#f4f2ea", "Satin", 0.34)
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / "fountain_milk.jpg"), check_existing=True)
    m.link(m.node("ShaderNodeUVMap", uv_map="Print").outputs[0], t.inputs[0])
    m.paint(_mix(m, m.node("ShaderNodeNewGeometry").outputs["Backfacing"], t.outputs[0], "#efece2"))
    return m.bump(m.noise((1, 1, 1), 34, 3), 0.05, 0.004)


CARTON = cm(7), cm(6.2), cm(2.15), cm(1.15)  # How wide it is, and how much of its length is body, roof and seam.
PRINT = 11.4  # How high the drawing is, in centimetres: 6.2 of body, 4.1 along the slope of the roof, and the seam.


def _panel(place, side, v0, v1, nu, nv, bend, out_):
    """A piece of the carton. place(s, t): where it is, s across the printed side from left to right and t from its bottom to its top. out_: a way that leads outwards."""
    points, prints = [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            s, t = i / nu, j / nv
            points.append(bend(Vector(place(s, t))))
            prints.append(((side + s) / 4, (v0 + (v1 - v0) * t) / PRINT))
    d = bpy.data.meshes.new("Carton")
    faces = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    d.from_pydata(points, [], faces)
    if sum((p.normal.dot(Vector(out_)) for p in d.polygons)) < 0:
        d.flip_normals()
    layer = d.uv_layers.new(name="Print")
    for l in d.loops:
        layer.data[l.index].uv = prints[l.vertex_index]
    d.polygons.foreach_set("use_smooth", np.ones(len(d.polygons), bool))
    d.materials.append(_milk_card().m)
    o = bpy.data.objects.new("Carton", d)
    bpy.context.collection.objects.link(o)
    return o


def _carton_body(bend, rag=lambda s, side: 0.0):
    """Four sides and the bottom, lying along X with the bottom at X = 0 and its middle on Y = Z = 0. Left of each print is where a reader who lies on his right ear has it."""
    w, long, _, _ = CARTON
    h, puff = w / 2, lambda s, t: 0.022 * math.sin(math.pi * s) * math.sin(math.pi * min(t, 1))
    sides = [lambda s, t: (0, h - w * s, h + puff(s, t)), lambda s, t: (0, -h - puff(s, t), h - w * s), lambda s, t: (0, -h + w * s, -h), lambda s, t: (0, h + puff(s, t), -h + w * s)]
    ways = [(0, 0, 1), (0, -1, 0), (0, 0, -1), (0, 1, 0)]
    out = [_panel(lambda s, t, f=f, k=k: (t * (long + rag(s, k)), *f(s, t)[1:]), k, 0, 6.2, 18, 18, bend, ways[k]) for k, f in enumerate(sides)]
    return out + [_panel(lambda s, t: (0.0, -h + w * s, -h + w * t), 0, 0.02, 0.3, 8, 8, bend, (-1, 0, 0))]


def milk_carton():
    """Half a pint of milk from the cafeteria on its side: 9.5 long, 7 deep and 7 cm high, its seam to the right and the cow to the player."""
    w, long, roof, seam = CARTON
    h, k = w / 2, 0.46

    def bend(p):
        """Board gives a little wherever it was held, and one corner has met the floor."""
        q = p + Vector((noise.noise(p * 1.6 + Vector((4, 0, 0))), noise.noise(p * 1.6 + Vector((0, 9, 0))), noise.noise(p * 1.6))) * 0.022
        near = math.exp(-(p - Vector((0, -h, h))).length_squared / 0.045)
        q += Vector((0.09, 0.07, -0.08)) * near
        return Vector((q.x, q.y, min(max(q.z, -h), h)))
    lerp = lambda a, b, t: tuple(p + (q - p) * t for p, q in zip(a, b))
    out = _carton_body(bend)
    for m, side in ((-1, 1), (1, 3)):  # The two halves of the roof, and the seam where they meet.
        y, z0, z1 = m * h, -m * h, m * h
        out.append(_panel(lambda s, t, y=y, z0=z0, z1=z1: lerp(lerp((long, y, z0), (long, y, z1), s), lerp((long + roof, y * 0.04, z0), (long + roof, y * 0.04, z1), s), t), side, 6.2, 10.3, 14, 10, bend, (0.5, m, 0)))
        out.append(_panel(lambda s, t, y=y, z0=z0, z1=z1: (long + roof + seam * t, y * (0.04 - 0.02 * t), z0 + (z1 - z0) * s), side, 10.3, 11.4, 14, 3, bend, (0, m, 0)))
    for m, side in ((1, 0), (-1, 2)):  # Above and below the other two sides are folded inwards between them.
        inner = (long + roof * 0.96, 0, m * (h - k))
        a, b = (long, h, m * h), (long, -h, m * h)
        out.append(_panel(lambda s, t, a=a, b=b, c=inner: lerp(lerp(a, b, s), c, t), side, 6.2, 9.0, 12, 10, bend, (1, 0, m)))
        for y in (h, -h):
            corner, ridge = (long, y, m * h), (long + roof, y * 0.03, m * h)
            out.append(_panel(lambda s, t, a=corner, b=ridge, c=inner: lerp(a, lerp(b, c, s), t), side, 8.0, 10.2, 8, 8, bend, (1, -y, m * 0.3)))
    return at(out, -(long + roof + seam) / 2, 0, h)


def _milk():
    m = Mat("Milk", "#f6f3ea", "Gloss", 0.10)
    m.b.inputs["Subsurface Weight"].default_value, m.b.inputs["Subsurface Radius"].default_value = 0.25, (0.06, 0.05, 0.04)
    return m


def broken_milk():
    """The carton after a blow: burst open and stepped flat, in a splash of its milk. 13 x 9 cm."""
    rng, milk, out = random.Random(11), _milk(), []
    w, long, roof, seam = CARTON
    h = w / 2
    ring = []
    for a in np.linspace(0, TAU, 220, endpoint=False):  # Fingers of milk, longer where it burst out.
        n = lambda f, k: noise.noise(Vector((math.cos(a) * f, math.sin(a) * f, k)))
        reach = 0.80 + 0.14 * n(1.4, 1) + 0.42 * max(0, n(3.4, 5)) + 0.07 * math.cos(a + 0.6)
        ring.append((math.cos(a) * reach * 1.26 + 0.04, math.sin(a) * reach * 0.90))
    out.append(art._drop(ring, 0.045, milk, 0.07, 0.30)[0])
    for _ in range(26):
        a, r = rng.uniform(0, TAU), rng.choice((0.018, 0.03, 0.045, 0.07))
        far = rng.uniform(0.95, 1.12)
        x, y = math.cos(a) * 1.22 * far + 0.02, math.sin(a) * 0.83 * far
        out.append(art._drop(np.array([(x + math.cos(t) * r * 1.3, y + math.sin(t) * r) for t in np.linspace(0, TAU, 24, endpoint=False)]), 0.028, milk, min(0.05, r), 0.0)[0])

    def flat(p):
        """Stepped on: what was 7 cm high is a third of that, crumpled together and full of creases."""
        t = (p.z + h) / w
        crease = 0.05 * abs(noise.noise(Vector((p.x * 2.6, p.y * 2.6, 3)))) + 0.03 * noise.noise(Vector((p.x * 6, p.y * 6, p.z)))
        gape = 0.16 * max(0, (p.x - long * 0.5) / long) ** 1.3
        z = 0.03 + t * (0.28 + gape + 0.10 * noise.noise(Vector((p.x * 1.3, p.y * 1.1, 8)))) + crease * (0.4 + t)
        fold = math.sin(t * math.pi)
        return Vector((p.x * 0.84 + 0.06 * noise.noise(p * 2), p.y * (0.72 + 0.12 * fold) + 0.06 * noise.noise(Vector((p.x * 3, p.z * 3, 1))), max(0.03, z)))
    rag = lambda s, side: 0.13 * noise.noise(Vector((s * 4, side * 3.1, 0))) + 0.05 * noise.noise(Vector((s * 17, side * 3.1, 2))) + 0.03 * noise.noise(Vector((s * 45, side, 4)))
    body = _carton_body(flat, rag)
    # Half of the roof hangs on by a corner, the other half lies in the milk.
    torn = lambda side: _panel(lambda s, t: (t * (roof * 1.5 + rag(s, side + 7)), h - w * s, 0.10 * math.sin(t * 2.2) + 0.05 * math.sin(s * 5)), side, 6.2, 11.0, 14, 12, lambda p: Vector((p.x * 0.8, p.y * 0.72, max(0.03, p.z + 0.06 + 0.05 * noise.noise(p * 4)))), (0, 0, 1))
    body += at([torn(1)], long * 0.80, -0.02, 0.03, turn=-24)
    for o in body:
        s = o.modifiers.new("Thick", "SOLIDIFY")
        s.thickness, s.offset = 0.012, -1
    return out + at(body, -0.86, 0.16, 0.0, turn=8)


# ---- what rolls through the hallway, lit by the game ---------------------------------------------------------------------

def tennis_ball():
    """An old tennis ball, 6.7 cm across, its middle at the origin."""
    r, out = size("tennis ball")[0] / 2, []
    felt = Mat("Felt", "#cfd63f", "Matte", 0.95)
    worn = felt.ramp(felt.noise((1, 1, 1), 1.6, 5, 0.65), [(0.30, "#a9ad45"), (0.48, "#c9d03c"), (0.68, "#d9e04c")])
    felt.paint(_mix(felt, span(felt, felt.noise((1, 1, 1), 2.3, 6, 0.75), 0.60, 0.72, 0.0, 0.55), worn, "#8b8552"))
    felt.bump(felt.noise((1, 1, 1), 5, 4), 0.25, 0.02)
    felt.bump(felt.noise((1, 1, 1), 38, 5, 0.8), 0.9, 0.02)  # Its hair.
    a, b = 0.75 * r, 0.25 * r
    line = [Vector((a * math.cos(t) + b * math.cos(3 * t), a * math.sin(t) - b * math.sin(3 * t), 2 * math.sqrt(a * b) * math.sin(2 * t))) for t in np.linspace(0, TAU, 150, endpoint=False)]
    near = np.array(line)
    ball = rooms.ball((0, 0, 0), (r, r, r), felt, 84)
    for v in ball.data.vertices:
        d = float(np.sqrt(((near - np.array(v.co)) ** 2).sum(1)).min())
        v.co *= 1 - 0.022 * max(0, 1 - (d / 0.09) ** 2) + 0.005 * noise.noise(v.co * 9)
    rows = []
    for i, p in enumerate(line):
        way, up = (line[(i + 1) % len(line)] - line[i - 1]).normalized(), p.normalized()
        side = up.cross(way)
        rows.append([tuple(up * (r + z) + side * x) for x, z in ((-0.05, -0.022), (-0.038, -0.006), (0, -0.001), (0.038, -0.006), (0.05, -0.022))])
    white = Mat("TennisSeam", "#e6e2d0", "Matte", 0.8).mottle(0.10, 7)
    out += [ball, rooms.loft(rows + rows[:1], white, closed=False, name="Seam")]
    for words, high, z in (("ACE", 0.26, 0.10), ("3", 0.20, -0.16)):
        o = text(words, high, ink("#5f6436", 0.8), (0, 0, z), "front", "Arial Black.ttf", 0)
        bpy.context.view_layer.update()
        for v in o.data.vertices:
            v.co.y = -math.sqrt(max((r + 0.005) ** 2 - v.co.x ** 2 - v.co.z ** 2, 0))
        out += at([o], turn=45)  # Into the middle of a field between the seams.
    return out


def apple(r=size("apple")[0] / 2):
    """A red and yellow apple, 7.5 cm across, with its stalk and a bruise. Its middle is the origin."""
    m = Mat("AppleSkin", "#b3201c", "Gloss", 0.24)
    k = lambda op, a, b=0.0, clamp=False: _math(m, op, a, b, clamp)
    x, y, z = _xyz(m, m.node("ShaderNodeTexCoord").outputs["Object"])
    far, angle = k("SQRT", k("ADD", k("MULTIPLY", x, x), k("MULTIPLY", y, y))), k("ARCTAN2", y, x)
    v, n = m.node("ShaderNodeCombineXYZ"), m.node("ShaderNodeTexNoise")
    m.link(k("MULTIPLY", k("COSINE", angle), 9.0), v.inputs[0]); m.link(k("MULTIPLY", k("SINE", angle), 9.0), v.inputs[1]); m.link(k("MULTIPLY", z, 0.8), v.inputs[2])
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.1, 5
    m.link(v.outputs[0], n.inputs["Vector"])
    # Red in fine stripes, and yellow on the side that hung in the shade.
    cheek = k("ADD", k("MULTIPLY", m.noise((1, 1, 1), 0.9, 3), 0.7), k("MULTIPLY", x, 0.22))
    paint = _mix(m, span(m, k("ADD", cheek, k("MULTIPLY", n.outputs["Fac"], 0.5)), 0.60, 0.86), m.ramp(n.outputs["Fac"], [(0.28, "#8e1216"), (0.48, "#b5211b"), (0.66, "#c63825"), (0.80, "#d6803a")]), "#dfb445")
    paint = _mix(m, k("MULTIPLY", span(m, far, r * 0.55, r * 0.05), span(m, z, r * 0.3, r * 0.6)), paint, "#a89a45")
    paint = _mix(m, span(m, m.noise((1, 1, 1), 17, 2), 0.70, 0.76, 0, 0.5), paint, "#e5c98d")
    spot = Vector((-0.62, -0.68, 0.10)).normalized()
    gone = k("SQRT", k("ADD", k("ADD", k("POWER", k("SUBTRACT", x, spot.x * r), 2), k("POWER", k("SUBTRACT", y, spot.y * r), 2)), k("POWER", k("SUBTRACT", z, spot.z * r), 2)))
    m.paint(_mix(m, span(m, k("ADD", gone, k("MULTIPLY", m.noise((1, 1, 1), 6, 4), 0.10)), 0.27, 0.10, 0.0, 0.75), paint, "#6b2f1b"))
    rings, sides = [], 60
    for a in np.linspace(0.0, math.pi, 38):  # From the eye at the bottom to the dimple at the top.
        q = math.sin(a) * (1 - 0.10 * math.cos(a))
        h = -math.cos(a) * 0.90 + 0.30 * math.exp(-(q / 0.24) ** 2) * (1 if a < 1.5 else -1.35)
        rings.append([])
        for t in np.linspace(0, TAU, sides, endpoint=False):
            s = r * max(q, 0.004) * (1 + 0.035 * math.cos(5 * t) * (1 - a / math.pi))
            p = Vector((math.cos(t) * s, math.sin(t) * s, r * h))
            rings[-1].append(tuple(p * (1 - 0.11 * max(0, 1 - ((p - spot * r).length / 0.24) ** 2) ** 2)))
    out = [rooms.loft(rings, m, True, True, name="Apple")]
    brown = Mat("Stalk", "#5a3d22", "Matte", 0.8).mottle(0.2, 20)
    line = curve([(0, 0, r * 0.42), (0.01, 0, r * 0.75), (0.07, 0.02, r * 1.08)], 6)
    return out + [pipe(line, np.linspace(0.022, 0.040, len(line)), brown, 10, name="Stalk")]


# ---- the far wall ------------------------------------------------------------------------------------------------------

def classroom_door():
    """The lower edge of a classroom door, 90 cm wide: a steel plate for the shoes that push it open, a crack of light, its oak frame. Its frame begins at X 0."""
    door, post = (Photo("Upright" + c, "oak_veneer_01", c, 11.0, 1.15, 0.15, 0.7, finish="Satin", tones=0.08, sat=0.7) for c in ("#bd8850", "#9c6a3e"))
    frame, wide, out = cm(9), cm(90), []
    for a in (0, frame + wide):
        out += [soft_box(a, a + frame, -0.36, 0.3, 0, 12, post, 0.06, 4, "Post"), soft_box(a + 0.22, a + frame - 0.22, -0.44, 0, 0, 12, post, 0.05, 4, "Bead")]
    a, b = frame, frame + wide
    bright = Mat("DoorLight", "#ffe7bd")
    bright.b.inputs["Emission Color"].default_value, bright.b.inputs["Emission Strength"].default_value = (*srgb("#ffe7bd"), 1), 1.2
    out += [soft_box(a + 0.05, b - 0.05, -0.10, 0.3, 0.20, 12, door, 0.03, 3, "Door"), soft_box(a, b, 0.1, 0.2, 0, 0.19, bright, 0, name="Light"), soft_box(a - 0.05, b + 0.05, 0.05, 0.2, 0.19, 12, dark("#2a1f16"), 0, name="Gap")]
    out.append(soft_box(a - 0.1, b + 0.1, -0.9, 0.3, 0, 0.09, brushed("#a39d92", "X"), 0.04, 3, "Threshold"))
    out.append(soft_box(a + 0.5, b - 0.5, -0.135, 0, 0.45, 4.9, brushed("#a9a294", "X", 0.38), 0.012, 2, "KickPlate"))
    for x in np.linspace(a + 0.75, b - 0.75, 7):
        for z in (0.70, 4.65):
            out += at(screw(0.07), x, -0.135, z, tilt=90)
    for i, (x, z, w, turn) in enumerate(((3.6, 1.6, 2.4, 8), (6.5, 2.4, 1.8, -14), (10.5, 1.3, 2.8, 4), (14.0, 2.2, 1.6, 12))):
        out += smear(w, 0.35, smudge("#25211e", 7 + i % 2), a + x, -0.135, z, turn)
    return out


def wall(width):
    """Across the hallway: closed lockers, a piece of wall with its base board, the lower edge of a classroom door. Only the first 22 units are ever seen."""
    for a, b in ((-14.0, 7.5), (28.9, width + 4)):  # The door is in the gap.
        at(near_wall(b - a, 1.0, 12.0), a, 0, 0)
    floor(-15, width + 6, -10.4, 0.5, 8, -11, start=-13)
    for x, n, seed in ((-13.0, 3, 4), (30.0, 2, 6)):
        at(lockers(n, h=12.0, seed=seed), x, -0.35, 0)
    at(classroom_door(), 7.4, 0, 0)
    for x, y, r, seed in ((5.9, -0.55, 0.22, 2), (-1.3, -0.6, 0.18, 3)):
        fluff(x, y, r, seed)
    rooms.dapple(width, 6)


# ---- the zone ----------------------------------------------------------------------------------------------------------

def parts(lv):
    top = lambda a, b: [lv.slab(a, b, lv.APRON, lv.WALL, -0.02, 0.0)]

    def ground():
        out = floor(LEFT, RIGHT, lv.APRON, lv.WALL, start=JOINT)
        for i, s in enumerate(lv.RULES["surfaces"]):
            if s["kind"] == "Water" and LEFT < s["x"] < RIGHT:
                out += at(puddle(2 * s["halfX"], 2 * s["halfZ"], i + 1), s["x"], s["z"], 0)
        # Small things that lie flat, and tell how big the others are. They are on the photograph of the floor.
        out += at(please_walk(), 109.95, 2.3, 0, turn=-7) + at(coin(), 130.0, 6.45, 0, turn=20) + at(paper_clip(), 114.6, -0.98, 0, turn=-24) + at(hair_clip(), 130.0, -0.95, 0, turn=12)
        out += raisin(119.9, -0.85, 1) + raisin(120.3, -1.05, 2) + raisin(129.45, 6.9, 3)
        for x, y, r, seed in ((129.35, 7.35, 0.20, 1), (117.45, 7.3, 0.17, 4), (132.5, 7.95, 0.20, 5), (135.1, 7.9, 0.15, 6)):
            out += fluff(x, y, r, seed)
        return out
    for name, a, b in (("FountainFloorA", LEFT, 109.0), ("FountainFloorB", 109.0, 124.0), ("FountainFloorC", 124.0, RIGHT)):
        lv.part(name, a, b, ground, share="linoleum", shape=lambda a=a, b=b: top(a, b), sides=False)
    # The step goes on under the nose of the trophy bench, and a strip of wood behind it, or one could look between them into nothing.
    lv.part("FountainStep", 136, 139.15, lambda: at(step(3.15) + [soft_box(3.005, 3.15, 7.05, 9.9, 0, 0.99, dark("#3d2a1b"), 0.01, 1, "Filler")], 136, lv.FRONT, 0))
    # The wall stands close behind the path, as far as the lockers. To the left of it one looks across the hallway.
    gap, end, deep = 130.6, RIGHT - 0.05, 3.5  # Not as deep as the stand-in of the far wall, which would leave a dark line on its end.
    lv.part("FountainWall", WALL_X, gap - 0.03, lambda: at(near_wall(gap - 0.08 - WALL_X, deep, round_=False), WALL_X, WALL_Y, 0), "set", 8.6, origin=(WALL_X, WALL_Y, 0), wide=True, ppu=112,
            shape=lambda: [lv.slab(WALL_X, gap - 0.03, WALL_Y, WALL_Y + deep, 2.4, 10.0), lv.slab(WALL_X, gap - 0.03, WALL_Y - 0.1, WALL_Y + deep, 0, 2.4)])

    def put(name, make, x, y, turn=0.0, half=2.0, clear=False, **k):
        lv.part(name, x - half, x + half, lambda: at(make(), x, y, 0, turn), "set", y, origin=(x, y, 0), clear=clear, **k)
    put("FountainCabinet", cabinet, 123.5, 6.14, half=5.1)
    put("FountainLockers", lambda: at(recess(end - gap), -(end - gap) / 2), (gap + end) / 2, 7.80, half=4.2)
    put("FountainMop", lambda: at(mop_bucket(), -4.9, 0.15, turn=-7) + at(mop(), -0.2, 0.6), 111.0, 7.45, half=7.0)
    put("FountainCap", school_cap, 115.36, 7.95, turn=14, half=2.4)
    put("FountainSneaker", sneaker, 133.25, 7.04, turn=3, half=2.6)
    put("FountainPencil", lambda: real.pencil(thick=cm(0.9)), 124.9, -0.98, turn=-3, half=2.0)
    lv.part("BrokenMilk", -2, 2, lambda: at(broken_milk(), 0, 2.0, 0), "loose", origin=(0, 2.0, 0), alone=True)


BLOCKS = {
    "FountainBasin": lambda b: (lambda: trough(b["x1"] - b["x0"], 1.8, b["top0"]), 0.9),
    "PaperCup": lambda b: (lambda: paper_cup(int(b["x0"]) % 7), None),
    "MilkCarton": lambda b: (milk_carton, None),
}
