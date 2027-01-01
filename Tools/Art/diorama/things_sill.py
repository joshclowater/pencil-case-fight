"""The things of the window sill (zone 3). Runs inside Blender, on top of real.py: one unit is five centimetres, and
every function returns a list of objects standing on Z = 0.
"""
import math
import random
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

import real
from real import Mat, Photo, at, cached, eraser, lathe, mesh, move, soft_box, srgb, steel


# ---- helpers -----------------------------------------------------------------------------------------------------------

def settle(m):
    """Photo places its picture by hash(), which differs from run to run. This gives it a fixed place."""
    for n in m.t.nodes:
        if n.type == "MAPPING" and n.outputs[0] == m.where:
            k = zlib.crc32(m.m.name.split(".")[0].encode())
            n.inputs["Location"].default_value = (k % 97 / 97, k % 89 / 89, 0)
    return m


def tubes(paths, radius, mat, sides=8, closed=False, name="Wire"):
    """Round wires that go exactly through their points, all in one mesh."""
    v, f = [], []
    for path in paths:
        p = [Vector(q) for q in path]
        n, first, side = len(p), len(v), None
        for i, q in enumerate(p):
            a, b = (p[i - 1], p[(i + 1) % n]) if closed else (p[max(i - 1, 0)], p[min(i + 1, n - 1)])
            t = (b - a).normalized()
            if side is None:
                side = t.cross(Vector((0.31, 0.17, 0.93))).normalized()
            side = (side - t * side.dot(t)).normalized()
            up = t.cross(side)
            for k in range(sides):
                w = k / sides * math.tau
                v.append(q + (side * math.cos(w) + up * math.sin(w)) * radius)
        for i in range(n if closed else n - 1):
            a, b = first + i * sides, first + (i + 1) % n * sides
            f += [(a + k, a + (k + 1) % sides, b + (k + 1) % sides, b + k) for k in range(sides)]
        if not closed:
            f += [tuple(range(first, first + sides)), tuple(range(first + (n - 1) * sides, first + n * sides))]
    return mesh(name, v, f, mat)


def arc(x, z, r, a, b, n=12):
    return [(x + math.cos(t) * r, z + math.sin(t) * r) for t in np.radians(np.linspace(a, b, n))]


def rounded(points, r, n=6):
    """A path with its corners bent round."""
    p = [Vector(q) for q in points]
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        k = min(r, (a - b).length * 0.48, (c - b).length * 0.48)
        s, e = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        out += [s.lerp(b, t).lerp(b.lerp(e, t), t) for t in np.linspace(0, 1, n)]
    return out + [p[-1]]


def bits(places, mat, name="Bits", seed=1):
    """Many small lumps in one mesh. places: [((x, y, z), size), ...]"""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    ball, faces = [v.co.copy() for v in bm.verts], [tuple(v.index for v in q.verts) for q in bm.faces]
    bm.free()
    v, f = [], []
    for p, s in places:
        turn = Matrix.Rotation(rng.uniform(0, 6), 3, Vector([rng.gauss(0, 1) for _ in range(3)]).normalized())
        k, n = [s * rng.uniform(0.6, 1.2) for _ in range(3)], len(v)
        v += [Vector(p) + turn @ Vector([c * q for c, q in zip(b, k)]) * rng.uniform(0.85, 1.15) for b in ball]
        f += [tuple(n + i for i in q) for q in faces]
    return mesh(name, v, f, mat)


def tint(o, colors, name="Tint"):
    """A colour for every point, for Mat.shaded()."""
    a = o.data.attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.array([(*c[:3], 1) for c in colors], np.float32).ravel())
    return o


def tinted(m, name="Tint"):
    n = m.node("ShaderNodeAttribute")
    n.attribute_name = name
    return n.outputs["Color"]


def mixed(m, how, a, b, kind="MIX"):
    """how: a number or an output. a, b: outputs or colours."""
    n = m.node("ShaderNodeMix", data_type="RGBA", blend_type=kind)
    for i, q in ((0, how), (6, a), (7, b)):
        if isinstance(q, str):
            n.inputs[i].default_value = (*srgb(q), 1)
        elif isinstance(q, (int, float)):
            n.inputs[i].default_value = q
        else:
            m.link(q, n.inputs[i])
    return n.outputs[2]


