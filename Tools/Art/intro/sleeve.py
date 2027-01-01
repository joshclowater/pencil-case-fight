"""The sleeve for the hand of the opening scene: scanned cotton jersey over the arm, in the light of the classroom.

    blender -b --factory-startup -P Tools/Art/intro/sleeve.py [-- quick]

Writes Tools/Art/intro/Sleeve.png in the frame of hand.py, which lays it over the photograph. Needs the scans of fetch_materials.py.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "diorama"))
import kit  # noqa: E402
import light  # noqa: E402
import shoot  # noqa: E402

WIDE, TIP, SIZE = 11.0, (1.2, 1.0), 2048
RIGHT, UP, AWAY = [np.array(v) for v in shoot._axes(0)]
START, LEAN, LONG = np.array((2.80, -2.36)), math.radians(-48.7), 11.0  # Where the cuff begins, seen from the point of the pencil.


def fabric():
    m = kit.Mat("Jersey", "#35618f", "Matte", 0.95); t = m.t; tex = HERE.parent / "diorama/materials/tex"
    place = m.node("ShaderNodeMapping"); m.link(m.node("ShaderNodeUVMap").outputs[0], place.inputs["Vector"]); place.inputs["Scale"].default_value = (2.0, 0.62, 1)
    def scan(name, color=False):
        n = m.node("ShaderNodeTexImage"); n.image = bpy.data.images.load(str(tex / ("cotton_jersey_%s.jpg" % name)))
        if not color: n.image.colorspace_settings.name = "Non-Color"
        m.link(place.outputs[0], n.inputs[0]); return n.outputs["Color"]
    grey = m.node("ShaderNodeHueSaturation"); grey.inputs["Saturation"].default_value = 0; m.link(scan("color", True), grey.inputs["Color"])
    lift = m.node("ShaderNodeMapRange"); m.link(grey.outputs[0], lift.inputs["Value"]); lift.inputs["From Min"].default_value, lift.inputs["From Max"].default_value, lift.inputs["To Min"].default_value, lift.inputs["To Max"].default_value = 0.0, 0.8, 0.45, 1.25
    dye = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); dye.inputs["Factor"].default_value = 1; dye.inputs["A"].default_value = (*kit.srgb("#4a6f95"), 1); m.link(lift.outputs[0], dye.inputs["B"]); 
    # Heather: pale and dark fibres spun together.
    flecks = m.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY"); flecks.inputs["Factor"].default_value = 1; m.link(dye.outputs["Result"], flecks.inputs["A"])
    m.link(m.ramp(m.noise((1, 1, 1), 26, 6, 0.85), [(0.30, "#a9adb4"), (0.50, "#e6e8ea"), (0.72, "#ffffff")]), flecks.inputs["B"]); m.paint(flecks.outputs["Result"])
    m.bump(scan("height"), 1.0, 0.03); m.bump(m.noise((1, 1, 1), 30, 5, 0.8), 0.5, 0.012); m.b.inputs["Sheen Weight"].default_value = 0.05; m.b.inputs["Sheen Roughness"].default_value = 0.45
    return m


def tube():
    """Soft folds that run slantwise round the arm, closest together behind the cuff, where a sleeve that is pushed up gathers."""
    rng = np.random.default_rng(12); n = 420; s = np.concatenate([[0.05, 0.015, 0.0, 0.012, 0.035], np.linspace(0.06, LONG, 1500)]); a = np.arange(n) / n * 2 * np.pi
    bend = LEAN - np.radians(22) * np.clip((s - 0.4) / 3.6, 0, 1) ** 1.2; step = np.diff(s, prepend=s[0]); step[:5] = 0
    mid = START + np.c_[np.cumsum(np.cos(bend) * step), np.cumsum(np.sin(bend) * step)] + np.c_[np.cos(LEAN) * s, np.sin(LEAN) * s] * (np.arange(len(s)) < 5)[:, None]
    cuff = np.clip((0.66 - s) / 0.05, 0, 1); base = np.interp(s, [0, 0.66, 0.80, 1.3, 3, 7, LONG], [0.535, 0.545, 0.60, 0.645, 0.72, 0.86, 1.0]); base[:5] = (0.49, 0.50, 0.518, 0.53, 0.535)
    loose = np.clip((s - 0.68) / 0.25, 0, 1); q = np.zeros((len(s), n)); S, T = np.meshgrid(s, a, indexing="ij")
    for _ in range(74):  # One fold: a ridge with a start and an end, somewhere round the arm.
        c, at = (rng.exponential(1.1) + 0.72 if rng.random() < 0.7 else rng.uniform(1, 8)), rng.uniform(0, 2 * np.pi); tilt, wide, far, high = rng.uniform(-0.42, 0.42), rng.uniform(0.03, 0.10), rng.uniform(0.4, 1.2), rng.uniform(0.012, 0.050)
        d = (T - at + np.pi) % (2 * np.pi) - np.pi; x = (S - c - tilt * d + 0.06 * np.sin(2.3 * d + c)) / wide; q += high * (np.exp(-x ** 2) - 0.55 * np.exp(-((x - 1.5) / 1.3) ** 2)) * np.exp(-(d / far) ** 2)
    ribs = 0.011 * np.abs(np.sin(T * 42)) ** 0.7
    r = base[:, None] + q * loose[:, None] + ribs * cuff[:, None] + 0.012 * np.sin(3 * T + 1) * loose[:, None]
    side = np.c_[-np.sin(bend), np.cos(bend)]
    # The elbow is nearer to us than the hand, so the cuff is seen a little from above and its edge is round.
    p = mid[:, None, :] + side[:, None, :] * (r * np.cos(a))[..., None] - np.c_[np.cos(bend), np.sin(bend)][:, None, :] * (0.26 * r * np.sin(a))[..., None]; deep = r * np.sin(a)
    v = (p[..., 0, None] * RIGHT + p[..., 1, None] * UP - deep[..., None] * AWAY).reshape(-1, 3)
    i, k = np.meshgrid(np.arange(len(s) - 1), np.arange(n), indexing="ij"); nx = (k + 1) % n; f = np.stack([i * n + k, i * n + nx, (i + 1) * n + nx, (i + 1) * n + k], -1).reshape(-1, 4)
    o = kit.mesh("Sleeve", [tuple(x) for x in v], [tuple(x) for x in f], fabric(), 0); uv = o.data.uv_layers.new(name="UV"); k = k.ravel(); i = i.ravel()
    u = np.stack([k, k + 1, k + 1, k], 1) / n; w = np.stack([s[i], s[i], s[i + 1], s[i + 1]], 1); data = np.stack([u, w], -1).reshape(-1, 2).astype(np.float32)
    uv.data.foreach_set("uv", data.ravel())
    return o


if __name__ == "__main__":
    quick = "quick" in sys.argv; kit.reset(3); tube(); light.sun(5.6, 3.0); light.glow(1.35)
    size = SIZE // 2 if quick else SIZE
    for _ in range(4):
        rgb, solid = shoot._render((-TIP[0], TIP[1] - WIDE), (WIDE - TIP[0], TIP[1]), 0, size / WIDE, 32 if quick else 160, Vector((0, 0, 0)))
        if solid[-40:, :40].max() < 0.01: break  # Now and then the graphics card hands back a picture full of haze.
    rgb = shoot.grow(kit._to_srgb(light.curve(rgb, shoot.EXPOSURE)), solid); h, w = solid.shape
    im = bpy.data.images.new("Sleeve", w, h, alpha=True); im.alpha_mode = "STRAIGHT"; im.pixels.foreach_set(np.float32(np.dstack([rgb, solid])).ravel())
    im.filepath_raw = str(HERE / "Sleeve.png"); im.file_format = "PNG"; im.save(); print("PHOTO Sleeve", w, h, flush=True)
