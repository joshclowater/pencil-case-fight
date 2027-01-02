"""What more than one zone of the cafeteria is made of. Runs inside Blender, on top of real.py. One unit is five centimetres."""
import kit
from hall_fountain import brushed  # Stainless steel, brushed along X, Y or Z. Every steel counter of the level is made of it.
from kit import Mat
from real import cached

STEEL = "#bdb9b0"  # Brushed steel in warm light: brushed(STEEL, along="X", rough=0.3)
RED, CREAM = "#c8322f", "#f6f0e4"  # The checkered paper of trays and mats.
# Cafeteria trays of hard plastic, from the bottom of a stack to the top, over and over.
PASTELS = {"mint": "#a9d3bd", "peach": "#eebba6", "blue": "#a9c4de", "pink": "#ecb5bd", "cream": "#efe3c4"}
WALL = {"cream": "#efe0b9", "yellow": "#e3bd66", "tile": "#ece2cb", "grout": "#cdbf9f"}


@cached
def tray_plastic(name):
    """Melamine: hard, a little shiny, with fine scratches from a thousand forks."""
    color = PASTELS[name]
    m = Mat("Tray" + name, color, "Satin", 0.34).mottle(0.025, 2.5)
    m.b.inputs["Subsurface Weight"].default_value = 0.05
    m.b.inputs["Subsurface Radius"].default_value = (0.05, 0.04, 0.04)
    return m.bump(m.noise((1, 9, 1), 22, 3, 0.7), 0.03, 0.003)


@cached
def checker_paper(cell=0.24, diagonal=True):
    """Waxed paper with the red lines of a paper food tray: a net of thin and thick red lines on white, 1.2 cm wide, in object coordinates of X and Y.

    For a tray this is the print on its sides. The mat on the counter has plain squares instead: see checker_squares.
    """
    import math
    m = Mat("CheckerPaper%.2f%d" % (cell, diagonal), CREAM, "Satin", 0.42)
    c, p = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeMapping")
    p.inputs["Rotation"].default_value = (0, 0, math.radians(45 if diagonal else 0))
    p.inputs["Scale"].default_value = (1 / cell,) * 3
    m.link(c.outputs["UV"], p.inputs["Vector"])
    s = m.node("ShaderNodeSeparateXYZ")
    m.link(p.outputs["Vector"], s.inputs[0])
    both = None
    for axis in (0, 1):
        ping = m.node("ShaderNodeMath", operation="PINGPONG")
        ping.inputs[1].default_value = 0.5
        m.link(s.outputs[axis], ping.inputs[0])
        line = m.node("ShaderNodeMath", operation="LESS_THAN")
        line.inputs[1].default_value = 0.13
        m.link(ping.outputs[0], line.inputs[0])
        if both is None:
            both = line.outputs[0]
        else:
            add = m.node("ShaderNodeMath", operation="MAXIMUM")
            m.link(both, add.inputs[0]); m.link(line.outputs[0], add.inputs[1])
            both = add.outputs[0]
    mix = m.node("ShaderNodeMix", data_type="RGBA")
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*kit.srgb(CREAM), 1), (*kit.srgb(RED), 1)
    m.link(both, mix.inputs[0])
    m.paint(mix.outputs[2])
    return m.bump(m.noise((1, 1, 1), 50, 4, 0.6), 0.05, 0.003)


@cached
def checker_squares(cell=0.5):
    """Paper printed with red and white squares, in object coordinates of X and Y. cell: how wide one square is."""
    m = Mat("CheckerSquares%.2f" % cell, CREAM, "Matte", 0.62)
    c, t = m.node("ShaderNodeTexCoord"), m.node("ShaderNodeTexChecker")
    flat = m.node("ShaderNodeMapping")
    flat.inputs["Scale"].default_value = (1, 1, 0)  # Or a mat on Z = 0 would flicker between two layers of cubes.
    flat.inputs["Location"].default_value = (0, 0, 0.25)
    m.link(c.outputs["Object"], flat.inputs["Vector"])
    t.inputs["Scale"].default_value = 1 / cell
    t.inputs["Color1"].default_value, t.inputs["Color2"].default_value = (*kit.srgb(RED), 1), (*kit.srgb(CREAM), 1)
    m.link(flat.outputs["Vector"], t.inputs["Vector"])
    m.paint(t.outputs["Color"])
    return m.bump(m.noise((1, 1, 1), 50, 4, 0.6), 0.06, 0.003)
