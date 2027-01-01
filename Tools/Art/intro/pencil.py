"""The magic pencil of the opening scene, as a model that is lit while the game runs. Its point is the origin and it lies along +X.

    blender -b --factory-startup -P Tools/Art/intro/pencil.py
"""
import sys
from pathlib import Path

from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "diorama"))
import kit  # noqa: E402
import real  # noqa: E402

LONG, THIN = 2.48, 0.78  # Units of 5 cm, and how much slimmer it is than the other pencils on the desk. The same as the one in the photograph of the hand.


def stub(color="#eda21c", tip="#3a3036"):
    out = real.pencil(color, LONG / THIN, tip, metal=1)
    r = real.size("pencil")[1] / 2 * 0.87
    out = kit.move(out, (-LONG / THIN / 2, 0, -r))
    for o in out: o.matrix_world = Matrix.Diagonal((THIN, THIN, THIN, 1)) @ o.matrix_world
    return kit.move(out, turn=180)


if __name__ == "__main__":
    kit.reset(3)
    kit.export("MagicPencil", stub(), 512, ground=False)
    print("SOLID MagicPencil", flush=True)
