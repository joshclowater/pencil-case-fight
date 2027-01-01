"""The varnished oak desk of zones 1 and 5, and what stands behind the boss: the pencil case and the sign. Runs inside Blender,
on top of real.py. One unit is five centimetres."""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import kit
from kit import Mat, mesh, move, srgb, wire
from real import cached, card, cm, paper, painted, shade, veneer, soft_box, steel, _image, _mean

STAVES = (0.06, 0.17, 0.29, 0.44, 0.58, 0.71, 0.86)  # Where good boards lie in the photograph.


# ---- the desk ----------------------------------------------------------------------------------------------------------

@cached
def _wear():
    """A picture of twelve by twelve units with the scratches and dings of many school years. Red: scratches, green: dings."""
    n, k = 2048, 2048 / 12
    a, r = np.zeros((n, n, 4), np.float32), np.random.default_rng(5)
    a[..., 3] = 1
    for i in range(170):
        x, y, t = *r.uniform(0, n, 2), r.normal(0.5, 0.5) if i % 3 else r.uniform(0, math.pi)
        long, bend, deep, thin = k * r.gamma(2.0, 0.32), r.normal(0, 0.25), r.uniform(0.15, 1) ** 1.6, r.uniform(0.55, 1.1)
        for s in np.linspace(0, 1, max(8, int(long))):
            q = t + bend * s
            px, py = x + math.cos(q) * long * s, y + math.sin(q) * long * s
            c = deep * math.sin(math.pi * min(1, s * 1.05)) ** 0.5 * (0.6 + 0.4 * math.sin(s * 23 + i))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    u, v = int(px) + dx, int(py) + dy
                    f = c * math.exp(-((u + 0.5 - px) ** 2 + (v + 0.5 - py) ** 2) / thin)
                    a[v % n, u % n, 0] = max(a[v % n, u % n, 0], f)
    for i in range(70):
        x, y, w, h, t = *r.integers(30, n - 30, 2), *(k * r.uniform(0.008, 0.035, 2)), r.uniform(0, 3.1)
        v, u = np.mgrid[y - 20:y + 20, x - 20:x + 20]
        p, q = (u - x) * math.cos(t) + (v - y) * math.sin(t), (v - y) * math.cos(t) - (u - x) * math.sin(t)
        a[y - 20:y + 20, x - 20:x + 20, 1] = np.maximum(a[y - 20:y + 20, x - 20:x + 20, 1], r.uniform(0.3, 1) * np.exp(-(p / w) ** 2 - (q / h) ** 2))
    im = bpy.data.images.new("Wear", n, n, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(a.ravel())
    im.pack()
    return type("Wear", (), {"m": im})  # cached() looks at .m to see whether it still lives.


TONES = {  # The dark lines, the wood, its light parts, and how much one board differs from the next.
    "honey": ("#6a4122", "#9a6640", "#b08258", 0.07),
    "oak": ("#6c4426", "#a2734a", "#b78a60", 0.06),
}


def _board(x0, x1, rng, tone, around=False):
    """One varnished board, its grain along Y: a photograph of an oak board for the large figure, one of open pores over it."""
    dark, mid, light, differ = TONES[tone]
    m = Mat("Board", mid, "Satin", 0.4)
    k = lambda op, a, b, clamp=False: _math(m, op, a, b, clamp)
    c = m.node("ShaderNodeTexCoord")
    sep = m.node("ShaderNodeSeparateXYZ")
    m.link(c.outputs["Object"], sep.inputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    if around:
        x = k("SUBTRACT", x, sep.outputs[2])  # The wood goes on around the edge.

    def photo(name, u, v, kind="color"):
        at = m.node("ShaderNodeCombineXYZ")
        m.link(u, at.inputs[0]); m.link(v, at.inputs[1])
        t = m.node("ShaderNodeTexImage", interpolation="Cubic")
        t.image = _image(name, kind) if isinstance(name, str) else name
        m.link(at.outputs[0], t.inputs[0])
        return t.outputs[0]

    def grey(color, mean):
        g = m.node("ShaderNodeRGBToBW")
        m.link(color, g.inputs[0])
        return k("DIVIDE", g.outputs[0], mean)

    bw = lambda name: float(np.dot(_mean(name), (0.2126, 0.7152, 0.0722)))
    # A photograph of real oak boards at its real size: 24 units of our world are 120 cm of theirs. The grain lies on its side in it.
    s = 1 / 24.0
    pu, pv = k("ADD", k("MULTIPLY", y, s * rng.choice((-1, 1))), rng.random()), k("ADD", k("MULTIPLY", x, s), rng.choice(STAVES) + rng.uniform(-0.01, 0.01))
    scan = photo("oak_wood_planks_8k", pu, pv)
    fine = grey(photo("oak_wood_planks_8k", pu, pv, "height"), 0.5)
    own, warm = rng.uniform(1 - differ, 1 + differ), rng.uniform(-0.03, 0.03)
    tint = lambda h: "#%02x%02x%02x" % tuple(int(max(0, min(255, 255 * q))) for q in (int(h[1:3], 16) / 255 * own * (1 + warm), int(h[3:5], 16) / 255 * own, int(h[5:7], 16) / 255 * own * (1 - warm)))
    rel = m.node("ShaderNodeVectorMath", operation="DIVIDE")
    rel.inputs[1].default_value = tuple(float(q) for q in _mean("oak_wood_planks_8k"))
    m.link(scan, rel.inputs[0])
    deep = m.node("ShaderNodeGamma")
    deep.inputs[1].default_value = 1.15
    m.link(rel.outputs[0], deep.inputs[0])
    to = m.node("ShaderNodeVectorMath", operation="MULTIPLY")
    to.inputs[1].default_value = srgb(tint(mid))
    m.link(deep.outputs[0], to.inputs[0])
    # Large soft stains, as years of sun, elbows and spilled juice leave them.
    cloud = k("ADD", k("MULTIPLY", m.noise((1, 0.45, 1), 0.55, 4, 0.55), 0.55), 0.725)
    paint = _mix(m, 1.0, to.outputs[0], _grey(m, cloud), "MULTIPLY")
    # Wear.
    w = m.node("ShaderNodeSeparateColor")
    m.link(photo(_wear().m, k("ADD", k("MULTIPLY", x, 1 / 12), rng.random()), k("ADD", k("MULTIPLY", y, 1 / 12), rng.random())), w.inputs[0])
    scratch, ding = w.outputs[0], w.outputs[1]
    paint = _mix(m, k("MULTIPLY", scratch, 0.8), paint, tint(shade(light, 0.35)))
    paint = _mix(m, k("MULTIPLY", ding, 0.6), paint, tint(shade(dark, -0.2)))
    # The edges: rubbed light, with dirt and small nicks right at the gap.
    d = k("MINIMUM", k("SUBTRACT", x, x0), k("SUBTRACT", x1, x))
    nick = k("MULTIPLY", k("SUBTRACT", m.noise((1, 1, 1), 5, 6, 0.75), 0.5), 0.16)
    rub, dirt = m.node("ShaderNodeMapRange"), m.node("ShaderNodeMapRange")
    for q, far in ((rub, 0.085), (dirt, 0.032)):
        q.inputs["From Min"].default_value, q.inputs["From Max"].default_value = far, 0.0
        m.link(k("ADD", d, nick), q.inputs[0])
    paint = _mix(m, k("MULTIPLY", rub.outputs[0], 0.35), paint, tint(shade(light, 0.2)))
    paint = _mix(m, k("MULTIPLY", dirt.outputs[0], 0.75), paint, "#4a2a14")
    m.paint(paint)
    # Varnish: smooth, except in the pores, scratches and where hands have been.
    hand = m.noise((1, 0.6, 1), 0.7, 5, 0.65)
    r = k("ADD", k("MULTIPLY", hand, 0.34), 0.17)
    r = k("ADD", r, k("MULTIPLY", scratch, 0.25), True)
    m.link(r, m.b.inputs["Roughness"])
    m.b.inputs["Specular IOR Level"].default_value = 0.36
    m.bump(fine, 0.22, 0.012)
    m.bump(k("SUBTRACT", 1.0, k("ADD", scratch, ding)), 0.35, 0.012)
    return m.bump(m.noise((1, 0.3, 1), 0.9, 2, 0.4), 0.25, 0.05)  # No board stays perfectly flat, so reflections swim a little.


def _grey(m, value):
    n = m.node("ShaderNodeCombineColor")
    for i in range(3):
        m.link(value, n.inputs[i])
    return n.outputs[0]


def _math(m, op, a, b, clamp=False):
    n = m.node("ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, q in enumerate((a, b)):
        if isinstance(q, (int, float)):
            n.inputs[i].default_value = q
        else:
            m.link(q, n.inputs[i])
    return n.outputs[0]


def _mix(m, how, a, b, blend="MIX"):
    n = m.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
    if isinstance(how, (int, float)):
        n.inputs[0].default_value = how
    else:
        m.link(how, n.inputs[0])
    for i, q in ((6, a), (7, b)):
        if isinstance(q, str):
            n.inputs[i].default_value = (*srgb(q), 1)
        else:
            m.link(q, n.inputs[i])
    return n.outputs[2]


def planks(x0, x1, y0=-5.5, y1=6.8, seed=1, tone="honey"):
    """The desk from x0 to x1, its top on Z = 0. Boards of about 4.5 units run away from the player."""
    rng = random.Random(seed)
    n = max(1, round((x1 - x0) / 4.5))
    cuts = [x0] + [x0 + (x1 - x0) * (i + rng.uniform(-0.09, 0.09)) / n for i in range(1, n)] + [x1]
    gap, out = 0.007, []
    for a, b in zip(cuts, cuts[1:]):
        o = soft_box(a + gap, b - gap, y0, y1, -0.6, rng.uniform(-0.008, 0.0), _board(a + gap, b - gap, rng, tone), 0.022, 3, "Plank")
        out.append(o)
    out.append(kit.box(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, -0.62, -0.05, Mat("Gap", "#3a2010"), 0, name="Under"))
    return out


def desk_edge(x, y0, y1, h=0.7):
    """The right end of the desk: a strip of solid oak as thick as the top, glued on from x to x + 0.32, its edges rounded by use."""
    rng = random.Random(9)
    m = _board(x, x + 0.4 + h, rng, "honey", True)
    return [soft_box(x + 0.004, x + 0.32, y0, y1, -h, 0.0, m, 0.075, 5, "Edge")]


# ---- the pencil case ---------------------------------------------------------------------------------------------------

@cached
def _canvas(color="#26515a", chalk=True):
    """Thick teal twill, washed pale on its ridges, with yellow chalk in it."""
    m = Mat("Canvas" + color, color, "Matte", 0.9)
    tone = lambda h, q: h if chalk else shade(color, q)
    c = m.coords((1, 1, 1))
    tex = m.node("ShaderNodeTexImage", projection="BOX", projection_blend=0.1)
    tex.image = _image("denim_fabric_04", "color")
    m.link(m.coords((0.42, 0.42, 0.42)), tex.inputs[0])
    bw = m.node("ShaderNodeRGBToBW")
    m.link(tex.outputs[0], bw.inputs[0])
    mean = float(np.dot(_mean("denim_fabric_04"), (0.2126, 0.7152, 0.0722)))
    k = lambda op, a, b, clamp=False: _math(m, op, a, b, clamp)
    weave = k("DIVIDE", bw.outputs[0], mean)
    wash = m.noise((1, 1, 1), 1.7, 6, 0.65)
    streak = m.noise((3.0, 1, 0.5), 2.4, 5, 0.7)  # The dye runs down in faint streaks.
    t = k("ADD", k("MULTIPLY", weave, 0.55), k("ADD", k("MULTIPLY", wash, 0.55), k("MULTIPLY", streak, 0.35)))
    sep = m.node("ShaderNodeSeparateXYZ")
    m.link(c, sep.inputs[0])
    slant = k("ADD", k("ADD", k("MULTIPLY", sep.outputs[0], 0.62), k("MULTIPLY", sep.outputs[2], 1.0)), k("MULTIPLY", m.noise((1, 1, 1), 3, 2), 0.05))
    twill = k("SINE", k("MULTIPLY", slant, math.tau / 0.030), 0)
    t = k("ADD", t, k("MULTIPLY", twill, 0.085))
    t = k("ADD", t, k("MULTIPLY", k("SUBTRACT", sep.outputs[2], 0.6), 0.16))  # Darker at the foot, where it has been handled.
    paint = m.ramp(k("SUBTRACT", t, 0.49), [(0.10, tone("#16323a", -0.4)), (0.40, color), (0.62, tone("#3c666b", 0.12)), (0.90, tone("#7d9c95", 0.4))])
    rub = m.node("ShaderNodeNewGeometry")
    p = m.node("ShaderNodeMapRange")
    p.inputs["From Min"].default_value, p.inputs["From Max"].default_value = 0.52, 0.66
    m.link(rub.outputs["Pointiness"], p.inputs[0])
    paint = _mix(m, k("MULTIPLY", p.outputs[0], k("MULTIPLY", weave, 0.5)), paint, "#8fb0a4")
    # Chalk: a few places along the front, only on the high threads.
    dust = None
    for x, z, wx, wz, lean, much in ((0.92, 0.42, 0.26, 0.022, 0.42, 2.0), (0.58, 0.34, 0.14, 0.03, 0.25, 1.6), (0.74, 0.25, 0.20, 0.10, 0.0, 0.5), (-1.02, 0.92, 0.10, 0.08, 0.3, 0.55), (1.32, 0.95, 0.18, 0.06, 0.1, 0.35), (-1.55, 0.12, 0.2, 0.06, 0.0, 0.4), (-0.28, 0.20, 0.16, 0.05, 0.1, 0.45)):
        a = k("SUBTRACT", sep.outputs[0], x)
        b = k("SUBTRACT", k("SUBTRACT", sep.outputs[2], z), k("MULTIPLY", a, lean))
        q = k("ADD", k("POWER", k("ABSOLUTE", k("DIVIDE", a, wx), 0), 2.0), k("POWER", k("ABSOLUTE", k("DIVIDE", b, wz), 0), 2.0))
        q = k("MULTIPLY", k("SUBTRACT", 1.0, q, True), much)
        dust = q if dust is None else k("MAXIMUM", dust, q)
    grit = m.node("ShaderNodeMapRange")
    grit.inputs["From Min"].default_value, grit.inputs["From Max"].default_value = 0.50, 0.68
    m.link(m.noise((1, 1, 1), 16, 6, 0.75), grit.inputs[0])
    if chalk:
        paint = _mix(m, k("MULTIPLY", dust, k("MULTIPLY", grit.outputs[0], 0.8)), paint, "#d2b56a")
    m.paint(paint)
    m.b.inputs["Sheen Weight"].default_value = 0.12
    m.bump(weave, 0.6, 0.012)
    m.bump(twill, 0.35, 0.006)
    return m.bump(m.noise((1, 1, 1), 5, 4, 0.6), 0.22, 0.03)


@cached
def _felt(color):
    m = Mat("Felt" + color, color, "Matte", 0.95).mottle(0.09, 9)
    m.b.inputs["Sheen Weight"].default_value = 0.25
    m.bump(m.noise((1, 1, 1), 60, 6, 0.8), 0.5, 0.008)
    return m.bump(m.noise((1, 1, 1), 14, 4, 0.7), 0.25, 0.012)


@cached
def _brass(color="#8f7a58", rough=0.36):
    m = Mat("Brass" + color, color, "Metal", rough)
    n = m.noise((1, 1, 1), 22, 5, 0.7)
    m.paint(m.ramp(n, [(0.3, shade(color, -0.45)), (0.52, color), (0.8, shade(color, 0.25))]))
    return m.bump(n, 0.1, 0.004)


def _bead(a, b, r, mat, out=(0, -1, 0), high=0.6):
    """One stitch: a short plump thread from a to b that dives into the cloth at both ends."""
    a, b, o = Vector(a), Vector(b), Vector(out)
    p = [a - o * r, a.lerp(b, 0.12) + o * r * high * 0.7, a.lerp(b, 0.5) + o * r * high, a.lerp(b, 0.88) + o * r * high * 0.7, b - o * r]
    c = bpy.data.curves.new("Stitch", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", r, 0, 2
    s = c.splines.new("NURBS")
    s.points.add(4)
    for q, w in zip(s.points, p):
        q.co = (*w, 1)
    s.use_endpoint_u, s.order_u = True, 3
    o = bpy.data.objects.new("Stitch", c)
    bpy.context.collection.objects.link(o)
    return kit._finish(kit.to_mesh(o), mat, 0, 1)


def _pouch(n=352):
    """The body as rings of points from the foot to the zip. Returns the rings, and the front and back edge of the zip."""
    from mathutils import noise
    w, d, r = 2.06, 0.66, 0.24
    corner = []  # A rectangle with round corners, once around, starting in the middle of the front.
    for cx, cy, a0 in ((w - r, r - d, -90), (w - r, d - r, 0), (r - w, d - r, 90), (r - w, r - d, 180)):
        corner += [(cx + r * math.cos(math.radians(a0 + 6 * i)), cy + r * math.sin(math.radians(a0 + 6 * i))) for i in range(16)]
    loop = np.array([(0, -d)] + corner + [(0, -d)])
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(loop, axis=0).T))])
    q = np.linspace(0, s[-1], n, endpoint=False)
    base = np.stack([np.interp(q, s, loop[:, i]) for i in (0, 1)], 1)
    rx = 1.99

    def zip_at(x, y):
        e = min(1, abs(x) / w)
        open_ = max(0.0, 1 - e ** 3.2)
        if y < 0:
            return Vector((x / w * rx, -0.23 * open_ * min(1, -y / d), 1.165 - 0.03 * math.cos(x * 1.5) ** 2 - 0.14 * e ** 7))
        return Vector((x / w * rx, 0.23 * open_ * min(1, y / d), 1.285 - 0.26 * e ** 4))
    rings = []
    foot = [(0.0, 0.10), (0.0, 0.045), (0.015, 0.018), (0.05, 0.0)]
    wall = [(z, 0.0) for z in np.linspace(0.10, 0.92, 18)]
    for z, inset in foot + wall:
        ring = []
        for x, y in base:
            f = Vector((x, y))
            out = Vector((x / w * (abs(x) / w) ** 12, y / d * (abs(y) / d) ** 3))
            out = out.normalized() if out.length > 1e-4 else out
            p = f - out * inset
            belly = 0.030 * math.sin(math.pi * min(1, z / 1.07)) - 0.02
            soft = 0.040 * noise.noise((x * 1.3, y * 1.3 + 4, z * 1.7)) + 0.016 * noise.noise((x * 3.6 + 7, y * 3, z * 3.4))
            # The seam of the end panel runs up each corner: a pulled-in line with a plump roll beside it, and pleats from it.
            c = abs(x) - (w - 0.135)
            seam = (-0.034 * math.exp(-(c / 0.020) ** 2) + 0.016 * math.exp(-((c + 0.06) / 0.035) ** 2)) * (1 if y < 0 else 0.4)
            pleat = 0.020 * math.sin(z * 17 + 2 * noise.noise((x, y, z * 2))) * math.exp(-((abs(x) - w + 0.24) / 0.13) ** 2) * (0.4 + z)
            p += out * ((belly + soft + pleat) * min(1, z / 0.12) + seam * min(1, z / 0.06))
            ring.append(Vector((p.x, p.y, z)))
        rings.append(ring)
    top = rings[-1]
    for i in range(1, 13):
        t, ring = i / 12, []
        for (x, y), a in zip(base, top):
            b = zip_at(x, y)
            slump = 0.05 * (abs(x) / w) ** 9
            c = Vector((a.x * 0.985 - (0.03 if a.x > 0 else -0.03) * (abs(x) / w) ** 12, a.y * 0.97, 1.195 - slump) if y < 0 else (a.x * 0.985, a.y * 0.74, 1.13 - slump))
            p = a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t
            p.z -= 0.014 * math.exp(-((t - 0.70) / 0.05) ** 2)  # The seam below the zip.
            p += Vector((0, 0, 0.012 * noise.noise((x * 2.5, y * 3, 9)))) * math.sin(math.pi * t)
            ring.append(p)
        rings.append(ring)
    half = [i for i in range(n)]
    front = sorted([i for i in half if base[i][1] < -0.05], key=lambda i: base[i][0])
    back = sorted([i for i in half if base[i][1] > 0.05], key=lambda i: base[i][0])
    return rings, front, back


