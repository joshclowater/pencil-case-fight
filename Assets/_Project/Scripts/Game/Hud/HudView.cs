using System.Text;
using PencilCase.Game.Config;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>Builds its own canvas in code, so there is nothing to wire by hand.</summary>
    public sealed class HudView : MonoBehaviour
    {
        private static readonly Color Ink = new Color(0.20f, 0.19f, 0.24f);
        private static readonly Color Paper = new Color(1f, 0.99f, 0.95f, 0.92f);

        private sealed class Panel
        {
            public GameObject Root, Filled;
            public Image Face, Hp, Meter, MeterGlow;
            public Text Name, State, Empty;
            public int Hero = -1;
        }

        private GameConfig _config;
        private Font _font;
        private RectTransform _root;
        private readonly Panel[] _panels = new Panel[GameSim.MaxPlayers];
        private readonly Image[] _rings = new Image[GameSim.MaxPlayers];
        private readonly Image[] _ringBacks = new Image[GameSim.MaxPlayers];
        private Text _go, _bossName, _debug;
        private GameObject _boss, _card, _titleArt;
        private Image _bossHp;
        private Text _cardTitle, _cardBody, _cardHint;
        private readonly StringBuilder _sb = new StringBuilder();

        public bool ShowDebug;

        public void Init(GameConfig config)
        {
            _config = config;
            _font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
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
                _ringBacks[i] = Img(_root, "Ring Back", _config.ring, new Color(0, 0, 0, 0.45f), Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(110, 110));
                _rings[i] = Img(_root, "Ring", _config.ring, Color.white, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(110, 110));
                _rings[i].type = Image.Type.Filled;
                _rings[i].fillMethod = Image.FillMethod.Radial360;
                _rings[i].fillOrigin = (int)Image.Origin360.Top;
            }

            _go = Txt(_root, "Go", "GO ->", 120, new Vector2(-70, 60), new Vector2(1, 0.5f), new Vector2(520, 160), TextAnchor.MiddleRight, new Color(0.95f, 0.3f, 0.25f));
            Outline(_go);

            _boss = Rect(_root, "Boss", new Vector2(0, 60), new Vector2(0.5f, 0), new Vector2(900, 34)).gameObject;
            Img((RectTransform)_boss.transform, "Back", _config.square, Ink, Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(910, 44));
            _bossHp = Bar((RectTransform)_boss.transform, new Color(0.85f, 0.3f, 0.35f), new Vector2(0, 0), new Vector2(900, 34));
            _bossName = Txt((RectTransform)_boss.transform, "Name", "THE SCRIBBLER", 30, new Vector2(0, 44), new Vector2(0.5f, 0.5f), new Vector2(900, 40), TextAnchor.MiddleCenter, Ink);

            BuildCard();
            _debug = Txt(_root, "Debug", "", 20, new Vector2(16, 16), new Vector2(0, 0), new Vector2(1400, 260), TextAnchor.LowerLeft, Ink);
        }

        public void Render(GameSim sim, Camera cam)
        {
            var playing = sim.Phase == GamePhase.Playing || sim.Phase == GamePhase.Continue;
            for (var i = 0; i < _panels.Length; i++) RenderPanel(_panels[i], sim, sim.Slots[i]);
            for (var i = 0; i < _rings.Length; i++) RenderRing(i, sim, cam, playing);

            _go.enabled = sim.Phase == GamePhase.Playing && sim.Stage.ShowGo && Mathf.Repeat(Time.unscaledTime, 0.7f) < 0.45f;

            Fighter boss = null;
            foreach (var f in sim.Fighters) if (f.Def != null && f.Def.Kind == EnemyKind.Boss) boss = f;
            _boss.SetActive(boss != null && sim.Phase != GamePhase.Results);
            if (boss != null) Fill(_bossHp, boss.Hp / boss.MaxHp);

            RenderCard(sim);
            RenderDebug(sim);
        }

        // ---- Player panels ----

        private Panel BuildPanel(int i)
        {
            var p = new Panel();
            var root = Rect(_root, "P" + (i + 1), new Vector2(24 + i * 470, -20), new Vector2(0, 1), new Vector2(450, 120));
            p.Root = root.gameObject;
            var back = Img(root, "Back", _config.square, Paper, Vector2.zero, new Vector2(0, 1), new Vector2(450, 120));
            back.gameObject.AddComponent<Outline>().effectColor = _config.playerColors[i];
            p.Empty = Txt(root, "Empty", "P" + (i + 1) + "\nJoin: A, Space or .", 26, Vector2.zero, new Vector2(0, 1), new Vector2(450, 120), TextAnchor.MiddleCenter, new Color(0.45f, 0.44f, 0.5f));

            var filled = Rect(root, "Filled", Vector2.zero, new Vector2(0, 1), new Vector2(450, 120));
            p.Filled = filled.gameObject;
            p.Face = Img(filled, "Face", null, Color.white, new Vector2(8, -10), new Vector2(0, 1), new Vector2(110, 100));
            p.Face.preserveAspect = true;
            p.Name = Txt(filled, "Name", "", 26, new Vector2(126, -6), new Vector2(0, 1), new Vector2(316, 34), TextAnchor.MiddleLeft, _config.playerColors[i] * 0.8f);
            Img(filled, "Hp Back", _config.square, Ink, new Vector2(126, -44), new Vector2(0, 1), new Vector2(312, 30));
            p.Hp = Bar(filled, new Color(0.35f, 0.8f, 0.4f), new Vector2(129, -47), new Vector2(306, 24), new Vector2(0, 1));
            Img(filled, "Meter Back", _config.square, Ink, new Vector2(126, -80), new Vector2(0, 1), new Vector2(312, 20));
            p.Meter = Bar(filled, new Color(0.35f, 0.65f, 0.95f), new Vector2(129, -83), new Vector2(306, 14), new Vector2(0, 1));
            p.State = Txt(filled, "State", "", 18, new Vector2(126, -98), new Vector2(0, 1), new Vector2(316, 22), TextAnchor.MiddleLeft, Ink);
            return p;
        }

        private void RenderPanel(Panel p, GameSim sim, PlayerSlot s)
        {
            p.Filled.SetActive(s.Occupied);
            p.Empty.enabled = !s.Occupied;
            if (!s.Occupied) return;
            if (p.Hero != s.HeroIndex)
            {
                p.Hero = s.HeroIndex;
                p.Face.sprite = _config.heroes[s.HeroIndex].sprite;
                p.Name.text = "P" + (s.Index + 1) + "  " + _config.heroes[s.HeroIndex].displayName;
            }
            var hp = s.Vital == Vital.Standing ? s.Body.Hp / s.Body.MaxHp : 0f;
            Fill(p.Hp, hp);
            p.Hp.color = hp > 0.5f ? new Color(0.35f, 0.8f, 0.4f) : hp > 0.25f ? new Color(0.95f, 0.75f, 0.25f) : new Color(0.95f, 0.35f, 0.3f);
            var full = s.Meter >= sim.Tuning.MeterMax;
            Fill(p.Meter, s.Meter / sim.Tuning.MeterMax);
            p.Meter.color = full ? Color.Lerp(new Color(1f, 0.8f, 0.2f), Color.white, Mathf.PingPong(Time.unscaledTime * 3f, 0.6f)) : new Color(0.35f, 0.65f, 0.95f);
            p.State.text =
                s.StartHeld > sim.Tuning.StartTapTicks ? "Keep holding to leave..." :
                sim.Phase == GamePhase.Results ? "Ready!" :
                s.Away ? "Controller lost: press A on any free pad" :
                s.Vital == Vital.Downed ? (s.BeingRevived ? "Getting up!" : "Help! Stand next to me") :
                s.Vital == Vital.Out ? "Back in " + Mathf.CeilToInt(s.OutTicks / 60f) :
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

        // ---- Centre card: title, pause, continue, results ----

        private void BuildCard()
        {
            var card = Rect(_root, "Card", new Vector2(0, -20), new Vector2(0.5f, 0.5f), new Vector2(1240, 640));
            _card = card.gameObject;
            var back = Img(card, "Back", _config.square, new Color(1f, 0.99f, 0.95f, 0.96f), Vector2.zero, new Vector2(0.5f, 0.5f), new Vector2(1240, 640));
            back.gameObject.AddComponent<Outline>().effectColor = Ink;
            _cardTitle = Txt(card, "Title", "", 76, new Vector2(0, -24), new Vector2(0.5f, 1), new Vector2(1200, 100), TextAnchor.MiddleCenter, Ink);
            _cardBody = Txt(card, "Body", "", 32, new Vector2(0, -20), new Vector2(0.5f, 0.5f), new Vector2(1160, 380), TextAnchor.MiddleCenter, Ink);
            _cardHint = Txt(card, "Hint", "", 36, new Vector2(0, 24), new Vector2(0.5f, 0), new Vector2(1200, 60), TextAnchor.MiddleCenter, new Color(0.9f, 0.35f, 0.3f));
            _titleArt = Rect(card, "Heroes", new Vector2(0, 70), new Vector2(0.5f, 0.5f), new Vector2(1160, 230)).gameObject;
            for (var i = 0; i < _config.heroes.Length; i++)
            {
                var face = Img((RectTransform)_titleArt.transform, "Hero", _config.heroes[i].sprite, Color.white, new Vector2(30 + i * 285, 0), new Vector2(0, 0.5f), new Vector2(245, 220));
                face.preserveAspect = true;
            }
        }

        private void Card(string title, string body, string hint, bool art = false)
        {
            _card.SetActive(true);
            _titleArt.SetActive(art);
            _cardTitle.text = title; _cardHint.text = hint; _cardBody.text = body;
            _cardBody.rectTransform.anchoredPosition = new Vector2(0, art ? -150 : -10);
        }

        private void RenderCard(GameSim sim)
        {
            const string controls = "Xbox:  X attack   A jump   Y special   B dodge / block   LB swap hero   Menu pause (hold to leave)\n" +
                                    "Keys 1:  WASD   F attack   Space jump   G special   H dodge / block   Q swap   Tab pause\n" +
                                    "Keys 2:  Arrows   , attack   . jump   / special   M dodge / block   N swap   Enter pause";
            switch (sim.Phase)
            {
                case GamePhase.Title:
                    Card("PENCIL CASE FIGHT", "<size=25>" + controls + "</size>", "Press A, Space or . to play!", true);
                    return;
                case GamePhase.Continue:
                    Card("OOPS!", "Everybody fell down.\nNo problem, you can always keep going.", sim.PhaseTicks > sim.Tuning.ContinueLockTicks ? "Press any button to jump back in!" : "");
                    return;
                case GamePhase.Results:
                    Card("PENCIL CASE SAVED!", ResultsText(sim), sim.PhaseTicks > sim.Tuning.ResultsLockTicks ? "Press any button to play again!" : "");
                    return;
            }
            switch (sim.Paused)
            {
                case PauseReason.Player: Card("PAUSED", "<size=25>" + controls + "</size>", "Tap Menu, Tab or Enter to keep playing"); return;
                case PauseReason.NobodyHere: Card("WHERE DID EVERYONE GO?", "The scribbles are waiting politely.", "Press A, Space or . to jump back in!"); return;
                case PauseReason.AllControllersLost: Card("CONTROLLER LOST", "Your spot, hero and score are safe.", "Reconnect it, or press A on another pad"); return;
            }
            _card.SetActive(false);
        }

        private string ResultsText(GameSim sim)
        {
            _sb.Clear();
            foreach (var r in sim.Results)
            {
                var c = ColorUtility.ToHtmlStringRGB(_config.playerColors[r.Slot] * 0.85f);
                _sb.Append("<color=#").Append(c).Append("><b>P").Append(r.Slot + 1).Append(' ').Append(_config.heroes[r.HeroIndex].displayName).Append("</b></color>   ")
                   .Append(r.Title).Append(r.IsMvp ? "   <color=#E0A020><b>MVP!</b></color>" : "").Append('\n')
                   .Append("<size=26>KOs ").Append(r.Stats.KOs).Append("     Damage ").Append(Mathf.RoundToInt(r.Stats.Damage))
                   .Append("     Revives ").Append(r.Stats.Revives).Append("     Team heals ").Append(Mathf.RoundToInt(r.Stats.TeamHeals)).Append("</size>\n");
            }
            return _sb.ToString();
        }

        private void RenderDebug(GameSim sim)
        {
            _debug.enabled = ShowDebug;
            if (!ShowDebug) return;
            _sb.Clear();
            _sb.Append("F1 boxes   F2 training/stage   ").Append(Mathf.RoundToInt(1f / Mathf.Max(0.001f, Time.smoothDeltaTime))).Append(" fps   ")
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

        private static RectTransform Rect(RectTransform parent, string name, Vector2 pos, Vector2 anchor, Vector2 size)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            r.SetParent(parent, false);
            r.anchorMin = r.anchorMax = r.pivot = anchor;
            r.anchoredPosition = pos; r.sizeDelta = size;
            return r;
        }

        private static Image Img(RectTransform parent, string name, Sprite sprite, Color color, Vector2 pos, Vector2 anchor, Vector2 size)
        {
            var i = Rect(parent, name, pos, anchor, size).gameObject.AddComponent<Image>();
            i.sprite = sprite; i.color = color; i.raycastTarget = false;
            return i;
        }

        private Image Bar(RectTransform parent, Color color, Vector2 pos, Vector2 size, Vector2? anchor = null)
        {
            var i = Img(parent, "Bar", _config.square, color, pos, anchor ?? new Vector2(0.5f, 0.5f), size);
            i.type = Image.Type.Filled; i.fillMethod = Image.FillMethod.Horizontal;
            return i;
        }

        private static void Fill(Image bar, float value) => bar.fillAmount = Mathf.MoveTowards(bar.fillAmount, Mathf.Clamp01(value), Time.unscaledDeltaTime * 2.5f);

        private Text Txt(RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 anchor, Vector2 box, TextAnchor align, Color color)
        {
            var t = Rect(parent, name, pos, anchor, box).gameObject.AddComponent<Text>();
            t.font = _font; t.text = text; t.fontSize = size; t.alignment = align; color.a = 1f; t.color = color;
            t.fontStyle = FontStyle.Bold; t.raycastTarget = false; t.supportRichText = true;
            t.horizontalOverflow = HorizontalWrapMode.Wrap; t.verticalOverflow = VerticalWrapMode.Overflow;
            return t;
        }

        private static void Outline(Text t)
        {
            var o = t.gameObject.AddComponent<Outline>();
            o.effectColor = Color.white; o.effectDistance = new Vector2(4, -4);
        }
    }
}
