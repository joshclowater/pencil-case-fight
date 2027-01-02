"""Builds a whole level out of real things, lights it, photographs every part and writes Assets/.../Diorama/Level (or Level2, Level3).

photograph.py runs this, and takes care of Blender when it crashes. By hand:

    blender -b --factory-startup -P level.py -- --look 0 folder    one picture of the level as the game shows it at this X
    blender -b --factory-startup -P level.py -- --only DeskA Set03 photographs of just these parts
    blender -b --factory-startup -P level.py -- --check            finds things that pass through each other or stand in the way
    blender -b --factory-startup -P level.py -- --sun              only the map of where the sun gets in
    blender -b --factory-startup -P level.py -- --lit              the props that roll, tumble and spin, into Diorama/Props
    blender -b --factory-startup -P level.py -- --sizes Hooks      how big things are in centimetres, to compare with SIZES in real.py
    blender -b --factory-startup -P level.py -- --index            only the list of parts that Unity reads

With --level 2 before any of these it is about level 2, the hallway: its zones are in hallway.py and the hall_*.py files. Level 3 is
the cafeteria, in cafeteria.py and the cafe_*.py files. The ground(), blocks(), sets() and loose() below are those of level 1.

Where things stand comes from level.json, level2.json and level3.json, which Unity writes (Pencil Case > Export Level For Blender), so obstacles are
exactly where the rules have them. What only decorates is listed in SETS below. X is the game's X, Y its Z and Z its Y.
"""
import json
import math
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import backdrops_books
import kit
import light
import shoot
import things_art as art
import things_books as books
import things_boss as boss
import things_cubby as cubby
import things_sill as sill
from real import *

HERE = Path(__file__).resolve().parent
LEVEL = int(sys.argv[sys.argv.index("--level") + 1]) if "--level" in sys.argv else 1
RULES = json.loads((HERE / ("level.json" if LEVEL == 1 else "level%d.json" % LEVEL)).read_text())
if LEVEL > 1:
    shoot.LEVEL = kit.ART / ("Level%d" % LEVEL)
FRONT, BACK, APRON, WALL = -0.6, 6.8, -5.5, 9.4  # Where things to walk on end in front and behind, the front of the table, and where the walls stand.
MIDDLE = (FRONT + BACK) / 2


def base(x):
    """How high the floor is, without anything on it."""
    g = RULES["ground"]
    for a, b in zip(g, g[1:]):
        if a["x"] <= x < b["x"]:
            return a["y"] + (b["y"] - a["y"]) * (x - a["x"]) / (b["x"] - a["x"])
    return g[-1]["y"] if x >= g[-1]["x"] else g[0]["y"]


def belt_max(x):
    """How far back heroes walk at this X, from the exported ground bounds."""
    g = RULES["ground"]
    for a, b in zip(g, g[1:]):
        if a["x"] <= x < b["x"]:
            if "zMax" in a and "zMax" in b:
                return a["zMax"] + (b["zMax"] - a["zMax"]) * (x - a["x"]) / (b["x"] - a["x"])
            break
    else:
        end = g[-1] if x >= g[-1]["x"] else g[0]
        if "zMax" in end:
            return end["zMax"]
    return PLACE.belt(x) if LEVEL > 1 else BELT[1] if x > 121 else BELT[0]


def slab(x0, x1, y0, y1, z0, z1, name="Shape"):
    return box(x0, x1, y0, y1, z0, z1, None, 0, name=name)


class Part:
    """One piece of the level. order: ground, block (with its number), set, or loose for things that move."""

    def __init__(self, name, x0, x1, make, order="ground", z=0.0, block=-1, origin=None, clear=False, shape=None, ppu=None, samples=64, sides=True, alone=False, wide=None, share=None):
        self.name, self.x0, self.x1, self.make, self.order, self.z, self.block = name, x0, x1, make, order, z, block
        self.origin, self.clear, self.shape, self.samples, self.sides, self.alone = origin or (0, 0, 0), clear, shape, samples, sides, alone
        self.share = share  # Parts with the same word here are pieces of one surface, which is only made once.
        # Floors and walls are taken straight, everything else through the game's own camera. See shoot.py.
        self.wide = order == "ground" if wide is None else wide
        self.ppu = ppu or (176 if self.wide else 150)

    @property
    def floor(self):
        return None if self.wide else 0.0 if self.alone else base((self.x0 + self.x1) / 2)