def _walk(points, step):
    """Evenly spaced places along a line, each with its direction."""
    p = np.array([tuple(q) for q in points])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    at = np.arange(step / 2, s[-1], step)
    put = lambda a: np.stack([np.interp(a, s, p[:, i]) for i in range(3)], 1)
    a, b = put(at - step * 0.3), put(at + step * 0.3)
    return [(Vector(x), Vector(y - z).normalized()) for x, y, z in zip(put(at), b, a)]


def _star(x, z, r, turn, color, thread, surface, thick=0.013):
    """A felt star sewn on: soft edges, a little uneven, with a running stitch."""
    rng = random.Random(int(r * 1000))
    tips = [(r if i % 2 == 0 else r * 0.53) * rng.uniform(0.97, 1.03) for i in range(10)]
    pts = []
    for i in range(10):
        a, b = [math.pi / 2 + math.pi / 5 * j + math.radians(turn) for j in (i, i + 1)]
        p, q = Vector((math.cos(a) * tips[i], math.sin(a) * tips[i])), Vector((math.cos(b) * tips[(i + 1) % 10], math.sin(b) * tips[(i + 1) % 10]))
        pts += [p.lerp(q, j / 12) for j in range(12)]
    for _ in range(3):  # Scissors do not cut needle-sharp points.
        pts = [(pts[i - 1] + pts[i] * 2 + pts[(i + 1) % len(pts)]) / 4 for i in range(len(pts))]
    n, v, f = len(pts), [], []
    rings = [(1.0, -0.01), (1.004, thick * 0.55), (0.985, thick * 0.9), (0.95, thick * 1.05), (0.86, thick), (0.8, thick * 0.9), (0.72, thick * 1.05), (0.45, thick * 1.1), (0.15, thick * 1.1)]
    for k, (s, t) in enumerate(rings):
        for p in pts:
            qx, qz = x + p.x * s, z + p.y * s
            v.append((qx, surface(qx, qz) - t, qz))
        if k:
            f += [((k - 1) * n + i, (k - 1) * n + (i + 1) % n, k * n + (i + 1) % n, k * n + i) for i in range(n)]
    f.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    out = [mesh("Star", v, f, _felt(color))]
    line = [Vector((x + p.x * 0.80, 0, z + p.y * 0.80)) for p in pts]
    line = [Vector((q.x, surface(q.x, q.z) - thick * 0.93, q.z)) for q in line + line[:1]]
    for p, way in _walk(line, 0.044):
        out.append(_bead(p - way * 0.013, p + way * 0.013, 0.0045, _thread(thread)))
    return out


