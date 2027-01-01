"""Photographs finished things in the lit classroom and turns the photographs into game art. Runs inside Blender.

Every thing is shown alone, but lit by everything around it: the others still throw their shadows and colours on it. It is
taken from exactly where the game's camera is when the thing is in the middle of the screen, and once more from where it is
when the thing is near the left and the right edge, for its sides. The three pictures lie next to each other in one texture,
and every face of the model gets its place in the picture that shows it best. Floors and other wide things are taken straight
instead, without perspective, because they are seen from everywhere.
"""
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
import light

LEVEL = kit.ART / "Level"
PITCH = math.radians(30)
SIDE = math.radians(38)  # How far the two side views of wide things are turned.
# The same numbers as in Diorama.cs and StageView.cs: how far the camera is from the middle of the path, and what it looks at.
DISTANCE, MIDDLE, ABOVE = 18.0, 2.75, 2.2
ASIDE = 6.0  # How far the camera is beside the end of a thing that is near the edge of the screen.
EXPOSURE = 1.05


def _axes(yaw):
    """Right, up and forward of a camera with the game's pitch, turned this much around the thing."""
    turn = Matrix.Rotation(yaw, 3, "Z")
    return turn @ Vector((1, 0, 0)), turn @ Vector((0, math.sin(PITCH), math.cos(PITCH))), turn @ Vector((0, math.cos(PITCH), -math.sin(PITCH)))


def _frame(points, yaw, pad):
    r, u, _ = _axes(yaw)
    a = points @ np.array([r, u], np.float32).T
    return a.min(0) - pad, a.max(0) + pad


def _camera():
    s = bpy.context.scene
    if s.camera is None or s.camera.name != "Shoot":
        c = bpy.data.objects.new("Shoot", bpy.data.cameras.new("Shoot"))
        s.collection.objects.link(c)
        s.camera = c
        c.data.type, c.data.sensor_fit, c.data.clip_end = "ORTHO", "HORIZONTAL", 400
    return s.camera


def _render(lo, hi, yaw, ppu, samples, middle):
    """One picture of what is visible to the camera. Returns light (linear) and how solid it is."""
    s, c = bpy.context.scene, _camera()
    r, u, f = _axes(yaw)
    w, h = [max(4, int(math.ceil((hi[i] - lo[i]) * ppu / 4)) * 4) for i in (0, 1)]
    wide, high = w / ppu, h / ppu
    c.data.ortho_scale = wide
    c.matrix_world = Matrix.Translation(r * (lo[0] + wide / 2) + u * (lo[1] + high / 2) + f * (f.dot(middle) - 120)) @ Matrix((r, u, -f)).transposed().to_4x4()
    return _take(w, h, samples)


def _take(w, h, samples):
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.film_transparent = True
    s.render.use_persistent_data = True  # Keeps the room between two photographs.
    s.cycles.film_transparent_glass = True
    s.cycles.samples, s.cycles.max_bounces, s.cycles.transparent_max_bounces = samples, 7, 16
    s.cycles.use_denoising, s.cycles.denoiser, s.cycles.sample_clamp_indirect = True, "OPENIMAGEDENOISE", 6
    s.render.image_settings.file_format, s.render.image_settings.color_depth, s.render.image_settings.color_mode = "OPEN_EXR", "16", "RGBA"
    path = str(Path(bpy.app.tempdir) / "shot.exr")
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    a = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)
    solid = a[..., 3:]
    return np.where(solid > 0.003, a[..., :3] / np.maximum(solid, 0.003), 0), solid[..., 0]


class Eye:
    """The game's camera when it looks at this X, with the floor this high."""

    def __init__(self, x, floor):
        self.r, self.u, self.f = _axes(0)
        self.at = Vector((x, MIDDLE, floor + ABOVE)) - self.f * DISTANCE

    def see(self, p):
        """Where a point is in the picture, one unit in front of the lens."""
        q = p - self.at
        d = q.dot(self.f)
        return q.dot(self.r) / d, q.dot(self.u) / d

    def frame(self, points, pad):
        q = np.array([self.see(Vector(p)) for p in points], np.float32)
        return q.min(0) - pad, q.max(0) + pad

    def shoot(self, lo, hi, dense, samples):
        """dense: pixels for one unit at one unit's distance."""
        w, h = [max(4, int(math.ceil((hi[i] - lo[i]) * dense / 4)) * 4) for i in (0, 1)]
        wide, high = w / dense, h / dense
        c = _camera()
        c.data.type, c.data.sensor_width, c.data.lens = "PERSP", 36.0, 36.0 / wide
        c.data.shift_x, c.data.shift_y = (lo[0] + wide / 2) / wide, (lo[1] + high / 2) / wide
        c.data.clip_start = 1.0
        c.matrix_world = Matrix.Translation(self.at) @ Matrix((self.r, self.u, -self.f)).transposed().to_4x4()
        out = _take(w, h, samples)
        c.data.type, c.data.shift_x, c.data.shift_y, c.data.clip_start = "ORTHO", 0, 0, 0.1
        return out


