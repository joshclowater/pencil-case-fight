"""Draws the paper and the pictures around the trophy bench of level 2, for hall_trophy.py, with Pillow. Run: python3 drawings_hall_trophy.py

trophy_slip_pink1, 2 and trophy_slip_yellow1, 2    filled in detention slips, 2.5 x 1.8 units: 12.5 x 9 centimetres
trophy_slip_glider     the same without any words, for the one that flies
trophy_photo, trophy_photo2    team photographs, 18.3 x 13.2 centimetres without their frames. Nobody is anybody
trophy_plate          the engraving of the golden hall pass. Red: how deep it is, green: where dirt has stayed in it
trophy_plates         the engravings of the plates on the trophies, as white on black
trophy_rosette, trophy_tail    what is printed on the button and the tail of the blue ribbon, as white on black
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "drawings/hall"
FONTS = Path("/System/Library/Fonts/Supplemental")


def noise(w, h, cell, seed):
    """Smooth noise from 0 to 1 with spots of about cell pixels."""
    r = np.random.default_rng(seed)
    small = Image.fromarray((r.random((max(2, int(h / cell) + 2), max(2, int(w / cell) + 2))) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), np.float32) / 255


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


# ---- detention slips ---------------------------------------------------------------------------------------------------

def scrawl(d, rng, x, y, long, high, ink, wide=5):
    """Handwriting that nobody can read."""
    p, n = [], int(long / high * 3.1)
    tall = [rng.choice((0.45, 0.5, 0.55, 1.0, 1.1)) for _ in range(n)]
    for i in range(n * 8):
        t = i / 8
        k = int(t)
        word = 0.35 + 0.65 * tall[k]
        p.append((x + long * t / n + math.sin(t * math.tau) * high * 0.10 + high * 0.16 * math.cos(t * math.tau) * word, y - (0.5 - 0.5 * math.cos(t * math.tau)) * high * word + rng.uniform(-1, 1)))
    gaps = sorted(rng.sample(range(2, max(4, n - 1)), max(1, n // 7)))
    start = 0
    for g in gaps + [n]:
        d.line(p[start * 8:g * 8 - 3], fill=ink, width=wide, joint="curve")
        start = g


def slip(name, paper, seed, words=True):
    """words: False for the one that flies, which the game mirrors when it goes the other way. Lines and scribbles look right both ways."""
    k, rng = 480, random.Random(seed)
    w, h = int(2.5 * k), int(1.8 * k)
    a = np.array(paper, np.float32)[None, None] * (0.955 + 0.05 * noise(w, h, 150, seed)[..., None] + 0.035 * noise(w, h, 4, seed + 1)[..., None])
    page = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    print_, pen = Image.new("L", (w, h), 0), Image.new("L", (w, h), 0)
    d, q = ImageDraw.Draw(print_), ImageDraw.Draw(pen)
    if not words:
        for i in range(9):
            y = 190 + i * 74
            d.line([(90, y + 4), (w - 90, y + 4)], fill=190, width=6 if i % 3 == 0 else 4)
            if i % 3:
                scrawl(q, rng, 110, y - 2, (w - 300) * rng.uniform(0.5, 0.95), 40, 235)
        finish_slip(name, page, ((print_, (62, 50, 58), 0.25), (pen, (44, 58, 128), 0.30)), seed)
        return
    d.text((w / 2, 105), "DETENTION SLIP" if seed % 2 else "DETENTION", font=font("Arial Black.ttf", 84), fill=235, anchor="mm")
    d.line([(90, 172), (w - 90, 172)], fill=220, width=7)
    small = font("Arial Bold.ttf", 37)
    y = 240
    for words, x0, fill_to in (("NAME", 90, w * 0.60), ("DATE", w * 0.63, w - 90)):
        d.text((x0, y), words, font=small, fill=225, anchor="ls")
        d.line([(x0 + 125, y + 4), (fill_to, y + 4)], fill=170, width=4)
        scrawl(q, rng, x0 + 150, y - 2, (fill_to - x0 - 150) * rng.uniform(0.6, 0.9), 34, 230)
    y += 78
    d.text((90, y), "REASON", font=small, fill=225, anchor="ls")
    for i in range(3):
        d.line([(290 if i == 0 else 90, y + 4), (w - 90, y + 4)], fill=170, width=4)
        if i < 2 or rng.random() < 0.5:
            scrawl(q, rng, 310 if i == 0 else 110, y - 2, (w - 420) * rng.uniform(0.55, 0.95), 36, 225)
        y += 72
    y += 20
    x, ticked = 90, rng.randrange(3)
    for i, words in enumerate(("TALKING", "LATE", "RUNNING IN HALL")):
        d.rectangle([x, y - 34, x + 34, y], outline=215, width=5)
        d.text((x + 50, y), words, font=small, fill=215, anchor="ls")
        if i == ticked:
            q.line([(x + 2, y - 24), (x + 15, y - 4), (x + 48, y - 56)], fill=240, width=8, joint="curve")
        x += 90 + d.textlength(words, font=small)
    y = h - 92
    d.text((90, y), "SIGNED", font=small, fill=225, anchor="ls")
    d.line([(260, y + 4), (w * 0.66, y + 4)], fill=170, width=4)
    scrawl(q, rng, 290, y + 4, w * 0.30, 74, 235, 6)
    # A stamp, not quite straight and not quite inked.
    stamp = Image.new("L", (360, 130), 0)
    s = ImageDraw.Draw(stamp)
    s.rounded_rectangle([6, 6, 353, 123], 18, outline=230, width=9)
    s.text((180, 66), "ROOM 12", font=font("Arial Black.ttf", 58), fill=230, anchor="mm")
    stamp = stamp.rotate(rng.uniform(4, 11), expand=True, resample=Image.BICUBIC)
    red = Image.new("L", (w, h), 0)
    red.paste(stamp, (w - 470, h - 235))
    finish_slip(name, page, ((print_, (62, 50, 58), 0.25), (pen, (44, 58, 128), 0.30), (red, (176, 46, 58), 0.9)), seed)


def finish_slip(name, page, inks, seed):
    """Lays each ink on the paper, a little blotchy, and saves it."""
    a = np.asarray(page, np.float32)
    w, h = page.size
    for mask, ink, grain in inks:
        m = np.asarray(mask.filter(ImageFilter.GaussianBlur(0.8)), np.float32)[..., None] / 255
        m = m * np.clip(1 - grain * (noise(w, h, 5, seed + 7)[..., None] * 1.2 - 0.2), 0, 1)
        a = a * (1 - m) + np.array(ink, np.float32) * m
    Image.fromarray(a.astype(np.uint8)).save(OUT / (name + ".jpg"), quality=90)


# ---- the team photograph -----------------------------------------------------------------------------------------------

def _eggs(shapes, w, h):
    """Draws egg shapes as a lens sees them in the sun: (x, y, nearness, half width, half height, half depth, lean in degrees, colour, roughness).

    Returns the colours and which pixels belong to somebody. Whoever is nearer covers the others.
    """
    color, near = np.zeros((h, w, 3), np.float32), np.full((h, w), -1e9, np.float32)
    sun = np.array((-0.62, -0.62, 0.48)) / np.linalg.norm((-0.62, -0.62, 0.48))
    grain = noise(w, h, 5, 77) * 0.6 + noise(w, h, 17, 78) * 0.4
    for cx, cy, cz, rx, ry, rz, lean, paint, rough in shapes:
        r = max(rx, ry) + 2
        x0, x1, y0, y1 = max(0, int(cx - r)), min(w, int(cx + r)), max(0, int(cy - r)), min(h, int(cy + r))
        if x1 <= x0 or y1 <= y0:
            continue
        y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        c, t = math.cos(math.radians(lean)), math.sin(math.radians(lean))
        u, v = ((x - cx) * c + (y - cy) * t) / rx, (-(x - cx) * t + (y - cy) * c) / ry
        q = 1 - u * u - v * v
        z = np.sqrt(np.maximum(q, 0))
        on = (q > 0) & (cz + z * rz > near[y0:y1, x0:x1])
        nx, ny, nz = u / rx, v / ry, z / rz
        nx, ny = nx * c - ny * t, nx * t + ny * c
        long = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
        lit = np.clip((nx * sun[0] + ny * sun[1] + nz * sun[2]) / long + 0.10, 0, 1)
        sky = 0.5 - 0.5 * ny / long
        k = 0.26 + 0.72 * lit + 0.20 * sky + (grain[y0:y1, x0:x1] - 0.5) * rough
        color[y0:y1, x0:x1][on] = (np.float32(paint) * k[..., None])[on]
        near[y0:y1, x0:x1][on] = (cz + z * rz)[on]
    return color, near


def _limb(a, b, r0, r1, z0, z1, paint, rough=0.25, n=26):
    """A sleeve, a leg or an arm between two points: a row of balls so close that one sees no ball."""
    return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z0 + (z1 - z0) * t, *(3 * (r0 + (r1 - r0) * t,)), 0, paint, rough) for t in np.linspace(0, 1, n)]


def _player(rng, x, y, s, z, shirt, kneel):
    """Somebody in a team shirt. (x, y) is the middle of the shoulders, s half the width of a head. Nobody is anybody: no face has features."""
    skin = rng.choice(((226, 178, 146), (202, 148, 112), (150, 100, 72), (104, 70, 52), (214, 166, 134)))
    hair = rng.choice(((48, 36, 30), (88, 60, 40), (168, 128, 80), (34, 30, 30), (120, 70, 44)))
    dark, out = (46, 48, 60), []
    lean = rng.uniform(-5, 5)
    hx, hy = x + lean * s * 0.05, y - s * 1.50
    out += _limb((x, y - s * 0.2), (hx, hy + s), s * 0.48, s * 0.46, z, z, skin, 0.1)
    out += [(hx, hy, z + s * 0.15, s * 0.92, s * 1.20, s * 1.0, lean, skin, 0.12), (hx, hy + s * 0.30, z + s * 0.30, s * 0.70, s * 0.76, s * 0.90, lean, skin, 0.12)]
    shadow = tuple(c * 0.55 for c in skin)
    for side in (-1, 1):  # Eyes lie in the shade of the brow, and the sun leaves a shadow below the nose. More one cannot tell from here.
        out.append((hx + side * s * 0.30, hy + s * 0.02, z + s * 0.98, s * 0.15, s * 0.08, s * 0.16, 0, shadow, 0.1))
    out.append((hx, hy + s * 0.52, z + s * 1.02, s * 0.24, s * 0.06, s * 0.14, 0, (168, 92, 84), 0.1))
    out.append((hx, hy - s * 0.42, z - s * 0.02, s * 1.05, s * 0.95, s * 1.02, lean, hair, 0.9))
    if rng.random() < 0.45:  # Long hair.
        out += [(hx + side * s * 0.84, hy + s * 0.5, z - s * 0.1, s * 0.30, s * 1.05, s * 0.5, side * -6, hair, 0.9) for side in (-1, 1)]
    # Shirt with a white collar and a stripe down the sleeve, then shorts.
    out += [(x, y + s * 1.25, z - s * 0.1, s * 1.34, s * 1.75, s * 0.85, 0, shirt, 0.30), (x, y + s * 2.35, z - s * 0.12, s * 1.22, s * 2.3, s * 0.84, 0, shirt, 0.30), (x, y - s * 0.16, z + s * 0.05, s * 0.66, s * 0.30, s * 0.62, 0, (232, 226, 214), 0.1)]
    for side in (-1, 1):
        a = (x + side * s * 1.12, y + s * 0.42)
        e = (x + side * s * rng.uniform(1.30, 1.55), y + s * 2.1)
        hand = (x + side * s * (0.5 if kneel else rng.uniform(0.9, 1.5)), y + s * (3.0 if kneel else 3.5))
        out += _limb(a, e, s * 0.52, s * 0.46, z, z + s * 0.2, shirt) + _limb(e, hand, s * 0.29, s * 0.23, z + s * 0.2, z + s * 0.9, skin, 0.12)
        out.append((*hand, z + s * 0.95, s * 0.30, s * 0.34, s * 0.3, 0, skin, 0.12))
        if kneel:  # One sees the knees from the front.
            k = (x + side * s * 0.95, y + s * 4.0)
            out += _limb((x + side * s * 0.6, y + s * 3.9), k, s * 0.72, s * 0.62, z, z + s * 1.6, dark) + _limb(k, (k[0], y + s * 6.3), s * 0.44, s * 0.34, z + s * 1.5, z + s * 1.1, skin, 0.12)
            out += _limb((k[0], y + s * 5.4), (k[0], y + s * 6.6), s * 0.40, s * 0.38, z + s * 1.2, z + s * 1.2, (232, 230, 224), 0.1)
            out.append((k[0] + side * s * 0.1, y + s * 6.9, z + s * 1.8, s * 0.48, s * 0.34, s * 0.9, 0, (40, 40, 46), 0.1))
        else:
            out += _limb((x + side * s * 0.55, y + s * 4.2), (x + side * s * 0.7, y + s * 6.2), s * 0.72, s * 0.62, z, z, dark) + _limb((x + side * s * 0.7, y + s * 6.4), (x + side * s * 0.7, y + s * 10), s * 0.42, s * 0.32, z, z, skin, 0.12)
    return out


def team(name, seed, shirt, w=1500, h=1082):
    """A team in two rows on the lawn in front of the school, a little out of focus and a little faded."""
    rng = random.Random(seed)
    im = Image.new("RGB", (w, h), (188, 205, 216))
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.42, h * 0.02, w, h * 0.50], fill=(158, 98, 78))  # The school, of brick, with its windows.
    for j in range(2):
        for i in range(5):
            x, y = w * (0.47 + i * 0.115), h * (0.06 + j * 0.22)
            d.rectangle([x - 6, y - 6, x + w * 0.07, y + h * 0.15], fill=(226, 218, 204))
            d.rectangle([x, y, x + w * 0.06, y + h * 0.14], fill=(92, 108, 120))
    for _ in range(900):  # A tree, light where the sun meets it.
        a, r = rng.uniform(0, math.tau), math.sqrt(rng.random())
        x, y, q = w * 0.17 + math.cos(a) * r * w * 0.24, h * 0.17 + math.sin(a) * r * h * 0.26, rng.uniform(8, 26)
        g = 0.62 + 0.42 * max(0, -math.cos(a) * r * 0.6 - math.sin(a) * r * 0.8) + rng.uniform(-0.12, 0.12)
        d.ellipse([x - q, y - q * 0.7, x + q, y + q * 0.7], fill=(int(108 * g), int(130 * g), int(66 * g)))
    d.rectangle([0, h * 0.44, w, h], fill=(112, 134, 66))
    im = im.filter(ImageFilter.GaussianBlur(11))
    a = np.asarray(im, np.float32).copy()
    y, x = np.mgrid[0:h, 0:w]
    lawn = np.clip((y / h - 0.45) * 8, 0, 1)
    blades = noise(w, h, 3, seed)[...] * 0.5 + noise(w, h, 60, seed + 1) * 0.5
    a *= (1 + lawn * (blades - 0.5) * 0.55)[..., None]
    shapes, s = [], h * 0.046
    for i in range(7):
        shapes += _player(rng, w * (0.5 + (i - 3) * 0.104) + rng.uniform(-13, 13), h * 0.335 + rng.uniform(-30, 30), s * rng.uniform(0.90, 1.02), i % 2 * 30, shirt, False)
    for i in range(6):
        shapes += _player(rng, w * (0.5 + (i - 2.5) * 0.112) + rng.uniform(-12, 12), h * 0.585 + rng.uniform(-16, 16), s * rng.uniform(0.94, 1.05), 400, shirt, True)
    shapes.append((w * 0.5, h * 0.915, 800, s * 0.95, s * 0.95, s * 0.95, 0, (226, 222, 212), 0.1))
    people, near = _eggs(shapes, w, h)
    on = near > -1e8
    # Their shadows fall to the right over the lawn.
    fall = Image.fromarray((on * 255).astype(np.uint8)).transform((w, h), Image.AFFINE, (1, 0, -s * 1.5, 0, 1, -s * 0.6)).filter(ImageFilter.GaussianBlur(14))
    a *= (1 - 0.42 * lawn * np.asarray(fall, np.float32) / 255)[..., None]
    # Where one stands close behind another it is darker.
    deep = np.where(on, near, 0)
    soft = np.asarray(Image.fromarray(np.clip(deep / 5, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(16)), np.float32) * 5
    people *= (1 - 0.45 * np.clip((soft - deep) / 190, 0, 1))[..., None]
    mask = np.asarray(Image.fromarray((on * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
    a = a * (1 - mask) + np.where(on[..., None], people, a) * mask
    a = np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4.0)), np.float32)
    a = a * (1 - 0.5 * ((x / w - 0.5) ** 2 + (y / h - 0.5) ** 2))[..., None]
    grey = a.mean(-1, keepdims=True)
    a = (grey + (a - grey) * 0.82) * np.float32([1.0, 0.965, 0.89]) * 0.94 + np.float32([20, 15, 9]) + (noise(w, h, 2.2, seed)[..., None] - 0.5) * 9
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT / (name + ".jpg"), quality=90)


# ---- brass and ribbon --------------------------------------------------------------------------------------------------

def plate(k=900):
    """2 x 1 units. The letters have soft slanted sides, as an engraver's point leaves them."""
    w, h = 2 * k, k
    deep = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(deep)
    f = font("DIN Alternate Bold.ttf", int(0.305 * k))
    for words, y in (("GOLDEN", 0.325), ("HALL PASS", 0.665)):
        gap = 0.022 * k  # Engraved letters stand a little apart.
        long = sum(d.textlength(c, font=f) + gap for c in words) - gap
        x = w / 2 - long / 2
        for c in words:
            d.text((x, y * k), c, font=f, fill=255, anchor="lm", stroke_width=5, stroke_fill=255)
            x += d.textlength(c, font=f) + gap
    line = Image.new("L", (w, h), 0)
    q = ImageDraw.Draw(line)

    def frame(inset, notch, wide):
        a, b, r = inset * k, inset * k, notch * k
        p = []
        for cx, cy, s in ((w - a, b, 180), (w - a, h - b, 90), (a, h - b, 0), (a, b, 270)):
            p += [(cx + math.cos(math.radians(s + 90 * i / 16)) * r, cy - math.sin(math.radians(s + 90 * i / 16)) * r) for i in range(17)]
        q.line(p + p[:2], fill=255, width=int(wide * k), joint="curve")
    frame(0.075, 0.12, 0.013)
    a = np.maximum(np.asarray(deep.filter(ImageFilter.GaussianBlur(3.2)), np.float32), np.asarray(line.filter(ImageFilter.GaussianBlur(2.0)), np.float32) * 0.9)
    wide = np.maximum(np.asarray(deep.filter(ImageFilter.GaussianBlur(11)), np.float32), np.asarray(line.filter(ImageFilter.GaussianBlur(9)), np.float32) * 1.6)
    Image.fromarray(np.clip(np.stack([a, wide, np.zeros_like(a)], -1), 0, 255).astype(np.uint8)).save(OUT / "trophy_plate.jpg", quality=95)


