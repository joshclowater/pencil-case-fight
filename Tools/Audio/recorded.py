"""The sounds of the opening scene that have to be real: children, the school bell, a pencil on paper, a cat.

    python3 Tools/Audio/recorded.py              writes all of them
    python3 Tools/Audio/recorded.py Drawing      writes only that one

Cuts and mixes the recordings in Tools/Audio/recordings (all CC0, see SOURCES.md there) into Assets/_Project/Audio/Sfx, next to what
make_sfx.py makes. Drawing follows the strokes of the wizard, so run it again when Strokes.json or the timing in IntroView.cs changes.
"""
import json
import sys
import wave
import zlib
from pathlib import Path

import numpy as np

from make_sfx import RATE, at, path, squash, thump
from synth import band, mix, save, tidy

HERE = Path(__file__).resolve().parent
STROKES = HERE.parents[1] / "Assets/_Project/Art/Intro/Strokes.json"
DRAWING = 10.62  # Seconds: Drawn - Draws + Longer in IntroView.cs.


def take(name, start=0.0, end=None):
    """A piece of a recording, as loud as all the others."""
    w = wave.open(str(HERE / "recordings" / (name + ".wav"))); x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768
    x = x[at(start):at(end) if end else None]; x = x - x.mean()
    return 0.2 * x / max(1e-6, np.sqrt((x ** 2).mean()))


def even(x, seconds=0.06, most=6.0):
    """Takes the ups and downs out of a recording, so that it can be given new ones."""
    n = at(seconds); e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, "same")); return x * np.minimum(most, 0.2 / np.maximum(e, 1e-4))


def soften(x):
    """What makes a pencil scratchy is the hiss on top and the crackle of every grain. Without them it is a breath on the paper."""
    f = np.fft.rfftfreq(len(x), 1 / RATE); return np.fft.irfft(np.fft.rfft(x) * (f ** 2 / (f ** 2 + 900 ** 2)) / (1 + (f / 2900) ** 2) ** 1.4, len(x))


def paper(seconds, rng):
    """A pencil that never lifts: the loud parts of the recording, one after the other, and soft."""
    x = take("pencil_strokes"); parts = [x[at(a):at(b)] for a, b in ((0.3, 2.9), (6.1, 9.0), (12.2, 15.2))]; out = np.zeros(at(seconds)); t = 0; over = at(0.08); i = 0
    while t < len(out):
        p = even(parts[i % 3], 0.012, 20).copy(); ramp = np.linspace(0, 1, over); p[:over] *= ramp; p[-over:] *= ramp[::-1]; n = min(len(p), len(out) - t); out[t:t + n] += p[:n]; t += len(p) - over; i += 1
    out = even(out, 0.010, 20); out = soften(out); return 0.2 * out / np.sqrt((out ** 2).mean())


def speed(way, seconds, n):
    """How fast the point moves over the paper at every moment, 0 to about 1, and 0 while it is lifted."""
    t = np.array([p["t"] for p in way]) * seconds / max(p["t"] for p in way); x, y = (np.array([p[k] for p in way]) for k in "xy"); v = np.zeros(n)
    for i in range(1, len(way)):
        if way[i]["down"] == 1: v[at(t[i - 1]):at(t[i])] = np.hypot(x[i] - x[i - 1], y[i] - y[i - 1]) / max(1e-3, t[i] - t[i - 1])
    k = np.hanning(at(0.07)); v = np.convolve(v, k / k.sum(), "same"); return v / np.percentile(v[v > 1e-3], 90)


def drawing(rng):
    way = json.loads(STROKES.read_text())["wizard"]["way"]; s = DRAWING; n = at(s + 0.1); v = speed(way, s, n)
    x = paper(s + 0.1, rng) * np.clip(v, 0, 1.25) ** 0.8
    # The eyebrows at the end are pressed a little harder.
    starts = [i for i in range(1, len(way)) if way[i]["down"] == 1 and way[i - 1]["down"] == 0]; last = max(p["t"] for p in way)
    press = np.ones(n); press[at(way[starts[-2]]["t"] / last * s) - at(0.03):] = 1.35
    return x * press


def scrawl(rng):
    """The same pencil in an angry fist: faster, harder, and lower."""
    way = json.loads(STROKES.read_text())["scribble"]["way"]; n = at(1.75); v = speed(way, 1.7, n); x = paper(1.75, rng)
    beat = 0.45 + 0.55 * np.abs(np.sin(np.pi * np.cumsum(np.linspace(7, 15, n)) / RATE)); low = band(x, RATE, 200, 1500)
    return squash((x + 1.6 * low) * np.clip(0.35 + v, 0, 1.3) * beat * path(n, (0, 0.5), (1.6, 1.1), (1.75, 0.3)), 1.3)