def span(m, value, a, b, lo=0.0, hi=1.0):
    n = m.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    for k, q in (("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)):
        n.inputs[k].default_value = q
    m.link(value, n.inputs[0])
    return n.outputs[0]


def maths(m, how, a, b):
    n = m.node("ShaderNodeMath", operation=how)
    for i, q in enumerate((a, b)):
        if isinstance(q, (int, float)):
            n.inputs[i].default_value = q
        else:
            m.link(q, n.inputs[i])
    return n.outputs[0]


# ---- materials ---------------------------------------------------------------------------------------------------------

@cached
def terracotta(color="#a4552f", seed=1):
    """Burnt clay that has stood in water: darker damp patches, chalk that came through, fine grit."""
    m = settle(Photo("Clay%s%d" % (color, seed), "white_plaster_02", color, 2.3, 0.75, 0.10, 1.1, tones=0.20, sat=0.2))
    def cloud(scale, size, detail=6, rough=0.62, bend=0.0):  # Another part of the clouds for every pot.
        n = m.noise(scale, size, detail, rough, bend)
        at_ = n.node.inputs["Vector"].links[0].from_node
        at_.inputs["Location"].default_value = (seed * 5.3, seed * 2.9, seed * 0.7)
        return n
    c = mixed(m, span(m, cloud((1, 1, 1.3), 1.7), 0.42, 0.64, 0, 0.80), m.shade, "#6e3420")
    c = mixed(m, span(m, cloud((1, 1, 1), 5.0, 8, 0.7), 0.50, 0.66, 0, 0.50), c, "#5e2c1a")
    c = mixed(m, span(m, cloud((1, 1, 0.8), 2.6, 8, 0.7, 0.4), 0.54, 0.76, 0, 0.42), c, "#cf8a62")
    p = m.node("ShaderNodeSeparateXYZ")
    m.link(m.coords(), p.inputs[0])
    # Damp from below, and a pale line of salt where it dried.
    tide = maths(m, "ADD", p.outputs[2], maths(m, "MULTIPLY", cloud((1, 1, 1), 3.0), -0.55))
    c = mixed(m, span(m, tide, -0.30, 0.10, 0.60, 0), c, "#5c2a17")
    c = mixed(m, maths(m, "MULTIPLY", span(m, tide, -0.04, 0.04), span(m, tide, 0.04, 0.30, 0.09, 0)), c, "#e2b99c")
    c = mixed(m, span(m, cloud((1, 1, 1), 34, 4, 0.7), 0.63, 0.74, 0, 0.30), c, "#d8a684")
    m.shade = c
    m.paint(c)
    return m.bump(m.noise((1, 1, 1), 55, 4, 0.7), 0.16, 0.006)


@cached
def flesh():
    """The skin of a succulent: waxy, a little see-through, with a breath of white bloom."""
    m = Mat("Succulent", "#7a9a4a", "Satin", 0.40)
    bloom = span(m, m.noise((1, 1, 1), 7, 5, 0.65), 0.45, 0.75, 0, 0.16)
    c = mixed(m, bloom, tinted(m), "#c3cda6")
    c = mixed(m, span(m, m.noise((1, 1, 1), 60, 3, 0.6), 0.66, 0.76, 0, 0.35), c, "#8d6f42")
    m.paint(c)
    m.b.inputs["Subsurface Weight"].default_value = 0.30
    m.b.inputs["Subsurface Radius"].default_value = (0.05, 0.08, 0.02)
    m.b.inputs["Subsurface Scale"].default_value = 1.0
    return m.bump(m.noise((1, 1, 1), 26, 4, 0.6), 0.07, 0.006)


@cached
def cream(color="#d9c5a0", along="X", wear=1.0, dim=0.0):
    """Old white oil paint on boards: the grain shows through, brush marks, hairline cracks, and bare wood where it came off.

dim: how much darker the faces towards the player are, from hands and dust. The mesh may carry 'Edge' (red channel): how close a point is to a corner that gets knocked.
    """
    m = Mat("Cream" + color + along + str((wear, dim)), color, "Satin", 0.5)
    # The photo is folded around the front edge, so that the grain runs along the board on its top and on its face.
    p = m.node("ShaderNodeSeparateXYZ")
    m.link(m.coords(), p.inputs[0])
    x, y, z = p.outputs
    u, v = {"X": (x, maths(m, "SUBTRACT", y, z)), "Y": (y, maths(m, "SUBTRACT", x, z)), "Z": (z, maths(m, "ADD", x, y))}[along]
    flat = m.node("ShaderNodeCombineXYZ")
    m.link(maths(m, "MULTIPLY", u, 1 / 12), flat.inputs[0])
    m.link(maths(m, "MULTIPLY", v, 1 / 9), flat.inputs[1])
    photo = m.node("ShaderNodeTexImage")
    photo.image = real._image("plywood", "color")
    m.link(flat.outputs[0], photo.inputs[0])
    grey = m.node("ShaderNodeRGBToBW")
    m.link(photo.outputs[0], grey.inputs[0])
    rel = maths(m, "POWER", maths(m, "DIVIDE", grey.outputs[0], float(np.dot(real._mean("plywood"), (0.2126, 0.7152, 0.0722)))), 0.30)
    # Where the wood is dark the paint is thinner and warmer.
    m.shade = m.ramp(maths(m, "MULTIPLY", rel, 0.5), [(0.34, "#b59468"), (0.44, real.shade(color, -0.10)), (0.50, color), (0.58, real.shade(color, 0.35))])
    m.paint(m.shade)
    m.blotches = lambda amount: Photo.blotches(m, amount)
    m.blotches(0.05)
    if dim:
        g, n = m.node("ShaderNodeNewGeometry"), m.node("ShaderNodeSeparateXYZ")
        m.link(g.outputs["Normal"], n.inputs[0])
        m.shade = mixed(m, span(m, n.outputs[1], -0.55, -0.98, 0, dim), m.shade, "#a59a8b", "MULTIPLY")
        m.paint(m.shade)
    lay = lambda a, b: {"X": (a, b, b), "Y": (b, a, b), "Z": (b, b, a)}[along]
    brush = m.noise(lay(0.35, 14), 2.2, 5, 0.7)
    c = mixed(m, span(m, brush, 0.35, 0.65, 0.0, 0.30), m.shade, "#f3e6cb")
    crack = m.noise(lay(0.22, 9), 1.9, 7, 0.78, 0.25)
    line = span(m, crack, 0.300, 0.335, 0.62, 0)
    c = mixed(m, line, c, "#7d5c3c")
    faint = span(m, m.noise(lay(0.5, 20), 1.7, 5, 0.75), 0.30, 0.38, 0.35, 0)
    c = mixed(m, faint, c, "#a98a63")
    edge = m.node("ShaderNodeSeparateColor")
    m.link(tinted(m, "Edge"), edge.inputs[0])
    rough = m.noise(lay(0.45, 1.6), 3.4, 8, 0.72)
    hit = maths(m, "ADD", rough, maths(m, "MULTIPLY", edge.outputs[0], 0.17))
    k = 0.825 - 0.035 * wear
    bare = span(m, hit, k - 0.09, k - 0.075)
    rim = span(m, hit, k - 0.125, k - 0.08, 0, 0.5)
    c = mixed(m, rim, c, "#fdf7ea")
    grain = m.ramp(m.noise(lay(0.4, 12), 3, 5, 0.7), [(0.3, "#7a5a3c"), (0.5, "#a5835c"), (0.7, "#c0a07a")])
    m.shade = mixed(m, bare, c, grain)
    m.paint(m.shade)
    r = m.node("ShaderNodeMix")
    m.link(bare, r.inputs[0])
    r.inputs[2].default_value, r.inputs[3].default_value = 0.5, 0.85
    m.link(r.outputs[0], m.b.inputs["Roughness"])
    m.bump(brush, 0.20, 0.012)
    m.bump(line, -0.35, 0.012)
    return m.bump(bare, -0.55, 0.018)


@cached
def enamel(color):
    m = Mat("Enamel" + color, color, "Gloss", 0.22).mottle(0.03, 2)
    m.b.inputs["Coat Weight"].default_value = 0.5
    m.b.inputs["Coat Roughness"].default_value = 0.08
    return m.bump(m.noise((1, 1, 1), 14, 3), 0.03, 0.006)


@cached
def glass(color="#ffffff", rough=0.0, ior=1.47, coat=0.0):
    m = Mat("Glass" + color + str(ior), color, "Gloss", rough)
    m.b.inputs["Transmission Weight"].default_value = 1.0
    m.b.inputs["IOR"].default_value = ior
    m.b.inputs["Coat Weight"].default_value, m.b.inputs["Coat Roughness"].default_value = coat, 0.02
    return m


# ---- plant -------------------------------------------------------------------------------------------------------------

def _leaf(long, wide, thick, lift, curl, greens, rng, n=20, sides=18):
    """One thick pointed leaf that starts at the origin and grows along +X. Returns points, faces and colours."""
    v, f, c = [], [], []
    q, way = Vector((0, 0, 0)), math.radians(lift)
    blush, side, twist = rng.uniform(0.5, 1.0), rng.uniform(-0.05, 0.05) * long, rng.uniform(-0.12, 0.12)
    base, high, pale, red = greens
    for i in range(n + 1):
        u = 1 - (1 - i / n) ** 1.35
        ang = way + math.radians(curl) * u
        if i:
            q = q + Vector((math.cos(ang), 0, math.sin(ang))) * long * (u - before)
        before = u
        broad = 0.52 + 0.48 * math.sin(min(u / 0.56, 1) * math.pi / 2) ** 1.3 if u < 0.56 else max(0.0, 1 - ((u - 0.56) / 0.44) ** 1.75) ** 0.92
        w = wide / 2 * max(broad, 0.012)
        t = thick / 2 * max((0.75 + 0.25 * math.sin(min(u / 0.45, 1) * math.pi / 2)) * (1 if u < 0.45 else max(0, 1 - ((u - 0.45) / 0.55) ** 2.3) ** 0.75), 0.015)
        out, up = Vector((math.cos(ang), 0, math.sin(ang))), Vector((-math.sin(ang), 0, math.cos(ang)))
        for k in range(sides):
            a = k / sides * math.tau
            x, s = math.cos(a), math.sin(a)
            z = t * 0.62 * s * abs(s) ** 0.35 - t * 0.20 * (1 - x * x) if s > 0 else t * 1.25 * s * abs(s) ** 0.12 - t * 0.12 * max(0, 1 - abs(x) * 3)
            y = w * x
            v.append(q + Vector((0, y + side * u * u, 0)) + up * (z + twist * y) )
            rim = max(0, abs(x) - 0.80) / 0.20
            tip = max(0, (u - 0.76) / 0.24)
            col = base.lerp(high, min(1, 0.25 + 0.75 * u) if s > -0.2 else 0.35 * u)
            col = col.lerp(pale, min(0.75, 0.70 * rim * min(1, u * 1.6) + 0.35 * tip))
            c.append(col.lerp(red, min(0.85, blush * (1.25 * tip ** 1.3 + 0.45 * rim * max(0, u - 0.45)))))
        if i:
            a, b = (i - 1) * sides, i * sides
            f += [(a + k, a + (k + 1) % sides, b + (k + 1) % sides, b + k) for k in range(sides)]
    f += [tuple(range(sides)), tuple(range(n * sides, (n + 1) * sides))]
    return v, f, c


def plant(seed=1):
    """A terracotta pot, 1.28 across and 1.08 high, with a rosette succulent up to about 1.5."""
    rng = random.Random(seed * 7 + 1)
    clay = terracotta(seed=seed)
    inside = [(0.527, 1.030), (0.518, 0.97), (0.505, 0.80), (0.0, 0.80)]
    outside = [(0, 0.0), (0.385, 0.0), (0.402, 0.006), (0.414, 0.022), (0.445, 0.20), (0.478, 0.40), (0.512, 0.60), (0.530, 0.705), (0.537, 0.725), (0.553, 0.738), (0.578, 0.745), (0.596, 0.762), (0.604, 0.79), (0.615, 0.88), (0.626, 0.97), (0.634, 1.02), (0.637, 1.045), (0.628, 1.066), (0.608, 1.078), (0.580, 1.080), (0.553, 1.070), (0.537, 1.052)]
    pot = lathe(outside + inside, clay, sides=72, name="Pot")
    for v in pot.data.vertices:  # Thrown by hand, nearly round.
        n = noise.noise(v.co * 1.7 + Vector((seed * 3.1, 0, 0))) * 0.006
        v.co.x, v.co.y = v.co.x * (1 + n), v.co.y * (1 + n)
    # Soil, higher in the middle, with crumbs and a few pale stones.
    dirt = Mat("Soil", "#3b2a1e", "Matte", 0.95).mottle(0.35, 9)
    dirt.bump(dirt.noise((1, 1, 1), 16, 6, 0.7), 0.8, 0.04)
    out = [pot, lathe([(0.53, 0.925), (0.40, 0.945), (0.2, 0.96), (0, 0.965)], dirt, sides=48, name="Soil")]
    for count, big, col in ((210, 0.022, "#4a3424"), (90, 0.020, "#80603f"), (46, 0.018, "#b89a72")):
        spots = [(math.sqrt(rng.random()) * 0.51, rng.uniform(0, math.tau)) for _ in range(count)]
        out.append(bits([((r * math.cos(a), r * math.sin(a), 0.965 - 0.075 * r), big * rng.uniform(0.6, 1.5)) for r, a in spots], Mat("Crumb" + col, col, "Matte", 0.95).mottle(0.2, 8), "Crumbs", seed))
    # Leaves follow the golden angle, upright in the middle and nearly lying at the outside.
    count = 19 + (seed * 5) % 4
    fat, tall = rng.uniform(0.95, 1.08), rng.uniform(0.95, 1.04)
    shift = Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.02), 0))
    start = rng.uniform(0, math.tau)
    hue = rng.uniform(-1, 1)
    base = Vector(srgb((0.20 + 0.02 * hue, 0.31, 0.10)))
    greens = (base, Vector(srgb((0.41 + 0.03 * hue, 0.53, 0.24))), Vector(srgb("#c3cc94")), Vector(srgb("#9c4636")))
    v, f, c = [], [], []
    for i in range(count):
        k = i / (count - 1)
        long = (0.24 + 0.36 * min(1, k / 0.45)) * (1 - 0.14 * max(0, k - 0.7) / 0.3) * rng.uniform(0.93, 1.06) * tall
        lift = 84 - 74 * k ** 0.80 + rng.uniform(-4, 4)
        p, q, tone = _leaf(long, (0.135 + 0.135 * min(1, k / 0.5)) * fat * rng.uniform(0.94, 1.06), (0.085 + 0.055 * k) * fat, lift - 8, rng.uniform(10, 20), greens, rng)
        a = start + i * math.radians(137.5) + rng.uniform(-0.09, 0.09)
        place = Matrix.Translation(shift + Vector((0, 0, 1.045 - 0.075 * k))) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation(Vector((0.015 + 0.05 * k, 0, 0)))
        n, dim = len(v), rng.uniform(0.86, 1.10)
        v += [place @ x for x in p]
        f += [tuple(n + j for j in x) for x in q]
        c += [x * dim for x in tone]
    leaves = mesh("Leaves", v, f, flesh())
    return out + [tint(leaves, c)]


