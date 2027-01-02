"""Level 3, the cafeteria: which zone makes what. level.py runs this with --level 3, inside Blender.

Every zone is a file of its own, and each of them has:

    parts(lv)      adds its ground and whatever only decorates, with lv.part(...). lv is level.py itself.
    BLOCKS         for each kind of obstacle it makes: a function that gets the block of level3.json and returns (make, ahead).
                   make() returns objects standing on Z = 0 around X = 0. ahead is how far its middle is behind the front of the
                   block, or None for the middle of the block. What is deeper than its box sticks out behind the path.
    wall(width)    builds the far wall for backdrops_cafe.py

What more than one zone needs (checkered paper, brushed steel, the colours of the trays) is in cafe_shared.py.
"""
import importlib
import os

# PCF_ZONES="cafe_bench cafe_table" builds only these, for working on one zone without waiting for the others.
ZONES = [importlib.import_module(n) for n in os.environ.get("PCF_ZONES", "cafe_bench cafe_table cafe_serving cafe_belt cafe_counter").split()]
# Plain stand-ins for the far walls, so that the light bounces the way it would: from, to, height of the floor, colour.
FAR = ((-20, 30, 1.2, "#ecd9a8"), (30, 68, 2.2, "#ecd9a8"), (68, 108, 3.4, "#e2d2b0"), (108, 144, 0.8, "#e6dabd"), (144, 184, 2.0, "#e4d8c0"))


def belt(x):
    """How far back heroes walk."""
    return 5.5 if x < 106 else 6.0


def blocks(lv):
    kinds = {k: f for z in ZONES for k, f in z.BLOCKS.items()}
    for i, b in enumerate(lv.RULES["blocks"]):
        x, mid = (b["x0"] + b["x1"]) / 2, (b["z0"] + b["z1"]) / 2
        if b["kind"] not in kinds and "PCF_ZONES" in os.environ:
            continue
        make, ahead = kinds[b["kind"]](b)
        y = mid if b.get("breaks") or ahead is None else b["z0"] + ahead
        lv.part("Block%02d" % i, b["x0"], b["x1"], lambda m=make, x=x, y=y: lv.at(m(), x, y, lv.base(x)), "loose" if b.get("breaks") else "block", mid, i, (x, mid, lv.base(x)))


def build(lv):
    for z in ZONES:
        z.parts(lv)
    blocks(lv)


def lit():
    """Things that tumble, and so are lit while the game runs."""
    import cafe_counter
    return (("Meatball", cafe_counter.meatball),)
