"""The light of the classroom: a low warm sun from the left through a real window, and the glow of the room. Runs inside Blender."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit

# Where the sunlight goes: low from the left and a little from the front, so that long shadows fall to the right and it still rakes over the walls.
SUN = Vector((0.80, 0.26, -0.50)).normalized()


def sun(strength=6.9, soft=0.62, color="#ffe3bd"):
    l = bpy.data.lights.new("Sun", "SUN")
    l.energy, l.angle, l.color = strength, math.radians(soft), kit.srgb(color)
    o = bpy.data.objects.new("Sun", l)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = SUN.to_track_quat("-Z", "Y").to_euler()
    return o


def glow(strength=1.72, sky="#dbe6f4", floor="#cdb59b", front=0.6):
    """The room itself: cool and bright from above, warm from below, and a broad soft light from the player's side."""
    w = bpy.context.scene.world = bpy.data.worlds.new("Room")
    w.use_nodes = True
    t = w.node_tree
    bg = next(n for n in t.nodes if n.type == "BACKGROUND")
    g, c, sep, r = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeValToRGB")
    c.inputs["From Min"].default_value, c.inputs["From Max"].default_value = -1, 1
    t.links.new(g.outputs["Generated"], sep.inputs[0])
    t.links.new(sep.outputs[2], c.inputs[0])
    t.links.new(c.outputs[0], r.inputs[0])
    e = r.color_ramp.elements
    e[0].position, e[1].position = 0.35, 0.75
    e[0].color, e[1].color = (*kit.srgb(floor), 1), (*kit.srgb(sky), 1)
    t.links.new(r.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength * 0.55
    a = bpy.data.lights.new("Front", "AREA")
    a.shape, a.size, a.size_y, a.energy, a.color = "RECTANGLE", 60, 25, 9000 * front * strength, kit.srgb("#fff6ec")
    o = bpy.data.objects.new("Front", a)
    bpy.context.scene.collection.objects.link(o)
    o.location = (-15, -45, 28)
    o.rotation_euler = (Vector((5, 3, 0)) - o.location).to_track_quat("-Z", "Y").to_euler()
    o.visible_glossy = False


# The classroom has a row of these. Between them is wall, and there it is shady.
WINDOWS = (6, 37, 68, 99, 130, 161)
CELL = 31.0


def frame(middle, wide=17.0, high=13.4, columns=3, rows=3, bar=0.85, away=46.0):
    """A window frame in the way of the sun, so that its light falls around this spot on the desk. Only its shadow matters.

    It hangs high above everything, or tall things would stick through it. It shades its own stretch of CELL units and nothing further left or right, so that several can stand in a row.
    """
    side = SUN.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(SUN).normalized()
    m = Matrix.Translation(Vector(middle) - SUN * away) @ Matrix((side, up, -SUN)).transposed().to_4x4()
    dark = kit.Mat("Frame", "#d8cdb8")
    w, h, end = wide / 2, high / 2, CELL / 2 * abs(up.x) + 0.3  # A little over its neighbours, or a line of sun gets in between.
    parts = [(-60, -w, -end, end), (w, 60, -end, end), (-w, w, h, end), (-w, w, -end, -h)]
    parts += [(-w + wide * i / columns - bar / 2, -w + wide * i / columns + bar / 2, -h, h) for i in range(1, columns)]
    parts += [(-w, w, -h + high * i / rows - bar / 2, -h + high * i / rows + bar / 2) for i in range(1, rows)]
    out = []
    for x0, x1, y0, y1 in parts:
        o = kit.box(x0, x1, y0, y1, -0.1, 0.1, dark, 0, name="WindowShade")
        o.matrix_world = m
        o.visible_camera = o.visible_glossy = o.visible_diffuse = o.visible_transmission = False
        out.append(o)
    return out


def classroom(window=()):
    """window: the X where the light of each one falls. Without any the sun simply shines."""
    sun()
    glow()
    for x in window:
        frame((x, 1.5, 0))


# ---- film ----

def curve(x, exposure=1.0):
    """From light to what a screen shows (linear). Soft in the highlights, never quite black, like a photograph on warm film."""
    x = np.maximum(x * exposure, 0)
    bright = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    return np.clip(0.62 * bright + 0.38 * x / (1 + 0.32 * x), 0, 1)


def film(scene, path, exposure=1.0):
    """Renders the picture and develops it."""
    raw = str(path) + ".exr"
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = raw
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(raw)
    a = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)
    kit._save(kit._to_srgb(curve(a[..., :3], exposure)), path, 92)
    return a
