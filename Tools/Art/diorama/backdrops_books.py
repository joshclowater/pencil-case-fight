"""The far walls of the desk (zone 1) and the throne (zone 5): windows across the room, and a giant drawing pad standing on oak.
spread() also makes the notebooks that level.py puts on the desk.

Run drawings_walls.py first, then: blender -b --factory-startup -P backdrops_books.py -- Desk|Throne [--share 0.4] [--samples 16]
[--folder somewhere]. Without these it renders the final pictures into Art/Diorama/Backdrops, in the light of light.py. The camera looks down by 30 degrees without
perspective. A picture is W units wide and 12.5 high, and the line Z = 0, Y = 0 runs 3.5 units above its lower edge.
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit
import light
import shoot as film
import things_boss
from real import shade, veneer

DRAWINGS = Path(__file__).resolve().parent / "drawings/walls"
HIGH, LINE, PPU, WIDEST = 12.5, 3.5, 100, 4096
PITCH = 0.254  # Wire bindings of this size have a pair of loops every half inch.


# ---- materials ---------------------------------------------------------------------------------------------------------

def picture(m, name):
    """A drawing as a colour, by the UV map."""
    i = m.node("ShaderNodeTexImage")
    i.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    i.extension = "MIRROR"  # Where a page is a little larger than its drawing, the crayon goes on as crayon.
    return i.outputs["Color"]


def paper(name, drawing, tint="#f4f1e8"):
    """A page: the drawing, a little cloudiness, and the tooth of the paper."""
    m = kit.Mat(name, "#ffffff", "Matte", 0.92)
    mix = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mix.inputs["Factor"].default_value = 1
    m.link(picture(m, drawing), mix.inputs["A"])
    r = m.ramp(m.noise((1, 1, 1), 0.5, 3), [(0.3, tint), (0.7, shade(tint, 0.5))])
    m.link(r, mix.inputs["B"])
    m.paint(mix.outputs["Result"])
    m.bump(m.noise((1, 1, 1), 28, 4, 0.7), 0.16, 0.02)
    return m


def shine(name, drawing, x0, x1, y, z0, z1, u=(0, 1), v=(0, 1), strength=1.0):
    """A blurred photograph, standing far behind. It shines by itself. u and v: which part of it is seen."""
    m = kit.Mat(name, "#000000")
    e = m.node("ShaderNodeEmission", Strength=strength)
    m.link(picture(m, drawing), e.inputs["Color"])
    m.link(e.outputs[0], next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    o = kit.mesh(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], m, 0, smooth=False)
    uv = o.data.uv_layers.new(name="UV")
    for l in o.data.loops:
        p = o.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = (u[0] if p.x < (x0 + x1) / 2 else u[1], v[0] if p.z < (z0 + z1) / 2 else v[1])
    o.visible_shadow = False
    return o


# ---- shapes ------------------------------------------------------------------------------------------------------------

def sheet(x0, x1, high, y, mat, r=0.35, round_left=False, round_right=False, low=0.0, wave=0.03, curl=0.0, thick=0.015, seed=0, u=None, name="Sheet"):
    """A standing sheet with round lower corners. curl: how far the free lower corner comes forward.
    u: the x that the left and right edges of the drawing would have."""
    nx, nz = max(24, int((x1 - x0) * 8)), 60
    k = random.Random(seed)
    p1, p2 = k.random() * 6, k.random() * 6
    # More columns near a round corner, or it would look cut with scissors.
    xs = sorted({x0 + (x1 - x0) * i / nx for i in range(nx + 1)} | ({x0 + r * (1 - math.cos(i / 10 * math.pi / 2)) for i in range(11)} if round_left else set()) | ({x1 - r * (1 - math.cos(i / 10 * math.pi / 2)) for i in range(11)} if round_right else set()))
    v, uv = [], []
    u0, u1 = u or (x0, x1)
    for x in xs:
        d = min(x - x0 if round_left else 9, x1 - x if round_right else 9)
        z0 = low + (r - math.sqrt(max(0, r * r - (r - d) ** 2)) if d < r else 0)
        for j in range(nz + 1):
            z = z0 + (high - z0) * (j / nz) ** 1.4
            bend = wave * (math.sin(x * 0.7 + p1 + z * 0.12) + 0.5 * math.sin(x * 1.7 + p2 - z * 0.3))
            side = max(0, 1 - (x - x0) / 3.5) if round_left else max(0, 1 - (x1 - x) / 3.5) if round_right else 0
            bend += curl * side ** 2 * max(0, 1 - z / 5) ** 2
            v.append((x, y - bend, z))
            uv.append(((x - u0) / (u1 - u0), z / 11.6))
    n = nz + 1
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(len(xs) - 1) for j in range(nz)]
    o = kit.mesh(name, v, f, mat)
    layer = o.data.uv_layers.new(name="UV")
    for l in o.data.loops:
        layer.data[l.index].uv = uv[l.vertex_index]
    s = o.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = thick, 0
    return o


def copies(o, places):
    """The same mesh again and again, so that a long binding costs nothing."""
    for p in places:
        c = o.copy()
        c.location = p
        bpy.context.collection.objects.link(c)
    bpy.data.objects.remove(o)


def arch(half, deep, thick, mat, y=0.0, back=0.12):
    """One wire that comes out of a hole at -half, over the front, and into the one at +half."""
    p = [(-half, y + back, 0)] + [(-half * math.cos(i / 12 * math.pi), y - deep * math.sin(i / 12 * math.pi) ** 0.8, 0.0) for i in range(13)] + [(half, y + back, 0)]
    return kit.wire(p, thick, mat, resolution=2)  # Coarse, for it is only a few pixels thin and there are ninety of them.


def hole(w, h, mat):
    """A punched hole: a dark, slightly sunken-looking patch with round corners, drawn just in front of the page."""
    r, v = min(w, h) * 0.35, []
    for cx, cz, a in ((w / 2 - r, h / 2 - r, 0), (r - w / 2, h / 2 - r, 90), (r - w / 2, r - h / 2, 180), (w / 2 - r, r - h / 2, 270)):
        v += [(cx + r * math.cos(math.radians(a + 15 * i)), 0, cz + r * math.sin(math.radians(a + 15 * i))) for i in range(7)]
    return kit.mesh("Hole", v, [tuple(range(len(v)))], mat, 0, smooth=False)


def spread(x0, x1, left, right, mats, seed):
    """An open drawing pad standing on the desk, each page 50 by 58 cm: covers of 2.5 mm, a few loose sheets, two drawn pages and the wire
    between them, in loops of 3 cm, as flip charts have it."""
    board, plain, steel, dark = mats
    mid, high = (x0 + x1) / 2, 11.8
    lip, gap = 0.06, 0.2
    k = random.Random(seed)
    for a, b, l in ((x0, mid - 0.1, True), (mid + 0.1, x1, False)):
        o = sheet(a, b, high, 0.2, board, 0.40, l, not l, wave=0.0, thick=0.05, seed=seed)
        w = o.modifiers.new("Edge", "BEVEL")
        w.width, w.segments, w.limit_method = 0.012, 2, "ANGLE"
    for a, b, l, drawing in ((x0 + lip, mid - gap, True, left), (mid + gap, x1 - lip, False, right)):
        for i in range(4):  # Sheets that peep out from under the top one.
            s = k.uniform(0.0, 0.02)
            sheet(a + (s if l else 0), b - (0 if l else s), high - 0.1, 0.11 - i * 0.025, plain, 0.38, l, not l, low=0.035 + k.uniform(0, 0.035), wave=0.006, seed=seed + i)
        o = (0.02 if l else 0.0, 0.02 if not l else 0.0)
        # The drawing does not go by the edges of its page: the heroes of the opening scene stand on its hills, at places in the world (HeroesAt in IntroView.cs).
        u = (x0 + 0.17, mid - 0.3) if l else (mid + 0.3, x1 - 0.17)
        sheet(a + o[0], b - o[1], high - 0.12, 0.0, paper("Page " + drawing, drawing), 0.38, l, not l, low=0.07, wave=0.012, curl=0.16, seed=seed + 9, u=u)
    kit.box(mid - 0.16, mid + 0.16, 0.23, 0.3, 0, high, kit.Mat("Gap", "#6b5138", "Matte"), 0.02)
    zs = [0.3 + i * PITCH for i in range(45)]
    copies(arch(0.31, 0.24, 0.013, steel, -0.02), [(mid, 0, z + d) for z in zs for d in (-0.03, 0.03)])
    copies(hole(0.11, 0.11, dark), [(mid + s * 0.31, -0.045, z) for z in zs for s in (-1, 1)])


def side_wire(x, high, steel, dark):
    """The wire on the left edge of the big pad: loops of 3 cm around the edge, seen from the front."""
    zs = [0.3 + i * PITCH for i in range(int((high - 0.5) / PITCH))]
    p = [(0.22, 0.16, 0.0), (0.22, -0.06, 0), (0.11, -0.16, 0.01), (-0.13, -0.19, 0.03), (-0.33, -0.11, 0.04), (-0.38, 0.06, 0.05), (-0.26, 0.24, 0.05), (0, 0.27, 0.04)]
    copies(kit.wire(p, 0.014, steel, resolution=5), [(x, 0, z + d) for z in zs for d in (-0.03, 0.03)])
    copies(hole(0.11, 0.13, dark), [(x + 0.22, -0.05, z) for z in zs])


# ---- light and camera --------------------------------------------------------------------------------------------------

def lights(start, wide, back=0.0, up=0.0):
    """The light of the classroom: its row of windows, moved to where this picture begins in the world.
    back, up: how deep in the level and how high above its zero this picture's own zero lies. Then the light on the table meets the light in front.

    All shades slide back along the sunlight into one plane in front of everything, or those on the right would stand in the room."""
    light.sun()
    light.glow()
    row = (light.WINDOWS[0] - light.CELL,) + light.WINDOWS + (light.WINDOWS[-1] + light.CELL,)
    for x in row:
        if start - light.CELL < x < start + wide + light.CELL:
            at = Vector((x - start - wide / 2, 1.5 - back, -up))
            kit.move(light.frame(at), light.SUN * (46 - 60 - light.SUN.dot(at)))


def photograph(name, wide, share, samples, folder):
    """Renders the picture as the game expects it and returns its pixels. share: 0.5 is half size, for a quick look."""
    s = bpy.context.scene
    c = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    s.collection.objects.link(c)
    c.data.type, c.data.sensor_fit, c.data.ortho_scale = "ORTHO", "HORIZONTAL", wide
    c.data.clip_end = 400
    a = math.radians(30)
    c.rotation_euler = (math.radians(60), 0, 0)
    up, back = Vector((0, math.sin(a), math.cos(a))), Vector((0, -math.cos(a), math.sin(a)))
    c.location = back * 60 + up * (HIGH / 2 - LINE)
    c.data.dof.use_dof, c.data.dof.focus_distance, c.data.dof.aperture_fstop = True, 58.5, APERTURE
    s.camera = c
    w = int(min(WIDEST, wide * PPU) * share)
    h = round(w * HIGH / wide)
    s.render.resolution_x, s.render.resolution_y = w, h
    s.cycles.samples, s.cycles.max_bounces, s.cycles.transparent_max_bounces = samples, 5, 12
    s.cycles.sample_clamp_indirect = 6
    s.render.image_settings.file_format, s.render.image_settings.color_depth = "OPEN_EXR", "16"
    s.render.filter_size = 1.2
    s.render.filepath = str(Path(folder) / (name + ".exr"))
    bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(s.render.filepath)
    p = np.empty(w * h * 4, np.float32)
    i.pixels.foreach_get(p)
    return film.develop(halo(p.reshape(h, w, 4)[..., :3], w / wide))


def halo(a, unit):
    """Very bright places spill a little light over their surroundings, as in every lens."""
    k = max(1, int(unit / 8))
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    b = np.maximum(a[:h, :w] - 0.9, 0).reshape(h // k, k, w // k, k, 3).mean((1, 3))
    out = 0
    for size, much in ((3, 0.10), (9, 0.10), (22, 0.08)):
        g = np.exp(-(np.arange(-3 * size, 3 * size + 1) / size) ** 2 / 2)
        g /= g.sum()
        c = np.pad(b, ((3 * size,) * 2, (3 * size,) * 2, (0, 0)), "edge")
        c = np.apply_along_axis(np.convolve, 0, c, g, "valid")
        out = out + much * np.apply_along_axis(np.convolve, 1, c, g, "valid")
    y = np.clip((np.arange(a.shape[0]) + 0.5) / k - 0.5, 0, out.shape[0] - 1)
    x = np.clip((np.arange(a.shape[1]) + 0.5) / k - 0.5, 0, out.shape[1] - 1)
    y0, x0 = np.minimum(y.astype(int), out.shape[0] - 2), np.minimum(x.astype(int), out.shape[1] - 2)
    fy, fx = (y - y0)[:, None, None], (x - x0)[None, :, None]
    row = lambda i: out[i][:, x0] * (1 - fx) + out[i][:, x0 + 1] * fx
    return a + (row(y0) * (1 - fy) + row(y0 + 1) * fy).astype(np.float32)


APERTURE = 0.55
FAR = {"Desk": 5}  # What is really far away is soft before the game's lens adds its share. In pixels.


def blur(a, size):
    r = int(size * 3)
    g = np.exp(-(np.arange(-r, r + 1) / size) ** 2 / 2)
    g /= g.sum()
    p = np.pad(a, ((r, r), (r, r), (0, 0)), "edge")
    for axis in (0, 1):
        p = np.apply_along_axis(np.convolve, axis, p, g, "valid")
    return p


def white_paint():
    white = kit.Mat("White", "#e9e4d8", "Satin", 0.45).mottle(0.03, 2)
    return white.bump(white.noise((1, 1, 0.15), 14, 4), 0.06, 0.01)


def wall(y, openings, foot):
    """The plaster around the windows. openings: where each one begins and ends, from left to right."""
    m = kit.Mat("Wall", "#cdbb9d", "Matte", 0.95).mottle(0.04, 0.5)
    m.bump(m.noise((1, 1, 1), 9, 6, 0.7), 0.12, 0.03)
    edges = [-60] + [x for o in openings for x in o] + [70]
    for a, b in zip(edges[::2], edges[1::2]):
        kit.box(a, b, y, y + 0.9, -20, 40, m, 0)
    for a, b in openings:
        kit.box(a, b, y, y + 0.9, -20, foot - 0.2, m, 0)


def window(x0, x1, y, foot, post=None, bright=2.7):
    """A white painted window in the wall at y, with a sill at the height foot, and the morning garden behind it.

    As big as in any classroom: casing 8 cm wide, frame 5, its lower rail 7, sill 3 thick. post: the middle of the upright where two
    of its wings meet, or None where it would not be in sight. The top is far above the picture."""
    white, top, back = white_paint(), 24.0, y + 0.95
    for a, b in ((x0 - 1.5, x0 + 0.10), (x1 - 0.10, x1 + 1.5)):  # Casing, with two steps in its profile.
        kit.box(a, b, y - 0.24, y + 0.1, foot, top, white, 0.05)
        kit.box(a + 0.28, b - 0.28, y - 0.32, y, foot, top, white, 0.06)
        kit.box(a + 0.50, b - 0.50, y - 0.36, y, foot, top, white, 0.04)
    for a, b in ((x0, x0 + 0.08), (x1 - 0.08, x1)):  # The sides of the opening.
        kit.box(a, b, y, y + 1.5, foot, top, white, 0)
    frames = [(x0 + 0.08, x0 + 1.08, foot, top), (x1 - 1.08, x1 - 0.08, foot, top), (x0 + 0.1, x1 - 0.1, foot, foot + 1.4)]
    for i, (a, b, c, d) in enumerate(frames + ([(post - 0.55, post + 0.55, foot, top)] if post is not None else [])):
        out = 0.25 + 0.02 * i  # Never in the same plane, or they turn black where they cross.
        kit.box(a, b, back - out, back + 0.3, c, d, white, 0.06)
        kit.box(a + 0.22, b - 0.22, back - out - 0.09, back, c, d - 0.22, white, 0.05)
    kit.box(x0 - 1.8, x1 + 1.8, y - 0.8, y + 1.5, foot - 0.6, foot, white, 0.10, 4)
    kit.box(x0 - 1.5, x1 + 1.5, y - 0.3, y + 0.1, foot - 1.5, foot - 0.5, white, 0.05)
    shine("Garden", "garden", x0 - 1, x1 + 1, y + 2.5, foot - 1, top, (0, (x1 - x0 + 2) / 24), (0, (top - foot + 1) / 12), bright)


def paper_mats():
    board = kit.Mat("Board", "#a8804e", "Matte").mottle(0.12, 5)
    board.bump(board.noise((1, 1, 1), 22, 4), 0.2, 0.01)
    return board, kit.plain("Sheets", "#d9cfba", "Matte", 0.05), steel(), kit.Mat("Dark", "#2e241c", "Matte")


def desk():
    """66 units from world x = -20: the room far behind the desk. The notebooks stand on the desk itself, see level.py.
    A sunny window where the game begins, plain wall, and another window where the desk ends. Of each window one sees bright garden
    and a single post."""
    at = lambda x: x - 33.0
    windows = (at(-2.5), at(21.5)), (at(49.0), at(73.0))
    wall(1.1, windows, 0.2)
    for (x0, x1), post in zip(windows, (at(9.5), at(61.0))):
        window(x0, x1, 1.1, 0.2, post, 1.9)
    lights(-20, 66)
    return 66


def throne():
    """34 units from world x = 151. The left part of a giant drawing pad with its wire, and the corner of a window beside it."""
    at = lambda x: x - 17.0
    x0, x1, high = at(4.0), at(27.8), 16.8  # A0, as large as such pads get: 119 by 84 cm.
    left, sill = at(0.55), 2.0  # The picture begins in the middle of its casing, which ends the wall of the art table neatly.
    wall(1.5, ((left, left + 20),), sill)
    window(left, left + 20, 1.5, sill)
    board = kit.Mat("Board", "#a3957f", "Matte").mottle(0.08, 5)
    grey, metal_, dark = kit.plain("Sheets", "#cfc5b2", "Matte", 0.05), steel(), kit.Mat("Dark", "#2a211d", "Matte")
    sheet(x0 - 0.03, x1 + 0.03, high, 0.2, board, 0.12, True, True, wave=0, thick=0.05)
    for i in range(4):
        sheet(x0 + 0.02 * i, x1 - 0.015 * i, high - 0.1, 0.11 - 0.025 * i, grey, 0.1, True, True, low=0.03 + 0.012 * i, wave=0.006, seed=i)
    sheet(x0, x1, high - 0.12, 0.0, paper("Storm", "storm", "#e2d3b6"), 0.1, True, True, low=0.07, wave=0.02, curl=0.05, seed=4, u=(x0, x0 + 27.4))
    side_wire(x0, high, metal_, dark)
    for a in (151, 168):  # The same boards as in level.py, so that they meet those in front: they end at its WALL.
        kit.move(things_boss.planks(a, a + 17, -0.5, 9.4 + 1.5, 11), (-168, -9.4, 0))
    lights(151, 34, 9.4, 1.45)
    return 34


def steel():
    m = kit.Mat("Steel", "#8f887e", "Metal", 0.26)
    return m.bump(m.noise((1, 1, 1), 14, 3), 0.05, 0.01)


if __name__ == "__main__":
    # Names, or nothing for both. For quick looks: --share 0.4 --samples 16 --folder somewhere
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    how = {"--share": 1.0, "--samples": 44, "--folder": kit.ART / "Backdrops"}
    while args and any(a in how for a in args):
        i = next(i for i, a in enumerate(args) if a in how)
        how[args[i]] = args[i + 1]
        del args[i:i + 2]
    scenes = {"Desk": desk, "Throne": throne}
    folder = Path(how["--folder"])
    folder.mkdir(parents=True, exist_ok=True)
    for name in args or scenes:
        kit.reset(7)
        p = photograph(name, scenes[name](), float(how["--share"]), int(how["--samples"]), bpy.app.tempdir)
        if name in FAR:
            p = blur(p, FAR[name] * p.shape[1] / 4096)
        kit._save(p, folder / (name + ".jpg"), 90)
        print("BACKDROP", name, p.shape[1], "x", p.shape[0], flush=True)
