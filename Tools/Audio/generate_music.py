#!/usr/bin/env python3
"""
Procedural soundtrack generator for Pencil Case Fight.
Generates two seamlessly looping stereo WAV tracks:
  1. TitleMusic.wav — bright, whimsical, heroic sketchbook adventure (116 BPM, C major, 16 bars)
  2. FightMusic.wav — energetic, driving kid-friendly arcade beat-'em-up (138 BPM, D Dorian / F major, 24 bars)

Uses NumPy-only subtractive, FM, and physical-modeling-inspired synthesis with
stereo panning, Schroeder-style reverb, soft-clipping bus mastering, and
seamless circular tail-wrapping so loops have zero click at the boundary.

Usage:
    python3 Tools/Audio/generate_music.py [output_dir]
"""

import math
import os
import sys
import wave
from pathlib import Path
import numpy as np

SR = 44100


# ---------- Musical Helpers ----------

NOTE_MAP = {
    'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3,
    'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
    'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11,
}


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def note_to_midi(name: str) -> int:
    if len(name) >= 2 and name[1] in ('#', 'b'):
        pc = NOTE_MAP[name[:2]]
        octave = int(name[2:])
    else:
        pc = NOTE_MAP[name[0]]
        octave = int(name[1:])
    return (octave + 1) * 12 + pc


def note_hz(name: str) -> float:
    return midi_to_hz(note_to_midi(name))


# ---------- DSP / Filtering ----------

