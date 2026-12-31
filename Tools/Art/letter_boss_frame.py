#!/usr/bin/env python3
"""Letters the name on the boss health bar: SCRIBBLE CAT, in the hand of the original drawing.

The frame was drawn with another name on it. Its own letters are moved into place, and only the A, which that name did
not have, is drawn here, with the ink and the soft edge of the others. The first drawing is read from the git history, so
this can run again. Nothing outside the lettering changes: HudView places the bar by the pixels of the frame.

    python3 Tools/Art/letter_boss_frame.py

Needs Python 3 with numpy and Pillow, and git. All coordinates are pixels from the top left of the drawing.
"""
import io
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
FRAME = "Assets/_Project/Art/Hud/BossFrame.png"
FIRST = "b24bd8d"  # The commit with the first drawing.
TOP, BOTTOM = 30, 92  # The rows of the lettering, clear of the frame below it.
LEFT, RIGHT = 630, 1097  # Its columns, clear of the skulls.
SCRIBBLE, C, T = (775, 1049), (810, 848), (640, 678)  # Columns of the letters that are used again.
MIDDLE = 863.5
WORD_GAP = 25

rng = np.random.default_rng(7)  # The same grain every run.


def letter_a(ink, width=37, scale=8):
    """An A as (rows, width, 4): round pen strokes that bow a little, like the letters beside it."""
    h = BOTTOM - TOP
    big = Image.new("L", (width * scale, h * scale)); pen = ImageDraw.Draw(big)
    # Down the left leg, down the right leg, then the bar.
    for a, bow, b, r in (((18.4, 10.4), (12.4, 31), (5.2, 52.4), 3.5), ((18.4, 10.4), (25.6, 30), (31.8, 52.2), 3.6),
                         ((10.4, 38.6), (18, 37.9), (27, 38.4), 3.0)):
        for t in np.linspace(0, 1, 200):
            x, y = ((1 - t) ** 2 * a[k] + 2 * t * (1 - t) * bow[k] + t * t * b[k] for k in (0, 1))
            q = r + 0.25 * np.sin(t * 9 + a[0])
            pen.ellipse([(x - q) * scale, (y - q) * scale, (x + q) * scale, (y + q) * scale], fill=255)
    alpha = np.asarray(big.resize((width, h), Image.BOX).filter(ImageFilter.GaussianBlur(1.1)))
    # Ink of the same strength elsewhere in the lettering, so the edge fades through the same browns.
    out = np.zeros((h, width, 4), np.uint8); out[..., 3] = alpha
    grain = np.asarray(Image.fromarray(rng.normal(128, 40, (h, width)).clip(0, 255).astype(np.uint8))
                       .filter(ImageFilter.GaussianBlur(1))).astype(np.float32) - 128
    for y, x in zip(*np.nonzero(alpha)):
        near = np.abs(ink[:, 3].astype(int) - int(alpha[y, x])) <= 12
        out[y, x, :3] = (np.median(ink[near, :3], 0) + grain[y, x] * 0.3).clip(0, 255)
    return out


first = subprocess.run(["git", "show", FIRST + ":" + FRAME], cwd=ROOT, check=True, capture_output=True).stdout
frame = np.array(Image.open(io.BytesIO(first)).convert("RGBA"))
old = frame[TOP:BOTTOM].copy()
lettering = old[:, LEFT:RIGHT]

paper = np.median(lettering[lettering[..., 3] == 0][:, :3], 0)
frame[TOP:BOTTOM, LEFT:RIGHT] = (*paper.astype(np.uint8), 0)

word, c, t = (old[:, a:b] for a, b in (SCRIBBLE, C, T))
a = letter_a(lettering[lettering[..., 3] > 0])
placed = []; x = 0
for glyph, gap in ((word, WORD_GAP - 2), (c, 1), (a, -1), (t, 0)):
    placed.append((x, glyph)); x += glyph.shape[1] + gap
start = round(MIDDLE - x / 2) + 1  # The cut of the S has a clear column more than that of the T.
for x, glyph in placed:
    spot = frame[TOP:BOTTOM, start + x:start + x + glyph.shape[1]]
    over = glyph[..., 3] > spot[..., 3]
    spot[over] = glyph[over]

Image.fromarray(frame).save(ROOT / FRAME, optimize=True)
print("wrote", FRAME)
