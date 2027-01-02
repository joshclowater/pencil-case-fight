using System;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    public class StageTests
    {
        [Test]
        public void ScalingNeverMultipliesTwiceAndStaysEasierPerPlayer()
        {
            var t = new Tuning();
            for (var n = 1; n <= 12; n++)
            for (var p = 1; p <= 4; p++)
            {
                var s = WaveScaler.Scale(n, p, t); var m = WaveScaler.Multiplier(p, t);
                Assert.AreEqual(n * m, s.Count * s.HpMultiplier, 0.001f);
                Assert.GreaterOrEqual(s.HpMultiplier, 0.999f);
                Assert.GreaterOrEqual(s.Count, n);
                if (p > 1) Assert.Less(m / p, 1f);
            }
            Assert.AreEqual(1, WaveScaler.Scale(1, 4, t).Count, "never two bosses");
            Assert.AreEqual(2.35f, WaveScaler.Scale(1, 99, t).HpMultiplier, 0.001f);
        }

        [Test]
        public void HoppingInAndOutCannotWearDownTheBoss()
        {
            var r = BossRig(2); var boss = Boss(r); var max = boss.MaxHp;
            for (var i = 0; i < 10; i++) { r.Sim.Join(2); r.Tick(30); r.Sim.Leave(2); r.Tick(30); Protect(r); }
            Assert.AreEqual(max, boss.MaxHp, 0.01f);
        }

        [Test]
        public void ARealDepartureEasesTheFightOnce()
        {
            var r = BossRig(4); var boss = Boss(r); var max = boss.MaxHp;
            Assert.AreEqual(600 * 2.35f, max, 0.1f);
            r.Sim.Leave(3); r.Sim.Leave(2);
            for (var i = 0; i < 1500; i++) { Protect(r); r.Tick(); }
            Assert.AreEqual(600 * 1.45f, boss.MaxHp, 0.1f);
        }

        [Test]
        public void LeavingEasesAFullySpawnedWaveToTheNewPlayerCount([Values(1, 2, 3)] int remaining)
        {
            var r = new Rig(4);
            while (!r.Sim.Stage.Locked) { for (var i = 0; i < 4; i++) r.Cmd[i] = new PlayerCommand(1, 0); r.Tick(); }
            r.Tick(400);
            for (var i = 3; i >= remaining; i--) r.Sim.Leave(i);
            for (var i = 0; i < 650; i++) { Protect(r); r.Tick(); }
            var total = 0f; foreach (var f in r.Sim.Fighters) if (!f.IsHero && f.Alive) total += f.MaxHp;
            Assert.AreEqual(3 * 40 * r.Sim.Tuning.WaveMultiplier[remaining - 1], total, 0.5f);
        }

        [Test]
        public void HeroesWinWhenTheLastTwoFallTogether()
        {
            var r = BossRig(1);
            r.Sim.Hurt(Boss(r), r.Body(), 1e9f); r.HurtHero(0, 1000); r.Tick();
            Assert.AreNotEqual(GamePhase.Continue, r.Sim.Phase);
            r.Tick(80);
            Assert.AreEqual(GamePhase.Results, r.Sim.Phase);
        }

        [Test]
        public void ResultsHoldThenReplayAndLateJoinersWait()
        {
            var r = BossRig(1);
            r.Sim.CountHit(r.Body()); r.Sim.Hurt(Boss(r), r.Body(), 1e9f); r.Tick(80);
            r.Sim.Join(1); r.Tick();
            Assert.AreEqual(GamePhase.Results, r.Sim.Phase);
            Assert.AreEqual(1, r.Sim.Team.KOs); Assert.AreEqual(1, r.Sim.Team.Hits);
            for (var i = 0; i < 170; i++) r.Press(i % 7 == 0 ? Btn.Attack : Btn.None);
            Assert.AreEqual(GamePhase.Results, r.Sim.Phase);
            r.Tick(20); r.Press(Btn.Attack);
            Assert.AreEqual(GamePhase.Map, r.Sim.Phase); while (!r.Sim.CanPick) r.Tick();
            r.Press(Btn.Guard); Assert.AreEqual(GamePhase.Select, r.Sim.Phase, "everyone may choose again"); Assert.IsFalse(r.Sim.StoryNext, "but the story is told once");
            r.Sim.Begin(); while (!r.Sim.CanPick) r.Tick();
            r.Press(Btn.Jump); r.Tick(r.Sim.Tuning.MapGoTicks);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
            Assert.AreEqual(2, r.Sim.StandingCount);
            Assert.AreEqual(0, r.Slot(0).Stats.KOs); Assert.AreEqual(0, r.Slot(0).Streak);
            Assert.AreEqual(0, r.Sim.Team.KOs + r.Sim.Team.Hits + r.Sim.Team.BestStreak, "the team starts over too");
            Assert.LessOrEqual(r.Sim.Team.Ticks, 1);
        }

        [Test]
        public void ContentIsNeverChangedByPlaying()
        {
            var content = DefaultContent.Create(); var before = Sum(content);
            var sim = new GameSim(content, DefaultContent.Heroes(), 3); sim.Join(0); sim.Join(1);
            Bots.Play(sim, 5, 20000, false);
            Assert.AreEqual(before, Sum(content), 0.0001);
        }

        [Test]
        public void SameSeedSameGame()
        {
            string Run()
            {
                var s = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), 9); s.Join(0); s.Join(1);
                Bots.Play(s, 11, 4000, true);
                return s.Phase + " " + s.Stage.CameraX + " " + s.Slots[0].Stats.Damage + " " + s.Fighters.Count + " " + s.Slots[1].Body.Pos;
            }
            Assert.AreEqual(Run(), Run());
        }

        [Test, Parallelizable(ParallelScope.Children)]
        public void AFullRunCanBeFinished([Values(0, 1, 2)] int level, [Values(1, 2, 3, 4)] int players)
        {
            for (uint seed = 1; seed <= 5; seed++)
            {
                var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), seed, false, firstLevel: level);
                for (var i = 0; i < players; i++) sim.Join(i);
                var ticks = Bots.Play(sim, seed, 60 * 60 * 12, false);
                Assert.AreEqual(GamePhase.Results, sim.Phase, $"seed {seed}: stuck in {sim.Stage.Phase} arena {sim.Stage.ArenaIndex} wave {sim.Stage.WaveIndex}");
                TestContext.WriteLine($"{players}P seed {seed}: {ticks / 60f:0} s, {Bots.Ultimates} ultimates");
                Assert.LessOrEqual(Bots.Ultimates, 7 * players, "an Ultimate should feel special");
            }
        }

        /// <summary>The soft-lock hunter: players join, leave, lose controllers and pause at random.</summary>
        [Test, Parallelizable(ParallelScope.Children)]
        public void ChaosNeverLocksUpTheGame([Values(0, 1, 2)] int level, [Values(1u, 2u, 3u, 4u)] uint batch)
        {
            for (var n = 0u; n < (level == 0 ? 8 : 6); n++)
            {
                var seed = batch * 100 + n;
                var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), seed, false, firstLevel: level); sim.Join(0);
                Bots.Play(sim, seed, 60 * 60 * 15, true);
                Assert.AreEqual(GamePhase.Results, sim.Phase, $"seed {seed}: stuck in {sim.Phase}/{sim.Paused}/{sim.Stage.Phase} arena {sim.Stage.ArenaIndex}");
            }
        }

        private static Rig BossRig(int players)
        {
            var r = new Rig(players, false, 1, c => c.Levels[0].Arenas = new[] { new ArenaDef { LockX = 0.5f, Waves = c.Levels[0].Arenas[c.Levels[0].Arenas.Length - 1].Waves } });
            for (var i = 0; i < 400 && Boss(r) == null; i++) { r.Press(Btn.None, 1); Protect(r); }
            Assert.IsNotNull(Boss(r));
            return r;
        }

        private static void Protect(Rig r) { foreach (var s in r.Sim.Slots) s.Body.Invuln = 9999; }
        private static Fighter Boss(Rig r) => r.Sim.Fighters.Find(f => f.Def != null && f.Def.Kind == EnemyKind.Boss);

        private static double Sum(GameContent c)
        {
            double s = c.Tuning.MaxHp + c.Tuning.Gravity;
            foreach (var m in c.HeroMoves) { s += m.Duration + m.ChainFrom; foreach (var h in m.Hits) s += h.Damage + h.From + h.Offset.X + h.Half.X; }
            foreach (var e in c.Enemies) { s += e.MaxHp + e.Speed; foreach (var m in e.Moves) foreach (var h in m.Hits) s += h.Damage + h.To; }
            return s;
        }
    }

    /// <summary>Simple players: walk to the nearest enemy, mash, sometimes defend.</summary>
    public static class Bots
    {
        /// <summary>Of the latest run. Every thread has its own, as several runs are played at once.</summary>
        [ThreadStatic] public static int Ultimates;

        public static int Play(GameSim sim, uint seed, int maxTicks, bool chaos)
        {
            var rng = new SimRandom(seed); var cmd = new PlayerCommand[4];
            var t = 0; Ultimates = 0;
            for (; t < maxTicks && sim.Phase != GamePhase.Results; t++)
            {
                if (chaos) Chaos(sim, rng, t);
                for (var i = 0; i < 4; i++) cmd[i] = Think(sim, sim.Slots[i], rng);
                if (chaos && rng.Range(0, 900) == 0) cmd[rng.Range(0, 4)] = new PlayerCommand(0, 0, Btn.Start);
                if (chaos && sim.Paused == PauseReason.Player && rng.Range(0, 40) == 0) for (var i = 0; i < 4; i++) if (sim.Slots[i].Occupied) { cmd[i] = new PlayerCommand(0, 0, Btn.Start); break; }
                sim.Tick(cmd);
                Check(sim);
                foreach (var e in sim.Events) if (e.Type == SimEventType.UltimateFired) Ultimates++;
            }
            return t;
        }

        private static void Chaos(GameSim sim, SimRandom rng, int t)
        {
            var i = rng.Range(0, 4);
            switch (rng.Range(0, 500))
            {
                case 0: sim.Join(i); break;
                case 1: sim.Leave(i); break;
                case 2: sim.SetAway(i, true); break;
                case 3: case 4: case 5: sim.SetAway(i, false); break;
                case 6: if (sim.OccupiedCount == 0) sim.Join(i); break;
            }
        }

        private static PlayerCommand Think(GameSim sim, PlayerSlot s, SimRandom rng)
        {
            if (!s.Occupied) return default;
            if (sim.Phase != GamePhase.Playing) return new PlayerCommand(0, 0, rng.Range(0, 20) == 0 ? Btn.Jump : Btn.None);
            Fighter best = null; var bestD = float.MaxValue;
            foreach (var e in sim.Fighters)
            {
                if (e.IsHero || !e.Alive) continue;
                var d = Math.Abs(e.Pos.X - s.Body.Pos.X) + Math.Abs(e.Pos.Z - s.Body.Pos.Z);
                if (d < bestD) { bestD = d; best = e; }
            }
            // Anything in the way gets jumped, like a player would.
            var hop = s.Body.Bumped && rng.Range(0, 6) == 0 ? Btn.Jump : Btn.None;
            if (best == null) return new PlayerCommand(1, 0, hop);
            var dx = best.Pos.X - s.Body.Pos.X; var dz = best.Pos.Z - s.Body.Pos.Z;
            var x = Math.Abs(dx) > 1f ? Math.Sign(dx) : Math.Sign(dx) * 0.4f; var z = Math.Abs(dz) > 0.3f ? Math.Sign(dz) : 0;
            var b = hop;
            if (Math.Abs(dx) < 1.8f && Math.Abs(dz) < 1f && rng.Range(0, 8) == 0) b |= Btn.Attack;
            if (best.Telegraphing && Math.Abs(dx) < 3f && rng.Range(0, 30) == 0) b |= Btn.Guard;
            if (rng.Range(0, 200) == 0) b |= Btn.Jump;
            if (rng.Range(0, 200) == 0) b |= Btn.Special;
            if (rng.Range(0, 400) == 0) b |= Btn.CycleHero;
            return new PlayerCommand(x, z, b);
        }

        /// <summary>Runs at the nearest enemy and presses attack. Never blocks, dodges or uses an Ultimate.</summary>
        public static PlayerCommand OnlyMash(GameSim sim, PlayerSlot s, int t)
        {
            if (sim.Phase != GamePhase.Playing) return new PlayerCommand(0, 0, t % 30 == 0 ? Btn.Jump : Btn.None);
            Fighter best = null; var bestD = float.MaxValue;
            foreach (var e in sim.Fighters)
            {
                if (e.IsHero || !e.Alive) continue;
                var d = Math.Abs(e.Pos.X - s.Body.Pos.X) + Math.Abs(e.Pos.Z - s.Body.Pos.Z);
                if (d < bestD) { bestD = d; best = e; }
            }
            var hop = s.Body.Bumped && t % 9 < 3 ? Btn.Jump : Btn.None;
            if (best == null) return new PlayerCommand(1, 0, hop);
            float dx = best.Pos.X - s.Body.Pos.X, dz = best.Pos.Z - s.Body.Pos.Z;
            // Nobody keeps punching the side of a ledge for ever.
            if (best.Ground > s.Body.Ground + 1f && Math.Abs(dx) < 1.5f && t % 45 < 3) hop = Btn.Jump;
            // Nor stands right above somebody, hitting the air.
            return new PlayerCommand(Math.Abs(dx) > 1f ? Math.Sign(dx) : Math.Sign(dx) * 0.4f, Math.Abs(dz) > 0.3f || best.Ground < s.Body.Ground - 1f ? Math.Sign(dz) : 0,
                hop | (Math.Abs(dx) < 1.8f && Math.Abs(dz) < 1f && t % 8 == 0 ? Btn.Attack : Btn.None));
        }

        private static void Check(GameSim sim)
        {
            var t = sim.Tuning;
            foreach (var f in sim.Fighters)
            {
                Assert.IsFalse(float.IsNaN(f.Pos.X + f.Pos.Y + f.Pos.Z));
                var ground = sim.Stage.Terrain;
                Assert.GreaterOrEqual(f.Pos.Y, ground.Floor(f.Pos.X, f.Pos.Z) - 0.001f, "under the floor: " + f.Id);
                Assert.That(f.Pos.Z, Is.InRange(ground.ZMin(f.Pos.X) - 0.001f, ground.ZMax(f.Pos.X) + 0.001f));
                if (!f.Entering) Assert.LessOrEqual(Math.Abs(f.Pos.X - sim.Stage.CameraX), t.HalfWidth + 0.01f, "off screen: " + f.Id);
                if (f.IsHero) Assert.IsTrue(sim.Slots[f.Slot].Occupied && sim.Slots[f.Slot].Vital != Vital.Out);
            }
            if (sim.Phase != GamePhase.Playing && sim.Phase != GamePhase.Continue) return;
            foreach (var s in sim.Slots) if (s.Occupied && s.Vital == Vital.Standing) Assert.Greater(s.Body.Hp, 0f);
            foreach (var s in sim.Slots) if (s.Occupied) Assert.IsNull(sim.Holder(s.HeroIndex, s), "two players with the same hero");
        }
    }
}
