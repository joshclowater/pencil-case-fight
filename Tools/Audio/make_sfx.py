"""Makes every sound effect as a mono WAV in Assets/_Project/Audio/Sfx.

    python3 Tools/Audio/make_sfx.py              writes all of them
    python3 Tools/Audio/make_sfx.py Jump Land    writes only those

One function per sound, named after its file. Each gets its length in samples and its own seeded random source.
The game finds sounds by name, so renaming a function renames the file and breaks the link.
"""
import sys
import zlib

import numpy as np

from synth import band, decay, glide, mix, noise, note, save, secs, sine, tidy

RATE = 44100
SOUNDS = {}


def sound(seconds, top=9000, fade_out=0.03):
    """Registers a sound. 'top' takes the fizz off above that frequency."""
    def add(make):
        SOUNDS[make.__name__] = (make, seconds, top, fade_out)
        return make
    return add


def build(name):
    make, seconds, top, fade_out = SOUNDS[name]
    # Seeding from the name keeps a sound the same whichever others are made with it.
    x = make(at(seconds), np.random.default_rng(zlib.crc32(name.encode())))
    return tidy(no_rumble(band(x, RATE, high=top)), RATE, fade_out=fade_out)


# ---- Building blocks ----

def at(seconds):
    return int(round(seconds * RATE))


def no_rumble(x, cut=35):
    """Drops offset and sub-bass. Unlike band() it only looks backwards, so a thump gets no swell before it."""
    size = 2 ** int(np.ceil(np.log2(len(x) * 2)))
    f = np.fft.rfftfreq(size, 1 / RATE)
    return np.fft.irfft(np.fft.rfft(x, size) * (1j * f / (1j * f + cut)), size)[:len(x)]


def path(n, *points):
    """Straight lines through (seconds, level) points."""
    return np.interp(secs(n / RATE, RATE), *zip(*points))


def hump(n, top=0.4, sharp=1.5):
    """Smooth swell from silence and back, loudest at 'top' (0..1) of the way through."""
    x = np.linspace(0, 1, n)
    return np.sin(np.pi / 2 * np.minimum(x / top, (1 - x) / (1 - top))) ** sharp


def hiss(n, rng, low, high):
    """Noise between two frequencies, always about equally loud."""
    x = band(noise(n, rng), RATE, low, high)
    return 0.3 * x / x.std()


def breeze(centre, rng, width=0.55):
    """Noise whose colour follows a changing frequency: fixed bands faded in and out. Width is in octaves."""
    out, total = 0, 0
    for f in 2 ** np.arange(6.5, 13.1, 0.5):
        level = np.exp(-0.5 * (np.log2(f / centre) / width) ** 2)
        out = out + hiss(len(centre), rng, f / 1.3, f * 1.3) * level
        total = total + level ** 2
    return out / np.sqrt(total)


def sing(freq, *mouth):
    """Buzzy voice shaped by (frequency, width, level) resonances, which is what makes it say 'oh' or 'wah'."""
    turn = 2 * np.pi * np.cumsum(freq) / RATE
    out = 0
    for k in range(1, int(5000 / freq.min()) + 1):
        level = sum(g * np.exp(-((k * freq - f) / w) ** 2) for f, w, g in mouth)
        out = out + np.sin(k * turn) * level * (k * freq < 6000) / np.sqrt(k)
    return out


def wobble(n, speed, depth):
    """Pitch multiplier that wavers by 'depth' (0.05 is about a semitone)."""
    return 1 + depth * np.sin(2 * np.pi * speed * secs(n / RATE, RATE))


def chime(name, seconds, ring=0.08, bright=0.2, over=3.93):
    """Struck toy note. An overtone at 3.93 sounds like wood, 2.76 like a small bell."""
    n, f = at(seconds), note(name)
    return sine(f, RATE, n) * decay(n, RATE, ring) + bright * sine(f * over, RATE, n) * decay(n, RATE, ring / 4)


def thump(n, start, end, ring, drive=1.5):
    """Falling low note. The drive adds overtones so it is still heard on small speakers."""
    return np.tanh(drive * sine(glide(start, end, n, 0.4), RATE)) * decay(n, RATE, ring, 0.001)


def tap(rng, pitch=1900):
    """A pencil end on a desk."""
    n = at(0.03)
    wood = sine(pitch, RATE, n) + 0.5 * sine(pitch * 1.63, RATE, n)
    return wood * decay(n, RATE, 0.003, 0.0005) + hiss(n, rng, 1500, 4500) * decay(n, RATE, 0.0015, 0.0005)


def scribble(times, rng, low=900, high=2200):
    """Pencil strokes back and forth, one between each pair of times."""
    parts = []
    for i, (a, b) in enumerate(zip(times, times[1:])):
        n = at(b - a)
        ends = (low, high) if i % 2 else (high, low)
        grain = 0.6 + hiss(n, rng, 40, 160)
        parts.append((breeze(glide(*ends, n), rng) * grain * hump(n, 0.5, 0.8), at(a - times[0]), 1))
    return mix(at(times[-1] - times[0]), *parts)


def squash(x, drive):
    """Rounds off the peaks so the body of the sound is louder for the same peak."""
    return np.tanh(drive * x / np.abs(x).max())


# ---- Played constantly: short, soft and dull enough to hear for an hour ----

def swing(n, rng, low, high):
    return np.tanh(1.5 * breeze(glide(high, low, n), rng) * hump(n, 0.3))


@sound(0.12, top=4500)
def Swing1(n, rng):
    return swing(n, rng, 700, 1900)


@sound(0.13, top=4500)
def Swing2(n, rng):
    return swing(n, rng, 620, 1650)


@sound(0.14, top=4500)
def Swing3(n, rng):
    return swing(n, rng, 800, 2150)


@sound(0.22, top=4500)
def SwingBig(n, rng):
    arc = path(n, (0, 450), (0.09, 1500), (0.22, 350))
    return np.tanh(1.5 * (breeze(arc, rng, 0.7) + 0.12 * sine(arc / 4, RATE)) * hump(n, 0.4))