# ---- wire things -------------------------------------------------------------------------------------------------------

def _gem(wide, r):
    """One paperclip as it is bent: three bends in one plane, its middle at the origin, its long side along X."""
    a, gap = wide / 2 - r, r * 2 + 0.013  # Between the middles of two wires that lie side by side.
    w1, w2, w3 = a, a - gap / 2, a - gap
    bend = arc(0.5 - r - w1, 0, w1, -90, 90, 11) + arc(-0.5 + r + w2, gap / 2, w2, 90, 270, 10) + arc(0.31 - w3, 0, w3, -90, 90, 9)
    return [(-0.27, -a)] + bend + [(-0.20, w3)]


def _heap(w, d, h, kinds, rng):
    """Lets flat stand-ins for paperclips fall on each other until they lie h high. kinds: [(wide, thick), ...]. Returns their places."""
    big, scene = 10.0, bpy.data.scenes.new("Heap")  # Bullet wants things that are not tiny.

    def body(points, passive=False):
        o = bpy.data.objects.new("Stand-in", bpy.data.meshes.new("Stand-in"))
        bm = bmesh.new()
        for p in points:
            bm.verts.new([c * big for c in p])
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bm.to_mesh(o.data)
        bm.free()
        scene.collection.objects.link(o)
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0], object=o, active_object=o, selected_objects=[o]):
            bpy.ops.rigidbody.object_add(type="PASSIVE" if passive else "ACTIVE")
        b = o.rigid_body
        b.collision_shape, b.use_margin, b.collision_margin = "CONVEX_HULL", True, 0.01
        b.friction, b.restitution, b.linear_damping, b.angular_damping = 0.9, 0.0, 0.3, 0.5
        return o

    def settle_down(frames):
        scene.frame_set(1)
        scene.rigidbody_world.point_cache.frame_end = frames + 1
        for f in range(1, frames + 1):
            scene.frame_set(f)
        graph = scene.view_layers[0].depsgraph
        rest = [o.evaluated_get(graph).matrix_world.copy() for o in lying]
        scene.frame_set(1)
        for o, m in zip(lying, rest):
            o.matrix_world = m

    def drop(k):
        lying.remove(k)
        bpy.data.meshes.remove(k.data)  # And the thing with it.

    with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
        bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = 12, 30
    scene.gravity = (0, 0, -40)
    cube = lambda x0, x1, y0, y1, z0, z1: [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    lying, kind = [], {}
    body(cube(-3, 3, -3, 3, -1, 0), True).rigid_body.friction = 0.8
    x, y = w / 2, d / 2
    gx, gy = np.meshgrid(np.linspace(-x, x, int(w / 0.03)), np.linspace(-y, y, int(d / 0.03)))
    far = lambda px, py: np.abs(px / x) ** 6 + np.abs(py / y) ** 2.6  # Steep at the left and right, where heroes climb it.
    roof = lambda px, py: np.minimum(h, 0.06 + h * 1.4 * np.maximum(0, 1 - far(px, py)))  # The heap that is wanted.

    def under(place, wide):
        """Which places of the grid lie below a clip, and how high its middle plane is there."""
        c, n = place.translation / big, place.to_3x3().normalized().col[2]
        z = c.z - ((gx - c.x) * n.x + (gy - c.y) * n.y) / n.z
        u, v = [(gx - c.x) * k.x + (gy - c.y) * k.y + (z - c.z) * k.z for k in place.to_3x3().normalized().col[:2]]
        return np.hypot(np.maximum(0, np.abs(u) - 0.5 + wide / 2), v) < wide / 2, z

    def astray(o):
        """Does it stand too steep, or stick out of the heap that is wanted?"""
        v = np.array([(o.matrix_world @ q.co) / big for q in o.data.vertices])
        return (np.abs(v[:, 0]) > x).any() or (np.abs(v[:, 1]) > y).any() or (v[:, 2] > np.minimum(h, roof(v[:, 0], v[:, 1]) + 0.06)).any() or abs(o.matrix_world.to_3x3().normalized()[2][2]) < 0.8

    def add(stray=False):
        """Lays one more flat on the heap, where it is lowest; the stray ones as far to the front as they fit."""
        wide, thick = kinds[len(kind) % len(kinds)]
        q, best, aside = wide / 2, (9,), 1 - len(kind) % 2 * 2  # The strays point outwards, one to the left and one to the right.
        for _ in range(60 if stray else 25):
            turn = rng.uniform(0.2, 0.65) * aside if stray else rng.uniform(0, math.pi)
            rx, ry = x - (0.5 - q) * abs(math.cos(turn)) - q - 0.012, y - (0.5 - q) * abs(math.sin(turn)) - q - 0.012
            place = Matrix.Translation(Vector((rng.uniform(-rx, rx), rng.uniform(-ry, ry), 0)) * big) @ Matrix.Rotation(turn, 4, "Z")
            on = under(place, wide)[0]
            lies = hill[on].max() + thick
            if (roof(gx, gy)[on] - lies).min() > -0.02 and (stray or not clear[on].any()):
                best = min(best, (gy[on].mean() + gx[on].mean() * aside + lies * 40 if stray else lies, place, on, lies), key=lambda q: q[0])
        if len(best) == 1:
            return None
        _, place, on, lies = best
        hill[on] = lies
        o = body([(p, s, t) for t in (-thick / 2, thick / 2) for p, s in arc(0.5 - q, 0, q, -90, 90, 7) + arc(-0.5 + q, 0, q, 90, 270, 7)])
        o.matrix_world = Matrix.Translation((0, 0, (lies - thick / 2 + 0.07) * big)) @ place @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.4, 0.4), 4, "X")
        o.name = "Clip%03d" % len(kind)
        kind[o.name] = len(kind)
        lying.append(o)
        return o

    hill, clear, empty = np.zeros(gx.shape), np.zeros(gx.shape, bool), 0
    while empty < 5 and len(kind) < 190:
        fresh = [o for o in [add(len(kind) < 2) for _ in range(5 if kind else 2)] if o]
        while fresh:
            settle_down(50)
            bad = [o for o in fresh if astray(o)]
            if not bad:
                break
            for o in bad:
                drop(o)
                fresh.remove(o)
        for o in fresh:  # They stay as they came to rest.
            o.rigid_body.type = "PASSIVE"
        empty = 0 if fresh else empty + 1
        hill = np.zeros(gx.shape)
        for o in lying:
            wide, thick = kinds[kind[o.name]]
            on, z = under(o.matrix_world, wide)
            hill[on] = np.maximum(hill[on], z[on] + thick / 2)
            if kind[o.name] < 2:  # Nothing falls on the strays' outer halves.
                clear |= on & (gy < -y * 0.6)
    out = [(kind[o.name], Matrix.Translation(o.matrix_world.translation / big) @ o.matrix_world.to_3x3().normalized().to_4x4()) for o in lying]
    for o in list(scene.collection.objects):
        bpy.data.meshes.remove(o.data)
    if world.collection:
        bpy.data.collections.remove(world.collection)
    bpy.data.scenes.remove(scene)
    return out


