"""Level 2, the hallway: which zone makes what. level.py runs this with --level 2, inside Blender.

Every zone is a file of its own, and each of them has:

    parts(lv)      adds its ground and whatever only decorates, with lv.part(...). lv is level.py itself.
    BLOCKS         for each kind of obstacle it makes: a function that gets the block of level2.json and returns (make, ahead).
                   make() returns objects standing on Z = 0 around X = 0. ahead is how far its middle is behind the front of the
                   block, or None for the middle of the block. What is deeper than its box sticks out behind the path.
    wall(width)    builds the far wall for backdrops_hall.py
"""
import importlib
import os

# PCF_ZONES="hall_tray hall_hooks" builds only these, for working on one zone without waiting for the others.
ZONES = [importlib.import_module(n) for n in os.environ.get("PCF_ZONES", "hall_tray hall_hooks hall_lockers hall_fountain hall_trophy").split()]
# Plain stand-ins for the far walls, so that the light bounces the way it would: from, to, height of the floor, colour.
FAR = ((-20, 30, 3.0, "#3f5a4c"), (30, 62, 1.4, "#c9a878"), (62, 104, 3.4, "#5f7688"), (104, 139, 0.0, "#e4d6bb"), (139, 180, 2.0, "#a8774a"))


def belt(x):
    """How far back heroes walk."""
    return 4.3 if x < 27 else 4.6 if 51 < x < 58 else 5.5 if 58 < x < 104 else 5.6 if x < 58 else 6.0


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
    import hall_fountain
    return (("TennisBall", hall_fountain.tennis_ball), ("Apple", hall_fountain.apple))
