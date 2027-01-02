"""The far walls of level 3. The scenes are built by wall(width) of the cafe_*.py files and taken like those of backdrops_room.py.

blender -b --factory-startup -P backdrops_cafe.py -- Bench                  the finished picture into Backdrops/
blender -b --factory-startup -P backdrops_cafe.py -- Bench look.png 24 16   a look: pixels per unit, samples, and if wanted the
                                                                            left and right edge in units
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backdrops_room  # noqa: E402

# Which file, how wide its zone is, and its light: strength and colour of the sun, strength of the sky.
NAMES = {"Bench": ("cafe_bench", 88.0, 3.2, "#ffe9c8", 0.62), "Table": ("cafe_bench", 88.0, 3.2, "#ffe9c8", 0.62), "Serving": ("cafe_serving", 40.0, 2.7, "#ffe2b8", 0.6),
         "Belt": ("cafe_belt", 36.0, 3.0, "#ffeccf", 0.64), "Counter": ("cafe_counter", 40.0, 3.0, "#ffe6c0", 0.6)}

# The first two are pieces of one and the same room, which is 88 units wide, so they fit each other exactly.
EDGES = {"Bench": (0, 50), "Table": (50, 88)}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name in args[:1] or NAMES:
        file, *how = NAMES[name]
        backdrops_room.SCENES[name] = (__import__(file).wall, *how)
        how = args[1:] or ["final", 64, 80]
        backdrops_room.main(name, *how, *(EDGES.get(name, ()) if len(how) == 3 else ()))