@cached
def _thread(color):
    return Mat("Thread" + color, color, "Matte", 0.75)


def pencil_case():
    """The treasure: a worn teal pouch 21 x 7 x 6.5 cm, so that a new pencil fits, and its zip stands open. Teeth every 2 mm,
    patches of 4 to 6 cm, a coat button, and six coloured pencils, 0.8 cm thick and 13.6 to 17.5 long, whose points reach 10 cm above the table."""
    rings, front, back = _pouch()
    n, v = len(rings[0]), [tuple(p) for r in rings for p in r]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n)]
    body = mesh("Pouch", v, f + [tuple(range(n))[::-1]], _canvas())
    # Above the seam runs a strip of older blue cloth that carries the zip.
    body.data.materials.append(_canvas("#1a3654", False).m)
    for p in body.data.polygons:
        if p.index >= (len(rings) - 5) * n and p.index < len(f) and p.center.y < 0:
            p.material_index = 1
    # Lining: the zip's edge, folded down into the dark.
    blue = Mat("Lining", "#1f3350", "Matte", 0.95).mottle(0.12, 5)
    rim = rings[-1]
    deep = [[Vector((p.x * s, p.y * s2 + dy * (1 if p.y > 0 else -1) * min(1, abs(p.y) * 8), p.z - dz)) for p in rim] for s, s2, dy, dz in ((1, 1, 0, 0), (0.995, 1.0, 0.02, 0.05), (0.99, 1.1, 0.10, 0.20), (0.98, 1.1, 0.16, 0.42), (0.95, 1.0, 0.14, 0.62))]
    lv = [tuple(p) for r in deep for p in r]
    lf = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(4) for i in range(0, n, 1)]
    out = [body, mesh("Lining", lv, lf + [tuple(range(4 * n, 5 * n))], blue)]
    bpy.context.view_layer.update()
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(v, f)
    surface = lambda x, z: (tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))[0] or Vector((0, -0.66, 0))).y
    # Two rows of brass teeth on a dark tape.
    tape, tooth = Mat("Tape", "#22354a", "Matte", 0.9), _brass("#a08a68", 0.33)
    for ids, side in ((front, -1), (back, 1)):
        edge = [rim[i] + Vector((0, 0, 0.004)) for i in ids]
        out.append(wire([tuple(p) for p in edge[::3]] + [tuple(edge[-1])], 0.014, tape, resolution=2, name="Tape"))
        verts, faces = [], []
        for p, way in _walk(edge, 0.043):
            across = Vector((-way.y, way.x, 0)).normalized() * side
            across = across if across.y * side > 0 else -across
            up = way.cross(across)
            up = up if up.z > 0 else -up
            c = len(verts)
            for h, wide in ((-0.016, 1.0), (0.013, 1.0), (0.021, 0.6)):
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    verts.append(tuple(p + way * a * 0.0145 * wide - across * 0.008 + across * b * 0.026 * wide + up * h))
            faces += [(c + q * 4 + i, c + q * 4 + (i + 1) % 4, c + q * 4 + 4 + (i + 1) % 4, c + q * 4 + 4 + i) for q in (0, 1) for i in range(4)] + [(c + 8, c + 9, c + 10, c + 11)]
        out.append(mesh("Teeth", verts, faces, tooth, 0, 1, smooth=False))
    # Stitches along the seam below the zip and up the corner.
    tan = _thread("#b9a878")
    side = Vector((0, -0.6, 0.8))
    for p, way in _walk([rings[-5][i] for i in front][9:-9], 0.047):
        out.append(_bead(p - way * 0.017 + side * 0.002, p + way * 0.017 + side * 0.002, 0.0062, tan, side))
    # Slider and pull at the right end, hanging over the corner.
    end = rim[front[-1]].lerp(rim[back[-1]], 0.5)
    b = _brass()
    out += move([soft_box(-0.085, 0.07, -0.052, 0.052, 0.0, 0.03, b, 0.012, 2, "Slider"), soft_box(-0.05, 0.05, -0.02, 0.02, 0.028, 0.066, b, 0.012, 2, "Bridge")], (end.x - 0.05, end.y - 0.01, end.z + 0.025), roll=22)
    out += _pull(Vector((end.x + 0.0, end.y - 0.05, end.z + 0.075)), Vector((end.x + 0.33, end.y - 0.17, end.z - 0.42)), b)
    out += _loop(rings, surface)
    out += _star(-1.45, 0.53, 0.315, 7, "#b4842c", "#5e3a18", surface)
    out += _star(-0.76, 0.82, 0.205, -5, "#aa5a68", "#6a2c38", surface)
    out += _star(0.20, 0.52, 0.235, -7, "#a89f93", "#5f5650", surface)
    out += _star(0.84, 0.83, 0.195, 11, "#64879a", "#2c4454", surface)
    out += _star(1.47, 0.49, 0.270, 4, "#a8623c", "#5c2c18", surface)
    out += _button(-0.44, 0.40, surface)
    # The pencils lean in the open zip. x, y: where each comes up through it; out: how much of it looks out. The rest is really in the pouch.
    for color, lead, long, x, y, up, turn, out_, twist in PENCILS:
        one = move(_coloured(color, cm(long), lead), (0, 0, -cm(0.4) * math.sqrt(0.75)))  # Around its own axis.
        move(one, tilt=twist)
        a, b = math.radians(up), math.radians(turn)
        way = Vector((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)))
        out += move(one, Vector((x, y, 1.20)) + way * (out_ - cm(long) / 2), roll=-up, turn=turn)
    return out


