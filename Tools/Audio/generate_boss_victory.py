#!/usr/bin/env python3
"""
Boss and victory music, played by the same band as generate_music.py: its instruments, drums, reverb and mastering.
  1. BossMusic.wav    - "The Scribbler!", the fight theme's mischievous big brother (152 BPM, D minor, 24-bar loop)
  2. VictoryMusic.wav - "Pencil Case Saved!", a short fanfare that lands in the title theme's key (138 BPM, C major)

Usage:
    python3 Tools/Audio/generate_boss_victory.py [output_dir]
"""

import sys
from pathlib import Path

import numpy as np

from generate_music import (
    SR, add_stereo_wrapped, drum_crash, drum_hihat, drum_kick, drum_snare, drum_tom, drum_woodblock, master_and_save,
    note_hz, simple_stereo_reverb, synth_arp_bell, synth_hero_brass_lead, synth_marimba, synth_playful_lead,
    synth_plucked_chord, synth_power_stab, synth_warm_bass, synth_warm_pad,
)

# Chord name -> (notes, bass root, bass fifth)
CHORDS = {
    'Dm': (['D4', 'F4', 'A4'], 'D2', 'A2'),
    'Gm': (['D4', 'G4', 'Bb4'], 'G2', 'D3'),
    'Bb': (['Bb3', 'D4', 'F4'], 'Bb1', 'F2'),
    'C': (['C4', 'E4', 'G4'], 'C2', 'G2'),
    'F': (['C4', 'F4', 'A4'], 'F2', 'C3'),
    'G': (['B3', 'D4', 'G4'], 'G2', 'D3'),
    'A7': (['C#4', 'E4', 'G4', 'A4'], 'A2', 'E2'),
}

# One line per bar: chord, then note:beats. '-' is a rest. Every bar adds up to 4 beats.
BOSS = [
    # A (0-7): sneaky, bluesy riff
    ('Dm', 'D5:.75 F5:.25 D5:.5 -:.5 G#5:.5 A5:.5 F5:.5 D5:.5'),
    ('Dm', '-:.5 D5:.5 F5:.5 G5:.5 A5:1 G#5:.5 G5:.5'),
    ('Bb', 'F5:.75 D5:.25 Bb4:.5 D5:.5 F5:.5 G5:.5 F5:1'),
    ('A7', 'E5:.5 C#5:.5 A4:.5 C#5:.5 E5:1 -:1'),
    ('Dm', 'D5:.75 F5:.25 D5:.5 -:.5 G#5:.5 A5:.5 F5:.5 D5:.5'),
    ('Dm', '-:.5 A5:.5 C6:.5 A5:.5 D6:1 C6:.5 A5:.5'),
    ('Gm', 'Bb5:.75 A5:.25 G5:.5 D5:.5 G5:.5 A5:.5 Bb5:1'),
    ('A7', 'A5:.5 G5:.5 E5:.5 C#5:.5 E5:.5 G5:.5 A5:1'),
    # B (8-15): the heroes answer back
    ('Bb', 'D6:1 Bb5:.5 F5:.5 Bb5:.75 C6:.25 D6:1'),
    ('C', 'E6:1 C6:.5 G5:.5 C6:.75 D6:.25 E6:1'),
    ('Dm', 'F6:1 E6:.5 D6:.5 A5:1.5 -:.5'),
    ('Dm', 'D6:.5 C6:.5 A5:.5 F5:.5 G5:.5 A5:.5 -:1'),
    ('Bb', 'F5:.5 Bb5:.5 D6:1 C6:.5 Bb5:.5 F5:1'),
    ('C', 'G5:.5 C6:.5 E6:1 D6:.5 C6:.5 G5:1'),
    ('F', 'A5:.5 C6:.5 F6:1 E6:.5 C6:.5 A5:1'),
    ('A7', 'C#6:.5 E6:.5 C#6:.5 A5:.5 G5:.5 E5:.5 C#5:1'),
    # C (16-19): tiptoe breakdown, then (20-23) the climb back to the riff
    ('Gm', 'G4:.5 -:.5 Bb4:.5 -:.5 D5:.5 -:.5 C#5:.5 D5:.5'),
    ('Dm', 'F4:.5 -:.5 A4:.5 -:.5 D5:.5 -:.5 C#5:.5 D5:.5'),
    ('Gm', 'G4:.5 -:.5 Bb4:.5 -:.5 D5:.5 -:.5 Eb5:.5 D5:.5'),
    ('A7', 'C#5:.5 -:.5 E5:.5 -:.5 G5:.5 F5:.5 E5:.5 C#5:.5'),
    ('Bb', 'D5:.5 F5:.5 Bb5:1 A5:.5 Bb5:.5 F5:1'),
    ('C', 'E5:.5 G5:.5 C6:1 B5:.5 C6:.5 G5:1'),
    ('A7', 'A5:.5 C#6:.5 E6:1 D6:.5 C#6:.5 A5:1'),
    ('A7', 'A5:.5 G5:.5 F5:.5 E5:.5 C#5:.5 E5:.5 G5:.5 A5:.5'),
]
VICTORY = [
    ('F', 'A5:.75 C6:.25 A5:.5 F5:.5 A5:.5 C6:.5 D6:1'),
    ('G', 'B5:.75 D6:.25 B5:.5 G5:.5 B5:.5 D6:.5 E6:.5 F6:.5'),
    ('C', 'E6:.5 D6:.5 C6:3'),
]


