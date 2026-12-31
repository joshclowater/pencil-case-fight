"""The crayon box used by draw_stage.py: sheets of paper, wobbly lines, grainy fills and materials such as wood or cloth.

Everything is measured in picture units with the origin at the bottom left and y going up. A sheet can wrap sideways or
both ways, so whatever is drawn over one edge comes back in at the other and the picture tiles.
"""
import math
import zlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ART = Path(__file__).resolve().parents[2] / "Assets/_Project/Art"
INK = (0.29, 0.28, 0.30)       # The heroes' outline.
SOFT = (0.47, 0.40, 0.36)      # The wall's outline: browner and lighter, so it stays behind the characters.
PAPER = (1.0, 0.975, 0.92)
N = 1024                       # Every grain picture repeats after this many pixels, and all tiling sheets divide by it.
_bank = {}


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def dark(c, t=0.2):
    return mix(c, (0.16, 0.10, 0.14), t)


def light(c, t=0.3):
    return mix(c, (1.0, 0.98, 0.93), t)


def grain(angle, along, across, seed=0):
    """Endless noise made of short strokes at an angle; lengths are in pixels. Mean 0, spread 1."""
    key = (round(angle, 2), round(along, 2), round(across, 2), seed)
    if key not in _bank:
        n = np.random.default_rng(1000 + seed).standard_normal((N, N))
        f = np.fft.fftfreq(N); fy, fx = np.meshgrid(f, f, indexing="ij"); a = math.radians(angle)
        u, v = fx * math.cos(a) - fy * math.sin(a), fx * math.sin(a) + fy * math.cos(a)
        out = np.fft.ifft2(np.fft.fft2(n) * np.exp(-2 * math.pi ** 2 * ((u * along) ** 2 + (v * across) ** 2))).real
        _bank[key] = ((out - out.mean()) / out.std()).astype(np.float32)
    return _bank[key]


def tidy(rgb):
    """To bytes, in steps of 3. Nobody can see it under the grain and the files get a third smaller."""
    return np.clip(np.round(rgb * 85) * 3, 0, 255).astype(np.uint8)


# ---- shapes: lists of points -------------------------------------------------------------------------------------------

def arr(p):
    return np.asarray(p, np.float64)


def curve(points, closed=False, n=14):
    """A smooth line through the points."""
    p = arr(points)
    q = np.vstack([p[-1:], p, p[:2]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]; out = []
    for i in range(1, len(q) - 2):
        out.append(0.5 * (2 * q[i] + (q[i + 1] - q[i - 1]) * t + (2 * q[i - 1] - 5 * q[i] + 4 * q[i + 1] - q[i + 2]) * t ** 2
                          + (3 * q[i] - q[i - 1] - 3 * q[i + 1] + q[i + 2]) * t ** 3))
    return np.vstack(out if closed else out + [p[-1:]])


def ell(cx, cy, rx, ry, a0=0, a1=360, n=48):
    a = np.radians(np.linspace(a0, a1, n, endpoint=abs(a1 - a0) < 360))
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)


def rect(x0, y0, x1, y1, r=0.05):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    return np.vstack([ell(x1 - r, y1 - r, r, r, 0, 90, 7), ell(x0 + r, y1 - r, r, r, 90, 180, 7),
                      ell(x0 + r, y0 + r, r, r, 180, 270, 7), ell(x1 - r, y0 + r, r, r, 270, 360, 7)])


def turn(p, angle, at=(0, 0)):
    a = math.radians(angle); p = arr(p) - at
    return np.stack([p[:, 0] * math.cos(a) - p[:, 1] * math.sin(a), p[:, 0] * math.sin(a) + p[:, 1] * math.cos(a)], 1) + at


def place(p, x, y, angle=0, size=1.0):
    return turn(arr(p) * size, angle) + (x, y)


def lobes(circles, n=140):
    """The outline around a bunch of overlapping circles, for clouds and bushes."""
    c = arr(circles); mid = c[:, :2].mean(0); out = []
    for a in np.linspace(0, 2 * math.pi, n, endpoint=False):
        d = np.array([math.cos(a), math.sin(a)]); rel = c[:, :2] - mid; b = rel @ d
        disc = c[:, 2] ** 2 - (rel ** 2).sum(1) + b ** 2
        out.append(mid + d * max(0.01, (b + np.sqrt(np.maximum(disc, 0)))[disc > 0].max(initial=0.01)))
    return arr(out)


