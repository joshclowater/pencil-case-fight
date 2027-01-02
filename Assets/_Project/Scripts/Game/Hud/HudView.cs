using System.Text;
using PencilCase.Game.Config;
using PencilCase.Game.Input;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Hud
{
    /// <summary>Builds its own canvas in code, so there is nothing to wire by hand.</summary>
    public sealed class HudView : MonoBehaviour
    {
        internal static readonly Color Ink = new Color(0.20f, 0.19f, 0.24f);

        private sealed class Panel
        {
            public GameObject Filled, Empty;
            public RectTransform Root, Super;
            public float LastHp = 1f, Jolt, SuperJolt, FaceJolt;
            public Image Face, Hp, Meter, Glow, Paper, Edge;
            public Text Name, State;
            public int Hero = -1;
        }

        private GameConfig _config;
        private ArtSet _art;
        private Font _font, _letters;
        private RectTransform _root;
        private readonly Panel[] _panels = new Panel[GameSim.MaxPlayers];
        private readonly Image[] _rings = new Image[GameSim.MaxPlayers];
        private readonly Image[] _ringBacks = new Image[GameSim.MaxPlayers];
        private Text _debug;
        private PickerView _picker;
        private MapView _map;
        private PauseMenuView _pause;
        private RectTransform _go;
        private GameObject _card, _table;
        private RectTransform _boss, _captain, _notch;
        private RectTransform _title, _logoTop, _logoBig, _start, _helpTip, _playersTip;
        private const float StampFrom = 0.75f, StampedAt = 0.97f;
        private float _titleAge, _titleOut = 1f;
        private const float BossWindow = 1552f * 860f / 1724f, BossDown = 6f;
        private Image _bossHp, _bossGlow, _bossFrame, _captainHp;
        private Text _captainName;
        private bool _bossAngry;
        private float _bossJolt;
        /// <summary>A paper card that slides in from the left, stays long enough to be read and leaves again.</summary>
        private sealed class NameCard
        {
            public RectTransform Root; public Text Text; public float Stay, Age;
            private const float Slide = 0.35f;
            public bool Left => Age >= Slide * 2f + Stay;

            public void Render(bool on)
            {
                var show = on && Age > 0f && !Left && Text.text.Length > 0;
                Root.gameObject.SetActive(show);
                if (!show) return;
                var leaving = Age - Slide - Stay; var out01 = leaving > 0f ? leaving / Slide : 1f - Mathf.Min(1f, Age / Slide);
                Root.anchoredPosition = new Vector2(14f - (Root.sizeDelta.x + 40f) * out01 * out01, Root.anchoredPosition.y);
            }
        }

        private NameCard _levelCard, _zoneCard;
        private string _zoneName;
        /// <summary>Every run has a terrain of its own, so a new one means that a level begins. A continue keeps it.</summary>
        private Terrain _place;
        private Image _noticeTitle, _page;
        private Text _noticeBody, _noticeHint;
        private ResultsView _results;
        private readonly StringBuilder _sb = new StringBuilder();

        public bool ShowDebug;
        /// <summary>How to Play, opened from the title screen.</summary>
        public bool ShowHelp;
        /// <summary>"Fight!" has landed on the title screen.</summary>
        public bool TitleStamped => _titleOut <= 0f && _titleAge >= StampedAt;

        /// <summary>The map between two levels.</summary>
        public MapView Map => _map;

        /// <summary>The scores after a level.</summary>
        public ResultsView Results => _results;

        public void Init(GameConfig config)
        {
            _config = config; _art = config.art;
            // Rounded, friendly system fonts, with Unity's built-in one as the last resort.
            _font = PickFont("Arial Rounded MT Bold", "Chalkboard SE", "Segoe UI Black", "Segoe UI") ?? Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            _letters = _art.letters != null ? _art.letters : _font;
            var canvas = gameObject.AddComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = gameObject.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080);
            scaler.matchWidthOrHeight = 0f; // Always 1920 wide, so four panels fit on 16:10 and MacBook screens too.
            _root = (RectTransform)transform;

            for (var i = 0; i < _panels.Length; i++) _panels[i] = BuildPanel(i);
            for (var i = 0; i < _rings.Length; i++)
            {
                _ringBacks[i] = Img(_root, "Ring Back", _art.playerRing, new Color(0.2f, 0.15f, 0.2f, 0.5f), Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(130, 130));
                _rings[i] = Img(_root, "Ring", _art.playerRing, Color.white, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(130, 130));
                _rings[i].type = Image.Type.Filled;
                _rings[i].fillMethod = Image.FillMethod.Radial360;
                _rings[i].fillOrigin = (int)Image.Origin360.Top;
            }

            _go = Rect(_root, "Go", new Vector2(-60, 225), new Vector2(1, 0.5f), new Vector2(300, 170));
            Img(_go, "Arrow", _art.goArrow, Color.white, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(300, 170));
            Txt(_letters, _go, "Text", "GO!", 66, new Vector2(-42, 6), new Vector2(0.5f, 0.5f), new Vector2(220, 90), TextAnchor.MiddleCenter, Ink);

            BuildBossBars();
            _zoneCard = MakeNameCard("Zone", _art.zoneCard, new Vector2(404, 94), 37, 2f);
            _levelCard = MakeNameCard("Level", _art.levelCard, new Vector2(692, 108), 43, 2.4f);

            BuildTitle();
            _map = new MapView(_root, config, _font); // Under the hero screen, which slides away over it.
            _picker = new PickerView(_root, config, _font);
            _pause = new PauseMenuView(_root, config, _font);
            BuildCard();
            _results = new ResultsView(_root, config, _font);
            _debug = Txt(_root, "Debug", "", 20, new Vector2(16, 16), new Vector2(0, 0), new Vector2(1400, 260), TextAnchor.LowerLeft, Ink);
        }

        public void Render(GameSim sim, Camera cam, InputHub input)
        {
            var playing = sim.Phase == GamePhase.Playing || sim.Phase == GamePhase.Continue;
            RenderTitle(sim.Phase == GamePhase.Title);
            _map.Render(sim, input);
            _picker.Render(sim, input);
            for (var i = 0; i < _panels.Length; i++)
            {
                _panels[i].Root.gameObject.SetActive(playing);
                RenderPanel(_panels[i], sim, sim.Slots[i]);
            }
            for (var i = 0; i < _rings.Length; i++) RenderRing(i, sim, cam, playing);

            _go.gameObject.SetActive(sim.Phase == GamePhase.Playing && sim.Stage.ShowGo && Mathf.Repeat(Time.unscaledTime, 0.9f) < 0.66f);
            _go.anchoredPosition = new Vector2(-60 + Mathf.Sin(Time.unscaledTime * 9f) * 14f, 225);

            RenderBossBars(sim);
            RenderZone(sim);
            RenderSkip(sim);
            _pause.Render(sim, input);
            RenderCard(sim, input);
            _results.Render(sim);
            RenderDebug(sim);
        }

        // ---- Boss bars and zone names ----

        private void BuildBossBars()
        {
            // The frame picture is 1724 x 252 with a window cut out for the bar. The name is part of it.
            const float k = 860f / 1724f;
            var middle = new Vector2(0.5f, 0.5f);
            _boss = Rect(_root, "Boss", new Vector2(0, BossDown), new Vector2(0.5f, 0), new Vector2(860, 252 * k));
            var window = new Vector2(BossWindow, 74 * k); var at = new Vector2(4 * k, -31 * k);
            // Paper behind the painted name, or the dark front edge of the floor runs right through it.
            Img(_boss, "Name Plate", _art.rounded, new Color(1f, 0.95f, 0.80f), new Vector2(0, 32), middle, new Vector2(330, 42));
            Img(_boss, "Empty", _art.bossEmpty, Color.white, at, middle, window);
            _bossHp = Img(_boss, "Bar", _art.bossFill, Color.white, at, middle, window);
            _bossGlow = Img(_boss, "Glow", _art.square, Color.clear, at, middle, window);
            _bossHp.type = _bossGlow.type = Image.Type.Filled; _bossHp.fillMethod = _bossGlow.fillMethod = Image.FillMethod.Horizontal;
            // A nick in the top and bottom edge, pale so that it shows on the full bar as well as on the empty one.
            _notch = Rect(_boss, "Notch", at, middle, window);
            var pale = new Color(1f, 0.93f, 0.72f);
            Img(_notch, "Top", _art.square, pale, Vector2.zero, new Vector2(0.5f, 1f), new Vector2(6, 11));
            Img(_notch, "Bottom", _art.square, pale, Vector2.zero, new Vector2(0.5f, 0f), new Vector2(6, 11));
            _bossFrame = Img(_boss, "Frame", null, Color.white, Vector2.zero, middle, new Vector2(860, 252 * k));

            // A captain gets a paper card like the players', so the big frame stays special.
            _captain = Rect(_root, "Captain", new Vector2(0, 2), new Vector2(0.5f, 0), new Vector2(620, 128));
            Img(_captain, "Card", _art.captainCard, Color.white, Vector2.zero, middle, new Vector2(620, 128));
            _captainName = Txt(_letters, _captain, "Name", "", 34, new Vector2(0, -24), new Vector2(0.5f, 1), new Vector2(560, 38), TextAnchor.MiddleCenter, Ink);
            _captainHp = Meter(_captain, new Vector2(40, -62), new Vector2(540, 40), out _);
            _captainHp.color = new Color(0.93f, 0.33f, 0.27f);
        }

        /// <summary>One bar at a time, and the boss comes first. Names and frames come with the looks of the enemies in GameConfig.</summary>
        private void RenderBossBars(GameSim sim)
        {
            Fighter boss = null, captain = null;
            if (sim.Phase != GamePhase.Results)
                foreach (var f in sim.Fighters)
                {
                    if (f.Def == null) continue;
                    if (f.Def.Rank == EnemyRank.Boss) boss = f; else if (f.Def.Rank == EnemyRank.Captain) captain = f;
                }
            var look = boss != null ? _config.Look(boss.Def.Kind) : null; var framed = look != null && look.bossFrame != null;
            var carded = framed ? null : boss ?? captain;
            _boss.gameObject.SetActive(framed);
            _captain.gameObject.SetActive(carded != null);
            if (carded != null)
            {
                _captainName.text = _config.Look(carded.Def.Kind).title;
                Fill(_captainHp, carded.Hp / carded.MaxHp);
            }
            if (!framed) { _bossAngry = false; _bossJolt = 0f; return; }
            _bossFrame.sprite = look.bossFrame;
            Fill(_bossHp, boss.Hp / boss.MaxHp);
            if (boss.Enraged && !_bossAngry) _bossJolt = 1f;
            _bossAngry = boss.Enraged;
            _bossJolt = Mathf.MoveTowards(_bossJolt, 0f, Time.unscaledDeltaTime * 1.5f);
            _boss.anchoredPosition = new Vector2(Mathf.Sin(Time.unscaledTime * 60f) * 16f * _bossJolt, BossDown);
            // Past the notch it is angry and the bar glows instead.
            _notch.gameObject.SetActive(!_bossAngry);
            _notch.anchoredPosition = new Vector2(_bossHp.rectTransform.anchoredPosition.x + BossWindow * (sim.Tuning.BossRageAt - 0.5f), _notch.anchoredPosition.y);
            _bossGlow.fillAmount = _bossHp.fillAmount;
            _bossGlow.color = new Color(1f, 0.85f, 0.35f, _bossAngry ? 0.22f + 0.22f * Mathf.Sin(Time.unscaledTime * 6f) : 0f);
        }

        /// <summary>A long name is written a little smaller, so that it stays on one line.</summary>
        internal static void Write(Text text, string words, int size)
        {
            text.text = words; text.fontSize = size;
            var over = text.preferredWidth / Mathf.Max(1f, text.rectTransform.rect.width * 0.92f); // With a little room at both ends.
            if (over > 1f) text.fontSize = Mathf.FloorToInt(size / over);
        }

        private NameCard MakeNameCard(string label, Sprite card, Vector2 size, int letters, float stay)
        {
            var root = Rect(_root, label, new Vector2(-size.x - 60f, -172), new Vector2(0, 1), size);
            root.localRotation = Quaternion.Euler(0, 0, -1.2f);
            Img(root, "Card", card, Color.white, Vector2.zero, new Vector2(0.5f, 0.5f), size);
            return new NameCard { Root = root, Stay = stay, Text = Txt(_letters, root, "Name", "", letters, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(size.x - 30f, 50), TextAnchor.MiddleCenter, Ink) };
        }

        /// <summary>Under the first player's panel: the name of the level when it begins, and after that the name of every place on the way.</summary>
        private void RenderZone(GameSim sim)
        {
            var on = !sim.Training && (sim.Phase == GamePhase.Playing || sim.Phase == GamePhase.Continue);
            string name = null;
            if (on && sim.Level.Stage != null)
                foreach (var z in sim.Level.Stage.Zones) if (sim.Stage.CameraX + 2f >= z.FromX) name = z.Name;
            var begins = on && _place != sim.Stage.Terrain;
            if (begins)
            {
                _place = sim.Stage.Terrain;
                _levelCard.Text.text = "Level " + (sim.LevelIndex + 1) + (string.IsNullOrEmpty(sim.Level.Name) ? "" : ": " + sim.Level.Name);
                _levelCard.Age = -0.6f; // The logo or the scores have to go first.
            }
            if (begins || name != _zoneName) { _zoneName = name; Write(_zoneCard.Text, name ?? "", 37); _zoneCard.Age = 0f; }
            else if (sim.Paused == PauseReason.None) { if (_levelCard.Left) _zoneCard.Age += Time.unscaledDeltaTime; else _levelCard.Age += Time.unscaledDeltaTime; }
            _levelCard.Render(on); _zoneCard.Render(on);
        }

        // ---- The opening scene ----

        private RectTransform _skip, _skipDial;
        private CanvasGroup _skipFade;
        private GameObject _skipA, _skipCap;
        private Text _skipLetter;
        private Image _skipRing, _veil;
        private float _skipShown;
        private RawImage _bolt;

        /// <summary>Lightning that ends at this spot in the world. High is its height in the world.</summary>
        public void Bolt(Camera cam, Vector3 foot, float high, float strength)
        {
            if (strength <= 0f) { if (_bolt != null) _bolt.enabled = false; return; }
            if (_bolt == null)
            {
                _bolt = Rect(_root, "Lightning", Vector2.zero, new Vector2(0.5f, 0.5f), Vector2.zero).gameObject.AddComponent<RawImage>();
                _bolt.texture = _art.intro.bolt; _bolt.raycastTarget = false; _bolt.rectTransform.pivot = new Vector2(0.5f, 0.05f); // It strikes a little above the lower edge of its picture.
                _bolt.transform.SetAsFirstSibling();
            }
            Vector2 On(Vector3 at) { RectTransformUtility.ScreenPointToLocalPointInRectangle(_root, cam.WorldToScreenPoint(at), null, out var p); return p; }
            var low = On(foot); var size = On(foot + Vector3.up * high).y - low.y;
            _bolt.enabled = true; _bolt.color = new Color(1f, 1f, 1f, strength);
            _bolt.rectTransform.anchoredPosition = low; _bolt.rectTransform.sizeDelta = new Vector2(size * _bolt.texture.width / _bolt.texture.height, size);
        }

        /// <summary>A colour over the whole picture.</summary>
        public void Veil(Color c)
        {
            if (_veil == null)
            {
                _veil = Img(_root, "Veil", null, c, Vector2.zero, new Vector2(0.5f, 0.5f), Vector2.zero);
                var r = _veil.rectTransform; r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = Vector2.zero; r.SetAsFirstSibling();
            }
            _veil.enabled = c.a > 0.002f; _veil.color = c;
        }

        /// <summary>What to write on the key for skipping, or nothing to show the A button.</summary>
        public string SkipKey { private get; set; }

        /// <summary>
        /// The usual corner for it: any button brings up "A Skip" at the bottom right for a few seconds, with a pale ring around the
        /// button. Holding it fills the ring clockwise from the top, and a full circle skips.
        /// </summary>
        private void RenderSkip(GameSim sim)
        {
            if (_skip == null)
            {
                var left = new Vector2(0, 0.5f); var middle = new Vector2(0.5f, 0.5f);
                _skip = Rect(_root, "Skip", new Vector2(-34f, 30f), new Vector2(1, 0), new Vector2(214, 104)); _skipFade = _skip.gameObject.AddComponent<CanvasGroup>();
                _skipDial = Rect(_skip, "Dial", new Vector2(52, 0), left, new Vector2(104, 104)); _skipDial.pivot = middle;
                Img(_skipDial, "Track", _art.skipRing, new Color(0.16f, 0.13f, 0.16f, 0.55f), Vector2.zero, middle, new Vector2(104, 104));
                _skipRing = Img(_skipDial, "Ring", _art.skipRing, new Color(1f, 0.80f, 0.26f), Vector2.zero, middle, new Vector2(104, 104));
                _skipRing.type = Image.Type.Filled; _skipRing.fillMethod = Image.FillMethod.Radial360; _skipRing.fillOrigin = (int)Image.Origin360.Top; _skipRing.fillClockwise = true;
                _skipA = Img(_skipDial, "A", _art.buttonA, Color.white, Vector2.zero, middle, new Vector2(70, 70)).gameObject;
                _skipCap = Img(_skipDial, "Key", _art.skipKey, Color.white, Vector2.zero, middle, new Vector2(72, 72)).gameObject;
                _skipLetter = Txt(_letters, (RectTransform)_skipCap.transform, "Letter", "", 20, Vector2.zero, middle, new Vector2(72, 72), TextAnchor.MiddleCenter, Ink);
                Outlined(Txt(_letters, _skip, "Text", "Skip", 44, new Vector2(116, 0), left, new Vector2(98, 60), TextAnchor.MiddleLeft, Ink));
            }
            var on = sim.Phase == GamePhase.Intro && sim.SkipWanted && sim.Paused == PauseReason.None;
            _skipShown = Mathf.MoveTowards(_skipShown, on ? 1f : 0f, Time.unscaledDeltaTime * 6f);
            _skip.gameObject.SetActive(_skipShown > 0f);
            if (_skipShown <= 0f) return;
            _skipFade.alpha = _skipShown;
            var key = !string.IsNullOrEmpty(SkipKey); _skipA.SetActive(!key); _skipCap.SetActive(key);
            if (key) { _skipLetter.text = SkipKey; _skipLetter.fontSize = SkipKey.Length > 1 ? 20 : 50; }
            var held = sim.Phase == GamePhase.Intro ? sim.SkipHeld : 0f;
            // It runs back quickly when somebody lets go, instead of vanishing.
            _skipRing.fillAmount = held > _skipRing.fillAmount ? held : Mathf.MoveTowards(_skipRing.fillAmount, held, Time.unscaledDeltaTime * 4f);
            _skipDial.localScale = Vector3.one * (Mathf.Lerp(0.85f, 1f, _skipShown) * (held > 0f ? 0.96f : 1f));
        }

        // ---- Player panels ----

        /// <summary>Call after every tick. A Special pressed too early shakes that player's blue bar, and a swap with nobody free their picture.</summary>
        public void OnEvents(GameSim sim)
        {
            foreach (var e in sim.Events)
                if (e.Type == SimEventType.UltimateNotReady) _panels[e.Id - 1].SuperJolt = 1f;
                else if (e.Type == SimEventType.HeroTaken && sim.Phase != GamePhase.Select) _panels[e.Id - 1].FaceJolt = 1f;
            _picker.OnEvents(sim);
            _map.OnEvents(sim);
        }

        private Panel BuildPanel(int i)
        {
            var mine = _config.playerColors[i];
            var top = new Vector2(0, 1); var full = new Vector2(456, 160);
            var p = new Panel { Root = Rect(_root, "P" + (i + 1), new Vector2(12 + i * 480, -6), top, full) };
            // The pictures have some room around the card, for its rim and shadow.
            var at = new Vector2(-7, 5); var size = new Vector2(470, 167);
            p.Paper = Img(p.Root, "Card", _art.playerCard, Color.Lerp(mine, Color.white, 0.70f), at, top, size);
            p.Edge = Img(p.Root, "Edge", _art.playerCardEdge, Color.white, at, top, size);

            // Only a whisper in the corner: whoever wants to join finds it, and nobody who is playing has to look at it.
            var empty = Rect(p.Root, "Empty", new Vector2(12, -8), top, new Vector2(260, 40));
            p.Empty = empty.gameObject; empty.gameObject.AddComponent<CanvasGroup>().alpha = 0.75f;
            var left = new Vector2(0, 0.5f);
            Outlined(Txt(_letters, empty, "Name", "P" + (i + 1), 27, Vector2.zero, left, new Vector2(50, 36), TextAnchor.MiddleLeft, Color.Lerp(mine, Ink, 0.35f)));
            Img(empty, "A", _art.buttonA, Color.white, new Vector2(42, 0), left, new Vector2(30, 30));
            Outlined(Txt(_letters, empty, "Join", "to join", 25, new Vector2(80, 0), left, new Vector2(150, 36), TextAnchor.MiddleLeft, Ink));
            // The outline is stamped many times over, so a trace of colour is enough. More would bleach these see-through letters.
            foreach (var o in empty.GetComponentsInChildren<RoundOutline>()) { o.Color = new Color(1f, 0.98f, 0.92f, 0.07f); o.Width = 2.5f; }

            var filled = Rect(p.Root, "Filled", Vector2.zero, top, full);
            p.Filled = filled.gameObject;
            Img(filled, "Face Back", _art.playerFace, Color.Lerp(mine, Color.white, 0.3f), new Vector2(18, -19), top, new Vector2(122, 118));
            p.Face = Img(filled, "Face", null, Color.white, new Vector2(25, -25), top, new Vector2(108, 104));
            p.Face.preserveAspect = true;
            p.Name = Txt(_letters, filled, "Name", "", 26, new Vector2(152, -18), top, new Vector2(300, 32), TextAnchor.MiddleLeft, Ink);
            p.Hp = Meter(filled, new Vector2(146, -50), new Vector2(286, 36), out _);
            p.Super = Rect(filled, "Super", Vector2.zero, top, full);
            p.Meter = Meter(p.Super, new Vector2(146, -86), new Vector2(286, 29), out p.Glow);
            p.State = Txt(_letters, filled, "State", "", 21, new Vector2(152, -114), top, new Vector2(290, 24), TextAnchor.MiddleLeft, Ink);
            return p;
        }

        private Image Meter(RectTransform parent, Vector2 pos, Vector2 size, out Image glow)
        {
            var top = new Vector2(0, 1);
            glow = Img(parent, "Glow", _art.rounded, Color.clear, pos + new Vector2(-6, 6), top, size + new Vector2(12, 12));
            Img(parent, "Back", _art.barBack, Color.white, pos, top, size);
            var bar = Img(parent, "Bar", _art.barFill, Color.white, pos, top, size);
            bar.type = Image.Type.Filled; bar.fillMethod = Image.FillMethod.Horizontal;
            Img(parent, "Frame", _art.barFrame, Color.white, pos, top, size);
            return bar;
        }

        /// <summary>The seat the next player gets, or -1 for none. A lost controller comes first, because the next pad takes over that seat.</summary>
        private static int NextSeat(GameSim sim)
        {
            var free = -1;
            foreach (var s in sim.Slots)
            {
                if (s.Occupied && s.Away) return -1;
                if (!s.Occupied && free < 0) free = s.Index;
            }
            return sim.OccupiedCount > 0 ? free : -1; // With nobody here the card in the middle says it.
        }

        private void RenderPanel(Panel p, GameSim sim, PlayerSlot s)
        {
            p.Filled.SetActive(s.Occupied);
            p.Empty.SetActive(s.Index == NextSeat(sim));
            p.Paper.enabled = p.Edge.enabled = s.Occupied;
            if (!s.Occupied) { p.LastHp = 1f; p.SuperJolt = p.FaceJolt = 0f; p.Hp.fillAmount = 1f; p.Meter.fillAmount = 0f; return; }
            if (p.Hero != s.HeroIndex)
            {
                p.Hero = s.HeroIndex;
                p.Face.sprite = _config.heroes[s.HeroIndex].sprite;
                var c = ColorUtility.ToHtmlStringRGB(_config.playerColors[s.Index] * 0.85f);
                p.Name.text = "<color=#" + c + ">P" + (s.Index + 1) + "</color>  " + _config.heroes[s.HeroIndex].displayName;
            }
            var hp = s.Vital == Vital.Standing ? s.Body.Hp / s.Body.MaxHp : 0f;
            if (hp < p.LastHp - 0.001f) p.Jolt = 1f; // The card flinches with its hero.
            p.LastHp = hp;
            p.Jolt = Mathf.MoveTowards(p.Jolt, 0f, Time.unscaledDeltaTime * 4f);
            p.Root.anchoredPosition = new Vector2(12 + s.Index * 480 + Mathf.Sin(Time.unscaledTime * 70f) * 7f * p.Jolt, -6);
            Fill(p.Hp, hp);
            p.Hp.color = hp > 0.5f ? new Color(0.46f, 0.80f, 0.38f) : hp > 0.25f ? new Color(0.98f, 0.76f, 0.28f) : new Color(0.95f, 0.38f, 0.34f);
            var full = s.Meter >= sim.Tuning.MeterMax;
            var pulse = 0.5f + 0.5f * Mathf.Sin(Time.unscaledTime * 7f);
            p.SuperJolt = Mathf.MoveTowards(p.SuperJolt, 0f, Time.unscaledDeltaTime * 3f);
            p.Super.anchoredPosition = new Vector2(Mathf.Sin(Time.unscaledTime * 55f) * 10f * p.SuperJolt, 0f);
            Fill(p.Meter, s.Meter / sim.Tuning.MeterMax);
            p.FaceJolt = Mathf.MoveTowards(p.FaceJolt, 0f, Time.unscaledDeltaTime * 0.7f); // Long enough to read the words.
            p.Face.rectTransform.anchoredPosition = new Vector2(25 + Mathf.Sin(Time.unscaledTime * 55f) * 8f * Mathf.Max(0f, p.FaceJolt * 3f - 2f), -25);
            p.Meter.color = full ? Color.Lerp(new Color(1f, 0.76f, 0.2f), new Color(1f, 0.94f, 0.6f), pulse) : new Color(0.40f, 0.72f, 0.95f);
            p.Glow.color = full ? new Color(1f, 0.82f, 0.25f, 0.35f + 0.5f * pulse) : Color.clear;
            p.State.text =
                s.StartHeld > sim.Tuning.StartTapTicks ? "Keep holding to leave..." :
                s.Away ? "Lost! Press A on any pad" :
                s.Vital == Vital.Downed ? (s.BeingRevived ? "Getting up!" : "Help! Stand next to me") :
                s.Vital == Vital.Out ? "Back in " + Mathf.CeilToInt(s.OutTicks / 60f) :
                p.FaceJolt > 0f ? "Everyone else is taken" :
                full ? "SPECIAL READY!" : "";
        }

        private void RenderRing(int i, GameSim sim, Camera cam, bool playing)
        {
            var s = sim.Slots[i];
            var on = playing && s.Occupied && s.Vital == Vital.Downed;
            _rings[i].enabled = _ringBacks[i].enabled = on;
            if (!on) return;
            var screen = cam.WorldToScreenPoint(ViewMap.World(s.Body.Pos) + Vector3.up * 1.6f);
            RectTransformUtility.ScreenPointToLocalPointInRectangle(_root, screen, null, out var local);
            _rings[i].rectTransform.anchoredPosition = _ringBacks[i].rectTransform.anchoredPosition = local;
            _rings[i].color = s.BeingRevived ? new Color(0.4f, 0.9f, 0.5f) : new Color(0.95f, 0.4f, 0.3f);
            _rings[i].fillAmount = s.BeingRevived ? s.ReviveTicks / (float)sim.Tuning.ReviveTicks : s.DownedTicks / (float)sim.Tuning.DownedTicks;
        }

        // ---- Centre card: how to play, pause, continue ----

        private void BuildCard()
        {
            var card = Rect(_root, "Card", new Vector2(0, -40), new Vector2(0.5f, 0.5f), new Vector2(1300, 720));
            _card = card.gameObject;
            _page = Img(card, "Page", _art.notePage, Color.white, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(1300, 720));
            var middle = new Vector2(0.5f, 0.5f);
            var notice = Rect(card, "Notice", new Vector2(24, 0), middle, new Vector2(1160, 720));
            _noticeTitle = Img(notice, "Title", _art.cardPaused, Color.white, new Vector2(0, 268), middle, Vector2.zero);
            _noticeBody = Txt(_letters, notice, "Body", "", 42, new Vector2(0, -60), middle, new Vector2(1130, 300), TextAnchor.UpperCenter, Ink);
            _noticeBody.lineSpacing = 46f / 42.8f; // As far apart as the lines on the page.
            _noticeHint = Txt(_letters, notice, "Hint", "", 36, Vector2.zero, middle, new Vector2(1150, 54), TextAnchor.MiddleCenter, new Color(0.9f, 0.35f, 0.3f));
            _table = ControlsTable.Build(notice, _art, _letters);
        }

        // ---- Title screen ----

        private void BuildTitle()
        {
            _title = Rect(_root, "Title", Vector2.zero, new Vector2(0.5f, 0.5f), Vector2.zero);
            _title.anchorMin = Vector2.zero; _title.anchorMax = Vector2.one; _title.offsetMin = _title.offsetMax = Vector2.zero;
            var middle = new Vector2(0.5f, 0.5f);
            _logoTop = Logo("Pencil Case", _art.logoTop, 960);
            _logoBig = Logo("Fight", _art.logoBig, 720);

            _start = Rect(_title, "Start", new Vector2(0, 26), new Vector2(0.5f, 0), new Vector2(640, 128));
            Img(_start, "Card", _art.startCard, Color.white, new Vector2(0, 4), middle, new Vector2(640, 150));
            Txt(_letters, _start, "Press", "Press", 58, new Vector2(-180, 18), middle, new Vector2(180, 70), TextAnchor.MiddleRight, Ink);
            Img(_start, "A", _art.buttonA, Color.white, new Vector2(-43, 18), middle, new Vector2(74, 74));
            Txt(_letters, _start, "To start", "to start!", 58, new Vector2(168, 18), middle, new Vector2(330, 70), TextAnchor.MiddleLeft, Ink);
            Txt(_letters, _start, "Keys", "or Space on the keyboard", 26, new Vector2(0, -32), middle, new Vector2(600, 30), TextAnchor.MiddleCenter, new Color(0.45f, 0.38f, 0.32f));

            _helpTip = Rect(_title, "Help", new Vector2(-30, 34), new Vector2(1, 0), new Vector2(376, 60));
            Img(_helpTip, "Y", _art.buttonY, Color.white, new Vector2(0, 0), new Vector2(0, 0.5f), new Vector2(54, 54));
            Outlined(Txt(_letters, _helpTip, "How to play", "or Tab: How to play", 32, new Vector2(64, 0), new Vector2(0, 0.5f), new Vector2(340, 50), TextAnchor.MiddleLeft, Ink));
            var players = Txt(_letters, _title, "Players", "1 to 4 players", 32, new Vector2(40, 40), new Vector2(0, 0), new Vector2(330, 50), TextAnchor.MiddleLeft, Ink);
            Outlined(players);
            _playersTip = players.rectTransform;
        }

        private RectTransform Logo(string label, Sprite sprite, float width)
        {
            var size = sprite.bounds.size;
            return Img(_title, label, sprite, Color.white, Vector2.zero, new Vector2(0.5f, 1f), new Vector2(width, width * size.y / size.x)).rectTransform;
        }

        internal static void Outlined(Text t) => Outlined(t, new Color(1f, 0.98f, 0.92f), 3f);

        internal static void Outlined(Text t, Color color, float width)
        {
            var o = t.gameObject.AddComponent<RoundOutline>();
            o.Color = color; o.Width = width;
        }

        private void RenderTitle(bool on)
        {
            var dt = Time.unscaledDeltaTime;
            if (on && _titleOut > 0f) { _titleOut = 0f; _titleAge = 0f; }
            if (!on) _titleOut = Mathf.Min(1f, _titleOut + dt * 2.4f);
            _titleAge += dt;
            _title.gameObject.SetActive(_titleOut < 1f);
            if (_titleOut >= 1f) return;

            var away = _titleOut * _titleOut * 700f; // On start the logo flies up and the prompt drops away.
            var t = Time.unscaledTime;
            // "Pencil Case" drops in and bounces, then "Fight!" is stamped underneath.
            var drop = 1f - Bounce(Mathf.Clamp01(_titleAge / 0.8f));
            _logoTop.anchoredPosition = new Vector2(0, -26 + drop * 460f + away + Mathf.Sin(t * 1.6f) * 5f);
            _logoTop.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 1.1f) * 0.9f);
            var stamp = Mathf.Clamp01((_titleAge - StampFrom) / (StampedAt - StampFrom));
            var settle = _titleAge > StampedAt ? Mathf.Exp(-(_titleAge - StampedAt) * 7f) * Mathf.Sin((_titleAge - StampedAt) * 34f) * 0.09f : 0f;
            _logoBig.gameObject.SetActive(stamp > 0f);
            _logoBig.localScale = Vector3.one * (Mathf.Lerp(2.4f, 1f, stamp * stamp) + settle);
            _logoBig.anchoredPosition = new Vector2(0, -196 + away + Mathf.Sin(t * 1.6f + 1f) * 5f);
            _logoBig.localRotation = Quaternion.Euler(0, 0, -2f + Mathf.Sin(t * 1.3f + 2f) * 1.1f);

            var ready = Mathf.Clamp01((_titleAge - 1.2f) / 0.3f) * (ShowHelp ? 0f : 1f);
            _start.anchoredPosition = new Vector2(0, 26 - (1f - ready) * 240f - away);
            _start.localScale = Vector3.one * (1f + Mathf.Sin(t * 4f) * 0.025f);
            var tips = ShowHelp ? 200f : away;
            _helpTip.anchoredPosition = new Vector2(-30, 34 - tips);
            _playersTip.anchoredPosition = new Vector2(40, 40 - tips);
        }

        internal static float Bounce(float x)
        {
            if (x < 0.3636f) return 7.5625f * x * x;
            if (x < 0.7273f) { x -= 0.5455f; return 7.5625f * x * x + 0.75f; }
            if (x < 0.9091f) { x -= 0.8182f; return 7.5625f * x * x + 0.9375f; }
            x -= 0.9545f; return 7.5625f * x * x + 0.984375f;
        }

        private void Notice(Sprite title, string body, string hint, bool table = false)
        {
            _card.SetActive(true); _table.SetActive(table);
            var high = table ? 124f : 158f; // With the room around the letters.
            _noticeTitle.sprite = title; _noticeTitle.rectTransform.sizeDelta = new Vector2(high * title.rect.width / title.rect.height, high);
            _noticeTitle.rectTransform.anchoredPosition = new Vector2(0, table ? 318 : 190);
            _noticeBody.text = body; _noticeHint.text = hint;
            _noticeHint.rectTransform.anchoredPosition = new Vector2(0, table ? ControlsTable.LastLine : -300f); // Both just above a line.
            Page(table ? _art.controlsPage : _art.notePage);
        }

        /// <summary>The controls need a taller page than the rest. Very wide screens are not tall enough for it, so there it gets smaller.</summary>
        private void Page(Sprite sprite)
        {
            _page.sprite = sprite; _page.rectTransform.sizeDelta = sprite.rect.size;
            _card.transform.localScale = Vector3.one * Mathf.Min(1f, _root.rect.height / (sprite.rect.height + 90f));
        }

        private void RenderCard(GameSim sim, InputHub input)
        {
            switch (sim.Phase)
            {
                case GamePhase.Title:
                    if (ShowHelp) Notice(_art.cardHelp, "", "Press Y or Tab to go back", true); else _card.SetActive(false);
                    return;
                case GamePhase.Continue:
                    Notice(_art.cardOops, "Everybody fell down.\nNo problem, you can always keep going.", sim.PhaseTicks > sim.Tuning.ContinueLockTicks ? "Press any button to jump back in!" : "");
                    return;
                case GamePhase.Results: case GamePhase.Map: _card.SetActive(false); return; // ResultsView shows the scores, and MapView the map.
            }
            switch (sim.Paused)
            {
                case PauseReason.Player:
                    if (sim.PauseControls) Notice(_art.cardControls != null ? _art.cardControls : _art.cardHelp, "", ControlsBackHint(sim, input), true);
                    else _card.SetActive(false);
                    return;
                case PauseReason.NobodyHere: Notice(_art.cardNobody, "The scribbles are waiting politely.", "Press A, Space or . to jump back in!"); return;
                case PauseReason.AllControllersLost: Notice(_art.cardLost, "Your spot, character and score are safe.", "Reconnect it, or press A on another pad"); return;
            }
            _card.SetActive(false);
        }

        private static string ControlsBackHint(GameSim sim, InputHub input)
        {
            var scheme = PauseMenuView.ActiveScheme(sim, input);
            if (scheme == InputHub.LeftScheme) return "Press H to go back";
            if (scheme == InputHub.RightScheme) return "Press M to go back";
            return "Press B to go back";
        }

        private void RenderDebug(GameSim sim)
        {
            _debug.enabled = ShowDebug;
            if (!ShowDebug) return;
            _sb.Clear();
            _sb.Append("F1 boxes   F2 training/stage   F3 next level   ").Append("level ").Append(sim.LevelIndex + 1).Append("   ").Append(Mathf.RoundToInt(1f / Mathf.Max(0.001f, Time.smoothDeltaTime))).Append(" fps   ")
               .Append(sim.Stage.Phase).Append("  arena ").Append(sim.Stage.ArenaIndex + 1).Append(" wave ").Append(sim.Stage.WaveIndex + 1).Append('\n');
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) continue;
                var f = s.Body;
                _sb.Append('P').Append(s.Index + 1).Append("  ").Append(f.State).Append(' ').Append(f.StateTicks).Append("  ")
                   .Append(f.Move != null ? f.Move.Id + " " + f.MoveTime.ToString("0.0") : "-").Append("  stop ").Append(f.Freeze)
                   .Append("  safe ").Append(f.Invuln).Append("  next ").Append(f.ComboNext).Append('\n');
            }
            _debug.text = _sb.ToString();
        }

        // ---- Small builders ----

        internal static RectTransform Rect(RectTransform parent, string name, Vector2 pos, Vector2 anchor, Vector2 size)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            r.SetParent(parent, false);
            r.anchorMin = r.anchorMax = r.pivot = anchor;
            r.anchoredPosition = pos; r.sizeDelta = size;
            return r;
        }

        internal static Image Img(RectTransform parent, string name, Sprite sprite, Color color, Vector2 pos, Vector2 anchor, Vector2 size)
        {
            var i = Rect(parent, name, pos, anchor, size).gameObject.AddComponent<Image>();
            i.sprite = sprite; i.color = color; i.raycastTarget = false;
            return i;
        }

        private static void Fill(Image bar, float value) => bar.fillAmount = Mathf.MoveTowards(bar.fillAmount, Mathf.Clamp01(value), Time.unscaledDeltaTime * 2.5f);

        private Text Txt(RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 anchor, Vector2 box, TextAnchor align, Color color) =>
            Txt(_font, parent, name, text, size, pos, anchor, box, align, color);

        internal static Text Txt(Font font, RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 anchor, Vector2 box, TextAnchor align, Color color)
        {
            var t = Rect(parent, name, pos, anchor, box).gameObject.AddComponent<Text>();
            t.font = font; t.text = text; t.fontSize = size; t.alignment = align; color.a = 1f; t.color = color;
            t.raycastTarget = false; t.supportRichText = true;
            t.horizontalOverflow = HorizontalWrapMode.Wrap; t.verticalOverflow = VerticalWrapMode.Overflow;
            return t;
        }

        private static Font PickFont(params string[] names)
        {
            var installed = new System.Collections.Generic.HashSet<string>(Font.GetOSInstalledFontNames());
            foreach (var n in names) if (installed.Contains(n)) return Font.CreateDynamicFontFromOSFont(n, 32);
            return null;
        }
    }
}