def melody(song):
    """Yields (bar, beat within the whole song, note, length in beats)."""
    for bar, (_, line) in enumerate(song):
        beat = bar * 4.0
        for word in line.split():
            note, beats = word.split(':')
            if note != '-':
                yield bar, beat, note, float(beats)
            beat += float(beats)
        assert beat == bar * 4 + 4, f'bar {bar} is not 4 beats long'


class Track:
    """A stereo buffer that is written to in beats."""

    def __init__(self, bpm, beats, tail_s=0.0):
        self.beat_s = 60.0 / bpm
        n = int(round((beats * self.beat_s + tail_s) * SR))
        self.left, self.right = np.zeros(n), np.zeros(n)

    def add(self, sig, beat, pan, gain):
        add_stereo_wrapped(self.left, self.right, sig, int(round(beat * self.beat_s * SR)), pan, gain)

    def lead(self, note, beat, beats):
        """The fight theme's brass, with its softer voice an octave below."""
        accent = 1.0 if beat % 1 == 0 else 0.92
        self.add(synth_hero_brass_lead(note_hz(note), beats * self.beat_s * 0.88), beat, 0.16, 0.25 * accent)
        self.add(synth_playful_lead(note_hz(note) * 0.5, beats * self.beat_s * 0.82, bright=0.45), beat, -0.18, 0.14 * accent)