def plates(k=500):
    """The small plates on the trophies, one above the other, each 1.4 x 0.5 units: 7 x 2.5 centimetres. White is what the engraver cut."""
    words = (("SCHOOL CHESS CUP", "First Place"), ("QUIETEST HALLWAY", "Three Years in a Row"), ("RELAY TEAM", "Second Place"), ("SPELLING BEE", "Champions"), ("SCIENCE FAIR", "Best of Show"), ("PERFECT ATTENDANCE", "Room 12"))
    w, h = int(1.4 * k), int(0.5 * k)
    page = Image.new("L", (w, h * len(words)), 0)
    for i, (big, small) in enumerate(words):
        im = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([14, 14, w - 15, h - 15], 10, outline=210, width=3)
        size = 62
        while d.textlength(big, font=font("Times New Roman Bold.ttf", size)) > w - 84:
            size -= 1
        d.text((w / 2, h * 0.37), big, font=font("Times New Roman Bold.ttf", size), fill=255, anchor="mm")
        d.text((w / 2, h * 0.68), small, font=font("Times New Roman Italic.ttf", 46), fill=255, anchor="mm")
        page.paste(im, (0, i * h))
    page.filter(ImageFilter.GaussianBlur(0.8)).save(OUT / "trophy_plates.jpg", quality=93)