def bop(n, rng, start, end, click):
    # The tap has to be strong: it is what tells a hit from the swings playing over it.
    return squash(mix(n, (thump(n, start, end, 0.022), 0, 1), (tap(rng, click), 0, 0.8),
                      (hiss(n, rng, 300, 1500) * decay(n, RATE, 0.008), 0, 0.6)), 2)


@sound(0.11, top=5000)
def HitLight1(n, rng):
    return bop(n, rng, 520, 210, 1900)


@sound(0.11, top=5000)
def HitLight2(n, rng):
    return bop(n, rng, 580, 235, 2150)


@sound(0.12, top=5000)
def HitLight3(n, rng):
    return bop(n, rng, 465, 190, 1700)


@sound(0.25, top=5000)
def HitHeavy(n, rng):
    spring = sine(glide(420, 260, n) * wobble(n, 26, 0.12), RATE) * decay(n, RATE, 0.045, 0.01)
    return squash(mix(n, (thump(n, 400, 110, 0.05, 3), 0, 1), (spring, 0, 0.7), (tap(rng, 1500), 0, 0.8),
                      (hiss(n, rng, 250, 1500) * decay(n, RATE, 0.015), 0, 0.9)), 2.5)


@sound(0.21, top=5000, fade_out=0.07)
def HeroHurt(n, rng):
    boing = glide(880, 330, n, 0.8) * wobble(n, 24, 0.13)
    return sing(boing, (700, 500, 1), (1700, 400, 0.4)) * decay(n, RATE, 0.06, 0.003)


@sound(0.18, top=5000)
def Block(n, rng):
    # Dips and bounces back up, which is what makes it rubber and not wood.
    bend = path(n, (0, 620), (0.02, 330), (0.07, 392), (0.18, 440))
    bonk = np.tanh(1.6 * sine(bend, RATE)) + 0.35 * sine(bend * 2.4, RATE) * decay(n, RATE, 0.015)
    return mix(n, (bonk * decay(n, RATE, 0.035, 0.001), 0, 1), (tap(rng, 1300), 0, 0.2))


@sound(0.35, top=6000)
def Ko(n, rng):
    pop = at(0.13)
    slide = sine(glide(330, 1320, pop, 1.3), RATE) * path(pop, (0, 0.35), (0.1, 0.8), (0.13, 0))
    puff = breeze(glide(1500, 450, n - pop, 0.6), rng, 0.8) * decay(n - pop, RATE, 0.035, 0.004)
    return mix(n, (slide, 0, 0.8), (thump(at(0.1), 700, 200, 0.013), pop, 1.1), (puff, pop, 1.1))


@sound(0.14, top=5000, fade_out=0.05)
def Jump(n, rng):
    f = glide(330, 784, n, 0.7) * wobble(n, 22, 0.05)
    return (sine(f, RATE) + 0.25 * sine(2 * f, RATE)) * decay(n, RATE, 0.045, 0.004)


@sound(0.08, top=2500)
def Land(n, rng):
    return mix(n, (thump(n, 190, 110, 0.014, 1), 0, 1), (hiss(n, rng, 200, 1000) * decay(n, RATE, 0.01), 0, 0.9))


@sound(0.2, top=2500)
def Thud(n, rng):
    # A second smaller flop, because a body never lands all at once.
    flop = thump(n, 300, 120, 0.03, 2.5) + 0.9 * hiss(n, rng, 200, 1100) * decay(n, RATE, 0.02)
    return squash(mix(n, (flop, 0, 1), (flop, at(0.075), 0.45)), 2.5)


@sound(0.16, top=5500)
def Dodge(n, rng):
    return np.tanh(1.3 * breeze(glide(800, 2600, n, 0.8), rng, 0.45) * hump(n, 0.35))


@sound(0.3, top=5000)
def Windup(n, rng):
    # Sung mostly between 500 and 2000 Hz, where the music leaves room and small speakers are clear.
    def oh(seconds, start, end, *mouth):
        m = at(seconds)
        # The moving mouth is what makes it a voice and not a beep: "uh" opens, "oh" closes.
        shape = glide(*mouth, m, 0.7)
        return sing(glide(start, end, m, 0.5), (shape, 420, 1), (shape * 2.1, 450, 0.6)) * hump(m, 0.25, 0.7)
    return mix(n, (oh(0.11, note("G4") * 0.93, note("A4"), 600, 850), 0, 0.85),
               (oh(0.17, note("C5") * 0.95, note("E5"), 1150, 600), at(0.13), 1))


# ---- Scribble Cat ----

@sound(0.75, top=5000, fade_out=0.05)
def BossWindup(n, rng):
    f = glide(75, 175, n, 1.4) * wobble(n, 7, 0.04)
    growl = 0.65 + 0.35 * sine(glide(18, 34, n), RATE)
    mouth = glide(350, 1300, n, 1.3)
    level = path(n, (0, 0.3), (0.1, 0.5), (0.62, 1), (0.75, 0))
    return np.tanh(1.2 * sing(f, (mouth, 260, 1), (mouth * 2.3, 350, 0.5), (180, 150, 0.7)) * growl) * level


@sound(0.6, top=6500, fade_out=0.06)
def BossSlam(n, rng):
    # The wood carries the size on small speakers, which drop most of the thump.
    wood = ((172, 0.05), (287, 0.05), (431, 0.04), (610, 0.025))
    desk = sum(sine(f, RATE, n) * decay(n, RATE, r, 0.001) for f, r in wood)
    parts = [(thump(n, 240, 62, 0.09, 3), 0, 1), (desk, 0, 0.8), (hiss(n, rng, 200, 2200) * decay(n, RATE, 0.035), 0, 1.3)]
    # Pencils jump, then rattle quicker and quieter as they settle.
    for i, t in enumerate(0.07 + 0.5 * (1 - 0.86 ** np.arange(16))):
        parts.append((tap(rng, rng.uniform(1200, 2600)), at(t), 0.55 * 0.9 ** i))
    return squash(mix(n, *parts), 4)


