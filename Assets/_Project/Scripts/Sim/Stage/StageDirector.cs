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
        private sealed class GroupPlan { public SpawnGroup Def; public int Base, Target, Spawned; public float HpMul; }

        private readonly GameSim _sim;
        private readonly List<GroupPlan> _plan = new List<GroupPlan>();
        private int _timer, _spawnTimer, _lowTicks, _side = 1, _waveTicks, _helpersIn, _clock;

        /// <summary>The floor and everything standing on it.</summary>
        public Terrain Terrain { get; private set; }
        public SurfaceDef[] Surfaces { get; private set; }
        public PadDef[] Pads { get; private set; }
        public FanDef[] Fans { get; private set; }
        /// <summary>True once the second half of the boss fight has begun.</summary>
        public bool BossAngry { get; private set; }
        public bool PadIsUp(PadDef pad) => !pad.Late || BossAngry;
        /// <summary>It blows for the first half of its cycle and then rests. A conveyor belt never does.</summary>
        public bool Blowing(FanDef fan) => fan.Kind == FanKind.Conveyor || CycleOf(fan) < _sim.Tuning.FanCycle / 2;
        /// <summary>Ticks until its next gust begins, or 0 during one. For warning players.</summary>
        public int UntilGust(FanDef fan) => Blowing(fan) ? 0 : Math.Max(1, _sim.Tuning.FanCycle) - CycleOf(fan);
        private int CycleOf(FanDef fan) { var all = Math.Max(1, _sim.Tuning.FanCycle); return ((_clock - fan.Late) % all + all) % all; }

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
        public ArenaDef Arena => _sim.Level.Arenas[Math.Min(ArenaIndex, _sim.Level.Arenas.Length - 1)];

        public StageDirector(GameSim sim) { _sim = sim; }

        public void Restart(bool training)
        {
            Phase = training ? StagePhase.Training : StagePhase.Travel;
            CameraX = PrevCameraX = 0; ArenaIndex = 0; WaveIndex = 0; WaveSerial++;
            _plan.Clear(); Pickups.Clear(); _timer = 0; _lowTicks = 0; _clock = 0; BossAngry = false;
            // The training room is flat and empty.
            var stage = training ? new StageDef() : _sim.Level.Stage ?? new StageDef();
            Terrain = new Terrain(stage, _sim.Tuning.Depth);
            Surfaces = stage.Surfaces; Pads = stage.Pads; Fans = stage.Fans;
        }

        public void Tick()
        {
            PrevCameraX = CameraX; _clock++;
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
            // Whoever put the controller down does not count, unless nobody is playing.
            var anyoneActive = false;
            foreach (var s in _sim.Slots) anyoneActive |= s.Standing && s.InputIdleTicks < t.CameraIdleTicks;
            float sum = 0, rear = float.MaxValue; var n = 0;
            foreach (var s in _sim.Slots)
            {
                if (!s.Standing || (anyoneActive && s.InputIdleTicks >= t.CameraIdleTicks)) continue;
                n++; sum += s.Body.Pos.X; rear = Math.Min(rear, s.Body.Pos.X);
            }
            if (n > 0)
            {
                // Follows the group, but waits for the last one, so running ahead never drags anyone away from a heart.
                var target = Math.Min(sum / n, rear + t.CameraRearReach);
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
            _lowTicks = 0; _spawnTimer = 0; _waveTicks = 0; _plan.Clear();
            _helpersIn = Arena.Waves[WaveIndex].HelpersEvery / 2;
            foreach (var g in Arena.Waves[WaveIndex].Groups)
            {
                var s = WaveScaler.Scale(g.BaseCount, PlannedPlayers, t);
                _plan.Add(new GroupPlan { Def = g, Base = g.BaseCount, Target = s.Count, HpMul = s.HpMultiplier });
            }
            Phase = StagePhase.Fighting;
            _sim.Emit(SimEventType.WaveStarted, null, null, WaveIndex);
        }

        private void Fight()
        {
            var t = _sim.Tuning;
            EaseIfSomeoneLeft();

            int alive = 0, pending = 0;
            foreach (var f in _sim.Fighters) if (!f.IsHero && !f.Helper && f.Alive) alive++;
            foreach (var g in _plan) pending += Math.Max(0, g.Target - g.Spawned);

            if (alive == 0 && pending == 0) { SendHelpersAway(); WaveDone(); return; }
            RunCues(); CallHelpers();

            if (pending > 0 && --_spawnTimer <= 0 && alive < t.AliveCapBase + t.AliveCapPerPlayer * PlannedPlayers)
            {
                for (var i = 0; i < _plan.Count; i++)
                {
                    var g = _plan[i];
                    if (g.Spawned >= g.Target) continue;
                    var e = Spawn(g.Def, g.HpMul, i, g.Spawned++);
                    if (e.Def.Rank == EnemyRank.Boss) _sim.Emit(SimEventType.BossAppeared, e, null, 0);
                    break;
                }
                _spawnTimer = t.SpawnInterval;
            }
        }

        /// <summary>Markers and paper planes that come with the place.</summary>
        private void RunCues()
        {
            _waveTicks++;
            foreach (var c in Arena.Cues)
            {
                var since = _waveTicks - c.Delay;
                if (c.Wave != WaveIndex || since < 0 || since / Math.Max(1, c.Every) >= c.Times || since % Math.Max(1, c.Every) != 0) continue;
                HazardRules.Roll(c.Kind, c.Z, _sim);
            }
        }

        /// <summary>A few small enemies now and then, so there is always something to fill the blue bar with.</summary>
        private void CallHelpers()
        {
            var wave = Arena.Waves[WaveIndex];
            if (wave.Helpers.Length == 0) return;
            foreach (var f in _sim.Fighters) if (f.Helper && f.Alive) return; // The break begins once the last ones are gone.
            if (--_helpersIn > 0) return;
            _helpersIn = wave.HelpersEvery;
            foreach (var g in wave.Helpers)
            {
                var s = WaveScaler.Scale(g.BaseCount, PlannedPlayers, _sim.Tuning);
                for (var i = 0; i < s.Count; i++) Spawn(g, s.HpMultiplier, -1, i).Helper = true;
            }
        }

        private void SendHelpersAway()
        {
            foreach (var f in _sim.Fighters) if (f.Helper && f.Alive) _sim.Hurt(f, null, f.Hp);
        }

        /// <summary>The springs pop up, and so does a heart, on top of the books if there are any.</summary>
        public void BossGotAngry()
        {
            BossAngry = true;
            var x = CameraX + 1.5f; var z = Terrain.Middle(x);
            foreach (var b in Terrain.Blocks)
            {
                if (!b.Def.IsBossStack || b.Def.X1 < CameraX - _sim.Tuning.HalfWidth || b.Def.X0 > CameraX) continue;
                x = b.Def.X1 - 0.9f; z = (b.Def.Z0 + b.Def.Z1) * 0.5f;
            }
            DropPickup(x, z);
        }

        public void HitBlock(Block b, Fighter by)
        {
            b.HitsLeft--;
            var at = Terrain.BoxOf(b).Center;
            _sim.Emit(b.Broken ? SimEventType.BlockBroken : SimEventType.BlockHit, 0, by, b.Index, at);
            if (!b.Broken) return;
            if (b.Def.Heart) DropPickup(at.X, at.Z); else _sim.AddMeter(by, 40f);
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
            _sim.Hazards.Clear(); // Nothing may hurt once the fight is won.
            _sim.Emit(SimEventType.WaveCleared, null, null, WaveIndex);
            foreach (var s in _sim.Slots)
                if (s.Occupied && s.Vital != Vital.Standing) PartyRules.StandUp(s, _sim.Tuning.ReviveHp, _sim);

            WaveIndex++;
            if (WaveIndex < Arena.Waves.Length) { Phase = StagePhase.WaveBreak; _timer = _sim.Tuning.WaveBreakTicks; return; }

            ArenaIndex++;
            if (ArenaIndex >= _sim.Level.Arenas.Length)
            {
                Phase = StagePhase.Cleared;
                _sim.Emit(SimEventType.StageCleared, null, null, 0);
                return;
            }
            DropPickup(CameraX + 1.5f, Terrain.Middle(CameraX + 1.5f));
            Phase = StagePhase.Travel;
            _sim.Emit(SimEventType.Go, null, null, 0);
        }

        private Fighter Spawn(SpawnGroup g, float hpMul, int group, int nth)
        {
            var t = _sim.Tuning; var def = _sim.Content.Enemy(g.Kind);
            _side = -_side;
            var side = def.Armored ? 1 : _side;
            // Those that drop in land next to each other: in the middle, then left and right of it.
            var x = g.Drop ? CameraX + g.X + (nth + 1) / 2 * (nth % 2 == 0 ? 1.4f : -1.4f) : CameraX + side * (t.HalfWidth + 1.2f);
            var z = g.Drop ? g.Z : _sim.Random.Range(Terrain.ZMin(x) + 0.4f, Terrain.ZMax(x) - 0.4f);
            var floor = Terrain.Floor(x, z); var flies = def.Hover > 0f;
            var f = new Fighter
            {
                Id = _sim.NextId(), Def = def, BodyHalf = def.BodyHalf, MaxHp = def.MaxHp * hpMul, Hp = def.MaxHp * hpMul,
                Pos = new Vec3(x, floor + (g.Drop ? 6f : def.Hover), z), Ground = floor, Dropping = g.Drop && !flies, // What flies comes down by itself.
                Facing = -side, EnterTicks = g.Drop ? 0 : t.EnterTicks, GroupIndex = group,
                Cooldown = _sim.Random.Range(20, 70)
            };
            f.PrevPos = f.Pos;
            _sim.Fighters.Add(f);
            return f;
        }

        private void DropPickup(float x, float z)
        {
            var p = new Pickup { Id = _sim.NextId(), Pos = new Vec3(x, Terrain.Floor(x, z), z) };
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
                    if (!s.Standing || Math.Abs(s.Body.Pos.Y - p.Pos.Y) > 1f) continue;
                    if (Math.Abs(s.Body.Pos.X - p.Pos.X) > t.PickupRadius || Math.Abs(s.Body.Pos.Z - p.Pos.Z) > t.PickupRadius) continue;
                    if (PartyRules.TryHealTeam(s, _sim)) { Pickups.RemoveAt(i); break; }
                }
            }
        }

        private static readonly EnemyKind[] Sparring = { EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Hopper, EnemyKind.Tosser, EnemyKind.Dasher, EnemyKind.Captain,
            EnemyKind.Swooper, EnemyKind.MagnetImp, EnemyKind.LockerTroll, EnemyKind.TaterTot, EnemyKind.SpaghettiSlinger, EnemyKind.BaronBrainfreeze };
        private int _partner;

        /// <summary>Three punchbags and one real enemy, for judging feel without playing the stage.</summary>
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
                var d = Spawn(new SpawnGroup { Kind = EnemyKind.Dummy }, 1f, 0, 0);
                d.EnterTicks = 0;
                d.Pos = new Vec3(2f + dummies * 1.8f, 0, 1f + dummies);
                d.PrevPos = d.Pos;
            }
            // A different one each time, so every enemy can be practised.
            else if (grunts < 1) Spawn(new SpawnGroup { Kind = Sparring[_partner++ % Sparring.Length] }, 1f, 0, 0);
            if (Pickups.Count == 0) DropPickup(CameraX + 1.5f, Terrain.Middle(CameraX + 1.5f));
        }
    }
}
