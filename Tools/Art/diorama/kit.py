"""Shared by props.py and backdrops.py: shapes, procedural materials, baking and export. Runs inside Blender.

Units are the game's: 1 unit is 1 Unity metre. In Blender X is right, +Y is away from the player and Z is up. A prop
stands on Z = 0 with its middle at X = Y = 0. export() turns that into Unity's axes.

Every source material has a finish: Matte, Satin, Gloss or Metal. All colours, shading in corners and small bumps are baked
into one picture per prop, and the finish becomes the material slot that Unity's setup command looks for.
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / "Assets/_Project/Art/Diorama"
FONTS = Path("/System/Library/Fonts/Supplemental")
FINISHES = ("Matte", "Satin", "Gloss", "Metal")


def srgb(c):
    """'#rrggbb' or an sRGB triple to the linear colour Blender wants."""
    if isinstance(c, str):
        c = tuple(int(c.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3])


def reset(seed=1):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(seed)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        s.cycles.device = "GPU"
    except Exception:  # No graphics card that Cycles knows. The processor gives the same picture, only later.
        s.cycles.device = "CPU"
    s.cycles.use_denoising = True
    s.view_settings.view_transform = "Standard"
    return s


# ---- materials ---------------------------------------------------------------------------------------------------------

class Mat:
    """A small wrapper around a node tree, so a material reads as a few lines."""

    def __init__(self, name, color, finish="Matte", rough=None):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.m["finish"] = finish
        self.b = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.b.inputs["Base Color"].default_value = (*srgb(color), 1)
        self.b.inputs["Roughness"].default_value = rough if rough is not None else {"Matte": 0.85, "Satin": 0.5, "Gloss": 0.12, "Metal": 0.3}[finish]
        self.b.inputs["Metallic"].default_value = 1.0 if finish == "Metal" else 0.0
        self.color = self.b.inputs["Base Color"]
        self.height = None

    def node(self, kind, **values):
        n = self.t.nodes.new(kind)
        for k, v in values.items():
            if hasattr(n, k):
                setattr(n, k, v)
            else:
                n.inputs[k.replace("_", " ")].default_value = v
        return n

    def link(self, a, b):
        self.t.links.new(a, b)

    def coords(self, scale=(1, 1, 1), kind="Object"):
        c = self.node("ShaderNodeTexCoord")
        m = self.node("ShaderNodeMapping")
        m.inputs["Scale"].default_value = scale
        self.link(c.outputs[kind], m.inputs["Vector"])
        return m.outputs["Vector"]

    def noise(self, scale=(1, 1, 1), size=5.0, detail=6.0, rough=0.6, distort=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = size
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distort
        self.link(self.coords(scale), n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(self, value, stops):
        """stops: [(position, colour), ...]"""
        r = self.node("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (at, c) in zip(e, stops):
            el.position = at
            el.color = (*srgb(c), 1)
        self.link(value, r.inputs["Fac"])
        return r.outputs["Color"]

    def paint(self, output):
        self.link(output, self.color)
        return self

    def mottle(self, amount=0.12, size=6.0, scale=(1, 1, 1)):
        """Uneven colour, so nothing looks like plastic straight from the computer."""
        base = tuple(self.color.default_value)
        n = self.noise(scale, size)
        r = self.node("ShaderNodeValToRGB")
        r.color_ramp.elements[0].position = 0.3
        r.color_ramp.elements[1].position = 0.7
        r.color_ramp.elements[0].color = (*[max(0, c * (1 - amount)) for c in base[:3]], 1)
        r.color_ramp.elements[1].color = (*[min(1, c * (1 + amount)) for c in base[:3]], 1)
        self.link(n, r.inputs["Fac"])
        self.link(r.outputs["Color"], self.color)
        return self

    def bump(self, value, strength=0.3, distance=0.01):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(value, b.inputs["Height"])
        if self.height is not None:
            self.link(self.height, b.inputs["Normal"])
        self.height = b.outputs["Normal"]
        self.link(self.height, self.b.inputs["Normal"])
        return self


def plain(name, color, finish="Matte", amount=0.08, size=6.0):
    return Mat(name, color, finish).mottle(amount, size)


def wood(name, light="#d9a866", dark="#b27a3f", along="X", finish="Satin", rings=1.0):
    """Grain runs along the given axis."""
    m = Mat(name, light, finish)
    s = {"X": (0.35, 5, 5), "Y": (5, 0.35, 5), "Z": (5, 5, 0.35)}[along]
    broad = m.noise(s, 1.2 * rings, 4, 0.55, 0.8)
    fine = m.noise(tuple(v * 6 for v in s), 3.0, 5, 0.7)
    mixed = m.node("ShaderNodeMath", operation="ADD")
    half = m.node("ShaderNodeMath", operation="MULTIPLY")
    half.inputs[1].default_value = 0.35
    m.link(fine, half.inputs[0])
    m.link(broad, mixed.inputs[0])
    m.link(half.outputs[0], mixed.inputs[1])
    m.paint(m.ramp(mixed.outputs[0], [(0.45, dark), (0.62, light), (0.8, light), (0.92, dark)]))
    return m.bump(fine, 0.15, 0.004)


def cloth(name, color, thread=90.0, finish="Matte", amount=0.14):
    """Book cloth, denim and the like."""
    m = Mat(name, color, finish).mottle(amount, 3.0)
    for axis in (0, 1):
        w = m.node("ShaderNodeTexWave", bands_direction="X" if axis == 0 else "DIAGONAL")
        w.inputs["Scale"].default_value = thread / 6
        w.inputs["Distortion"].default_value = 1.2
        m.link(m.coords(), w.inputs["Vector"])
        m.bump(w.outputs["Fac"], 0.12, 0.004)
    return m


def pages(name="Pages", color="#efe5cf", line="#cbbd9e", sheets=26.0):
    """The cut edge of a stack of paper: thin lines one above the other."""
    m = Mat(name, color, "Matte")
    n = m.noise((0.6, 0.6, sheets), 1.6, 3, 0.7)
    m.paint(m.ramp(n, [(0.36, line), (0.52, color), (0.75, "#f7efdd")]))
    return m.bump(n, 0.35, 0.01)


def metal(name="Steel", color="#c9c8c4", rough=0.3):
    return Mat(name, color, "Metal", rough)


# ---- shapes ------------------------------------------------------------------------------------------------------------

def _finish(o, mat, bevel, segments, smooth=True):
    if mat is not None:
        o.data.materials.append(mat.m if isinstance(mat, Mat) else mat)
    if bevel > 0:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = segments
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(40)
        b.harden_normals = False
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def mesh(name, verts, faces, mat=None, bevel=0.0, segments=3, smooth=True):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    d.validate()
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(d)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(d)
    bm.free()
    return _finish(o, mat, bevel, segments, smooth)


def box(x0, x1, y0, y1, z0, z1, mat, bevel=0.03, segments=3, name="Box"):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return mesh(name, v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat, bevel, segments)


def cylinder(radius, z0, z1, mat, at=(0, 0), sides=40, top=None, bevel=0.02, axis="Z", name="Cylinder"):
    """top: the radius at the far end, for cones and pots. axis X or Y lays it down; at is then its middle in the other two."""
    top = radius if top is None else top
    ring = [(math.cos(i / sides * math.tau), math.sin(i / sides * math.tau)) for i in range(sides)]
    v = [(c * radius, s * radius, z0) for c, s in ring] + [(c * max(top, 1e-4), s * max(top, 1e-4), z1) for c, s in ring]
    f = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)] + [tuple(range(sides))[::-1], tuple(range(sides, 2 * sides))]
    if axis == "X":
        v = [(z, x + at[0], y + at[1]) for x, y, z in v]
    elif axis == "Y":
        v = [(x + at[0], z, y + at[1]) for x, y, z in v]
    else:
        v = [(x + at[0], y + at[1], z) for x, y, z in v]
    return mesh(name, v, f, mat, bevel, 3)


def lathe(profile, mat, at=(0, 0, 0), sides=48, name="Lathe"):
    """Spins [(radius, z), ...] around a standing axis."""
    n = len(profile)
    v = [(at[0] + r * math.cos(i / sides * math.tau), at[1] + r * math.sin(i / sides * math.tau), at[2] + z) for i in range(sides) for r, z in profile]
    f = [(i * n + k, ((i + 1) % sides) * n + k, ((i + 1) % sides) * n + k + 1, i * n + k + 1) for i in range(sides) for k in range(n - 1)]
    o = mesh(name, v, f, mat, 0)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


def wire(points, thick, mat, closed=False, name="Wire", resolution=6):
    """A round wire through the points."""
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = thick
    c.bevel_resolution = 3
    c.resolution_u = resolution
    c.use_fill_caps = True
    s = c.splines.new("NURBS")
    s.points.add(len(points) - 1)
    for p, q in zip(s.points, points):
        p.co = (*q, 1)
    s.use_cyclic_u = closed
    s.use_endpoint_u = not closed
    s.order_u = 3
    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    return _finish(to_mesh(o), mat, 0, 1)


def coil(radius, z0, z1, turns, thick, mat, at=(0, 0), per=18):
    n = int(turns * per)
    return wire([(at[0] + radius * math.cos(i / per * math.tau), at[1] + radius * math.sin(i / per * math.tau), z0 + (z1 - z0) * i / n) for i in range(n + 1)], thick, mat, name="Coil", resolution=2)


def text(words, size, mat, at, face="front", font="Arial Rounded Bold.ttf", depth=0.006, turn=0.0):
    """Raised print. front: read from the player's side; top: lying on a surface, read from the front."""
    c = bpy.data.curves.new("Text", "FONT")
    c.body = words
    c.size = size
    c.align_x = "CENTER"
    c.align_y = "CENTER"
    c.extrude = depth
    c.resolution_u = 4
    path = FONTS / font
    if path.exists():
        c.font = bpy.data.fonts.load(str(path), check_existing=True)
    o = bpy.data.objects.new("Text", c)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.radians(90) if face == "front" else 0, 0, math.radians(turn))
    if face == "front" and turn:
        o.rotation_euler = (math.radians(90), math.radians(-turn), 0)
    o.location = at
    return _finish(to_mesh(o), mat, 0, 1, smooth=False)


