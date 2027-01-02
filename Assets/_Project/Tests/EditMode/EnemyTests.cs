using System;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>Mashing attack must not be the answer to everything.</summary>
    public class EnemyTests
    {
        private static Fighter Ready(Rig r, EnemyKind kind, float dx, float dz = 0f, float hp = -1f)
        {
            var e = r.AddEnemy(kind, dx, dz, hp); e.Cooldown = 0;
            return e;
        }

        private static void Mash(Rig r, int t) => r.Press(t % 7 == 0 ? Btn.Attack : Btn.None);

        [Test]
        public void ABruteSwingsStraightThroughMashing([Values(0, 1, 2, 3)] int hero)
        {
            var r = Rig.Empty(); r.Body().Stats = r.Sim.Heroes[hero];
            var brute = Ready(r, EnemyKind.Brute, 1.2f);
            for (var t = 0; t < 120 && r.Body().Hp >= 100f; t++)
            {
                Mash(r, t);
                Assert.That(brute.State, Is.EqualTo(FighterState.Free).Or.EqualTo(FighterState.Attack), "it never flinches before it has had its swing");
            }
            Assert.Less(r.Body().Hp, 100f, "whoever only mashes gets hit");
            Assert.Less(brute.Hp, brute.MaxHp, "but the hits do count");
            Assert.Greater(r.Count(SimEventType.Resisted), 0);
        }

        [Test]
        public void BlockingABruteWearsItOutAndThenItCanBeJuggled()
        {
            var r = Rig.Empty(); var brute = Ready(r, EnemyKind.Brute, 1.2f);
            r.Press(Btn.Guard);
            for (var t = 0; t < 200 && brute.State != FighterState.Tired; t++) r.Hold(Btn.Guard);
            Assert.AreEqual(100f, r.Body().Hp, "a block stops it completely");
            Assert.AreEqual(FighterState.Tired, brute.State);
            r.Tick(10); // Let go of the block.
            r.Press(Btn.Attack); r.Tick(8);
            Assert.AreEqual(FighterState.Hitstun, brute.State, "a tired brute can be stunned");
            brute.Set(FighterState.Tired); brute.TiredFor = 60;
            r.Tick(20); r.Tick(); r.Press(Btn.Attack, 0, 1); r.Tick(8);
            Assert.AreEqual(FighterState.Launched, brute.State, "and launched");
        }

        [Test]
        public void ABruteLeftAloneGetsItsBreathBack()
        {
            var r = Rig.Empty(); var brute = Ready(r, EnemyKind.Brute, 1.2f); r.Body().Invuln = 9999;
            for (var t = 0; t < 200 && brute.State != FighterState.Tired; t++) r.Tick();
            r.Tick(brute.Def.TiredTicks + 1);
            Assert.AreNotEqual(FighterState.Tired, brute.State);
        }

        [Test]
        public void AnUltimateStillBeatsABrute()
        {
            var r = Rig.Empty(); var brute = Ready(r, EnemyKind.Brute, 3f); r.Slot().Meter = 100f;
            r.Press(Btn.Special); r.Tick(60);
            Assert.IsFalse(brute.Alive);
        }

        [TestCase(MoveId.Jab1, 3f, true, TestName = "AJabStopsASwingThatHasOnlyJustBegun")]
        [TestCase(MoveId.Jab1, 14f, false, TestName = "AJabIsTooLateOnceTheSwingIsOnItsWay")]
        [TestCase(MoveId.Launcher, 14f, true, TestName = "ALauncherStopsItEvenThen")]
        [TestCase(MoveId.Finisher, 14f, true, TestName = "SoDoesAFinisher")]
        public void GruntSwing(MoveId hit, float swingTime, bool stops)
        {
            var r = Rig.Empty(); var grunt = r.AddEnemy(EnemyKind.Grunt, 1f, 0, 1000);
            var f = r.Body();
            grunt.StartMove(grunt.Def.Moves[0]); grunt.MoveTime = swingTime;
            f.StartMove(r.Sim.Content.HeroMove(hit)); f.MoveTime = f.Move.Hits[0].From;
            r.Tick();
            Assert.Less(grunt.Hp, 1000f);
            Assert.AreEqual(stops, grunt.State != FighterState.Attack);
        }

        [Test]
        public void EveryEnemyCanBeBlocked()
        {
            foreach (EnemyKind kind in Enum.GetValues(typeof(EnemyKind)))
            {
                if (kind == EnemyKind.Dummy) continue;
                foreach (var move in DefaultContent.Create().Enemy(kind).Moves)
                {
                    var r = Rig.Empty(); var e = r.AddEnemy(kind, 1.4f); e.TargetId = 1; e.Retarget = 9999;
                    e.Aim = r.Body().Pos; r.Press(Btn.Guard); e.StartMove(move);
                    // The wave of a slam comes on top of the slam.
                    for (var t = 0; t < 200; t++) { r.Body().Hp = Math.Max(r.Body().Hp, 60f); r.Hold(Btn.Guard); if (e.State != FighterState.Attack) e.Cooldown = 9999; }
                    Assert.Greater(r.Count(SimEventType.Blocked), 0, kind + " " + move.Id);
                    Assert.AreEqual(0, r.Count(SimEventType.Hit), kind + " " + move.Id);
                }
            }
        }

        [Test]
        public void ADasherRunningIntoAPropIsDizzy()
        {
            var r = Rig.Empty(1, c => c.Levels[0].Stage = Field(new BlockDef { X0 = 0f, X1 = 1f, Z0 = 0f, Z1 = 5.5f, Top0 = 1.2f, Top1 = 1.2f }));
            var dasher = Ready(r, EnemyKind.Dasher, 7f); dasher.TargetId = 1; dasher.Retarget = 9999;
            dasher.StartMove(dasher.Def.Moves[0]);
            for (var t = 0; t < 100 && dasher.State == FighterState.Attack; t++) r.Tick();
            Assert.AreEqual(FighterState.Tired, dasher.State);
            Assert.IsTrue(dasher.Dizzy);
            Assert.AreEqual(1, r.Count(SimEventType.Bonked));
            Assert.AreEqual(100f, r.Body().Hp, "the prop protects whoever stands behind it");
        }

        [Test]
        public void ADasherWithItsBackToTheScreenEdgeFindsAnotherWay()
        {
            var r = Rig.Empty(); r.Body().Pos.X = 5.5f;
            var dasher = Ready(r, EnemyKind.Dasher, 1f); var dashes = 0; var was = FighterState.Free;
            for (var t = 0; t < 900; t++) { r.Body().Invuln = 9; r.Tick(); if (dasher.State == FighterState.Attack && was != FighterState.Attack) dashes++; was = dasher.State; }
            Assert.Greater(dashes, 2);
        }

        [Test]
        public void NobodyPopsInFromOffScreen([Values(0, 1, 2)] int level)
        {
            for (uint seed = 1; seed <= 3; seed++)
            {
                var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), seed, false, firstLevel: level); sim.Join(0); sim.Begin(); var cmd = new PlayerCommand[4];
                for (var t = 0; t < 60 * 60 * 8 && sim.Phase != GamePhase.Results; t++)
                {
                    cmd[0] = Bots.OnlyMash(sim, sim.Slots[0], t); sim.Tick(cmd);
                    foreach (var f in sim.Fighters) if (!f.IsHero && f.Freeze == 0) Assert.Less(Math.Abs(f.Pos.X - f.PrevPos.X), 0.45f, f.Def.Kind + " at " + f.Pos);
                }
            }
        }

        [Test]
        public void InkFromOnTopOfTheBooksStillRunsAlongTheFloor()
        {
            var r = Rig.Empty(1, c => c.Levels[0].Stage = Field(new BlockDef { X0 = 1f, X1 = 5f, Z0 = 0f, Z1 = 5.5f, Top0 = 1.3f, Top1 = 1.3f }));
            var boss = r.AddEnemy(EnemyKind.Boss, 7f); boss.Pos.Y = boss.Ground = 1.3f; boss.StartMove(boss.Def.Moves[2]); boss.MoveTime = boss.Move.Hits[0].From - 1f;
            r.Tick(2);
            Assert.AreEqual(0f, r.Sim.Hazards[0].Pos.Y);
        }

        [Test]
        public void ABossChargeIntoTheBooksLeavesItOpenForLonger()
        {
            var r = Rig.Empty(1, c => c.Levels[0].Stage = Field(new BlockDef { Kind = BlockKind.Dictionary, X0 = 0f, X1 = 1f, Z0 = 0f, Z1 = 5.5f, Top0 = 1.3f, Top1 = 1.3f }));
            var boss = r.AddEnemy(EnemyKind.Boss, 7f); boss.StartMove(boss.Def.Moves[1]);
            for (var t = 0; t < 110 && boss.State == FighterState.Attack; t++) r.Tick();
            Assert.IsTrue(boss.Dizzy);
            Assert.Greater(boss.TiredFor, boss.Def.TiredTicks);
            r.Tick(boss.TiredFor + 2);
            Assert.IsFalse(boss.Dizzy); Assert.AreNotEqual(FighterState.Tired, boss.State);
        }

        [TestCase(EnemyKind.Boss, 1, 0f, TestName = "AChargeWarningOnAFlatFloor")]
        [TestCase(EnemyKind.Boss, 1, 1.3f, TestName = "AChargeWarningGoesDownFromTheBooks")]
        [TestCase(EnemyKind.Dasher, 0, 1.3f, TestName = "ADashWarningGoesDownFromTheBooks")]
        [TestCase(EnemyKind.Boss, 1, 0f, true, TestName = "AChargeWarningEndsAtWhatItWillCrashInto")]
        [TestCase(EnemyKind.Boss, 1, 1.3f, true, TestName = "AChargeWarningGoesDownAndThenEndsAtTheCrash")]
        [TestCase(EnemyKind.HallMonitor, 0, 1.3f, TestName = "AClipboardChargeWarningGoesDownFromTheBooks")]
        [TestCase(EnemyKind.HallMonitor, 0, 0f, true, TestName = "AClipboardChargeWarningEndsAtWhatItWillCrashInto")]
        [TestCase(EnemyKind.KingMegaMelt, 1, 1.3f, TestName = "ABunChargeWarningGoesDownFromTheTrays")]
        [TestCase(EnemyKind.KingMegaMelt, 1, 0f, true, TestName = "ABunChargeWarningEndsAtWhatItWillCrashInto")]
        [TestCase(EnemyKind.MagnetImp, 0, 0f, TestName = "AnImpWarnsOfItsButtAndNotOfItsPull")]
        public void Warning(EnemyKind kind, int move, float height, bool wall = false)
        {
            // The thing it stands on ends at X 4. The thing in the way starts at X 0.
            var books = new BlockDef { X0 = 4f, X1 = 8f, Z0 = 0f, Z1 = 5.5f, Top0 = height, Top1 = height };
            var stop = new BlockDef { X0 = -1f, X1 = 0f, Z0 = 0f, Z1 = 5.5f, Top0 = 1.3f, Top1 = 1.3f };
            var r = Rig.Empty(1, c => c.Levels[0].Stage = height > 0f ? wall ? Field(books, stop) : Field(books) : wall ? Field(stop) : Field());
            r.Body().Invuln = 9999;
            var e = r.AddEnemy(kind, 9f); e.Pos.Y = e.Ground = height; e.StartMove(e.Def.Moves[move]);
            var before = e.Pos; var path = new DangerPath(); path.Plan(e, r.Sim);
            Assert.AreEqual(before.X, e.Pos.X); Assert.AreEqual(0f, e.MoveTime); Assert.AreEqual(0, r.Count(SimEventType.Bonked), "only looking ahead");

            var way = path.Stretches; var end = way[way.Count - 1].X1;
            if (height > 0f)
            {
                Assert.AreEqual(2, way.Count);
                Assert.AreEqual(height, way[0].Y1, 0.001f); Assert.AreEqual(4f, way[0].X1, 0.001f); Assert.AreEqual(0f, way[1].Y0, 0.001f);
            }
            else Assert.AreEqual(1, way.Count);
            var far = e.Pos.X;
            for (var t = 0; t < 130 && e.State == FighterState.Attack; t++) { r.Body().Invuln = 9; r.Tick(); far = Math.Min(far, e.Pos.X); }
            Assert.AreEqual(wall, e.Dizzy);
            if (wall) Assert.AreEqual(0f, end, 0.05f, "it ends at the side of the thing");
            else { var h = e.Def.Moves[move].Hits[0]; Assert.AreEqual(far - h.Offset.X - h.Half.X, end, 0.05f, "it ends where the charge really ends"); }
        }

        [Test]
        public void AWarningFollowsARamp()
        {
            var r = Rig.Empty(1, c => c.Levels[0].Stage = Field(new BlockDef { X0 = 0f, X1 = 3f, Z0 = 0f, Z1 = 5.5f, Top0 = 0f, Top1 = 1.4f }, new BlockDef { X0 = 3f, X1 = 7f, Z0 = 0f, Z1 = 5.5f, Top0 = 1.4f, Top1 = 1.4f }));
            var e = r.AddEnemy(EnemyKind.Boss, 9f); e.Pos.Y = e.Ground = 1.4f; e.StartMove(e.Def.Moves[1]);
            var path = new DangerPath(); path.Plan(e, r.Sim);
            Assert.AreEqual(3, path.Stretches.Count, "level, down the ramp, level");
            Assert.AreEqual(1.4f, path.Stretches[1].Y0, 0.02f); Assert.AreEqual(0f, path.Stretches[1].Y1, 0.02f);
        }

        [Test]
        public void SteppingAsideDodgesAHopper([Values(true, false)] bool step)
        {
            var r = Rig.Empty(); r.Body().Pos.Z = 1f;
            var hopper = Ready(r, EnemyKind.Hopper, 3f); hopper.TargetId = 1; hopper.Retarget = 9999;
            for (var t = 0; t < 60 && hopper.State != FighterState.Attack; t++) r.Tick();
            Assert.AreEqual(FighterState.Attack, hopper.State);
            var aim = hopper.Aim;
            for (var t = 0; t < 110 && hopper.State == FighterState.Attack; t++) r.Press(Btn.None, 0, step && t < 30 ? 1 : 0);
            Assert.AreEqual(!step, r.Body().Hp < 100f);
            if (step) Assert.Less(Math.Abs(hopper.Pos.Z - aim.Z), 0.4f, "it lands where it said it would");
        }

        [Test]
        public void ATosserStaysUpOnItsLedge()
        {
            var r = Rig.Empty(1, c => c.Levels[0].Stage = Field(new BlockDef { X0 = 0f, X1 = 6f, Z0 = 4f, Z1 = 5.5f, Top0 = 1.4f, Top1 = 1.4f }));
            r.Body().Pos = new Vec3(-2f, 0, 1f);
            var tosser = Ready(r, EnemyKind.Tosser, 5f, 3.7f); tosser.Pos.Y = tosser.Ground = 1.4f;
            for (var t = 0; t < 900; t++) { r.Press(Btn.None, t % 60 < 30 ? 1 : -1); r.Body().Hp = 100f; }
            Assert.AreEqual(1.4f, tosser.Pos.Y, 0.01f);
            Assert.Greater(r.Count(SimEventType.HazardLanded), 2);
        }

        [Test]
        public void TheBossGetsAngryOnceAndTakesItsHelpersWithIt()
        {
            var r = new Rig(1, false, 1, c =>
            {
                var last = c.Levels[0].Arenas[c.Levels[0].Arenas.Length - 1]; last.LockX = 0.5f; last.Waves[0].HelpersEvery = 120;
                c.Levels[0].Arenas = new[] { last };
            });
            Fighter Boss() => r.Sim.Fighters.Find(f => f.Def != null && f.Def.Kind == EnemyKind.Boss);
            for (var i = 0; i < 400 && Boss() == null; i++) r.Press(Btn.None, 1);
            var boss = Boss();
            Assert.IsFalse(r.Sim.Stage.BossAngry);
            boss.Hp = boss.MaxHp * 0.4f;
            var ink = false;
            for (var i = 0; i < 1500; i++) { r.Body().Invuln = 99; r.Tick(); ink |= r.Sim.Hazards.Exists(h => h.Kind == HazardKind.InkWave); }
            Assert.IsTrue(boss.Enraged && r.Sim.Stage.BossAngry && ink);
            Assert.AreEqual(1, r.Count(SimEventType.BossEnraged));
            Assert.IsTrue(r.Sim.Fighters.Exists(f => f.Helper && f.Alive), "helpers came");
            r.Sim.Hurt(boss, r.Body(), 1e9f); r.Tick(100);
            Assert.AreEqual(GamePhase.Results, r.Sim.Phase, "helpers never drag the fight out");
        }

        /// <summary>A flat stretch with a few things on it.</summary>
        internal static StageDef Field(params BlockDef[] blocks) => new StageDef
        { Ground = new[] { new GroundPoint(GroundKind.Desk, -1000f, 0, 0, 5.5f), new GroundPoint(GroundKind.Desk, 200000f, 0, 0, 5.5f) }, Blocks = blocks };
    }
}
