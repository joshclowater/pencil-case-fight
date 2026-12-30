#!/usr/bin/env python3
"""
A four-second theme for each hero's Ultimate, played by the same band as generate_music.py.

At 180 BPM the two-beat run-up lasts 0.667 s, exactly as long as the Ultimate takes to charge, so beat 2 lands on the
blast. Everything stays in F major / D minor, so it sits between two bars of the fight or boss tune.

Usage:
    python3 Tools/Audio/generate_ultimates.py [output_dir]
"""

import sys
from pathlib import Path

import numpy as np

from generate_boss_victory import CHORDS, Track
from generate_music import (
    SR, drum_crash, drum_hihat, drum_kick, drum_snare, drum_tom, drum_woodblock, master_and_save, note_hz,
    simple_stereo_reverb, synth_arp_bell, synth_marimba, synth_playful_lead, synth_plucked_chord, synth_power_stab,
    synth_warm_bass, synth_warm_pad,
)

BEATS, BLAST, LAST = 10, 2.0, 9.0

# Tunes are note:beats, with '-' for a rest, and 10 beats long. Chords are (beat, name).
HEROES = {
    # Sunny and proud: a brass hero march.
    'SunflowerDragon': dict(
        chords=[(2, 'Bb'), (4, 'F'), (6, 'Bb'), (8, 'C'), (9, 'F')],
        tune='F5:.25 G5:.25 A5:.5 Bb5:.5 C6:.5  D6:1.5 C6:.5 A5:1 C6:1  Bb5:.5 D6:.5 F6:1 E6:.5 G6:.5 F6:1'),
    # A sparkling gallop, all bells and hooves.
    'Unicorny': dict(
        chords=[(2, 'F'), (4, 'Dm'), (6, 'Bb'), (8, 'C'), (9, 'F')],
        tune='C5:.25 D5:.25 F5:.25 G5:.25 A5:.25 C6:.25 D6:.25 E6:.25  F6:.5 C6:.25 D6:.25 F6:.5 A5:.5 '
             'D6:.5 A5:.25 C6:.25 D6:.5 F5:.5  Bb5:.25 D6:.25 F6:.5 D6:.5 Bb5:.5 C6:.25 E6:.25 G6:.5 F6:1'),
    # A big daft oompah stomp, down where potatoes live.
    'Potato': dict(
        chords=[(2, 'F'), (4, 'F'), (6, 'Bb'), (8, 'C'), (9, 'F')],
        tune='C3:.5 -:.25 C3:.25 D3:.5 E3:.5  F3:.75 F3:.25 C3:.5 F3:.5 A3:.5 G3:.5 F3:1  '
             'D3:.5 Bb3:.5 A3:.5 G3:.5 C3:.5 E3:.5 F3:1'),
    # Hot brass and icy bells answering each other.
    'FireIceKiwi': dict(
        chords=[(2, 'Dm'), (4, 'Dm'), (6, 'Bb'), (8, 'A7'), (9, 'Dm')],
        tune='A4:.5 C5:.5 D5:.25 F5:.25 G#5:.5  A5:.5 G5:.25 F5:.25 D5:1 F5:.5 G5:.25 G#5:.25 A5:1  '
             'D6:.5 Bb5:.5 F5:.5 Bb5:.5 C#6:.5 E6:.5 D6:1',
        ice='-:3 A6:.25 F6:.25 D6:.25 A5:.25 -:1 D6:.25 F6:.25 A6:.25 D7:.25 -:3 D7:1'),
}


def notes_of(line):
    beat = 0.0
    for word in line.split():
        note, beats = word.split(':')
        if note != '-':
            yield beat, note, float(beats)
        beat += float(beats)
    assert beat == BEATS, f'{beat} beats instead of {BEATS}'


def generate(hero, out_path):
    song = HEROES[hero]
    rng = np.random.default_rng(len(hero))
    track = Track(180.0, BEATS, tail_s=0.8)
    s = track.beat_s
    kick, snare = drum_kick(punchy=True), drum_snare(rng, tight=True)

    # Run-up: a roll that swells into the blast.
    for step in range(8):
        track.add(drum_tom(130.0 + 18.0 * step), step * 0.25, -0.3 + step * 0.08, 0.22 + step * 0.04)
    for beat, gain in ((BLAST, 0.60), (LAST, 0.50)):
        track.add(drum_crash(rng), beat, 0.15, gain)

    ends = [beat for beat, _ in song['chords'][1:]] + [BEATS]
    for (start, name), end in zip(song['chords'], ends):
        notes, root, fifth = CHORDS[name]
        freqs = [note_hz(n) for n in notes]
        track.add(synth_power_stab(freqs, 0.6 * s), start, -0.40, 0.30)
        track.add(synth_warm_pad(freqs, (end - start) * 0.95 * s), start, 0.26, 0.22)
        for beat in range(int(start), int(end)):
            low = note_hz(root if (beat - start) % 2 == 0 else fifth)
            track.add(kick, beat, 0.0, 0.70)
            if hero != 'Potato':  # Its tune already is the bass.
                track.add(synth_warm_bass(low, 0.4 * s, punch=0.9), beat, 0.0, 0.50)
            if beat == LAST:
                continue
            if hero == 'Unicorny':
                for off in (0.5, 0.75):  # Hooves.
                    track.add(drum_woodblock(high=off == 0.5), beat + off, 0.35, 0.36)
                for step in range(4):
                    track.add(synth_arp_bell(freqs[step % len(freqs)] * 2, 0.2 * s), beat + step * 0.25, 0.46 if step % 2 == 0 else -0.35, 0.11)
            elif hero == 'Potato':
                track.add(synth_plucked_chord(freqs, 0.3 * s), beat + 0.5, -0.35, 0.40)
                track.add(drum_woodblock(high=False), beat + 0.5, 0.35, 0.34)
            else:
                track.add(synth_warm_bass(low * 2, 0.3 * s, punch=0.9), beat + 0.5, 0.0, 0.38)
                track.add(drum_hihat(rng), beat + 0.5, 0.32, 0.30)
            if beat % 2 == 1:
                track.add(snare, beat, 0.06, 0.62)

    for beat, note, beats in notes_of(song['tune']):
        hz, dur = note_hz(note), beats * s
        if hero == 'Unicorny':
            track.add(synth_marimba(hz, dur * 0.85), beat, -0.14, 0.46)
            track.add(synth_playful_lead(hz, dur * 0.85, bright=0.6), beat, 0.14, 0.26)
        else:
            track.lead(note, beat, beats)
        if hero == 'Potato':  # A tuba, more or less.
            track.add(synth_warm_bass(hz, dur * 0.8, punch=1.0), beat, 0.0, 0.62)
            track.lead(note, beat, beats)
    for beat, note, beats in notes_of(song['ice']) if 'ice' in song else ():
        track.add(synth_arp_bell(note_hz(note), beats * s), beat, 0.40, 0.30)

    left, right = simple_stereo_reverb(track.left, track.right, wet=0.18, decay=0.34)
    fade = np.minimum(1.0, np.arange(len(left))[::-1] / (0.4 * SR))
    master_and_save(left * fade, right * fade, out_path, target_rms_db=-12.0)


if __name__ == '__main__':
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'Assets' / '_Project' / 'Audio'
    for name in HEROES:
        generate(name, str(out_dir / f'{name}Music.wav'))
