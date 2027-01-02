using System;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>The ground, the things on it and the things that fly over it.</summary>
    public class LevelTests
    {
        private static BlockDef Box(float x0, float x1, float z0, float z1, float top0, float top1 = -1f) =>
            new BlockDef { X0 = x0, X1 = x1, Z0 = z0, Z1 = z1, Top0 = top0, Top1 = top1 < 0f ? top0 : top1 };

        /// <summary>A hero at X -4 on a flat floor with the given things on it.</summary>
        private static Rig On(params BlockDef[] blocks) => Rig.Empty(1, c => c.Levels[0].Stage = EnemyTests.Field(blocks));

        [Test]
        public void TheLevelHasNoHolesAndNoStepTooHigh([Values(0, 1, 2)] int level)
        {
            var c = DefaultContent.Create();
            Assert.IsNull(c.Validate());
            var ground = new Terrain(c.Levels[level].Stage, c.Tuning.Depth); var last = ground.CameraHeight(-10f);
            for (var x = -12f; x < 176f; x += 0.05f)
            {
                for (var z = ground.ZMin(x); z <= ground.ZMax(x); z += 0.1f) Assert.That(ground.Floor(x, z), Is.InRange(0f, 6f));
                var height = ground.CameraHeight(x);
                if (x > -10f) Assert.Less(Math.Abs(height - last), 0.04f, "the camera jumps at " + x);
                last = height;
            }
        }

        [Test]
        public void ALevelThatWouldTrapPlayersIsRefused()
        {
            void Bad(Action<GameContent> edit, string why) { var c = DefaultContent.Create(); edit(c); StringAssert.Contains(why, c.Validate() ?? "nothing"); }
            Bad(c => c.Levels[0].Stage.Blocks[0].Top0 = c.Levels[0].Stage.Blocks[0].Top1 = 9f, "too high");
            Bad(c => Array.Find(c.Levels[0].Stage.Ground, g => g.Kind == GroundKind.Backpack).Y = 3f, "too high");
            Bad(c => c.Levels[0].Stage.Ground[3].ZMax = 1f, "no room");
            Bad(c => { foreach (var g in c.Levels[0].Stage.Ground) g.X = Math.Min(g.X, 163f); }, "reach past");
            Bad(c => c.Hazards = new HazardDef[0], "is not defined");
            Bad(c => c.Levels[0].Stage.Fans[0].Z = 3f, "stands in the way");
            Bad(c => c.Levels[0].Stage.Fans[0].Reach = 0f, "has no wind");
        }

        [Test]
        public void WallsStopFeetButNotJumps()
        {
            var r = On(Box(-2f, 3f, 0f, 5.5f, 1.3f)); var f = r.Body();
            for (var t = 0; t < 60; t++) r.Press(Btn.None, 1);
            Assert.Less(f.Pos.X, -2f); Assert.AreEqual(0f, f.Pos.Y);
            r.Press(Btn.Jump, 1); for (var t = 0; t < 40; t++) r.Press(Btn.None, 1);
            Assert.AreEqual(1.3f, f.Pos.Y, 0.001f, "a single jump gets onto it"); Assert.IsFalse(f.Airborne);
            for (var t = 0; t < 60; t++) r.Press(Btn.None, 1);
            Assert.AreEqual(0f, f.Pos.Y, "and walking off it simply lands on the floor"); Assert.Greater(f.Pos.X, 3f);
            Assert.AreEqual(100f, f.Hp);
        }

        [Test]
        public void TheWholeBodyStopsAtAPropFromEverySide([Values(1, -1)] int side, [Values(0, 1, 2, 3)] int hero)
        {
            // The real eraser and pencil sizes.
            foreach (var box in new[] { Box(-1f, 0.8f, 2f, 3.1f, 1.1f), Box(-1f, -0.5f, 0f, 3.4f, 0.6f) })
            {
                var r = On(box); var f = r.Body(); f.Stats = r.Sim.Heroes[hero];
                f.Pos = new Vec3(side > 0 ? -4f : 4f, 0, 2.6f);
                for (var t = 0; t < 120; t++) { r.Press(Btn.None, side); Clear(); }
                Assert.Less(Math.Abs(f.Pos.X - (side > 0 ? box.X0 : box.X1)), f.Girth + 0.15f, "but it gets right up to it");
                // Jumping on and walking off again ends up next to it, not in it.
                r.Press(Btn.Jump, side); for (var t = 0; t < 90; t++) r.Press(Btn.None, side);
                r.Tick(20); Clear();
                Assert.Greater((f.Pos.X - (box.X0 + box.X1) * 0.5f) * side, 0f, "a jump gets over");

                void Clear() => Assert.IsTrue(f.Pos.X + f.Girth <= box.X0 + 0.11f || f.Pos.X - f.Girth >= box.X1 - 0.11f, $"inside {box.X0}..{box.X1} at {f.Pos}");
            }
        }

        [Test]
        public void RampsAndLowEdgesAreJustWalkedOver()
        {
            var r = On(Box(-3f, 0f, 0f, 5.5f, 0f, 1.4f), Box(0f, 1f, 0f, 5.5f, 1.4f), Box(2f, 3f, 0f, 5.5f, 0.4f)); var f = r.Body();
            for (var t = 0; t < 40; t++) { r.Press(Btn.None, 1); Assert.IsFalse(f.Airborne, "feet stay on the ramp"); }
            Assert.AreEqual(1.4f, f.Pos.Y, 0.5f);
            for (var t = 0; t < 40; t++) r.Press(Btn.None, 1);
            Assert.Greater(f.Pos.X, 2f);
        }

        [Test]
        public void TheRampsInTheLevelCanBeWalkedUp([Values(0, 1, 2)] int level)
        {
            var c = DefaultContent.Create(); var ramps = 0;
            foreach (var b in c.Levels[level].Stage.Blocks)
            {
                if (b.Top0 == b.Top1) continue;
                ramps++;
                var r = new Rig(1, false, 1, x => x.Levels[0].Stage = c.Levels[level].Stage); var f = r.Body(); f.Invuln = 9999; var up = b.Top1 > b.Top0 ? 1 : -1;
                typeof(StageDirector).GetProperty("CameraX").SetValue(r.Sim.Stage, (b.X0 + b.X1) * 0.5f);
                f.Pos = new Vec3(up > 0 ? b.X0 - 0.6f : b.X1 + 0.6f, 0, (b.Z0 + b.Z1) * 0.5f); Motor.Clamp(f, r.Sim);
                for (var t = 0; t < 75 && (up > 0 ? f.Pos.X < b.X1 : f.Pos.X > b.X0); t++) r.Press(Btn.None, up);
                Assert.AreEqual(Math.Max(b.Top0, b.Top1), f.Pos.Y, 0.01f, $"ramp at {b.X0}");
            }
            Assert.AreEqual(level == 2 ? 1 : 3, ramps);
        }

        [Test]
        public void WhoeverTheScreenEdgePushesIntoAPropEndsUpOnTop()
        {
            var r = On(Box(-3f, -1f, 0f, 5.5f, 1.3f)); var f = r.Body();
            f.Pos.X = -2f; Motor.Clamp(f, r.Sim);
            Assert.AreEqual(1.3f, f.Pos.Y, 0.001f); Assert.IsFalse(f.Airborne);
        }

        [Test]
        public void EnemiesHopOverWhateverIsInTheirWay([Values(EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Hopper, EnemyKind.Captain, EnemyKind.Boss, EnemyKind.Swooper, EnemyKind.MagnetImp, EnemyKind.LockerTroll, EnemyKind.HallMonitor, EnemyKind.TaterTot, EnemyKind.BaronBrainfreeze, EnemyKind.KingMegaMelt)] EnemyKind kind)
        {
            var r = On(Box(-1f, 0.5f, 0f, 5.5f, 1.4f)); r.Body().Invuln = 99999;
            var e = r.AddEnemy(kind, 6.5f); e.Cooldown = 0;
            var near = 99f;
            for (var t = 0; t < 900; t++) { r.Body().Invuln = 9; r.Tick(); near = Math.Min(near, Math.Abs(e.Pos.X - r.Body().Pos.X)); }
            Assert.Less(near, 2.8f);
        }

        [Test]
        public void NotEvenAPaperclipHoldsAnEnemyUp([Values(EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Captain, EnemyKind.Boss)] EnemyKind kind, [Values(6f, -6f)] float from)
        {
            var r = On(Box(from > 0 ? -1f : -7.2f, from > 0 ? -0.65f : -6.85f, 0f, 5.5f, 0.9f)); var f = r.Body(); f.Pos.X = -4f;
            var e = r.AddEnemy(kind, from); e.EnterTicks = 180; e.Cooldown = 0; var near = 99f;
            for (var t = 0; t < 600; t++) { f.Invuln = 9; r.Tick(); near = Math.Min(near, Math.Abs(e.Pos.X - f.Pos.X)); }
            Assert.Less(near, 2.2f);
        }

        /// <summary>A hero on one side of the front edge of a ledge and an enemy on the other, close enough to touch.</summary>
        private static Rig Across(float height, bool heroUp, EnemyKind kind, out Fighter enemy)
        {
            var r = On(Box(-6f, 6f, 4f, 5.5f, height)); var h = r.Body(); var e = enemy = r.AddEnemy(kind, 0f);
            h.Pos = new Vec3(0f, heroUp ? height : 0f, heroUp ? 4.2f : 3.8f); h.Ground = h.Pos.Y; h.Facing = 1;
            e.Pos = new Vec3(1f, heroUp ? 0f : height, heroUp ? 3.8f : 4.2f); e.Ground = e.Pos.Y;
            return r;
        }

        [TestCase(MoveId.Jab1, 1.4f, false, false)]
        [TestCase(MoveId.Finisher, 1.4f, false, false)]
        [TestCase(MoveId.DashAttack, 1.4f, false, false)]
        [TestCase(MoveId.Sweep, 1.4f, false, false)]
        [TestCase(MoveId.Launcher, 1.4f, false, true)]
        [TestCase(MoveId.Jab1, 1.4f, true, false)]
        [TestCase(MoveId.Jab1, 0.55f, false, true)]
        [TestCase(MoveId.Jab1, 0.55f, true, true)]
        [TestCase(MoveId.Sweep, 0.55f, false, true)]
        public void OnlyWhatReachesTheBodyHitsAcrossALedge(MoveId id, float height, bool heroUp, bool lands)
        {
            var r = Across(height, heroUp, EnemyKind.Tosser, out var e);
            r.Body().StartMove(r.Sim.Content.HeroMove(id)); r.Tick(12);
            Assert.AreEqual(lands, e.Hp < e.MaxHp);
        }

        [Test]
        public void AJumpAttackStillHitsSomeoneOnALedge()
        {
            var r = Across(1.4f, false, EnemyKind.Tosser, out var e);
            r.Press(Btn.Jump); r.Tick(8); r.Press(Btn.Attack); r.Tick(10);
            Assert.Less(e.Hp, e.MaxHp);
        }

        [Test]
        public void APunchLinesUpWithSomeoneItCanReach()
        {
            var r = Across(1.4f, false, EnemyKind.Tosser, out _); var near = r.AddEnemy(EnemyKind.Dummy, 1.2f, -0.7f);
            r.Press(Btn.Attack);
            Assert.Less(r.Body().SlideZ, 0f); r.Tick(12);
            Assert.Less(near.Hp, near.MaxHp);
        }

        [Test]
        public void EnemiesDoNotSwingThroughALedgeEither([Values(EnemyKind.Grunt, EnemyKind.Brute)] EnemyKind kind, [Values(true, false)] bool heroUp)
        {
            var r = Across(1.4f, heroUp, kind, out var e);
            e.Facing = -1; e.StartMove(e.Def.Moves[0]); r.Tick(60);
            Assert.AreEqual(100f, r.Body().Hp);
        }

        /// <summary>Wherever a hero stands still, on a wide ledge or a narrow pot, every enemy finds a way to hit it.</summary>
        [Test]
        public void NoLedgeIsASafePlaceToStand(
            [Values(EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Hopper, EnemyKind.Dasher, EnemyKind.Captain, EnemyKind.Boss, EnemyKind.Swooper, EnemyKind.MagnetImp, EnemyKind.LockerTroll, EnemyKind.HallMonitor, EnemyKind.TaterTot, EnemyKind.BaronBrainfreeze, EnemyKind.KingMegaMelt)] EnemyKind kind,
            [Values(0.95f, 1.4f)] float height, [Values(false, true)] bool narrow, [Values(false, true)] bool heroUp, [Values(0f, 0.5f, 1f)] float across)
        {
            float x0 = narrow ? -0.6f : -4f, x1 = narrow ? 0.7f : 4f, z0 = narrow ? 1.6f : 4f, z1 = narrow ? 2.8f : 5.5f;
            var r = On(Box(x0, x1, z0, z1, height)); var h = r.Body();
            // Up: from the front corner to the back one. Down: along the front edge.
            h.Pos = heroUp ? new Vec3(x0 + (x1 - x0) * across, height, z0 + (z1 - z0) * across) : new Vec3(x0 + (x1 - x0) * across, 0f, z0 - 0.15f);
            h.Ground = h.Pos.Y;
            var e = r.AddEnemy(kind, 0f); e.Cooldown = 0;
            e.Pos = heroUp ? new Vec3(5.5f, 0f, 1f) : new Vec3((x0 + x1) * 0.5f, height, (z0 + z1) * 0.5f); e.Ground = e.Pos.Y;
            var t = 0; while (h.Hp >= 100f && t++ < 1200) r.Tick();
            Assert.Less(h.Hp, 100f, "safe for 20 seconds");
        }

        /// <summary>It is as good as where the hero is then, but still up there. It used to stop and wait for ever.</summary>
        [Test]
        public void AnEnemyRightAboveAHeroComesDown(
            [Values(EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Captain)] EnemyKind kind, [Values(true, false)] bool inFront)
        {
            var r = On(Box(-7f, -1f, 2f, 3.5f, 1.4f)); var hero = r.Body();
            hero.Pos = new Vec3(-4f, 0f, inFront ? 1.99f : 3.51f);
            var foe = r.AddEnemy(kind, 0.02f); foe.Cooldown = 0;
            foe.Pos = foe.PrevPos = new Vec3(-3.98f, 1.4f, inFront ? 2.05f : 3.45f); foe.Ground = 1.4f;
            for (var t = 0; t < 600 && foe.Pos.Y > 0.01f; t++) r.Tick();
            Assert.AreEqual(0f, foe.Pos.Y, 0.01f, "still at " + foe.Pos);
        }

        [Test]
        public void EnemiesOnLedgesStandCloseEnoughForAnUppercut([Values(0, 1, 2)] int level)
        {
            var c = DefaultContent.Create(); var checkedAny = false;
            foreach (var a in c.Levels[level].Arenas) foreach (var w in a.Waves) foreach (var g in w.Groups)
            {
                if (!g.Drop) continue;
                foreach (var b in c.Levels[level].Stage.Blocks)
                {
                    if (a.LockX + g.X < b.X0 || a.LockX + g.X > b.X1 || g.Z < b.Z0 || g.Z > b.Z1) continue;
                    checkedAny = true;
                    Assert.Less(g.Z - (b.Z0 - 0.15f) + 0.25f, 0.6f + c.Enemy(g.Kind).BodyHalf.Z, a.Name);
                    // They land side by side, and with four players there are more of them.
                    var wide = WaveScaler.Scale(g.BaseCount, 4, c.Tuning).Count / 2 * 1.4f;
                    Assert.GreaterOrEqual(a.LockX + g.X - wide, b.X0, a.Name); Assert.LessOrEqual(a.LockX + g.X + wide, b.X1, a.Name);
                }
            }
            Assert.IsTrue(checkedAny);
        }

        [Test]
        public void PushingAlongTheScreenEdgeDoesNotClimbAProp()
        {
            var r = On(Box(-7.5f, -6.4f, 0f, 2f, 1.2f)); var f = r.Body(); f.Pos = new Vec3(-6.5f, 0, 3f);
            for (var t = 0; t < 90; t++) { r.Press(Btn.None, -1, -1); Assert.AreEqual(0f, f.Pos.Y); }
        }

        [Test]
        public void ThePadReachesTheBridge()
        {
            var r = Rig.Empty(1, c => { c.Levels[0].Stage = EnemyTests.Field(Box(-2f, 3f, 3.5f, 5.5f, 1.4f)); c.Levels[0].Stage.Pads = new[] { new PadDef { X = -3.6f, Z = 4.5f } }; });
            var f = r.Body(); f.Pos = new Vec3(-5f, 0, 4.5f);
            for (var t = 0; t < 75; t++) r.Press(Btn.None, 1);
            Assert.AreEqual(1, r.Count(SimEventType.Bounced));
            Assert.AreEqual(1.4f, f.Pos.Y, 0.001f);
        }

        [Test]
        public void GlueBottleInTheCubbyIsOutOfBounds()
        {
            var c = DefaultContent.Create();
            var ground = new Terrain(c.Levels[0].Stage, c.Tuning.Depth);
            // The lunchbox still runs all the way back to 6.2, then the back edge steps forward before the glue bottle (X 61.0..62.2, Z 5.84..6.56).
            Assert.AreEqual(6.2f, ground.ZMax(59.5f), 0.001f);
            for (var x = 61.0f; x <= 62.2f; x += 0.1f)
                Assert.LessOrEqual(ground.ZMax(x), 5.25f, $"too close to glue bottle at X {x:0.0}");

            var r = new Rig(1, false, 1, x => x.Levels[0].Stage = c.Levels[0].Stage); var f = r.Body(); f.Invuln = 9999;
            typeof(StageDirector).GetProperty("CameraX").SetValue(r.Sim.Stage, 61.6f);
            f.Pos = f.PrevPos = new Vec3(61.6f, 0f, 3.0f); f.Ground = 0f;
            for (var t = 0; t < 120; t++) r.Press(Btn.None, 0, 1);
            Assert.AreEqual(5.2f, f.Pos.Z, 0.01f, "hero walked into the glue bottle");

            // Walking right off the back edge of the lunchbox slides in front of the glue bottle instead of into it.
            f.Pos = f.PrevPos = new Vec3(59.0f, 1.4f, 6.2f); f.Ground = 1.4f;
            for (var t = 0; t < 90; t++) r.Press(Btn.None, 1, 1);
            Assert.Greater(f.Pos.X, 61.5f);
            Assert.LessOrEqual(f.Pos.Z, 5.25f);
        }

        [Test]
        public void GlueSlowsWalkingButNotDodging()
        {
            float Travel(bool glue, Btn b)
            {
                var r = Rig.Empty(1, c => { c.Levels[0].Stage = EnemyTests.Field(); if (glue) c.Levels[0].Stage.Surfaces = new[] { new SurfaceDef { Kind = SurfaceKind.Glue, X = 0, Z = 2.75f, HalfX = 50, HalfZ = 50 } }; });
                var from = r.Body().Pos.X;
                r.Press(b, 1); for (var t = 0; t < 14; t++) r.Press(Btn.None, 1);
                return r.Body().Pos.X - from;
            }
            Assert.Less(Travel(true, Btn.None), Travel(false, Btn.None) * 0.7f);
            Assert.AreEqual(Travel(false, Btn.Guard), Travel(true, Btn.Guard), 0.01f);
        }

        [Test]
        public void WetPaintKeepsFeetSliding()
        {
            var r = Rig.Empty(1, c => { c.Levels[0].Stage = EnemyTests.Field(); c.Levels[0].Stage.Surfaces = new[] { new SurfaceDef { Kind = SurfaceKind.Paint, X = 0, Z = 2.75f, HalfX = 50, HalfZ = 50 } }; });
            for (var t = 0; t < 60; t++) r.Press(Btn.None, 1);
            var x = r.Body().Pos.X; r.Tick(20);
            Assert.Greater(r.Body().Pos.X, x + 0.5f, "it does not stop at once");
            r.Tick(120); x = r.Body().Pos.X; r.Tick(30);
            Assert.AreEqual(x, r.Body().Pos.X, 0.05f, "but it does stop");
        }

        /// <summary>A hero and a fan behind the path, which blows across it to the left and towards the player.</summary>
        private static Rig Windy(params BlockDef[] blocks) => Rig.Empty(1, c => { c.Levels[0].Stage = EnemyTests.Field(blocks); c.Levels[0].Stage.Fans = new[] { new FanDef { X = 3f, Z = 6.2f } }; });

        private static void Gust(Rig r, bool blowing) { for (var t = 0; t < 400 && r.Sim.Stage.Blowing(r.Sim.Stage.Fans[0]) != blowing; t++) r.Tick(); r.Tick(); Assert.AreEqual(blowing, r.Sim.Stage.Blowing(r.Sim.Stage.Fans[0])); }

        private static void Put(Fighter f, float x, float z) { f.Pos = f.PrevPos = new Vec3(x, 0f, z); f.Vel = default; f.Ground = 0f; }

        [Test]
        public void TheFanPushesHeroesAndEnemiesInFrontOfItAndNobodyElse([Values(true, false)] bool hero)
        {
            // In the middle of the wind, then beside it, in front of it but too far to the right, and past its end.
            foreach (var (x, z, pushed) in new[] { (-0.9f, 3.2f, true), (-3.5f, 4.8f, false), (3f, 1f, false), (4.5f, 5f, false), (-6f, 0.2f, false) })
            {
                var r = Windy(); Gust(r, false); Gust(r, true);
                var f = hero ? r.Body() : r.AddEnemy(EnemyKind.Dummy, 0f);
                if (!hero) Put(r.Body(), -6.5f, 5f);
                Put(f, x, z); r.Tick(20);
                if (pushed) { Assert.Less(f.Pos.X, x - 0.7f, $"at {x}, {z}"); Assert.Less(f.Pos.Z, z - 0.5f, "the way the fan looks"); }
                else { Assert.AreEqual(x, f.Pos.X, 0.001f, $"at {x}, {z}"); Assert.AreEqual(z, f.Pos.Z, 0.001f); }
            }
        }

        [Test]
        public void BetweenGustsAndWhileBlockingTheFanMovesNobody()
        {
            var r = Windy(); var f = r.Body();
            Gust(r, true); Gust(r, false); Put(f, -0.9f, 3.2f); r.Tick(20); Assert.AreEqual(-0.9f, f.Pos.X, 0.001f);
            Gust(r, true); Put(f, -0.9f, 3.2f); r.Press(Btn.Guard); Put(f, -0.9f, 3.2f);
            for (var t = 0; t < 20; t++) r.Hold(Btn.Guard);
            Assert.AreEqual(FighterState.Block, f.State); Assert.AreEqual(-0.9f, f.Pos.X, 0.001f);
        }

        [Test]
        public void AHeroCanWalkAgainstTheWind()
        {
            var r = Windy(); Gust(r, false); Gust(r, true); var f = r.Body(); Put(f, -0.9f, 3.2f);
            for (var t = 0; t < 20; t++) r.Press(Btn.None, 1);
            Assert.Greater(f.Pos.X, -0.9f + 0.4f);
        }

        [Test]
        public void BeingBlownAgainstSomethingIsNotWalkingIntoIt()
        {
            var r = Windy(Box(-3f, -1.9f, 1.5f, 4f, 1.2f)); Gust(r, false); Gust(r, true); var f = r.Body(); Put(f, -0.9f, 3.2f);
            for (var t = 0; t < 20; t++) { r.Tick(); Assert.IsFalse(f.Bumped); }
            Assert.Greater(f.Pos.X, -1.9f, "and it does stop there");
        }

        [Test]
        public void AChargeThroughTheWindEndsWhereItsWarningSays()
        {
            float End(bool wind)
            {
                var r = wind ? Windy() : On(); if (wind) { Gust(r, false); Gust(r, true); }
                Put(r.Body(), -6.5f, 5f); r.Body().Invuln = 9999;
                var e = r.AddEnemy(EnemyKind.Dasher, 0f); Put(e, 1.5f, 5f); e.Facing = -1;
                e.StartMove(e.Def.Moves[0]); e.MoveTime = e.PrevMoveTime = e.Move.LungeFrom - 1f;
                var path = new DangerPath(); path.Plan(e, r.Sim); var says = path.Stretches[path.Stretches.Count - 1].X1;
                for (var t = 0; t < 30; t++) { r.Tick(); if (e.Hurtling) Assert.AreEqual(5f, e.Pos.Z, 0.08f, "stays in its lane"); }
                Assert.Less(e.Pos.X, -3f);
                return says;
            }
            Assert.AreEqual(End(false), End(true), 0.01f);
        }

        [Test]
        public void AFanIsInSightDuringItsFightAndBlowsAcrossIt([Values(0, 1, 2)] int level)
        {
            var c = DefaultContent.Create(); var t = c.Tuning; var stage = c.Levels[level].Stage;
            // The first magnet of the hallway and the first steam vent of the cafeteria are there to be met before the fight. The belt is a whole zone.
            var fans = Array.FindAll(stage.Fans, f => f.Kind != FanKind.Conveyor && (level == 0 || f.X > (level == 1 ? 75f : 80f))); Assert.AreEqual(level == 0 ? 1 : 2, fans.Length);
            var arena = Array.Find(c.Levels[level].Arenas, a => Array.TrueForAll(fans, f => Math.Abs(a.LockX - f.X) <= t.HalfWidth)); // That far back the picture is wider still, so all of it fits.
            Assert.IsNotNull(arena, "no fight is close enough to see it");
            var ground = new Terrain(stage, t.Depth); int windy = 0, all = 0;
            for (var x = arena.LockX - t.HalfWidth; x < arena.LockX + t.HalfWidth; x += 0.1f)
            for (var z = ground.ZMin(x); z < ground.ZMax(x); z += 0.1f) { all++; if (Array.Exists(fans, f => f.Blows(x, z))) windy++; }
            Assert.That(windy / (float)all, Is.InRange(level == 2 ? 0.06f : 0.12f, 0.42f), "enough to matter, with plenty of room beside it");
        }

        [Test]
        public void ACrayonBoxBreaksAndGivesItsHeart()
        {
            var box = Box(-3f, -1.8f, 2f, 3.5f, 1.2f); box.Hits = 3; box.Heart = true;
            var r = On(box); var f = r.Body();
            for (var t = 0; t < 150; t++) r.Press(t % 8 == 0 ? Btn.Attack : Btn.None);
            Assert.AreEqual(2, r.Count(SimEventType.BlockHit)); Assert.AreEqual(1, r.Count(SimEventType.BlockBroken));
            Assert.AreEqual(1, r.Sim.Stage.Pickups.Count);
            r.HurtHero(0, 50); for (var t = 0; t < 60; t++) r.Press(Btn.None, 1);
            Assert.Greater(f.Pos.X, -1.8f, "nothing is in the way any more"); Assert.Greater(f.Hp, 50f);
        }

        [Test]
        public void ABrokenBoxIsWholeAgainInTheNextRun()
        {
            var box = Box(-3f, -1.8f, 2f, 3.5f, 1.2f); box.Hits = 1;
            var r = On(box); r.Press(Btn.Attack); r.Tick(10);
            Assert.IsTrue(r.Sim.Stage.Terrain.Blocks[0].Broken);
            r.Sim.Stage.Restart(false);
            Assert.IsFalse(r.Sim.Stage.Terrain.Blocks[0].Broken);
        }

        [Test]
        public void JumpingClearsMarkersPlanesAndInk([Values(HazardKind.Marker, HazardKind.PaperPlane, HazardKind.InkWave)] HazardKind kind, [Values(true, false)] bool jump)
        {
            var r = On(); var f = r.Body(); var from = r.Sim.Hazards.Count;
            if (kind == HazardKind.InkWave)
            {
                var boss = r.AddEnemy(EnemyKind.Boss, 7f); boss.Facing = 1; boss.StartMove(boss.Def.Moves[2]); boss.MoveTime = boss.Move.Hits[0].From - 1f;
            }
            else HazardRules.Roll(kind, f.Pos.Z, r.Sim);
            r.Tick(2); Assert.AreEqual(from + 1, r.Sim.Hazards.Count);
            for (var t = 0; t < 290 && r.Sim.Hazards.Count > 0; t++)
            {
                var h = r.Sim.Hazards[0];
                var gap = kind == HazardKind.InkWave ? h.Pos.X - f.Pos.X - h.Radius : h.Pos.X - f.Pos.X;
                r.Press(jump && !f.Airborne && gap > 0f && gap < 2f ? Btn.Jump : Btn.None);
            }
            Assert.AreEqual(!jump, f.Hp < 100f);
        }

        [Test]
        public void ChalkShowsWhereItLandsAndCanBeHitAway()
        {
            foreach (var bat in new[] { false, true })
            {
                var r = On(); var f = r.Body(); var tosser = r.AddEnemy(EnemyKind.Tosser, 6f); tosser.TargetId = 1; tosser.Retarget = 9999;
                tosser.StartMove(tosser.Def.Moves[0]); tosser.MoveTime = tosser.Move.Hits[0].From - 1f;
                r.Tick(2);
                var chalk = r.Sim.Hazards[0];
                Assert.AreEqual(f.Pos.X, chalk.Target.X, 0.01f);
                for (var t = 0; t < 60; t++) r.Press(bat && chalk.Age == chalk.Def.Life - 14 ? Btn.Attack : Btn.None);
                Assert.AreEqual(bat ? 1 : 0, r.Count(SimEventType.HazardBatted));
                Assert.AreEqual(bat, f.Hp >= 100f);
            }
        }

        [Test]
        public void NothingInTheAirSurvivesAnUltimateOrAContinue()
        {
            var r = On(); r.AddEnemy(EnemyKind.Dummy, 3f);
            HazardRules.Roll(HazardKind.Marker, 2.7f, r.Sim); r.Slot().Meter = 100; r.Press(Btn.Special); r.Tick(41);
            Assert.AreEqual(0, r.Sim.Hazards.Count);
            HazardRules.Roll(HazardKind.Marker, 2.7f, r.Sim); r.HurtHero(0, 1000); r.Tick(70); r.Press(Btn.Attack);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase); Assert.AreEqual(0, r.Sim.Hazards.Count);
        }

        [Test]
        public void TheTrainingRoomIsFlatAndEmpty()
        {
            var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), 1, true);
            Assert.IsTrue(sim.Stage.Terrain.Flat); Assert.AreEqual(0, sim.Stage.Terrain.Blocks.Length + sim.Stage.Pads.Length + sim.Stage.Surfaces.Length + sim.Stage.Fans.Length);
        }

        /// <summary>What this whole change was about. Before it, someone who only mashed took next to no damage before the boss.</summary>
        [Test]
        public void MashingAloneGetsPunishedMoreAndMoreAlongTheWay()
        {
            var early = 0f; var late = 0f;
            for (uint seed = 1; seed <= 4; seed++)
            {
                var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), seed); sim.Join(0); sim.Begin();
                var cmd = new PlayerCommand[4];
                for (var t = 0; t < 60 * 60 * 12 && sim.Phase != GamePhase.Results; t++)
                {
                    cmd[0] = Bots.OnlyMash(sim, sim.Slots[0], t);
                    var arena = sim.Stage.ArenaIndex; sim.Tick(cmd);
                    foreach (var e in sim.Events) if (e.Type == SimEventType.Hit && e.Id == 1) { if (arena < 2) early += e.Value / 4f; else if (arena < 6) late += e.Value / 4f; }
                }
                Assert.AreEqual(GamePhase.Results, sim.Phase, "and it can still be finished");
            }
            TestContext.WriteLine($"first two fights {early:0}, next four {late:0}");
            Assert.That(early, Is.InRange(8f, 80f), "a warm-up, but not nothing");
            Assert.Greater(late, 120f);
        }
    }
}
