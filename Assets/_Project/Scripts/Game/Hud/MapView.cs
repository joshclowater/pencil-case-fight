using System;
using PencilCase.Game.Config;
using PencilCase.Game.Input;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>
    /// The map of the school between two levels: a child's drawing on a desk, with the heroes standing on it. A place nobody has reached is a pencil
    /// outline under a scribble. Winning brings the treasure home, draws the path on and colours the next place in. Below it an index card says what is
    /// known about the place, with a photograph that grows into the level itself. What the buttons do is decided in GameSim; this only draws it.
    /// </summary>
    public sealed class MapView
    {
        // The same numbers as in Tools/Art/draw_map.py, which draws the sheet.
        private static readonly Vector2 Sheet = new Vector2(2560, 1200), Room = new Vector2(440, 350), Tower = new Vector2(315, 25), Next = new Vector2(525, 0); // The sheet for three levels, and the tower and the next place from the last one.
        private const float Ends = 775f; // Where the tower is on that sheet. Every further level makes the sheet longer.
        private const float Foot = -268f; // Where everybody stands, from the middle of a place.

        // When the news is told, in seconds. All of it fits into MapOpenTicks.
        private const float HomeFrom = 0.30f, HomeAt = 0.60f, PathFrom = 0.80f, PathTo = 1.45f, FleeFrom = 1.30f, FleeTo = 1.75f, ColourFrom = 1.55f, ColourTo = 2.65f, WalkFrom = 2.15f, CardFrom = 2.60f;
        private const float GrowFrom = 0.64f, FadeTime = 0.30f, AwayTime = 0.28f, StepEvery = 46f; // GrowFrom is a share of MapGoTicks.
        private static readonly Vector2 Middle = new Vector2(0.5f, 0.5f);
        private static readonly Color Ink = HudView.Ink, Pale = new Color(0.45f, 0.38f, 0.32f);

        private sealed class Place
        {
            public Image Picture, Scribble, Spot, Treasure;
            public Material Wax;
            public float Shake, Blink;
        }

        private sealed class Path { public Image[] Pencil, Wax; public int Drawn; }

        private sealed class Pawn
        {
            public RectTransform Root, Sticker; public Image Hero; public Text Name;
            public float Hop, In, Side = 1f; public bool WasHere;
        }

        private readonly GameConfig _config;
        private readonly ArtSet _art;
        private readonly MapSet _map;
        private readonly Font _font;
        private readonly RectTransform _canvas, _screen, _board, _card, _heading, _arrow, _left, _right, _crayon, _tower, _play, _playLine, _back, _backLine, _join, _treasure, _photo, _boss;
        private readonly GameObject _wood;
        private readonly Image _veil, _photoPicture, _frame, _bossPicture, _treasurePicture, _headingPicture, _button, _big;
        private readonly Text _place, _name, _goal, _press, _does, _keys, _backKeys, _joinText, _note;
        private readonly Pawn[] _pawns = new Pawn[GameSim.MaxPlayers];
        private Place[] _places = new Place[0];
        private Vector2[] _built = new Vector2[0];
        private Path[] _paths = new Path[0];
        private RectTransform _ground, _things;
        private readonly RectTransform _world;
        private RectTransform _sign;
        private float _pan, _signShake;
        private float _age, _in, _at, _flip = 1f, _towerShake, _bump, _bumpSide, _picked, _fade, _cheer;
        private int _shown = -1, _told;
        private bool _on, _won, _pick;

        /// <summary>Plays a sound. Set by GameRunner.</summary>
        public Action<Cue, float, float> Sound { private get; set; }

        public MapView(RectTransform canvas, GameConfig config, Font font)
        {
            _config = config; _art = config.art; _map = config.art.map; _canvas = canvas; _font = _art.letters != null ? _art.letters : font;
            _screen = Whole(HudView.Rect(canvas, "Map", Vector2.zero, Middle, Vector2.zero));
            _wood = Whole(HudView.Img(_screen, "Wood", _art.square, new Color(0.55f, 0.36f, 0.18f), Vector2.zero, Middle, Vector2.zero).rectTransform).gameObject; // Only very narrow windows are higher than the desk.
            _board = HudView.Rect(_screen, "Board", Vector2.zero, Middle, new Vector2(1920, 1080));
            _world = HudView.Rect(_board, "World", Vector2.zero, Middle, Vector2.zero);
            _ground = HudView.Rect(_world, "Ground", Vector2.zero, Middle, Vector2.zero);
            _tower = HudView.Img(_world, "Tower", _map.scribble, Color.white, Vector2.zero, Middle, new Vector2(210, 175)).rectTransform;
            _things = HudView.Rect(_world, "Things", Vector2.zero, Middle, Vector2.zero);

            _left = Arrow("Left", 78f, Color.white); _right = Arrow("Right", 78f, Color.white); _left.localScale = new Vector3(-1f, 1f, 1f);
            for (var i = _pawns.Length - 1; i >= 0; i--) _pawns[i] = BuildPawn(i); // They look to the right, so the one on the left is in front and covers a tail instead of a face.
            _arrow = Arrow("Here", 74f, new Color(1f, 0.62f, 0.55f)); _arrow.localRotation = Quaternion.Euler(0, 0, -90f);
            _crayon = HudView.Img(_board, "Crayon", _map.crayon, Color.white, Vector2.zero, Middle, new Vector2(250, 250)).rectTransform; _crayon.pivot = new Vector2(0.1f, 0.1f);

            _headingPicture = HudView.Img(_board, "Heading", _map.heading, Color.white, Vector2.zero, Middle, Vector2.zero); _heading = _headingPicture.rectTransform;

            _card = HudView.Rect(_board, "Card", Vector2.zero, Middle, new Vector2(1240, 330));
            HudView.Img(_card, "Paper", _map.card, Color.white, Vector2.zero, Middle, new Vector2(1240, 330));
            _place = Left("Place", 38, new Vector2(-560, 109), new Vector2(740, 46), new Color(0.24f, 0.44f, 0.72f));
            _name = Left("Name", 74, new Vector2(-560, 34), new Vector2(770, 90), Ink);
            _treasurePicture = HudView.Img(_card, "Treasure", null, Color.white, new Vector2(-478, -76), Middle, new Vector2(176, 102)); _treasure = _treasurePicture.rectTransform;
            _goal = Left("Goal", 36, new Vector2(-372, -74), new Vector2(590, 92), Ink);
            _photo = HudView.Rect(_card, "Photo", new Vector2(398, 24), Middle, new Vector2(440, 300)); _photo.localRotation = Quaternion.Euler(0, 0, 2.2f);
            _photoPicture = HudView.Img(_photo, "Picture", null, Color.white, new Vector2(0, 10), Middle, new Vector2(394, 223));
            _frame = HudView.Img(_photo, "Frame", _map.frame, Color.white, Vector2.zero, Middle, new Vector2(440, 300));
            _bossPicture = HudView.Img(_card, "Boss", null, Color.white, new Vector2(566, -34), Middle, new Vector2(236, 236)); _bossPicture.preserveAspect = true; _boss = _bossPicture.rectTransform;

            _play = HudView.Rect(_board, "Play", Vector2.zero, Middle, new Vector2(520, 104));
            HudView.Img(_play, "Card", _art.startCard, Color.white, Vector2.zero, Middle, new Vector2(520, 110));
            _playLine = HudView.Rect(_play, "Line", Vector2.zero, Middle, new Vector2(520, 104));
            _press = Txt(_playLine, "Press", "", 46, new Vector2(-152, 0), new Vector2(180, 60), TextAnchor.MiddleRight, Ink);
            _button = HudView.Img(_playLine, "A", _art.buttonA, Color.white, new Vector2(-25, 0), Middle, new Vector2(62, 62));
            _does = Txt(_playLine, "To play", "", 46, new Vector2(128, 0), new Vector2(230, 60), TextAnchor.MiddleLeft, Ink);
            _keys = Txt(_play, "Keys", "", 24, new Vector2(0, -27), new Vector2(480, 28), TextAnchor.MiddleCenter, Pale);

            _back = HudView.Rect(_board, "Heroes", new Vector2(560, -490), Middle, new Vector2(400, 60));
            _backLine = HudView.Rect(_back, "Line", Vector2.zero, Middle, new Vector2(400, 60));
            HudView.Img(_backLine, "B", _art.buttonB, Color.white, new Vector2(-150, 0), Middle, new Vector2(52, 52));
            HudView.Outlined(Txt(_backLine, "Does", "Change heroes", 32, new Vector2(18, 0), new Vector2(270, 50), TextAnchor.MiddleLeft, Ink));
            _backKeys = Txt(_back, "Keys", "", 24, new Vector2(0, -24), new Vector2(400, 28), TextAnchor.MiddleCenter, Ink); HudView.Outlined(_backKeys);
            _join = HudView.Rect(_board, "Join", new Vector2(-560, -490), Middle, new Vector2(300, 60));
            _joinText = Txt(_join, "Who", "", 32, new Vector2(-96, 0), new Vector2(80, 50), TextAnchor.MiddleRight, Ink); HudView.Outlined(_joinText);
            HudView.Img(_join, "A", _art.buttonA, Color.white, new Vector2(-22, 0), Middle, new Vector2(48, 48));
            HudView.Outlined(Txt(_join, "To join", "to join", 32, new Vector2(84, 0), new Vector2(150, 50), TextAnchor.MiddleLeft, Ink));

            _note = Txt(_board, "Note", "", 30, new Vector2(-560, -490), new Vector2(480, 50), TextAnchor.MiddleCenter, Ink); HudView.Outlined(_note);
            _crayon.SetAsLastSibling(); // A real crayon, held over the paper.

            // The photograph once more, for when it grows until it is the level.
            _big = HudView.Img(_screen, "Level", null, Color.white, Vector2.zero, Middle, Vector2.zero);
            _veil = HudView.Img(_screen, "Veil", _art.square, Color.clear, Vector2.zero, Middle, Vector2.zero); Whole(_veil.rectTransform);
            _screen.gameObject.SetActive(false);
        }

        // ---- Building ----

        private static RectTransform Whole(RectTransform r) { r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = Vector2.zero; return r; }

        private RectTransform Arrow(string name, float size, Color color) => HudView.Img(_world, name, _art.pickArrow, color, Vector2.zero, Middle, new Vector2(size, size)).rectTransform;

        private Text Txt(RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 box, TextAnchor align, Color color) => HudView.Txt(_font, parent, name, text, size, pos, Middle, box, align, color);

        /// <summary>Words on the card that begin at this point.</summary>
        private Text Left(string name, int size, Vector2 at, Vector2 box, Color color)
        {
            var t = Txt(_card, name, "", size, at, box, TextAnchor.MiddleLeft, color); t.rectTransform.pivot = new Vector2(0f, 0.5f); t.rectTransform.anchoredPosition = at;
            return t;
        }

        private Pawn BuildPawn(int i)
        {
            var p = new Pawn { Root = HudView.Rect(_world, "P" + (i + 1), Vector2.zero, Middle, Vector2.zero) };
            p.Hero = HudView.Img(p.Root, "Hero", null, Color.white, Vector2.zero, Middle, new Vector2(150, 142)); p.Hero.preserveAspect = true;
            p.Sticker = p.Hero.rectTransform; p.Sticker.pivot = new Vector2(0.5f, 0.05f);
            p.Name = Txt(p.Root, "Name", "P" + (i + 1), 30, new Vector2(0, -20), new Vector2(80, 34), TextAnchor.MiddleCenter, Color.Lerp(_config.playerColors[i], Ink, 0.25f)); HudView.Outlined(p.Name);
            return p;
        }

        /// <summary>Whether the places are where the levels say. They may be changed in the Inspector at any moment.</summary>
        private bool Fits(GameSim sim)
        {
            if (_built.Length != sim.Content.Levels.Length) return false;
            for (var i = 0; i < _built.Length; i++) if (_built[i] != At(sim, i)) return false;
            return true;
        }

        /// <summary>One place for every level, and the path between them.</summary>
        private void Build(GameSim sim)
        {
            _built = new Vector2[sim.Content.Levels.Length]; for (var i = 0; i < _built.Length; i++) _built[i] = At(sim, i);
            foreach (var p in _places) UnityEngine.Object.Destroy(p.Wax);
            foreach (var parent in new[] { _ground, _things }) for (var i = parent.childCount - 1; i >= 0; i--) UnityEngine.Object.Destroy(parent.GetChild(i).gameObject);
            var levels = sim.Content.Levels; _places = new Place[levels.Length]; _paths = new Path[levels.Length];
            HudView.Img(_ground, "Sheet", _map.sheet, Color.white, new Vector2(More(sim) / 2f, 0), Middle, Sheet + new Vector2(More(sim), 0)); // A picture that is still too short is stretched.
            for (var i = 0; i < levels.Length; i++) _paths[i] = BuildPath(sim, i);
            _sign = null;
            if (Soon)
            {
                foreach (var step in BuildPath(sim, levels.Length).Wax) step.enabled = false; // On to the tower, only in pencil.
                HudView.Img(_things, "Scribble", _map.scribble, Color.white, At(sim, levels.Length) + new Vector2(0, 30), Middle, new Vector2(330, 275));
                _sign = HudView.Img(_things, "Coming Soon", _map.sign, Color.white, Vector2.zero, Middle, new Vector2(396, 396f * _map.sign.rect.height / _map.sign.rect.width)).rectTransform;
            }
            for (var i = 0; i < levels.Length; i++)
            {
                var at = At(sim, i); var p = _places[i] = new Place { Wax = new Material(_map.colouring) };
                p.Spot = HudView.Img(_ground, "Spot", _map.spot, Color.white, Stand(sim, i), Middle, new Vector2(190, 68));
                p.Picture = HudView.Img(_ground, "Place " + (i + 1), ArtSet.Pick(_map.places, i), Color.white, at, Middle, Room); p.Picture.material = p.Wax; p.Picture.enabled = p.Picture.sprite != null;
                p.Scribble = HudView.Img(_things, "Scribble", _map.scribble, Color.white, at, Middle, new Vector2(330, 275));
                p.Treasure = HudView.Img(_things, "Treasure", ArtSet.Pick(_map.treasures, i), Color.white, at + new Vector2(150, -112), Middle, new Vector2(176, 102));
            }
        }

        /// <summary>Whether a sign says that more is coming. It stands where the next level will be, and nobody gets past it.</summary>
        private bool Soon => _map.sign != null;

        /// <summary>Where a level is. After the last one comes the sign, if there is one, and then the tower.</summary>
        private Vector2 At(GameSim sim, int level)
        {
            var levels = sim.Content.Levels; if (level < levels.Length) return new Vector2(levels[level].MapX, levels[level].MapY);
            var last = new Vector2(levels[levels.Length - 1].MapX, levels[levels.Length - 1].MapY);
            return !Soon ? last + Tower : level == levels.Length ? last + Next : last + Next + Tower;
        }

        /// <summary>How much longer the sheet is than for three levels, and so how far the view can move along it.</summary>
        private float More(GameSim sim) => Mathf.Max(0f, TowerOf(sim).x - Ends);
        private Vector2 TowerOf(GameSim sim) => At(sim, sim.Content.Levels.Length + 1);
        private Vector2 Stand(GameSim sim, int level) => At(sim, level) + new Vector2(0, Foot);

        /// <summary>A point between two places. It wanders, because it was drawn by hand.</summary>
        private Vector2 Along(GameSim sim, float at)
        {
            var from = Mathf.Clamp(Mathf.FloorToInt(at), 0, sim.Content.Levels.Length); var t = Mathf.Clamp01(at - from);
            Vector2 a = Stand(sim, from), b = Stand(sim, from + 1);
            return Vector2.Lerp(a, b, t) + new Vector2(0, (Mathf.Sin(t * Mathf.PI) * 20f + Mathf.Sin(t * Mathf.PI * 2f) * 15f) * (from % 2 == 0 ? -1f : 1f));
        }

        private Path BuildPath(GameSim sim, int from)
        {
            var n = Mathf.Max(3, Mathf.RoundToInt((Stand(sim, from + 1) - Stand(sim, from)).magnitude / StepEvery)); var p = new Path { Pencil = new Image[n], Wax = new Image[n] };
            for (var i = 0; i < n; i++)
            {
                Vector2 a = Along(sim, from + i / (float)n), b = Along(sim, from + (i + 0.99f) / n); var turn = Quaternion.Euler(0, 0, Mathf.Atan2(b.y - a.y, b.x - a.x) * Mathf.Rad2Deg);
                p.Pencil[i] = HudView.Img(_ground, "Pencil", _map.stepPencil, Color.white, (a + b) / 2f, Middle, new Vector2(54, 27)); p.Pencil[i].rectTransform.localRotation = turn;
                p.Wax[i] = HudView.Img(_ground, "Step", _map.step, Color.white, (a + b) / 2f, Middle, new Vector2(58, 29)); p.Wax[i].rectTransform.localRotation = turn;
            }
            return p;
        }

        // ---- What happens ----

        private void Play(Cue cue, Vector2 at, float pitch = 1f) => Sound?.Invoke(cue, Mathf.Clamp((at.x + _world.anchoredPosition.x) / 960f, -1f, 1f) * 0.4f, pitch);

        /// <summary>Call after every tick.</summary>
        public void OnEvents(GameSim sim)
        {
            foreach (var e in sim.Events)
            {
                if (e.Type == SimEventType.Joined && sim.Phase == GamePhase.Map) _pawns[e.Id - 1].In = 0f;
                if (e.Type < SimEventType.MapMoved || e.Type > SimEventType.MapHop) continue;
                var pawn = _pawns[e.Id - 1]; var level = (int)e.Value;
                switch (e.Type)
                {
                    case SimEventType.MapMoved: Play(Cue.Whoosh, At(sim, level), 1.15f); break;
                    case SimEventType.MapPicked: _cheer = 1f; pawn.Hop = 1.6f; Play(Cue.Go, At(sim, level)); Play(Cue.Stamp, At(sim, level)); break;
                    case SimEventType.MapUnpicked: pawn.Hop = 1f; Play(Cue.Page, At(sim, level), 0.8f); break;
                    case SimEventType.MapHop: if (pawn.Hop <= 0.3f) { pawn.Hop = 1f; Play(Cue.Hop, pawn.Root.anchoredPosition, 1.2f); } break;
                    case SimEventType.MapClosed:
                        _bump = 1f; _bumpSide = level > sim.MapLevel ? 1f : -1f; Play(Cue.Bonk, At(sim, sim.MapLevel), 1.2f);
                        if (level >= sim.Content.Levels.Length && Soon) { _signShake = 1f; Play(Cue.Clank, At(sim, level), 0.8f); } else if (level >= sim.Content.Levels.Length) { _towerShake = 1f; Play(Cue.Giggle, TowerOf(sim)); } else if (level >= 0 && level < _places.Length) { _places[level].Shake = 1f; Play(Cue.Scrawl, At(sim, level), 1.3f); }
                        break;
                }
            }
        }

        private void Begin(GameSim sim)
        {
            foreach (var p in _places) p.Blink = p.Shake = 0f;
            _age = 0f; _told = 0; _picked = _fade = _cheer = _bump = 0f; _shown = -1; _flip = 1f; _won = sim.MapWon >= 0;
            _at = _won ? sim.LevelIndex : sim.MapLevel; _pan = Look(sim); _bossPicture.transform.localScale = Vector3.one;
            foreach (var p in _pawns) { p.WasHere = false; p.Hop = 0f; }
            Play(Cue.Page, Vector2.zero);
        }

        public void Render(GameSim sim, InputHub input)
        {
            var on = sim.Phase == GamePhase.Map; var dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
            if (on && !Fits(sim)) Build(sim);
            if (on && !_on) Begin(sim);
            if (_on && !on) _fade = 0f;
            _on = on;
            if (!on) { Leave(sim, dt); return; }
            _screen.gameObject.SetActive(true); _board.gameObject.SetActive(true); _wood.SetActive(true); _in = 1f; _pick = sim.MapPicked;
            // The news follow the clock of the rules, so that nobody can pick before it has been told.
            _age = _won ? Mathf.Max(_age, sim.PhaseTicks / 60f) : _age + dt;
            var t = Time.unscaledTime; var settle = 1f - Mathf.Clamp01(_age / 0.35f); settle *= settle * settle;
            // A little smaller on very wide screens and a little larger on high ones, where the desk would end before the screen does. While the news is told
            // there is no card yet, so the map comes closer.
            var high = _canvas.rect.height; var fit = high < 1080f ? Mathf.Max(high / 1080f, high > 780f ? 1920f / Sheet.x : 0f) : Mathf.Clamp(high / Sheet.y, 1f, 1.06f); var near = _won ? 1f - Mathf.SmoothStep(0f, 1f, Part(_age, CardFrom - 0.35f, CardFrom + 0.25f)) : 0f;
            var size = fit * (1f + 0.13f * near); _board.anchoredPosition = new Vector2(0, -near * Mathf.Clamp((Sheet.y * size - high) / 2f, 0f, 130f));
            _board.localScale = Vector3.one * (size * (1f + 0.07f * settle));
            _board.localRotation = Quaternion.Euler(0, 0, 1.2f * settle);
            _veil.color = new Color(0.10f, 0.07f, 0.14f, 0.87f * (1f - Mathf.Clamp01(_age / 0.25f))); // As dark as the scores were.

            _pan = Mathf.Lerp(_pan, Look(sim), 1f - Mathf.Exp(-dt * 7f)); _world.anchoredPosition = new Vector2(-_pan, 0);

            Tell(sim);
            RenderPlaces(sim, t, dt);
            RenderPawns(sim, t, dt);
            RenderCard(sim, dt);
            RenderHints(sim, input, t);
            RenderGrowing(sim, dt);
        }

        /// <summary>The sounds of the news, each at its moment.</summary>
        private void Tell(GameSim sim)
        {
            if (!_won) return;
            bool Now(int step, float at) { if (_told != step || _age < at) return false; _told++; return true; }
            if (Now(0, HomeAt)) { Play(Cue.Stamp, At(sim, sim.MapWon)); _cheer = 1f; }
            if (sim.MapOpens < 0) { if (Now(1, PathFrom)) { _towerShake = 1f; if (AllWon(sim)) Play(Cue.WaveClear, Vector2.zero); } return; }
            if (Now(1, FleeFrom)) Play(Cue.Jiggle, At(sim, sim.MapOpens), 1.2f);
            if (Now(2, ColourFrom)) Play(Cue.Scrawl, At(sim, sim.MapOpens));
            if (Now(3, ColourTo)) Play(Cue.Shimmer, At(sim, sim.MapOpens));
        }

        private static bool AllWon(GameSim sim)
        {
            for (var i = 0; i < sim.Content.Levels.Length; i++) if (!sim.IsWon(i)) return false;
            return true;
        }

        /// <summary>
        /// The middle of the view: it goes along the sheet with the heroes, and stops where the sheet ends. While a new place is coloured in, it looks
        /// halfway there. Three levels fit on one screen, so then it stands still.
        /// </summary>
        private float Look(GameSim sim)
        {
            var x = Along(sim, _at).x; if (_won && _age >= PathFrom && !sim.MapReady) x = (x + Stand(sim, sim.MapOpens >= 0 ? sim.MapOpens : sim.LevelIndex).x) / 2f;
            return Mathf.Clamp(x, 0f, More(sim));
        }

        private static float Part(float age, float from, float to) => Mathf.Clamp01((age - from) / (to - from));

        private void RenderPlaces(GameSim sim, float t, float dt)
        {
            _crayon.gameObject.SetActive(false);
            for (var i = 0; i < _places.Length; i++)
            {
                var p = _places[i]; var at = At(sim, i); var news = _won && i == sim.MapOpens; var open = i <= sim.Reached;
                p.Shake = Mathf.MoveTowards(p.Shake, 0f, dt * 2f);

                var done = !open ? 0f : news ? Part(_age, ColourFrom, ColourTo) : 1f;
                p.Wax.SetFloat("_Done", done); if (p.Picture.sprite != null) p.Picture.enabled = done > 0f;
                if (news && done > 0f && done < 1f) MoveCrayon(at, done, p.Wax);

                // The scribble curls up and runs home to the one who made it.
                var flee = !open ? 0f : news ? Part(_age, FleeFrom, FleeTo) : 1f; var gone = flee * flee;
                p.Scribble.enabled = flee < 1f;
                p.Scribble.rectTransform.anchoredPosition = Vector2.Lerp(at, TowerOf(sim), gone) + new Vector2(Mathf.Sin(t * 50f) * 14f * p.Shake, Mathf.Sin(flee * Mathf.PI) * 120f);
                p.Scribble.rectTransform.localScale = Vector3.one * (Mathf.Lerp(1f, 0.25f, Mathf.Sqrt(flee)) * (1f + 0.015f * Mathf.Sin(t * 2f + i) + 0.10f * p.Shake));
                p.Scribble.rectTransform.localRotation = Quaternion.Euler(0, 0, Mathf.Round(t * 3f) % 2 * 2.5f - gone * 500f);
                if (news && flee >= 1f && p.Blink <= 0f) { p.Blink = 1f; _towerShake = 1f; }
                if (!news) p.Blink = 0f;

                var home = !sim.IsWon(i) ? 0f : _won && i == sim.MapWon ? Part(_age, HomeFrom, HomeAt) : 1f; var fell = _won && i == sim.MapWon ? _age - HomeAt : 9f;
                p.Treasure.enabled = home > 0f && p.Treasure.sprite != null;
                p.Treasure.rectTransform.localScale = Vector3.one * (Mathf.Lerp(3.2f, 1f, home * home) + (fell > 0f ? Mathf.Exp(-fell * 7f) * Mathf.Sin(fell * 34f) * 0.10f : 0f));
                p.Treasure.rectTransform.localRotation = Quaternion.Euler(0, 0, -7f + 26f * (1f - home));
                p.Treasure.color = new Color(1f, 1f, 1f, Mathf.Clamp01(home * 4f));

                var mine = Mathf.Clamp01(1.3f - Mathf.Abs(_at - i) * 2.4f);
                p.Spot.enabled = open && done > 0f; p.Spot.rectTransform.sizeDelta = new Vector2(Mathf.Lerp(104f, 150f + 100f * Mathf.Max(0, sim.OccupiedCount - 1), mine), Mathf.Lerp(40f, 74f, mine)) * Mathf.Clamp01(done * 3f);

                RenderPath(_paths[i], i < sim.Reached ? _won && i + 1 == sim.MapOpens ? Part(_age, PathFrom, PathTo) : 1f : 0f, Stand(sim, i));
            }
            _signShake = Mathf.MoveTowards(_signShake, 0f, dt * 1.6f);
            if (_sign != null)
            {
                // It stands on the path. Whoever runs into it makes it wobble on its feet.
                _sign.pivot = new Vector2(0.5f, 0f); _sign.anchoredPosition = Stand(sim, _places.Length) + new Vector2(0, -34f);
                _sign.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 24f) * 7f * _signShake * _signShake); _sign.localScale = Vector3.one * (1f + 0.05f * _signShake);
            }
            _towerShake = Mathf.MoveTowards(_towerShake, 0f, dt * 1.4f);
            _tower.anchoredPosition = TowerOf(sim) + new Vector2(Mathf.Sin(t * 46f) * 15f * _towerShake, -6f); _tower.localScale = Vector3.one * (1f + 0.025f * Mathf.Sin(t * 1.7f) + 0.16f * _towerShake);
            _tower.localRotation = Quaternion.Euler(0, 0, Mathf.Round(t * 3f) % 2 * 2.5f);
        }

        private void RenderPath(Path p, float drawn, Vector2 from)
        {
            var n = Mathf.RoundToInt(drawn * p.Wax.Length);
            if (n > p.Drawn && drawn < 1f && n % 2 == 0) Play(Cue.Stroke, from);
            p.Drawn = n;
            for (var i = 0; i < p.Wax.Length; i++) { p.Wax[i].enabled = i < n; p.Pencil[i].enabled = i >= n; }
        }

        /// <summary>Its point is where the colouring has got to. The same strokes as in Colouring.shader.</summary>
        private void MoveCrayon(Vector2 at, float done, Material wax)
        {
            float rows = wax.GetFloat("_Rows"), slant = wax.GetFloat("_Slant"), row = Mathf.Min(rows - 1f, Mathf.Floor(done * rows)), along = done * rows - row;
            var y = (int)row % 2 == 0 ? along : 1f - along; var x = (row + 0.6f) / rows * (1f + slant) - slant * y;
            _crayon.gameObject.SetActive(true);
            _crayon.anchoredPosition = at + _world.anchoredPosition + new Vector2((Mathf.Clamp(x, -0.05f, 1.05f) - 0.5f) * Room.x, (y - 0.5f) * Room.y);
            _crayon.localRotation = Quaternion.Euler(0, 0, (y - 0.5f) * 10f);
        }

        // ---- The heroes ----

        private void RenderPawns(GameSim sim, float t, float dt)
        {
            var goal = _won && _age < WalkFrom ? sim.LevelIndex : (float)sim.MapLevel; var before = _at;
            _at = Mathf.MoveTowards(_at, goal, dt * Mathf.Max(_won && !sim.MapReady ? 1.5f : 3.4f, Mathf.Abs(goal - _at) * 4f));
            var walking = Mathf.Abs(_at - goal) > 0.001f; var side = goal > before ? 1f : goal < before ? -1f : 0f;
            _bump = Mathf.MoveTowards(_bump, 0f, dt * 3.2f); _cheer = Mathf.MoveTowards(_cheer, 0f, dt * 1.1f);

            var here = Along(sim, _at) + new Vector2(Mathf.Sin(_bump * Mathf.PI) * (_signShake > 0f ? 90f : 34f) * _bumpSide, 0f); var n = sim.OccupiedCount; var k = 0;
            foreach (var s in sim.Slots)
            {
                var p = _pawns[s.Index]; p.Root.gameObject.SetActive(s.Occupied);
                if (!s.Occupied) { p.WasHere = false; continue; }
                if (!p.WasHere) { p.WasHere = true; p.In = sim.PhaseTicks > 5 ? 0f : 1f; p.Root.anchoredPosition = here + Seat(k, n); p.Side = 1f; }
                p.In = Mathf.MoveTowards(p.In, 1f, dt * 3.5f); p.Hop = Mathf.MoveTowards(p.Hop, 0f, dt * 3f);
                // One behind the other on the path, and next to each other once they are there.
                var spot = walking ? Along(sim, Mathf.Clamp(_at - side * (side > 0f ? n - 1 - k : k) * 0.07f, Mathf.Min(before, 0f), _places.Length)) + Seat(k, n) * 0.75f : here + Seat(k, n);
                p.Root.anchoredPosition = Vector2.Lerp(p.Root.anchoredPosition, spot, 1f - Mathf.Exp(-dt * (walking ? 26f : 16f)));
                var hero = _config.heroes[s.HeroIndex]; p.Hero.sprite = hero.sticker != null ? hero.sticker : hero.sprite; p.Hero.color = s.Away ? new Color(0.45f, 0.45f, 0.52f, 0.75f) : Color.white;
                p.Name.text = "P" + (s.Index + 1);

                if (side != 0f) p.Side = side; else if (!walking) p.Side = 1f;
                var jump = walking ? Mathf.Abs(Mathf.Sin(t * 13f + k * 0.9f)) * 34f : Mathf.Abs(Mathf.Sin(t * 11f + k * 0.8f)) * 46f * _cheer;
                jump += Mathf.Sin(Mathf.Clamp01(p.Hop) * Mathf.PI) * 46f * Mathf.Max(1f, p.Hop) + 420f * (1f - p.In) * (1f - p.In);
                var breathe = Mathf.Sin(t * 2.6f + k) * 0.014f;
                p.Sticker.anchoredPosition = new Vector2(0, -6f + jump);
                p.Sticker.localScale = new Vector3(-p.Side * (1f - breathe), 1f + breathe, 1f); // They are drawn looking to the left.
                p.Sticker.localRotation = Quaternion.Euler(0, 0, walking ? Mathf.Sin(t * 13f + k) * 7f : 0f);
                k++;
            }

            var ready = sim.MapReady && !sim.MapPicked; var stand = here; var wide = 64f + Apart(n) * 0.5f * n;
            _arrow.gameObject.SetActive(ready && !walking); _arrow.anchoredPosition = At(sim, sim.MapLevel) + new Vector2(0, 187f + Mathf.Abs(Mathf.Sin(t * 3.4f)) * 11f);
            var nudge = Mathf.Sin(t * 5f) * 5f;
            _left.gameObject.SetActive(ready && !walking && sim.MapLevel > 0); _left.anchoredPosition = stand + new Vector2(-wide - nudge, 44f);
            _right.gameObject.SetActive(ready && !walking && sim.MapLevel < sim.Reached); _right.anchoredPosition = stand + new Vector2(wide + nudge, 44f);
        }

        private static float Apart(int n) => n > 2 ? 102f : 94f;
        private static Vector2 Seat(int k, int n) => new Vector2((k - (n - 1) * 0.5f) * Apart(n), k % 2 == 0 ? 0f : -9f);

        // ---- The card and the words ----

        private void RenderCard(GameSim sim, float dt)
        {
            var from = _won ? CardFrom : 0.12f; var x = Mathf.Clamp01((_age - from) / 0.40f) - 1f; var up = 1f + 2.1f * x * x * x + 1.1f * x * x; // A little too far and back.
            if (_shown != sim.MapLevel)
            {
                // It turns over, and what is on it changes when nobody can see it.
                _flip = _shown < 0 ? 1f : Mathf.MoveTowards(_flip, -1f, dt * 14f);
                if (_shown < 0 || _flip <= 0f) { if (_shown >= 0) Play(Cue.Page, new Vector2(0, 0), 1.2f); _shown = sim.MapLevel; _flip = Mathf.Abs(_flip); Write(sim); }
            }
            else _flip = Mathf.MoveTowards(_flip, 1f, dt * 9f);
            _card.gameObject.SetActive(_age >= from);
            _card.anchoredPosition = new Vector2(0, -306f - 460f * (1f - up)); _card.localRotation = Quaternion.Euler(0, 0, -0.5f); _card.localScale = new Vector3(1f, Mathf.Max(0.02f, _flip), 1f);

            var t = Time.unscaledTime; var all = AllWon(sim) && (!_won || _age > PathFrom);
            var heading = all ? _map.headingAll : _map.heading; _headingPicture.sprite = heading;
            if (heading != null) _heading.sizeDelta = new Vector2(128f * heading.rect.width / heading.rect.height, 128f);
            var late = all && _won ? _age - PathFrom : 9f;
            _heading.anchoredPosition = new Vector2(0, 458f + Mathf.Sin(t * 1.6f) * 3f); _heading.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 1.1f) * 0.7f);
            _heading.localScale = Vector3.one * (1f + 0.5f * Mathf.Exp(-late * 9f));
        }

        private void Write(GameSim sim)
        {
            var i = sim.MapLevel; var level = sim.Content.Levels[i]; var won = sim.IsWon(i);
            _place.text = "Level " + (i + 1) + (string.IsNullOrEmpty(level.Place) ? "" : ": " + level.Place);
            HudView.Write(_name, level.Name, 74);
            _goal.text = won ? "You got it back!\nPlay it again?" : level.Goal;
            _treasurePicture.sprite = ArtSet.Pick(won ? _map.treasures : _map.missing, i); _treasurePicture.enabled = _treasurePicture.sprite != null;
            _bossPicture.sprite = ArtSet.Pick(won ? _map.bosses : _map.mysteries, i); _bossPicture.enabled = _bossPicture.sprite != null;
            _photoPicture.sprite = _big.sprite = ArtSet.Pick(_map.photos, i); _photoPicture.color = _photoPicture.sprite != null ? Color.white : new Color(0.78f, 0.84f, 0.88f);
        }

        private void RenderHints(GameSim sim, InputHub input, float t)
        {
            var show = sim.MapReady; var free = -1; bool left = false, right = false; string note = null;
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) { if (free < 0) free = s.Index; continue; }
                left |= input.Scheme(s.Index) == InputHub.LeftScheme; right |= input.Scheme(s.Index) == InputHub.RightScheme;
                if (s.StartHeld > sim.Tuning.StartTapTicks) note = "P" + (s.Index + 1) + ": keep holding to leave..."; else if (s.Away) note = note ?? "P" + (s.Index + 1) + ": controller lost, press A";
            }
            var back = left && right ? "or H / M on the keyboard" : right ? "or M on the keyboard" : left ? "or H on the keyboard" : "";
            _note.gameObject.SetActive(note != null); _note.text = note;
            _play.gameObject.SetActive(show); _back.gameObject.SetActive(show && !sim.MapPicked); _join.gameObject.SetActive(free >= 0 && note == null && !sim.MapPicked);
            _play.anchoredPosition = new Vector2(0, -488f); _play.localScale = Vector3.one * (1f + Mathf.Sin(t * 4f) * 0.025f);
            _press.text = sim.MapPicked ? "Oops?" : "Press"; _does.text = sim.MapPicked ? "go back!" : sim.IsWon(sim.MapLevel) ? "to play!" : "to go!"; _button.sprite = sim.MapPicked ? _art.buttonB : _art.buttonA;
            _keys.text = sim.MapPicked ? back : PickerView.Keys(input);
            _backKeys.text = back; _backLine.anchoredPosition = new Vector2(0, back == "" ? 0f : 10f);
            var alone = _keys.text == ""; _playLine.anchoredPosition = new Vector2(0, alone ? 0f : 12f); _playLine.localScale = Vector3.one * (alone ? 1f : 0.88f);
            if (free >= 0) _joinText.text = "P" + (free + 1);
        }

        // ---- Into the level ----

        /// <summary>The photograph on the card grows until it fills the screen. It shows the first thing one sees of the level, so there it comes alive.</summary>
        private void RenderGrowing(GameSim sim, float dt)
        {
            _picked = _pick ? sim.MapGoing : Mathf.MoveTowards(_picked, 0f, dt * 4f); // Called off, it shrinks back to where it was.
            var grow = _big.sprite != null ? Mathf.Clamp01((_picked - GrowFrom) / (0.96f - GrowFrom)) : 0f; grow = grow * grow * (3f - 2f * grow);
            _big.enabled = grow > 0f; _big.color = Color.white; _photoPicture.enabled = grow <= 0f;
            _boss.anchoredPosition = new Vector2(566f + 700f * grow, -34f + 200f * Mathf.Sin(grow * Mathf.PI)); _boss.localRotation = Quaternion.Euler(0, 0, (_pick ? Mathf.Sin(_picked * 36f) * 4f : 0f) - 200f * grow);
            if (grow <= 0f) return;
            var small = _photoPicture.rectTransform; var full = Full();
            var r = _big.rectTransform; var from = (Vector2)_screen.InverseTransformPoint(small.position);
            r.anchoredPosition = Vector2.Lerp(from, Vector2.zero, grow); r.sizeDelta = Vector2.Lerp(small.rect.size * _board.localScale.x, full, grow); r.localRotation = Quaternion.Euler(0, 0, 1.7f * (1f - grow));
        }

        /// <summary>As large as the photograph has to be to cover the screen.</summary>
        private Vector2 Full()
        {
            var size = _canvas.rect.size; var aspect = _big.sprite.rect.width / _big.sprite.rect.height;
            return size.x / size.y > aspect ? new Vector2(size.x, size.x / aspect) : new Vector2(size.y * aspect, size.y);
        }

        /// <summary>Into a level the photograph fades over the real thing. To the hero screen the whole sheet slides away.</summary>
        private void Leave(GameSim sim, float dt)
        {
            if (_in <= 0f) return;
            _fade += dt; _veil.color = Color.clear;
            if (sim.Phase == GamePhase.Playing && _big.sprite != null && _picked > GrowFrom) // Not after F3, which leads somewhere else.
            {
                _in = 1f - _fade / FadeTime; _board.gameObject.SetActive(false); _wood.SetActive(false); _big.enabled = true;
                _big.rectTransform.anchoredPosition = Vector2.zero; _big.rectTransform.localRotation = Quaternion.identity; _big.rectTransform.sizeDelta = Full(); // Also when the last picture of the map came too early.
                _big.color = new Color(1f, 1f, 1f, Mathf.Clamp01(_in));
            }
            else
            {
                _in = 1f - _fade / AwayTime; var gone = 1f - _in; _big.enabled = false; _wood.SetActive(false);
                _board.anchoredPosition = new Vector2(0, -1400f * gone * gone); _board.localRotation = Quaternion.Euler(0, 0, -5f * gone);
            }
            if (_in > 0f) return;
            _screen.gameObject.SetActive(false); _pick = false; _picked = 0f;
        }
    }
}
