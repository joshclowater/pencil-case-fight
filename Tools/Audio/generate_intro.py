#!/usr/bin/env python3
"""
IntroMusic.wav - "The Unfinished Wizard", the music of the opening scene, played by the band of generate_music.py.

Unlike the other tunes it is written to the second: every moment in IntroView.cs (the bell, the lightning, the snatched pencil, the nods)
has its place here, under the same name. Change one and change the other. It runs straight into the fight theme.

Usage:
    python3 Tools/Audio/generate_intro.py [output_dir]
"""
import math
import sys
from pathlib import Path

import numpy as np

from generate_boss_victory import BOSS, CHORDS, Track, melody
from generate_music import (
    SR, drum_crash, drum_hihat, drum_kick, drum_snare, drum_tom, drum_woodblock, master_and_save, note_hz, one_pole_lp, simple_stereo_reverb,
    synth_arp_bell, synth_hero_brass_lead, synth_marimba, synth_plucked_chord, synth_power_stab, synth_warm_bass, synth_warm_pad,
)

LONG, LONGER = 50.0, 2.12  # Longer: two more bars while he is drawn. Every time after them is written as if they were not there, as in IntroView.cs.
DRAWS, DRAWN, BELL, BOLT, SNAP, SCRIBBLES, REBORN, FLEE, NODS = 2.1, 10.6, 12.6, 19.6, 31.3, 33.6, 35.3, 40.5, 44.2
OUT_OF_THE_PAGE = [(21.5, 'C5'), (22.1, 'E5'), (22.7, 'G5'), (23.2, 'A5'), (23.8, 'C6')]


def box(freq, dur, sour=0.0):
    """A music box: a bright bell with a soft body. Sour bends it out of tune with a slow shake."""
    n = int((dur + 0.9) * SR); t = np.arange(n) / SR; bend = 1 + sour * 0.02 * np.sin(2 * math.pi * 5.5 * t) - sour * 0.012
    p = 2 * math.pi * freq * np.cumsum(bend) / SR
    x = np.sin(p + 0.9 * np.exp(-9 * t) * np.sin(3 * p)) * np.exp(-3.4 * t) + 0.28 * np.sin(4.02 * p) * np.exp(-11 * t) + 0.10 * np.sin(6.7 * p) * np.exp(-24 * t)
    return x * np.minimum(t / 0.002, 1) * np.minimum((n - np.arange(n)) / (0.1 * SR), 1)


def swell(freqs, dur, top=0.9, shake=0.0):
    """Strings that grow out of nothing. Shake makes them tremble."""
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for i, f in enumerate(freqs):
        p = 2 * math.pi * f * t + 0.6 * np.sin(2 * math.pi * 4.7 * t + i); x += sum(np.sin(k * p + i) / k for k in range(1, 7))
    k = t / dur; env = np.minimum(k / top, 1) ** 1.8 * np.minimum((1 - k) / max(1e-3, 1 - top), 1)
    if shake: env = env * (1 - shake * 0.5 * (1 + np.sin(2 * math.pi * 12 * t)))
    return one_pole_lp(x * env, 1900.0) / len(freqs) ** 0.7


def rise(dur, low, high):
    """A slide upwards, for things that are pulled."""
    n = int(dur * SR); t = np.arange(n) / SR; f = low * (high / low) ** ((t / dur) ** 1.6); p = 2 * math.pi * np.cumsum(f) / SR
    return (np.sin(p) + 0.3 * np.sin(2 * p) + 0.15 * np.sin(3 * p)) * (t / dur) ** 1.2 * (0.75 + 0.25 * np.sin(2 * math.pi * 15 * t)) * np.minimum((dur - t) / 0.02, 1)