def only(objects):
    """Shows just these to the camera. Everything else stays in the room."""
    shown = set(o.name for o in objects)
    for o in bpy.context.scene.objects:
        if o.type in ("MESH", "CURVE", "FONT") and not o.name.startswith("WindowShade"):
            o.visible_camera = o.name in shown
            o.is_holdout = False


def grow(rgb, solid):
    """Colours carried on past the outline, whatever the size of the picture."""
    h, w = solid.shape
    n = 1
    while n < max(h, w):
        n *= 2
    a = np.zeros((n, n, 3), np.float32)
    m = np.zeros((n, n), bool)
    a[:h, :w], m[:h, :w] = rgb, solid > 0.98
    if not m.any():
        m[:h, :w] = solid > 0.3
    return kit.bleed(a, m)[:h, :w]


def _spread(m, n):
    """Grows a yes/no picture by n pixels to every side."""
    m = m.copy()
    for axis in (0, 1):
        t = np.cumsum(np.pad(m.astype(np.int32), [(n + 1, n) if a == axis else (0, 0) for a in (0, 1)]), axis)
        size = m.shape[axis]
        m = np.take(t, np.arange(size) + 2 * n + 1, axis) - np.take(t, np.arange(size), axis) > 0
    return m


def mend(rgb, solid, thin=6):
    """Fills the places where things stand on a floor. No light gets there, so they are black, and they would show through glass and past the edges of whatever stands on them.

    thin: black lines narrower than twice this many pixels are real gaps, and stay.
    """
    black = (rgb.max(-1) < 0.012) & (solid > 0.5)
    hole = _spread(~_spread(~black, thin), thin + 3)
    if not hole.any():
        return rgb
    fill = grow(rgb, np.where(hole, 0, solid)) * 0.62
    for _ in range(3):  # Soft, like the shadow right under a thing.
        for axis in (0, 1):
            t = np.cumsum(np.pad(fill, [(13, 12) if a == axis else (0, 0) for a in (0, 1, 2)], mode="edge"), axis, dtype=np.float64)
            n = fill.shape[axis]
            fill = ((np.take(t, np.arange(n) + 24, axis) - np.take(t, np.arange(n), axis)) / 24).astype(np.float32)
    return np.where(hole[..., None], fill, rgb)


def develop(rgb):
    return kit._to_srgb(light.curve(rgb, EXPOSURE))