PARTS = []


def part(*a, **k):
    PARTS.append(Part(*a, **k))


# ---- the ground ----

def ground():
    top = lambda x0, x1, y, z, y0=APRON: [slab(x0, x1, y0, y, z - 0.02, z)]
    for name, a, b in (("DeskA", -20, -4), ("DeskB", -4, 10), ("DeskC", 10, 23), ("DeskD", 23, 39)):
        extra = (lambda: at(boss.desk_edge(39, APRON, WALL), 0, 0, 2.0)) if b == 39 else (lambda: [])
        part(name, a, b, lambda a=a, b=b, extra=extra: at(boss.planks(a, b, APRON, WALL, seed=5), 0, 0, 2.0) + extra(), shape=lambda a=a, b=b: top(a, b, WALL, 2.0) + ([slab(38.9, 39.3, APRON, WALL, 1.3, 2.0)] if b == 39 else []), sides=b == 39)
    # Flat things that one simply walks over.
    part("Pencil", 6.6, 10.6, lambda: at(pencil(), 8.6, 1.1, 2.0, turn=17), wide=False)
    part("Pads", 18, 23, lambda: at(books.pad_ramp(5.0, 1.2, BACK - FRONT), 20.5, MIDDLE, 2.0))
    part("Textbooks", 23, 39, lambda: at(books.textbooks(16.0, BACK - FRONT, 1.2), 31, MIDDLE, 2.0))
    part("Slide", 39, 46, lambda: at(books.drawing_board(7.0, 3.2, BACK - FRONT, "clip"), 42.5, MIDDLE, 0))
    puddles = dict(enumerate(RULES["surfaces"]))

    def wet(a, b):
        out, paints = [], 0
        for i, s in puddles.items():
            kind = "glue" if s["kind"] == "Glue" else ("blue", "pink")[paints % 2]
            paints += s["kind"] == "Paint"
            if a <= s["x"] < b:
                out += at(art.puddle(kind), s["x"], s["z"], base(s["x"]))
        return out
    for name, a, b in (("RugA", 35, 54), ("RugB", 54, 69.5), ("RugC", 69.5, 85)):
        part(name, a, b, lambda: cubby.rug(46, 77, y1=WALL) + cubby.fringe(46, 77) + cubby.floorboards(35, 85, APRON, WALL) + wet(35, 85), share="rug", shape=lambda a=a, b=b: top(a, b, WALL, -0.08) + [slab(max(a, 46), min(b, 77), FRONT, WALL, -0.08, 0.0)], sides=False)
    part("BoxesA", 77, 81, lambda: at(cubby.shoebox(4.0, BACK - FRONT, 1.3), 79, MIDDLE, 0))
    part("BoxesB", 81, 85, lambda: at(cubby.shoebox(4.0, BACK - FRONT, 2.6, None), 83, MIDDLE, 0))
    for name, a, b in (("SillA", 85, 99), ("SillB", 99, 113)):
        part(name, a, b, lambda: at(sill.sill(85, 113, FRONT, WALL), 0, 0, 4.0) + [soft_box(x - 0.03, x + 0.03, y, WALL, z0, z1, sill.cream(), 0.02, 2, "End") for x in (85.0, 113.0) for y, z0, z1 in ((FRONT + 0.03, 3.47, 3.98), (FRONT + 0.28, -5, 3.47))], share="sill", shape=lambda a=a, b=b: [slab(a, b, FRONT, WALL, 3.45, 4.0), slab(a, b, FRONT + 0.25, WALL, -5, 3.45)])
    part("Easel", 113, 121, lambda: at(books.drawing_board(8.0, 3.2, BACK - FRONT, "easel"), 117, MIDDLE, 0.8))
    part("PaperOak", 111, 122, lambda: at(boss.planks(111, 122, APRON, WALL, seed=8), 0, 0, 0.76), shape=lambda: top(111, 122, WALL, 0.76), sides=False)
    # Whatever lies on the paper has pressed it down.
    pressed = tuple((s["x"], s["z"], s["halfX"], s["halfZ"]) for s in puddles.values()) + ((137.6, -3.1, 3.2, 2.4), (126.2, 2.4, 2.5, 1.3))
    for name, a, b in (("PaperA", 121, 137), ("PaperB", 137, 152.2)):
        part(name, a, b, lambda: at(art.kraft(121, 152.2, APRON, WALL, flat=pressed), 0, 0, 0.8) + wet(121, 152.2), share="paper", shape=lambda a=a, b=b: top(a, b, WALL, 0.8), sides=False)
    part("Step", 149, 151, lambda: at(books.small_step(2.0, BACK - FRONT, 0.3), 150, MIDDLE, 0.8))
    for name, a, b in (("OakA", 151, 168), ("OakB", 168, 185)):
        part(name, a, b, lambda a=a, b=b: at(boss.planks(a, b, APRON, WALL, seed=11), 0, 0, 1.45) + ([soft_box(151, 151.12, APRON, WALL, 0.75, 1.45, tabletop("#a06f42", 90), 0.03, 2)] if a == 151 else []), shape=lambda a=a, b=b: [slab(a, b, APRON, WALL, 0.75, 1.45)])
    part("Sketchbook", 156.5, 167.5, lambda: at(books.open_sketchbook(11.0, 7.0, 0.36), 162, 2.75, 1.44))


