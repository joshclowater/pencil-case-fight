using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    public enum StagePhase { Travel, Fighting, WaveBreak, Cleared, Training }

    public sealed class Pickup { public int Id; public Vec3 Pos; }

    /// <summary>
    /// Camera, arena locks and waves. "Is the wave over?" is worked out from who is alive on every tick and is
    /// never counted by events, so a missed event cannot leave an arena locked forever.
    /// </summary>
    public sealed class StageDirector
    {
        private sealed class GroupPlan { public EnemyKind Kind; public int Base, Target, Spawned; public float HpMul; }

        private readonly GameSim _sim;
        private readonly List<GroupPlan> _plan = new List<GroupPlan>();
        private int _timer, _spawnTimer, _lowTicks, _side = 1, _bossPickup;

        public StagePhase Phase { get; private set; }
        public float CameraX { get; private set; }
        public float PrevCameraX { get; private set; }
        public int ArenaIndex { get; private set; }
        public int WaveIndex { get; private set; }
        /// <summary>Goes up with every wave. Used to tell whether someone left during this one.</summary>
        public int WaveSerial { get; private set; }
        public int PlannedPlayers { get; private set; }
        public readonly List<Pickup> Pickups = new List<Pickup>();
        public bool ShowGo => Phase == StagePhase.Travel && ArenaIndex > 0;
        public bool Locked => Phase == StagePhase.Fighting || Phase == StagePhase.WaveBreak;
        public ArenaDef Arena => _sim.Content.Arenas[Math.Min(ArenaIndex, _sim.Content.Arenas.Length - 1)];

        public StageDirector(GameSim sim) { _sim = sim; }

        public void Restart(bool training)
        {
            Phase = training ? StagePhase.Training : StagePhase.Travel;
            CameraX = PrevCameraX = 0; ArenaIndex = 0; WaveIndex = 0; WaveSerial++;
            _plan.Clear(); Pickups.Clear(); _timer = 0; _lowTicks = 0; _bossPickup = 0;
        }

        public void Tick()
        {
            PrevCameraX = CameraX;
            switch (Phase)
            {
                case StagePhase.Travel: Travel(); break;
                case StagePhase.Fighting: Fight(); break;
                case StagePhase.WaveBreak: if (--_timer <= 0) StartWave(); break;
                case StagePhase.Training: Train(); break;
            }
            CollectPickups();
        }

        private void Travel()
        {
            var t = _sim.Tuning;
            float sum = 0, leader = float.MinValue; var n = 0;
            foreach (var s in _sim.Slots)
            {
                if (!s.Standing) continue;
                n++; sum += s.Body.Pos.X; leader = Math.Max(leader, s.Body.Pos.X);
            }
            if (n > 0)
            {
                // The leader pulls the view along, so one wandering child cannot hold everyone back.
                var target = Math.Max(sum / n, leader - t.HalfWidth * 0.3f);
                target = MathS.Clamp(target, CameraX, Arena.LockX); // Never scrolls backwards.
                CameraX = MathS.Toward(CameraX, target, t.CameraSpeed * Motor.Dt);
            }
            if (CameraX < Arena.LockX) return;
            _sim.Emit(SimEventType.ArenaLocked, null, null, ArenaIndex);
            WaveIndex = 0;
            StartWave();
        }

        private void StartWave()
        {
            var t = _sim.Tuning;
            WaveSerial++;
            PlannedPlayers = Math.Max(1, _sim.OccupiedCount);
            _lowTicks = 0; _spawnTimer = 0; _plan.Clear();
            foreach (var g in Arena.Waves[WaveIndex].Groups)
            {
                var s = WaveScaler.Scale(g.BaseCount, PlannedPlayers, t);
                _plan.Add(new GroupPlan { Kind = g.Kind, Base = g.BaseCount, Target = s.Count, HpMul = s.HpMultiplier });
            }
            Phase = StagePhase.Fighting;
            _sim.Emit(SimEventType.WaveStarted, null, null, WaveIndex);
        }

        private void Fight()
        {
            var t = _sim.Tuning;
            EaseIfSomeoneLeft();

            int alive = 0, pending = 0;
            foreach (var f in _sim.Fighters) if (!f.IsHero && f.Alive) alive++;
            foreach (var g in _plan) pending += Math.Max(0, g.Target - g.Spawned);

            if (alive == 0 && pending == 0) { WaveDone(); return; }

            if (pending > 0 && --_spawnTimer <= 0 && alive < t.AliveCapBase + t.AliveCapPerPlayer * PlannedPlayers)
            {
                for (var i = 0; i < _plan.Count; i++)
                {
                    var g = _plan[i];
                    if (g.Spawned >= g.Target) continue;
                    g.Spawned++;
                    var e = Spawn(g.Kind, g.HpMul, i);
                    if (g.Kind == EnemyKind.Boss) _sim.Emit(SimEventType.BossAppeared, e, null, 0);
                    break;
                }
                _spawnTimer = t.SpawnInterval;
            }

            // A mid-fight snack once the boss is half beaten.
            foreach (var f in _sim.Fighters)
                if (_bossPickup == 0 && f.Def != null && f.Def.Kind == EnemyKind.Boss && f.Hp < f.MaxHp * 0.5f) { _bossPickup = 1; DropPickup(); break; }
        }

        /// <summary>
        /// Joining never makes the current wave harder. Leaving makes it easier, but only once the seat has been
        /// empty for a while and only once per lower count, so hopping in and out cannot whittle down a boss.
        /// </summary>
        private void EaseIfSomeoneLeft()
        {
            var t = _sim.Tuning; var now = _sim.OccupiedCount;
            if (now <= 0 || now >= PlannedPlayers) { _lowTicks = 0; return; }
            if (++_lowTicks < t.LeaveGraceTicks) return;
            _lowTicks = 0;
            PlannedPlayers = now;
            for (var i = 0; i < _plan.Count; i++)
            {
                var g = _plan[i];
                var s = WaveScaler.Scale(g.Base, now, t);
                g.Target = Math.Max(g.Spawned, Math.Min(g.Target, s.Count));
                // Whatever the head count can no longer give back comes off health, so the total really drops.
                var ratio = Math.Min(1f, g.Base * WaveScaler.Multiplier(now, t) / (g.Target * g.HpMul));
                g.HpMul *= ratio;
                foreach (var f in _sim.Fighters)
                    if (!f.IsHero && f.Alive && f.GroupIndex == i) { f.MaxHp *= ratio; f.Hp *= ratio; }
            }
        }

        private void WaveDone()
        {
            _sim.Emit(SimEventType.WaveCleared, null, null, WaveIndex);
            foreach (var s in _sim.Slots)
                if (s.Occupied && s.Vital != Vital.Standing) PartyRules.StandUp(s, _sim.Tuning.ReviveHp, _sim);

            WaveIndex++;
            if (WaveIndex < Arena.Waves.Length) { Phase = StagePhase.WaveBreak; _timer = _sim.Tuning.WaveBreakTicks; return; }

            ArenaIndex++;
            if (ArenaIndex >= _sim.Content.Arenas.Length)
            {
                Phase = StagePhase.Cleared;
                _sim.Emit(SimEventType.StageCleared, null, null, 0);
                return;
            }
            DropPickup();
            Phase = StagePhase.Travel;
            _sim.Emit(SimEventType.Go, null, null, 0);
        }

        private Fighter Spawn(EnemyKind kind, float hpMul, int group)
        {
            var t = _sim.Tuning; var def = _sim.Content.Enemy(kind);
            _side = -_side;
            var side = kind == EnemyKind.Boss ? 1 : _side;
            var f = new Fighter
            {
                Id = _sim.NextId(), Def = def, BodyHalf = def.BodyHalf, MaxHp = def.MaxHp * hpMul, Hp = def.MaxHp * hpMul,
                Pos = new Vec3(CameraX + side * (t.HalfWidth + 1.2f), 0, _sim.Random.Range(0.4f, t.Depth - 0.4f)),
                Facing = -side, EnterTicks = t.EnterTicks, GroupIndex = group,
                Cooldown = _sim.Random.Range(20, 70)
            };
            f.PrevPos = f.Pos;
            _sim.Fighters.Add(f);
            return f;
        }

        private void DropPickup()
        {
            var p = new Pickup { Id = _sim.NextId(), Pos = new Vec3(CameraX + 1.5f, 0, _sim.Tuning.Depth * 0.5f) };
            Pickups.Add(p);
            _sim.Emit(SimEventType.PickupSpawned, null, null, 0, p.Pos);
        }

        private void CollectPickups()
        {
            var t = _sim.Tuning;
            for (var i = Pickups.Count - 1; i >= 0; i--)
            {
                var p = Pickups[i];
                if (p.Pos.X < CameraX - t.HalfWidth) { Pickups.RemoveAt(i); continue; }
                foreach (var s in _sim.Slots)
                {
                    if (!s.Standing || s.Body.Pos.Y > 1f) continue;
                    if (Math.Abs(s.Body.Pos.X - p.Pos.X) > t.PickupRadius || Math.Abs(s.Body.Pos.Z - p.Pos.Z) > t.PickupRadius) continue;
                    if (PartyRules.TryHealTeam(s, _sim)) { Pickups.RemoveAt(i); break; }
                }
            }
        }

        /// <summary>Three punchbags and one real grunt, for judging feel without playing the stage.</summary>
        private void Train()
        {
            int dummies = 0, grunts = 0;
            foreach (var f in _sim.Fighters)
            {
                if (f.IsHero || !f.Alive) continue;
                if (f.Def.Kind == EnemyKind.Dummy) dummies++; else grunts++;
            }
            if (--_timer > 0) return;
            _timer = 90;
            if (dummies < 3)
            {
                var d = Spawn(EnemyKind.Dummy, 1f, 0);
                d.EnterTicks = 0;
                d.Pos = new Vec3(2f + dummies * 1.8f, 0, 1f + dummies);
                d.PrevPos = d.Pos;
            }
            else if (grunts < 1) Spawn(EnemyKind.Grunt, 1f, 0);
            if (Pickups.Count == 0) DropPickup();
        }
    }
}
