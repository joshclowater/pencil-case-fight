"""The desk that the map of the school lies on, photographed from straight above. Runs inside Blender.

    blender -b --factory-startup -P Tools/Art/map/desk.py [-- quick]

Writes Tools/Art/map/Desk.jpg, which draw_map.py draws the map on, and the crayon that colours places in. Everything has its real size: the sheet is a piece of drawing paper, 45 by 25 cm, and a
crayon next to it is as long as any other crayon in the game. Needs the scans of fetch_materials.py.
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "diorama"))
import kit  # noqa: E402
import light  # noqa: E402
import real  # noqa: E402
import shoot  # noqa: E402

# The same numbers as in draw_map.py. One unit of the game's canvas is a 39th of a centimetre here, and the picture is larger than any screen.
# Three levels fit on one screen. Every further place makes the sheet 525 longer: now the sign that says more is coming. It all grows to the right.
MORE = 525
PER_CM, WIDE, HIGH, SHEET = 39.0, 2560 + MORE, 1200, (1796 + MORE, 1000)
CANVAS = PER_CM * 5  # Canvas units in one unit of 5 cm.


def spot(x, y):
    """A point on the canvas, counted from the middle of the first screen to the right and up. What lies at the right end moves along with it."""
    return (x + (MORE if x > 0 else 0) - MORE / 2) / CANVAS, y / CANVAS


def sheet():
    """Drawing paper that has been in a school bag: it does not lie quite flat, and two corners curl up."""
    w, h = SHEET[0] / CANVAS, SHEET[1] / CANVAS; nx, ny = 180, 100; rng = np.random.default_rng(4); v = []
    def high(x, y):
        waves = 0.010 * math.sin(x * 1.1 + y * 0.7 + 1) + 0.008 * math.sin(y * 2.1 - x * 0.5)
        curl = 0
        for cx, cy, r, up in ((w / 2, h / 2, 0.95, 0.20), (-w / 2, -h / 2, 0.55, 0.05), (w / 2, -h / 2, 0.5, 0.04)):
            d = max(0.0, 1 - (abs(x - cx) + abs(y - cy)) / r); curl += up * d * d
        return 0.022 + waves + curl
    rough = [[rng.normal(0, 0.0035) for _ in range(240)] for _ in range(4)]
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - 0.5) * w, (j / ny - 0.5) * h
            if i in (0, nx): x += rough[i // nx][j]
            if j in (0, ny): y += rough[2 + j // ny][i]
            v.append((x, y, high(x, y)))
    f = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    o = kit.mesh("Sheet", v, f, real.paper("#fbf6ea", 0.22)); thick = o.modifiers.new("Thick", "SOLIDIFY"); thick.thickness = 0.008
    return o


def tape(x, y, turn, long=1.35):
    """Paper tape over the edge of the sheet."""
    m = kit.Mat("Tape", "#ecd9a4", "Matte", 0.7).mottle(0.03, 5); m.bump(m.noise((1, 14, 1), 9, 3, 0.6), 0.25, 0.006); m.b.inputs["Alpha"].default_value = 0.90
    n, r = 40, np.random.default_rng(int(abs(x) + abs(y))); w = 0.36; v, f = [], []
    for i in range(n + 1):
        for s in (-1, 1):
            zig = (0.02 * (i % 2)) if i in (0, n) else 0
            v.append(((i / n - 0.5) * long + zig, s * w / 2 + r.normal(0, 0.002), 0.085 + 0.006 * math.sin(i * 0.9)))
    f = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)]
    px, py = spot(x, y)
    return kit.move([kit.mesh("Tape", v, f, m)], (px, py, 0), turn=turn)


def put(things, x, y, turn, z=0.0):
    px, py = spot(x, y)
    return real.at(things, px, py, z, turn)


def shavings(x, y, seed):
    """Curls from a pencil sharpener."""
    rng = np.random.default_rng(seed); wood, edge = real.veneer("#dcb588", 0, 1.0), real.painted("#d9a02e", 0.4)
    for _ in range(7):
        a0, far, r0 = rng.uniform(0, math.tau), rng.uniform(1.6, 3.6), rng.uniform(0.07, 0.15); px, py = spot(x + rng.normal(0, 46), y + rng.normal(0, 30)); inner, outer, rim = [], [], []
        for i in range(25):
            a = a0 + far * i / 24; r = r0 * (1 + 0.25 * i / 24); up = 0.03 + 0.05 * abs(math.sin(a * 1.3 + 1))
            for ring, k, z in ((inner, 0.35, up + 0.05), (outer, 1.0, up), (rim, 1.10, up - 0.004)): ring.append((px + math.cos(a) * r * k, py + math.sin(a) * r * k, z))
        for a, b, m in ((inner, outer, wood), (outer, rim, edge)):
            o = kit.mesh("Shaving", a + b, [(i, i + 1, 26 + i, 25 + i) for i in range(24)], m); s = o.modifiers.new("Thick", "SOLIDIFY"); s.thickness = 0.006


def desk():
    w, h = WIDE / CANVAS / 2 + 1, HIGH / CANVAS / 2 + 1
    kit.box(-w, w, -h, h, -0.5, 0, real.tabletop(), 0)
    sheet()
    tape(-860, 468, 42); tape(-872, -462, -40); tape(868, -466, 38)  # The fourth corner has come loose.
    # What the child drew it with. All of it lies around the edges, where the game writes nothing.
    put(real.crayon("#2f6fb4"), -842, -330, 74); put(real.crayon("#c22f33"), -925, -70, 97); put(real.crayon("#4f9a46"), 905, -250, 112)
    put(real.pencil(), 842, 505, -5); put(real.eraser(), 958, 60, 82)
    put(real.crayon_box(real.CRAYONS[:5]), -1118, 462, -14)
    shavings(895, 462, 3)
    for x, y, turn, c in ((-1130, -260, 30, "#e3b72e"), (-1180, -420, 120, "#5d3f97"), (1120, -420, 20, "#e2682c"), (1110, 330, 75, "#d0567f")): put(real.crayon(c), x, y, turn)


def lone_crayon():
    """The crayon that colours in a place that has just opened. It stands on its point, leaning to the upper right, and its point is in the lower left corner."""
    kit.reset(6); long = real.size("crayon")[0]
    kit.move(kit.move(real.crayon("#e2682c"), (-long / 2, 0, 0), turn=0), (0, 0, 0.05), turn=180 + 52, roll=-24)
    light.sun(4.3, 2.2); light.glow(1.35); c = shoot._camera(); px = 480; c.data.ortho_scale = 1.9
    c.matrix_world = Matrix.Translation(Vector((0.76, 0.76, 60))); rgb, solid = shoot._take(px, px, 160)
    rgb = shoot.grow(kit._to_srgb(light.curve(rgb, 1.0)), solid); im = bpy.data.images.new("Crayon", px, px, alpha=True); im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(np.float32(np.dstack([rgb, solid])).ravel()); im.filepath_raw = str(kit.ART.parent / "Map/Crayon.png"); im.file_format = "PNG"; im.save(); print("PHOTO Crayon", flush=True)


if __name__ == "__main__":
    lone_crayon()
    if "crayon" in sys.argv: sys.exit()
    quick = "quick" in sys.argv; kit.reset(5); desk()
    light.sun(4.3, 2.2); light.glow(1.35)
    s, c = bpy.context.scene, shoot._camera(); k = 0.5 if quick else 1.5
    c.data.ortho_scale = WIDE / CANVAS; c.matrix_world = Matrix.Translation(Vector((0, 0, 60)))
    rgb, _ = shoot._take(int(WIDE * k), int(HIGH * k), 32 if quick else 160)
    kit._save(kit._to_srgb(light.curve(rgb, 1.0)), HERE / "Desk.jpg", 95); print("PHOTO Desk", rgb.shape, rgb.mean(), flush=True)