# ---- obstacles ----

def blocks():
    clip = 0
    seeds = 0
    for i, b in enumerate(RULES["blocks"]):
        k, x, w, deep = b["kind"], (b["x0"] + b["x1"]) / 2, b["x1"] - b["x0"], b["z1"] - b["z0"]
        z, y, down = b["z0"], (b["z0"] + b["z1"]) / 2, b["top0"] > b["top1"]
        make = {
            "Eraser": lambda i=i: at(eraser(w=1.62, d=0.70, h=0.31), turn=(19, 24)[i % 2]),  # A quarter bigger than real ones, and 2 mm lower than the rules say.
            "Pencil": lambda: at(pencil(length=3.8), 0, 0, 0, turn=86),
            "CrayonBox": lambda: art.crayon_carton(),
            "RulerRamp": lambda down=down: cubby.ruler_ramp(down),
            "Lunchbox": lambda: cubby.lunchboxes(),
            "ToyBlock": lambda: cubby.toy_block("A"),
            "PlantPot": lambda n=i % 3: sill.plant(n + 1),
            "Paperclip": lambda w=w, d=deep, h=b["top0"] - base(x), n=1 + (x > 105): sill.clips(w, d, h, n),
            "BookBridge": lambda: books.bridge(),
            "Palette": lambda: art.paint_tray(),
            "SketchbookTerrace": lambda: books.terrace(),
            "Dictionary": lambda s=1 if x < 162 else -1: books.dictionary_stack(s),
        }[k]
        # Things that are deeper than their box are made with their front where the box begins; the rest of them is behind the path.
        ahead = {"RulerRamp": 0.85, "Lunchbox": 0.85, "SketchbookTerrace": 0.85, "BookBridge": 0.8}.get(k, deep / 2)
        name = "Block%02d" % i
        if b.get("breaks"):
            part(name, b["x0"], b["x1"], lambda m=make, x=x, y=y: at(m(), x, y, base(x)), "loose", y, i, (x, y, base(x)))
        else:
            part(name, b["x0"], b["x1"], lambda m=make, x=x, y=z + ahead: at(m(), x, y, base(x)), "block", y, i, (x, y, base(x)))


# ---- what only decorates ----

def notebook(x0, x1, left, right, seed):
    """One of the giant notebooks that stand at the back of the desk. A real thing, so it is as sharp as its distance allows."""
    before = set(bpy.data.objects)
    backdrops_books.spread(x0, x1, left, right, backdrops_books.paper_mats(), seed)
    bpy.context.view_layer.update()  # Or the wires would forget where they are.
    return at([o for o in bpy.data.objects if o not in before], 0, 8.1, 1.93)


def without_shadow(things):
    """The pencils in the jar of the title screen. On the page behind them their shadow would look like two horns under the wizard's feet."""
    for o in things:
        o.visible_shadow = o.name.startswith("Jar")
    return things