def to_mesh(o):
    """Curves and text into a mesh with its place and turn applied."""
    bpy.context.view_layer.update()
    d = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    d.transform(o.matrix_world)
    d.materials.clear()
    n = bpy.data.objects.new(o.name, d)
    bpy.context.collection.objects.link(n)
    bpy.data.objects.remove(o)
    return n


def move(objects, by=(0, 0, 0), turn=0.0, tilt=0.0, roll=0.0, scale=1.0, about=(0, 0, 0)):
    """Turns (around Z), tilts (around X) and rolls (around Y), in degrees, about a point, and then moves."""
    from mathutils import Euler, Matrix
    m = Matrix.Translation(Vector(by) + Vector(about)) @ Euler((math.radians(tilt), math.radians(roll), math.radians(turn))).to_matrix().to_4x4() @ Matrix.Scale(scale, 4) @ Matrix.Translation(-Vector(about))
    for o in objects if isinstance(objects, (list, tuple)) else [objects]:
        o.matrix_world = m @ o.matrix_world
    return objects


def book(w, d, h, cover, paper, at=(0, 0, 0), spine="front", thick=0.05, over=0.05, rounded=0.04):
    """A closed book lying flat. Its spine faces the player, or its pages do with spine='back'."""
    x, y, z = at
    s = -1 if spine == "front" else 1
    out = [box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + thick, cover, 0.018),
           box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z + h - thick, z + h, cover, 0.018),
           box(x - w / 2 + over, x + w / 2 - over, y - d / 2 + over, y + d / 2 - over, z + thick * 0.8, z + h - thick * 0.8, paper, 0.01)]
    edge = y + s * d / 2
    out.append(box(x - w / 2, x + w / 2, min(edge, edge - s * thick * 1.4), max(edge, edge - s * thick * 1.4), z, z + h, cover, rounded))
    return out