@sound(0.7, top=5500, fade_out=0.05)
def BossCharge(n, rng):
    strokes = scribble(np.linspace(0, 1, 13) ** 0.85 * 0.7, rng, 700, 1900)
    feet = 0.6 + 0.4 * sine(glide(11, 17, n), RATE)
    rumble = np.tanh(1.5 * hiss(n, rng, 70, 260) * feet * 2)
    return squash((rumble + 1.4 * strokes) * path(n, (0, 0.25), (0.3, 0.9), (0.5, 1), (0.7, 0)), 3)


@sound(1.6, top=5500, fade_out=0.15)
def BossAppear(n, rng):
    def dun(seconds, ring, *names):
        m = at(seconds)
        horn = sum(sing(note(x) * wobble(m, 5.5, 0.006), (450, 350, 1), (1100, 400, 0.4)) for x in names)
        hit = horn * decay(m, RATE, ring, 0.008) + 1.2 * thump(m, 160, 82, 0.05)
        return hit * path(m, (0, 1), (seconds - 0.05, 1), (seconds, 0))
    flourish = scribble([0, 0.09, 0.17, 0.24, 0.3, 0.36, 0.41, 0.46, 0.62], rng) * path(at(0.62), (0, 0.5), (0.4, 1), (0.62, 0.6))
    short = dun(0.22, 0.06, "A2", "E3", "A3")
    return squash(mix(n, (short, 0, 0.8), (short, at(0.24), 0.8), (dun(1.1, 0.25, "E2", "A2", "E3", "C4"), at(0.48), 1),
                      (flourish, at(0.72), 0.9)), 2)


# ---- Enemies that answer back, and things that fly, roll and break ----

def knock(n, *modes):
    """Struck wood that keeps its pitch, from (frequency, half life, gain). A bop falls instead, so the two never sound alike."""
    return sum(g * sine(f, RATE, n) * decay(n, RATE, ring, 0.001) for f, ring, g in modes)


def clatter(rng, times, low=1100, high=2600, fade=0.9):
    """Pencils and crayons hitting the desk, each a little quieter than the last."""
    return [(tap(rng, rng.uniform(low, high)), at(t), fade ** i) for i, t in enumerate(times)]


@sound(0.17, top=4000)
def Clank(n, rng):
    # Knock and a small bounce back: the hit came off again.
    wood = knock(n, (262, 0.028, 1), (655, 0.018, 0.9), (1130, 0.008, 0.45))
    return squash(mix(n, (wood, 0, 1), (wood, at(0.058), 0.4), (hiss(n, rng, 250, 1200) * decay(n, RATE, 0.004), 0, 0.4)), 1.6)


@sound(0.85, top=5000, fade_out=0.08)
def Bonk(n, rng):
    hit = knock(n, (208, 0.05, 1), (520, 0.04, 0.8), (930, 0.02, 0.4)) + thump(n, 330, 105, 0.04, 2.5)
    # Then the head spins: a soft whistle that wavers wider as it runs down.
    m = at(0.7)
    waver = 1 + path(m, (0, 0.05), (0.7, 0.16)) * sine(glide(10, 5.5, m), RATE)
    dizzy = sine(glide(980, 560, m) * waver, RATE) * path(m, (0, 0), (0.05, 1), (0.35, 0.7), (0.7, 0))
    return squash(mix(n, (hit, 0, 1), (tap(rng, 1300), 0, 0.5), (dizzy, at(0.13), 0.42)), 2)


@sound(1.05, top=4800, fade_out=0.1)
def Roar(n, rng):
    # Opens up, holds and closes: "rrraaowr". The scribbling over it says it is only a drawing.
    f = path(n, (0, 88), (0.22, 165), (0.6, 150), (1.05, 84)) * wobble(n, 9, 0.05)
    mouth = path(n, (0, 380), (0.25, 950), (0.6, 850), (1.05, 360))
    growl = 0.62 + 0.38 * sine(glide(29, 21, n), RATE)
    level = path(n, (0, 0.15), (0.16, 0.9), (0.3, 1), (0.65, 0.85), (1.05, 0))
    voice = np.tanh(1.3 * sing(f, (mouth, 300, 1), (mouth * 2.1, 380, 0.5), (190, 150, 0.6)) * growl)
    strokes = scribble(np.linspace(0, 1.05, 15), rng, 700, 1700)
    return squash((voice + 0.55 * strokes) * level, 1.8)


@sound(0.42, top=5000, fade_out=0.06)
def Boing(n, rng):
    # A spring let go: jumps up, then shivers around its note.
    f = path(n, (0, 190), (0.05, 330), (0.42, 470)) * (1 + 0.2 * sine(glide(21, 13, n), RATE) * decay(n, RATE, 0.16))
    twang = np.tanh(1.5 * sine(f, RATE)) + 0.3 * sine(f * 2, RATE)
    return mix(n, (twang * decay(n, RATE, 0.085, 0.003), 0, 1), (thump(n, 260, 150, 0.015), 0, 0.6))


@sound(0.18, top=5500)
def Crack(n, rng):
    # Cardboard gives way: a hollow box, then two dry snaps.
    box = knock(n, (185, 0.018, 0.8), (430, 0.018, 1)) + 0.9 * hiss(n, rng, 300, 1600) * decay(n, RATE, 0.012)
    snap = hiss(at(0.03), rng, 900, 3600) * decay(at(0.03), RATE, 0.004, 0.0005)
    return squash(mix(n, (box, 0, 1), (snap, at(0.026), 2.6), (snap, at(0.055), 1.7), (tap(rng, 1650), at(0.08), 0.5)), 1.8)


@sound(0.85, top=5500, fade_out=0.08)
def Smash(n, rng):
    m = at(0.25)
    burst = thump(m, 290, 95, 0.045, 2.5) + 1.3 * breeze(glide(2100, 500, m), rng, 0.8) * decay(m, RATE, 0.04)
    # Crayons are wax: lower and duller than pencils. They tumble out, then roll to a stop.
    fall = 0.07 + 0.038 * np.arange(17) + rng.uniform(0, 0.03, 17)
    wax = [(knock(at(0.05), (f, 0.009, 1), (f * 2.4, 0.005, 0.5)), at(t), 0.75 * 0.93 ** i)
           for i, (t, f) in enumerate(zip(fall, rng.uniform(560, 1150, len(fall))))]
    return squash(mix(n, (burst, 0, 1), *wax, *((x, a, 0.35 * g) for x, a, g in clatter(rng, fall[::2] + 0.012))), 2.2)


