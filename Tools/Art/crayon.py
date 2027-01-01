"""A wax crayon, and the alphabet of the logo drawn with it. Used by draw_picker.py. Needs only numpy and Pillow."""
import math

import numpy as np
from PIL import Image, ImageDraw

CHARCOAL = (82, 81, 86)  # The outline of every hero.
INK = (52, 48, 58)       # The outline of the logo.
CREAM = (255, 251, 238)  # The paper rim around everything that is cut out.


# ---- The crayon ----

def blur(a, sigma):
    """Soft edges. Done with a Fourier transform, so that big blurs are not slow."""
    h, w = a.shape; pad = int(sigma * 3) + 1
    a = np.pad(a, pad)
    fy = np.fft.fftfreq(a.shape[0])[:, None]; fx = np.fft.rfftfreq(a.shape[1])[None]
    out = np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * sigma) ** 2 * (fx ** 2 + fy ** 2)), a.shape)
    return out[pad:pad + h, pad:pad + w]


def spread(a):
    """Turns any noise into values that are evenly spread between 0 and 1."""
    order = np.empty(a.size); order[np.argsort(a, axis=None)] = np.linspace(0, 1, a.size)
    return order.reshape(a.shape)


def tooth(shape, rng, size=1.0):
    """The bumps of the paper. Wax only sticks to the tops of them when the crayon is pressed lightly."""
    return spread(blur(rng.normal(size=shape), 0.8 * size) + 2.2 * blur(rng.normal(size=shape), 1.9 * size))


def line_mask(shape, points, width):
    img = Image.new("L", (shape[1] * 2, shape[0] * 2)); d = ImageDraw.Draw(img)
    p = [(x * 2, y * 2) for x, y in points]; r = width
    d.line(p, fill=255, width=max(1, int(round(width * 2))), joint="curve")
    for x, y in p:
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return np.asarray(img.resize((shape[1], shape[0]), Image.BOX), float) / 255


def area(shape, points):
    img = Image.new("L", (shape[1] * 2, shape[0] * 2))
    ImageDraw.Draw(img).polygon([(x * 2, y * 2) for x, y in points], fill=255)
    return np.asarray(img.resize((shape[1], shape[0]), Image.BOX), float) / 255


def shaky(points, rng, size, reach=40):
    """The same line by a hand that is not perfectly steady."""
    p = np.array(points, float); n = len(p)
    steps = np.hypot(*np.diff(p, axis=0).T); along = np.concatenate([[0], np.cumsum(steps)])
    knots = np.arange(0, along[-1] + 2 * reach, reach)
    return [(x + dx, y + dy) for (x, y), dx, dy in zip(p, np.interp(along, knots, rng.normal(0, size, len(knots))), np.interp(along, knots, rng.normal(0, size, len(knots))))]


def line(shape, points, width, rng, passes=2, shake=1.0, grain=1.0):
    """How much wax a drawn line leaves, from 0 to 1. Goes over it more than once, like the heroes' outlines."""
    left = np.ones(shape)
    for n in range(passes):
        path = shaky(points, rng, shake)
        w = width * (1.0 if n == 0 else 0.78)
        soft = blur(line_mask(shape, path, w), width * 0.17)
        press = 1.14 + 0.22 * (spread(blur(rng.normal(size=shape), width * 1.6)) - 0.5)
        left *= 1 - np.clip((soft * press - 0.86 * tooth(shape, rng, grain)) * 2.1, 0, 1) * np.clip(soft * 8 - 0.3, 0, 1)
    return 1 - left