# ---- baking and export -------------------------------------------------------------------------------------------------

def join(objects, name):
    """Applies every modifier and place, and makes one object of them all."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    fresh = []
    for o in objects:
        d = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        d.transform(o.matrix_world)
        n = bpy.data.objects.new(o.name, d)
        bpy.context.collection.objects.link(n)
        fresh.append(n)
    for o in objects:
        bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in fresh:
        o.select_set(True)
    bpy.context.view_layer.objects.active = fresh[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    return o


def _bake(o, image, kind, samples, **how):
    s = bpy.context.scene
    s.cycles.device = "CPU"  # Shared with other programs, the graphics card sometimes stops halfway through a bake and says nothing.
    s.cycles.samples = samples
    for slot in o.material_slots:
        t = slot.material.node_tree
        n = t.nodes.get("BakeTo") or t.nodes.new("ShaderNodeTexImage")
        n.name = "BakeTo"
        n.image = image
        t.nodes.active = n
    s.render.bake.margin = 8
    bpy.ops.object.bake(type=kind, **how)
    a = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(a)
    return a.reshape(image.size[1], image.size[0], 4)


def _save(a, path, quality=90):
    h, w = a.shape[:2]
    out = bpy.data.images.new("Out", w, h, alpha=False)
    out.colorspace_settings.name = "Non-Color"  # The numbers are written as they are.
    out.pixels.foreach_set(np.concatenate([np.clip(a[..., :3], 0, 1), np.ones((h, w, 1), np.float32)], 2).astype(np.float32).ravel())
    out.filepath_raw = str(path)
    out.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = quality
    out.save(quality=quality)
    bpy.data.images.remove(out)


def _covered(o, size):
    """Which pixels of the picture belong to some face, found by painting every triangle's place in it."""
    d = o.data
    d.calc_loop_triangles()
    uv = np.empty(len(d.loops) * 2, np.float32)
    d.uv_layers.active.data.foreach_get("uv", uv)
    corners = np.empty(len(d.loop_triangles) * 3, np.int32)
    d.loop_triangles.foreach_get("loops", corners)
    out = np.zeros((size, size), bool)
    for t in uv.reshape(-1, 2)[corners].reshape(-1, 3, 2) * size:
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, size)
        x, y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        side = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in zip(t, np.roll(t, -1, 0))]
        out[y0:y1, x0:x1] |= (np.minimum.reduce(side) >= -1) | (np.maximum.reduce(side) <= 1)
    return out