def star(cx, cy, r, inner=0.45, points=5, angle=90):
    a = np.radians(angle + np.arange(points * 2) * 180 / points); k = np.where(np.arange(points * 2) % 2 == 0, r, r * inner)
    return np.stack([cx + k * np.cos(a), cy + k * np.sin(a)], 1)


# ---- materials: a colour for every pixel --------------------------------------------------------------------------------

def crayon(color, angle=32, rough=1.0):
    """Flat wax crayon with paper shining through between the strokes, like the heroes are coloured in."""
    def paint(x, y, k):
        s = grain(angle, 13 * k, 1.7 * k)[y, x] * 0.8 + grain(0, 1.1 * k, 1.1 * k, 3)[y, x] * 0.5
        b = grain(angle, 60 * k, 16 * k, 1)[y, x]
        c = np.broadcast_to(np.float32(color), x.shape + (3,)) * (1 + 0.03 * rough * b)[..., None]
        up = np.clip((s - 0.55) * 0.26 * rough, 0, 0.42)[..., None]; down = np.clip((-s - 0.6) * 0.11 * rough, 0, 0.16)[..., None]
        return (c + (np.float32(PAPER) - c) * up) * (1 - down)
    return paint


def wood(color, upright=False, rings=5, bold=1.0, seed=0):
    """Timber with the grain running sideways, or up the picture."""
    def paint(x, y, k):
        a = 90 if upright else 0; v = x if upright else y
        warp = grain(a, 230 * k, 55 * k, 5 + seed)[y, x]; fine = grain(a, 70 * k, 1.3 * k, 6 + seed)[y, x]
        band = grain(a, 240 * k, 17 * k, 7 + seed)[y, x]
        ring = np.sin(2 * math.pi * (v * round(rings / k) / N + 0.55 * warp))
        line = np.clip((ring - 0.90) * 9, 0, 1) * np.clip(0.55 + 0.5 * band, 0, 1)
        tone = 1 + bold * (0.045 * band + 0.035 * fine + 0.03 * ring - 0.15 * line)
        c = np.float32(color) * tone[..., None]
        c[..., 2] *= 1 - 0.05 * bold * np.clip(band, 0, 2)
        up = np.clip((grain(a + 3, 26 * k, 1.5 * k, 8)[y, x] - 1.0) * 0.16, 0, 0.3)[..., None]
        return c + (np.float32(PAPER) - c) * up
    return paint


def cloth(color, rough=1.0, thread=5.0):
    """Woven stuff: threads over and under."""
    def paint(x, y, k):
        n = max(8, round(N / (thread * k))); u, v = x * n / N, y * n / N
        weave = np.sin(math.pi * 2 * u) * np.sin(math.pi * 2 * v)
        s = grain(0, 9 * k, 1.5 * k)[y, x] + grain(90, 9 * k, 1.5 * k, 2)[y, x]; b = grain(25, 60 * k, 22 * k, 4)[y, x]
        tone = 1 + rough * (0.012 * weave + 0.035 * s + 0.035 * b)
        c = np.float32(color) * tone[..., None]; up = np.clip((s - 1.3) * 0.13 * rough, 0, 0.3)[..., None]
        return c + (np.float32(PAPER) - c) * up
    return paint


def paper(color, rough=1.0):
    def paint(x, y, k):
        tone = 1 + rough * (0.012 * grain(20, 90 * k, 60 * k, 9)[y, x] + 0.010 * grain(0, 1.2 * k, 1.2 * k, 3)[y, x])
        return np.float32(color) * tone[..., None]
    return paint


# ---- the sheet ----------------------------------------------------------------------------------------------------------