@sound(0.28, top=5000)
def Throw(n, rng):
    # Goes up and away, where a swing comes down. A little chalk grit rides along.
    arc = path(n, (0, 600), (0.1, 1500), (0.28, 2300))
    grit = 0.7 + 0.8 * np.maximum(0, hiss(n, rng, 40, 180))
    return np.tanh(1.3 * breeze(arc, rng, 0.45) * grit * hump(n, 0.3))


@sound(0.26, top=5500, fade_out=0.05)
def Splat(n, rng):
    puff = breeze(glide(1500, 600, n, 0.6), rng, 0.8) * decay(n, RATE, 0.035, 0.004)
    crumbs = clatter(rng, (0.055, 0.1, 0.135), 1900, 2700, 0.7)
    return squash(mix(n, (tap(rng, 2100), 0, 0.9), (thump(n, 240, 130, 0.014, 1), 0, 0.7), (puff, 0, 1),
                      *((x, a, 0.3 * g) for x, a, g in crumbs)), 1.6)


@sound(0.75, top=5500, fade_out=0.08)
def Whoosh(n, rng):
    # Glides in with its paper wings fluttering.
    air = breeze(path(n, (0, 700), (0.4, 1700), (0.75, 1000)), rng, 0.45)
    flutter = 0.72 + 0.28 * sine(glide(24, 17, n), RATE)
    return np.tanh(1.3 * air * flutter * hump(n, 0.5, 1.2))


@sound(1.6, top=3200, fade_out=0.2)
def Roll(n, rng):
    # A marker is not quite round, so every turn knocks on the wood: "gudda gudda gudda".
    turns = np.arange(0, 1.55, 0.098)
    knocks = [(knock(at(0.12), (175 + 14 * (i % 2), 0.022, 1), (395, 0.014, 0.6), (820, 0.006, 0.25)), at(t + rng.uniform(0, 0.012)), 1)
              for i, t in enumerate(turns)]
    rumble = np.tanh(1.5 * hiss(n, rng, 90, 420)) * (0.65 + 0.35 * sine(1 / 0.098, RATE, n))
    return squash((mix(n, *knocks) + 0.9 * rumble) * path(n, (0, 0.2), (0.45, 1), (1.0, 0.9), (1.6, 0)), 1.8)


@sound(0.9, top=4200, fade_out=0.1)
def Ink(n, rng):
    # Low and round where the paper sounds are dry, with bubbles in it, which is what makes it wet.
    sweep = breeze(path(n, (0, 260), (0.3, 850), (0.9, 380)), rng, 0.6) * hump(n, 0.35, 1.1)
    parts = [(sweep, 0, 1)]
    for t in np.sort(rng.uniform(0.04, 0.68, 11)):
        m, f = at(0.07), rng.uniform(260, 620)
        parts.append((sine(glide(f, f * 1.9, m, 1.3), RATE) * hump(m, 0.4), at(t), 0.8 * (1 - 0.6 * t)))
    return np.tanh(1.2 * mix(n, *parts))


@sound(0.1, top=3500)
def Hop(n, rng):
    flick = breeze(glide(700, 1500, n, 0.8), rng, 0.6) * hump(n, 0.2)
    return mix(n, (flick, 0, 0.8), (thump(n, 250, 400, 0.016, 1), 0, 0.7))


@sound(0.42, top=5500, fade_out=0.06)
def Dash(n, rng):
    # Wheels kick off the desk and are gone.
    zip_up = np.tanh(1.4 * breeze(path(n, (0, 500), (0.1, 2300), (0.42, 900)), rng, 0.5) * hump(n, 0.22, 1.2))
    wheels = hiss(n, rng, 250, 900) * (0.55 + 0.45 * sine(glide(34, 52, n), RATE)) * hump(n, 0.3)
    return mix(n, (zip_up, 0, 0.75), (wheels, 0, 1.1), (thump(at(0.09), 280, 170, 0.016), 0, 0.7))


# ---- The hallway ----

@sound(0.46, top=5000, fade_out=0.04)
def Whistle(n, rng):
    # A toy pea whistle, an octave below a real one, because it is heard twice in a row. The pea opens and shuts the
    # hole as it spins, which shakes pitch and loudness together. That is the "trrr" that tells it from any chime.
    pea = sine(glide(25, 31, n), RATE)
    f = 1500 * path(n, (0, 0.8), (0.03, 1), (0.36, 1.03), (0.46, 0.86)) * (1 + 0.045 * pea)
    tone = sine(f, RATE) + 0.16 * sine(2 * f, RATE) + 0.3 * sine(f * 0.5, RATE)
    breath = breeze(f, rng, 0.35)
    level = path(n, (0, 0), (0.015, 1), (0.1, 0.8), (0.34, 0.95), (0.46, 0))
    return np.tanh(1.1 * tone + 0.3 * breath) * (0.68 + 0.32 * pea) * level


@sound(0.55, top=3500, fade_out=0.08)
def Magnet(n, rng):
    # "Wubwubwub": a hum that opens and closes its mouth, each time a little less. The thin ring on top makes it steel.
    wub = 0.5 - 0.5 * np.cos(2 * np.pi * 6.5 * secs(n / RATE, RATE))
    hum = np.tanh(sing(glide(118, 150, n), (glide(300, 240, n) + 520 * wub, 220, 1), (230, 160, 0.6)))
    steel = sum(g * sine(f, RATE, n) for f, g in ((523, 1), (523 * 2.76, 0.35))) * decay(n, RATE, 0.11, 0.02)
    return squash((hum * (0.18 + 0.82 * wub) + 0.28 * steel) * path(n, (0, 1), (0.2, 0.9), (0.55, 0)), 2.4)


