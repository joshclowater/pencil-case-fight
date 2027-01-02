#!/usr/bin/env python3
"""Draws the crayon look of everything around the game: the start card on the title, the players' cards and bars, and the pause cards.

What gets a colour in the game is drawn in white, so the game can tint it.
Needs Python 3 with numpy and Pillow. Takes a few seconds:  python3 Tools/Art/draw_hud.py
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

from crayon import CHARCOAL, Sheet, area, blur, coloured, line, line_mask, shaky, straight, tooth
from draw_picker import ART, BLUE, GREEN, ORANGE, PURPLE, RED, YELLOW, button, cut_out, paper, rounded, words

LOGO = [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE]


def strokes(size, rng, angle, width, low):
    """White paper coloured in with a white crayon: only a little light and dark, for the game to tint."""
    c = coloured(size, (255 * low,) * 3, rng, angle, width, 0.45, 0.6)
    return np.clip(c, 0, 255)


def player_card():
    """Two pictures on top of each other: paper in the player's colour, and the crayon line with the cut-out rim around it."""
    rng = np.random.default_rng(61); k = 2.0; wide, high, room = 456, 144, 14; w, h = int((wide + 2 * room) * k), int((high + 2 * room) * k); size = (h, w)
    a, b, c, d = room * k, room * k, (room + wide) * k, (room + high) * k
    edge = shaky(rounded([(a, b + 2), (c, b), (c - 2, d), (a + 3, d - 2)], 20 * k), rng, 1.5, 70); edge[-1] = edge[0]; inside = area(size, edge)
    Sheet(w, h).put(strokes(size, rng, -38, 13, 0.95), inside).save(ART / "Hud/PlayerCard.png")
    s = cut_out(Sheet(w, h), np.maximum(inside, line_mask(size, edge, 8 * k)), 7 * k, 0.36)
    s.a *= 1 - inside
    s.put(CHARCOAL, line(size, edge + edge[1:10], 8 * k, rng, 2, 1.2)).save(ART / "Hud/PlayerCardEdge.png")


def face():
    """A patch scribbled behind the portrait. It has no outline, and the crayon runs out towards its edges."""
    rng = np.random.default_rng(62); n = 256; size = (n, n)
    edge = shaky(rounded([(18, 20), (238, 14), (240, 236), (14, 240)], 34), rng, 3, 30)
    soft = blur(area(size, edge), 5); wax = np.clip((soft * 1.5 - 0.62 * tooth(size, rng, 1.3)) * 3, 0, 1)
    Sheet(n, n).put(strokes(size, rng, -38, 13, 0.94), wax).save(ART / "Hud/PlayerFace.png")


def bars():
    """Health and super. The game shows less and less of the filling."""
    rng = np.random.default_rng(63); k = 3; w, h = 320 * k, 44 * k; size = (h, w)
    edge = shaky(rounded([(6 * k, 6 * k), (314 * k, 5 * k), (314 * k, 38 * k), (6 * k, 39 * k)], 13 * k), rng, 1.6, 80); edge[-1] = edge[0]; inside = area(size, edge)
    Sheet(w, h).put(coloured(size, (92, 88, 106), rng, 4, 14, 0.35, 0.5), inside).save(ART / "Hud/BarBack.png")
    fill = strokes(size, rng, 3, 13, 0.92); y = np.arange(h)[:, None] / h
    fill = fill * (1 - 0.16 * np.clip((y - 0.55) * 4, 0, 1))[..., None]; shine = line(size, straight((26 * k, 14 * k), (292 * k, 13 * k)), 5 * k, rng, 1, 1.5) * 0.75
    Sheet(w, h).put(fill, inside).put((255, 255, 255), shine * inside).save(ART / "Hud/BarFill.png")
    s = Sheet(w, h).put(CHARCOAL, line(size, edge + edge[1:12], 7 * k, rng, 2, 1.0))
    for n in range(1, 4):  # A nick at every quarter.
        x = 320 * k * n / 4; s.put(CHARCOAL, line(size, straight((x, 8 * k), (x + 2, 15 * k)), 3.4 * k, rng, 1, 0.5) * 0.85)
    s.save(ART / "Hud/BarFrame.png")


def controls_page():
    """The note page, but taller and with more room between its lines. ControlsTable.cs writes on these lines."""
    old = np.asarray(Image.open(ART / "Hud/Page.png").convert("RGBA"), float); w, h = 1300, 810; size = (h, w)
    page = area(size, [(20, 20), (1280, 20), (1280, 780), (20, 780)])
    s = Sheet(w, h).put((40, 30, 20), np.roll(blur(page, 8), 7, 0) * 0.34).put(old[40, 600, :3], page)
    for y in range(122, 780, 52):
        s.put(old[78, 600, :3], area(size, [(20, y - 1), (1280, y - 1), (1280, y + 1), (20, y + 1)]))
    edge = 50 + int(np.argmax(old[300, 50:140, 0] - old[300, 50:140, 1]))
    s.put(old[300, edge, :3], area(size, [(edge, 20), (edge + 3, 20), (edge + 3, 780), (edge, 780)]))
    for tape in ([(69, 2), (254, 46), (240, 105), (56, 59)], [(1056, 45), (1240, 2), (1253, 58), (1070, 98)]):
        s.put((255, 234, 160), area(size, tape) * 0.88)
    s.save(ART / "Hud/ControlsPage.png")


def pause_page():
    """A compact hand-drawn crayon card for the pause menu, matching StartCard, CaptainCard and the other HUD cards."""
    paper("PausePage", 460, 360, (255, 246, 224), 9, 68, k=2.0, rim=10)


def title(name, text, seed):
    front, back = words(text, 120, 25, seed, LOGO, 13)
    back.put(front.rgb, front.a).save(ART / f"Hud/{name}.png")


if __name__ == "__main__":
    jobs = [(title, "CardNobody", "WHERE DID EVERYONE GO?", 75), (title, "CardLost", "CONTROLLER LOST", 74), (title, "CardHelp", "HOW TO PLAY", 72), (title, "CardPaused", "PAUSED", 71), (title, "CardOops", "OOPS!", 73), (title, "CardControls", "CONTROLS", 76),
            (controls_page,), (pause_page,), (player_card,), (face,), (bars,), (button, "ButtonX", (72, 140, 220), (196, 218, 240), [[(46, 36), (84, 95)], [(84, 36), (46, 95)]]),
            (paper, "StartCard", 608, 118, (255, 224, 120), 8, 64), (paper, "CaptainCard", 588, 96, (255, 240, 200), 8, 65), (paper, "ZoneCard", 372, 62, (255, 236, 176), 7, 66), (paper, "LevelCard", 660, 76, (255, 236, 176), 8, 67)]
    with ProcessPoolExecutor(4) as pool:
        for job in [pool.submit(*j) for j in jobs]:
            job.result()