PENCILS = (  # Paint, lead, length in cm, x, y, steepness, turn, how far out, twist. Worked out so that none goes
    # through another or through the cloth. Some have been sharpened more often than others.
    ("#a2534f", "#a03e46", 17.5, 0.149, -0.095, 28.7, -5.5, 1.27, 0),
    ("#9c5e1f", "#a8571c", 17.5, 0.331, 0.096, 31.7, -1.2, 1.51, 14),
    ("#1b6663", "#1b4c48", 17.2, 0.581, -0.131, 29.2, 1.5, 1.26, 32),
    ("#3f6a92", "#2c4f7c", 16.4, 0.915, 0.109, 32.0, 0.3, 1.26, 8),
    ("#b08a2c", "#b08420", 17.5, 1.071, -0.110, 25.2, -2.6, 1.00, 21),
    ("#5d7c3c", "#3f662c", 13.6, -0.335, 0.087, 31.5, 4.8, 1.00, 40))


def _button(x, z, surface):
    """A wooden button from a coat, 1.5 cm wide, that a child has sewn on with red wool."""
    m = Mat("Button", "#b08a5a", "Satin", 0.45)
    m.paint(m.ramp(m.noise((1, 1, 6), 9, 5, 0.6), [(0.3, "#8a6238"), (0.55, "#b08a5a"), (0.8, "#c6a473")]))
    y = surface(x, z)
    out = [kit.lathe([(0, 0), (0.142, 0), (0.150, 0.010), (0.150, 0.026), (0.138, 0.036), (0.122, 0.034), (0.108, 0.025), (0, 0.025)], m, sides=48)]
    holes = [(a * 0.034, b * 0.034) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    out += [move(kit.lathe([(0, 0), (0.014, 0), (0.014, 0.0265), (0, 0.0265)], Mat("Hole", "#3a2617", "Matte", 0.9), sides=16), (*h, 0)) for h in holes]
    wool = _thread("#9a3a3a")
    for i, (p, q) in enumerate(((holes[0], holes[2]), (holes[1], holes[3]), (holes[0], holes[2]))):
        slip = (i == 2) * 0.012
        out.append(_bead((p[0] + slip, p[1] - slip, 0.027 + 0.008 * (i > 0)), (q[0] + slip, q[1] - slip, 0.027 + 0.008 * (i > 0)), 0.0085, wool, (0, 0, 1), 1.1))
    return move(out, (x, y - 0.004, z), tilt=90, roll=12)


def _coloured(color, long, tip):
    """A six-sided coloured pencil, 8 mm thick. The painted edge has the arches that a sharpener cuts."""
    d, n, flat = cm(0.8), 72, math.sqrt(0.75)
    r, end, slope = d / 2, long / 2, 0.24
    turn = [i / n * math.tau for i in range(n)]
    six = [r * flat / math.cos((t % (math.pi / 3)) - math.pi / 6) for t in turn]
    six = [min(q, r * 0.985) for q in six]  # Edges are a little round.
    ring = lambda q, x: [(x(i) if callable(x) else x, math.cos(t) * q(i), r * flat + math.sin(t) * q(i)) for i, t in enumerate(turn)]
    cut = lambda i: end - six[i] / slope
    lead = 0.026
    sides = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)]
    body = ring(lambda i: six[i], -long / 2) + ring(lambda i: six[i], cut) + ring(lambda i: six[i] - 0.004, lambda i: cut(i) + 0.001)
    wood = ring(lambda i: six[i] - 0.003, cut) + ring(lambda i: lead, end - lead / slope)
    core = ring(lambda i: lead, end - lead / slope) + ring(lambda i: 0.006, end - 0.018) + ring(lambda i: 0.0005, end - 0.012)
    return [mesh("Shaft", body, sides[:2 * n] + [tuple(range(n))], painted(color, 0.5), smooth=False), mesh("Wood", wood, sides[:n], veneer("#cfa478", 0, 0.9, contrast=0.8)),
            mesh("Lead", core, sides[:2 * n], Mat("Lead" + tip, tip, "Satin", 0.5).mottle(0.1, 20))]


