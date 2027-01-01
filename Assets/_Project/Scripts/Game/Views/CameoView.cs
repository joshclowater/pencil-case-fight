using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Reminds everyone what this is about: now and then the boss of the level dashes ahead with what was stolen. Only a show, like
    /// the title. The rules know nothing about it, and it never appears together with the real boss.
    /// </summary>
    public sealed class CameoView : MonoBehaviour
    {
        private const float Tick = 1f / 60f, Speed = 8.5f, Longest = 6f;

        private GameConfig _config;
        private Effects _effects;
        private Fighter _boss;
        private PuppetFighterView _view;
        private Prop _treasure;
        private SpriteRenderer _treasureShadow;
        private LevelArt _look;
        private Terrain _terrain;
        private GamePhase _phase = GamePhase.Title;
        private float _time, _age, _dust;
        private bool _second;

        public void Init(GameConfig config, Effects effects) { _config = config; _effects = effects; }

        /// <summary>DeltaTime is 0 while the game is paused.</summary>
        public void Render(GameSim sim, float cameraX, float dt)
        {
            // Every run has its own terrain.
            var fresh = _terrain != sim.Stage.Terrain;
            if (fresh) { End(); _terrain = sim.Stage.Terrain; _second = false; _look = _config.art.diorama.Level(sim.LevelIndex); }
            // The opening scene has just shown it as well, unless somebody skipped it.
            var start = (fresh || _phase == GamePhase.Intro) && sim.Phase == GamePhase.Playing && !sim.SawIntro;
            _phase = sim.Phase;
            if (_terrain.Flat || sim.Phase == GamePhase.Title || sim.Phase == GamePhase.Select) { End(); return; }
            if (!_second && _look.cameoAt > 0f && cameraX >= _look.cameoAt) { _second = true; start = true; }
            if (HasBoss(sim)) { End(); return; }
            if (start) Begin(cameraX + sim.Tuning.HalfWidth * 0.6f, BossOf(sim.Level));
            if (_boss == null) return;

            _age += dt;
            for (_time += dt; _time >= Tick; _time -= Tick) Step(sim.Tuning.Gravity);
            if (_boss.Pos.X > cameraX + sim.Tuning.HalfWidth + 2.8f || _age > Longest) { End(); return; }
            var alpha = _time / Tick;
            _view.Render(_boss, null, alpha, dt);
            Carry(ViewMap.World(_boss.PrevPos, _boss.Pos, alpha));
            if (dt <= 0f || (_dust -= dt) > 0f || _boss.Airborne) return;
            _dust = 0.08f;
            _effects.Dust(ViewMap.World(_boss.Pos) + Vector3.left * 0.6f, -1.6f, 1);
        }

        private static bool HasBoss(GameSim sim)
        {
            foreach (var f in sim.Fighters) if (f.Def != null && f.Def.Rank == EnemyRank.Boss) return true;
            return false;
        }

        /// <summary>Whoever waits at the end of this level, or null.</summary>
        private EnemyDef BossOf(LevelDef level)
        {
            foreach (var w in level.Arenas[level.Arenas.Length - 1].Waves)
                foreach (var g in w.Groups) { var def = _config.content.Enemy(g.Kind); if (def.Rank == EnemyRank.Boss) return def; }
            return null;
        }

        private void Begin(float x, EnemyDef def)
        {
            End();
            if (def == null) return;
            var z = _terrain.Middle(x); var floor = _terrain.Floor(x, z);
            _boss = new Fighter { Id = 100, Def = def, BodyHalf = def.BodyHalf, Hp = 100, MaxHp = 100, Facing = 1, Vel = new Vec3(Speed, 0, 0), Pos = new Vec3(x, floor, z), Ground = floor };
            _boss.PrevPos = _boss.Pos;
            _view = new GameObject("Cameo Boss").AddComponent<PuppetFighterView>();
            _view.transform.SetParent(transform, false);
            _view.HidePlayerMarks = true;
            _view.Setup(_config, _boss, null, _effects);
            var art = _config.art;
            _treasureShadow = Draw.Sprite(transform, "Treasure Shadow", art.shadow, art.cutout, ViewMap.ShadowOrder, new Color(0.20f, 0.11f, 0.06f, 0.3f));
            var size = new Vector3(_look.treasureSize.x, _look.treasureSize.y, 0.3f);
            _treasure = new Prop(transform, art.diorama, _look.Find(_look.treasure) ?? new LevelPart { name = _look.treasure, order = PartOrder.Loose, size = size }, 0);
            _time = _age = _dust = 0f;
        }

        /// <summary>Just enough of the rules to run, hop onto whatever comes and drop off again.</summary>
        private void Step(float gravity)
        {
            var f = _boss;
            f.PrevPos = f.Pos; f.StateTicks++;
            var air = f.Airborne;
            var ahead = NextStep(f);
            if (!air && ahead > f.Pos.Y + 0.1f) { f.Vel.Y = Mathf.Sqrt(2f * gravity * (ahead - f.Pos.Y + 0.5f)); air = true; }
            f.Pos.X += Speed * Tick;
            f.Ground = _terrain.Floor(f.Pos.X, f.Pos.Z);
            if (air) { f.Vel.Y -= gravity * Tick; f.Pos.Y += f.Vel.Y * Tick; }
            else if (f.Pos.Y - f.Ground < 0.3f) f.Pos.Y = f.Ground; // Keeps its feet on slopes.
            if (f.Pos.Y > f.Ground) return;
            f.Pos.Y = f.Ground;
            if (f.Vel.Y < 0f) f.Vel.Y = 0f;
        }

        /// <summary>The top of the next edge to hop onto, seen early enough to be up there in time. Slopes are simply walked.</summary>
        private float NextStep(Fighter f)
        {
            const float stride = 0.3f;
            var before = f.Pos.Y;
            for (var i = 1; i <= 5; i++)
            {
                var y = _terrain.Floor(f.Pos.X + i * stride, f.Pos.Z);
                if (y > before + 0.25f) return y;
                before = y;
            }
            return f.Pos.Y;
        }

        private void Carry(Vector3 at)
        {
            var bob = Mathf.Abs(Mathf.Sin(Time.time * 11f)) * 0.2f;
            // Held by its end, in front of the flat villain. Something long rocks less, for its ends are far out.
            var size = _look.treasureSize; var swing = Mathf.Min(7f, 19f / size.x);
            var held = at + new Vector3(Mathf.Max(2.1f, 0.65f + size.x * 0.5f), 0.5f + bob, -0.17f * size.x);
            _treasure.Place(held, Quaternion.Euler(0, 0, Mathf.Sin(Time.time * 14f) * swing - swing - 0.5f), Vector3.one);
            _treasure.Order = ViewMap.Order(at.z) + 4;
            StandIn.Flat(_treasureShadow, new Vector3(held.x, _terrain.Floor(held.x, held.z), held.z), Mathf.Max(1.7f, size.x * 0.6f), Mathf.Max(0.8f, size.x * 0.25f));
            _treasureShadow.sortingOrder = ViewMap.OnFloor(_terrain, _treasureShadow.transform.position, ViewMap.ShadowOrder);
        }

        public void End()
        {
            if (_boss == null) return;
            _boss = null;
            Destroy(_view.gameObject); Destroy(_treasure.Go); Destroy(_treasureShadow.gameObject);
        }
    }
}
