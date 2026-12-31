"""The far walls of the desk (zone 1) and the throne (zone 5): a sunny window and giant notebooks standing on oak.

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
HIGH, LINE, PPU, WIDEST = 12.5, 3.5, 64, 4096


# ---- materials ---------------------------------------------------------------------------------------------------------

def picture(m, name):
    """A drawing as a colour, by the UV map."""
    i = m.node("ShaderNodeTexImage")
    i.image = bpy.data.images.load(str(DRAWINGS / (name + ".jpg")), check_existing=True)
    i.extension = "EXTEND"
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


def card(drawing, x0, x1, y, low, high, left=0.0, name="Card"):
    """A blurred photograph of the room, standing far behind. It shines by itself, so its colours arrive as they are.
    low and high are measured on the picture plane, like in the finished picture."""
    m = kit.Mat(name, "#000000")
    e = m.node("ShaderNodeEmission")
    m.link(picture(m, drawing), e.inputs["Color"])
    m.link(e.outputs[0], next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    c, s = math.cos(math.radians(30)), 0.5
    z0, z1 = (low - y * s) / c, (high - y * s) / c
    o = kit.mesh(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], m, 0, smooth=False)
    uv = o.data.uv_layers.new(name="UV")
    for l in o.data.loops:
        v = o.data.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((left + v.x - x0) / 8, (v.z - z0) * c / 12)
    hide(o, shadow=False)
    return o


def hide(o, camera=True, shadow=True):
    """Keeps a thing out of the bounced light; it only shows, or only throws a shadow."""
    o.visible_diffuse = o.visible_glossy = o.visible_transmission = False
    o.visible_camera, o.visible_shadow = camera, shadow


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
    return kit.wire(p, thick, mat, resolution=4)


def hole(w, h, mat):
    """A punched hole: a dark, slightly sunken-looking patch with round corners, drawn just in front of the page."""
    r, v = min(w, h) * 0.35, []
    for cx, cz, a in ((w / 2 - r, h / 2 - r, 0), (r - w / 2, h / 2 - r, 90), (r - w / 2, r - h / 2, 180), (w / 2 - r, r - h / 2, 270)):
        v += [(cx + r * math.cos(math.radians(a + 15 * i)), 0, cz + r * math.sin(math.radians(a + 15 * i))) for i in range(7)]
    return kit.mesh("Hole", v, [tuple(range(len(v)))], mat, 0, smooth=False)


def spread(x0, x1, left, right, mats, seed):
    """An open spiral notebook standing on the desk: covers, a few loose sheets, two drawn pages and the wire between them."""
    board, plain, steel, dark = mats
    mid, high = (x0 + x1) / 2, 11.8
    lip, gap = 0.17, 0.3
    k = random.Random(seed)
    for a, b, l in ((x0, mid - 0.1, True), (mid + 0.1, x1, False)):
        o = sheet(a, b, high, 0.2, board, 0.42, l, not l, wave=0.0, thick=0.14, seed=seed)
        w = o.modifiers.new("Edge", "BEVEL")
        w.width, w.segments, w.limit_method = 0.035, 2, "ANGLE"
    for a, b, l, drawing in ((x0 + lip, mid - gap, True, left), (mid + gap, x1 - lip, False, right)):
        for i in range(4):  # Sheets that peep out from under the top one.
            s = k.uniform(0.0, 0.05)
            sheet(a + (s if l else 0), b - (0 if l else s), high - 0.1, 0.11 - i * 0.025, plain, 0.36, l, not l, low=0.035 + k.uniform(0, 0.035), wave=0.006, seed=seed + i)
        o = (0.05 if l else 0.0, 0.05 if not l else 0.0)
        sheet(a + o[0], b - o[1], high - 0.12, 0.0, paper("Page " + drawing, drawing), 0.36, l, not l, low=0.07, wave=0.012, curl=0.16, seed=seed + 9, u=(a, b))
    kit.box(mid - 0.16, mid + 0.16, 0.2, 0.3, 0, high, dark, 0.02)
    zs = [0.62 + i * 0.66 for i in range(17)]
    copies(arch(0.5, 0.36, 0.036, steel, -0.02), [(mid, 0, z + d) for z in zs for d in (-0.075, 0.075)])
    copies(hole(0.2, 0.32, dark), [(mid + s * 0.5, -0.045, z) for z in zs for s in (-1, 1)])


def side_wire(x, side, high, steel, dark):
    """The wire on the left (-1) or right (1) edge of the sketchbook: loops around the edge, seen from the front."""
    zs = [0.45 + i * 0.62 for i in range(18)]
    p = [(-side * 0.42, 0.16, 0.0), (-side * 0.42, -0.1, 0), (-side * 0.2, -0.3, 0.02), (side * 0.25, -0.36, 0.05), (side * 0.62, -0.2, 0.08), (side * 0.72, 0.12, 0.1), (side * 0.5, 0.42, 0.1), (0, 0.45, 0.08)]
    copies(kit.wire(p, 0.04, steel, resolution=5), [(x, 0, z + d) for z in zs for d in (-0.08, 0.08)])
    copies(hole(0.2, 0.34, dark), [(x - side * 0.42, -0.05, z) for z in zs])


# ---- light and camera --------------------------------------------------------------------------------------------------

def lights(start, wide):
    """The light of the classroom: its row of windows, moved to where this picture begins in the world.

    All shades slide back along the sunlight into one plane in front of everything, or those on the right would stand in the room."""
    light.sun()
    light.glow()
    row = (light.WINDOWS[0] - light.CELL,) + light.WINDOWS + (light.WINDOWS[-1] + light.CELL,)
    for x in row:
        if start - light.CELL < x < start + wide + light.CELL:
            at = Vector((x - start - wide / 2, 1.5, 0))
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
FAR = {"Desk": 7}  # What is really far away is soft before the game's lens adds its share. In pixels.


def blur(a, size):
    r = int(size * 3)
    g = np.exp(-(np.arange(-r, r + 1) / size) ** 2 / 2)
    g /= g.sum()
    p = np.pad(a, ((r, r), (r, r), (0, 0)), "edge")
    for axis in (0, 1):
        p = np.apply_along_axis(np.convolve, axis, p, g, "valid")
    return p


def window(x0, x1, y, foot, panes=2):
    """A white painted window in the wall at y, with a deep sill at the height foot, and the morning garden behind it."""
    white = kit.Mat("White", "#e9e4d8", "Satin", 0.45).mottle(0.03, 2)
    white.bump(white.noise((1, 1, 0.15), 14, 4), 0.06, 0.01)
    wall = kit.Mat("Wall", "#cdbb9d", "Matte", 0.95).mottle(0.04, 0.5)
    wall.bump(wall.noise((1, 1, 1), 9, 6, 0.7), 0.12, 0.03)
    top = 15.0
    for a, b, c, d in ((-60, x0, -20, 40), (x1, 70, -20, 40), (x0, x1, -20, foot - 0.2), (x0, x1, top, 40)):
        kit.box(a, b, y, y + 0.9, c, d, wall, 0)
    for a, b in ((x0 - 0.45, x0 + 0.10), (x1 - 0.10, x1 + 0.45)):  # Casing, with a step in its profile.
        kit.box(a, b, y - 0.22, y + 0.1, foot, top + 0.5, white, 0.05)
        kit.box(a + 0.12, b - 0.12, y - 0.30, y, foot, top + 0.5, white, 0.06)
    for a, b in ((x0, x0 + 0.08), (x1 - 0.08, x1)):  # The sides of the opening.
        kit.box(a, b, y, y + 1.2, foot, top, white, 0)
    back = y + 0.75
    wide = (x1 - x0) / panes
    for i in range(panes):
        a, b = x0 + wide * i + 0.02, x0 + wide * (i + 1) - 0.02
        for c, d, e, f in ((a, a + 0.27, foot - 0.1, top), (b - 0.27, b, foot - 0.1, top), (a, b, foot - 0.1, foot + 0.42), (a, b, foot + 5.6, foot + 5.85)):
            kit.box(c, d, back - 0.12, back + 0.12, e, f, white, 0.05)
            kit.box(c + 0.09, d - 0.09, back - 0.17, back, e + (0.09 if d - c > 1 else -0.1), f - (0.09 if d - c > 1 else -0.1), white, 0.03)
    kit.box(x0 - 0.95, x1 + 0.95, y - 1.05, y + 1.4, foot - 0.34, foot, white, 0.07, 4)
    kit.box(x0 - 0.6, x1 + 0.6, y - 0.3, y + 0.1, foot - 0.75, foot - 0.3, white, 0.05)
    m = kit.Mat("Garden", "#000000")
    e = m.node("ShaderNodeEmission", Strength=2.7)
    co = m.coords((1 / 8, 1, 1 / 12))
    turn = m.node("ShaderNodeMapping")
    turn.inputs["Rotation"].default_value = (math.radians(-90), 0, 0)
    m.link(co, turn.inputs["Vector"])
    t = m.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(DRAWINGS / "garden.jpg"), check_existing=True)
    m.link(turn.outputs[0], t.inputs[0])
    m.link(t.outputs[0], e.inputs["Color"])
    m.link(e.outputs[0], next(n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    kit.box(x0 - 1, x1 + 1, y + 2.5, y + 2.6, -4, 16, m, 0, name="Garden").visible_shadow = False


def paper_mats():
    board = kit.Mat("Board", "#a8804e", "Matte").mottle(0.12, 5)
    board.bump(board.noise((1, 1, 1), 22, 4), 0.2, 0.01)
    return board, kit.plain("Sheets", "#d9cfba", "Matte", 0.05), steel(), kit.Mat("Dark", "#2e241c", "Matte")


def desk():
    """66 units from world x = -20: the room far behind the desk. The notebooks stand on the desk itself, see level.py.
    A sunny window where the game begins, a poster and a shelf on the wall, and another window where the desk ends."""
    at = lambda x: x - 33.0
    window(at(5.6), at(13.6), 1.1, 0.2)
    room = kit.Mat("Room", "#cdbb9d", "Matte", 0.95).mottle(0.04, 0.5)
    kit.box(at(14.0), at(70), 0.95, 1.1, -20, 40, room, 0)
    card("shelf", at(35.0), at(41.0), 0.6, -2, 10, 2.5)
    white = kit.Mat("White2", "#e9e4d8", "Satin", 0.45)
    glow = kit.Mat("Bright", "#000000")
    e = glow.node("ShaderNodeEmission", Strength=2.4)
    e.inputs["Color"].default_value = (*kit.srgb("#e4efc0"), 1)
    glow.link(e.outputs[0], next(n for n in glow.t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    kit.box(at(57.5), at(64.5), 0.6, 0.9, 0.2, 14, glow, 0)
    for i, (x0, x1, z0, z1) in enumerate(((57.0, 57.7, -0.2, 14), (64.3, 65.0, -0.2, 14), (60.8, 61.2, 0, 14), (57, 65, 5.8, 6.1), (56.6, 65.4, -0.3, 0.3))):
        kit.box(at(x0), at(x1), 0.2 - 0.03 * i, 0.7, z0, z1, white, 0.05)  # Never in the same plane, or they turn black where they cross.
    lights(-20, 66)
    return 66


def throne():
    """34 units from world x = 151. One giant sketchbook with a wire on either side; the window at the far left."""
    at = lambda x: x - 17.0
    x0, x1, high = at(4.0), at(31.4), 11.8
    window(at(-3.9), at(2.8), 1.1, 1.6)
    board = kit.Mat("Board", "#a3957f", "Matte").mottle(0.08, 5)
    grey, metal_, dark = kit.plain("Sheets", "#cfc5b2", "Matte", 0.05), steel(), kit.Mat("Dark", "#2a211d", "Matte")
    sheet(x0 - 0.03, x1 + 0.03, high, 0.2, board, 0.12, True, True, wave=0, thick=0.14)
    for i in range(4):
        sheet(x0 + 0.02 * i, x1 - 0.015 * i, high - 0.1, 0.11 - 0.025 * i, grey, 0.1, True, True, low=0.03 + 0.012 * i, wave=0.006, seed=i)
    sheet(x0, x1, high - 0.12, 0.0, paper("Storm", "storm", "#e2d3b6"), 0.1, True, True, low=0.07, wave=0.02, curl=0.05, seed=4)
    side_wire(x0, -1, high, metal_, dark)
    side_wire(x1, 1, high, metal_, dark)
    things_boss.planks(at(-3), at(37), -9, 1.1, 5)
    lights(151, 34)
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
