#!/usr/bin/env python3
"""Draws every picture of the level 1 stage in crayon: walls, floors, front faces, props and hazards.

    python3 Tools/Art/draw_stage.py                 all of them, on every processor core
    python3 Tools/Art/draw_stage.py Eraser BackSill only these

Writes Assets/_Project/Art/Stage/{Back,Floor,Front}*.png and Assets/_Project/Art/Props/*.png. Page.png and Floor.png in
Art/Stage are older pictures and are left alone. Each picture has its own fixed random seed, so a run only changes the
pictures whose code changed. Needs Python 3 with numpy and Pillow.

Swapping in better art: save a picture with the same name, the same shape and the same units (stage_props.py says how
wide and high each one is), then take its name out of the list so a later run does not draw over it.
"""
import sys
from multiprocessing import Pool
import stage_ground
import stage_props
import stage_walls

JOBS = {f.__name__: (folder, f) for folder, module in (("Stage", stage_walls), ("Stage", stage_ground), ("Props", stage_props)) for f in module.ALL}


def draw(name):
    folder, make = JOBS[name]; out = make().save(folder)
    return "wrote %s" % out.name


if __name__ == "__main__":
    names = sys.argv[1:] or list(JOBS); wrong = [n for n in names if n not in JOBS]
    if wrong: sys.exit("Never heard of %s. Pick from: %s" % (", ".join(wrong), ", ".join(JOBS)))
    with Pool() as pool:
        for line in pool.imap_unordered(draw, names, 1): print(line, flush=True)