def bleed(a, covered):
    """Carries the colours on into the empty space around them, or small pictures of thin things would turn black from it."""
    levels = [(a[..., :3] * covered[..., None], covered.astype(np.float32))]
    while levels[-1][1].shape[0] > 1:
        c, w = levels[-1]
        add = lambda v: v[::2, ::2] + v[1::2, ::2] + v[::2, 1::2] + v[1::2, 1::2]
        total = add(w)
        levels.append((add(c * w[..., None]) / np.maximum(total, 1e-6)[..., None], np.minimum(total, 1)))
    fill = levels[-1][0]
    for c, w in levels[-2::-1]:
        fill = np.where(w[..., None] > 0, c, fill.repeat(2, 0).repeat(2, 1))
    return fill


def _to_srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 1e-8) ** (1 / 2.4) - 0.055)


def export(name, objects, size=1024, shade=0.75, ground=True, samples=48):
    """Joins, unwraps, bakes and writes Props/<name>.fbx, <name>.jpg and <name>Normal.jpg.

    shade: how much of the darkness in corners goes into the picture. ground: whether it stands on a floor that darkens it.
    """
    o = join(objects, name)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0, correct_aspect=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    color = bpy.data.images.new("Color", size, size, float_buffer=True)
    color.colorspace_settings.name = "Non-Color"
    # A metal has no colour of its own in this pass, so it is baked as if it were paint.
    shiny = [s.material for s in o.material_slots if s.material.get("finish") == "Metal"]
    for m in shiny:
        next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Metallic"].default_value = 0.0
    albedo = _bake(o, color, "DIFFUSE", 4, pass_filter={"COLOR"}).copy()
    normal = _bake(o, color, "NORMAL", 8).copy()
    floor = None
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.001))
        floor = bpy.context.object
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("World")
    bpy.context.scene.world.light_settings.distance = 0.6
    occlusion = _bake(o, color, "AO", samples).copy()
    if floor is not None:
        bpy.data.objects.remove(floor)
    lit = albedo[..., :3] * (1 - shade * (1 - occlusion[..., :1]))
    covered = _covered(o, size)
    lit, normal = bleed(lit, covered), bleed(normal, covered)
    folder = ART / "Props"
    folder.mkdir(parents=True, exist_ok=True)
    _save(_to_srgb(lit), folder / (name + ".jpg"))
    _save(normal, folder / (name + "Normal.jpg"), 92)

    # From here on the slots only say how shiny a part is.
    ends = {f: bpy.data.materials.new(f) for f in FINISHES}
    kinds = [s.material.get("finish", "Matte") for s in o.material_slots]
    used = [f for f in FINISHES if f in kinds]
    index = [used.index(k) for k in kinds]
    slots = [index[p.material_index] for p in o.data.polygons]
    o.data.materials.clear()
    for f in used:
        o.data.materials.append(ends[f])
    o.data.polygons.foreach_set("material_index", slots)
    # Unity mirrors X when it reads a file; half a turn here cancels that and leaves +Y pointing away from the player.
    o.data.transform(__import__("mathutils").Matrix.Rotation(math.pi, 4, "Z"))
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=str(folder / (name + ".fbx")), use_selection=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                             object_types={"MESH"}, mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
    lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
    print("PROP %s: %d triangles, %.2f x %.2f x %.2f, slots %s" % (name, sum(len(p.vertices) - 2 for p in o.data.polygons), *[b - a for a, b in zip(lo, hi)], used), flush=True)
    return o