def clips(w=1.65, d=1.6, h=0.45, seed=1):
    """A box of jumbo paperclips tipped out: steel ones and coated ones in a low heap that fills w x d and is h high."""
    rng = random.Random({1: 8009, 2: 4016}.get(seed, seed))  # Of the heaps tried, these two are full at their sides and look the most tipped out.
    steels, coats = [steel("#c4c2be", 0.15)], [real.plastic(c, 0.3) for c in ("#cf2f33", "#2467b8", "#2f9a4c", "#efb920", "#e8628f", "#f2efe8")]
    looks = [coats[(seed * 3 + k) % 5] for k in (0, 2)]  # The strays.
    while len(looks) < 200:  # Two of five are steel; the others take the colours in turn.
        five = rng.sample(coats, 3) + steels * 2
        rng.shuffle(five)
        looks += five
    size = lambda m: (0.215, 0.0145) if m in steels else (0.225, 0.0175)
    paths = {}
    for i, place in _heap(w, d, h, [(size(m)[0], size(m)[1] * 1.8) for m in looks], rng):
        paths.setdefault(looks[i].m.name, (looks[i], []))[1].append([place @ Vector((x, y, 0)) for x, y in _gem(*size(looks[i]))])
    return [tubes(p, size(m)[1], m, 8, name="Clips") for m, p in paths.values()]