def sets():
    part("NotebookA", -3.4, 17.0, lambda: notebook(-3.4, 17.0, "page1", "page2", 1), "set", 8.2, wide=True, ppu=150, sides=False)  # Sharper, for the opening scene goes close.
    part("NotebookB", 18.2, 38.6, lambda: notebook(18.2, 38.6, "page3", "page4", 2), "set", 8.2, wide=True, ppu=130, sides=False)
    n = [0]

    def put(make, x, y, turn=0.0, clear=False, z=None, half=2.4, name=None):
        height = z if z is not None else base(x) if y > FRONT else {True: 2.0, False: base(x)}[x < 39]
        part(name or "Set%02d" % n[0], x - half, x + half, lambda: at(make(), x, y, height, turn), "set", y, -1, (x, y, height), clear)
        n[0] += 1
    c = lambda f, *a: (lambda: f(*a))
    # Zone 1: the desk
    put(c(books.loose, 0), -6.75, 7.75, 4, half=3.2)
    put(lambda: without_shadow(art.jam_jar("pencils")), 5.6, 6.35, clear=True, half=1.3)
    put(c(art.crayon_carton), 9.6, 6.5, 14)
    put(c(art.scatter, 1, 4, 3.0, 1.4), -1.6, -1.9)
    put(c(art.crayon_carton), 11.4, -2.0, -22)
    put(c(art.jam_jar, "crayons"), 16.6, 6.35, clear=True, half=1.3)
    put(c(art.scatter, 5, 3, 3.0, 1.2), 17.0, -2.2)
    put(c(art.jam_jar, "brushes"), 25.0, 6.4, clear=True, half=1.3)
    put(c(art.crayon_carton), 32.6, 6.5, 170)
    # Zone 2: the cubby
    put(c(cubby.glue_bottle), 61.6, 6.2, clear=True, half=1.0)
    for i, (kind, x) in enumerate((("crayons", 65.9), ("yarn", 69.5), ("markers", 73.1))):
        put(c(cubby.bin, kind), x, 6.7, clear=True, half=2.0)
    put(c(cubby.low_row, 9.6), 69.5, 0.72, half=5.2)
    put(c(cubby.paint_pots), 78.6, 6.3, clear=True, half=1.8)
    put(c(art.scatter, 9, 4, 3.0, 1.0), 56.0, -2.2, z=-0.08)
    # Zone 3: the window sill
    put(c(books.loose, 3), 88.6, 7.4, -5, half=2.8)
    put(c(sill.flower_glass), 92.6, 6.2, clear=True, half=1.0)
    put(c(sill.plant, 2), 111.3, 6.3)  # Leaves room for the fan at 108.7, which the game puts there itself.
    # Zone 4: the art table
    put(c(art.jam_jar, "brushes"), 122.7, 7.2, clear=True, half=1.3)
    put(c(art.jam_jar, "crayons"), 124.6, 7.0, clear=True, half=1.3)
    put(c(cubby.paint_pots), 128.8, 7.0, clear=True, half=1.8)
    put(c(art.crayon_carton), 127.2, -2.1, -16)
    put(c(art.drawing, "sun"), 137.6, -3.1, 7, half=3.4, z=0.83)
    put(c(art.jam_jar, "brushes"), 145.3, 7.1, clear=True, half=1.3)
    put(c(boss.boss_sign), 147.6, 6.9, clear=True, half=1.6)
    put(c(art.scatter, 12, 4, 3.2, 1.3), 146.0, -2.0, z=0.83)
    # Zone 5: the throne
    put(c(books.stand), 162.0, 7.7, z=1.45, half=2.8, name="Stand")
    # Small things everybody knows, to tell how big the books are.
    put(c(art.jam_jar, "pencils"), 157.6, 7.5, clear=True, half=1.3, z=1.45)
    put(c(art.scatter, 21, 1, 2.1, 0.9), 166.1, 7.2, half=1.2, z=1.45)
    # Behind everything the wall begins, and things that stand there shade it.