def _pull(a, b, mat):
    """The tongue of the zip from a to b: a flat ring at its top, wider and dished further down."""
    way = (b - a).normalized()
    long = (b - a).length
    out = Vector((0.45, -0.8, 0.35))
    out = (out - way * out.dot(way)).normalized()
    side = way.cross(out)
    half = lambda t: 0.026 + 0.022 * min(1, t * 1.6) if t < 0.93 else 0.048 * math.sqrt(max(0.05, 1 - ((t - 0.93) / 0.075) ** 2))
    v, f, n = [], [], 26
    for i in range(n + 1):
        t = i / n
        w = half(t)
        c = a + way * long * t
        for q, h in ((-1, -0.008), (-1, 0.010), (-0.68, 0.014), (-0.55, 0.004), (0.55, 0.004), (0.68, 0.014), (1, 0.010), (1, -0.008)):
            v.append(tuple(c + side * w * q + out * h))
        if i:
            f += [((i - 1) * 8 + j, (i - 1) * 8 + (j + 1) % 8, i * 8 + (j + 1) % 8, i * 8 + j) for j in range(8)]
    f += [tuple(range(8)), tuple(range(n * 8, n * 8 + 8))]
    return [mesh("Pull", v, f, mat, 0.003, 1), wire([tuple(a - way * 0.05 + side * 0.035), tuple(a - way * 0.075), tuple(a - way * 0.05 - side * 0.035), tuple(a + way * 0.02 - side * 0.02), tuple(a + way * 0.02 + side * 0.02)], 0.009, mat, closed=True)]


