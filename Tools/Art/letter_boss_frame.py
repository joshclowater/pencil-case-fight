#!/usr/bin/env python3
"""Letters the names on the boss health bar, one frame for each boss, in the hand of the original drawing.

The frame was drawn with another name on it. Its own letters are moved into place, and only those which that name did not
have are drawn here, with the ink and the soft edge of the others. The first drawing is read from the git history, so this
can run again. Nothing outside the lettering changes: HudView places the bar by the pixels of the frame, and that fits
every boss.

    python3 Tools/Art/letter_boss_frame.py

Needs Python 3 with numpy and Pillow, and git. All coordinates are pixels from the top left of the drawing.
"""
import io
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
ART = "Assets/_Project/Art/Hud/"
FIRST = "b24bd8d"  # The commit with the first drawing.
TOP, BOTTOM = 30, 92  # The rows of the lettering, clear of the frame below it.
LEFT, RIGHT = 630, 1097  # Its columns, clear of the skulls.
MIDDLE = 863.5
WORD_GAP = 25

# Columns of the letters that are used again. SCRIBBLE is one piece. E2 is its last letter, for a second E that is not quite like the first. The second I is the same one, for a word of its own.
OLD = {"SCRIBBLE": (775, 1049), "C": (810, 848), "T": (640, 678), "H": (679, 716), "I": (888, 902), "L": (983, 1013), "R": (849, 885),
       "E": (720, 752), "E2": (1015, 1048)}


def ring(x, y, rx, ry, r, n=8):
    """A round letter as short bowed strokes."""
    at = lambda a, k=1.0: (x + np.sin(a) * rx * k, y - np.cos(a) * ry * k)
    step = 2 * np.pi / n
    return [(at(i * step), at((i + 0.5) * step, 1 / np.cos(step / 2)), at((i + 1) * step), r) for i in range(n)]


# Each new letter: how wide it is, then its pen strokes as start, bow, end and half the width of the pen.
NEW = {
    "A": (37, [((18.4, 10.4), (12.4, 31), (5.2, 52.4), 3.5), ((18.4, 10.4), (25.6, 30), (31.8, 52.2), 3.6), ((10.4, 38.6), (18, 37.9), (27, 38.4), 3.0)]),
    "G": (41, [((33.0, 17.2), (27.6, 9.8), (20.4, 10.6), 3.4), ((20.4, 10.6), (11.4, 11.4), (7.6, 21.4), 3.5), ((7.6, 21.4), (4.4, 30.6), (7.2, 40.2), 3.5), ((7.2, 40.2), (11.2, 52.0), (20.8, 52.2), 3.5),
               ((20.8, 52.2), (30.6, 52.2), (35.0, 44.6), 3.5), ((35.0, 44.6), (35.8, 39.8), (35.2, 34.2), 3.4), ((35.2, 34.2), (29.4, 33.6), (23.4, 34.4), 3.2)]),
    "-": (24, [((5.0, 33.6), (12.0, 32.8), (19.0, 33.2), 3.3)]),
    "M": (45, [((7.6, 10.6), (6.8, 31), (5.0, 52.2), 3.5), ((7.6, 10.6), (14.2, 26), (22.2, 40.6), 3.3), ((22.2, 40.6), (29.6, 26), (36.8, 10.4), 3.3), ((36.8, 10.4), (38.4, 31), (39.8, 52.4), 3.6)]),
    "N": (38, [((6.2, 10.6), (6.4, 31), (5.4, 52.2), 3.5), ((6.2, 10.6), (17.6, 32), (31.4, 51.6), 3.4), ((31.4, 51.6), (32.2, 31), (31.6, 10.2), 3.5)]),
    "O": (42, ring(20.8, 31.2, 15.8, 21.0, 3.5)),
}

rng = np.random.default_rng(7)  # The same grain every run.


def letter(name, ink, scale=8):
    """A letter as (rows, width, 4): round pen strokes that bow a little, like the letters beside it."""
    width, strokes = NEW[name]
    h = BOTTOM - TOP
    big = Image.new("L", (width * scale, h * scale)); pen = ImageDraw.Draw(big)
    for a, bow, b, r in strokes:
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


def write(name, glyphs, nudge=0):
    """Glyphs are letters with the gap after each. Nudge is for cuts with more clear columns on one side than on the other."""
    frame = first.copy(); old = first[TOP:BOTTOM]
    lettering = old[:, LEFT:RIGHT]; ink = lettering[lettering[..., 3] > 0]
    paper = np.median(lettering[lettering[..., 3] == 0][:, :3], 0)
    frame[TOP:BOTTOM, LEFT:RIGHT] = (*paper.astype(np.uint8), 0)
    placed = []; x = 0
    for key, gap in glyphs:
        glyph = old[:, slice(*OLD[key])] if key in OLD else letter(key, ink)
        placed.append((x, glyph)); x += glyph.shape[1] + gap
    start = round(MIDDLE - x / 2) + nudge
    assert start >= LEFT and start + x <= RIGHT, name + " is too wide"
    for x, glyph in placed:
        spot = frame[TOP:BOTTOM, start + x:start + x + glyph.shape[1]]
        over = glyph[..., 3] > spot[..., 3]
        spot[over] = glyph[over]
    Image.fromarray(frame).save(ROOT / (ART + name), optimize=True)
    print("wrote", ART + name)


first = np.array(Image.open(io.BytesIO(subprocess.run(["git", "show", FIRST + ":" + ART + "BossFrame.png"], cwd=ROOT, check=True, capture_output=True).stdout)).convert("RGBA"))
write("BossFrame.png", [("SCRIBBLE", WORD_GAP - 2), ("C", 1), ("A", -1), ("T", 0)], 1)
# With THE in front it would run into the skulls.
write("BossFrameHallMonitor.png", [("H", 1), ("A", 2), ("L", 1), ("L", WORD_GAP - 2), ("M", 1), ("O", 1), ("N", 4), ("I", 2), ("T", 1), ("O", 2), ("R", 0)])
# KING would not fit in front of it.
write("BossFrameKingMegaMelt.png", [("M", 1), ("E", 2), ("G", 1), ("A", 3), ("-", 3), ("M", 1), ("E2", 2), ("L", 1), ("T", 0)])