def loose():
    """Things that move or come and go. They are photographed on their own spot, or in the open sun."""
    for name, make, y, z, turn in (("Spring", sill.spring_eraser, 2.7, 0, 0), ("PencilCase", boss.pencil_case, 7.7, 1.0, 0), ("Broken", art.carton_broken, 2.0, 0, 0),
                                   ("PaperPlane", art.paper_plane, 1.7, 0.8, 0), ("Fan", sill.fan_body, 6.8, 0, -52)):
        part(name, -2, 2, lambda m=make, y=y, z=z, t=turn: at(m(), 0, y, z, turn=t), "loose", origin=(0, y, z), alone=True, ppu=260 if name == "PencilCase" else None)  # The treasure is looked at closely.


if LEVEL == 1:
    ground(); blocks(); sets(); loose()
else:
    PLACE = __import__({2: "hallway", 3: "cafeteria"}[LEVEL])
    PLACE.build(sys.modules[__name__])


# ---- the room around it ----

def walls():
    """Plain stand-ins for the far walls, so that the light bounces the way it would."""
    out = []
    for a, b, z, c in PLACE.FAR if LEVEL > 1 else ((-14, 40, 2, "#e9e0cd"), (46, 85, -0.1, "#b98a58"), (85, 121, 4, "#e3d3b4"), (121, 151, 0.8, "#e2d0b2"), (151, 185, 1.45, "#ddd3c2")):
        out.append(box(a, b, 11.5, 11.7, z, z + 16, Mat("Far" + c, c), 0, name="FarWall"))
    return out


def room(x0, x1, but=None):
    """Everything near this stretch. Returns the objects of each part."""
    kit.reset(3)
    made, shared = {}, {}
    for p in PARTS:
        if p.alone or p.order == "loose" and p is not but or p.x1 < x0 - 9 or p.x0 > x1 + 7:
            continue
        if p.share and p.share not in shared:
            shared[p.share] = p.make()
        made[p.name] = shared[p.share] if p.share else p.make()
    walls()
    light.classroom(light.WINDOWS)
    return made


def outside(p):
    """For things that move: on a pale floor nobody sees, in the full sun."""
    kit.reset(3)
    out = p.make()
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ Vector(c)).z for o in out for c in o.bound_box)
    f = box(-30, 30, -30, 30, low - 0.5, low - 0.01, Mat("Any", "#cdb08c"), 0, name="AnyFloor")
    f.visible_camera = False
    light.classroom()
    return out


def photograph(wanted):
    for p in [p for p in wanted if p.alone]:
        if p.clear:
            shoot.card(p.name, outside(p), p.ppu, p.samples + 32, p.origin, p.floor)
        else:
            shoot.solid(p.name, outside(p), p.ppu, p.samples, p.origin, floor=p.floor, whole=True)
    inside = sorted((p for p in wanted if not p.alone), key=lambda p: p.x0)
    done = set()
    while inside:
        # As many neighbours as fit into one room, because building it takes a while.
        first = inside[0].x0
        group = [p for p in inside if p.x0 < first + 12]
        inside = [p for p in inside if p not in group]
        still = [p for p in group if p.order != "loose"]
        if still:
            made = room(min(p.x0 for p in still), max(p.x1 for p in still))
            for p in still:
                shape = p.shape() if p.shape else None
                if p.clear:
                    shoot.card(p.name, made[p.name], p.ppu, p.samples + 32, p.origin, p.floor)
                else:
                    shoot.solid(p.name, made[p.name], p.ppu, p.samples, p.origin, p.sides, shape=shape, floor=p.floor, ground=p.order == "ground", aside=8.0 if LEVEL == 1 and 151 < p.x0 < 173 or LEVEL == 2 and 145 < p.x0 < 167 or LEVEL == 3 and 148 < p.x0 < 171 else shoot.ASIDE)  # In the last fight the screen stands still.
                for o in shape or []:
                    bpy.data.objects.remove(o)
        for p in (p for p in group if p.order == "loose"):
            shoot.solid(p.name, room(p.x0, p.x1, p)[p.name], p.ppu, p.samples, p.origin, floor=p.floor, whole=True)


def lit_things():
    return PLACE.lit() if LEVEL > 1 else (("Marker", art.big_marker), ("Chalk", art.chalk_stick), ("DeskFanBlades", sill.fan_blades))


