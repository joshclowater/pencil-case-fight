"""Small sound-making helpers for make_sfx.py. Needs only Python 3.9+ and numpy.

Signals are float numpy arrays in -1..1. Everything is seeded, so running a script twice writes identical files.
"""
import os
import wave

import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Assets", "_Project", "Audio"))


def secs(n, rate):
    """Sample times for n seconds."""
    return np.arange(int(round(n * rate))) / rate


def note(name):
    """'A4' -> 440.0. Sharps as 'C#5', flats as 'Bb3'."""
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    step += name.count("#") - name[1:].count("b")
    return 440.0 * 2 ** ((step + 12 * (int(name[-1]) + 1) - 69) / 12)


def phase(freq, rate, length=None):
    """Running phase in cycles for a fixed or changing (array) frequency."""
    f = np.full(length, float(freq)) if np.isscalar(freq) else np.asarray(freq, float)
    return np.cumsum(f) / rate


def sine(freq, rate, length=None):
    return np.sin(2 * np.pi * phase(freq, rate, length))


def tri(freq, rate, length=None):
    return 2 * np.abs(2 * (phase(freq, rate, length) % 1) - 1) - 1


def glide(start, end, length, curve=1.0):
    """Frequency (or level) moving from start to end. Curve above 1 changes late, below 1 changes early."""
    return start * (end / start) ** (np.linspace(0, 1, length) ** curve)


def decay(length, rate, half_life, attack=0.002):
    """Fast attack, then falls by half every half_life seconds."""
    t = np.arange(length) / rate
    return np.minimum(1, t / max(attack, 1 / rate)) * 0.5 ** (t / half_life)


def noise(length, rng):
    return rng.uniform(-1, 1, length)


def band(x, rate, low=None, high=None, soft=0.35):
    """Zero-phase band filter done on the spectrum, with gentle edges measured in octaves."""
    n = len(x)
    size = 2 ** int(np.ceil(np.log2(max(2, n * 2))))
    f = np.maximum(np.fft.rfftfreq(size, 1 / rate), 1e-3)
    g = np.ones_like(f)
    if low:
        g *= 1 / (1 + np.exp(-np.log2(f / low) / soft * 2))
    if high:
        g *= 1 / (1 + np.exp(np.log2(f / high) / soft * 2))
    return np.fft.irfft(np.fft.rfft(x, size) * g, size)[:n]


def mix(length, *parts):
    """Adds (signal, start sample, gain) parts into one buffer. Whatever runs past the end is cut."""
    out = np.zeros(length)
    for x, at, gain in parts:
        end = min(length, at + len(x))
        if end > at:
            out[at:end] += x[: end - at] * gain
    return out


def tidy(x, rate, peak=0.7, fade_in=0.001, fade_out=0.01):
    """Removes any offset, fades the edges so nothing clicks, and sets the peak."""
    x = x - x.mean()
    a, b = max(1, int(fade_in * rate)), max(1, int(fade_out * rate))
    x[:a] *= np.linspace(0, 1, a)
    x[-b:] *= np.linspace(1, 0, b)
    return x * (peak / max(1e-9, np.abs(x).max()))


def save(folder, name, x, rate):
    """Writes 16-bit WAV. One-dimensional is mono; shape (samples, 2) is stereo."""
    x = np.asarray(x, float)
    assert np.isfinite(x).all(), name + " has bad samples"
    assert np.abs(x).max() <= 1.0, name + " clips"
    path = os.path.join(ROOT, folder, name + ".wav")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((x * 32767).round().astype("<i2").tobytes())
    return path