@sound(0.58, top=5500, fade_out=0.06)
def Flap(n, rng):
    # Four beats of paper wings, each quicker than the last, and then the dive itself.
    parts = [(breeze(glide(900, 2100, n), rng, 0.5) * hump(n, 0.75, 4), 0, 0.6)]
    for i, t in enumerate((0, 0.115, 0.215, 0.3)):
        m = at(0.075)
        beat = breeze(glide(1900, 750, m), rng, 0.6) * (0.5 + 1.2 * np.maximum(0, hiss(m, rng, 40, 250))) * hump(m, 0.18)
        parts += [(beat, at(t), 1.1 - 0.1 * i), (thump(m, 300, 190, 0.012, 1), at(t), 0.2)]
    return np.tanh(1.3 * mix(n, *parts))


@sound(1.5, top=3000, fade_out=0.2)
def Slide(n, rng):
    # Soft felt, so no knocks at all: long strokes that lean into the rail, over the hollow hum of the wood under it.
    stroke = 0.35 + 0.65 * (0.5 - 0.5 * np.cos(2 * np.pi * 2.9 * secs(n / RATE, RATE))) ** 0.8
    felt = breeze(450 + 650 * stroke, rng, 0.5) * (0.85 + 0.5 * hiss(n, rng, 25, 90))
    rail = hiss(n, rng, 130, 300)
    return squash((felt + 0.5 * rail) * stroke * path(n, (0, 0.1), (0.35, 1), (1.0, 0.9), (1.5, 0)), 2.6)


@sound(1.3, top=4000, fade_out=0.12)
def Tumble(n, rng):
    # A tennis ball: "pock, pock, pock-pock-pock". Rubber gives and springs back, so each falls in pitch, the air inside
    # answers a little higher, and the felt takes the edge off. Each bounce is shorter than the last, and then it rolls.
    def pock(hard):
        m = at(0.11)
        skin = thump(m, 430 + 90 * hard, 215, 0.017, 1.6)
        air = sine(glide(640, 560, m), RATE) * decay(m, RATE, 0.013, 0.001)
        felt = hiss(m, rng, 400, 1700) * decay(m, RATE, 0.006, 0.0008)
        return skin + 0.5 * air + 0.55 * hard * felt
    parts, t = [], 0.0
    for i in range(7):
        hard = 0.82 ** i
        parts.append((pock(hard), at(t), 0.35 + 0.65 * hard))
        t += 0.27 * 0.84 ** i
    rolling = hiss(n, rng, 160, 620) * (0.7 + 0.3 * sine(7.5, RATE, n)) * path(n, (0, 0), (0.55, 0.1), (1.0, 0.32), (1.3, 0))
    return squash(mix(n, *parts, (rolling, 0, 1)), 1.8)


# ---- The cafeteria ----

def bubble(low, high, seconds):
    """One blip of something wet: a round note that closes upwards."""
    m = at(seconds)
    return sine(glide(low, high, m, 1.3), RATE) * hump(m, 0.35)


@sound(0.35, top=6500, fade_out=0.06)
def Bat(n, rng):
    # A baseball bat that meets a meatball. First the wood, high and dry, then the weight of what it hit, and then it is gone.
    wood = knock(n, (880, 0.018, 1), (1490, 0.013, 1), (2350, 0.008, 0.8), (410, 0.022, 0.5))
    snap = hiss(at(0.03), rng, 1200, 5000) * decay(at(0.03), RATE, 0.003, 0.0004)
    meat = thump(n, 330, 92, 0.038, 2.8) + 0.7 * hiss(n, rng, 220, 900) * decay(n, RATE, 0.016)
    m = at(0.30)
    away = glide(760, 2300, m, 0.75)
    whistle = (sine(away, RATE) + 0.5 * breeze(away, rng, 0.3)) * path(m, (0, 0), (0.05, 0.9), (0.12, 1), (0.30, 0))
    return squash(mix(n, (wood, 0, 1.5), (snap, 0, 3.2), (meat, at(0.004), 1), (whistle, at(0.05), 0.5)), 2.2)


@sound(1.1, top=5500, fade_out=0.3)
def Hiss(n, rng):
    # Steam, heard again every few seconds, so it breathes in softly and has no edge. It darkens as the pressure drops.
    air = breeze(path(n, (0, 1500), (0.14, 2900), (1.1, 1300)), rng, 0.75)
    curl = 1 + 0.35 * hiss(n, rng, 3, 14)
    return np.tanh(1.1 * air * curl) * path(n, (0, 0), (0.07, 0.55), (0.16, 1), (0.4, 0.62), (0.75, 0.22), (1.1, 0)) ** 1.15


@sound(0.55, top=3800, fade_out=0.08)
def Jiggle(n, rng):
    # Boing is a steel spring. This one is jello: it starts with a wet slap, and the whole lump swings slowly and wide, with
    # its mouth opening and closing as it does.
    turn = sine(glide(11.5, 8, n), RATE)
    f = path(n, (0, 128), (0.06, 236), (0.55, 196)) * (1 + 0.26 * turn * path(n, (0, 0.4), (0.08, 1), (0.55, 0.25)))
    lump = np.tanh(1.3 * sing(f, (780 + 430 * turn, 260, 1), (1700 + 500 * turn, 300, 0.4), (230, 150, 0.38)))
    slap = hiss(n, rng, 260, 1300) * decay(n, RATE, 0.013, 0.002) + thump(n, 250, 105, 0.022, 2)
    parts = [(lump * decay(n, RATE, 0.15, 0.012), 0, 1), (slap, 0, 0.9)]
    parts += [(bubble(f0, f0 * 1.8, 0.06), at(t), g) for t, f0, g in ((0.02, 420, 0.8), (0.13, 520, 0.6), (0.235, 470, 0.4))]
    return squash(mix(n, *parts), 1.6)