class Sheet:
    def __init__(self, name, w, h, ppu, back=None, wrap=""):
        self.name, self.w, self.h, self.ppu, self.k = name, w, h, ppu, ppu / 200
        self.W, self.H = int(round(w * ppu)), int(round(h * ppu)); self.wrap = wrap
        self.rgb = np.zeros((self.H, self.W, 3), np.float32); self.a = np.zeros((self.H, self.W), np.float32)
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))  # The same picture on every run.
        self.edge = INK; self.lw = 0.06; self.shake = 1.0
        if back is not None:
            y, x = np.mgrid[0:self.H, 0:self.W]
            self.rgb[:] = (back if callable(back) else crayon(back))(x % N, y % N, self.k); self.a[:] = 1

    # Small helpers for loose, hand-made numbers.
    def r(self, a, b): return float(self.rng.uniform(a, b))
    def pick(self, items): return items[int(self.rng.integers(len(items)))]
    def vary(self, c, t=0.04): return tuple(float(np.clip(v + self.rng.uniform(-t, t), 0, 1)) for v in c)

    def wob(self, p, closed=True, amount=1.0, step=0.05):
        """Walks along a line and lets the hand shake a little."""
        p = arr(p); q = np.vstack([p, p[:1]]) if closed else p
        d = np.hypot(*np.diff(q, axis=0).T); s = np.concatenate([[0], np.cumsum(d)]); total = s[-1]
        if total <= 0:
            return p
        n = max(24 if closed else 6, int(total / step)); t = np.linspace(0, total, n, endpoint=not closed)
        out = np.stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])], 1); amp = 0.011 * amount * self.shake
        for axis in (0, 1):
            for wave, power in ((max(1, round(total / 0.9)), 1.0), (max(1, round(total / 0.33)), 0.45)):
                out[:, axis] += amp * power * np.sin(2 * math.pi * wave * t / total + self.rng.uniform(0, 7)) * self.rng.uniform(0.6, 1.2)
        return out

    def _area(self, p, pad):
        x = p[:, 0] * self.ppu; y = self.H - p[:, 1] * self.ppu
        x0, x1, y0, y1 = (int(math.floor(x.min() - pad)), int(math.ceil(x.max() + pad)), int(math.floor(y.min() - pad)), int(math.ceil(y.max() + pad)))
        # What spans a whole wrapping sheet is cut to exactly one repeat, or its ends would be coloured in twice.
        if "x" not in self.wrap or (x0 < 0 and x1 > self.W): x0, x1 = max(0, x0), min(self.W, x1)
        if "y" not in self.wrap or (y0 < 0 and y1 > self.H): y0, y1 = max(0, y0), min(self.H, y1)
        return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None

    def _mask(self, area, draw, soft):
        x0, y0, x1, y1 = area; q = 2
        im = Image.new("L", ((x1 - x0) * q, (y1 - y0) * q)); draw(ImageDraw.Draw(im), lambda p: [((u * self.ppu - x0) * q, (self.H - v * self.ppu - y0) * q) for u, v in p], q)
        im = im.reduce(q)
        if soft > 0: im = im.filter(ImageFilter.GaussianBlur(soft))
        return np.asarray(im).astype(np.float32) / 255

    def _grid(self, area):
        return np.meshgrid(np.arange(area[0], area[2]), np.arange(area[1], area[3]))

    def _put(self, area, alpha, color):
        gx, gy = self._grid(area)
        if self.wrap:
            # A shape wider than the sheet would land on itself, so it goes down in sheet-sized pieces.
            for cx in range(area[0], area[2], self.W):
                for cy in range(area[1], area[3], self.H):
                    sx, sy = slice(cx - area[0], cx - area[0] + self.W), slice(cy - area[1], cy - area[1] + self.H)
                    self._blend((gy[sy, sx] % self.H, gx[sy, sx] % self.W), alpha[sy, sx], color[sy, sx] if getattr(color, "ndim", 1) == 3 else color)
        else:
            self._blend((slice(area[1], area[3]), slice(area[0], area[2])), alpha, color)

    def _blend(self, at, alpha, color):
        old = self.a[at]; out = alpha + old * (1 - alpha); safe = np.maximum(out, 1e-5)[..., None]
        self.rgb[at] = (np.float32(color) * alpha[..., None] + self.rgb[at] * (old * (1 - alpha))[..., None]) / safe; self.a[at] = out

    def _ragged(self, m, area, amount=1.0):
        gx, gy = self._grid(area); gx, gy = gx % N, gy % N
        n = grain(0, 1.25 * self.k, 1.25 * self.k, 11)[gy, gx] * 0.13 + grain(0, 3 * self.k, 3 * self.k, 12)[gy, gx] * 0.08
        return np.clip((m - 0.5 + n * amount) * 2.6 + 0.5, 0, 1) * (m > 0.02)

    # ---- drawing ----
    def fill(self, p, stuff, alpha=1.0, rag=1.0, inside=None):
        """Colours a shape in. Stuff is a colour, meaning crayon, or a material."""
        p = arr(p); soft = 1.3 * self.k; area = self._area(p, 6 * self.k + 2)
        if area is None: return
        m = self._ragged(self._mask(area, lambda d, f, q: d.polygon(f(p), fill=255), soft), area, rag) * alpha
        if inside is not None: m = m * self._clip(area, inside)
        gx, gy = self._grid(area)
        self._put(area, m, (stuff if callable(stuff) else crayon(stuff))(gx % N, gy % N, self.k))

    def _clip(self, area, p):
        return self._mask(area, lambda d, f, q: d.polygon(f(arr(p)), fill=255), 0.8 * self.k)

    def line(self, p, width=None, color=None, alpha=1.0, shake=1.0, closed=False, taper=0.0, inside=None, rag=1.0):
        """A crayon line: the pressure changes along the way and the edges are fuzzy."""
        width = self.lw if width is None else width; color = self.edge if color is None else color
        p = arr(p)
        if len(p) == 2 and self.wrap:  # A line right across starts and ends on the seam, where its wobble meets itself.
            for axis, size in ((0, self.w), (1, self.h)):
                if "xy"[axis] in self.wrap and p[:, axis].min() < 0 and p[:, axis].max() > size: p[:, axis] = np.where(p[:, axis] < 0, 0, size)
        p = self.wob(p, closed, shake) if shake else p
        if closed: p = np.vstack([p, p[:1]])
        area = self._area(p, width * self.ppu + 5 * self.k + 2)
        if area is None: return
        t = np.linspace(0, 1, len(p)); press = 1 + 0.10 * np.sin(t * self.r(7, 19) + self.r(0, 7)) + 0.06 * np.sin(t * self.r(30, 60))
        if taper: press *= np.clip(np.minimum(t, 1 - t) / taper, 0.25, 1)
        px = width * self.ppu

        def draw(d, f, q):
            pts = f(p)
            for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
                w = px * q * press[i]; d.line([a, b], fill=255, width=max(1, int(round(w))))
                if w > 3: d.ellipse([b[0] - w / 2, b[1] - w / 2, b[0] + w / 2, b[1] + w / 2], fill=255)
            if px * q > 3:
                w = px * q * press[0]; a = pts[0]; d.ellipse([a[0] - w / 2, a[1] - w / 2, a[0] + w / 2, a[1] + w / 2], fill=255)
        m = self._mask(area, draw, min(1.6 * self.k, px * 0.16))
        thin = np.clip(px / (6 * self.k), 0, 1)
        m = self._ragged(m, area, (0.5 + 0.7 * thin) * rag) if px > 2.2 else np.clip(m * 1.15, 0, 1)
        if inside is not None: m = m * self._clip(area, inside)
        gx, gy = self._grid(area); gx, gy = gx % N, gy % N
        g = grain(0, 1.0 * self.k, 1.0 * self.k, 13)[gy, gx]; b = grain(40, 14 * self.k, 5 * self.k, 14)[gy, gx]
        c = np.float32(color) + (0.03 * b + np.clip(g - 1.0, 0, 1.5) * 0.16)[..., None]
        self._put(area, m * alpha * (1 - 0.10 * np.clip(g, 0, 2) * rag), np.clip(c, 0, 1))

    def shape(self, p, stuff, width=None, color=None, shake=1.0, alpha=1.0):
        """Fill and outline that wobble together. Hands back the wobbled outline, to clip details with."""
        p = self.wob(p, True, shake); self.fill(p, stuff, alpha)
        if width != 0: self.line(p, width, color, shake=0, closed=True)
        return p

    def shade(self, p, color=(0.30, 0.20, 0.28), alpha=0.25, angle=38, ramp=None, full=0.75, inside=None):
        """Soft pencil shading. ramp = (x0, y0, x1, y1): nothing at the first point, everything at the second."""
        p = arr(p); area = self._area(p, 6 * self.k + 2)
        if area is None: return
        m = self._mask(area, lambda d, f, q: d.polygon(f(p), fill=255), 1.5 * self.k); gx, gy = self._grid(area)
        if ramp:
            x0, y0, x1, y1 = ramp; u, v = gx / self.ppu, (self.H - gy) / self.ppu
            m = m * np.clip(((u - x0) * (x1 - x0) + (v - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
        if inside is not None: m = m * self._clip(area, inside)
        gx, gy = gx % N, gy % N
        s = grain(angle, 26 * self.k, 2.0 * self.k, 15)[gy, gx] * 0.8 + grain(0, 1.2 * self.k, 1.2 * self.k, 3)[gy, gx] * 0.35
        self._put(area, m * alpha * np.clip(full + 0.38 * s, 0, 1.25), color)

    def hatch(self, p, color=(0.35, 0.28, 0.30), angle=52, gap=0.07, width=0.014, alpha=0.4):
        """Separate pencil strokes across a shape."""
        p = arr(p); mid = p.mean(0); q = turn(p, -angle, mid); y = q[:, 1].min() + gap * self.r(0.2, 0.8)
        ring = np.vstack([q, q[:1]])
        while y < q[:, 1].max():
            a, b = ring[:-1], ring[1:]; hit = (a[:, 1] > y) != (b[:, 1] > y)
            xs = np.sort(a[hit, 0] + (y - a[hit, 1]) / (b[hit, 1] - a[hit, 1]) * (b[hit, 0] - a[hit, 0]))
            for x0, x1 in zip(xs[::2], xs[1::2]):
                if x1 - x0 > gap * 0.7:
                    s = min(0.12, (x1 - x0) * 0.2)
                    self.line(turn([(x0 + self.r(0, s), y), (x1 - self.r(0, s), y + self.r(-0.2, 0.2) * gap)], angle, mid), width, color, alpha * self.r(0.7, 1), shake=0.5, taper=0.2)
            y += gap * self.r(0.75, 1.25)

    def write(self, text, x, y, size, color, width=None, angle=0, gap=0.28, alpha=1.0, shake=0.7):
        """Block capitals the way a kid prints them. x, y is the middle of the word."""
        wide = [0.32 if c in "I1" else 0.4 if c == " " else 0.62 for c in text]; at = -(sum(wide) + gap * (len(text) - 1)) / 2
        for c, w in zip(text, wide):
            lean = self.r(-4, 4); up = self.r(-0.04, 0.04)
            for stroke in LETTERS.get(c, ()):
                q = turn(arr(stroke) * (w / 0.62 if c not in "I1" else 1, 1), lean, (w / 2, 0.5)) + (at, up - 0.5)
                self.line(place(q, x, y, angle, size), width or size * 0.16, color, alpha, shake=shake)
            at += w + gap

    def veil(self, color, alpha):
        """Lays tracing paper over everything so far, to push it further away."""
        self.rgb += (np.float32(color) - self.rgb) * alpha

    def light(self, alpha_map, color=(1, 0.97, 0.80)):
        self.rgb += (np.float32(color) - self.rgb) * np.clip(alpha_map, 0, 1)[..., None]

    def grid(self):
        """The unit position of every pixel."""
        y, x = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        return x / self.ppu, (self.H - y) / self.ppu

    def save(self, folder):
        a = np.clip(self.a, 0, 1); rgb = np.clip(self.rgb, 0, 1); out = ART / folder / (self.name + ".png"); out.parent.mkdir(parents=True, exist_ok=True)
        if a.min() > 0.995:
            Image.fromarray(tidy(rgb)).save(out, optimize=True); return out
        solid = a > 0.02; rgb = np.where(solid[..., None], rgb, 0); known = solid.copy()
        for _ in range(8):  # Colour runs on past the edge, or shrinking the picture mixes black into the outline.
            total = np.zeros_like(rgb); count = np.zeros(known.shape, np.float32)
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                near = np.roll(known, (dy, dx), (0, 1)); total += np.roll(rgb, (dy, dx), (0, 1)) * near[..., None]; count += near
            new = ~known & (count > 0); rgb[new] = total[new] / count[new][:, None]; known |= new
        Image.fromarray(np.dstack([tidy(rgb), (np.where(solid, a, 0) * 255 + 0.5).astype(np.uint8)])).save(out, optimize=True)
        return out


_O = [tuple(q) for q in ell(0.31, 0.5, 0.29, 0.5, 90, 450, 20)] + [(0.31, 1.0)]
LETTERS = {
    "A": [[(0, 0), (0.31, 1), (0.62, 0)], [(0.12, 0.38), (0.5, 0.38)]],
    "B": [[(0.04, 0), (0.04, 1)], [tuple(q) for q in curve([(0.04, 1), (0.42, 0.95), (0.48, 0.74), (0.36, 0.55), (0.06, 0.53)])], [tuple(q) for q in curve([(0.06, 0.53), (0.46, 0.48), (0.58, 0.26), (0.44, 0.04), (0.04, 0)])]],
    "C": [[tuple(q) for q in ell(0.34, 0.5, 0.31, 0.5, 50, 310, 18)]],
    "D": [[(0.04, 0), (0.04, 1)], [tuple(q) for q in curve([(0.04, 1), (0.4, 0.9), (0.6, 0.5), (0.4, 0.1), (0.04, 0)])]],
    "E": [[(0.56, 1), (0.05, 1), (0.05, 0), (0.58, 0)], [(0.05, 0.52), (0.46, 0.52)]],
    "G": [[tuple(q) for q in ell(0.34, 0.5, 0.31, 0.5, 50, 330, 18)] + [(0.62, 0.45), (0.36, 0.45)]],
    "H": [[(0.04, 0), (0.04, 1)], [(0.58, 0), (0.58, 1)], [(0.04, 0.5), (0.58, 0.5)]],
    "I": [[(0.16, 0), (0.16, 1)]],
    "K": [[(0.04, 0), (0.04, 1)], [(0.56, 1), (0.06, 0.46), (0.6, 0)]],
    "L": [[(0.06, 1), (0.06, 0), (0.56, 0)]],
    "M": [[(0, 0), (0.06, 1), (0.31, 0.35), (0.56, 1), (0.62, 0)]],
    "N": [[(0.04, 0), (0.04, 1), (0.58, 0), (0.58, 1)]],
    "O": [_O],
    "P": [[(0.05, 0), (0.05, 1)], [tuple(q) for q in curve([(0.05, 1), (0.48, 0.94), (0.56, 0.72), (0.42, 0.48), (0.06, 0.44)])]],
    "R": [[(0.05, 0), (0.05, 1)], [tuple(q) for q in curve([(0.05, 1), (0.48, 0.94), (0.56, 0.72), (0.42, 0.5), (0.06, 0.46)])], [(0.3, 0.46), (0.6, 0)]],
    "S": [[tuple(q) for q in curve([(0.56, 0.84), (0.34, 1.0), (0.08, 0.84), (0.14, 0.6), (0.46, 0.44), (0.56, 0.2), (0.32, 0.0), (0.04, 0.15)])]],
    "T": [[(0, 1), (0.62, 1)], [(0.31, 1), (0.31, 0)]],
    "U": [[tuple(q) for q in curve([(0.05, 1), (0.05, 0.35), (0.31, 0), (0.57, 0.35), (0.57, 1)])]],
    "W": [[(0, 1), (0.15, 0), (0.31, 0.65), (0.47, 0), (0.62, 1)]],
    "X": [[(0.02, 0), (0.6, 1)], [(0.02, 1), (0.6, 0)]],
    "Y": [[(0.02, 1), (0.31, 0.5), (0.6, 1)], [(0.31, 0.5), (0.31, 0)]],
    "Z": [[(0.04, 1), (0.58, 1), (0.04, 0), (0.6, 0)]],
    "-": [[(0.1, 0.45), (0.5, 0.45)]],
    "1": [[(0.02, 0.78), (0.18, 1), (0.18, 0)]],
    "2": [[tuple(q) for q in curve([(0.06, 0.78), (0.3, 1), (0.54, 0.76), (0.34, 0.4), (0.04, 0)])] + [(0.58, 0)]],
    "3": [[tuple(q) for q in curve([(0.06, 0.88), (0.34, 1), (0.52, 0.76), (0.26, 0.54), (0.56, 0.3), (0.34, 0), (0.04, 0.12)])]],
    "4": [[(0.44, 0), (0.44, 1), (0.03, 0.34), (0.6, 0.34)]],
    "5": [[(0.54, 1), (0.12, 1), (0.08, 0.58)] + [tuple(q) for q in curve([(0.08, 0.58), (0.36, 0.64), (0.56, 0.34), (0.34, 0), (0.04, 0.1)])]],
    "6": [[tuple(q) for q in curve([(0.48, 1), (0.16, 0.7), (0.06, 0.3), (0.3, 0), (0.56, 0.28), (0.34, 0.54), (0.09, 0.36)])]],
}