def spring_eraser():
    """A pink eraser on a steel spring; heroes stand on it at 0.95."""
    high, tall, r = 0.95, 0.3, 0.026
    foot, top, x = high - tall, 0.262, -0.07
    path, n, turns = [], 200, 6.1
    for i in range(n + 1):
        t = i / n * turns
        # Two flat turns at the foot, open ones above, and a closed one against the eraser.
        z = np.interp(t, [0, 1, 2, 2.35, 5.1, turns], [r, r + 0.012, r + 0.055, r + 0.10, foot - r - 0.012, foot - r + 0.004])
        q = np.interp(t, [0, 1.0, 1.9, 2.6, turns], [0.345, 0.335, 0.300, top, top * 0.99])
        a = t * math.tau - 0.9
        path.append((x + math.cos(a) * q, math.sin(a) * q, z))
    return [tubes([path], r, steel("#b2afaa", 0.27), 12, name="Spring")] + at(eraser(None, 1.6, 0.8, tall), 0, 0, foot)


# ---- painted wood ------------------------------------------------------------------------------------------------------

def plank(x0, x1, y0, y1, z0, z1, mat, r=0.05, knocks=0.0, step=0.05, most=60, seed=0, name="Plank"):
    """A board along X with rounded, uneven, knocked edges. Unevenness follows the world's X, so neighbours fit."""
    n = max(2, min(most, int((x1 - x0) / step)))
    prof = []  # (y, z, how near to an edge that gets knocked)
    near = lambda s: math.exp(-s / 0.07)
    ins = [t for t in (0.0, 0.05, 0.12, 0.25)]
    corner = lambda cy, cz, a: [(cy + math.cos(q) * r, cz + math.sin(q) * r, 1.0) for q in np.radians(np.linspace(a, a + 90, 5))]
    yy, zz = (y0 + y1) / 2, (z0 + z1) / 2
    prof += [(y0, z0 + r + t, near(t) * 0.6) for t in ins[1:] if z0 + r + t < zz] + [(y0, z1 - r - t, near(t)) for t in ins[:0:-1] if z1 - r - t > zz]
    knock = 1.0 if knocks > 0 else 0.35
    near = lambda s: math.exp(-s / 0.07) * knock
    prof += corner(y0 + r, z1 - r, 90)[::-1] + [(y0 + r + t, z1, near(t)) for t in ins[1:] if y0 + r + t < yy] + [(y1 - r - t, z1, near(t) * 0.4) for t in ins[:0:-1] if y1 - r - t > yy]
    prof += [(q[0], q[1], 0.4) for q in corner(y1 - r, z1 - r, 0)[::-1]] + [(q[0], q[1], 0.2) for q in corner(y1 - r, z0 + r, 270)[::-1]] + [(q[0], q[1], 0.6) for q in corner(y0 + r, z0 + r, 180)[::-1]]
    v, edge = [], []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        for y, z, e in prof:
            p = Vector((x * 1.0, y, z + seed * 7.7))
            wave = noise.noise(Vector((x * 0.55, seed * 3.3, 0))) * 0.012 * (e > 0.9)
            chip = max(0, noise.noise(Vector((p.x * 1.1, p.y * 2, p.z * 2))) + 0.28 * noise.noise(Vector((p.x * 4, p.y * 5, p.z * 5))) - 0.20) * knocks * max(0, e - 0.35)
            inward = Vector((0, (1 if y < yy else -1) * (abs(y - yy) > (y1 - y0) / 2 - r * 1.01), (1 if z < zz else -1) * (abs(z - zz) > (z1 - z0) / 2 - r * 1.01)))
            v.append(Vector((x, y, z)) + inward * (chip * 0.16 + wave))
            edge.append((min(1, e * 0.75 + chip * 3.0),) * 3)
    k = len(prof)
    f = [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for i in range(n) for j in range(k)]
    f += [tuple(range(k)), tuple(range(n * k, (n + 1) * k))]
    return tint(mesh(name, v, f, mat), edge, "Edge")


def sill(x0, x1, y0=-0.6, y1=6.8):
    """The old painted window sill between two places in the world. Heroes walk at Z = 0."""
    out, y, i = [], y0, 0
    for w in (2.55, 2.35, 2.5, 2.5, 2.5, 2.5):
        if y >= y1 - 0.05:
            break
        end = min(y + w, y1) if y1 - y - w > 0.8 else y1
        out.append(plank(x0, x1, y, end - 0.010, -0.55 if i == 0 else -0.40, 0, cream(("#d9c3a2", "#dcc7a8", "#d6c09e")[i % 3], dim=0.90 if i == 0 else 0.0), 0.075 if i == 0 else 0.020, 1.0 if i == 0 else 0.0, most=380 if i == 0 else 40, seed=i))
        y, i = end, i + 1
    dark = Mat("Gap", "#4b3a2a", "Matte", 0.9)
    out.append(soft_box(x0, x1, y0 + 0.55, y1, -0.70, -0.42, dark, 0))
    out.append(plank(x0, x1, y0 + 0.34, y0 + 0.75, -9, -0.68, cream("#ac9474", wear=0.5), 0.03, 0.2, seed=9))
    return out