def one_pole_lp(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    """Fast vectorized-ish one-pole lowpass via FFT or simple RC filter."""
    # Use FFT-based smooth lowpass for speed and zero-phase or gentle rolloff
    n = len(x)
    if n == 0:
        return x
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    # 2nd-order Butterworth-like magnitude response
    ratio = freqs / max(cutoff_hz, 20.0)
    h = 1.0 / np.sqrt(1.0 + ratio ** 4)
    return np.fft.irfft(np.fft.rfft(x) * h, n=n)


def one_pole_hp(x: np.ndarray, cutoff_hz: float) -> np.ndarray:
    n = len(x)
    if n == 0:
        return x
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    ratio = max(cutoff_hz, 10.0) / np.maximum(freqs, 1e-6)
    h = 1.0 / np.sqrt(1.0 + ratio ** 4)
    h[0] = 0.0
    return np.fft.irfft(np.fft.rfft(x) * h, n=n)


def adsr_env(n: int, attack: float, decay: float, sustain: float, release: float, dur_s: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR
    env = np.zeros(n, dtype=np.float64)
    a_end = min(attack, dur_s)
    d_end = min(attack + decay, dur_s)
    r_start = dur_s
    r_end = dur_s + release

    # Attack
    m_a = t < a_end
    if a_end > 0:
        env[m_a] = t[m_a] / a_end
    # Decay
    m_d = (t >= a_end) & (t < d_end)
    if d_end > a_end:
        env[m_d] = 1.0 - (1.0 - sustain) * ((t[m_d] - a_end) / (d_end - a_end))
    # Sustain
    m_s = (t >= d_end) & (t < r_start)
    env[m_s] = sustain
    # Release
    m_r = (t >= r_start) & (t < r_end)
    if release > 0:
        # Release from actual level at r_start
        if dur_s < a_end and a_end > 0:
            lvl = dur_s / a_end
        elif dur_s < d_end and d_end > a_end:
            lvl = 1.0 - (1.0 - sustain) * ((dur_s - a_end) / (d_end - a_end))
        else:
            lvl = sustain
        env[m_r] = lvl * np.exp(-4.5 * (t[m_r] - r_start) / release)
    return env


def add_stereo_wrapped(buf_l: np.ndarray, buf_r: np.ndarray, sig: np.ndarray, start_sample: int, pan: float = 0.0, gain: float = 1.0):
    """Mix mono signal into stereo buffer with circular wrap-around for seamless loops."""
    loop_len = len(buf_l)
    n = len(sig)
    # Constant-power pan (-1 left, 0 center, +1 right)
    angle = (pan + 1.0) * 0.25 * math.pi
    gl = math.cos(angle) * gain
    gr = math.sin(angle) * gain

    idx = (start_sample + np.arange(n)) % loop_len
    np.add.at(buf_l, idx, sig * gl)
    np.add.at(buf_r, idx, sig * gr)


def simple_stereo_reverb(buf_l: np.ndarray, buf_r: np.ndarray, wet: float = 0.18, decay: float = 0.38):
    """Circular-wrapped multi-tap stereo reverb so tails wrap seamlessly across the loop."""
    n = len(buf_l)
    # Prime-ish tap delays in ms for lush, smooth ambience
    taps_l = [(23, 0.55), (41, 0.42), (67, 0.33), (103, 0.25), (149, 0.18), (211, 0.12), (283, 0.08)]
    taps_r = [(29, 0.55), (47, 0.42), (73, 0.33), (109, 0.25), (157, 0.18), (223, 0.12), (293, 0.08)]

    # Band-limit input to reverb so it stays warm and clean
    in_l = one_pole_lp(one_pole_hp(buf_l, 220.0), 4800.0)
    in_r = one_pole_lp(one_pole_hp(buf_r, 220.0), 4800.0)

    rev_l = np.zeros(n, dtype=np.float64)
    rev_r = np.zeros(n, dtype=np.float64)
    for ms, g in taps_l:
        shift = int(ms * SR / 1000.0) % n
        rev_l += np.roll(in_l, shift) * (g * decay)
        rev_r += np.roll(in_l, (shift + 173) % n) * (g * decay * 0.45)
    for ms, g in taps_r:
        shift = int(ms * SR / 1000.0) % n
        rev_r += np.roll(in_r, shift) * (g * decay)
        rev_l += np.roll(in_r, (shift + 197) % n) * (g * decay * 0.45)

    return buf_l + rev_l * wet, buf_r + rev_r * wet


# ---------- Instruments ----------

def synth_marimba(freq: float, dur_s: float) -> np.ndarray:
    """Warm, woody marimba/xylophone mallet tone."""
    rel = 0.22
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Fundamental + woody 4th harmonic + quick mallet click
    sig = (
        1.00 * np.sin(2 * math.pi * freq * t) * np.exp(-5.2 * t)
        + 0.32 * np.sin(2 * math.pi * freq * 3.98 * t) * np.exp(-16.0 * t)
        + 0.14 * np.sin(2 * math.pi * freq * 9.1 * t) * np.exp(-38.0 * t)
    )
    # Soft attack ramp to avoid click
    att = np.minimum(t / 0.004, 1.0)
    env = adsr_env(n, 0.003, 0.08, 0.65, rel, dur_s)
    return sig * att * np.minimum(env * 1.4, 1.0)


def synth_playful_lead(freq: float, dur_s: float, bright: float = 0.5) -> np.ndarray:
    """Warm, bouncy cartoon/arcade flute-ocarina lead with gentle vibrato."""
    rel = 0.16
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    vib_depth = 0.005 * np.clip((t - 0.10) / 0.14, 0.0, 1.0)
    phase = 2 * math.pi * freq * (t + vib_depth * (1.0 - np.cos(2 * math.pi * 5.4 * t)) / (2 * math.pi * 5.4))

    sig = (
        0.82 * np.sin(phase)
        + 0.22 * np.sin(2 * phase) * (0.55 + 0.35 * bright)
        + 0.14 * np.sin(3 * phase)
        + 0.05 * np.sin(5 * phase) * bright
    )
    env = adsr_env(n, 0.015, 0.09, 0.72, rel, dur_s)
    return one_pole_lp(sig * env, 4600.0)


def synth_warm_pad(freqs: list, dur_s: float) -> np.ndarray:
    """Soft warm string/organ pad bed that glues chords together."""
    rel = 0.30
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    for f in freqs:
        p1 = 2 * math.pi * f * t
        p2 = 2 * math.pi * (f * 1.003) * t
        sig += (0.65 * np.sin(p1) + 0.35 * np.sin(p2) + 0.18 * np.sin(2 * p1))
    env = adsr_env(n, 0.09, 0.15, 0.80, rel, dur_s)
    return one_pole_lp(sig * env, 2200.0) / max(len(freqs), 1) ** 0.65


def synth_plucked_chord(freqs: list, dur_s: float, strum_s: float = 0.012) -> np.ndarray:
    """Playful acoustic-ukulele / pizzicato strummed chord."""
    rel = 0.25
    total_s = dur_s + rel + strum_s * len(freqs)
    n = int(total_s * SR)
    out = np.zeros(n, dtype=np.float64)
    for i, f in enumerate(freqs):
        off = int(i * strum_s * SR)
        ln = n - off
        t = np.arange(ln, dtype=np.float64) / SR
        # Bright pluck decaying to warm fundamental
        s = (
            0.70 * np.sin(2 * math.pi * f * t) * np.exp(-3.4 * t)
            + 0.35 * np.sin(2 * math.pi * 2 * f * t) * np.exp(-6.5 * t)
            + 0.18 * np.sin(2 * math.pi * 3 * f * t) * np.exp(-11.0 * t)
            + 0.09 * np.sin(2 * math.pi * 4 * f * t) * np.exp(-18.0 * t)
        )
        att = np.minimum(t / 0.004, 1.0)
        gate = adsr_env(ln, 0.004, 0.05, 0.85, rel, dur_s)
        out[off:] += s * att * gate
    return out / max(len(freqs), 1) ** 0.65


def synth_warm_bass(freq: float, dur_s: float, punch: float = 0.5) -> np.ndarray:
    """Round, bouncy bass with harmonic punch."""
    rel = 0.08
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    phase = 2 * math.pi * freq * t
    # Fundamental + 2nd + decaying 3rd/4th for woody/synth punch
    sig = (
        0.95 * np.sin(phase)
        + (0.38 + 0.22 * punch) * np.sin(2 * phase) * np.exp(-2.8 * t)
        + (0.18 + 0.20 * punch) * np.sin(3 * phase) * np.exp(-7.5 * t)
        + 0.12 * punch * np.sin(4 * phase) * np.exp(-13.0 * t)
    )
    env = adsr_env(n, 0.005, 0.08, 0.78, rel, dur_s)
    return np.tanh(sig * 1.15) * env


def synth_hero_brass_lead(freq: float, dur_s: float) -> np.ndarray:
    """Warm, punchy arcade synth-brass / rock-lead with bite and vibrato."""
    rel = 0.12
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    vib = 0.0055 * np.clip((t - 0.08) / 0.12, 0.0, 1.0)
    p1 = 2 * math.pi * freq * (t + vib * np.sin(2 * math.pi * 5.8 * t) / (2 * math.pi * 5.8))
    p2 = 2 * math.pi * (freq * 1.004) * (t + vib * np.sin(2 * math.pi * 5.8 * t) / (2 * math.pi * 5.8))

    # Band-limited additive saw with warm brass filter envelope
    bright_env = 0.35 + 0.65 * np.exp(-6.0 * t)
    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 8):
        if freq * k > 5500:
            break
        amp = (1.0 / (k ** 1.15)) * (bright_env ** ((k - 1) * 0.45))
        sig += amp * (np.sin(k * p1) + 0.85 * np.sin(k * p2)) * 0.5

    env = adsr_env(n, 0.010, 0.08, 0.78, rel, dur_s)
    return one_pole_lp(np.tanh(sig * 0.85) * env, 3800.0)


def synth_power_stab(freqs: list, dur_s: float) -> np.ndarray:
    """Punchy rhythmic arcade synth/guitar chord stab."""
    rel = 0.09
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    bright = np.exp(-7.5 * t)
    for f in freqs:
        p = 2 * math.pi * f * t
        sig += (
            0.70 * np.sin(p)
            + 0.42 * np.sin(2 * p) * (0.4 + 0.6 * bright)
            + 0.25 * np.sin(3 * p) * bright
            + 0.14 * np.sin(5 * p) * bright
        )
    env = adsr_env(n, 0.005, 0.06, 0.60, rel, dur_s)
    return np.tanh(sig * 0.85) * env / max(len(freqs), 1) ** 0.55


def synth_arp_bell(freq: float, dur_s: float) -> np.ndarray:
    """Sparkly chiptune-bell arpeggio accent."""
    rel = 0.16
    n = int((dur_s + rel) * SR)
    t = np.arange(n, dtype=np.float64) / SR
    # Simple FM bell
    mod = 1.4 * np.exp(-10.0 * t) * np.sin(2 * math.pi * freq * 2.0 * t)
    sig = np.sin(2 * math.pi * freq * t + mod) * np.exp(-5.5 * t)
    att = np.minimum(t / 0.003, 1.0)
    return sig * att


# ---------- Drums ----------

def drum_kick(punchy: bool = False) -> np.ndarray:
    dur = 0.22 if punchy else 0.19
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f_start = 155.0 if punchy else 125.0
    f_end = 46.0 if punchy else 50.0
    # Instantaneous frequency exponential drop -> integrated phase
    tau = 0.032 if punchy else 0.038
    phase = 2 * math.pi * (f_end * t + (f_start - f_end) * tau * (1.0 - np.exp(-t / tau)))
    body = np.sin(phase) * np.exp(-12.5 * t)
    click = np.sin(2 * math.pi * 1200.0 * t) * np.exp(-180.0 * t) * (0.28 if punchy else 0.15)
    return np.tanh((body + click) * (1.45 if punchy else 1.15))


def drum_snare(rng: np.random.Generator, tight: bool = False) -> np.ndarray:
    dur = 0.17 if tight else 0.15
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    tone = np.sin(2 * math.pi * (195.0 * np.exp(-12 * t) + 145.0) * t) * np.exp(-22.0 * t)
    noise = rng.standard_normal(n)
    noise = one_pole_hp(one_pole_lp(noise, 7200.0), 1100.0) * np.exp(-(20.0 if tight else 24.0) * t)
    return np.tanh((0.55 * tone + (0.65 if tight else 0.45) * noise) * 1.2)


def drum_hihat(rng: np.random.Generator, open_hat: bool = False) -> np.ndarray:
    dur = 0.22 if open_hat else 0.055
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    noise = one_pole_hp(noise, 6200.0)
    decay = 14.0 if open_hat else 65.0
    return noise * np.exp(-decay * t) * 0.42


def drum_woodblock(high: bool = True) -> np.ndarray:
    dur = 0.07
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f = 920.0 if high else 680.0
    sig = (np.sin(2 * math.pi * f * t) + 0.35 * np.sin(2 * math.pi * f * 1.52 * t)) * np.exp(-48.0 * t)
    return sig * np.minimum(t / 0.002, 1.0) * 0.6


def drum_crash(rng: np.random.Generator) -> np.ndarray:
    dur = 0.95
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    noise = one_pole_hp(rng.standard_normal(n), 3800.0)
    # Metallic shimmer
    shimmer = sum(np.sin(2 * math.pi * f * t) for f in (3120, 4410, 5890, 7340)) * 0.06
    return (noise * 0.35 + shimmer) * np.exp(-3.4 * t) * np.minimum(t / 0.004, 1.0)


def drum_tom(freq: float) -> np.ndarray:
    dur = 0.19
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float64) / SR
    tau = 0.045
    phase = 2 * math.pi * (freq * 0.72 * t + freq * 0.55 * tau * (1.0 - np.exp(-t / tau)))
    return np.sin(phase) * np.exp(-14.0 * t) * 0.85