def _loop(rings, surface):
    """A folded leather tab sewn into the left end."""
    m = Mat("Leather", "#a8794c", "Satin", 0.6)
    n = m.noise((1, 1, 1), 12, 5, 0.7)
    m.paint(m.ramp(n, [(0.3, "#7d5330"), (0.55, "#a8794c"), (0.8, "#c49a6c")]))
    m.bump(m.noise((1, 1, 1), 45, 4, 0.7), 0.3, 0.006)
    path = [(0.06, -0.035), (-0.05, -0.045), (-0.16, -0.055), (-0.235, -0.03), (-0.25, 0.012), (-0.21, 0.045), (-0.12, 0.042), (-0.03, 0.03), (0.06, 0.02)]
    v, f = [], []
    for i, (x, z) in enumerate(path):
        for y in (-0.13, -0.127, 0.127, 0.13):
            v.append((x, y, z))
        if i:
            f += [((i - 1) * 4 + j, (i - 1) * 4 + j + 1, i * 4 + j + 1, i * 4 + j) for j in range(3)]
    o = mesh("Tab", v, f, m)
    t = o.modifiers.new("Thick", "SOLIDIFY")
    t.thickness = 0.022
    o.modifiers.new("Round", "SUBSURF").levels = 2
    o.modifiers["Round"].render_levels = 2
    return move([o], (-2.045, -0.13, 0.91), turn=24, tilt=38, roll=28)