# ---- fan ---------------------------------------------------------------------------------------------------------------

BIG = 1.7  # The shapes of the fan are drawn in units of 8.5 cm, and brought to their real size at the end.
HUB = (0.0, -0.17, 2.98)  # Where fan_blades() goes, in real size. FanHub in StageView.cs says the same.
MINT = "#93c9b3"


def _facing(objects, y=0.0, x=0.0, z=0.0):
    """Things spun around Z are turned to look at the player: their Z becomes -Y."""
    return move(objects, (x, y, z), tilt=90)


def fan_body():
    """A 6 inch desk fan in mint enamel, without its blades: 15 cm wide, 22 high, wires 0.12 thick, and its cable with a USB plug."""
    mint, chrome, y, z = enamel(MINT), steel("#d2d0ca", 0.13), HUB[1] / BIG, HUB[2] / BIG
    out = []
    # The foot: felt, a pressed step and a dome, a little wider than deep.
    foot = [lathe([(0, 0), (0.50, 0), (0.52, 0.012), (0.52, 0.03), (0, 0.03)], Mat("Felt", "#3f3a36", "Matte", 0.95), sides=56, name="Felt"),
            lathe([(0.51, 0.028), (0.545, 0.034), (0.55, 0.05), (0.55, 0.085), (0.54, 0.105), (0.515, 0.118), (0.49, 0.124), (0.47, 0.14), (0.44, 0.175), (0.38, 0.215), (0.29, 0.245), (0.19, 0.262), (0.13, 0.275), (0.105, 0.30), (0.095, 0.35), (0.09, 0.62), (0.10, 0.70), (0.125, 0.74), (0.13, 0.80), (0.115, 0.83), (0, 0.84)], mint, sides=72, name="Foot"),
            lathe([(0.545, 0.105), (0.553, 0.110), (0.545, 0.118), (0.52, 0.122)], chrome, sides=72, name="Trim")]
    for o in foot:
        for v in o.data.vertices:
            v.co.x *= 1 + 0.24 * min(1, max(0, (math.hypot(v.co.x, v.co.y) - 0.13) / 0.2))
    out += foot
    out.append(lathe([(0.128, 0.735), (0.140, 0.745), (0.140, 0.775), (0.128, 0.785)], chrome, sides=40))
    # The fork: a flat bent strip that holds the head at both sides.
    v, f, r0, n = [], [], 0.915, 44
    for i in range(n + 1):
        a = math.radians(180 + 180 * i / n)
        half = 0.085 + 0.035 * abs(math.cos(a)) ** 6
        for r, w in ((r0 - 0.016, -half), (r0 + 0.016, -half), (r0 + 0.016, half), (r0 - 0.016, half)):
            v.append((math.cos(a) * r, y + 0.04 + w, z + math.sin(a) * r))
        if i:
            f += [(4 * i - 4 + k, 4 * i - 4 + (k + 1) % 4, 4 * i + (k + 1) % 4, 4 * i + k) for k in range(4)]
    out.append(mesh("Fork", v, f + [(0, 1, 2, 3), tuple(4 * n + k for k in range(4))], mint, 0.010, 3))
    for s in (-1, 1):
        ear = lathe([(0, 0), (0.12, 0), (0.12, 0.028), (0.10, 0.034), (0, 0.034)], mint, sides=32)
        knob = lathe([(0, 0), (0.055, 0), (0.055, 0.012), (0.068, 0.018), (0.068, 0.040), (0.055, 0.052), (0, 0.054)], chrome, sides=24)
        out += at([ear], s * 0.900, y + 0.04, z, roll=s * 90) + at([knob], s * 0.946, y + 0.04, z, roll=s * 90)
        out += at([lathe([(0, 0), (0.026, 0), (0.026, 0.1), (0, 0.1)], chrome, sides=16)], s * 0.82, y + 0.04, z, roll=s * 90)
    # The motor behind the blades.
    motor = lathe([(0, -0.62), (0.05, -0.62), (0.13, -0.605), (0.20, -0.565), (0.245, -0.50), (0.262, -0.42), (0.265, -0.27), (0.258, -0.25), (0.265, -0.235), (0.265, -0.17), (0.24, -0.145), (0.06, -0.14), (0.045, -0.13), (0.045, 0.0), (0, 0.0)], mint, sides=56, name="Motor")
    out += _facing([motor], y, 0, z)
    # The cage: two bowls of thin wires, held together by a rim. No gap is wide enough for a child's finger: under 1 cm.
    big, wires, rings_ = 0.832, [], []
    bowl = lambda r, deep: 0.055 + deep * (1 - (r / big) ** 3.2)
    for deep, side, inner, count in ((0.215, 1, 0.125, 60), (0.17, -1, 0.23, 48)):
        for i in range(count):
            a = i / count * math.tau
            swirl = 0.16 if side > 0 else 0.0
            wires.append([(math.cos(a + swirl * (1 - t) ** 1.5) * r, math.sin(a + swirl * (1 - t) ** 1.5) * r, side * bowl(r, deep)) for t in np.linspace(0, 1, 9) for r in (inner + (big - inner) * t,)])
        for r in ((0.36, 0.60) if side > 0 else (0.50,)):
            rings_.append([(math.cos(a) * r, math.sin(a) * r, side * (bowl(r, deep) - 0.010)) for a in np.linspace(0, math.tau, 65)[:-1]])
        rings_.append([(math.cos(a) * big, math.sin(a) * big, side * 0.055) for a in np.linspace(0, math.tau, 81)[:-1]])
    out += _facing([tubes(wires, 0.0068, chrome, 5, name="Cage"), tubes(rings_, 0.0105, chrome, 6, True, "Rings")], y, 0, z)
    out += _facing([lathe([(big - 0.004, -0.048), (big + 0.012, -0.048), (0.85, -0.040), (0.85, 0.040), (big + 0.012, 0.048), (big - 0.004, 0.048), (big - 0.004, -0.048)], chrome, sides=96, name="Rim")], y, 0, z)
    for a in (40, 140, 220, 320):  # Small clamps keep the two bowls together.
        out += _facing(move([soft_box(big - 0.03, 0.866, -0.022, 0.022, -0.060, 0.062, chrome, 0.006)], turn=a), y, 0, z)
    out += _facing([lathe([(0, 0.245), (0.13, 0.245), (0.145, 0.255), (0.148, 0.272), (0.138, 0.285), (0.118, 0.290)], chrome, sides=48), lathe([(0.122, 0.284), (0.11, 0.296), (0.07, 0.308), (0, 0.313)], mint, sides=48)], y, 0, z)
    # A cream knob with a red mark on the slope of the foot.
    dial = [lathe([(0, 0), (0.105, 0), (0.105, 0.012), (0, 0.012)], chrome, sides=40), lathe([(0.082, 0.01), (0.085, 0.02), (0.078, 0.062), (0.068, 0.072), (0, 0.074)], enamel("#f0e8d8"), sides=40), soft_box(-0.006, 0.006, 0.02, 0.068, 0.072, 0.077, enamel("#c8503c"), 0)]
    out += at(dial, 0, -0.375, 0.176, tilt=30)
    return move(out, scale=BIG) + move(_cable(), turn=52)  # The cable is drawn the way it lies in the picture, where the fan is turned by 52 degrees.