# ---------- Mastering & Export ----------

def master_and_save(buf_l: np.ndarray, buf_r: np.ndarray, path: str, target_rms_db: float = -13.5):
    # Remove any DC offset
    buf_l = buf_l - np.mean(buf_l)
    buf_r = buf_r - np.mean(buf_r)

    # Gentle highpass at 28 Hz to keep bass tight
    buf_l = one_pole_hp(buf_l, 28.0)
    buf_r = one_pole_hp(buf_r, 28.0)

    # Normalize to target RMS, then soft-limit peaks
    rms = math.sqrt(0.5 * (float(np.mean(buf_l ** 2)) + float(np.mean(buf_r ** 2))) + 1e-12)
    target_rms = 10.0 ** (target_rms_db / 20.0)
    gain = target_rms / rms
    buf_l = buf_l * gain
    buf_r = buf_r * gain

    # Transparent soft-clipper so peaks stay under -0.8 dBFS (~0.91)
    ceiling = 0.90
    buf_l = ceiling * np.tanh(buf_l / ceiling)
    buf_r = ceiling * np.tanh(buf_r / ceiling)

    # Interleave 16-bit PCM stereo
    interleaved = np.empty(len(buf_l) * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(buf_l * 32767.0, -32768, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(buf_r * 32767.0, -32768, 32767).astype(np.int16)

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(interleaved.tobytes())

    dur = len(buf_l) / SR
    peak = max(float(np.max(np.abs(buf_l))), float(np.max(np.abs(buf_r))))
    final_rms = math.sqrt(0.5 * (float(np.mean(buf_l ** 2)) + float(np.mean(buf_r ** 2))))
    seam_diff = max(abs(float(buf_l[0] - buf_l[-1])), abs(float(buf_r[0] - buf_r[-1])))
    print(f"Wrote {path}: {dur:.2f}s, peak={20*math.log10(peak+1e-9):.1f} dBFS, rms={20*math.log10(final_rms+1e-9):.1f} dBFS, seam_jump={seam_diff:.5f}")


# =====================================================================
# TRACK 1: TITLE SCREEN — "Sketchbook Heroes"
# 116 BPM, C Major, 16 bars (~33.10 s)
# Whimsical, bouncy, inviting Saturday-morning adventure theme!
# =====================================================================

def generate_title_music(out_path: str):
    rng = np.random.default_rng(42)
    bpm = 116.0
    beat_s = 60.0 / bpm
    bars = 16
    total_beats = bars * 4
    loop_len = int(round(total_beats * beat_s * SR))

    buf_l = np.zeros(loop_len, dtype=np.float64)
    buf_r = np.zeros(loop_len, dtype=np.float64)

    def at(beat: float) -> int:
        return int(round(beat * beat_s * SR))

    # Chord progression (16 bars: A section 1-8, B section 9-16)
    # Bright, adventurous progression with playful ii-V turnarounds
    chords = [
        # A1 (bars 0-3): C - G - Am - F
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['B3', 'D4', 'G4'], 'G2', 'D2'),
        (['C4', 'E4', 'A4'], 'A2', 'E2'),
        (['C4', 'F4', 'A4'], 'F2', 'C2'),
        # A2 (bars 4-7): C - Em - Dm7 - G7
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['B3', 'E4', 'G4'], 'E2', 'B2'),
        (['D4', 'F4', 'A4', 'C5'], 'D2', 'A2'),
        (['B3', 'D4', 'F4', 'G4'], 'G2', 'D2'),
        # B1 (bars 8-11): F - G - Em - Am (lifted adventurous bridge!)
        (['C4', 'F4', 'A4'], 'F2', 'C3'),
        (['D4', 'G4', 'B4'], 'G2', 'D3'),
        (['E4', 'G4', 'B4'], 'E2', 'B2'),
        (['C4', 'E4', 'A4'], 'A2', 'E2'),
        # B2 (bars 12-15): Dm7 - G7 - C - G7 (happy turnaround!)
        (['D4', 'F4', 'A4', 'C5'], 'D2', 'A2'),
        (['B3', 'D4', 'F4', 'G4'], 'G2', 'D2'),
        (['C4', 'E4', 'G4', 'C5'], 'C2', 'G2'),
        (['D4', 'F4', 'G4', 'B4'], 'G2', 'B2'),
    ]

    # 1. Strummed ukulele/pizzicato chords (bouncy island/cartoon rhythm)
    for bar, (notes, root, fifth) in enumerate(chords):
        b0 = bar * 4.0
        freqs = [note_hz(n) for n in notes]
        # Pattern: beat 0 (accent), beat 1.5 (bounce), beat 2.5, beat 3.5
        for off, dur, vel in [(0.0, 0.45, 0.85), (1.5, 0.35, 0.65), (2.0, 0.40, 0.72), (3.0, 0.35, 0.68), (3.5, 0.25, 0.55)]:
            sig = synth_plucked_chord(freqs, dur * beat_s, strum_s=0.010)
            add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + off), pan=-0.38, gain=0.28 * vel)

        # Warm bouncy bass (root-fifth-octave cartoon walk)
        r_hz = note_hz(root)
        f_hz = note_hz(fifth)
        bass_hits = [
            (0.0, r_hz, 0.65, 1.0),
            (1.5, r_hz * 2.0, 0.35, 0.72),
            (2.0, f_hz, 0.65, 0.88),
            (3.5, r_hz, 0.35, 0.75),
        ]
        for off, hz, dur, vel in bass_hits:
            sig = synth_warm_bass(hz, dur * beat_s, punch=0.45)
            add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + off), pan=0.0, gain=0.44 * vel)

        # Warm pad bed holding each bar's harmony (fuller in B section)
        pad = synth_warm_pad(freqs, 3.8 * beat_s)
        add_stereo_wrapped(buf_l, buf_r, pad, at(b0), pan=0.22, gain=0.16 if bar < 8 else 0.22)

        # Sparkly background arpeggio in B section (bars 8-15)
        if bar >= 8:
            arp_notes = notes + [notes[0][:-1] + str(int(notes[0][-1]) + 1)]
            for step in range(8):
                an = arp_notes[step % len(arp_notes)]
                sig = synth_arp_bell(note_hz(an), 0.22 * beat_s)
                pan_val = 0.42 if (step % 2 == 0) else -0.42
                add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + step * 0.5), pan=pan_val, gain=0.10)

    # 2. Catchy Heroic Melody (Marimba + Playful Lead layered!)
    # Format: (beat_pos, note_name, dur_beats, vel)
    melody = [
        # Bar 0 (C)
        (0.0, 'E5', 0.5, 0.95), (0.5, 'G5', 0.5, 0.90), (1.0, 'C6', 1.0, 1.00),
        (2.0, 'A5', 0.5, 0.88), (2.5, 'G5', 0.5, 0.85), (3.0, 'E5', 0.75, 0.90),
        # Bar 1 (G)
        (4.0, 'D5', 0.5, 0.90), (4.5, 'G5', 0.5, 0.92), (5.0, 'B5', 1.0, 0.98),
        (6.0, 'A5', 0.5, 0.88), (6.5, 'G5', 1.25, 0.92),
        # Bar 2 (Am)
        (8.0, 'E5', 0.5, 0.92), (8.5, 'A5', 0.5, 0.94), (9.0, 'C6', 0.75, 1.00),
        (9.75, 'B5', 0.25, 0.85), (10.0, 'A5', 0.5, 0.90), (10.5, 'G5', 0.5, 0.85), (11.0, 'E5', 0.75, 0.88),
        # Bar 3 (F)
        (12.0, 'F5', 0.5, 0.92), (12.5, 'A5', 0.5, 0.94), (13.0, 'G5', 1.0, 0.95),
        (14.0, 'E5', 0.5, 0.85), (14.5, 'D5', 0.5, 0.82), (15.0, 'C5', 0.75, 0.88),

        # Bar 4 (C)
        (16.0, 'E5', 0.5, 0.95), (16.5, 'G5', 0.5, 0.92), (17.0, 'C6', 0.75, 1.00),
        (17.75, 'D6', 0.25, 0.95), (18.0, 'C6', 0.5, 0.92), (18.5, 'A5', 0.5, 0.88), (19.0, 'G5', 0.75, 0.90),
        # Bar 5 (Em)
        (20.0, 'B5', 0.5, 0.95), (20.5, 'A5', 0.5, 0.90), (21.0, 'G5', 1.0, 0.95),
        (22.0, 'E5', 0.5, 0.88), (22.5, 'G5', 1.25, 0.92),
        # Bar 6 (Dm7)
        (24.0, 'F5', 0.5, 0.92), (24.5, 'A5', 0.5, 0.95), (25.0, 'C6', 0.5, 0.98),
        (25.5, 'B5', 0.5, 0.92), (26.0, 'A5', 0.75, 0.92), (26.75, 'F5', 0.25, 0.85), (27.0, 'D5', 0.75, 0.88),
        # Bar 7 (G7)
        (28.0, 'G5', 0.5, 0.94), (28.5, 'A5', 0.5, 0.96), (29.0, 'B5', 1.0, 1.00),
        (30.0, 'G5', 0.5, 0.88), (30.5, 'D5', 0.5, 0.82), (31.0, 'G5', 0.75, 0.90),

        # Bar 8 (F — B section lifts up!)
        (32.0, 'A5', 0.75, 0.98), (32.75, 'C6', 0.25, 0.92), (33.0, 'A5', 0.5, 0.92),
        (33.5, 'F5', 0.5, 0.88), (34.0, 'A5', 0.75, 0.94), (34.75, 'G5', 0.25, 0.88), (35.0, 'F5', 0.75, 0.88),
        # Bar 9 (G)
        (36.0, 'B5', 0.75, 0.98), (36.75, 'D6', 0.25, 0.95), (37.0, 'B5', 0.5, 0.94),
        (37.5, 'G5', 0.5, 0.90), (38.0, 'B5', 0.75, 0.95), (38.75, 'A5', 0.25, 0.90), (39.0, 'G5', 0.75, 0.90),
        # Bar 10 (Em)
        (40.0, 'E6', 0.5, 1.00), (40.5, 'D6', 0.5, 0.95), (41.0, 'B5', 1.0, 0.96),
        (42.0, 'G5', 0.5, 0.88), (42.5, 'B5', 0.5, 0.92), (43.0, 'D6', 0.75, 0.95),
        # Bar 11 (Am)
        (44.0, 'C6', 0.75, 1.00), (44.75, 'B5', 0.25, 0.92), (45.0, 'A5', 1.0, 0.95),
        (46.0, 'E5', 0.5, 0.86), (46.5, 'G5', 0.5, 0.90), (47.0, 'A5', 0.75, 0.92),

        # Bar 12 (Dm7)
        (48.0, 'F5', 0.5, 0.94), (48.5, 'A5', 0.5, 0.96), (49.0, 'D6', 1.0, 1.00),
        (50.0, 'C6', 0.5, 0.94), (50.5, 'A5', 0.5, 0.90), (51.0, 'F5', 0.75, 0.90),
        # Bar 13 (G7)
        (52.0, 'G5', 0.5, 0.94), (52.5, 'B5', 0.5, 0.96), (53.0, 'D6', 0.75, 1.00),
        (53.75, 'C6', 0.25, 0.92), (54.0, 'B5', 0.5, 0.94), (54.5, 'A5', 0.5, 0.90), (55.0, 'G5', 0.75, 0.92),
        # Bar 14 (C — big joyful resolution!)
        (56.0, 'C6', 1.25, 1.00), (57.25, 'G5', 0.25, 0.88), (57.5, 'E5', 0.5, 0.88),
        (58.0, 'G5', 0.5, 0.92), (58.5, 'C6', 1.25, 0.98),
        # Bar 15 (G7 — playful pickup back to bar 0!)
        (60.0, 'B5', 0.5, 0.92), (60.5, 'A5', 0.5, 0.90), (61.0, 'G5', 0.75, 0.92),
        (61.75, 'F5', 0.25, 0.86), (62.0, 'D5', 0.5, 0.85), (62.5, 'E5', 0.5, 0.88), (63.0, 'G5', 0.75, 0.94),
    ]

    for pos, note, dur, vel in melody:
        hz = note_hz(note)
        # Main bouncy flute-ocarina lead (softened slightly for warmth)
        lead = synth_playful_lead(hz, dur * beat_s * 0.90, bright=0.42)
        add_stereo_wrapped(buf_l, buf_r, lead, at(pos), pan=0.14, gain=0.24 * vel)
        # Marimba doubling for playful sketchbook-toy charm
        mar = synth_marimba(hz, dur * beat_s * 0.85)
        add_stereo_wrapped(buf_l, buf_r, mar, at(pos), pan=-0.16, gain=0.28 * vel)

    # 3. Lighthearted, bouncy percussion
    kick = drum_kick(punchy=False)
    snare = drum_snare(rng, tight=False)
    wb_hi = drum_woodblock(high=True)
    wb_lo = drum_woodblock(high=False)

    for bar in range(bars):
        b0 = bar * 4.0
        # Kick on 0 and 2.5 (bouncy syncopation)
        for off, g in [(0.0, 0.58), (2.5, 0.48)]:
            add_stereo_wrapped(buf_l, buf_r, kick, at(b0 + off), pan=0.0, gain=g)
        # Snare on 1 and 3
        for off, g in [(1.0, 0.42), (3.0, 0.44)]:
            add_stereo_wrapped(buf_l, buf_r, snare, at(b0 + off), pan=0.08, gain=g)
        # Crisp 8th-note hi-hat shuffle
        for step in range(8):
            open_h = (step == 7 and bar % 2 == 1)
            hh = drum_hihat(rng, open_hat=open_h)
            vel = 0.28 if step % 2 == 0 else 0.17
            add_stereo_wrapped(buf_l, buf_r, hh, at(b0 + step * 0.5), pan=0.30, gain=vel)
        # Playful woodblock accent every 2 bars
        if bar % 2 == 0:
            add_stereo_wrapped(buf_l, buf_r, wb_hi, at(b0 + 1.5), pan=-0.45, gain=0.22)
            add_stereo_wrapped(buf_l, buf_r, wb_lo, at(b0 + 3.5), pan=-0.35, gain=0.20)
        # Little snare/tom fill on bars 7 and 15
        if bar in (7, 15):
            add_stereo_wrapped(buf_l, buf_r, drum_tom(210.0), at(b0 + 3.25), pan=-0.2, gain=0.36)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(160.0), at(b0 + 3.50), pan=0.0, gain=0.38)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(125.0), at(b0 + 3.75), pan=0.2, gain=0.40)

    # Warm stereo reverb (circularly wrapped!)
    buf_l, buf_r = simple_stereo_reverb(buf_l, buf_r, wet=0.20, decay=0.36)
    master_and_save(buf_l, buf_r, out_path, target_rms_db=-13.5)