def lit():
    """The things that roll, tumble and spin. Their light changes, so they keep plain colours and are lit while the game runs."""
    for name, make in lit_things():
        kit.reset(3)
        kit.export(name, make(), 512 if name in ("Chalk", "DeskFanBlades") else 1024, ground=False)
        print("SOLID " + name, flush=True)


def write_index():
    if "PCF_ZONES" in os.environ:  # The other zones would vanish from the game.
        print("PARTIAL: only some zones were built, so index.json stays as it is", flush=True)
        return
    out = []
    for p in PARTS:
        b = RULES["blocks"][p.block] if p.block >= 0 else None
        out.append(dict(name=p.name, order=p.order, x0=p.x0, x1=p.x1, z=p.z, block=p.block, clear=p.clear, x=p.origin[0], y=p.origin[2], depth=p.origin[1],
                        width=b["x1"] - b["x0"] if b else 0, height=max(b["top0"], b["top1"]) - p.origin[2] if b else 0, deep=b["z1"] - b["z0"] if b else 0))
    (shoot.LEVEL / "index.json").write_text(json.dumps(dict(parts=out), indent=1))


def check():
    """Finds things that pass through each other, stand in the way of the heroes, or float."""
    from mathutils.bvhtree import BVHTree
    kit.reset(3)
    trees = []
    for p in PARTS:
        if p.order not in ("set", "block") and not (p.order == "loose" and p.block >= 0):
            continue
        out = p.make()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        v, f = [], []
        for o in out:
            d = o.evaluated_get(dg).to_mesh()
            n = len(v)
            v += [o.matrix_world @ q.co for q in d.vertices]
            f += [[n + i for i in q.vertices] for q in d.polygons]
            o.evaluated_get(dg).to_mesh_clear()
        for o in out:
            bpy.data.objects.remove(o)
        a = np.array(v)
        trees.append((p, BVHTree.FromPolygons(v, f), a.min(0), a.max(0), a[a[:, 2] < a[:, 2].min() + 1.2][:, 1].min()))
    bad = 0
    for i, (p, t, lo, hi, foot) in enumerate(trees):
        for q, u, a, b, _ in trees[i + 1:]:
            if not (p.order == q.order == "block") and (np.minimum(hi, b) - np.maximum(lo, a) > 0.01).all() and t.overlap(u):
                bad += 1
                print("CLASH %s and %s around X %.1f, depth %.1f" % (p.name, q.name, (max(lo[0], a[0]) + min(hi[0], b[0])) / 2, (max(lo[1], a[1]) + min(hi[1], b[1])) / 2), flush=True)
        lane = max(belt_max(lo[0]), belt_max((lo[0] + hi[0]) / 2), belt_max(hi[0]))
        if p.order == "set" and hi[1] > 0 and foot < lane - 0.05 and not (LEVEL == 1 and 62 < p.x0 < 76) and not (LEVEL == 2 and 50 < p.x0 < 58):  # There they are why the path is narrow.
            bad += 1
            print("IN THE WAY %s: X %.1f to %.1f reaches forward to depth %.2f, heroes walk up to %.1f" % (p.name, lo[0], hi[0], foot, lane), flush=True)
        if p.order == "set" and abs(lo[2] - p.origin[2]) > 0.12 and "Notebook" not in p.name:
            bad += 1
            print("FLOATS OR SINKS %s by %.2f" % (p.name, lo[2] - p.origin[2]), flush=True)
    print("CHECKED %d things, %d problems" % (len(trees), bad), flush=True)


def sizes(names):
    """Everything in this world is as big as in real life, and this is the ruler: width, depth and height of each thing in centimetres."""
    for p in sorted((p for p in PARTS if not names or any(p.name.startswith(n) for n in names)), key=lambda p: p.x0):
        kit.reset(3)
        out, most = p.make(), {}
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for o in out:
            c = np.array([o.matrix_world @ Vector(q) for q in o.evaluated_get(dg).bound_box])
            n, d = o.name.split(".")[0], (c.max(0) - c.min(0)) * 5
            most[n] = d if n not in most else np.maximum(most[n], d)
        print("SIZES %s at X %.1f: %s" % (p.name, p.x0, "; ".join("%s %s" % (n, " x ".join("%.1f" % q for q in d)) for n, d in sorted(most.items(), key=lambda t: -t[1].sum()))), flush=True)