def _cable():
    """The cable of the fan, 0.36 cm thick: out of the back of the foot, a small coil still held by its twist tie, and a USB plug. It stays behind the path."""
    pale, tie = Mat("Cable", "#e9e2d2", "Satin", 0.45), Mat("TwistTie", "#37322e", "Satin", 0.5)
    r, cx, cy = 0.036, 1.57, 0.86
    path = [(0.70, 0.54, 0.10), (0.86, 0.50, 0.05), (1.04, 0.50, r)]
    for a in range(240, 1621, 20):  # Every turn lies beside and on top of the one before.
        k = (a - 240) / 360
        q = 0.40 + 0.038 * math.cos(math.pi * k) + 0.012 * math.sin(a * 0.031)
        path.append((cx + math.cos(math.radians(a)) * q * 1.08, cy + math.sin(math.radians(a)) * q, r + 0.058 * k))
    path += [(1.13, 0.62, 0.19), (1.15, 0.42, 0.10), (1.20, 0.18, r), (1.27, -0.05, r), (1.28, -0.20, 0.06), (1.27, -0.30, 0.08)]
    spline = []
    for i in range(len(path) - 1):
        p = [Vector(path[max(0, min(len(path) - 1, i + k))]) for k in (-1, 0, 1, 2)]
        spline += [0.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3) for t in np.linspace(0, 1, 7)[:-1]]
    out = [tubes([spline + [Vector(path[-1])]], r, pale, 10, name="Cable")]
    loops = [[(cx + d + 0.03 * math.sin(a), cy - 0.40 + 0.088 * math.cos(a), 0.135 + 0.135 * math.sin(a)) for a in np.linspace(0, math.tau, 25)[:-1]] for d in (-0.027, -0.009, 0.009, 0.027)]  # As wide as its paper, 0.4 cm.
    out += [tubes(loops, 0.011, tie, 6, True, "Tie"), tubes([[(cx, cy - 0.47, 0.20), (cx + 0.02, cy - 0.53, 0.25), (cx + 0.06 * s, cy - 0.60, 0.27 + 0.03 * s)] for s in (-1, 1)], 0.010, tie, 6, name="Tie")]
    # The plug, as every ruler would have it: metal 1.2 x 0.45, housing 1.6 x 0.8. It points to -Y.
    metal, dark = steel("#c9c7c0", 0.2), Mat("PlugHole", "#1d1b1a", "Matte")
    plug = [soft_box(-0.16, 0.16, -0.46, 0, 0, 0.16, pale, 0.030), soft_box(-0.12, 0.12, -0.70, -0.45, 0.035, 0.125, metal, 0.006),
            soft_box(-0.103, 0.103, -0.7012, -0.69, 0.048, 0.112, dark, 0), soft_box(-0.095, 0.095, -0.7022, -0.69, 0.084, 0.108, Mat("Tongue", "#eeeae0", "Satin", 0.5), 0)]
    plug += [soft_box(x - 0.022, x + 0.022, -0.625, -0.575, 0.12, 0.1256, dark, 0) for x in (-0.055, 0.055)]
    plug += at([lathe([(0, 0), (0.066, 0), (0.066, 0.03), (0.052, 0.035), (0.052, 0.055), (0.062, 0.06), (0.060, 0.09), (0.049, 0.095), (0.049, 0.115), (0.056, 0.12), (0.054, 0.15), (0.040, 0.155), (0, 0.155)], pale, sides=24, name="Relief")], 0, -0.005, 0.08, tilt=-90)
    # The three-pronged sign, pressed into the top.
    sign = Mat("PlugSign", "#b5ad9c", "Satin", 0.6)
    plug += [tubes([[(0, -0.36, 0.160), (0, -0.12, 0.160)], [(0, -0.30, 0.160), (0.045, -0.255, 0.160), (0.045, -0.21, 0.160)], [(0, -0.26, 0.160), (-0.045, -0.215, 0.160), (-0.045, -0.17, 0.160)]], 0.0055, sign, 6, name="Sign"), lathe([(0, 0), (0.019, 0), (0.019, 0.1645), (0, 0.1645)], sign, sides=16)]
    at(plug[-1:], 0, -0.37, 0)
    return out + at(plug, 1.27, -0.43, 0, turn=14)


def fan_blades():
    """Four enamelled blades, 12 cm across, around the origin; they turn around Y. Put them at HUB."""
    mint, v, f = enamel("#a9dccb"), [], []
    nr, na = 12, 14
    for b in range(4):
        first = len(v)
        for i in range(nr + 1):
            t = i / nr
            r = 0.09 + 0.61 * t
            half = 0.30 + 0.36 * math.sin(t * 2.2) ** 0.9 if t > 0 else 0.30
            half *= 1.0 if t < 0.8 else math.sqrt(max(0.0, 1 - ((t - 0.8) / 0.2) ** 2.4)) * 0.72 + 0.28
            for j in range(na + 1):
                u = j / na * 2 - 1
                a = b * math.pi / 2 + 0.30 * t + u * half
                rr = r - 0.045 * u * u * t
                v.append((math.cos(a) * rr, math.sin(a) * rr, u * half * r * 0.42 * (1 - 0.35 * t) + 0.03 * (1 - u * u)))
        f += [(first + i * (na + 1) + j, first + i * (na + 1) + j + 1, first + (i + 1) * (na + 1) + j + 1, first + (i + 1) * (na + 1) + j) for i in range(nr) for j in range(na)]
    o = mesh("Blades", v, f, mint)
    k = o.modifiers.new("Thick", "SOLIDIFY")
    k.thickness, k.offset = 0.010, 0
    nut = lathe([(0, -0.09), (0.12, -0.09), (0.128, -0.08), (0.128, 0.05), (0.115, 0.085), (0.07, 0.105), (0, 0.112)], steel("#d2d0ca", 0.15), sides=40, name="Nut")
    return move(_facing([o, nut]), scale=BIG)