def generate(path):
    rng = np.random.default_rng(50); s = Track(60.0, LONG + LONGER, tail_s=2.0)  # One beat is one second.
    put = s.add; s.add = lambda x, at, *rest: put(x, at if at < 7.1 else at + LONGER, *rest)
    hz = note_hz; kick, snare, crash = drum_kick(punchy=True), drum_snare(rng, tight=True), drum_crash(rng)

    def line(start, beat, text, play, gain, pan=0.0, tail=0.9):
        at = start
        for word in text.split():
            note, beats = word.split(':'); d = float(beats) * beat
            if note != '-': s.add(play(hz(note), d * tail), at, pan, gain)
            at += d
        return at

    # A child is drawing. A little tune on a music box, with plucked chords under it, that never quite comes home.
    b = 0.53
    line(0.75, b, 'G5:.5 E5:.5 C5:1 E5:.5 G5:.5 C6:1 B5:.5 A5:.5 F5:1 A5:.5 G5:.5 E5:1 G5:.5 E5:.5 C5:1 E5:.5 G5:.5 A5:1', box, 0.42, 0.12)
    for i, name in enumerate(('C', 'C', 'F', 'C', 'C', 'F')):
        notes, root, fifth = CHORDS[name]; f = [hz(n) for n in notes]; at = 0.75 + i * 2 * b
        s.add(synth_warm_bass(hz(root), 0.5, punch=0.3), at, 0.0, 0.22); s.add(synth_plucked_chord(f, 0.4), at + b, -0.35, 0.22); s.add(synth_plucked_chord(f, 0.25), at + b * 1.5, 0.3, 0.13)
    at = 7.11
    for n, d in ((('E5', .5), ('G5', .5), ('A5', .5), ('G5', .5), ('F5', 1), ('D5', 1))): put(box(hz(n), d * b * 0.9), at, 0.12, 0.42); at += d * b
    for i, name in enumerate(('F', 'G')):
        notes, root, fifth = CHORDS[name]; f = [hz(n) for n in notes]; at = 7.11 + i * 2 * b
        put(synth_warm_bass(hz(root), 0.5, punch=0.3), at, 0.0, 0.22); put(synth_plucked_chord(f, 0.4), at + b, -0.35, 0.22); put(synth_plucked_chord(f, 0.25), at + b * 1.5, 0.3, 0.13)
    line(7.12, b, 'G5:.5 A5:.5 B5:.5 D6:.5 C6:1', box, 0.40, 0.12); s.add(synth_warm_pad([hz('G3'), hz('B3'), hz('D4')], 2.0), 7.1, 0.2, 0.14)
    s.add(synth_plucked_chord([hz('G3'), hz('B3'), hz('F4')], 0.6), 8.2, -0.3, 0.2)
    for at, n in ((10.27, 'Eb3'), (10.55, 'D3')):  # The eyebrows.
        s.add(synth_marimba(hz(n), 0.35), at, -0.1, 0.85); s.add(synth_warm_bass(hz(n) / 2, 0.3, punch=0.9), at, 0.0, 0.5)
    line(8.95, 0.34, 'E5:1 G5:1 D5:1 F5:1', box, 0.20, 0.1)  # Holding its breath.
    line(11.55, 0.30, 'C5:1 E5:1 G5:1 B5:.5', box, 0.26, 0.1)  # Reaching for a colour. The bell comes before the last note.

    # Nobody left. A low hum, and something that is on its way.
    s.add(swell([hz('D2'), hz('A2')], 2.6, 0.8), 17.4, 0.0, 0.30); s.add(swell([hz('Ab3'), hz('D4'), hz('F4')], 1.9, 0.97, 0.6), BOLT - 1.9, 0.25, 0.20); s.add(rise(1.3, 180, 900), BOLT - 1.3, -0.2, 0.07)
    s.add(crash, BOLT, 0.0, 0.75); s.add(kick, BOLT, 0.0, 1.0); s.add(synth_power_stab([hz(n) for n in ('D3', 'Ab3', 'D4')], 0.5), BOLT, 0.0, 0.45)
    for i, n in enumerate(('C5', 'E5', 'F#5', 'G5', 'B5', 'D6', 'E6', 'G6', 'B6')):  # The glow runs along every line.
        s.add(box(hz(n), 0.5), BOLT + 0.35 + i * 0.1, -0.5 + i * 0.12, 0.17)
    s.add(swell([hz('C4'), hz('G4'), hz('B4'), hz('E5')], 1.75, 0.75), BOLT + 0.2, 0.0, 0.13)  # Everybody holds their breath, glowing.

    # Out of the page, one note each, and a tune to land on.
    for i, (at, n) in enumerate(OUT_OF_THE_PAGE):
        s.add(synth_marimba(hz(n), 0.4), at, -0.4 + i * 0.2, 0.75); s.add(box(hz(n) * 2, 0.4), at + 0.02, 0.4 - i * 0.2, 0.20)
        s.add(synth_plucked_chord([hz(x) for x in CHORDS[('C', 'C', 'G', 'F', 'C')[i]][0]], 0.3), at + 0.3, -0.35, 0.24); s.add(synth_warm_bass(hz(CHORDS[('C', 'C', 'G', 'F', 'C')[i]][1]), 0.3, punch=0.6), at, 0.0, 0.36)
    line(24.4, 0.21, 'E6:1 D6:1 C6:1 G5:1 A5:1 C6:1 G5:2', synth_marimba, 0.42, -0.1)
    for i in range(8): s.add(drum_woodblock(high=i % 2 == 0), 24.4 + i * 0.21, 0.35, 0.16)

    # Then one that does not fit in. He tiptoes in C minor.
    s.add(synth_warm_bass(hz('F#2'), 0.7, punch=0.9), 26.2, 0.0, 0.75); s.add(synth_marimba(hz('C4'), 0.5), 26.2, 0.1, 0.45)
    end = line(27.5, 0.30, 'C4:1 -:.5 Eb4:.5 -:.5 F#4:.5 G4:1 -:1 Ab4:.5 G4:.5 F#4:1', synth_marimba, 0.62, 0.15, 0.6)
    for i in range(8): s.add(synth_warm_bass(hz('C2' if i % 2 == 0 else 'G2'), 0.12, punch=0.6), 27.5 + i * 0.30, 0.0, 0.40)
    s.add(synth_marimba(hz('C3'), 0.4), 29.95, 0.0, 0.9); s.add(synth_warm_bass(hz('C2'), 0.4, punch=1.0), 29.95, 0.0, 0.6)
    s.add(rise(SNAP - 30.25, 260, 1250), 30.25, 0.15, 0.13); s.add(swell([hz('C3'), hz('Eb3'), hz('F#3')], SNAP - 30.1, 0.98, 0.7), 30.1, -0.2, 0.28)
    s.add(synth_power_stab([hz(n) for n in ('C3', 'Eb3', 'B3')], 0.7), SNAP, -0.1, 0.6); s.add(crash, SNAP, 0.2, 0.35); s.add(kick, SNAP, 0.0, 0.9)

    # The cat does not know. The tune from the beginning, very small.
    line(31.95, 0.36, 'G5:.5 E5:.5 C5:1 E5:.5 G5:.5 C6:1', box, 0.36, -0.15); s.add(synth_warm_pad([hz('C4'), hz('E4'), hz('G4')], 1.4), 32.1, 0.0, 0.13)
    # The same notes gone sour, faster and faster.
    at, d = SCRIBBLES, 0.19
    for i in range(22):
        if at > REBORN - 0.05: break
        n = ('G5', 'E5', 'C5', 'Eb5', 'F#5', 'C6')[i % 6]; s.add(box(hz(n) * (1 - 0.004 * i), 0.2, 1.0), at, 0.5 * (-1) ** i, 0.27); s.add(synth_marimba(hz(n) / 4, 0.12), at, 0.0, 0.42)
        at += d; d = max(0.055, d * 0.915)
    s.add(swell([hz('C3'), hz('F#3'), hz('A3'), hz('Eb4')], REBORN - SCRIBBLES, 0.985, 0.6), SCRIBBLES, 0.0, 0.42)
    s.add(crash, REBORN, 0.0, 0.8); s.add(kick, REBORN, 0.0, 1.0); s.add(synth_power_stab([hz(n) for n in ('D2', 'D3', 'A3', 'F4')], 1.1), REBORN, 0.0, 0.62)
    s.add(swell([hz('D2'), hz('A2')], 1.7, 0.3, 0.3), 35.4, 0.0, 0.34)

    # His getaway is the tune of the boss everybody will meet at the end of the level. It runs off into the distance.
    q = 60 / 152.0
    for bar, beat, note, beats in melody(BOSS[:3] + BOSS[3:4]):
        t = 37.0 + beat * q; far = max(0.0, 1 - max(0.0, t - FLEE) / 2.6)
        if t > 42.9 or far <= 0: continue
        s.add(synth_hero_brass_lead(hz(note), beats * q * 0.88), t, 0.16 + 0.5 * (1 - far), 0.25 * far); s.add(synth_marimba(hz(note) / 2, beats * q * 0.8), t, -0.18 + 0.7 * (1 - far), 0.34 * far)
    for i in range(int((42.6 - 37.0) / q)):
        t = 37.0 + i * q; far = max(0.0, 1 - max(0.0, t - FLEE) / 2.4); root = hz(('D2', 'D2', 'Bb1', 'A2')[min(3, i // 4)]); side = 0.6 * (1 - far)
        for off, mul, v in ((0, 1, 1.0), (0.5, 2, 0.75), (0.75, 1, 0.7)): s.add(synth_warm_bass(root * mul, 0.3 * q, punch=0.9), t + off * q, side, 0.46 * v * far)
        s.add(kick if i % 2 == 0 else snare, t, side, (0.7 if i % 2 == 0 else 0.5) * far); s.add(drum_hihat(rng), t + q / 2, 0.3, 0.22 * far)

    # Quiet. Two notes for the cat. Then one drum for every nod.
    s.add(swell([hz('A2'), hz('E3')], 3.2, 0.5), 42.4, 0.0, 0.16); line(42.95, 0.42, 'E5:1 C5:2', box, 0.30, -0.1)
    for at, f, g in ((NODS + 0.21, 150, 0.7), (NODS + 0.6, 170, 0.7), (NODS + 0.83, 240, 0.42), (NODS + 1.0, 240, 0.42), (NODS + 1.17, 240, 0.46), (NODS + 1.6, 95, 1.0)): s.add(drum_tom(f), at, 0.0, g * 2.1); s.add(synth_marimba(f * 1.5, 0.2), at, 0.0, g * 0.9)
    s.add(kick, NODS + 1.6, 0.0, 1.6); s.add(synth_power_stab([hz(n) for n in ('D3', 'A3', 'D4')], 0.6), NODS + 1.6, 0.0, 0.46)

    # And off they go, in the key of the fight.
    q = 60 / 138.0; start = LONG - 8 * q
    for i, (name, up) in enumerate((('Dm', 'D5'), ('F', 'F5'), ('G', 'G5'), ('C', 'C6'))):
        t = start + i * 2 * q; notes, root, _ = CHORDS[name]; f = [hz(n) for n in notes]; g = 0.6 + 0.13 * i
        s.add(synth_power_stab(f, 0.5 * q), t, -0.35, 0.34 * g); s.add(synth_power_stab(f, 0.3 * q), t + 1.5 * q, -0.35, 0.26 * g); s.add(synth_warm_pad(f, 1.9 * q), t, 0.25, 0.22 * g)
        for k in range(4): s.add(synth_warm_bass(hz(root) * (2 if k % 2 else 1), 0.3 * q, punch=0.8), t + k * q / 2, 0.0, 0.46 * g)
        s.add(synth_hero_brass_lead(hz(up), 1.6 * q), t, 0.15, 0.30 * g); s.add(kick, t, 0.0, 0.8 * g); s.add(kick, t + q, 0.0, 0.6 * g)
    for k in range(32):
        t = start + 4 * q + k * q / 8; s.add(snare, t, 0.05, 0.08 + 0.42 * (k / 32) ** 1.6)
    s.add(rise(2 * q, 300, 1200), LONG - 2 * q, 0.0, 0.05)

    n = int((LONG + LONGER) * SR); left, right = simple_stereo_reverb(s.left, s.right, wet=0.24, decay=0.42)
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.05 * SR), np.arange(n)[::-1] / (0.03 * SR)))
    master_and_save(left[:n] * fade, right[:n] * fade, path, target_rms_db=-19.5)


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'Assets' / '_Project' / 'Audio'
    generate(str(out / 'IntroMusic.wav'))
