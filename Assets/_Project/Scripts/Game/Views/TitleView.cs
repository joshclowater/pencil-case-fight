using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// The scene behind the logo: the heroes take turns showing off while The Scribbler gloats over the pencil
    /// case. When someone presses start, the villains run for it. Only a show; the rules know nothing about it.
    /// </summary>
    public sealed class TitleView : MonoBehaviour
    {
        private sealed class Actor { public Fighter Body; public PlayerSlot Slot; public FighterView View; }

        private const float Tick = 1f / 60f, EscapeSeconds = 2.2f;
        private static readonly MoveId[] Tricks = { MoveId.Finisher, MoveId.None, MoveId.Launcher, MoveId.Sweep };

        private GameConfig _config;
        private Effects _effects;
        private readonly List<Actor> _heroes = new List<Actor>();
        private readonly List<Actor> _villains = new List<Actor>();
        private SpriteRenderer _case, _caseShadow;
        private float _time, _show, _escape;
        private int _turn;
        private bool _wasOn;

        public void Init(GameConfig config)
        {
            _config = config;
            _effects = new Effects(transform, config.art);
        }

        /// <summary>Call every frame. Builds the scene when the title appears and clears it after the escape.</summary>
        public void Render(bool onTitle)
        {
            var dt = Mathf.Min(Time.deltaTime, 0.1f);
            if (onTitle && !_wasOn) Build();
            if (!onTitle && _wasOn) Escape();
            _wasOn = onTitle;
            _effects.Step(dt);
            if (_villains.Count == 0) return;
            if (!onTitle && (_escape -= dt) <= 0f) { Clear(); return; }

            _show += dt;
            if (onTitle && _show > 1.7f) { _show = 0f; Perform(_heroes[_turn++ % _heroes.Count]); }
            for (_time += dt; _time >= Tick; _time -= Tick)
            {
                foreach (var a in _heroes) Step(a.Body);
                foreach (var a in _villains) Step(a.Body);
            }
            if (onTitle)
                for (var i = 2; i < _villains.Count; i++) // The little ones keep dashing past behind the heroes.
                {
                    var b = _villains[i].Body;
                    if (b.Pos.X > 13f) b.Pos.X = b.PrevPos.X = -13f - i * 2f;
                }
            foreach (var a in _heroes) a.View.Render(a.Body, a.Slot, 1f, dt);
            foreach (var a in _villains) a.View.Render(a.Body, null, 1f, dt);
            CarryCase();
        }

        private void Build()
        {
            Clear();
            _show = 0.4f; _time = 0f; _turn = 0;
            var count = _config.heroes.Length;
            for (var i = 0; i < count; i++)
            {
                var slot = new PlayerSlot(i % GameSim.MaxPlayers) { Occupied = true, HeroIndex = i };
                var x = (i - (count - 1) * 0.5f) * 3.2f;
                _heroes.Add(Add(slot.Body, slot, new Vec3(x, 0, 1.35f + (i % 2) * 0.35f), x < 0 ? 1 : -1));
            }
            _villains.Add(Villain(EnemyKind.Boss, 5.75f, 5.3f, -1, 0f));
            _villains.Add(Villain(EnemyKind.Brute, -5.9f, 5.3f, 1, 0f));
            _villains.Add(Villain(EnemyKind.Grunt, -11f, 3.7f, 1, 3.6f));
            _villains.Add(Villain(EnemyKind.Grunt, -12.6f, 4.0f, 1, 3.6f));

            _caseShadow = Draw.Sprite(transform, "Case Shadow", _config.art.shadow, _config.art.cutout, ViewMap.ShadowOrder, new Color(0.25f, 0.16f, 0.1f, 0.3f));
            _case = Draw.Sprite(transform, "Pencil Case", _config.art.pencilCase, _config.art.cutout, 0, Color.white);
            CarryCase();
        }

        private Actor Villain(EnemyKind kind, float x, float z, int facing, float run)
        {
            var def = _config.content.Enemy(kind);
            var body = new Fighter { Id = 100 + _villains.Count, Def = def, BodyHalf = def.BodyHalf, Vel = new Vec3(run, 0, 0) };
            return Add(body, null, new Vec3(x, 0, z), facing);
        }

        private Actor Add(Fighter f, PlayerSlot slot, Vec3 at, int facing)
        {
            f.Pos = f.PrevPos = at; f.Facing = facing; f.Hp = f.MaxHp = 100;
            var view = new GameObject("Actor").AddComponent<PuppetFighterView>();
            view.transform.SetParent(transform, false);
            view.HidePlayerMarks = true;
            view.Setup(_config, f, slot, _effects);
            return new Actor { Body = f, Slot = slot, View = view };
        }

        private void Perform(Actor a)
        {
            var f = a.Body;
            if (f.State != FighterState.Free || f.Airborne) return;
            var trick = Tricks[(_turn - 1) / _heroes.Count % Tricks.Length];
            if (trick == MoveId.None) f.Vel.Y = _config.content.Tuning.JumpVelocity;
            else f.StartMove(_config.content.HeroMove(trick));
        }

        /// <summary>Just enough of the rules to act out a pose.</summary>
        private void Step(Fighter f)
        {
            f.PrevPos = f.Pos;
            f.StateTicks++;
            if (f.State == FighterState.Attack)
            {
                f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f;
                if (f.MoveTime >= f.Move.Duration) f.Set(FighterState.Free);
            }
            if (f.Airborne) f.Vel.Y -= _config.content.Tuning.Gravity * Tick;
            f.Pos += f.Vel * Tick;
            if (f.Pos.Y <= 0f && f.Vel.Y <= 0f) { f.Pos.Y = 0f; f.Vel.Y = 0f; }
        }

        private void CarryCase()
        {
            if (_case == null) return;
            var boss = _villains[0].Body;
            var running = Mathf.Abs(boss.Vel.X) > 0.1f;
            var bob = running ? Mathf.Abs(Mathf.Sin(Time.time * 11f)) * 0.2f : Mathf.Abs(Mathf.Sin(Time.time * 2.6f)) * 0.22f;
            var at = ViewMap.World(boss.Pos) + new Vector3(boss.Facing * 1.75f, 1.05f + bob, -0.02f);
            _case.transform.SetPositionAndRotation(at, ViewMap.Upright * Quaternion.Euler(0, 0, Mathf.Sin(Time.time * (running ? 14f : 2.6f)) * 7f - 8f * boss.Facing));
            var size = _case.sprite.bounds.size;
            Draw.Size(_case, 1.75f, 1.75f * size.y / size.x);
            _case.sortingOrder = ViewMap.Order(boss.Pos.Z) + 4;
            _caseShadow.transform.SetPositionAndRotation(new Vector3(at.x, 0f, at.z), ViewMap.Flat);
            Draw.Size(_caseShadow, 1.7f, 0.8f);
        }

        private void Escape()
        {
            _escape = EscapeSeconds;
            // The real heroes are dropping in now, so their stand-ins leave in a puff.
            foreach (var a in _heroes) { _effects.Sparkles(ViewMap.World(a.Body.Pos) + Vector3.up, 6, Color.white); Destroy(a.View.gameObject); }
            _heroes.Clear();
            foreach (var a in _villains)
            {
                a.Body.Set(FighterState.Free);
                a.Body.Facing = 1;
                a.Body.Vel = new Vec3(a.Body.Def.Kind == EnemyKind.Boss ? 7f : 10f, 0, 0);
            }
        }

        private void Clear()
        {
            foreach (var a in _heroes) Destroy(a.View.gameObject);
            foreach (var a in _villains) Destroy(a.View.gameObject);
            _heroes.Clear(); _villains.Clear();
            if (_case != null) { Destroy(_case.gameObject); Destroy(_caseShadow.gameObject); }
            _case = null;
        }
    }
}
