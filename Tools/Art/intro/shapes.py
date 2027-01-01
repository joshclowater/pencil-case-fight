#!/usr/bin/env python3
"""The plain shapes of the opening scene: a soft light, the lightning, the shadows of children running past, and the cat as it looks
on the page.

    python3 Tools/Art/intro/shapes.py

Writes into Art/Intro. Needs Python 3 with numpy and Pillow.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "Assets/_Project/Art/Intro"
sys.path.insert(0, str(HERE.parent))


def save(name, rgb, alpha):
    a = np.dstack([np.broadcast_to(np.float32(rgb), alpha.shape + (3,)), alpha])
    Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255), "RGBA").save(OUT / (name + ".png"))
    print("wrote", name)


def glow():
    y, x = np.mgrid[-1:1:256j, -1:1:256j]; r = np.hypot(x, y)
    save("Glow", (1, 1, 1), np.clip(1 - r, 0, 1) ** 2.4)


def bolt():
    """One jagged fork, from the top of the picture down to a spot in the middle, 5% above the lower edge. The rest is room for the light around it."""
    w, h, k = 420, 1200, 2; r = random.Random(11)
    im = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(im)

    def fork(x0, y0, x1, y1, thick, steps, wild):
        p = [(x0, y0)]
        for i in range(1, steps):
            t = i / steps; p.append((x0 + (x1 - x0) * t + (wild if i % 2 else -wild) * r.uniform(0.5, 1.1), y0 + (y1 - y0) * t + r.uniform(-14, 14)))
        p.append((x1, y1))
        for i, (a, b) in enumerate(zip(p[:-1], p[1:])):
            q = thick * (1 - 0.65 * i / steps); d.line([a[0] * k, a[1] * k, b[0] * k, b[1] * k], fill=255, width=round(q * k)); d.ellipse([(b[0] - q / 2) * k, (b[1] - q / 2) * k, (b[0] + q / 2) * k, (b[1] + q / 2) * k], fill=255)
        return p
    main = fork(265, -20, w / 2, h - 4, 24, 11, 42)
    fork(*main[3], 40, 640, 11, 6, 20); fork(*main[5], 385, 860, 10, 6, 18); fork(*main[7], 110, 1010, 7, 4, 12)
    light = Image.new("L", (w + 340, 1264)); light.paste(im.resize((w, h), Image.LANCZOS), (170, 0)); core = np.asarray(light).astype(np.float32) / 255
    near, far = [np.asarray(light.filter(ImageFilter.GaussianBlur(q))).astype(np.float32) / 255 for q in (9, 34)]
    alpha = np.clip(core + near * 0.75 + far * 1.1, 0, 1); white = np.clip(core + near * 0.8, 0, 1)[..., None]
    a = np.dstack([np.float32((0.70, 0.68, 1.0)) * (1 - white) + white, alpha]); Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)).save(OUT / "Bolt.png"); print("wrote Bolt")


def child(name, face, hair, bag, blur=7):
    """The upper half of a child running to the right, as a shadow on the page: the side of a face, hair that flies, shoulders and a school
    bag. It melts away at the bottom, where the edge of the desk cuts the light off."""
    from cut_parts import curve
    w, h, k = 620, 700, 2; im = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(im)
    def blob(points, closed=True): d.polygon([(float(x) * k, float(y) * k) for x, y in curve(list(points) + [points[0]] * closed)], fill=255)
    def strand(points, a, b):
        p = curve(points); n = len(p)
        for i, (x, y) in enumerate(p): r = (a + (b - a) * i / n) * k; d.ellipse([x * k - r, y * k - r, x * k + r, y * k + r], fill=255)
    # A child's head: a high forehead, a small nose that turns up, full cheeks and next to no chin.
    nose, chin = face
    blob([(352, 74), (420, 92), (456, 142), (460, 186), (466 + nose, 214), (462 + nose, 226), (456, 234), (464, 250), (458, 262), (462, 274), (448 + chin, 300), (408, 318), (362, 314), (318, 330), (270, 290), (246, 220), (252, 146), (290, 94)])
    blob([(300, 270), (388, 300), (384, 372), (420, 420), (250, 420), (292, 360)])  # Neck.
    blob([(262, 384), (330, 366), (404, 380), (446, 430), (462, 520), (470, 720), (180, 720), (186, 520), (206, 430)])  # Shoulders and back, in a jumper.
    strand([(404, 420), (470, 500), (540, 470 - chin * 3)], 46, 30); d.ellipse([(540 - 34) * k, (462 - chin * 3 - 36) * k, (540 + 36) * k, (462 - chin * 3 + 34) * k], fill=255)  # The arm in front swings up.
    if bag:
        blob([(214, 392), (150, 388), (92, 420), (74, 500), (78, 610), (120, 660), (214, 664)]); strand([(150, 396), (160, 362), (190, 366), (200, 396)], 9, 9)
    if hair == "tail":
        blob([(440, 120), (400, 70), (330, 50), (262, 78), (228, 148), (232, 224), (262, 262), (300, 200), (380, 130)]); strand([(236, 130), (170, 96), (96, 130), (50, 210)], 38, 9); strand([(236, 130), (176, 120), (120, 170), (96, 236)], 30, 7)
    elif hair == "short":
        blob([(452, 130), (430, 86), (360, 52), (280, 66), (234, 124), (232, 210), (262, 246), (300, 190), (400, 120)])
        for x, y, a, b in ((430, 92, 462, 66), (390, 70, 404, 32), (344, 58, 340, 18), (300, 66, 274, 26), (262, 92, 222, 62), (242, 134, 196, 118), (236, 180, 194, 180)): strand([(x, y), ((x + a) / 2 - 4, (y + b) / 2 - 2), (a, b)], 24, 4)
    else:  # Curls.
        r = random.Random(4)
        for i in range(30): a = math.radians(178 + i * 6.3 + r.uniform(-4, 4)); q = 118 + r.uniform(-6, 10); strand([(338 + q * math.cos(a + 0.12), 176 + q * 0.98 * math.sin(a + 0.12)), (339 + q * math.cos(a + 0.13), 176 + q * math.sin(a + 0.13)), (340 + q * math.cos(a + 0.14), 177 + q * math.sin(a + 0.14))], 30, 30)
        for x, y in ((236, 200), (232, 236), (250, 270), (270, 292)): d.ellipse([(x - 30) * k, (y - 30) * k, (x + 30) * k, (y + 30) * k], fill=255)
    a = np.asarray(im.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255
    fade = np.clip((h - np.arange(h)) / 210, 0, 1)[:, None]; save(name, (0.16, 0.10, 0.17), a * fade * fade * (3 - 2 * fade))


def skip():
    """For the corner of the screen: a clean ring that fills up, and a round key for everybody at the keyboard."""
    y, x = np.mgrid[-1:1:256j, -1:1:256j]; r = np.hypot(x, y) * 128; edge = lambda q: np.clip(q + 0.5, 0, 1)
    for name, rgb, alpha in (("SkipRing", np.ones((256, 256, 3)), edge(125 - r) * edge(r - 103)), ("SkipKey", np.where((r > 112)[..., None], (0.24, 0.20, 0.22), np.float32((1.0, 0.97, 0.90)) * (1 - 0.10 * np.clip(y, 0, 1)[..., None])), edge(125 - r))):
        Image.fromarray(np.uint8(np.clip(np.dstack([rgb, alpha]), 0, 1) * 255), "RGBA").save(OUT.parent / "Hud" / (name + ".png")); print("wrote", name)


def pencil_shadow():
    """A soft bar as long as the picture, a little narrower where the pencil is sharpened."""
    w, h = 512, 96; im = Image.new("L", (w, h)); d = ImageDraw.Draw(im); d.polygon([(8, h / 2 - 5), (58, h * 0.26), (w - 8, h * 0.26), (w - 8, h * 0.74), (58, h * 0.74), (8, h / 2 + 5)], fill=255)
    save("PencilShadow", (0.20, 0.11, 0.06), np.asarray(im.filter(ImageFilter.GaussianBlur(7))).astype(np.float32) / 255)


def cat():
    im = Image.open(HERE / "DoodleCat.png"); im = im.crop(im.getchannel("A").getbbox()); a = np.asarray(im).astype(np.float32) / 255
    a = np.dstack([a[..., :3] * 0.72, a[..., 3] * 1.15]); im = Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)); im.save(OUT / "DoodlePage.png")  # As dark as in cut_enemies.py, so that it looks the same when it jumps out.
    print("wrote DoodlePage", im.size)


if __name__ == "__main__":
    glow(); bolt(); cat(); pencil_shadow()
    child("Child1", (0, 0), "short", True); child("Child2", (6, 4), "tail", True); child("Child3", (3, -4), "curls", False); skip()