@sound(1.0, top=7000, fade_out=0.15)
def Sizzle(n, rng):
    # A ladle of grease lands, and then it fries. Every crackle is a tiny bubble that bursts, so no two are alike.
    flop = thump(n, 215, 64, 0.06, 3) + 1.2 * breeze(glide(1100, 300, n, 0.5), rng, 0.8) * decay(n, RATE, 0.045, 0.002)
    fry = hiss(n, rng, 2000, 5200) * (0.6 + 0.9 * np.maximum(0, hiss(n, rng, 18, 90)))
    parts = [(flop, 0, 1), (fry * path(n, (0, 0), (0.07, 0.3), (0.2, 1), (0.5, 0.7), (1.0, 0)), 0, 0.85)]
    for t in np.sort(0.06 + 0.86 * rng.random(70) ** 1.25):
        m = at(0.012)
        spit = hiss(m, rng, 1300, 5200) * decay(m, RATE, rng.uniform(0.0008, 0.0025), 0.0003)
        parts.append((spit, at(t), rng.uniform(0.8, 3.2) * (1.1 - t)))
    return squash(mix(n, *parts), 1.9)


@sound(1.2, top=9000, fade_out=0.25)
def Cloche(n, rng):
    # "Ta-ting": the rim jumps off the plate, and then the dome rings. Each tone is two that are a hair apart, and the slow
    # beat between them is the shimmer.
    def dome(seconds, ring, f):
        m = at(seconds)
        tones = ((1, 1, 1), (1.53, 0.5, 0.3), (2.32, 0.85, 0.8), (3.85, 0.6, 0.65), (5.6, 0.35, 0.35))
        return sum(g * (sine(f * k, RATE, m) + 0.7 * sine(f * k * 1.0045 + 2, RATE, m)) * decay(m, RATE, ring * r, 0.0008) for k, r, g in tones)
    clink = hiss(at(0.02), rng, 2500, 7000) * decay(at(0.02), RATE, 0.002, 0.0004)
    parts = [(dome(0.10, 0.018, 1046), 0, 0.6), (clink, 0, 0.8), (thump(at(0.1), 300, 170, 0.014), 0, 0.5),
             (dome(1.1, 0.20, 1318), at(0.095), 0.8), (clink, at(0.095), 1)]
    return mix(n, *parts)


@sound(0.35, top=3200, fade_out=0.08)
def Squish(n, rng):
    # Splat is dry chalk with crumbs in it. This is a meatball: round, low, all sauce, and it lets go of the floor again.
    wet = breeze(path(n, (0, 900), (0.06, 330), (0.16, 620), (0.35, 260)), rng, 0.6)
    flop = thump(n, 235, 88, 0.030, 2.6) + 1.3 * wet * path(n, (0, 0), (0.004, 1), (0.07, 0.35), (0.13, 0.5), (0.3, 0))
    parts = [(flop, 0, 1)] + [(bubble(f, f * 1.7, d), at(t), g) for t, f, d, g in ((0.045, 240, 0.06, 0.55), (0.10, 300, 0.07, 0.45), (0.175, 380, 0.05, 0.22))]
    return squash(mix(n, *parts), 1.8)


# ---- Moments ----

def tune(n, notes, **kind):
    """Struck notes from (name, start second, gain), each left to ring to the end of the sound."""
    return mix(n, *((chime(x, n / RATE - t, **kind), at(t), g) for x, t, g in notes))


@sound(0.4)
def Join(n, rng):
    return tune(n, (("C5", 0, 0.8), ("E5", 0.08, 0.9), ("G5", 0.16, 1)), ring=0.06, bright=0.3)


@sound(0.35, top=5000, fade_out=0.06)
def Leave(n, rng):
    return tune(n, (("G5", 0, 0.9), ("E5", 0.08, 0.8), ("C5", 0.16, 0.7)), ring=0.045, bright=0.1)


@sound(0.46, top=6000)
def DropIn(n, rng):
    # Lasts exactly as long as the fall. The game plays Land when the feet touch down.
    return sine(glide(1760, 440, n, 1.4) * wobble(n, 9, 0.012), RATE) * path(n, (0, 0.5), (0.05, 0.8), (0.42, 0.7), (0.46, 0))


@sound(0.2, top=6000)
def Swap(n, rng):
    flip = breeze(glide(900, 2600, n, 0.7), rng, 0.6) * hump(n, 0.25)
    return mix(n, (flip, 0, 0.9), (chime("G5", 0.13, 0.025, 0.1), at(0.07), 0.8))


@sound(0.2, top=4000)
def NotReady(n, rng):
    # Two soft, falling rubber taps: "not yet". Children will press it a lot, so it never scolds.
    m = at(0.1)
    return mix(n, (thump(m, 330, 260, 0.022), 0, 0.8), (thump(m, 262, 196, 0.028), at(0.085), 1))


@sound(0.6, top=5000, fade_out=0.06)
def Heal(n, rng):
    parts = []
    for i, name in enumerate(("C5", "E5", "G5", "A5", "C6")):
        m = n - at(0.085 * i)
        # Each note scoops up into pitch like a bubble.
        f = note(name) * path(m, (0, 0.7), (0.035, 1), (0.2, 1.01))
        parts.append(((sine(f, RATE) + 0.15 * sine(2 * f, RATE)) * decay(m, RATE, 0.045, 0.008), at(0.085 * i), 1))
    return mix(n, *parts)


@sound(0.4, fade_out=0.08)
def Pickup(n, rng):
    return tune(n, (("E6", 0, 0.8), ("G6", 0.055, 0.8), ("C7", 0.11, 0.7)), ring=0.05, bright=0.12, over=2.76)


@sound(0.6, fade_out=0.1)
def MeterReady(n, rng):
    # Twinkles between two notes, so it is not mistaken for the plain rising run of Pickup.
    twinkle = [(("C7", "G6")[i % 2], 0.12 + 0.065 * i, 0.8 * 0.8 ** i) for i in range(6)]
    return tune(n, [("C6", 0, 0.9), ("G6", 0.06, 0.9)] + twinkle, ring=0.07, bright=0.35, over=2.76)


@sound(0.66, top=7000, fade_out=0.003)
def UltimateStart(n, rng):
    # Stops dead at full level: UltimateFire lands 7 ms later and is the tail.
    f = glide(note("C4"), note("C6"), n, 1.2)
    hum = sum(sine(f * k, RATE) * g for k, g in ((1, 1), (1.5, 0.45), (2, 0.3)))
    # The shake gets faster and shallower, so the very end is the loudest part.
    shake = 1 - path(n, (0, 0.5), (0.66, 0)) * (0.5 + 0.5 * sine(glide(9, 28, n), RATE))
    return (0.5 * hum * shake + 0.8 * breeze(glide(500, 3500, n), rng)) * path(n, (0, 0.1), (0.66, 1)) ** 1.4