def rosette():
    """The button, 5.6 centimetres across, and the front tail, 4.6 x 20 centimetres."""
    k = 640
    im = Image.new("L", (k, k), 0)
    d = ImageDraw.Draw(im)
    for r, wide in ((0.455, 7), (0.425, 3)):
        d.ellipse([k * (0.5 - r), k * (0.5 - r), k * (0.5 + r), k * (0.5 + r)], outline=255, width=wide)
    d.text((k * 0.5, k * 0.43), "1st", font=font("Georgia Bold.ttf", 230), fill=255, anchor="mm")
    d.text((k * 0.5, k * 0.67), "PLACE", font=font("Georgia Bold.ttf", 84), fill=255, anchor="mm")
    im.save(OUT / "trophy_rosette.jpg", quality=92)
    w, h = 368, 1600
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for i, words in enumerate(("SCHOOL", "FUN RUN")):
        d.text((w / 2, h * (0.34 + i * 0.07)), words, font=font("Georgia Bold.ttf", 66), fill=255, anchor="mm")
    im.save(OUT / "trophy_tail.jpg", quality=92)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pink, yellow = (243, 186, 200), (244, 230, 160)
    slip("trophy_slip_pink1", pink, 1)
    slip("trophy_slip_pink2", pink, 4)
    slip("trophy_slip_glider", pink, 8, False)
    slip("trophy_slip_yellow1", yellow, 3)
    slip("trophy_slip_yellow2", yellow, 6)
    team("trophy_photo", 3, (164, 44, 46))
    team("trophy_photo2", 12, (48, 84, 150))
    plate()
    plates()
    rosette()