# ---- small dressing ----------------------------------------------------------------------------------------------------

def _daisy(mat, rng, r=0.36):
    """A daisy that looks along +Z, at the origin. r: how long its petals are, in 5 cm."""
    out, v, f, c, s = [], [], [], [], r / 0.36
    white, deep = Vector(srgb("#fbf8ee")), Vector(srgb("#cfd09a"))
    n, nu, nv = 23, 9, 6
    for i in range(n * 2):
        under = i >= n
        a = (i + (0.5 if under else 0)) / n * math.tau + rng.uniform(-0.06, 0.06)
        long, wide, lift = r * rng.uniform(0.90, 1.04), r * rng.uniform(0.19, 0.25), rng.uniform(-0.04, 0.12) - (0.10 if under else 0)
        bend, first = rng.uniform(0.05, 0.30), len(v)
        for j in range(nu + 1):
            u = j / nu
            w = wide / 2 * (0.45 + 0.55 * math.sin(min(1, u / 0.6) * math.pi / 2)) * (1 if u < 0.8 else math.sqrt(max(0.05, 1 - ((u - 0.8) / 0.2) ** 2 * 0.95)))
            for k in range(nv + 1):
                q = k / nv * 2 - 1
                d, h = 0.05 + (long - 0.05) * u, lift * u * r * 2 - bend * u * u * r * 0.7 + 0.010 * math.cos(q * math.pi * 2) * (1 - u * 0.4) + 0.02 * q * q - (0.015 if under else 0)
                v.append((math.cos(a) * d - math.sin(a) * q * w, math.sin(a) * d + math.cos(a) * q * w, h))
                c.append(deep.lerp(white, min(1, 0.35 + u * 1.6)) * (0.93 if under else 1))
        f += [(first + j * (nv + 1) + k, first + j * (nv + 1) + k + 1, first + (j + 1) * (nv + 1) + k + 1, first + (j + 1) * (nv + 1) + k) for j in range(nu) for k in range(nv)]
    out.append(tint(mesh("Petals", v, f, mat), c))
    gold = Mat("Pollen", "#e0a01c", "Matte", 0.8).mottle(0.18, 30)
    out.append(lathe([(a * s, b * s) for a, b in ((0.105, -0.02), (0.112, 0.012), (0.09, 0.042), (0.05, 0.058), (0, 0.062))], gold, sides=28))
    dots = []
    for i in range(250):
        q = math.sqrt((i + 0.5) / 250) * 0.112
        dots.append(((q * s * math.cos(i * 2.39996), q * s * math.sin(i * 2.39996), (0.062 - 4.2 * q * q) * s), 0.0085))
    out.append(bits(dots, Mat("Florets", "#edb62c", "Matte", 0.75).mottle(0.25, 25), "Florets"))
    green = Mat("Stem", "#6d8f3e", "Satin", 0.5).mottle(0.12, 8)
    out.append(lathe([(a * s, b * s) for a, b in ((0.012, -0.10), (0.05, -0.075), (0.085, -0.04), (0.10, -0.012))], green, sides=20))
    return out


def flower_glass():
    """CARD: two ox-eye daisies, 4 and 4.4 cm across, in a tumbler of water of 6.6 x 9 cm; 17 cm high in all."""
    rng = random.Random(5)
    clear = glass("#ffffff", ior=1.10, coat=1.0)  # A real 1.5 would need more bounces than the camera has, and turn black.
    out = [lathe([(0, 0), (0.510, 0), (0.545, 0.012), (0.560, 0.045), (0.660, 1.765), (0.660, 1.785), (0.646, 1.800), (0.633, 1.787), (0.628, 1.765), (0.530, 0.115), (0.505, 0.078), (0, 0.068)], clear, sides=72, name="Tumbler"),
           lathe([(0, 0.069), (0.504, 0.079), (0.5295, 0.116), (0.586, 1.08), (0.5885, 1.115), (0.574, 1.090), (0, 1.085)], glass("#fcfffd", ior=1.13, coat=0.6), sides=72, name="Water")]
    petal = Mat("Petal", "#ffffff", "Satin", 0.55)
    petal.paint(tinted(petal))
    petal.b.inputs["Subsurface Weight"].default_value = 0.25
    petal.b.inputs["Subsurface Radius"].default_value = (0.06, 0.06, 0.04)
    green = Mat("Stem", "#6d8f3e", "Satin", 0.5).mottle(0.12, 8)
    for (x, y, z), foot, tilt, turn, size in (((-0.28, -0.06, 3.02), (0.27, 0.08, 0.14), 52, -14, 0.44), ((0.38, 0.05, 2.52), (-0.25, -0.03, 0.14), 58, 20, 0.40)):
        head = _daisy(petal, rng, size)
        out += at(head, x, y, z, turn, tilt)
        back = Matrix.Rotation(math.radians(turn), 3, "Z") @ Matrix.Rotation(math.radians(tilt), 3, "X") @ Vector((0, 0, -1))
        a, d = Vector((x, y, z)) + back * 0.09, Vector(foot)
        b, c = a + back * 0.16 + Vector((0, 0, -0.18)), d.lerp(a, 0.5)
        out.append(tubes([[(1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d for t in np.linspace(0, 1, 40)]], 0.018, green, 10, name="Stem"))
    return out


def marble(color="#2f7fb8"):
    """CARD: a glass marble, 0.32 across, with a twisted ribbon of colour inside."""
    r = 0.16
    v = [(r * math.sin(q) , 0, r - r * math.cos(q)) for q in np.linspace(0, math.pi, 33)]
    out = [lathe([(x, z) for x, _, z in v], glass("#f2fbf8", ior=1.5), sides=64, name="Marble")]
    paint = Mat("Ribbon" + color, color, "Satin", 0.4).mottle(0.15, 20)
    paint2 = Mat("RibbonWhite", "#f6f1e4", "Satin", 0.4)
    for k, m in enumerate((paint, paint2, paint)):
        p, f, n = [], [], 28
        for i in range(n + 1):
            t = i / n * 2 - 1
            a, w = k * math.pi / 3 + t * 1.9, 0.105 * math.sqrt(max(0, 1 - t * t))
            p += [(math.cos(a) * w * s, math.sin(a) * w * s, t * 0.125) for s in (-1, -0.33, 0.33, 1)]
            if i:
                f += [(4 * i - 4 + j, 4 * i - 3 + j, 4 * i + 1 + j, 4 * i + j) for j in range(3)]
        out += at([mesh("Ribbon", p, f, m)], 0, 0, r, turn=25, tilt=38, roll=24)
    return out