@sound(1.4, fade_out=0.25)
def UltimateFire(n, rng):
    boom = thump(n, 220, 58, 0.11, 2) + 0.9 * breeze(glide(1600, 250, n, 0.5), rng, 0.8) * decay(n, RATE, 0.07)
    chord = tune(n, [(x, 0, 1) for x in ("C4", "G4", "C5", "E5", "G5")], ring=0.28, bright=0.3)
    parts = [(boom, 0, 1), (chord, 0, 0.4)]
    for i in range(22):
        name = rng.choice(["C6", "E6", "G6", "A6", "C7", "D7", "E7"])
        parts.append((chime(name, 0.3, 0.04, 0.1, 2.76), at(0.06 + 0.045 * i + rng.uniform(0, 0.02)), 0.4 * 0.94 ** i))
    return squash(mix(n, *parts), 2)


@sound(0.6, top=5000, fade_out=0.08)
def Downed(n, rng):
    f = glide(note("E5"), note("A3"), n, 1.2) * wobble(n, 8, 0.06)
    return sing(f, (600, 400, 1), (1300, 400, 0.3)) * path(n, (0, 0), (0.02, 1), (0.35, 0.8), (0.6, 0))


@sound(0.6)
def Revived(n, rng):
    whoop = sine(glide(note("G4"), note("G5"), at(0.24)), RATE) * hump(at(0.24), 0.7)
    song = tune(n, (("G4", 0, 0.8), ("C5", 0.08, 0.85), ("E5", 0.16, 0.9), ("G5", 0.24, 1), ("C6", 0.24, 0.6)), ring=0.08, bright=0.3)
    return song + 0.3 * mix(n, (whoop, 0, 1))


@sound(0.5, top=6500, fade_out=0.05)
def WaveStart(n, rng):
    parts = []
    for i, t in enumerate((0, 0.09, 0.17, 0.215, 0.26, 0.3)):
        parts += [(tap(rng, 1500 + 120 * i), at(t), 0.3 + 0.05 * i), (thump(at(0.1), 260, 150, 0.014), at(t), 0.3 + 0.06 * i)]
    hit = thump(at(0.16), 300, 110, 0.035, 2)
    return mix(n, *parts, (hit, at(0.34), 1), (tap(rng, 2300), at(0.34), 0.5))


@sound(0.6, fade_out=0.08)
def WaveClear(n, rng):
    return tune(n, (("E5", 0, 0.9), ("G5", 0.1, 0.9), ("C6", 0.2, 1), ("C5", 0.2, 0.6), ("E5", 0.2, 0.5)), ring=0.09, bright=0.3)


@sound(0.7, top=5500, fade_out=0.05)
def Go(n, rng):
    def go(seconds, start, end):
        m = at(seconds)
        mouth = glide(900, 480, m, 0.6)
        return np.tanh(sing(glide(start, end, m, 1.5), (mouth, 280, 1), (mouth * 2.2, 350, 0.45))) * hump(m, 0.2, 0.7)
    return mix(n, (go(0.2, note("G4"), note("G4") * 1.03), 0, 0.85), (go(0.42, note("C5"), note("G5")), at(0.26), 1),
               (thump(at(0.1), 240, 120, 0.014), 0, 0.4), (thump(at(0.1), 240, 120, 0.014), at(0.26), 0.4))


@sound(1.2, top=4000, fade_out=0.1)
def Oops(n, rng):
    def womp(seconds, start, end, shake):
        m = at(seconds)
        # The mouth opens and closes once, like a hand over a trumpet.
        mouth = 330 + 550 * hump(m, 0.3, 1.2)
        f = glide(start, end, m, 2) * wobble(m, 6, shake)
        return sing(f, (mouth, 260, 1), (mouth * 2.2, 300, 0.3)) * hump(m, 0.2, 0.7)
    return mix(n, (womp(0.42, note("G3"), note("G3") * 0.97, 0), 0, 0.9), (womp(0.74, note("E3"), note("C3"), 0.02), at(0.46), 1))


@sound(0.12, top=4500)
def Pause(n, rng):
    return mix(n, (chime("C5", 0.12, 0.022, 0.15), 0, 1), (tap(rng, 1500), 0, 0.2),
               (hiss(n, rng, 500, 2500) * decay(n, RATE, 0.008), 0, 0.3))


@sound(0.35, top=6000)
def Page(n, rng):
    # Paper crackles as it bends, then slaps down flat.
    crackle = 0.55 + 1.5 * np.maximum(0, hiss(n, rng, 30, 220))
    turn = breeze(path(n, (0, 1100), (0.2, 2600), (0.35, 900)), rng, 0.6) * crackle * path(n, (0, 0.2), (0.15, 1), (0.24, 0.4), (0.35, 0))
    m = at(0.1)
    slap = breeze(glide(1200, 500, m), rng, 0.8) * decay(m, RATE, 0.018)
    return squash(mix(n, (turn, 0, 1), (slap, at(0.235), 1.1)), 1.5)


@sound(0.35, top=5000)
def Stamp(n, rng):
    m = at(0.09)
    # The little squeak is the rubber peeling off the paper.
    peel = sine(glide(500, 900, m), RATE) * hump(m, 0.6)
    return squash(mix(n, (thump(n, 320, 95, 0.05, 3), 0, 1), (hiss(n, rng, 200, 1800) * decay(n, RATE, 0.018), 0, 1.2),
                      (tap(rng, 1100), 0, 0.5), (peel, at(0.2), 0.05)), 2)


# ---- The opening scene ----