# ---- the sign ----------------------------------------------------------------------------------------------------------

def boss_sign():
    """A folded index card standing like a tent, 2.4 wide and 2.2 high with its binder clip. The writing comes from drawings_walls.py."""
    w, high, lean, thick = 2.36, 1.95, 0.30, 0.016
    m = Mat("Sign", "#ffffff", "Matte", 0.85)
    t = m.node("ShaderNodeTexImage", extension="EXTEND")
    t.image = bpy.data.images.load(str(Path(__file__).resolve().parent / "drawings/walls/sign.jpg"), check_existing=True)
    uvs = m.node("ShaderNodeUVMap", uv_map="UV")
    m.link(uvs.outputs[0], t.inputs[0])
    m.paint(_mix(m, 1.0, t.outputs[0], "#e9e2d2", "MULTIPLY"))
    m.bump(m.noise((1, 1, 1), 60, 4, 0.6), 0.12, 0.004)
    nx, nz, out = 40, 32, []
    for side in (-1, 1):  # The front leaf bows a little and one corner curls; the back one holds it up.
        v, uv = [], []
        for i in range(nx + 1):
            for j in range(nz + 1):
                a, b = i / nx, j / nz
                x, z = (a - 0.5) * w, b * high
                y = side * lean * (1 - b) + 0.03 * math.sin(math.pi * a) * math.sin(math.pi * b) * side
                if side < 0:
                    y -= 0.16 * max(0, a - 0.72) ** 2 / 0.08 * max(0, 0.42 - b) / 0.42 + 0.012 * math.sin(a * 9 + b * 4)
                    z += 0.05 * max(0, a - 0.8) / 0.2 * max(0, 0.25 - b) / 0.25
                r = 0.07  # Round corners at the foot.
                d = w / 2 - abs(x)
                if d < r and z < r:
                    z = max(z, r - math.sqrt(max(0, r * r - (r - d) ** 2)))
                v.append((x + 0.012 * side, y, z))
                uv.append((a, b))
        n = nz + 1
        o = mesh("Leaf", v, [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(nx) for j in range(nz)], m if side < 0 else paper("#e3dbc8"))
        layer = o.data.uv_layers.new(name="UV")
        for l in o.data.loops:
            layer.data[l.index].uv = uv[l.vertex_index]
        o.modifiers.new("Thick", "SOLIDIFY").thickness = thick
        o.modifiers.new("Crisp", "EDGE_SPLIT").split_angle = math.radians(35)
        out.append(o)
    out.append(wire([(-w / 2 + 0.012, 0, high), (0, 0, high + 0.004), (w / 2 - 0.012, 0, high)], 0.017, paper("#ddd3bd"), resolution=2, name="Fold"))
    # The clip: a folded prism of black steel, and two wire handles, one lying on the card and one standing up.
    black = Mat("Clip", "#1d1c20", "Gloss", 0.28)
    black.bump(black.noise((1, 1, 1), 40, 3), 0.05, 0.003)
    c, a, b = 0.30, 0.115, 0.36
    prof = [(-0.078, -b), (-0.084, -b + 0.012), (-a, -0.02), (-a + 0.012, 0.0), (a - 0.012, 0.0), (a, -0.02), (0.084, -b + 0.012), (0.078, -b)]
    k = len(prof)
    v = [(x, y, z + high + 0.06) for x in (-c, c) for y, z in prof]
    shell = mesh("Clip", v, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], black, 0, smooth=False)
    shell.modifiers.new("Thick", "SOLIDIFY").thickness = 0.014
    e = shell.modifiers.new("Bevel", "BEVEL")
    e.width, e.segments = 0.005, 2
    chrome = steel("#cfccc6", 0.18)
    lip = [wire([(x, -0.080, high + 0.06 - b), (x + 0.001, -0.092, high + 0.052 - b)], 0.012, black) for x in (-0.2, 0.2)]
    roll = [kit.cylinder(0.022, x0, x1, black, (-0.086, high + 0.06 - b), 16, None, 0, "X") for x0, x1 in ((-c, -0.17), (0.17, c))]
    handle = lambda y, z, s: [(-0.17, 0, 0), (-0.13, 0, 0.0), (-0.125, y * 0.2, z * 0.18), (-0.085, y * 0.6, z * 0.62), (-0.125, y * 0.93, z * 0.93), (-0.06, y, z), (0.06, y, z), (0.125, y * 0.93, z * 0.93), (0.085, y * 0.6, z * 0.62), (0.125, y * 0.2, z * 0.18), (0.13, 0, 0), (0.17, 0, 0)]
    front = move([wire(handle(-0.10, 0.52, 1), 0.015, chrome)], (0, -0.092, high + 0.06 - b))
    back = move([wire(handle(0.06, 0.52, 1), 0.015, chrome)], (0, 0.092, high + 0.06 - b))
    return out + [shell] + lip + roll + move(front + back, (0, 0, 0))
