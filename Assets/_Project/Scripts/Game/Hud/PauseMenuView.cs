using PencilCase.Game.Config;
using PencilCase.Game.Input;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>
    /// Compact crayon-card pause menu with Resume, Controls and Exit. Built and driven by HudView;
    /// navigation and actions live in GameSim.
    /// </summary>
    public sealed class PauseMenuView
    {
        private static readonly string[] Labels = { "Resume", "Controls", "Exit" };
        private static readonly float[] RowY = { 54f, -24f, -102f };
        private static readonly float[] PillTilt = { 1.1f, -0.9f, 0.8f };
        private static readonly Color DimInk = new Color(0.38f, 0.36f, 0.43f);
        private static readonly Vector2 CardSize = new Vector2(492f, 392f);

        private readonly ArtSet _art;
        private readonly Font _font;
        private readonly RectTransform _canvas, _card, _title, _pill, _arrow;
        private readonly Image _shade;
        private readonly Text[] _items = new Text[Labels.Length];
        private bool _wasCard, _wasMenu;
        private PauseItem _lastItem;
        private float _shadeAlpha, _cardAge, _pop, _pillY;

        public PauseMenuView(RectTransform canvas, GameConfig config, Font font)
        {
            _canvas = canvas; _art = config.art; _font = _art.letters != null ? _art.letters : font;
            var middle = new Vector2(0.5f, 0.5f);

            var root = HudView.Rect(canvas, "Pause Menu", Vector2.zero, middle, Vector2.zero);
            root.anchorMin = Vector2.zero; root.anchorMax = Vector2.one; root.offsetMin = root.offsetMax = Vector2.zero;

            _shade = HudView.Img(root, "Shade", _art.square, Color.clear, Vector2.zero, middle, Vector2.zero);
            _shade.rectTransform.anchorMin = Vector2.zero; _shade.rectTransform.anchorMax = Vector2.one;
            _shade.rectTransform.offsetMin = _shade.rectTransform.offsetMax = Vector2.zero;

            var page = _art.pausePage != null ? _art.pausePage : _art.captainCard;
            _card = HudView.Rect(root, "Card", Vector2.zero, middle, CardSize);
            HudView.Img(_card, "Page", page, Color.white, Vector2.zero, middle, CardSize);

            var titleHeight = 108f;
            var titleWidth = _art.cardPaused != null ? titleHeight * _art.cardPaused.rect.width / _art.cardPaused.rect.height : 310f;
            _title = HudView.Img(_card, "Title", _art.cardPaused, Color.white, new Vector2(0f, 166f), middle, new Vector2(titleWidth, titleHeight)).rectTransform;

            _pill = HudView.Img(_card, "Highlight", _art.startCard, Color.white, new Vector2(0f, RowY[0]), middle, new Vector2(300f, 68f)).rectTransform;
            _arrow = HudView.Img(_card, "Arrow", _art.pickArrow, Color.white, new Vector2(-176f, RowY[0]), middle, new Vector2(42f, 42f)).rectTransform;

            for (var i = 0; i < Labels.Length; i++)
                _items[i] = HudView.Txt(_font, _card, Labels[i], Labels[i], 40, new Vector2(0f, RowY[i]), middle, new Vector2(280f, 60f), TextAnchor.MiddleCenter, HudView.Ink);

            _shade.gameObject.SetActive(false);
            _card.gameObject.SetActive(false);
        }

        public void Render(GameSim sim, InputHub input)
        {
            var paused = sim.Paused == PauseReason.Player;
            var card = paused && !sim.PauseControls;
            var dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);

            _shadeAlpha = Mathf.MoveTowards(_shadeAlpha, paused ? 1f : 0f, dt * 8f);
            _shade.gameObject.SetActive(_shadeAlpha > 0.001f);
            if (_shadeAlpha > 0.001f) _shade.color = new Color(0.11f, 0.09f, 0.15f, 0.36f * _shadeAlpha);

            if (card && !_wasCard)
            {
                _cardAge = 0f;
                _pop = 1f;
                _pillY = RowY[(int)sim.PauseSelection];
                _lastItem = sim.PauseSelection;
            }
            if (!paused && _wasMenu) _cardAge = 0f;
            _wasCard = card; _wasMenu = paused;

            _card.gameObject.SetActive(card);
            if (!card) return;

            var sel = (int)sim.PauseSelection;
            if (sim.PauseSelection != _lastItem) { _lastItem = sim.PauseSelection; _pop = 1f; }
            _cardAge += dt;
            _pop = Mathf.MoveTowards(_pop, 0f, dt * 6f);
            _pillY = Mathf.Lerp(_pillY, RowY[sel], 1f - Mathf.Exp(-dt * 28f));

            var fit = Mathf.Min(1f, _canvas.rect.height / 760f);
            var appear = Land(_cardAge / 0.22f);
            _card.localScale = Vector3.one * (fit * Mathf.Lerp(0.86f, 1f, appear));
            _card.localRotation = Quaternion.Euler(0f, 0f, -1.2f);

            var t = Time.unscaledTime;
            _title.localRotation = Quaternion.Euler(0f, 0f, 1.2f + Mathf.Sin(t * 1.5f) * 0.6f);

            var popScale = 1f + Mathf.Sin(_pop * Mathf.PI) * 0.05f;
            _pill.anchoredPosition = new Vector2(0f, _pillY);
            _pill.localScale = Vector3.one * popScale;
            _pill.localRotation = Quaternion.Euler(0f, 0f, PillTilt[sel]);

            _arrow.anchoredPosition = new Vector2(-176f + Mathf.Sin(t * 6f) * 4f, _pillY);
            _arrow.localScale = Vector3.one * (1f + Mathf.Sin(_pop * Mathf.PI) * 0.14f);

            for (var i = 0; i < _items.Length; i++)
            {
                var active = i == sel;
                _items[i].fontSize = active ? 42 : 38;
                _items[i].color = active ? HudView.Ink : DimInk;
                _items[i].rectTransform.localScale = Vector3.one * (active ? popScale : 1f);
            }
        }

        /// <summary>The scheme of whoever opened or last moved the pause menu, falling back to any seated player.</summary>
        internal static string ActiveScheme(GameSim sim, InputHub input)
        {
            var scheme = input.Scheme(sim.PauseBy);
            if (scheme != null) return scheme;
            for (var i = 0; i < GameSim.MaxPlayers; i++)
                if (sim.Slots[i].Occupied && !sim.Slots[i].Away)
                {
                    scheme = input.Scheme(i);
                    if (scheme != null) return scheme;
                }
            return InputHub.PadScheme;
        }

        /// <summary>From 0 to 1, a little past it and back.</summary>
        private static float Land(float x)
        {
            x = Mathf.Clamp01(x) - 1f;
            return 1f + 2.1f * x * x * x + 1.1f * x * x;
        }
    }
}
