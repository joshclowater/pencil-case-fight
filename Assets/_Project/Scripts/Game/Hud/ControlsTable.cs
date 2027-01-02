using PencilCase.Game.Config;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>Every control for every device, with pictures of the buttons and keys. Shown on How to Play and from the pause menu.</summary>
    internal static class ControlsTable
    {
        // The page, drawn by Tools/Art/draw_hud.py: how far apart its lines are, and the height of the one under the heads of the columns,
        // from the middle of the page. Everything stands just above a line.
        private const float Row = 52f, First = 231f, Above = 20f;
        private const float High = 36f, Lift = 4f, Gap = 9f;
        private static readonly float[] Columns = { -545f, -210f, 62f, 326f };

        // In braces is a key, in angle brackets a button, and the rest are words.
        private static readonly string[][] Rows =
        {
            new[] { "Move", "Stick or D-pad", "{W} {A} {S} {D}", "Arrows" },
            new[] { "Attack", "<X>", "{F}", "{,}" },
            new[] { "Jump", "<A>", "{Space}", "{.}" },
            new[] { "Special", "<Y>", "{G}", "{/}" },
            new[] { "Block", "<B> or RB", "{H} or left Shift", "{M} or right Shift" },
            new[] { "Dodge", "Block + Move", "Block + Move", "Block + Move" },
            new[] { "Swap character", "LB", "{Q}", "{N}" },
            new[] { "Pause / hold to leave", "Menu", "{Tab}", "{Enter}" }
        };

        private static readonly string[] Tips =
        {
            "Tap up or down, then attack, to launch or sweep enemies",
            "Friend knocked over? Stand next to them to help them up!"
        };

        public static GameObject Build(RectTransform parent, ArtSet art, Font font)
        {
            var middle = new Vector2(0.5f, 0.5f);
            var table = HudView.Rect(parent, "Controls", Vector2.zero, middle, new Vector2(1130, 560));
            var heads = new[] { ("Xbox", new Color(0.25f, 0.56f, 0.22f)), ("Keyboard 1", new Color(0.20f, 0.46f, 0.74f)), ("Keyboard 2", new Color(0.56f, 0.32f, 0.72f)) };
            for (var c = 0; c < heads.Length; c++) Words(table, font, heads[c].Item1, 36, Columns[c + 1], Line(0), heads[c].Item2);
            for (var r = 0; r < Rows.Length; r++)
                for (var c = 0; c < Columns.Length; c++) Cell(table, art, font, Rows[r][c], Columns[c], Line(r + 1));
            for (var i = 0; i < Tips.Length; i++)
            {
                var y = Line(Rows.Length + 1 + i);
                var star = HudView.Img(table, "Star", art.pickStars[i % art.pickStars.Length], Color.white, new Vector2(Columns[0] + 14f, y), middle, new Vector2(34, 34));
                star.rectTransform.pivot = middle;
                Words(table, font, Tips[i], 29, Columns[0] + 40f, y, HudView.Ink);
            }
            return table.gameObject;
        }

        /// <summary>Where to put the middle of something on this line of the page. 0 has the heads of the columns.</summary>
        internal static float Line(int n) => First - Row * n + Above;

        /// <summary>The line under the last tip.</summary>
        internal static float LastLine => Line(Rows.Length + Tips.Length + 1);

        private static void Cell(RectTransform table, ArtSet art, Font font, string what, float x, float y)
        {
            var words = ""; var raised = y + Lift; // Buttons and keys are taller than words, and have to stay clear of the line too.
            foreach (var part in (what + " ").Split(' '))
            {
                var picture = part.Length > 2 && (part[0] == '{' || part[0] == '<');
                if (!picture && part != "") { words += (words == "" ? "" : " ") + part; continue; }
                if (words != "") { x += Words(table, font, words, 29, x, y, HudView.Ink) + Gap; words = ""; }
                if (!picture) continue;
                var name = part.Substring(1, part.Length - 2);
                x += (part[0] == '<' ? Button(table, art, name, x, raised) : Key(table, art, font, name, x, raised)) + Gap;
            }
        }

        private static float Words(RectTransform table, Font font, string text, int size, float x, float y, Color color)
        {
            var t = HudView.Txt(font, table, text, text, size, new Vector2(x, y), new Vector2(0.5f, 0.5f), new Vector2(1100, 44), TextAnchor.MiddleLeft, color);
            t.rectTransform.pivot = new Vector2(0f, 0.5f);
            return t.preferredWidth;
        }

        private static float Button(RectTransform table, ArtSet art, string name, float x, float y)
        {
            var sprite = name == "A" ? art.buttonA : name == "B" ? art.buttonB : name == "X" ? art.buttonX : art.buttonY;
            HudView.Img(table, name, sprite, Color.white, new Vector2(x + High / 2f, y), new Vector2(0.5f, 0.5f), new Vector2(High, High));
            return High;
        }

        private static float Key(RectTransform table, ArtSet art, Font font, string name, float x, float y)
        {
            var word = name.Length > 1; var wide = !word ? 32f : name.Length > 4 ? 98f : 76f; // Long names need some air at both ends.
            HudView.Img(table, name, word ? art.pickKeyWide : art.pickKey, Color.white, new Vector2(x + wide / 2f, y), new Vector2(0.5f, 0.5f), new Vector2(wide + 24f, 54f));
            HudView.Txt(font, table, "Key", name, KeySize(name, 23), new Vector2(x + wide / 2f, y + KeyLift(name)), new Vector2(0.5f, 0.5f), new Vector2(100, 44), TextAnchor.MiddleCenter, HudView.Ink);
            return wide;
        }

        /// <summary>A full stop or comma is so small that it gets lost on its key.</summary>
        internal static int KeySize(string name, int size) => name == "." || name == "," ? size * 2 : size;
        internal static float KeyLift(string name) => name == "." || name == "," ? 9f : 0f;
    }
}