def coloured(shape, color, rng, angle=35.0, stroke=9.0, flecks=0.5, bend=1.6):
    """A surface coloured in with strokes in one direction, with the little white flecks that crayon leaves."""
    h, w = shape; y, x = np.mgrid[0:h, 0:w]; a = math.radians(angle)
    bend = bend * stroke * (spread(blur(rng.normal(size=shape), stroke * 4)) - 0.5)
    u = x * math.cos(a) + y * math.sin(a); v = -x * math.sin(a) + y * math.cos(a) + bend
    row = np.floor(v / stroke).astype(int); row -= row.min(); edge = np.abs(v / stroke % 1 - 0.5) * 2
    tone = rng.normal(0, 1, row.max() + 1)[row]
    # Flecks are longer along the stroke than across it.
    big = int(math.hypot(h, w)) + 4; noise = spread(blur(rng.normal(size=(big, big // 5 + 4)), 0.9))
    fleck = noise[(v - v.min()).astype(int) % big, ((u - u.min()) / 5).astype(int) % noise.shape[1]]
    wax = np.clip(1 - flecks * (np.clip((fleck - 0.80) * 5, 0, 1) * 0.55 + edge ** 4 * 0.20 + 0.16 * tooth(shape, rng)), 0, 1)
    c = np.array(color, float)
    rich = c * (1 + 0.035 * np.clip(tone, -2, 2))[..., None] * (1 - 0.05 * (1 - edge))[..., None]
    return np.clip(rich * wax[..., None] + 255 * (1 - wax[..., None]), 0, 255)


class Sheet:
    """A see-through picture to draw on, from the back to the front."""
    def __init__(self, w, h):
        self.shape = (h, w); self.rgb = np.zeros((h, w, 3)); self.a = np.zeros((h, w))

    def put(self, color, alpha):
        color = np.broadcast_to(np.array(color, float), self.rgb.shape) if not isinstance(color, np.ndarray) else color
        out = alpha + self.a * (1 - alpha); safe = np.maximum(out, 1e-6)[..., None]
        self.rgb = (color * alpha[..., None] + self.rgb * (self.a * (1 - alpha))[..., None]) / safe
        self.a = out
        return self

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        # Nothing may be black where it is see-through, or edges get dark when the picture is made smaller.
        rgb = np.where(self.a[..., None] > 1e-3, self.rgb, 255 if self.rgb.max() > 200 else self.rgb.max())
        Image.fromarray(np.dstack([rgb, self.a * 255]).round().clip(0, 255).astype(np.uint8)).save(path, optimize=True)
        print(path.name, self.shape[1], "x", self.shape[0])


# ---- The alphabet ----

def smooth(points, closed=False, n=10):
    """A flowing line through the points."""
    p = [np.array(q, float) for q in points]
    p = [p[-1]] + p + p[:2] if closed else [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.arange(n) / n:
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    out.append(tuple(p[-2]))
    return out


def straight(*points):
    out = []
    for a, b in zip(points, points[1:]):
        n = max(2, int(math.dist(a, b) / 6))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out + [points[-1]]


_O = smooth([(35, 100), (12, 86), (3, 51), (11, 15), (35, 0), (60, 15), (68, 50), (59, 86)], True)
_C = [(61, 80), (47, 96), (27, 97), (9, 77), (3, 48), (10, 19), (29, 2), (49, 4)]
_P = smooth([(6, 99), (36, 99), (57, 88), (57, 62), (38, 48), (7, 46)])

# The middle of every stroke. The letters stand on 0 and are 100 high, like in the logo.
LETTERS = {
    "A": [straight((3, 0), (34, 100), (66, 0)), straight((15, 33), (54, 32))],
    "B": [straight((6, 0), (6, 100)), smooth([(6, 99), (34, 99), (49, 87), (48, 66), (33, 54), (8, 53)]), smooth([(8, 53), (41, 51), (59, 36), (56, 13), (37, 1), (6, 1)])],
    "C": [smooth(_C + [(63, 19)])],
    "D": [straight((6, 0), (6, 100)), smooth([(6, 99), (34, 96), (59, 75), (64, 48), (55, 20), (33, 3), (6, 1)])],
    "E": [straight((54, 99), (6, 100), (6, 1), (56, 1)), straight((7, 52), (45, 53))],
    "F": [straight((55, 99), (6, 100), (6, 0)), straight((7, 51), (43, 52))],
    "G": [smooth(_C + [(65, 15)]), straight((42, 44), (66, 44), (65, 15))],
    "H": [straight((6, 0), (6, 100)), straight((61, 0), (61, 100)), straight((7, 51), (60, 51))],
    "I": [straight((6, 0), (6, 100))],
    "J": [smooth([(46, 100), (47, 30), (39, 7), (22, 0), (8, 8), (3, 25)])],
    "K": [straight((6, 0), (6, 100)), straight((57, 99), (8, 43)), straight((25, 61), (61, 0))],
    "L": [straight((6, 100), (6, 1), (51, 2))],
    "M": [straight((4, 0), (13, 100), (43, 34), (73, 100), (82, 0))],
    "N": [straight((6, 0), (6, 100), (60, 1), (60, 100))],
    "O": [_O],
    "P": [straight((6, 0), (6, 100)), _P],
    "Q": [_O, straight((43, 27), (70, -5))],
    "R": [straight((6, 0), (6, 100)), _P, straight((27, 46), (60, 0))],
    "S": [smooth([(55, 83), (42, 97), (22, 98), (7, 83), (11, 65), (31, 54), (51, 42), (58, 23), (46, 5), (23, 1), (3, 15)])],
    "T": [straight((0, 98), (66, 99)), straight((33, 98), (33, 0))],
    "U": [smooth([(6, 100), (6, 60), (7, 30), (17, 7), (35, 0), (53, 7), (63, 30), (64, 60), (64, 100)])],
    "V": [straight((2, 100), (33, 0), (64, 100))],
    "W": [straight((2, 100), (21, 0), (44, 68), (67, 0), (86, 100))],
    "X": [straight((3, 100), (60, 0)), straight((60, 100), (3, 0))],
    "Y": [straight((2, 100), (31, 49), (60, 100)), straight((31, 49), (30, 0))],
    "Z": [straight((4, 98), (57, 99), (4, 2), (61, 1))],
    "0": [smooth([(31, 100), (10, 84), (4, 50), (10, 15), (31, 0), (52, 15), (58, 50), (52, 84)], True)],
    "1": [straight((3, 78), (26, 100), (26, 0))],
    "2": [smooth([(4, 76), (13, 94), (32, 99), (49, 87), (47, 63), (28, 34), (4, 2)]), straight((4, 2), (57, 2))],
    "3": [smooth([(5, 87), (25, 100), (46, 88), (43, 65), (22, 54)]), smooth([(22, 54), (48, 46), (55, 22), (38, 2), (16, 2), (2, 17)])],
    "4": [straight((42, 0), (42, 100), (2, 32), (60, 32))],
    "5": [straight((51, 99), (12, 98), (8, 56)), smooth([(8, 56), (32, 62), (54, 46), (54, 19), (36, 2), (14, 2), (2, 15)])],
    "6": [smooth([(48, 97), (22, 78), (6, 44), (10, 12), (32, 0), (54, 13), (55, 38), (35, 54), (9, 38)])],
    "7": [straight((2, 98), (55, 99), (21, 0))],
    "8": [smooth([(30, 54), (10, 72), (13, 93), (30, 100), (48, 92), (50, 72), (30, 54), (6, 36), (8, 8), (31, 0), (54, 9), (55, 36)], True)],
    "9": [smooth([(50, 62), (28, 45), (6, 60), (8, 88), (30, 100), (51, 87), (52, 50), (40, 16), (18, 0)])],
    "!": [straight((7, 100), (7, 33)), straight((7, 2), (7, 3))],
    "?": [smooth([(4, 80), (16, 97), (38, 98), (52, 82), (45, 62), (28, 50), (26, 33)]), straight((26, 2), (26, 3))],
    ".": [straight((5, 2), (5, 3))],
    ",": [straight((9, 5), (3, -14))],
    "'": [straight((6, 100), (4, 76))],
    "\"": [straight((6, 100), (4, 76)), straight((28, 100), (26, 76))],
    ":": [straight((5, 14), (5, 15)), straight((5, 62), (5, 63))],
    "-": [straight((4, 47), (36, 48))],
    "+": [straight((4, 47), (52, 47)), straight((28, 23), (28, 71))],
    "/": [straight((3, -4), (42, 104))],
    "(": [smooth([(24, 108), (8, 82), (4, 48), (9, 16), (25, -10)])],
    ")": [smooth([(4, 108), (20, 82), (24, 48), (19, 16), (3, -10)])],
    "&": [smooth([(66, 2), (44, 28), (20, 64), (16, 84), (30, 99), (45, 87), (40, 68), (14, 42), (4, 22), (16, 2), (38, 4), (56, 22), (64, 44)])],
}


def letter(char, rng, sway=2.0, shake=1.2):
    """The strokes of one letter, never twice exactly the same, and how wide it is."""
    strokes = LETTERS[char]; wide = max(x for s in strokes for x, _ in s)
    a = math.radians(rng.normal(0, sway)); grow = 1 + rng.normal(0, 0.02)
    def turn(p):
        x, y = p[0] - wide / 2, (p[1] - 50) * grow
        return (x * math.cos(a) - y * math.sin(a) + wide / 2, x * math.sin(a) + y * math.cos(a) + 50)
    return [shaky([turn(p) for p in s], rng, shake, 26) if len(s) > 3 else [turn(p) for p in s] for s in strokes], wide


# ---- A font file ----

def contours(field, level=0.5):
    """The edges of everything above the level, as closed loops."""
    f = np.pad(field, 1); above = f > level; edges = {}
    def cut(y0, x0, y1, x1):
        a, b = f[y0, x0], f[y1, x1]; t = (level - a) / (b - a)
        return (x0 + (x1 - x0) * t - 1, y0 + (y1 - y0) * t - 1)
    code = above[:-1, :-1] * 8 + above[:-1, 1:] * 4 + above[1:, 1:] * 2 + above[1:, :-1] * 1
    for y, x in zip(*np.nonzero((code > 0) & (code < 15))):
        c = code[y, x]; top, right, bottom, left = ("h", y, x), ("v", y, x + 1), ("h", y + 1, x), ("v", y, x)
        pairs = {1: [(left, bottom)], 2: [(bottom, right)], 3: [(left, right)], 4: [(right, top)], 5: [(left, top), (right, bottom)], 6: [(bottom, top)], 7: [(left, top)],
                 8: [(top, left)], 9: [(top, bottom)], 10: [(top, right), (bottom, left)], 11: [(top, right)], 12: [(right, left)], 13: [(right, bottom)], 14: [(bottom, left)]}[int(c)]
        for a, b in pairs:
            edges[a] = b
    loops = []
    while edges:
        start = next(iter(edges)); at = start; loop = []
        while at in edges:
            kind, y, x = at
            loop.append(cut(y, x, y, x + 1) if kind == "h" else cut(y, x, y + 1, x))
            at = edges.pop(at)
        loops.append(loop)
    return loops


def simpler(loop, most):
    """The same loop with the points left out that hardly change it."""
    p = np.array(loop); half = len(p) // 2; keep = {0, half}; todo = [(0, half), (half, len(p))]
    q = np.vstack([p, p[:1]])
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = q[b] - q[a]; r = q[a + 1:b] - q[a]; size = math.hypot(*d)
        off = np.abs(d[0] * r[:, 1] - d[1] * r[:, 0]) / size if size > 1e-6 else np.hypot(*r.T)
        i = int(off.argmax())
        if off[i] > most:
            keep.add(a + 1 + i); todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[sorted(k for k in keep if k < len(p))]


def write_font(path, name, glyphs, em, up, down):
    """Writes a TrueType font. Glyphs is a list of (characters, how wide, loops), and the first one stands in for what is missing."""
    import struct
    glyf, loca, widths, boxes = b"", [0], [], []
    for _, wide, loops in glyphs:
        loops = [np.rint(l).astype(int) for l in loops if len(l) > 2]; data = b""; box = (0, 0, 0, 0)
        if loops:
            every = np.vstack(loops); box = (*every.min(0), *every.max(0))
            data = struct.pack(">hhhhh", len(loops), *map(int, box)) + b"".join(struct.pack(">H", int(n) - 1) for n in np.cumsum([len(l) for l in loops])) + struct.pack(">H", 0)
            data += b"\x01" * len(every); delta = np.diff(np.vstack([[0, 0], every]), axis=0)
            data += delta[:, 0].astype(">i2").tobytes() + delta[:, 1].astype(">i2").tobytes()
            data += b"\0" * (-len(data) % 4)
        glyf += data; loca.append(len(glyf)); widths.append((int(wide), int(box[0]))); boxes.append((box, sum(map(len, loops)), len(loops)))
    chars = sorted((ord(c), i) for i, (cs, _, _) in enumerate(glyphs) for c in cs)
    low = [min(b[0][k] for b in boxes) for k in (0, 1)]; high = [max(b[0][k] for b in boxes) for k in (2, 3)]
    n = len(chars) + 1; search = 2 * 2 ** int(math.log2(n))
    ends = [c for c, _ in chars] + [0xFFFF]; shift = [(i - c) % 65536 for c, i in chars] + [1]
    cmap = struct.pack(">HHHHHHH", 4, 16 + 8 * n, 0, n * 2, search, int(math.log2(search // 2)), 2 * n - search)
    cmap += struct.pack(f">{n}H", *ends) + b"\0\0" + struct.pack(f">{n}H", *ends) + struct.pack(f">{n}H", *shift) + b"\0\0" * n
    texts = {1: name, 2: "Regular", 3: name, 4: name, 5: "Version 1.0", 6: name.replace(" ", "")}
    store = b"".join(t.encode("utf-16-be") for t in texts.values()); at = 0; records = b""
    for k, t in texts.items():
        size = len(t) * 2; records += struct.pack(">HHHHHH", 3, 1, 0x409, k, size, at); at += size
    widest = max(w for w, _ in widths)
    tables = {
        b"OS/2": struct.pack(">HhHHHhhhhhhhhhhh", 4, int(np.mean([w for w, _ in widths])), 700, 5, 0, em // 2, em // 2, 0, em // 8, em // 2, em // 2, 0, em // 3, em // 20, em // 4, 0) + b"\0" * 10 +
                 struct.pack(">IIII4sHHHhhhHHIIhhHHH", 1, 0, 0, 0, b"NONE", 0x40, chars[0][0], chars[-1][0], up, -down, 0, up, down, 1, 0, up, up, 0, 32, 1),
        b"cmap": struct.pack(">HHHHI", 0, 1, 3, 1, 12) + cmap,
        b"glyf": glyf,
        b"head": struct.pack(">IIIIHHQQhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, em, 0, 0, int(low[0]), int(low[1]), int(high[0]), int(high[1]), 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhhhhhhhhhhH", 0x10000, up, -down, 0, widest, 0, 0, int(high[0]), 1, 0, 0, 0, 0, 0, 0, 0, len(widths)),
        b"hmtx": b"".join(struct.pack(">Hh", *w) for w in widths),
        b"loca": struct.pack(f">{len(loca)}I", *loca),
        b"maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x10000, len(glyphs), max(b[1] for b in boxes), max(b[2] for b in boxes), 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": struct.pack(">HHH", 0, len(texts), 6 + 12 * len(texts)) + records + store,
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, 0, 0, 0, 0, 0, 0, 0),
    }
    def total(b):
        b += b"\0" * (-len(b) % 4)
        return int(np.frombuffer(b, ">u4").sum(dtype=np.uint64)) % 2 ** 32
    power = int(math.log2(len(tables))); head = struct.pack(">IHHHH", 0x10000, len(tables), 16 * 2 ** power, power, 16 * (len(tables) - 2 ** power)); body = b""
    for tag in sorted(tables):
        t = tables[tag]; head += tag + struct.pack(">III", total(t), 12 + 16 * len(tables) + len(body), len(t)); body += t + b"\0" * (-len(t) % 4)
    whole = bytearray(head + body); start = 12 + 16 * len(tables) + sum(len(tables[t]) + -len(tables[t]) % 4 for t in sorted(tables) if t < b"head")
    whole[start + 8:start + 12] = struct.pack(">I", (0xB1B0AFBA - total(bytes(whole))) % 2 ** 32)
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(whole)
    print(path.name, len(whole) // 1024, "KB")
