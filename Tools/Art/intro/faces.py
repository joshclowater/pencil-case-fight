#!/usr/bin/env python3
"""Faces and other changes to existing drawings that only the opening scene needs.

    python3 Tools/Art/intro/faces.py

Writes into Art/Intro: the wizard laughing, the shapes of the gaps that the wizard and the cat leave in the page, and the pencil's
colours once the wizard has it. Run cut_enemies.py, strokes.py, shapes.py and pencil.py first. Needs Python 3 with numpy and Pillow.
"""
import colorsys
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cut_enemies import fill, soften, spread  # noqa: E402
from cut_parts import ink, load, save  # noqa: E402

OUT = HERE.parents[2] / "Assets/_Project/Art/Intro"


def laugh():
    b = load("Characters/WizardBody.png"); white, dark = (0.995, 0.995, 0.99), (0.19, 0.17, 0.20)
    fill(b, [(222, 440), (346, 440), (346, 494), (222, 494)], white)
    mouth = [(222, 447), (250, 459), (284, 463), (318, 458), (348, 444), (338, 476), (312, 499), (284, 505), (256, 500), (234, 480)]
    fill(b, mouth, dark)
    for tooth in ([(240, 456), (266, 462), (256, 477)], [(296, 462), (324, 456), (312, 474)], [(266, 501), (292, 503), (280, 488)]):
        fill(b, tooth, white)
    ink(b, mouth + mouth[:1], 12, 0.22); save("../Intro/WizardLaugh", b)


def gap(page, name, grow):
    """The outline of a line drawing, filled in: the shape that is missing from the page."""
    a = np.asarray(Image.open(OUT / (page + ".png")).convert("RGBA")).astype(np.float32)[..., 3] / 255; h, w = a.shape; m = 40
    wall = np.zeros((h + 2 * m, w + 2 * m), bool); wall[m:-m, m:-m] = a > 0.2
    def wider(x, n):
        for _ in range(n): x = x | np.roll(x, 1, 0) | np.roll(x, -1, 0) | np.roll(x, 1, 1) | np.roll(x, -1, 1)
        return x
    seed = np.zeros_like(wall); seed[0] = seed[-1] = True; seed[:, 0] = seed[:, -1] = True
    solid = ~wider(spread(seed, ~wider(wall, grow)), grow); solid = wider(solid | wall, 3)[m:-m, m:-m]
    out = np.zeros((h, w, 4), np.float32); out[..., :3] = 0.5; out[..., 3] = np.clip(soften(solid.astype(np.float32), 2), 0, 1); save("../Intro/" + name, out)


def purple():
    a = np.asarray(Image.open(OUT.parent / "Diorama/Props/MagicPencil.jpg").convert("RGB")).astype(np.float32) / 255
    high, low = a.max(2), a.min(2); full = np.where(high > 0, (high - low) / np.maximum(high, 1e-4), 0); yellow = np.clip((full - 0.62) / 0.12, 0, 1)[..., None]
    tone = np.float32((0.60, 0.27, 0.95)) * (0.35 + 0.85 * high[..., None]) ** 1.2
    Image.fromarray(np.uint8(np.clip(a * (1 - yellow) + tone * yellow, 0, 1) * 255)).save(OUT / "PencilTaken.png"); print("wrote PencilTaken")


if __name__ == "__main__":
    laugh(); gap("WizardPage", "WizardGap", 7); gap("DoodlePage", "DoodleGap", 7); purple()
