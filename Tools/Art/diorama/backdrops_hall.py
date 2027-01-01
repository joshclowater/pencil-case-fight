"""The far walls of level 2. The scenes are built by wall(width) of the hall_*.py files and taken like those of backdrops_room.py.

blender -b --factory-startup -P backdrops_hall.py -- Tray                   the finished picture into Backdrops/
blender -b --factory-startup -P backdrops_hall.py -- Tray look.png 24 16    a look: pixels per unit, samples, and if wanted the
                                                                            left and right edge in units
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backdrops_room  # noqa: E402

# Which file, how wide its zone is, and its light: strength and colour of the sun, strength of the sky.
NAMES = {"Tray": ("hall_tray", 50.0, 3.2, "#ffe9c8", 0.6), "Hooks": ("hall_hooks", 32.0, 3.2, "#ffe6c0", 0.66), "Lockers": ("hall_lockers", 42.0, 2.6, "#ffefdc", 0.6),
         "Fountain": ("hall_fountain", 35.0, 2.9, "#fff0dc", 0.66), "Trophy": ("hall_trophy", 41.0, 3.2, "#ffe6c0", 0.6)}

# The left and right edge of the pictures that are not as wide as their zone. They meet where something hides it, see wallFrom in DioramaSetup.cs.
EDGES = {"Tray": (0, 51.5), "Hooks": (1.5, 32), "Lockers": (0, 34), "Fountain": (-8, 35)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name in args[:1] or NAMES:
        file, *how = NAMES[name]
        backdrops_room.SCENES[name] = (__import__(file).wall, *how)
        how = args[1:] or ["final", 64, 80]
        backdrops_room.main(name, *how, *(EDGES.get(name, ()) if len(how) == 3 else ()))