@sound(0.9, top=3200, fade_out=0.3)
def DoorShuts(n, rng):
    latch = mix(at(0.2), (tap(rng, 900), 0, 0.7), (tap(rng, 1400), at(0.05), 0.5))
    room = hiss(n, rng, 70, 420) * decay(n, RATE, 0.16, 0.004)
    return squash(mix(n, (thump(at(0.5), 150, 48, 0.09, 3), 0, 1), (room, 0, 0.6), (hiss(at(0.1), rng, 200, 1500) * decay(at(0.1), RATE, 0.02), 0, 0.7), (latch, at(0.03), 0.6)), 2)


@sound(0.14, top=6000)
def LightSwitch(n, rng):
    return mix(n, (tap(rng, 2600), 0, 0.8), (tap(rng, 1500), at(0.022), 1), (thump(at(0.06), 300, 160, 0.01), at(0.022), 0.5))


@sound(0.10, top=6000)
def ClockTick(n, rng):
    return mix(n, (tap(rng, 3100), 0, 1), (sine(1750, RATE, n) * decay(n, RATE, 0.010, 0.0005), 0, 0.4))


@sound(3.6, top=5200, fade_out=1.0)
def Thunder(n, rng):
    # The crack first, torn like paper, then the roll that goes round the sky.
    m = at(0.5); tear = hiss(m, rng, 500, 5000) * (0.4 + 1.2 * np.maximum(0, hiss(m, rng, 20, 90))) * decay(m, RATE, 0.10, 0.001)
    claps = np.zeros(n)
    for t, g in ((0, 1), (0.16, 0.7), (0.42, 0.85), (0.8, 0.6), (1.25, 0.5), (1.8, 0.35), (2.4, 0.22)):
        i = at(t); k = n - i; claps[i:] += hiss(k, rng, 35, 210) * decay(k, RATE, rng.uniform(0.25, 0.5), 0.02) * g
    return squash(mix(n, (tear, 0, 1.7), (thump(at(1.0), 150, 48, 0.20, 4), at(0.01), 0.8), (claps, 0, 0.6), (hiss(n, rng, 170, 900) * path(n, (0, 0), (0.06, 0.8), (0.4, 0.45), (0.5, 0.7), (1.3, 0.3), (1.5, 0.4), (3.6, 0)), 0, 0.9)), 2)


@sound(2.2, top=900, fade_out=0.8)
def FarThunder(n, rng):
    return hiss(n, rng, 38, 170) * path(n, (0, 0), (0.4, 0.7), (0.7, 0.4), (1.1, 1), (2.2, 0)) * (0.7 + 0.3 * np.sin(2 * np.pi * 7 * secs(n / RATE, RATE)[:n]))


@sound(0.28, top=7000)
def PaperPop(n, rng):
    """Out of the page: a bit of tearing, and a cork."""
    m = at(0.10); tear = breeze(glide(1500, 3600, m), rng, 0.6) * (0.4 + 1.3 * np.maximum(0, hiss(m, rng, 50, 260))) * hump(m, 0.8)
    k = at(0.12); pop = sine(glide(260, 900, k, 0.5), RATE) * decay(k, RATE, 0.022, 0.001)
    return mix(n, (tear, 0, 0.7), (pop, at(0.085), 1), (tap(rng, 1500), at(0.085), 0.4))


@sound(0.9, top=8500, fade_out=0.2)
def Shimmer(n, rng):
    """The pencil when it is free."""
    parts = [(chime(k, 0.45, 0.10, 0.35, 2.76), at(0.055 * i + rng.uniform(0, 0.02)), 0.5 + 0.06 * i) for i, k in enumerate(("E6", "G6", "B6", "D7", "E7", "G7"))]
    return mix(n, *parts)


@sound(1.2, top=6000, fade_out=0.35)
def Snatch(n, rng):
    """And when it is not any more: the same sparkle turned over and pulled down into the dark."""
    parts = [(chime(k, 0.3, 0.07, 0.3, 2.76), at(0.045 * i), 0.4) for i, k in enumerate(("G7", "D#7", "B6", "F#6", "C6"))]
    m = at(0.95); f = glide(420, 62, m, 0.6) * wobble(m, 11, 0.03)
    growl = np.tanh(2.5 * (sine(f, RATE) + 0.6 * sine(f * 1.414, RATE))) * path(m, (0, 0), (0.04, 1), (0.4, 0.7), (0.95, 0))
    return squash(mix(n, *parts, (growl, at(0.12), 0.9), (thump(at(0.3), 200, 50, 0.08, 3), at(0.12), 0.9)), 1.6)


@sound(1.15, top=4800, fade_out=0.08)
def WizardLaugh(n, rng):
    # Heh, heh, heh, heh, HAH. Through the nose, mostly.
    parts = []
    for i, (t, d, f) in enumerate(((0, 0.13, 208), (0.17, 0.13, 200), (0.34, 0.13, 214), (0.51, 0.13, 196), (0.70, 0.36, 262))):
        m = at(d); mouth = glide(620 if i < 4 else 560, 520 if i < 4 else 900, m); p = f * path(m, (0, 1.12), (d, 0.86)) * wobble(m, 27, 0.03)
        voice = np.tanh(1.4 * sing(p, (mouth, 210, 1), (mouth * 2.6, 300, 0.7), (2700, 350, 0.35))) + 0.25 * hiss(m, rng, 700, 2600)
        parts.append((voice * hump(m, 0.22, 0.7), at(t), 0.8 if i < 4 else 1))
    return mix(n, *parts)


@sound(0.5, top=2200, fade_out=0.1)
def BigGrowl(n, rng):
    f = path(n, (0, 105), (0.2, 88), (0.5, 72)) * wobble(n, 23, 0.06)
    return np.tanh(1.6 * sing(f, (420, 260, 1), (900, 330, 0.4))) * hump(n, 0.25, 0.7)


@sound(0.8, top=3000, fade_out=0.2)
def Rattle(n, rng):
    """Pencils in a case that is being run away with."""
    parts = [(tap(rng, rng.uniform(1100, 2300)), at(t), rng.uniform(0.4, 1)) for t in np.sort(rng.uniform(0, 0.74, 22))]
    return mix(n, *parts)


if __name__ == "__main__":
    for name in sys.argv[1:] or SOUNDS:
        print(save("Sfx", name, build(name), RATE))