BELT = (5.5, 6.0)  # How far back heroes walk, before and after the art table begins.


# ---- where the sun gets in ----

SUN_X, SUN_Y, SUN_PPU = (-20.0, 185.0), (-5.5, 6.8), 20


def sun_map():
    """Red: how much sun reaches each spot of the floor. Green: the same with only the windows in the way."""
    s = kit.reset(3)
    w, h = int((SUN_X[1] - SUN_X[0]) * SUN_PPU), int(round((SUN_Y[1] - SUN_Y[0]) * SUN_PPU))
    out = np.zeros((h, w, 3), np.float32)
    white = Mat("White", "#ffffff", "Matte", 1.0)
    step = 41.0
    for n in range(int((SUN_X[1] - SUN_X[0]) / step)):
        x0 = SUN_X[0] + n * step
        for channel in (0, 1):
            s = kit.reset(3)
            white = Mat("White", "#ffffff", "Matte", 1.0)
            xs = sorted(set(round(x0 - 2 + i * 0.5, 2) for i in range(int((step + 4) * 2) + 1)) | set(g["x"] - 0.001 for g in RULES["ground"] if x0 - 2 < g["x"] < x0 + step + 2) | set(g["x"] for g in RULES["ground"] if x0 - 2 < g["x"] < x0 + step + 2))
            v = [(x, y, base(x)) for x in xs for y in (SUN_Y[0] - 1, SUN_Y[1] + 1)]
            floor = mesh("Floor", v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(xs) - 1)], white, smooth=False)
            if channel == 0:
                for p in PARTS:
                    if p.order in ("block", "set") and p.x1 > x0 - 9 and p.x0 < x0 + step + 3:
                        for o in p.make():
                            o.visible_camera = o.visible_diffuse = o.visible_glossy = False
            light.sun(3.0)
            for x in light.WINDOWS:
                light.frame((x, 1.5, 0))
            c = bpy.data.objects.new("Top", bpy.data.cameras.new("Top"))
            s.collection.objects.link(c)
            s.camera = c
            c.data.type, c.data.sensor_fit, c.data.ortho_scale = "ORTHO", "HORIZONTAL", step
            c.location = (x0 + step / 2, sum(SUN_Y) / 2, 60)
            s.render.resolution_x, s.render.resolution_y = int(step * SUN_PPU), h
            s.cycles.samples, s.cycles.max_bounces = 32, 0
            s.render.image_settings.file_format, s.render.image_settings.color_depth = "OPEN_EXR", "16"
            s.render.filepath = str(Path(bpy.app.tempdir) / "sun.exr")
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(s.render.filepath)
            a = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            a = a.reshape(h, -1, 4)[..., 0]
            i = int(n * step * SUN_PPU)
            out[:, i:i + a.shape[1], channel] = np.clip(a / np.percentile(a, 90), 0, 1)
    out[..., 2] = out[..., 1]
    kit._save(out, shoot.LEVEL / "SunMap.jpg", 95)
    print("SUN", out.shape, flush=True)


def look(x, folder, ppu=80, samples=40):
    room(x - 9, x + 9)
    shoot.game(Path(folder) / ("look%03d.jpg" % x), x, base(x), ppu, samples)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args[:1] == ["--level"]:
        args = args[2:]
    if args[:1] == ["--look"]:
        look(float(args[1]), args[2])
    elif args[:1] == ["--sun"]:
        sun_map()
    elif args[:1] == ["--check"]:
        check()
    elif args[:1] == ["--lit"]:
        lit()
    elif args[:1] == ["--sizes"]:
        sizes(args[1:])
    elif args[:1] == ["--index"]:
        write_index()
    elif args[:1] == ["--list"]:
        for p in sorted(PARTS, key=lambda p: (p.alone, p.x0)):  # Neighbours next to each other, so that they are taken in the same room.
            print("PART " + p.name, flush=True)
        for name, _ in lit_things():
            print("LIT " + name, flush=True)
    elif args[:1] == ["--only"]:
        photograph([p for p in PARTS if p.name in args[1:]])
