#!/usr/bin/env python3
"""Takes all the photographs of the level, and looks after Blender while it does.

    python3 Tools/Art/diorama/photograph.py                 everything
    python3 Tools/Art/diorama/photograph.py Desk Block03    only parts whose names start like this, or "SunMap"

Blender's graphics code sometimes crashes while it starts up, or hands back a picture that is nearly black. Neither is worth
anybody's attention: whatever is missing or looks wrong is simply taken again, up to four times. Two Blenders share the work,
because half of it is not done by the graphics card. They start apart from each other, since it is starting at the same moment
that makes them crash; PCF_BLENDERS=1 runs only one. The window about Blender having quit can be dismissed.
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LEVEL = HERE.parents[2] / "Assets/_Project/Art/Diorama/Level"
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
TRIES, BATCH = 4, 7
BLENDERS, APART = int(os.environ.get("PCF_BLENDERS", 2)), 12  # How many at once, and the seconds between two starts.
_door, _last = threading.Lock(), [0.0]


def blender(*args):
    """Runs level.py and passes on what it finishes. Returns the names of finished parts and whether Blender survived."""
    done = []
    with _door:
        time.sleep(max(0, _last[0] + APART - time.time()))
        _last[0] = time.time()
    p = subprocess.Popen([BLENDER, "-b", "--factory-startup", "-P", str(HERE / "level.py"), "--", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        m = re.search(r"\b(?:SOLID|CARD|SUN|PART) ?(\w*)", line)
        if m and not line.startswith("Traceback"):
            done.append(m.group(1))
            print("   " + line.strip(), flush=True)
        elif re.search(r"Error|Traceback|line \d+, in", line):
            print("   " + line.rstrip(), flush=True)
    return done, p.wait() == 0


def looks_wrong(name):
    """Nearly black, or one flat colour: the graphics card gave up halfway."""
    for end in (".jpg", ".png"):
        f = LEVEL / (name + end)
        if f.exists():
            a = np.asarray(Image.open(f).convert("RGBA")).reshape(-1, 4)
            a = a[a[:, 3] > 128][:, :3]
            return len(a) == 0 or a.mean() < 30 or a.std() < 4
    return True


def main(names):
    every = [n for n in blender("--list")[0] if n]
    if not every:
        sys.exit("level.py could not even list its parts; see the error above.")
    wanted = [n for n in every if not names or any(n.startswith(w) for w in names)]
    for turn in range(TRIES):
        if not wanted:
            break
        if turn:
            print("Taking %d again: %s" % (len(wanted), " ".join(wanted)), flush=True)

        def take(group):
            start = time.time()
            done, fine = blender("--only", *group)
            missing = [n for n in group if n not in done or looks_wrong(n)]
            print("%d of %d in %.0f s%s" % (len(group) - len(missing), len(group), time.time() - start, "" if fine else ", Blender crashed"), flush=True)
            return missing
        # Neighbours stay together, because they share a room that takes a while to build.
        groups = [wanted[i:i + BATCH] for i in range(0, len(wanted), BATCH)]
        with ThreadPoolExecutor(1 if turn == TRIES - 1 else BLENDERS) as pool:
            wanted = [n for missing in pool.map(take, groups) for n in missing]
    if not names or "SunMap" in names:
        if not any(blender("--sun")[1] for _ in range(TRIES)):
            wanted.append("SunMap")
    blender("--index")
    if wanted:
        sys.exit("Could not photograph: " + " ".join(wanted))


if __name__ == "__main__":
    main(sys.argv[1:])