# =====================================================================
# TRACK 2: IN-GAME FIGHT — "Pencil Case Rumble!"
# 138 BPM, D Dorian / F Major heroic arcade beat-'em-up, 24 bars (~41.74 s)
# Driving, punchy, fun, super heroic couch co-op brawler groove!
# =====================================================================

def generate_fight_music(out_path: str):
    rng = np.random.default_rng(137)
    bpm = 138.0
    beat_s = 60.0 / bpm
    bars = 24
    total_beats = bars * 4
    loop_len = int(round(total_beats * beat_s * SR))

    buf_l = np.zeros(loop_len, dtype=np.float64)
    buf_r = np.zeros(loop_len, dtype=np.float64)

    def at(beat: float) -> int:
        return int(round(beat * beat_s * SR))

    # 24-bar arcade beat-'em-up structure:
    # A (bars 0-7):   Driving D Dorian brawler riff (Dm - Dm - C - Bb / Dm - F - G - A)
    # B (bars 8-15):  Heroic F Major chorus lift! (F - C - Dm - Bb / F - C - Gm - A7)
    # C (bars 16-23): High-energy breakdown & climax back to Dm! (Bb - C - Dm - Dm / Bb - C - G - A7)
    chords = [
        # A section (0-7)
        (['D4', 'F4', 'A4'], 'D2', 'A2'),
        (['D4', 'F4', 'A4', 'C5'], 'D2', 'C3'),
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['Bb3', 'D4', 'F4'], 'Bb1', 'F2'),
        (['D4', 'F4', 'A4'], 'D2', 'A2'),
        (['C4', 'F4', 'A4'], 'F2', 'C3'),
        (['D4', 'G4', 'B4'], 'G2', 'D3'),
        (['E4', 'A4', 'C#5'], 'A2', 'E2'),
        # B section (8-15): Heroic chorus!
        (['C4', 'F4', 'A4'], 'F2', 'C3'),
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['D4', 'F4', 'A4'], 'D2', 'A2'),
        (['Bb3', 'D4', 'F4'], 'Bb1', 'F2'),
        (['C4', 'F4', 'A4'], 'F2', 'C3'),
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['D4', 'G4', 'Bb4'], 'G2', 'D3'),
        (['C#4', 'E4', 'G4', 'A4'], 'A2', 'E2'),
        # C section (16-23): Energetic showdown!
        (['Bb3', 'D4', 'F4'], 'Bb1', 'F2'),
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['D4', 'F4', 'A4'], 'D2', 'A2'),
        (['D4', 'F4', 'A4', 'C5'], 'D2', 'C3'),
        (['Bb3', 'D4', 'F4'], 'Bb1', 'F2'),
        (['C4', 'E4', 'G4'], 'C2', 'G2'),
        (['D4', 'G4', 'B4'], 'G2', 'D3'),
        (['C#4', 'E4', 'G4', 'A4'], 'A2', 'E2'),
    ]

    # 1. Driving Octave-Jumping Synth Bass + Staccato Power Chords
    for bar, (notes, root, fifth) in enumerate(chords):
        b0 = bar * 4.0
        r_hz = note_hz(root)
        f_hz = note_hz(fifth)
        # Driving arcade 8th-note funk-rock bass
        bass_pattern = [
            (0.0, r_hz, 0.42, 1.00),
            (0.5, r_hz * 2.0, 0.35, 0.78),
            (1.0, r_hz, 0.38, 0.85),
            (1.5, r_hz * 2.0, 0.35, 0.80),
            (2.0, f_hz, 0.42, 0.92),
            (2.5, r_hz * 2.0, 0.35, 0.76),
            (3.0, r_hz, 0.40, 0.88),
            (3.5, f_hz, 0.38, 0.82),
        ]
        for off, hz, dur, vel in bass_pattern:
            sig = synth_warm_bass(hz, dur * beat_s, punch=0.90)
            add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + off), pan=0.0, gain=0.54 * vel)

        # Warm rock-organ pad holding the harmony underneath
        freqs = [note_hz(n) for n in notes]
        pad = synth_warm_pad(freqs, 3.8 * beat_s)
        add_stereo_wrapped(buf_l, buf_r, pad, at(b0), pan=0.28, gain=0.18 if bar < 8 else 0.23)

        # Rhythmic power chord stabs
        if bar < 8:
            stabs = [(0.0, 0.35, 0.85), (0.75, 0.25, 0.70), (1.5, 0.35, 0.80), (2.5, 0.30, 0.75), (3.0, 0.35, 0.82)]
        elif bar < 16:
            stabs = [(0.0, 0.55, 0.90), (1.0, 0.35, 0.72), (1.5, 0.40, 0.82), (2.5, 0.40, 0.80), (3.5, 0.30, 0.75)]
        else:
            stabs = [(0.0, 0.30, 0.92), (0.5, 0.30, 0.75), (1.5, 0.35, 0.85), (2.0, 0.35, 0.88), (3.0, 0.30, 0.82), (3.5, 0.25, 0.78)]
        for off, dur, vel in stabs:
            sig = synth_power_stab(freqs, dur * beat_s)
            add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + off), pan=-0.42, gain=0.28 * vel)

        # Fast 16th/8th sparkle arp in B & C sections for arcade energy
        if bar >= 8:
            arp_notes = notes + [notes[0][:-1] + str(int(notes[0][-1]) + 1)]
            for step in range(8):
                an = arp_notes[(step * 2 + (step // 4)) % len(arp_notes)]
                sig = synth_arp_bell(note_hz(an), 0.18 * beat_s)
                add_stereo_wrapped(buf_l, buf_r, sig, at(b0 + step * 0.5), pan=0.46 if step % 2 == 0 else -0.35, gain=0.10)

    # 2. Heroic Arcade Lead Melody
    melody = [
        # --- A Section (bars 0-7): Punchy D Dorian brawler hook ---
        # Bar 0 (Dm)
        (0.0, 'D5', 0.5, 1.00), (0.5, 'F5', 0.5, 0.92), (1.0, 'A5', 0.75, 1.00),
        (1.75, 'G5', 0.25, 0.88), (2.0, 'F5', 0.5, 0.94), (2.5, 'D5', 0.5, 0.90), (3.0, 'C5', 0.5, 0.88), (3.5, 'D5', 0.5, 0.92),
        # Bar 1 (Dm7)
        (4.0, 'F5', 0.5, 0.95), (4.5, 'G5', 0.5, 0.94), (5.0, 'A5', 1.0, 1.00),
        (6.0, 'C6', 0.5, 0.98), (6.5, 'A5', 0.5, 0.92), (7.0, 'G5', 0.75, 0.90),
        # Bar 2 (C)
        (8.0, 'G5', 0.5, 0.95), (8.5, 'E5', 0.5, 0.90), (9.0, 'G5', 0.75, 0.96),
        (9.75, 'A5', 0.25, 0.92), (10.0, 'G5', 0.5, 0.92), (10.5, 'E5', 0.5, 0.88), (11.0, 'C5', 0.75, 0.90),
        # Bar 3 (Bb)
        (12.0, 'D5', 0.5, 0.92), (12.5, 'F5', 0.5, 0.94), (13.0, 'Bb5', 1.0, 1.00),
        (14.0, 'A5', 0.5, 0.92), (14.5, 'G5', 0.5, 0.90), (15.0, 'F5', 0.75, 0.92),

        # Bar 4 (Dm)
        (16.0, 'D5', 0.5, 1.00), (16.5, 'F5', 0.5, 0.92), (17.0, 'A5', 0.75, 1.00),
        (17.75, 'C6', 0.25, 0.96), (18.0, 'D6', 0.75, 1.00), (18.75, 'C6', 0.25, 0.92), (19.0, 'A5', 0.75, 0.94),
        # Bar 5 (F)
        (20.0, 'C6', 0.5, 0.98), (20.5, 'A5', 0.5, 0.94), (21.0, 'F5', 0.75, 0.94),
        (21.75, 'G5', 0.25, 0.88), (22.0, 'A5', 1.5, 0.98),
        # Bar 6 (G)
        (24.0, 'B5', 0.5, 0.96), (24.5, 'A5', 0.5, 0.94), (25.0, 'G5', 0.75, 0.96),
        (25.75, 'F5', 0.25, 0.90), (26.0, 'G5', 0.5, 0.94), (26.5, 'A5', 0.5, 0.94), (27.0, 'B5', 0.75, 0.96),
        # Bar 7 (A — turnaround lift into chorus!)
        (28.0, 'A5', 0.75, 0.98), (28.75, 'G5', 0.25, 0.90), (29.0, 'E5', 0.5, 0.90),
        (29.5, 'A5', 0.5, 0.94), (30.0, 'C#6', 0.75, 1.00), (30.75, 'B5', 0.25, 0.94), (31.0, 'A5', 0.75, 0.96),

        # --- B Section (bars 8-15): Triumphant F Major Hero Chorus! ---
        # Bar 8 (F)
        (32.0, 'C6', 0.75, 1.00), (32.75, 'A5', 0.25, 0.92), (33.0, 'F5', 0.5, 0.92),
        (33.5, 'A5', 0.5, 0.95), (34.0, 'C6', 0.75, 1.00), (34.75, 'D6', 0.25, 0.96), (35.0, 'C6', 0.75, 0.96),
        # Bar 9 (C)
        (36.0, 'G5', 0.5, 0.94), (36.5, 'A5', 0.5, 0.94), (37.0, 'C6', 1.0, 1.00),
        (38.0, 'B5', 0.5, 0.92), (38.5, 'G5', 1.25, 0.94),
        # Bar 10 (Dm)
        (40.0, 'A5', 0.75, 0.98), (40.75, 'F5', 0.25, 0.90), (41.0, 'D5', 0.5, 0.90),
        (41.5, 'F5', 0.5, 0.92), (42.0, 'A5', 0.75, 0.98), (42.75, 'C6', 0.25, 0.95), (43.0, 'A5', 0.75, 0.95),
        # Bar 11 (Bb)
        (44.0, 'Bb5', 0.5, 0.98), (44.5, 'A5', 0.5, 0.94), (45.0, 'F5', 1.0, 0.96),
        (46.0, 'D5', 0.5, 0.88), (46.5, 'F5', 0.5, 0.92), (47.0, 'A5', 0.75, 0.94),

        # Bar 12 (F)
        (48.0, 'C6', 0.5, 1.00), (48.5, 'D6', 0.5, 0.98), (49.0, 'F6', 1.0, 1.00),
        (50.0, 'E6', 0.5, 0.96), (50.5, 'D6', 0.5, 0.94), (51.0, 'C6', 0.75, 0.96),
        # Bar 13 (C)
        (52.0, 'E6', 0.75, 1.00), (52.75, 'D6', 0.25, 0.94), (53.0, 'C6', 1.0, 0.98),
        (54.0, 'G5', 0.5, 0.92), (54.5, 'C6', 1.25, 0.96),
        # Bar 14 (Gm)
        (56.0, 'Bb5', 0.5, 0.96), (56.5, 'C6', 0.5, 0.98), (57.0, 'D6', 1.0, 1.00),
        (58.0, 'C6', 0.5, 0.94), (58.5, 'Bb5', 0.5, 0.92), (59.0, 'G5', 0.75, 0.92),
        # Bar 15 (A7)
        (60.0, 'A5', 0.5, 0.98), (60.5, 'C#6', 0.5, 0.98), (61.0, 'E6', 1.0, 1.00),
        (62.0, 'D6', 0.5, 0.94), (62.5, 'C#6', 0.5, 0.94), (63.0, 'A5', 0.75, 0.96),

        # --- C Section (bars 16-23): High-energy showdown & loop turnaround ---
        # Bar 16 (Bb)
        (64.0, 'F5', 0.5, 0.96), (64.5, 'Bb5', 0.5, 0.98), (65.0, 'D6', 0.75, 1.00),
        (65.75, 'C6', 0.25, 0.92), (66.0, 'Bb5', 0.5, 0.94), (66.5, 'A5', 0.5, 0.92), (67.0, 'F5', 0.75, 0.92),
        # Bar 17 (C)
        (68.0, 'G5', 0.5, 0.96), (68.5, 'C6', 0.5, 0.98), (69.0, 'E6', 0.75, 1.00),
        (69.75, 'D6', 0.25, 0.94), (70.0, 'C6', 0.5, 0.96), (70.5, 'B5', 0.5, 0.92), (71.0, 'G5', 0.75, 0.92),
        # Bar 18 (Dm)
        (72.0, 'A5', 0.5, 0.98), (72.5, 'D6', 0.5, 1.00), (73.0, 'F6', 1.0, 1.00),
        (74.0, 'E6', 0.5, 0.96), (74.5, 'D6', 0.5, 0.94), (75.0, 'A5', 0.75, 0.94),
        # Bar 19 (Dm7)
        (76.0, 'C6', 0.5, 0.96), (76.5, 'A5', 0.5, 0.94), (77.0, 'F5', 0.5, 0.92),
        (77.5, 'G5', 0.5, 0.94), (78.0, 'A5', 1.5, 0.98),

        # Bar 20 (Bb) — heroic climb (voiced in warm register)
        (80.0, 'Bb4', 0.5, 0.98), (80.5, 'D5', 0.5, 1.00), (81.0, 'F5', 0.75, 1.00),
        (81.75, 'D5', 0.25, 0.94), (82.0, 'Bb4', 0.5, 0.94), (82.5, 'C5', 0.5, 0.94), (83.0, 'D5', 0.75, 0.96),
        # Bar 21 (C)
        (84.0, 'C5', 0.5, 0.98), (84.5, 'E5', 0.5, 1.00), (85.0, 'G5', 0.75, 1.00),
        (85.75, 'E5', 0.25, 0.94), (86.0, 'C5', 0.5, 0.94), (86.5, 'D5', 0.5, 0.96), (87.0, 'E5', 0.75, 0.98),
        # Bar 22 (G)
        (88.0, 'D5', 0.5, 0.98), (88.5, 'G5', 0.5, 0.96), (89.0, 'B5', 0.5, 0.96),
        (89.5, 'A5', 0.5, 0.94), (90.0, 'G5', 0.75, 0.96), (90.75, 'A5', 0.25, 0.94), (91.0, 'B5', 0.75, 0.98),
        # Bar 23 (A7 — fiery turnaround back to Bar 0!)
        (92.0, 'A5', 0.5, 1.00), (92.5, 'G5', 0.5, 0.96), (93.0, 'E5', 0.5, 0.94),
        (93.5, 'A5', 0.5, 0.96), (94.0, 'G5', 0.5, 0.94), (94.5, 'F5', 0.5, 0.94), (95.0, 'E5', 0.5, 0.94), (95.5, 'C#5', 0.45, 0.96),
    ]

    for pos, note, dur, vel in melody:
        hz = note_hz(note)
        # Main heroic synth-brass lead (balanced so drums & bass groove punch through!)
        lead = synth_hero_brass_lead(hz, dur * beat_s * 0.88)
        add_stereo_wrapped(buf_l, buf_r, lead, at(pos), pan=0.16, gain=0.25 * vel)
        # Warm lower-octave reinforcement for punchy arcade weight
        sub = synth_playful_lead(hz * 0.5, dur * beat_s * 0.82, bright=0.45)
        add_stereo_wrapped(buf_l, buf_r, sub, at(pos), pan=-0.18, gain=0.14 * vel)

    # 3. Energetic Arcade Beat-'Em-Up Drums
    kick = drum_kick(punchy=True)
    snare = drum_snare(rng, tight=True)
    crash = drum_crash(rng)

    for bar in range(bars):
        b0 = bar * 4.0
        # Crash cymbal on section downbeats
        if bar in (0, 8, 16):
            add_stereo_wrapped(buf_l, buf_r, crash, at(b0), pan=0.22, gain=0.48)

        # Driving kick pattern
        kicks = [(0.0, 0.78), (1.5, 0.62), (2.0, 0.72), (2.75, 0.55)] if bar % 2 == 0 else [(0.0, 0.78), (1.5, 0.65), (2.5, 0.72)]
        for off, g in kicks:
            add_stereo_wrapped(buf_l, buf_r, kick, at(b0 + off), pan=0.0, gain=g)

        # Crisp snare on 1 and 3
        for off, g in [(1.0, 0.64), (3.0, 0.66)]:
            add_stereo_wrapped(buf_l, buf_r, snare, at(b0 + off), pan=0.06, gain=g)

        # Driving 8th-note hi-hats (+ extra 16th energy in C section)
        steps = 8
        for step in range(steps):
            open_h = (step == 7 and bar % 2 == 1)
            hh = drum_hihat(rng, open_hat=open_h)
            vel = 0.30 if step % 2 == 0 else 0.20
            add_stereo_wrapped(buf_l, buf_r, hh, at(b0 + step * 0.5), pan=0.32, gain=vel)
        if bar >= 16:
            # Extra 16th-note shaker/hat offbeats for excitement
            for step in range(8):
                hh = drum_hihat(rng, open_hat=False)
                add_stereo_wrapped(buf_l, buf_r, hh, at(b0 + step * 0.5 + 0.25), pan=-0.34, gain=0.11)

        # Energetic drum fills at section boundaries (bars 7, 15, 23)
        if bar in (7, 15, 23):
            add_stereo_wrapped(buf_l, buf_r, snare, at(b0 + 2.5), pan=0.06, gain=0.52)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(240.0), at(b0 + 3.0), pan=-0.25, gain=0.45)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(195.0), at(b0 + 3.25), pan=-0.08, gain=0.48)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(155.0), at(b0 + 3.5), pan=0.12, gain=0.50)
            add_stereo_wrapped(buf_l, buf_r, drum_tom(120.0), at(b0 + 3.75), pan=0.28, gain=0.54)

    # Tight stereo room reverb (circularly wrapped!)
    buf_l, buf_r = simple_stereo_reverb(buf_l, buf_r, wet=0.15, decay=0.32)
    master_and_save(buf_l, buf_r, out_path, target_rms_db=-12.0)


if __name__ == '__main__':
    repo_root = Path(__file__).resolve().parents[2]
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else repo_root / 'Assets' / '_Project' / 'Audio'
    generate_title_music(str(out_dir / 'TitleMusic.wav'))
    generate_fight_music(str(out_dir / 'FightMusic.wav'))