def _export(o, name):
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials.get("Photo") or bpy.data.materials.new("Photo"))
    copy = o.copy()
    copy.data = o.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    copy.data.transform(Matrix.Rotation(math.pi, 4, "Z"))  # See kit.export.
    bpy.ops.object.select_all(action="DESELECT")
    copy.select_set(True)
    bpy.context.view_layer.objects.active = copy
    bpy.ops.export_scene.fbx(filepath=str(LEVEL / (name + ".fbx")), use_selection=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                             object_types={"MESH"}, mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
    bpy.data.objects.remove(copy)


def solid(name, objects, ppu=128, samples=64, origin=(0, 0, 0), sides=True, side_ppu=None, least=0.0, shape=None, floor=None, ground=False, aside=ASIDE, whole=False):
    """Photographs a thing and writes Level/<name>.fbx and .jpg. Origin becomes the model's zero point.

    shape: simpler objects that take the photographs in the game, for things with a million threads such as a rug.
    floor: how high the floor is where it stands. Then it is seen through the game's own camera; otherwise straight.
    ground: other things stand on it.
    aside: how far beside its end it is seen from. More for what stands at the edge while the screen does not move.
    whole: also keeps what no camera sees, for things that throw their own shadow in the game. Light would fall through the holes.
    """
    LEVEL.mkdir(parents=True, exist_ok=True)
    only(objects)
    # One plain copy of everything, only to be measured and unwrapped.
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in shape or objects:
        d = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        d.transform(o.matrix_world)
        bm.from_mesh(d)
        bpy.data.meshes.remove(d)
    for o in shape or []:
        o.hide_render = True  # Only lends its shape. In the picture it would lie on top of the real thing.
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < max(least, 1e-9)], context="FACES")
    views = [0.0, -SIDE, SIDE] if sides else [0.0]
    axes = [_axes(v) for v in views]
    eyes = None
    if floor is not None:
        # A photograph with perspective only fits small faces.
        for _ in range(5):
            long = [e for e in bm.edges if e.calc_length() > 0.45]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=False)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        x = [v.co.x for v in bm.verts]
        x, half = (min(x) + max(x)) / 2, (max(x) - min(x)) / 2
        # The first three take the pictures. The others only look, so that nothing is left out that shows from between or beyond them.
        side = half + aside
        eyes = [Eye(x + a, floor) for a in ((0, -side, side, -side / 2, side / 2, -side - 3, side + 3) if sides else (0,))]
    tree = BVHTree.FromBMesh(bm)
    away = lambda i, p: (p - eyes[i].at).normalized() if eyes else axes[i][2]

    def clear(f, way):
        """How much of a face this camera can see, from its middle and near its corners."""
        mid = f.calc_center_median()
        # Thin things show both their sides, such as the lining of the pencil case.
        to = (eyes[way].at - mid) if eyes and not isinstance(way, Vector) else -way
        n = f.normal * (1e-3 if f.normal.dot(to) > 0 else -1e-3)
        spots = [mid + n] + [mid.lerp(v.co, 0.85) + n for v in f.verts]
        if eyes and not isinstance(way, Vector):
            return sum(tree.ray_cast(s, (eyes[way].at - s).normalized(), 200)[0] is None for s in spots) / len(spots)
        return sum(tree.ray_cast(s, -way, 200)[0] is None for s in spots) / len(spots)

    # The game's lens never sees further round than this.
    seen = [_axes(math.radians(q))[2] for q in (0, -8, 8, -15, 15)]
    choice, gone = {}, []
    for f in bm.faces:
        mid = f.calc_center_median()
        ways = range(len(eyes)) if eyes else (seen if sides else seen[:1])
        if not whole and not any(abs(f.normal.dot(away(w, mid) if eyes else w)) > 0.0 and clear(f, w) > 0 for w in ways):
            gone.append(f)
            continue
        score = []
        for i, (_, _, way) in enumerate(axes):
            way = away(i, mid)
            facing = abs(f.normal.dot(way))
            score.append((clear(f, i if eyes else way) if facing > 0.02 else 0) * (facing if i == 0 else facing * 0.55) if facing > (0.12 if i == 0 else 0.02) else 0)
        choice[f] = int(np.argmax(score)) if max(score) > 0 else 0
    # A face that is out of sight at all the spots that were tried may still peep out beside its neighbour.
    kept, hidden = set(choice), gone
    gone = []
    for f in hidden:
        near = [q for e in f.edges for q in e.link_faces if q in kept]
        if near:
            choice[f] = choice[near[0]]
        else:
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.verts.ensure_lookup_table()
    points = np.array([v.co for v in bm.verts], np.float32)
    middle = Vector(points.mean(0))
    used = sorted(set(choice[f] for f in bm.faces))
    shots, frames = {}, {}
    for i in used:
        mine = np.array([v.co for f in bm.faces if choice[f] == i for v in f.verts], np.float32)
        p = ppu if i == 0 else (side_ppu or ppu * 0.6)
        if eyes:
            p *= DISTANCE
            lo, hi = eyes[i].frame(mine, 4 / p)
            rgb, s = eyes[i].shoot(lo, hi, p, samples if i == 0 else max(24, samples // 2))
        else:
            lo, hi = _frame(mine, views[i], 4 / p)
            rgb, s = _render(lo, hi, views[i], p, samples if i == 0 else max(24, samples // 2), middle)
        shots[i], frames[i] = grow(mend(rgb, s) if ground else rgb, s), (lo, p)
    w = sum(a.shape[1] for a in shots.values())
    h = max(a.shape[0] for a in shots.values())
    page = np.zeros((h, w, 3), np.float32)
    # Places in the thing's own pictures mean nothing in ours; they are thrown away below.
    uv = bm.loops.layers.uv.new("Photo")
    x = 0
    place = {}
    for i in used:
        a = shots[i]
        page[:a.shape[0], x:x + a.shape[1]] = a
        page[a.shape[0]:, x:x + a.shape[1]] = a[-1:]
        place[i] = x
        x += a.shape[1]
    for f in bm.faces:
        i = choice[f]
        r, u, _ = axes[i]
        lo, p = frames[i]
        for l in f.loops:
            q = eyes[i].see(l.vert.co) if eyes else (l.vert.co.dot(r), l.vert.co.dot(u))
            l[uv].uv = ((place[i] + (q[0] - lo[0]) * p) / w, (q[1] - lo[1]) * p / h)
    d = bpy.data.meshes.new(name)
    bm.to_mesh(d)
    bm.free()
    for old in [q.name for q in d.uv_layers if q.name != "Photo"]:
        d.uv_layers.remove(d.uv_layers[old])
    d.transform(Matrix.Translation(-Vector(origin)))
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    _export(o, name)
    bpy.data.objects.remove(o)
    kit._save(develop(page), LEVEL / (name + ".jpg"), 92)
    print("SOLID %s: %d triangles, %d x %d" % (name, len(d.polygons), w, h), flush=True)


def card(name, objects, ppu=128, samples=96, origin=(0, 0, 0), floor=0.0):
    """For thin, see-through or bristly things: one photograph with a clear background, standing in the world like a paper figure."""
    LEVEL.mkdir(parents=True, exist_ok=True)
    only(objects)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in objects:
        d = o.evaluated_get(dg).to_mesh()
        m = o.matrix_world
        pts += [m @ v.co for v in d.vertices]
        o.evaluated_get(dg).to_mesh_clear()
    p = np.array(pts, np.float32)
    eye, dense = Eye((p[:, 0].min() + p[:, 0].max()) / 2, floor), ppu * DISTANCE
    lo, hi = eye.frame(p, 4 / dense)
    rgb, s = eye.shoot(lo, hi, dense, samples)
    h, w = s.shape
    a = np.concatenate([np.clip(develop(grow(rgb, s)), 0, 1), s[..., None]], 2)
    im = bpy.data.images.new("Card", w, h, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(a.astype(np.float32).ravel())
    im.filepath_raw, im.file_format = str(LEVEL / (name + ".png")), "PNG"
    im.save()
    bpy.data.images.remove(im)
    # Stands where the foot of the thing is, square to the camera, and just as big as it was seen.
    o0 = Vector(origin)
    far = (o0 - eye.at).dot(eye.f)
    at = lambda x, y: eye.at + (eye.f + eye.r * x + eye.u * y) * far
    d = bpy.data.meshes.new(name)
    d.from_pydata([at(lo[0], lo[1]) - o0, at(lo[0] + w / dense, lo[1]) - o0, at(lo[0] + w / dense, lo[1] + h / dense) - o0, at(lo[0], lo[1] + h / dense) - o0], [], [(0, 1, 2, 3)])
    layer = d.uv_layers.new()
    for l, q in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l.uv = q
    q = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(q)
    _export(q, name)
    bpy.data.objects.remove(q)
    print("CARD %s: %d x %d" % (name, w, h), flush=True)


def look(path, wide=None, ppu=90, samples=48, middle=None, yaw=0.0, high=None, floor=None):
    """A quick picture of the whole scene from the game's angle, developed like the real ones, to compare with a mockup."""
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.startswith("WindowShade")]
    for o in objects:
        o.visible_camera = True
    r, u, _ = _axes(math.radians(yaw))
    m = Vector(middle or (0, 0, 0.6))
    wide, high = wide or 8, high or (wide or 8) * 0.62
    lo, hi = (m.dot(r) - wide / 2, m.dot(u) - high / 2), (m.dot(r) + wide / 2, m.dot(u) + high / 2)
    rgb, _ = _render(lo, hi, math.radians(yaw), ppu, samples, m)
    kit._save(develop(rgb), path, 93)


def game(path, x, floor, dense=80, samples=48):
    """What the game's camera sees when it looks at this X: 16 units wide in the middle of the path."""
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and not o.name.startswith("WindowShade"):
            o.visible_camera = True
    wide = 16 / DISTANCE
    rgb, _ = Eye(x, floor).shoot((-wide / 2, -wide * 9 / 32), (wide / 2, wide * 9 / 32), dense * DISTANCE, samples)
    kit._save(develop(rgb), path, 93)
