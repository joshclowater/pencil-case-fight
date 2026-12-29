using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// A single drawing brought to life with squash, tilt and flashes. Shows everything needed to judge combat:
    /// shadow, facing, swing, hit flash, invincibility blink, block shield and enemy warnings.
    /// </summary>
    public sealed class CutoutFighterView : FighterView
    {
        private static readonly int FlashId = Shader.PropertyToID("_Flash");
        private static readonly int FlashColorId = Shader.PropertyToID("_FlashColor");
        private static readonly Color Ink = new Color(0.23f, 0.22f, 0.26f);

        private GameConfig _config;
        private Transform _pivot;
        private SpriteRenderer _body, _shadow, _ring, _swoosh, _shield, _marker, _markerFill;
        private MaterialPropertyBlock _block;
        private float _artHeight = 1.8f, _flash, _pop, _walk;
        private bool _facesLeft;
        private int _hero = -1;

        public override void Setup(GameConfig config, Fighter f, PlayerSlot slot)
        {
            _config = config;
            _block = new MaterialPropertyBlock();
            var m = config.cutout;
            _shadow = Draw.Sprite(transform, "Shadow", config.disc, m, ViewMap.ShadowOrder, new Color(0.15f, 0.15f, 0.25f, 0.35f));
            _pivot = new GameObject("Pivot").transform;
            _pivot.SetParent(transform, false);
            _body = Draw.Sprite(_pivot, "Body", null, m, 0, Color.white);
            _swoosh = Draw.Sprite(transform, "Swing", config.swoosh, m, 0, Color.white);
            if (slot != null)
            {
                _ring = Draw.Sprite(transform, "Player Ring", config.ring, m, ViewMap.ShadowOrder + 1, config.playerColors[slot.Index]);
                _shield = Draw.Sprite(transform, "Shield", config.ring, m, 0, new Color(0.45f, 0.75f, 1f, 0.9f));
            }
            else
            {
                _marker = Draw.Sprite(transform, "Warning", config.square, m, ViewMap.MarkerOrder, new Color(0.95f, 0.25f, 0.2f, 0.22f));
                _markerFill = Draw.Sprite(transform, "Warning Fill", config.square, m, ViewMap.MarkerOrder + 1, new Color(0.95f, 0.25f, 0.2f, 0.35f));
                var look = config.Look(f.Def.Kind);
                SetArt(look.sprite, look.artHeight, look.artFacesLeft);
            }
        }

        private void SetArt(Sprite sprite, float height, bool facesLeft)
        {
            _body.sprite = sprite; _artHeight = height; _facesLeft = facesLeft;
        }

        public override void OnHit() { _flash = 1f; _pop = 1f; }
        public override void OnBlocked() { _pop = 0.6f; }

        public override void Render(Fighter f, PlayerSlot slot, float alpha, float dt)
        {
            if (slot != null && _hero != slot.HeroIndex)
            {
                if (_hero >= 0) _pop = 1f;
                _hero = slot.HeroIndex;
                var p = _config.heroes[_hero];
                SetArt(p.sprite, p.artHeight, p.artFacesLeft);
            }

            _flash = Mathf.MoveTowards(_flash, 0f, dt * 9f);
            _pop = Mathf.MoveTowards(_pop, 0f, dt * 6f);

            var pos = ViewMap.World(f.PrevPos, f.Pos, f.Freeze > 0 ? 1f : alpha);
            var order = ViewMap.Order(pos.z);
            var ground = new Vector3(pos.x, 0f, pos.z);

            var shadowScale = Mathf.Lerp(1f, 0.55f, Mathf.Clamp01(pos.y / 4f));
            _shadow.transform.SetPositionAndRotation(ground, ViewMap.Flat);
            Draw.Size(_shadow, f.BodyHalf.X * 3.2f * shadowScale, f.BodyHalf.X * 2.2f * shadowScale);

            Pose(f, dt, out var tilt, out var sx, out var sy, out var lift, out var push);
            var shake = f.Freeze > 0 && (f.State == FighterState.Hitstun || f.State == FighterState.Launched)
                ? Mathf.Sin(Time.time * 90f) * 0.07f : 0f;

            _pivot.SetPositionAndRotation(pos + new Vector3(push * f.Facing + shake, lift, 0f), ViewMap.Upright * Quaternion.Euler(0, 0, -tilt * f.Facing));
            var scale = _artHeight / Mathf.Max(0.01f, _body.sprite.bounds.size.y);
            var flip = (f.Facing < 0) == _facesLeft ? 1f : -1f;
            var bump = 1f + _pop * 0.12f;
            _pivot.localScale = new Vector3(scale * sx * flip * bump, scale * sy * bump, 1f);
            // Rolls and tumbles turn around the middle; leaning turns around the feet.
            if (f.State == FighterState.Dodge || f.State == FighterState.Launched || f.State == FighterState.Knockdown ||
                f.State == FighterState.Downed || f.State == FighterState.Dead)
            {
                var mid = _artHeight * 0.5f;
                var up = _pivot.rotation * Vector3.up;
                _pivot.position += ViewMap.Upright * Vector3.up * mid - up * mid;
            }
            _body.sortingOrder = order;

            Paint(f, slot);
            DrawSwing(f, pos, order);
            if (slot != null) DrawHeroExtras(f, slot, ground, pos, order);
            else DrawWarning(f, pos);
        }

        /// <summary>Poses are worked out from the game state, so they can never fall out of step with the rules.</summary>
        private void Pose(Fighter f, float dt, out float tilt, out float sx, out float sy, out float lift, out float push)
        {
            tilt = 0f; sx = 1f; sy = 1f; lift = 0f; push = 0f;
            switch (f.State)
            {
                case FighterState.Free:
                    if (f.Airborne)
                    {
                        var stretch = Mathf.Clamp(f.Vel.Y * 0.012f, -0.1f, 0.14f);
                        sy = 1f + stretch; sx = 1f - stretch;
                        tilt = Mathf.Clamp(-f.Vel.Y * 0.8f, -8f, 10f);
                        break;
                    }
                    var speed = Mathf.Abs(f.Vel.X) + Mathf.Abs(f.Vel.Z);
                    if (speed > 0.2f)
                    {
                        _walk += dt * (6f + speed * 1.6f);
                        lift = Mathf.Abs(Mathf.Sin(_walk)) * 0.13f;
                        tilt = Mathf.Sin(_walk) * 6f + 3f;
                    }
                    else sy = 1f + Mathf.Sin(Time.time * 3f + f.Id) * 0.015f;
                    break;

                case FighterState.Attack:
                    var h = f.Move.Hits[0];
                    if (f.Move.Id == MoveId.Spin) { sx = Mathf.Cos(f.MoveTime * 0.9f); break; }
                    if (f.MoveTime < h.From)
                    {
                        var wind = f.MoveTime / h.From;
                        tilt = -14f * wind; sx = 1f + 0.08f * wind; sy = 1f - 0.12f * wind; push = -0.12f * wind;
                        if (!f.IsHero && wind > 0.6f) push += Mathf.Sin(Time.time * 60f) * 0.04f;
                    }
                    else
                    {
                        var last = f.Move.Hits[f.Move.Hits.Length - 1];
                        var ease = 1f - Mathf.Clamp01((f.MoveTime - last.To) / Mathf.Max(1f, f.Move.Duration - last.To));
                        tilt = (f.Move.Id == MoveId.Launcher ? -28f : 20f) * ease;
                        push = 0.3f * ease; sx = 1f + 0.14f * ease; sy = 1f - 0.06f * ease;
                        if (f.Move.Id == MoveId.Dive) tilt = 38f;
                    }
                    break;

                case FighterState.Dodge: tilt = Mathf.Clamp01(f.StateTicks / 20f) * 360f; sx = sy = 0.86f; break;
                case FighterState.Block: sy = 0.86f; sx = 1.08f; tilt = -4f; break;
                case FighterState.Hitstun: tilt = -16f; sx = 0.94f; break;
                case FighterState.Launched: tilt = -f.StateTicks * 11f; break;
                case FighterState.Knockdown:
                case FighterState.Downed: tilt = -88f; sy = 0.92f; break;
                case FighterState.Dead: tilt = -Mathf.Min(f.StateTicks * 14f, 270f); break;
                case FighterState.Tired: sy = 0.86f + Mathf.Sin(Time.time * 7f) * 0.03f; sx = 1.08f; tilt = 6f; break;
                case FighterState.Ultimate:
                    var grow = f.UltimateFired ? 1.25f : 1f + Mathf.PingPong(f.StateTicks * 0.05f, 0.25f);
                    sx = sy = grow; lift = 0.3f;
                    break;
            }
        }

        private void Paint(Fighter f, PlayerSlot slot)
        {
            var c = Color.white;
            if (f.State == FighterState.Downed) c = new Color(0.6f, 0.6f, 0.65f);
            else if (f.State == FighterState.Dead) c.a = Mathf.Clamp01(1f - (f.StateTicks - 20f) / 25f);
            else if (f.State == FighterState.Tired) c = new Color(0.8f, 0.85f, 1f);
            if (slot != null && slot.Away) c.a = 0.35f;
            else if (f.IsHero && f.Invuln > 0 && f.State != FighterState.Dodge && f.State != FighterState.Launched && (f.Invuln / 4) % 2 == 0) c.a = 0.45f;
            _body.color = c;

            var flash = _flash; var flashColor = Color.white;
            if (f.Telegraphing)
            {
                var near = f.MoveTime / f.Move.Hits[0].From;
                flash = Mathf.Max(flash, 0.15f + 0.45f * near * Mathf.Abs(Mathf.Sin(f.MoveTime * 0.35f)));
                if (_flash <= 0f) flashColor = new Color(1f, 0.25f, 0.2f);
            }
            _body.GetPropertyBlock(_block);
            _block.SetFloat(FlashId, flash);
            _block.SetColor(FlashColorId, flashColor);
            _body.SetPropertyBlock(_block);
        }

        private void DrawSwing(Fighter f, Vector3 pos, int order)
        {
            HitDef live = null;
            if (f.State == FighterState.Attack) foreach (var h in f.Move.Hits) if (f.IsActive(h)) live = h;
            _swoosh.enabled = live != null;
            if (live == null) return;
            var box = f.HitBox(live);
            _swoosh.transform.SetPositionAndRotation(ViewMap.World(box.Center) + (pos - ViewMap.World(f.Pos)), ViewMap.Upright);
            Draw.Size(_swoosh, box.Half.X * 2f, box.Half.Y * 2f);
            if (f.Facing < 0) { var s = _swoosh.transform.localScale; s.x = -s.x; _swoosh.transform.localScale = s; }
            _swoosh.color = f.IsHero ? new Color(1f, 0.92f, 0.4f, 0.85f) : new Color(1f, 0.4f, 0.35f, 0.8f);
            _swoosh.sortingOrder = order + 5;
        }

        private void DrawHeroExtras(Fighter f, PlayerSlot slot, Vector3 ground, Vector3 pos, int order)
        {
            _ring.transform.SetPositionAndRotation(ground, ViewMap.Flat);
            Draw.Size(_ring, 1.5f, 1.0f);
            _ring.enabled = slot.Vital != Vital.Out;

            _shield.enabled = f.State == FighterState.Block;
            if (!_shield.enabled) return;
            _shield.transform.SetPositionAndRotation(pos + new Vector3(0, 0.95f, 0), ViewMap.Upright);
            var size = 2.4f + _pop * 0.5f;
            Draw.Size(_shield, size, size);
            _shield.sortingOrder = order + 6;
        }

        /// <summary>The red floor area is the real hit area, so what a child sees is exactly what is dangerous.</summary>
        private void DrawWarning(Fighter f, Vector3 pos)
        {
            _marker.enabled = _markerFill.enabled = f.Telegraphing;
            if (!f.Telegraphing) return;
            var h = f.Move.Hits[0];
            var box = f.HitBox(h);
            var travel = f.Move.LungeSpeed * Mathf.Max(0f, f.Move.LungeTo - f.Move.LungeFrom) / 60f;
            var back = box.Center.X - box.Half.X * f.Facing;
            var length = box.Half.X * 2f + travel;
            var fill = Mathf.Clamp01(f.MoveTime / h.From);
            Lay(_marker, back, length, box, f.Facing);
            Lay(_markerFill, back, Mathf.Max(0.01f, length * fill), box, f.Facing);
        }

        private static void Lay(SpriteRenderer r, float back, float length, Box box, int facing)
        {
            r.transform.SetPositionAndRotation(new Vector3(back + length * 0.5f * facing, 0f, box.Center.Z), ViewMap.Flat);
            Draw.Size(r, length, box.Half.Z * 2f);
        }
    }
}