def preview(path, pitch=30.0, width=None, size=(900, 700)):
    """Renders whatever is in the scene from the game's camera angle, for checking by eye."""
    s = bpy.context.scene
    lo = Vector((1e9,) * 3)
    hi = -lo
    for o in s.objects:
        if o.type == "MESH":
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
    mid = (lo + hi) / 2
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    s.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = width or max(hi.x - lo.x, (hi.z - lo.z + hi.y - lo.y) * size[0] / size[1]) * 1.25
    cam.rotation_euler = (math.radians(90 - pitch), 0, 0)
    cam.location = mid + Vector((0, -math.cos(math.radians(pitch)), math.sin(math.radians(pitch)))) * 40
    s.camera = cam
    sun()
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.002))
    s.render.resolution_x, s.render.resolution_y = size
    s.cycles.samples = 48
    s.render.filepath = str(path)
    s.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def sun(strength=3.2, sky=0.75):
    """The same late-afternoon light as in the game: from the left, a little in front, warm, with a soft fill."""
    s = bpy.context.scene
    l = bpy.data.lights.new("Sun", "SUN")
    l.energy = strength
    l.angle = math.radians(5)
    l.color = srgb("#ffe2b4")
    o = bpy.data.objects.new("Sun", l)
    s.collection.objects.link(o)
    o.rotation_euler = Vector((0.55, 0.42, -0.72)).to_track_quat("-Z", "Y").to_euler()
    if s.world is None:
        s.world = bpy.data.worlds.new("World")
    s.world.use_nodes = True
    bg = next((n for n in s.world.node_tree.nodes if n.type == "BACKGROUND"), None) or s.world.node_tree.nodes.new("ShaderNodeBackground")
    out = next((n for n in s.world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or s.world.node_tree.nodes.new("ShaderNodeOutputWorld")
    s.world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = (*srgb("#ffeed6"), 1)
    bg.inputs[1].default_value = sky
    return o
