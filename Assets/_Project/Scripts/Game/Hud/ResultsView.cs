using System.Collections.Generic;
using System.Globalization;
using System.Text;
using PencilCase.Game.Config;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>
    /// The scores after a level. The classroom goes dark, LEVEL 1 CLEAR! is stamped on top like the logo, the team's numbers
    /// are printed on a ruler, and every player gets a card with their hero and what they did best. Built by HudView.
    /// </summary>
    public sealed class ResultsView
    {
        private sealed class Card
        {
            public RectTransform Root, Sticker, Star;
            public Image Paper, Burst, Ribbon, Hero;
            public Text Name, Title, Feat;
            public readonly Text[] Numbers = new Text[6];
            public bool Landed, Starred;
        }

        // When each thing happens, in seconds. All of it fits in the time the buttons are ignored.
        private const float TopFrom = 0.15f, StampFrom = 0.65f, StampedAt = 0.85f, RulerFrom = 0.8f, CardsFrom = 1.1f, CardEvery = 0.13f, CardTime = 0.45f, CountTime = 0.7f, StarFrom = 2.35f, StarTime = 0.18f;
        private const float CardWide = 427f, CardTop = -368f, WordsAt = 30f, TopWide = 722f, BigWide = 688f;
        private const int Scraps = 46;
        private static readonly Color Ink = new Color(0.20f, 0.19f, 0.24f), Pale = new Color(0.45f, 0.40f, 0.44f), Gold = new Color(1f, 0.86f, 0.35f);
        private static readonly string[] Labels = { "Bops", "Hits", "Best combo", "Damage", "Rescues", "Healing" };

        private readonly GameConfig _config;
        private readonly Font _font;
        private readonly RectTransform _all, _page, _top, _big, _ruler, _again;
        private readonly Image _dark;
        private readonly Text _shout, _late;
        private readonly Text[] _team = new Text[4];
        private readonly Image[] _scraps = new Image[Scraps];
        private readonly Card[] _cards = new Card[GameSim.MaxPlayers];
        private readonly StringBuilder _sb = new StringBuilder();
        private float _age;
        private bool _on, _stamped;

        /// <summary>How often something was stamped down, and how often paper landed, since the scores appeared. For the sounds.</summary>
        public int Stamps { get; private set; }
        public int Papers { get; private set; }

        public ResultsView(RectTransform root, GameConfig config, Font font)
        {
            _config = config; var art = config.art; _font = art.letters != null ? art.letters : font;
            Vector2 middle = new Vector2(0.5f, 0.5f), top = new Vector2(0.5f, 1f), bottom = new Vector2(0.5f, 0f);
            _all = HudView.Rect(root, "Results", Vector2.zero, middle, Vector2.zero);
            _all.anchorMin = Vector2.zero; _all.anchorMax = Vector2.one; _all.offsetMin = _all.offsetMax = Vector2.zero;
            _dark = HudView.Img(_all, "Dark", art.square, Color.clear, Vector2.zero, middle, new Vector2(8000, 8000));
            for (var i = 0; i < Scraps; i++)
                _scraps[i] = HudView.Img(_all, "Scrap", art.square, StageView.Crayons[i % StageView.Crayons.Length], Vector2.zero, top, new Vector2(13 + i % 3 * 4, 22 + i % 4 * 3));

            _page = HudView.Rect(_all, "Page", Vector2.zero, middle, new Vector2(1920, 1080));
            _ruler = HudView.Rect(_page, "Ruler", Vector2.zero, top, new Vector2(1480, 131));
            HudView.Img(_ruler, "Wood", art.ruler, Color.white, Vector2.zero, middle, new Vector2(1480, 131));
            var names = new[] { "Time", "Team hits", "Best combo", "Scribbles bopped" };
            for (var i = 0; i < _team.Length; i++)
            {
                var x = -528f + i * 352f;
                _team[i] = Txt(_ruler, "Number", "", 57, new Vector2(x, 6), middle, new Vector2(340, 60), TextAnchor.MiddleCenter, Ink);
                Txt(_ruler, "Label", names[i], 24, new Vector2(x, -27), middle, new Vector2(340, 30), TextAnchor.MiddleCenter, new Color(0.42f, 0.28f, 0.20f));
                if (i > 0) HudView.Img(_ruler, "Line", art.square, new Color(0.42f, 0.28f, 0.20f, 0.35f), new Vector2(x - 176f, -8), middle, new Vector2(3, 62));
            }
            _shout = Txt(_page, "Shout", "PENCIL CASE SAVED!", 68, new Vector2(0, 16), bottom, new Vector2(1000, 80), TextAnchor.MiddleCenter, Gold);
            HudView.Outlined(_shout, Ink, 6f);
            for (var i = 0; i < _cards.Length; i++) _cards[i] = BuildCard(i); // In front of the shout, which they fly past.
            _top = HudView.Img(_page, "Level", art.levelOne, Color.white, Vector2.zero, top, Size(art.levelOne, TopWide)).rectTransform;
            _big = HudView.Img(_page, "Clear", art.levelClear, Color.white, Vector2.zero, top, Size(art.levelClear, BigWide)).rectTransform;

            _again = HudView.Rect(_page, "Again", new Vector2(0, 6), bottom, new Vector2(600, 104));
            HudView.Img(_again, "Card", art.startCard, Color.white, Vector2.zero, middle, new Vector2(590, 114));
            Txt(_again, "Press", "Press", 46, new Vector2(-192, 13), middle, new Vector2(150, 60), TextAnchor.MiddleRight, Ink);
            HudView.Img(_again, "A", art.buttonA, Color.white, new Vector2(-82, 13), middle, new Vector2(62, 62));
            Txt(_again, "To play", "to play again!", 46, new Vector2(118, 13), middle, new Vector2(330, 60), TextAnchor.MiddleLeft, Ink);
            Txt(_again, "Keys", "or Space on the keyboard", 22, new Vector2(0, -25), middle, new Vector2(560, 28), TextAnchor.MiddleCenter, Pale);
            _late = Txt(_page, "Late", "", 34, new Vector2(-50, 30), new Vector2(1, 0), new Vector2(580, 60), TextAnchor.MiddleRight, Color.white);
            HudView.Outlined(_late, Ink, 4f);
            _all.gameObject.SetActive(false);
        }

        private static Vector2 Size(Sprite s, float width) => new Vector2(width, s == null ? width * 0.35f : width * s.bounds.size.y / s.bounds.size.x);

        private Text Txt(RectTransform parent, string name, string text, int size, Vector2 pos, Vector2 anchor, Vector2 box, TextAnchor align, Color color) =>
            HudView.Txt(_font, parent, name, text, size, pos, anchor, box, align, color);

        private Card BuildCard(int i)
        {
            var art = _config.art; var mine = _config.playerColors[i]; var top = new Vector2(0.5f, 1f); var middle = new Vector2(0.5f, 0.5f);
            var c = new Card { Root = HudView.Rect(_page, "Card P" + (i + 1), Vector2.zero, top, new Vector2(CardWide, 600)) };
            c.Paper = HudView.Img(c.Root, "Paper", art.scoreCard, Color.Lerp(mine, Color.white, 0.84f), Vector2.zero, top, new Vector2(CardWide, 600));
            HudView.Img(c.Root, "Edge", art.scoreCardEdge, Color.white, Vector2.zero, top, new Vector2(CardWide, 600));
            c.Burst = HudView.Img(c.Root, "Burst", art.burst, Color.Lerp(mine, Color.white, 0.25f), new Vector2(0, -36), top, new Vector2(364, 227));
            c.Hero = HudView.Img(c.Root, "Hero", null, Color.white, new Vector2(0, -258), new Vector2(0.5f, 0f), new Vector2(318, 290));
            c.Sticker = c.Hero.rectTransform;
            c.Sticker.anchorMin = c.Sticker.anchorMax = top;
            c.Hero.preserveAspect = true;
            c.Name = Txt(c.Root, "Name", "", 33, new Vector2(0, -262), top, new Vector2(390, 40), TextAnchor.MiddleCenter, Ink);
            c.Ribbon = HudView.Img(c.Root, "Ribbon", art.ribbon, mine, new Vector2(0, -302), top, new Vector2(446, 82));
            c.Title = Txt(c.Ribbon.rectTransform, "Title", "", 38, new Vector2(0, 7), middle, new Vector2(380, 50), TextAnchor.MiddleCenter, Color.white);
            HudView.Outlined(c.Title, Ink, 3f);
            c.Feat = Txt(c.Root, "Feat", "", 29, new Vector2(0, -386), top, new Vector2(390, 38), TextAnchor.MiddleCenter, Color.Lerp(mine, Ink, 0.45f));
            for (var n = 0; n < c.Numbers.Length; n++)
            {
                var at = new Vector2((n % 3 - 1) * 124f, -430f - n / 3 * 68f);
                c.Numbers[n] = Txt(c.Root, "Number", "", 40, at, top, new Vector2(124, 40), TextAnchor.MiddleCenter, Ink);
                Txt(c.Root, "Label", Labels[n], 20, at + new Vector2(0, -38), top, new Vector2(132, 24), TextAnchor.MiddleCenter, Pale);
            }
            c.Star = HudView.Rect(c.Root, "Mvp", new Vector2(158, -42), new Vector2(0.5f, 1f), new Vector2(180, 180));
            c.Star.pivot = middle;
            HudView.Img(c.Star, "Star", art.star, Color.white, Vector2.zero, middle, new Vector2(214, 214));
            HudView.Outlined(Txt(c.Star, "Mvp", "MVP", 42, new Vector2(0, -3), middle, new Vector2(150, 50), TextAnchor.MiddleCenter, Color.white), Ink, 4f);
            return c;
        }

        public void Render(GameSim sim)
        {
            var on = sim.Phase == GamePhase.Results && sim.Results != null;
            if (on != _on) { _on = on; _all.gameObject.SetActive(on); if (on) Begin(sim); }
            if (!on) return;
            _age += Time.unscaledDeltaTime;
            var t = Time.unscaledTime; var high = _all.rect.height;
            _dark.color = new Color(0.10f, 0.07f, 0.14f, 0.87f * Mathf.Clamp01(_age / 0.3f));
            _page.localScale = Vector3.one * Mathf.Min(1f, high / 1080f); // Very wide screens are not as high.

            // "Level 1" drops in and "Clear!" is stamped next to it, like the logo on the title screen.
            var drop = 1f - HudView.Bounce(Mathf.Clamp01((_age - TopFrom) / 0.6f));
            _top.anchoredPosition = new Vector2(-322, WordsAt + drop * 420f + Mathf.Sin(t * 1.6f) * 3f);
            _top.localRotation = Quaternion.Euler(0, 0, 1f + Mathf.Sin(t * 1.1f) * 0.7f);
            Stamp(_big, _age, StampFrom, StampedAt);
            _big.anchoredPosition = new Vector2(336, WordsAt + Mathf.Sin(t * 1.6f + 1f) * 3f);
            _big.localRotation = Quaternion.Euler(0, 0, -1f + Mathf.Sin(t * 1.3f + 2f) * 0.8f);
            if (!_stamped && _age >= StampedAt) { _stamped = true; Stamps++; }

            _ruler.anchoredPosition = new Vector2(-2000f * (1f - Land((_age - RulerFrom) / 0.45f)), -204);
            _ruler.localRotation = Quaternion.Euler(0, 0, -0.5f);
            var count = Count(_age - RulerFrom - 0.3f); var seconds = Mathf.FloorToInt(sim.Team.Ticks / 60f * count);
            _team[0].text = (seconds / 60).ToString(CultureInfo.InvariantCulture) + ":" + (seconds % 60).ToString("00", CultureInfo.InvariantCulture);
            _team[1].text = Number(sim.Team.Hits * count); _team[2].text = Number(sim.Team.BestStreak * count); _team[3].text = Number(sim.Team.KOs * count);

            for (var i = 0; i < sim.Results.Count; i++) RenderCard(i, sim.Results[i], sim, t);
            RenderScraps(t, high);

            var ready = sim.PhaseTicks > sim.Tuning.ResultsLockTicks;
            var shout = Land((_age - StampedAt) / 0.4f);
            _shout.gameObject.SetActive(!ready && _age > StampedAt);
            _shout.rectTransform.localScale = Vector3.one * shout;
            _again.gameObject.SetActive(ready);
            _again.localScale = Vector3.one * (1f + Mathf.Sin(t * 4f) * 0.025f);
            _late.text = Latecomers(sim);
        }

        private void Begin(GameSim sim)
        {
            _age = 0f; _stamped = false; Stamps = Papers = 0;
            for (var i = 0; i < _cards.Length; i++)
            {
                var c = _cards[i]; var used = i < sim.Results.Count;
                c.Root.gameObject.SetActive(used); c.Landed = c.Starred = false;
                if (!used) continue;
                var r = sim.Results[i]; var hero = _config.heroes[r.HeroIndex]; var mine = _config.playerColors[r.Slot];
                c.Paper.color = Color.Lerp(mine, Color.white, 0.84f); c.Burst.color = Color.Lerp(mine, Color.white, 0.25f); c.Ribbon.color = mine;
                c.Feat.color = Color.Lerp(mine, Ink, 0.45f);
                c.Hero.sprite = hero.sticker != null ? hero.sticker : hero.sprite;
                c.Name.text = "<color=#" + ColorUtility.ToHtmlStringRGB(mine * 0.85f) + ">P" + (r.Slot + 1) + "</color>  " + hero.displayName;
                c.Title.text = r.Title.ToUpperInvariant();
            }
        }

        private void RenderCard(int i, MvpRow r, GameSim sim, float t)
        {
            var c = _cards[i]; var from = CardsFrom + i * CardEvery; var n = sim.Results.Count;
            var wide = n == 4 ? 460f : 490f; var x = (i - (n - 1) * 0.5f) * wide;
            c.Root.anchoredPosition = new Vector2(x, CardTop - 1100f * (1f - Land((_age - from) / CardTime)));
            c.Root.localRotation = Quaternion.Euler(0, 0, i % 2 == 0 ? 0.9f : -0.9f);
            if (!c.Landed && _age >= from + CardTime * 0.6f) { c.Landed = true; Papers++; }

            // The heroes hop for joy, and the best player's the highest.
            var hop = Mathf.Abs(Mathf.Sin(t * 3.4f + i * 0.9f)); var squash = (1f - hop) * (1f - hop) * 0.05f;
            c.Sticker.anchoredPosition = new Vector2(0, -258f + hop * (r.IsMvp ? 20f : 9f));
            c.Sticker.localScale = new Vector3(1f + squash, 1f - squash, 1f);
            c.Sticker.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 1.7f + i) * 2.5f);

            var s = sim.Slots[r.Slot]; var count = Count(_age - from - CardTime);
            c.Feat.text = !s.Occupied ? "See you soon!" : s.StartHeld > sim.Tuning.StartTapTicks ? "Keep holding to leave..." : s.Away ? "Controller lost: press A" : Praise(r);
            c.Numbers[0].text = Number(r.Stats.KOs * count); c.Numbers[1].text = Number(r.Stats.Hits * count); c.Numbers[2].text = Number(r.Stats.BestStreak * count);
            c.Numbers[3].text = Number(r.Stats.Damage * count); c.Numbers[4].text = Number(r.Stats.Revives * count); c.Numbers[5].text = Number(r.Stats.TeamHeals * count);

            if (!r.IsMvp) { c.Star.gameObject.SetActive(false); return; }
            Stamp(c.Star, _age, StarFrom, StarFrom + StarTime);
            c.Star.localRotation = Quaternion.Euler(0, 0, -11f + Mathf.Sin(t * 2.2f) * 4f);
            if (!c.Starred && _age >= StarFrom + StarTime) { c.Starred = true; Stamps++; }
        }

        private static string Praise(MvpRow r)
        {
            var many = Mathf.RoundToInt(Mvp.Amount(r.Stats, r.Feat)); var number = Number(many);
            switch (r.Feat)
            {
                case Feat.Revives: return many == 1 ? "Helped a friend back up!" : "Helped friends up " + number + " times!";
                case Feat.TeamHeals: return "Shared " + number + " health!";
                case Feat.KOs: return many == 1 ? "Bopped a scribble!" : "Bopped " + number + " scribbles!";
                case Feat.Streak: return many == 1 ? "Landed a hit!" : number + " hits in a row!";
                case Feat.Damage: return number + " damage done!";
                case Feat.Hits: return many == 1 ? "Landed a hit!" : "Landed " + number + " hits!";
                default: return "Never gave up!";
            }
        }

        /// <summary>Whoever joins now has no card yet, so they are told that it worked.</summary>
        private string Latecomers(GameSim sim)
        {
            _sb.Clear(); var n = 0;
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied || sim.Results.Exists(r => r.Slot == s.Index)) continue;
                _sb.Append(n++ > 0 ? " + P" : "P").Append(s.Index + 1);
            }
            return n == 0 ? "" : _sb.Append(n == 1 ? " joins the next round!" : " join the next round!").ToString();
        }

        /// <summary>Scraps of colored paper flutter down behind the cards.</summary>
        private void RenderScraps(float t, float high)
        {
            for (var i = 0; i < Scraps; i++)
            {
                float a = Mathf.Repeat(i * 0.6180f, 1f), b = Mathf.Repeat(i * 0.7548f, 1f);
                var fallen = (_age - StampedAt) * (150f + 130f * b) - a * high;
                _scraps[i].enabled = fallen > 0f;
                if (fallen <= 0f) continue;
                var r = _scraps[i].rectTransform;
                r.anchoredPosition = new Vector2((b - 0.5f) * 1900f + Mathf.Sin(t * (1.3f + a) + i) * 46f, 40f - Mathf.Repeat(fallen, high + 80f));
                r.localRotation = Quaternion.Euler(0, 0, t * (60f + 90f * a) * (i % 2 == 0 ? 1f : -1f));
                r.localScale = new Vector3(1f, Mathf.Cos(t * (3f + 2f * b) + i), 1f); // Turning over in the air.
            }
        }

        /// <summary>Comes down large, lands at its own size and shivers a little.</summary>
        private static void Stamp(RectTransform r, float age, float from, float landed)
        {
            r.gameObject.SetActive(age >= from);
            var near = Mathf.Clamp01((age - from) / (landed - from));
            var shiver = age > landed ? Mathf.Exp(-(age - landed) * 7f) * Mathf.Sin((age - landed) * 34f) * 0.09f : 0f;
            r.localScale = Vector3.one * (Mathf.Lerp(2.4f, 1f, near * near) + shiver);
        }

        /// <summary>From 0 to 1, a little past it and back.</summary>
        private static float Land(float x)
        {
            x = Mathf.Clamp01(x) - 1f;
            return 1f + 2.1f * x * x * x + 1.1f * x * x;
        }

        private static float Count(float age) { var x = 1f - Mathf.Clamp01(age / CountTime); return 1f - x * x; }

        private static string Number(float value) => Mathf.RoundToInt(value).ToString("N0", CultureInfo.InvariantCulture);
    }
}
