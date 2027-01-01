#!/usr/bin/env python3
"""Makes a video out of the pictures and the sound list that the IntroFilm play mode test leaves behind.

    python3 Tools/Art/intro/film.py FOLDER OUT.mp4

Mixes the sounds with numpy, exactly when and as loud as the game played them, and lets Blender put pictures and sound together.
Needs Python 3 with numpy, and Blender.
"""
import csv
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

RATE, FPS, FADE = 48000, 30, 0.6


def mix(folder):
    import numpy as np
    audio = Path(__file__).resolve().parents[3] / "Assets/_Project/Audio"; seconds = len(list(folder.glob("f*.jpg"))) / FPS
    out = np.zeros((int(seconds * RATE) + RATE, 2), np.float32); known = {}

    def load(name):
        if name not in known:
            f = audio / (name + ".wav")
            with wave.open(str(f if f.exists() else audio / "Sfx" / (name + ".wav"))) as w:
                n, wide, rate = w.getnchannels(), w.getsampwidth(), w.getframerate(); raw = np.frombuffer(w.readframes(w.getnframes()), np.uint8)
            if wide == 2: a = raw.view("<i2").astype(np.float32) / 32768
            else: a = ((raw.reshape(-1, 3).astype(np.int32) << np.array([8, 16, 24])).sum(1).astype(np.int32) / 2147483648.0).astype(np.float32)
            known[name] = (a.reshape(-1, n), rate)
        return known[name]

    rows = list(csv.DictReader(open(folder / "Sounds.csv"))); tunes = [r for r in rows if r["cue"].startswith("MUSIC")]
    for i, r in enumerate(tunes):
        name = r["cue"][6:]
        if not name: continue
        a, rate = load(name); t0 = float(r["time"]); t1 = float(tunes[i + 1]["time"]) + FADE if i + 1 < len(tunes) else seconds
        at = np.arange(int((t1 - t0) * RATE)) * rate / RATE; whole = name == "IntroMusic"
        k = at.astype(int); k = np.minimum(k, len(a) - 1) if whole else k % len(a); b = a[k]; b = b if b.shape[1] == 2 else np.repeat(b, 2, 1)
        n = int(FADE * RATE); env = np.ones(len(b), np.float32); env[-n:] = np.linspace(1, 0, n)
        if not whole and i: env[:n] *= np.linspace(0, 1, n)
        s = int(t0 * RATE); e = min(len(out), s + len(b)); out[s:e] += (b * env[:, None])[:e - s] * float(r["volume"]) * MUSIC
    for r in rows:
        if r["cue"].startswith("MUSIC"): continue
        a, rate = load(r["cue"]); at = np.arange(0, len(a) - 1, float(r["pitch"]) * rate / RATE); k = at.astype(int); f = (at - k)[:, None]
        b = a[k] * (1 - f) + a[np.minimum(k + 1, len(a) - 1)] * f; b = b if b.shape[1] == 2 else np.repeat(b, 2, 1)
        p = float(r["pan"]); gain = np.float32([min(1, 1 - p), min(1, 1 + p)]) * float(r["volume"]); s = int(float(r["time"]) * RATE); e = min(len(out), s + len(b))
        if e > s: out[s:e] += (b * gain)[:e - s]
    top = float(np.abs(out).max()); out = np.tanh(out * 1.05)
    with wave.open(str(folder / "Mix.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((np.clip(out[:int(seconds * RATE)], -1, 1) * 32767).astype("<i2").tobytes())
    print("%.1f s, loudest %.2f" % (seconds, top))


MUSIC = 0.8  # The same as GameConfig > Sound > musicVolume.


def encode(folder, out):
    """Runs inside Blender."""
    import bpy
    s = bpy.context.scene; pictures = sorted(p.name for p in folder.glob("f*.jpg")); r = s.render
    ed = s.sequence_editor_create(); strips = ed.strips if hasattr(ed, "strips") else ed.sequences
    film = strips.new_image("Film", str(folder / pictures[0]), 1, 1)
    for p in pictures[1:]: film.elements.append(p)
    film.frame_final_duration = len(pictures); strips.new_sound("Sound", str(folder / "Mix.wav"), 2, 1)
    s.frame_start, s.frame_end = 1, len(pictures); r.fps = FPS; r.resolution_x, r.resolution_y, r.resolution_percentage = film.elements[0].orig_width or 1280, film.elements[0].orig_height or 720, 100
    s.view_settings.view_transform = "Standard"
    if hasattr(r.image_settings, "media_type"): r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"; f = r.ffmpeg; f.format, f.codec, f.constant_rate_factor, f.ffmpeg_preset = "MPEG4", "H264", "MEDIUM", "GOOD"
    f.audio_codec, f.audio_bitrate, f.audio_mixrate, f.audio_channels = "AAC", 160, RATE, "STEREO"; r.use_file_extension = False; r.filepath = str(out)
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]; folder, out = Path(a[0]).resolve(), Path(a[1]).resolve()
    if "--" in sys.argv:
        encode(folder, out)
    else:
        mix(folder)
        blender = os.environ.get("BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
        p = subprocess.run([blender, "-b", "--factory-startup", "-P", __file__, "--", str(folder), str(out)], capture_output=True, text=True)
        print(out, out.stat().st_size // 1024 if out.exists() else p.stdout[-2000:] + p.stderr[-2000:], "KB")
