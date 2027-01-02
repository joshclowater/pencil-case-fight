using PencilCase.Game.Config;
using PencilCase.Game.Input;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>
    /// The screen between the title and the run: a leaning panel for every player, where they join and choose a hero.
    /// What the buttons do is decided in GameSim; this only draws it.
    /// </summary>
    public sealed class PickerView
    {
        // The same numbers as in Tools/Art/draw_picker.py, which draws the panels.
        private const float Wide = 400f, High = 760f, Lean = 130f, Room = 30f;
        private const float Step = 448f, Stagger = 22f, HeroSize = 306f, HeroAt = 486f, Bottom = 204f, Size = 0.95f;
        private static readonly Vector2 Middle = new Vector2(0.5f, 0.5f), Corner = Vector2.zero;
        private static readonly string[] StatNames = { "Speed", "Power", "Reach" };

        private sealed class Panel
        {
            public RectTransform Root, Hero, Left, Right, Stamp;
            public GameObject Empty, Filled;
            public Image Rim, Back, Base, Frame, Sketch, Face;
            public Hint Choose, Undo;
            public Text Name, Note;
            public readonly Image[] Stars = new Image[9];
            public float Age, Pop, Jolt, StampAge;
            public int Side = 1;
            public bool WasHere, WasReady;
        }

        /// <summary>A button, or a key for those on the keyboard, and what it does.</summary>
        private sealed class Hint { public Image Button, Key; public Text KeyName, Does; }

        private readonly GameConfig _config;
        private readonly ArtSet _art;
        private readonly Font _font;
        private readonly RectTransform _screen, _canvas, _board, _heading, _start, _startLine;
        private readonly Image _shade;
        private readonly Text _keys, _toStart;
        private readonly Panel[] _panels = new Panel[GameSim.MaxPlayers];
        private float _in, _startIn;

        public PickerView(RectTransform canvas, GameConfig config, Font font)
        {
            _config = config; _art = config.art; _font = _art.letters != null ? _art.letters : font; _canvas = canvas;
            _screen = HudView.Rect(canvas, "Choose", Vector2.zero, Middle, Vector2.zero);
            _screen.anchorMin = Vector2.zero; _screen.anchorMax = Vector2.one; _screen.offsetMin = _screen.offsetMax = Vector2.zero;
            _shade = HudView.Img(_screen, "Shade", _art.square, Color.clear, Vector2.zero, Middle, Vector2.zero);
            _shade.rectTransform.anchorMin = Vector2.zero; _shade.rectTransform.anchorMax = Vector2.one;
            _board = HudView.Rect(_screen, "Board", Vector2.zero, Middle, new Vector2(1920, 1080));
            for (var i = 0; i < _panels.Length; i++) _panels[i] = Build(i);

            // "Choose your character!", drawn like the logo.
            _heading = HudView.Img(_board, "Heading", _art.pickHeading, Color.white, Vector2.zero, new Vector2(0.5f, 1f), Fit(_art.pickHeading, 1000f)).rectTransform;

            var size = new Vector2(552, 136);
            _start = HudView.Rect(_board, "Start", Vector2.zero, new Vector2(0.5f, 0f), size);
            HudView.Img(_start, "Card", _art.pickStart, Color.white, Vector2.zero, Middle, size);
            _startLine = HudView.Rect(_start, "Line", Vector2.zero, Middle, size);
            Txt(_startLine, "Press", "Press", 50, new Vector2(-150, 0), Middle, new Vector2(160, 60), TextAnchor.MiddleRight, HudView.Ink);
            HudView.Img(_startLine, "A", _art.buttonA, Color.white, new Vector2(-28, 0), Middle, new Vector2(66, 66));
            _toStart = Txt(_startLine, "To start", "to start!", 50, new Vector2(132, 0), Middle, new Vector2(230, 60), TextAnchor.MiddleLeft, HudView.Ink);
            _keys = Txt(_start, "Keys", "", 24, new Vector2(0, -28), Middle, new Vector2(500, 26), TextAnchor.MiddleCenter, new Color(0.45f, 0.38f, 0.32f));
            _screen.gameObject.SetActive(false);
        }

        /// <summary>A point in a panel, counted from its lower left corner and leaning along with it.</summary>
        private static Vector2 At(float x, float up) => new Vector2(Room + x + up / High * Lean, Room + up);

        private Text Txt(RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 anchor, Vector2 box, TextAnchor align, Color color) =>
            HudView.Txt(_font, parent, name, text, size, pos, anchor, box, align, color);

        /// <summary>Text around a point in a panel.</summary>
        private Text Words(RectTransform parent, string name, int size, Vector2 at, Vector2 box, TextAnchor align, Color color, string text = "")
        {
            var t = Txt(parent, name, text, size, at, Corner, box, align, color);
            t.rectTransform.pivot = new Vector2(align == TextAnchor.MiddleLeft ? 0f : 0.5f, 0.5f);
            return t;
        }

        private static Vector2 Fit(Sprite sprite, float width) => new Vector2(width, width * sprite.rect.height / sprite.rect.width);

        private static Image Picture(RectTransform parent, string name, Sprite sprite, Color color, Vector2 at, Vector2 size)
        {
            var i = HudView.Img(parent, name, sprite, color, at, Corner, size);
            i.rectTransform.pivot = Middle;
            return i;
        }

        private Panel Build(int i)
        {
            var mine = _config.playerColors[i]; var full = new Vector2(Wide + Lean + 2 * Room, High + 2 * Room);
            var p = new Panel { Root = HudView.Rect(_board, "Panel " + (i + 1), Vector2.zero, Corner, full) };
            p.Root.localScale = Vector3.one * Size;
            p.Rim = HudView.Img(p.Root, "Rim", _art.pickRim, Color.white, Vector2.zero, Corner, full);
            p.Back = HudView.Img(p.Root, "Paper", _art.pickPanel, Color.white, Vector2.zero, Corner, full);
            p.Base = HudView.Img(p.Root, "Base", _art.pickBase, mine, Vector2.zero, Corner, full);
            p.Frame = HudView.Img(p.Root, "Frame", _art.pickFrame, Color.white, Vector2.zero, Corner, full);
            p.Sketch = HudView.Img(p.Root, "Sketch", _art.pickSketch, Color.Lerp(mine, Color.white, 0.25f), Vector2.zero, Corner, full);

            var empty = HudView.Rect(p.Root, "Empty", Vector2.zero, Corner, full); p.Empty = empty.gameObject;
            var pale = new Color(1f, 0.98f, 0.92f);
            Words(empty, "Player", 66, At(Wide / 2, 560), new Vector2(360, 70), TextAnchor.MiddleCenter, Color.Lerp(mine, Color.white, 0.25f), "P" + (i + 1));
            Words(empty, "Press", 50, At(Wide / 2, 470), new Vector2(360, 60), TextAnchor.MiddleCenter, pale, "Press");
            Picture(empty, "A", _art.buttonA, Color.white, At(Wide / 2, 388), new Vector2(92, 92));
            Words(empty, "To join", 50, At(Wide / 2, 306), new Vector2(360, 60), TextAnchor.MiddleCenter, pale, "to join");
            Words(empty, "Keys", 28, At(Wide / 2, 238), new Vector2(340, 70), TextAnchor.MiddleCenter, Color.Lerp(pale, HudView.Ink, 0.25f), "or Space / .\non the keyboard");

            var filled = HudView.Rect(p.Root, "Filled", Vector2.zero, Corner, full); p.Filled = filled.gameObject;
            Words(filled, "Player", 48, At(Wide / 2, 712), new Vector2(360, 50), TextAnchor.MiddleCenter, Dark(mine), "P" + (i + 1));
            p.Name = Words(filled, "Name", 41, At(Wide / 2, 666), new Vector2(380, 46), TextAnchor.MiddleCenter, HudView.Ink);
            p.Face = Picture(filled, "Hero", null, Color.white, At(Wide / 2, HeroAt), new Vector2(HeroSize, HeroSize));
            p.Face.preserveAspect = true; p.Hero = p.Face.rectTransform;
            p.Left = Picture(filled, "Left", _art.pickArrow, Color.white, At(0, HeroAt), new Vector2(104, 104)).rectTransform;
            p.Right = Picture(filled, "Right", _art.pickArrow, Color.white, At(Wide, HeroAt), new Vector2(104, 104)).rectTransform;
            p.Left.localScale = new Vector3(-1f, 1f, 1f);
            p.Note = Words(filled, "Note", 38, At(Wide / 2, 378), new Vector2(390, 50), TextAnchor.MiddleCenter, HudView.Ink);
            HudView.Outlined(p.Note);
            var stamp = Fit(_art.pickReady, 384f);
            p.Stamp = Picture(filled, "Ready", _art.pickReadyRim, Color.white, At(Wide / 2, 358), stamp).rectTransform;
            HudView.Img(p.Stamp, "Letters", _art.pickReady, mine, Vector2.zero, Middle, stamp);

            for (var row = 0; row < StatNames.Length; row++)
            {
                var up = 236 - row * 54;
                Words(filled, StatNames[row], 41, At(38, up), new Vector2(150, 48), TextAnchor.MiddleLeft, Color.white, StatNames[row]);
                for (var n = 0; n < 3; n++) p.Stars[row * 3 + n] = Picture(filled, "Star", _art.pickStars[n], Color.white, At(206 + n * 62, up + 2), new Vector2(66, 66));
            }
            p.Choose = BuildHint(filled, "Choose", _art.buttonA);
            p.Undo = BuildHint(filled, "Undo", _art.buttonB);
            return p;
        }

        private Hint BuildHint(RectTransform parent, string name, Sprite button) => new Hint
        {
            Button = Picture(parent, name + " Button", button, Color.white, Vector2.zero, new Vector2(50, 50)),
            Key = Picture(parent, name + " Key", _art.pickKey, Color.white, Vector2.zero, new Vector2(72, 72)),
            KeyName = Words(parent, name + " Key Name", 28, Vector2.zero, new Vector2(100, 44), TextAnchor.MiddleCenter, HudView.Ink),
            Does = Words(parent, name, 28, Vector2.zero, new Vector2(150, 44), TextAnchor.MiddleLeft, Color.white)
        };

        /// <summary>A null key means a controller.</summary>
        private void Show(Hint h, float x, string key, string does, bool on = true)
        {
            h.Button.enabled = on && key == null; h.Key.enabled = h.KeyName.enabled = on && key != null; h.Does.enabled = on;
            var word = key != null && key.Length > 1; var wide = key == null ? 50f : word ? 94f : 44f;
            h.Key.sprite = word ? _art.pickKeyWide : _art.pickKey;
            h.Button.rectTransform.anchoredPosition = h.Key.rectTransform.anchoredPosition = h.KeyName.rectTransform.anchoredPosition = At(x + wide / 2, 44);
            h.Key.rectTransform.sizeDelta = new Vector2(word ? 122 : 72, 72); // With the room around the drawing.
            h.KeyName.text = key; h.Does.text = does;
            h.KeyName.fontSize = ControlsTable.KeySize(key, word ? 23 : 28);
            h.KeyName.rectTransform.anchoredPosition += new Vector2(0, ControlsTable.KeyLift(key));
            h.Does.rectTransform.anchoredPosition = At(x + wide + 8, 44);
        }

        private static Color Dark(Color c) { c = Color.Lerp(c, HudView.Ink, 0.25f); c.a = 1f; return c; }

        /// <summary>Call after every tick.</summary>
        public void OnEvents(GameSim sim)
        {
            if (sim.Phase != GamePhase.Select) return;
            foreach (var e in sim.Events)
            {
                if (e.Type == SimEventType.Browsed) { _panels[e.Id - 1].Pop = 1f; _panels[e.Id - 1].Side = (int)e.Value; }
                else if (e.Type == SimEventType.HeroTaken) _panels[e.Id - 1].Jolt = 1f;
            }
        }

        public void Render(GameSim sim, InputHub input)
        {
            var on = sim.Phase == GamePhase.Select; var dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
            _in = Mathf.MoveTowards(_in, on ? 1f : 0f, dt * (on ? 1.6f : 2.6f));
            _screen.gameObject.SetActive(_in > 0f);
            if (_in <= 0f) { _startIn = 0f; foreach (var p in _panels) { p.WasHere = p.WasReady = false; } return; }

            _board.localScale = Vector3.one * Mathf.Min(1f, _canvas.rect.height / 1080f); // Very wide screens are not tall enough otherwise.
            _shade.color = new Color(0.13f, 0.11f, 0.17f, 0.55f * _in);
            _heading.anchoredPosition = new Vector2(0, 4 + 400f * Away(_in));
            for (var i = 0; i < _panels.Length; i++) Render(_panels[i], sim, sim.Slots[i], input.Scheme(i), on, dt);

            var go = on && sim.AllReady;
            _startIn = Mathf.MoveTowards(_startIn, go ? 1f : 0f, dt * 5f);
            _start.anchoredPosition = new Vector2(0, 5 - 190f * Away(_startIn));
            _start.localScale = Vector3.one * (1f + Mathf.Sin(Time.unscaledTime * 5f) * 0.03f);
            _start.gameObject.SetActive(_startIn > 0f); // It would show under the board on tall screens.
            if (!go) return;
            HudView.Write(_toStart, sim.MapNext ? "for the map!" : "to start!", 50);
            _keys.text = Keys(input);
            var alone = _keys.text == ""; // The second line is only for keyboards.
            _startLine.anchoredPosition = new Vector2(-18, alone ? 0f : 13f);
            _startLine.localScale = Vector3.one * (alone ? 1f : 0.85f);
        }

        /// <summary>1 is all the way off the screen, 0 in place.</summary>
        private static float Away(float shown) { var k = 1f - shown; return k * k; }

        internal static string Keys(InputHub input)
        {
            bool left = false, right = false;
            for (var i = 0; i < GameSim.MaxPlayers; i++) { left |= input.Scheme(i) == InputHub.LeftScheme; right |= input.Scheme(i) == InputHub.RightScheme; }
            return left && right ? "or Space / . on the keyboard" : right ? "or . on the keyboard" : left ? "or Space on the keyboard" : "";
        }

        private void Render(Panel p, GameSim sim, PlayerSlot s, string scheme, bool on, float dt)
        {
            var t = Time.unscaledTime; var mine = _config.playerColors[s.Index];
            // One after another on the way in, all together on the way out.
            var shown = on ? Mathf.Clamp01(_in * 1.75f - s.Index * 0.25f) : _in;
            p.Jolt = Mathf.MoveTowards(p.Jolt, 0f, dt * 3f);
            p.Root.anchoredPosition = new Vector2(
                960f - (Step * 3f + (Wide + Lean) * Size) / 2f - Room * Size + s.Index * Step + Mathf.Sin(t * 60f) * 12f * p.Jolt,
                Bottom - Room * Size + (s.Index % 2 == 0 ? Stagger : -Stagger) - 1000f * Away(shown));

            if (!on) return; // Leaves the way it was.
            p.Empty.SetActive(!s.Occupied); p.Filled.SetActive(s.Occupied);
            p.Rim.enabled = p.Base.enabled = p.Frame.enabled = s.Occupied; p.Sketch.enabled = !s.Occupied;
            p.Back.color = s.Occupied ? Color.Lerp(mine, Color.white, s.Ready ? 0.45f : 0.72f) : new Color(0.16f, 0.14f, 0.20f, 0.78f);
            if (!s.Occupied) { p.WasHere = p.WasReady = false; return; }

            if (!p.WasHere) { p.WasHere = true; p.Pop = 1f; }
            if (s.Ready && !p.WasReady) p.StampAge = 0f;
            p.WasReady = s.Ready; p.StampAge += dt;
            p.Pop = Mathf.MoveTowards(p.Pop, 0f, dt * 5f);

            var hero = _config.heroes[s.HeroIndex];
            p.Name.text = hero.displayName; p.Face.sprite = hero.sprite;
            p.Face.color = s.Away ? new Color(0.45f, 0.45f, 0.52f, 0.75f) : Color.white;
            p.Note.text = s.Away ? "Controller lost" : "";

            // A new hero slides in from the side the stick was pushed to. Ready ones hop for joy.
            var hop = s.Ready ? Mathf.Abs(Mathf.Sin(p.StampAge * 6f)) * 34f * Mathf.Exp(-p.StampAge * 1.1f) : 0f;
            var breathe = Mathf.Sin(t * 2.6f + s.Index) * 0.012f;
            p.Hero.anchoredPosition = At(Wide / 2, HeroAt) + new Vector2(p.Side * 70f * p.Pop * p.Pop, hop);
            p.Hero.localScale = new Vector3(1f - breathe, 1f + breathe, 1f) * (1f - 0.25f * p.Pop);

            var arrows = !s.Ready && !s.Away && sim.CanChangeHero(s); var nudge = Mathf.Sin(t * 5f) * 5f;
            p.Left.gameObject.SetActive(arrows); p.Right.gameObject.SetActive(arrows);
            p.Left.anchoredPosition = At(0, HeroAt) - new Vector2(nudge + (p.Side < 0 ? 16f * p.Pop : 0f), 0);
            p.Right.anchoredPosition = At(Wide, HeroAt) + new Vector2(nudge + (p.Side > 0 ? 16f * p.Pop : 0f), 0);

            p.Stamp.gameObject.SetActive(s.Ready && !s.Away);
            p.Stamp.localRotation = Quaternion.Euler(0, 0, 9f);
            p.Stamp.localScale = Vector3.one * Mathf.Lerp(2.2f, 1f, Mathf.Clamp01(p.StampAge * 7f));

            for (var row = 0; row < StatNames.Length; row++)
            {
                var stars = Stars(row == 0 ? (hero.moveSpeed + hero.attackSpeed) / 2f : row == 1 ? hero.attackPower : hero.attackRange);
                for (var n = 0; n < 3; n++)
                {
                    p.Stars[row * 3 + n].sprite = n < stars ? _art.pickStars[n] : _art.pickStarsEmpty[n];
                    p.Stars[row * 3 + n].color = new Color(1f, 1f, 1f, n < stars ? 1f : 0.5f);
                }
            }

            var left = scheme == InputHub.LeftScheme; var right = scheme == InputHub.RightScheme;
            Show(p.Choose, 20, left ? "Space" : right ? "." : null, "Select", !s.Ready && !s.Away);
            Show(p.Undo, 230, left ? "H" : right ? "M" : null, s.Ready ? "Change" : sim.MapNext ? "Map" : "Leave", !s.Away);
        }

        /// <summary>One star is below the baseline, two are on it, three above. Every hero has strong and weak sides, never a best one.</summary>
        private static int Stars(float value) => value < 0.98f ? 1 : value > 1.04f ? 3 : 2;
    }
}