def stroke(a):
    def make(rng):
        x = soften(even(take("pencil_strokes", a, a + 0.28), 0.012, 20)); return x * np.sin(np.linspace(0, np.pi, len(x))) ** 0.7
    return make


def slash(rng):
    x = paper(0.3, rng) * path(at(0.3), (0, 0), (0.04, 1), (0.2, 0.9), (0.26, 0)); return mix(at(0.3), (x, 0, 1), (thump(at(0.08), 240, 130, 0.015), at(0.2), 0.12))


def class_leaves(rng):
    """Real children at a school break, laughing and calling. They crowd past, and then they are only heard through the door."""
    n = at(4.4); crowd = take("children_on_break", 0.2, 4.6)[:n]; laugh = take("preteens_laughing", 0.6, 5.0)[:n]; x = crowd + 0.55 * laugh * path(n, (0, 0.5), (0.8, 1), (3, 1), (4.4, 0.6))
    feet = []
    for i in range(70):
        t = 0.3 + 3.3 * (i / 70) ** 0.9 + rng.uniform(-0.05, 0.05); feet.append((thump(at(0.09), rng.uniform(95, 140), 60, 0.02, 1.5), at(max(0, t)), rng.uniform(0.04, 0.12)))
    far = band(x, RATE, 80, 750) * 1.3; k = path(n, (0, 0), (2.4, 0), (3.2, 1), (4.4, 1))
    x = squash(even(x, 0.25, 2.5) * 1.6, 1.8)
    return mix(n, ((x * (1 - k) + far * k) * path(n, (0, 0), (0.35, 0.75), (1.0, 1), (2.3, 1), (3.2, 0.42), (4.1, 0), (4.4, 0)), 0, 1), *feet)


# When an end of the pencil hits the desk, in seconds after the first time, and how hard: PencilFall.Hits. The sound has to change with them.
RATTLE = ((0, 0.89), (0.027, 1.0), (0.269, 0.37), (0.301, 0.69), (0.407, 0.21), (0.446, 0.34), (0.488, 0.13), (0.521, 0.14), (0.562, 0.10))


def pencil_drop(rng):
    """The taps of a real pencil, one for every time it hits, and then the whisper of it rolling."""
    x = take("pencil_dropped"); e = np.convolve(np.abs(x), np.ones(at(0.002)) / at(0.002), "same"); on, i = [], 0
    while i < len(x) - at(0.05) and len(on) < 5:  # Where the recording has a tap of its own.
        if e[i] > 0.25 * e.max(): k = i + int(np.argmax(e[i:i + at(0.006)])); on.append(max(0, k - at(0.004))); i = k + at(0.04)
        else: i += 1
    parts = []
    for n, (t, hard) in enumerate(RATTLE):
        o = on[n % len(on)]; tap = x[o:o + at(0.05)]; tap = tap / np.abs(tap).max() * path(len(tap), (0, 1), (0.02, 0.7), (0.05, 0)); parts.append((tap, at(t), hard ** 0.8))
    n = at(1.3); roll = band(rng.standard_normal(n), RATE, 500, 2600) * (0.4 + 0.6 * np.maximum(0, np.sin(2 * np.pi * np.cumsum(np.linspace(16, 5, n)) / RATE)) ** 3) * path(n, (0, 0), (0.5, 0), (0.62, 1), (1.25, 0), (1.3, 0))
    return mix(n, *parts, (roll / np.abs(roll).max(), 0, 0.05))


def bell(rng):
    n = at(2.4); x = band(take("school_bell", 0.0, 2.4)[:n], RATE, 200, 7500); return x * path(n, (0, 1), (1.15, 1), (1.3, 0.35), (1.7, 0.12), (2.4, 0))


SOUNDS = {
    "Drawing": drawing, "Scrawl": scrawl, "Stroke1": stroke(0.9), "Stroke2": stroke(7.0), "Stroke3": stroke(13.4), "Slash": slash, "ClassLeaves": class_leaves, "SchoolBell": bell,
    "Giggle": lambda rng: squash(even(take("child_laughing"), 0.12, 3.0) * 2.0, 2.0), "PencilDrop": pencil_drop, "Mew": lambda rng: take("cat_meow", 0.08, 0.85), "Purr": lambda rng: band(take("cat_purr", 0.0, 1.35), RATE, 60, 3000),
}

if __name__ == "__main__":
    for name in sys.argv[1:] or SOUNDS:
        print(save("Sfx", name, tidy(SOUNDS[name](np.random.default_rng(zlib.crc32(name.encode()))), RATE, fade_out=0.06), RATE))