def generate_boss_music(out_path):
    rng = np.random.default_rng(152)
    track = Track(152.0, len(BOSS) * 4)
    kick, snare, crash = drum_kick(punchy=True), drum_snare(rng, tight=True), drum_crash(rng)

    for bar, (name, _) in enumerate(BOSS):
        b0 = bar * 4.0
        notes, root, fifth = CHORDS[name]
        freqs, r_hz, f_hz = [note_hz(n) for n in notes], note_hz(root), note_hz(fifth)
        tiptoe = 16 <= bar < 20

        if tiptoe:
            # Plucked footsteps and ticking woodblocks, so the climb afterwards feels big.
            for off, hz in [(0.0, r_hz), (1.0, f_hz), (2.0, r_hz), (3.0, f_hz)]:
                track.add(synth_warm_bass(hz, 0.3 * track.beat_s, punch=0.6), b0 + off, 0.0, 0.50)
            for off in (0.5, 1.5, 2.5):
                track.add(synth_plucked_chord(freqs, 0.25 * track.beat_s), b0 + off, -0.38, 0.30)
            for step in range(8):
                track.add(drum_woodblock(high=step % 2 == 0), b0 + step * 0.5, 0.35, 0.24 if step % 2 == 0 else 0.16)
            track.add(kick, b0, 0.0, 0.62)
        else:
            # Galloping bass: long, short-short, the boss charging along.
            for beat in range(4):
                hz = f_hz if beat == 2 else r_hz
                for off, mul, dur, vel in [(0.0, 1, 0.42, 1.0), (0.5, 2, 0.22, 0.78), (0.75, 1, 0.22, 0.72)]:
                    track.add(synth_warm_bass(hz * mul, dur * track.beat_s, punch=0.90), b0 + beat + off, 0.0, 0.50 * vel)
            stabs = [(0.0, 0.35, 0.9), (0.75, 0.25, 0.7), (1.5, 0.35, 0.8), (2.5, 0.3, 0.8), (3.25, 0.25, 0.75)]
            for off, dur, vel in stabs:
                track.add(synth_power_stab(freqs, dur * track.beat_s), b0 + off, -0.42, 0.28 * vel)
            track.add(synth_warm_pad(freqs, 3.8 * track.beat_s), b0, 0.28, 0.18 if bar < 8 else 0.23)

            kicks = [(0.0, 0.78), (0.75, 0.52), (2.0, 0.74), (2.75, 0.55)] if bar % 2 == 0 else [(0.0, 0.78), (1.5, 0.62), (2.5, 0.72)]
            for off, g in kicks:
                track.add(kick, b0 + off, 0.0, g)
            for off, g in [(1.0, 0.64), (3.0, 0.66)]:
                track.add(snare, b0 + off, 0.06, g)
            for step in range(8):
                track.add(drum_hihat(rng, open_hat=step == 7 and bar % 2 == 1), b0 + step * 0.5, 0.32, 0.30 if step % 2 == 0 else 0.20)

        if 8 <= bar < 16 or bar >= 20:
            arp = notes + [notes[0][:-1] + str(int(notes[0][-1]) + 1)]
            for step in range(8):
                track.add(synth_arp_bell(note_hz(arp[(step * 2 + step // 4) % len(arp)]), 0.18 * track.beat_s), b0 + step * 0.5, 0.46 if step % 2 == 0 else -0.35, 0.10)
        if bar in (0, 8, 20):
            track.add(crash, b0, 0.22, 0.48)
        if bar in (7, 15, 19, 23):
            for i, freq in enumerate((240.0, 195.0, 155.0, 120.0)):
                track.add(drum_tom(freq), b0 + 3.0 + i * 0.25, -0.25 + i * 0.17, 0.45 + i * 0.03)

    for bar, beat, note, beats in melody(BOSS):
        if 16 <= bar < 20:
            track.add(synth_marimba(note_hz(note), beats * track.beat_s * 0.85), beat, -0.10, 0.50)
            track.add(synth_playful_lead(note_hz(note), beats * track.beat_s * 0.6), beat, 0.14, 0.20)
        else:
            track.lead(note, beat, beats)

    master_and_save(*simple_stereo_reverb(track.left, track.right, wet=0.15, decay=0.32), out_path, target_rms_db=-12.0)


def generate_victory_music(out_path):
    rng = np.random.default_rng(7)
    # The tail leaves room for the last chord to die away, so nothing wraps round to the start.
    track = Track(138.0, len(VICTORY) * 4, tail_s=1.4)
    kick, snare, crash = drum_kick(punchy=True), drum_snare(rng, tight=True), drum_crash(rng)

    for bar, (name, _) in enumerate(VICTORY):
        b0 = bar * 4.0
        notes, root, fifth = CHORDS[name]
        freqs = [note_hz(n) for n in notes]
        last = bar == len(VICTORY) - 1
        hits = [(0.0, 0.5), (1.0, 3.0)] if last else [(0.0, 0.55), (0.75, 0.25), (1.5, 0.4), (2.5, 0.4), (3.0, 0.4)]
        for off, dur in hits:
            track.add(synth_power_stab(freqs, dur * track.beat_s), b0 + off, -0.42, 0.28)
            track.add(synth_plucked_chord(freqs, dur * track.beat_s), b0 + off, 0.35, 0.26)
            track.add(synth_warm_bass(note_hz(root), dur * track.beat_s, punch=0.8), b0 + off, 0.0, 0.52)
            track.add(kick, b0 + off, 0.0, 0.72)
        track.add(synth_warm_pad(freqs, 3.8 * track.beat_s), b0, 0.25, 0.22)
        if not last:
            for off in (1.0, 3.0):
                track.add(snare, b0 + off, 0.06, 0.62)
        for step in range(8):
            octave = 2 ** (step // len(freqs))
            track.add(synth_arp_bell(freqs[step % len(freqs)] * octave, 0.25 * track.beat_s), b0 + step * 0.5, 0.46 if step % 2 == 0 else -0.35, 0.12)
    track.add(crash, 0.0, 0.22, 0.48)
    track.add(crash, 9.0, 0.0, 0.60)
    for i, freq in enumerate((240.0, 195.0, 155.0, 120.0)):
        track.add(drum_tom(freq), 7.0 + i * 0.25, -0.25 + i * 0.17, 0.48)

    for _, beat, note, beats in melody(VICTORY):
        track.lead(note, beat, beats)
        track.add(synth_marimba(note_hz(note), beats * track.beat_s * 0.85), beat, -0.16, 0.26)

    left, right = simple_stereo_reverb(track.left, track.right, wet=0.20, decay=0.36)
    fade = np.minimum(1.0, np.arange(len(left))[::-1] / (0.4 * SR))
    master_and_save(left * fade, right * fade, out_path, target_rms_db=-13.0)


if __name__ == '__main__':
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'Assets' / '_Project' / 'Audio'
    generate_boss_music(str(out_dir / 'BossMusic.wav'))
    generate_victory_music(str(out_dir / 'VictoryMusic.wav'))
