using System;
using System.Collections.Generic;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    public class CombatTests
    {
        private static List<MoveId> Mash(Rig r, int gap, int ticks, float x = 0, float z = 0)
        {
            var seen = new List<MoveId>(); MoveDef last = null; var lastTime = 0f;
            for (var t = 0; t < ticks; t++)
            {
                r.Press(t % gap == 0 ? Btn.Attack : Btn.None, x, z);
                var f = r.Body();
                if (f.Move != null && (f.Move != last || f.MoveTime < lastTime)) seen.Add(f.Move.Id);
                last = f.Move; lastTime = f.MoveTime;
            }
            return seen;
        }

        [Test]
        public void MashingAloneRunsTheWholeCombo([Values(6, 8, 10, 20)] int gap, [Values(0, 1, 2, 3)] int hero)
        {
            var r = Rig.Empty(); r.Body().Stats = r.Sim.Heroes[hero];
            var seen = Mash(r, gap, 220);
            CollectionAssert.AreEqual(new[] { MoveId.Jab1, MoveId.Jab2, MoveId.Hook, MoveId.Finisher }, seen.GetRange(0, 4));
        }

        [Test]
        public void WalkingInAnyDirectionWhileMashingStillGivesTheCombo()
        {
            foreach (var d in new[] { (0f, 1f), (0f, -1f), (0.7f, 0.7f), (1f, 0f), (-0.7f, -0.7f) })
            {
                var r = Rig.Empty();
                r.Tick(); for (var i = 0; i < 15; i++) r.Press(Btn.None, d.Item1, d.Item2);
                var seen = Mash(r, 8, 200, d.Item1, d.Item2);
                CollectionAssert.AreEqual(new[] { MoveId.Jab1, MoveId.Jab2, MoveId.Hook, MoveId.Finisher }, seen.GetRange(0, 4), d.ToString());
            }
        }

        [Test]
        public void AWobblyStickWhileWalkingUpKeepsTheCombo()
        {
            var r = Rig.Empty(); for (var i = 0; i < 15; i++) r.Press(Btn.None, 0.36f, 0.9f);
            for (var t = 0; t < 200; t++)
            {
                r.Press(t % 8 == 0 ? Btn.Attack : Btn.None, t % 5 < 2 ? 0.36f : 0.42f, 0.9f);
                Assert.AreNotEqual(MoveId.Launcher, r.Body().Move?.Id);
            }
        }

        [Test]
        public void ASpikeOnTheTickOfALaunchCannotStrandAnyone()
        {
            var r = Rig.Empty(); var e = r.AddEnemy(EnemyKind.Dummy, 5f);
            e.Set(FighterState.Launched); e.Pos.Y = 0; e.Vel = new Vec3(2, -12, 0);
            r.Tick(120);
            Assert.AreEqual(FighterState.Free, e.State);
        }

        [Test]
        public void TwoUltimatesAtOnceDoNotWasteASecondMeter()
        {
            var r = Rig.Empty(2); r.AddEnemy(EnemyKind.Grunt, 2f);
            r.Slot(0).Meter = r.Slot(1).Meter = 100;
            r.Cmd[0] = r.Cmd[1] = new PlayerCommand(0, 0, Btn.Special); r.Tick();
            Assert.AreEqual(0, r.Slot(0).Meter); Assert.AreEqual(100, r.Slot(1).Meter);
        }

        [Test]
        public void TheBossSlamReachesAHoveringHero()
        {
            var r = Rig.Empty(); var b = r.AddEnemy(EnemyKind.Boss, 1.5f); b.Facing = -1;
            b.StartMove(b.Def.Moves[0]); b.MoveTime = 53.5f;
            r.Body().Pos.Y = 2.8f; r.Tick(3);
            Assert.Less(r.Body().Hp, 100f);
        }

        [Test]
        public void HoldingTheOtherWayTurnsAtOnceWhileMashing([Values(6, 8, 10)] int gap)
        {
            for (var turnAt = 10; turnAt < 60; turnAt++)
            {
                var r = Rig.Empty(); var waited = 0;
                for (var t = 0; t < turnAt; t++) r.Press(t % gap == 0 ? Btn.Attack : Btn.None, 1);
                for (var t = turnAt; r.Body().Facing > 0; t++) { r.Press(t % gap == 0 ? Btn.Attack : Btn.None, -1); waited++; }
                Assert.LessOrEqual(waited, 6 + 7, "at most one active window plus its hitstop");
            }
        }

        [Test]
        public void AttackingNeverTurnsTowardAnEnemyBehind([Values(1, -1)] int facing)
        {
            var r = Rig.Empty(); r.Press(Btn.None, facing); r.Tick();
            var behind = r.AddEnemy(EnemyKind.Dummy, -1f * facing);
            for (var t = 0; t < 120; t++) { r.Press(t % 8 == 0 ? Btn.Attack : Btn.None); Assert.AreEqual(facing, r.Body().Facing); }
            Assert.AreEqual(behind.MaxHp, behind.Hp);
        }

        private static float Travel(MoveId id, float x)
        {
            var r = Rig.Empty(); var f = r.Body(); var from = f.Pos.X;
            f.StartMove(r.Sim.Content.HeroMove(id));
            while (f.State == FighterState.Attack) r.Press(Btn.None, x);
            return f.Pos.X - from;
        }

        [Test]
        public void GroundAttacksOnlyMoveForwardWhilePushingForward(
            [Values(MoveId.Jab1, MoveId.Jab2, MoveId.Hook, MoveId.Finisher, MoveId.Launcher, MoveId.Sweep, MoveId.DashAttack)] MoveId id)
        {
            Assert.AreEqual(0f, Travel(id, 0), 0.001f);
            Assert.Greater(Travel(id, 1), 0.2f);
        }

        [Test]
        public void DivesGoStraightDownUnlessPushingForward([Values(0f, 1f)] float x)
        {
            var r = Rig.Empty(); var f = r.Body(); f.Pos.Y = 3f; r.Tick(); var from = f.Pos.X;
            r.Press(Btn.Attack, 0, -1);
            Assert.AreEqual(MoveId.Dive, f.Move.Id);
            while (f.State == FighterState.Attack) r.Press(Btn.None, x);
            if (x == 0f) Assert.AreEqual(from, f.Pos.X, 0.001f); else Assert.Greater(f.Pos.X, from + 0.2f);
        }

        [Test]
        public void StandingStillTheWholeComboStillLands([Values(0.6f, 0.9f, 1.2f)] float distance, [Values(0, 1, 2, 3)] int hero)
        {
            var r = Rig.Empty(); r.Body().Stats = r.Sim.Heroes[hero];
            r.AddEnemy(EnemyKind.Dummy, distance);
            for (var t = 0; t < 100 && r.Count(SimEventType.Hit) < 4; t++) r.Press(t % 8 == 0 ? Btn.Attack : Btn.None);
            Assert.AreEqual(4, r.Count(SimEventType.Hit));
        }

        [Test]
        public void AWobblingStickDoesNotSpinTheHero()
        {
            var r = Rig.Empty(); var rng = new SimRandom(3); int turns = 0, last = 1;
            for (var t = 0; t < 600; t++)
            {
                r.Press(t % 8 == 0 ? Btn.Attack : Btn.None, rng.Range(-0.6f, 0.6f));
                if (r.Body().Facing != last) { turns++; last = r.Body().Facing; }
            }
            Assert.Less(turns, 60, "at most about six turns a second, even with a stick flailing at random");
        }

        [Test]
        public void TappingLeftAndRightQuicklyDoesNotFlipTheHero([Values(2, 3, 5, 7, 9)] int hold, [Values(0, 1)] int bothKeys)
        {
            var r = Rig.Empty(); int turns = 0, last = r.Body().Facing;
            void Go(float x) { r.Press(Btn.None, x); if (r.Body().Facing != last) { turns++; last = r.Body().Facing; } }
            for (var i = 0; i < 40; i++)
                for (var t = 0; t < hold; t++) Go(t < bothKeys ? 0f : i % 2 == 0 ? 1f : -1f);
            Assert.LessOrEqual(turns, 1);
            for (var t = 0; t < 10; t++) Go(-1f);
            Assert.AreEqual(-1, last, "settles on the side that is held");
        }

        /// <summary>Enemies: none, one in front, one behind, or one on each side.</summary>
        [Test]
        public void TappingLeftAndRightQuicklyWhileMashingDoesNotFlipTheHero(
            [Values(2, 3, 5, 7, 9)] int hold, [Values(0, 1, 2)] int bothKeys, [Values(5, 8, 11)] int gap, [Values(0, 1, 2, 3)] int enemies)
        {
            if (bothKeys >= hold) return;
            var r = Rig.Empty(); int turns = 0, swings = 0, last = r.Body().Facing;
            if ((enemies & 1) != 0) r.AddEnemy(EnemyKind.Grunt, 1.3f, 0, 100000f);
            if ((enemies & 2) != 0) r.AddEnemy(EnemyKind.Grunt, -1.3f, 0, 100000f);
            var tick = 0;
            void Go(float x)
            {
                r.Body().Hp = 100f;
                r.Press(tick++ % gap == 0 ? Btn.Attack : Btn.None, x);
                if (r.Body().State == FighterState.Attack) swings++;
                if (r.Body().Facing != last) { turns++; last = r.Body().Facing; }
            }
            while (tick < 240) { var i = tick / hold; Go(tick % hold < bothKeys ? 0f : i % 2 == 0 ? 1f : -1f); }
            Assert.Greater(swings, 100, "really is attacking");
            Assert.AreEqual(0, turns, "never flips, and never turns toward an enemy behind");
            for (var t = 0; t < 30; t++) Go(-1f);
            Assert.AreEqual(-1, last, "settles on the side that is held");
            for (var t = 0; t < 30; t++) Go(1f);
            Assert.AreEqual(1, last, "and still turns afterwards");
        }

        [Test]
        public void MashingWhileWigglingStillHitsTheEnemyInFront()
        {
            var r = Rig.Empty(); var e = r.AddEnemy(EnemyKind.Grunt, 1.2f, 0, 1000f);
            for (var t = 0; t < 120; t++) r.Press(t % 8 == 4 ? Btn.Attack : Btn.None, t / 5 % 2 == 0 ? 1f : -1f);
            Assert.Less(e.Hp, 1000f);
        }

        [Test]
        public void TheLastTapDecidesWhichWayAHeroEndsUpFacing()
        {
            var r = Rig.Empty();
            foreach (var x in new[] { 1f, -1f, 1f }) for (var t = 0; t < 4; t++) r.Press(Btn.None, x);
            r.Tick(12); Assert.AreEqual(1, r.Body().Facing);
            foreach (var x in new[] { -1f, 1f, -1f }) for (var t = 0; t < 4; t++) r.Press(Btn.None, x);
            r.Tick(12); Assert.AreEqual(-1, r.Body().Facing);
        }

        [Test]
        public void AnOrdinaryTurnIsInstant()
        {
            var r = Rig.Empty();
            for (var i = 0; i < 12; i++)
            {
                var x = i % 2 == 0 ? -1f : 1f;
                for (var t = 0; t < 10; t++) { r.Press(Btn.None, x); Assert.AreEqual(Math.Sign(x), r.Body().Facing); }
            }
        }

        [Test]
        public void AnEnemyDoesNotFlipWhenTheHeroWigglesOnTopOfIt()
        {
            var r = Rig.Empty(); var e = r.AddEnemy(EnemyKind.Grunt, 0.23f); int turns = 0, last = e.Facing, sides = 0; var side = 0;
            for (var t = 0; t < 100; t++)
            {
                e.Pos = new Vec3(0.23f, 0, r.Body().Pos.Z); if (t == 0) r.Body().Pos.X = 0f;
                r.Press(Btn.None, t / 5 % 2 == 0 ? 1f : -1f);
                var now = Math.Sign(r.Body().Pos.X - 0.23f); if (now != side) { sides++; side = now; }
                if (e.Facing != last) { turns++; last = e.Facing; }
            }
            Assert.Greater(sides, 10, "the hero really does cross over"); Assert.LessOrEqual(turns, 2);
        }

        [Test]
        public void DiagonalsAreFullSpeedOnBothAxes()
        {
            foreach (var d in new[] { 0.7071f, 1f })
            {
                var r = Rig.Empty(); var p = r.Body().Pos;
                for (var i = 0; i < 12; i++) r.Press(Btn.None, -d, d);
                Assert.AreEqual(-5.5f * 0.2f, r.Body().Pos.X - p.X, 0.05f);
                Assert.AreEqual(6.2f * 0.2f, r.Body().Pos.Z - p.Z, 0.05f);
            }
        }

        [Test]
        public void HoldingForwardWhileMashingStaysOnTheEnemy([Values(6, 8, 10)] int gap, [Values(EnemyKind.Dummy, EnemyKind.Boss)] EnemyKind kind)
        {
            var r = Rig.Empty(); var e = r.AddEnemy(kind, 1.2f, 0, 1e6f);
            for (var t = 0; t < 120; t++)
            {
                r.Press(t % gap == 0 ? Btn.Attack : Btn.None, 1);
                if (kind == EnemyKind.Boss) Assert.Less(r.Body().Pos.X, e.Pos.X + 0.3f, "walked through the boss");
            }
            Assert.GreaterOrEqual(r.Count(SimEventType.Hit), kind == EnemyKind.Boss ? 7 : 4);
        }

        [Test]
        public void MashingWhileWalkingStillMoves()
        {
            var r = Rig.Empty(); var z = r.Body().Pos.Z;
            for (var t = 0; t < 40; t++) r.Press(t % 8 == 0 ? Btn.Attack : Btn.None, 0, 1);
            Assert.Greater(r.Body().Pos.Z, z + 0.8f);
        }

        [Test]
        public void AFreshFlickGivesLauncherAndSweep()
        {
            var r = Rig.Empty(); r.Press(Btn.None, 0, 1); r.Press(Btn.Attack, 0, 1);
            Assert.AreEqual(MoveId.Launcher, r.Body().Move.Id);
            r = Rig.Empty(); r.Press(Btn.Attack, 0, -1);
            Assert.AreEqual(MoveId.Sweep, r.Body().Move.Id);
        }

        [Test]
        public void OneSwingHitsATargetOnce([Values(0.5f, 1f, 2f, 5f)] float speed)
        {
            var r = Rig.Empty(); r.Body().Stats = new HeroStats(1, 1, speed, 1);
            var e = r.AddEnemy(EnemyKind.Dummy, 1f);
            r.Press(Btn.Attack); r.Tick(50);
            Assert.AreEqual(200 - 5, e.Hp, 0.01f);
        }

        [Test]
        public void LauncherThenJumpAllowsAnAirCombo()
        {
            var r = Rig.Empty(); var e = r.AddEnemy(EnemyKind.Dummy, 0.9f);
            r.Press(Btn.Attack, 0, 1);
            for (var i = 0; i < 30 && e.State != FighterState.Launched; i++) r.Tick();
            Assert.AreEqual(FighterState.Launched, e.State);
            r.Press(Btn.Jump);
            for (var i = 0; i < 40; i++) r.Press(i % 8 == 0 ? Btn.Attack : Btn.None);
            Assert.GreaterOrEqual(r.Count(SimEventType.Hit), 3);
        }

        [Test]
        public void JugglesAlwaysEnd([Values(1, 2, 3, 4)] int players)
        {
            var r = Rig.Empty(players);
            var e = r.AddEnemy(EnemyKind.Dummy, 0.5f, 0, 1e9f);
            var rng = new SimRandom(7); int stuck = 0, worst = 0;
            for (var t = 0; t < 6000; t++)
            {
                for (var i = 0; i < players; i++)
                {
                    var b = r.Body(i);
                    var x = Math.Sign(e.Pos.X - b.Pos.X);
                    var flick = rng.Range(0, 4) == 0 ? 1f : 0f;
                    r.Cmd[i] = new PlayerCommand(flick > 0 ? 0 : x, flick, rng.Range(0, 7) == 0 ? Btn.Attack : rng.Range(0, 25) == 0 ? Btn.Jump : Btn.None);
                    b.Hp = b.MaxHp;
                }
                r.Tick();
                stuck = e.State == FighterState.Free ? 0 : stuck + 1;
                worst = Math.Max(worst, stuck);
            }
            Assert.Less(worst, 900, "an enemy must get back up within 15 s of non-stop hits");
        }

        [Test]
        public void MashingPlayersCannotFreezeTheBoss()
        {
            var r = Rig.Empty(4);
            var boss = r.AddEnemy(EnemyKind.Boss, 1.5f, 0, 1e6f); boss.Cooldown = 0;
            var swung = false;
            for (var t = 0; t < 600; t++)
            {
                for (var i = 0; i < 4; i++) { r.Cmd[i] = new PlayerCommand(1, 0, (t + i * 2) % 7 == 0 ? Btn.Attack : Btn.None); r.Body(i).Invuln = 5; }
                r.Tick();
                Assert.AreEqual(0, boss.Freeze);
                swung |= boss.State == FighterState.Attack && boss.MoveTime > boss.Move.Hits[0].From;
            }
            Assert.IsTrue(swung);
            Assert.Less(boss.Hp, 1e6f);
        }

        [Test]
        public void BlockStopsNormalHitsAndSoftensHeavyOnes()
        {
            foreach (var kind in new[] { EnemyKind.Grunt, EnemyKind.Boss })
            {
                var r = Rig.Empty(); var e = r.AddEnemy(kind, 1.2f);
                e.Facing = -1; e.StartMove(e.Def.Moves[0]);
                r.Press(Btn.Guard); for (var i = 0; i < 80; i++) r.Hold(Btn.Guard);
                var expected = kind == EnemyKind.Grunt ? 100f : 100f - e.Def.Moves[0].Hits[0].Damage * 0.25f;
                Assert.AreEqual(expected, r.Body().Hp, 0.01f, kind.ToString());
                Assert.AreEqual(1, r.Count(SimEventType.Blocked), kind.ToString());
            }
        }

        [Test]
        public void TradingBlowsHurtsBothSides()
        {
            foreach (var move in new[] { MoveId.Jab1, MoveId.Air1 })
            {
                var r = Rig.Empty(); var f = r.Body(); var e = r.AddEnemy(EnemyKind.Grunt, 1f);
                if (move == MoveId.Air1) { f.Pos.Y = 0.3f; f.Vel.Y = 1f; }
                f.StartMove(r.Sim.Content.HeroMove(move)); f.MoveTime = 4.5f;
                e.StartMove(e.Def.Moves[0]); e.MoveTime = 30.5f;
                r.Tick();
                Assert.Less(f.Hp, 100f); Assert.Less(e.Hp, 40f);
            }
        }

        [Test]
        public void HeroesCannotBeStunLocked()
        {
            var r = Rig.Empty();
            var gang = new[] { r.AddEnemy(EnemyKind.Grunt, 1f), r.AddEnemy(EnemyKind.Grunt, -1f), r.AddEnemy(EnemyKind.Grunt, 1f, 0.1f) };
            gang[1].Facing = 1;
            for (var i = 0; i < 3; i++) { gang[i].StartMove(gang[i].Def.Moves[0]); gang[i].MoveTime = i * 8; }
            var hits = 0;
            for (var t = 0; t < 200; t++) { r.Tick(); foreach (var ev in r.Sim.Events) if (ev.Type == SimEventType.Hit) hits++; }
            Assert.AreEqual(2, hits, "one flinch, then a protected knockdown");
        }

        [Test]
        public void MeterFillsFromHitsAndTheUltimateClearsTheScreen()
        {
            var r = Rig.Empty(); var dummy = r.AddEnemy(EnemyKind.Dummy, 1f, 0, 1e6f);
            for (var t = 0; t < 6000 && r.Slot().Meter < 100; t++) r.Press(t % 8 == 0 ? Btn.Attack : Btn.None, Math.Sign(dummy.Pos.X - r.Body().Pos.X));
            Assert.AreEqual(100, r.Slot().Meter, "meter fills by fighting");
            var boss = r.AddEnemy(EnemyKind.Boss, 3f);
            var far = r.AddEnemy(EnemyKind.Grunt, -4f, 1f);
            r.Press(Btn.Attack); r.Tick(3); // Must also work out of an attack.
            r.Press(Btn.Special);
            Assert.AreEqual(FighterState.Ultimate, r.Body().State);
            for (var t = 0; t < 69; t++) { Assert.IsFalse(r.Body().CanBeHit); r.Tick(); }
            Assert.IsFalse(dummy.Alive); Assert.IsFalse(far.Alive);
            Assert.AreEqual(boss.MaxHp - 120, boss.Hp, 0.01f);
            Assert.AreEqual(0, r.Slot().Meter);
        }

        [Test]
        public void SpecialWithoutAFullMeterOnlyTellsThePlayer()
        {
            var r = Rig.Empty(); var a = r.AddEnemy(EnemyKind.Dummy, 1f); var b = r.AddEnemy(EnemyKind.Dummy, -1f);
            r.Slot().Meter = 99;
            r.Press(Btn.Special);
            Assert.AreEqual(1, r.Count(SimEventType.UltimateNotReady));
            r.Slot().Meter = 100; // Filling up a moment later must not set off the refused press.
            for (var t = 0; t < 45; t++) { Assert.AreEqual(FighterState.Free, r.Body().State); r.Tick(); }
            Assert.AreEqual(a.MaxHp, a.Hp); Assert.AreEqual(b.MaxHp, b.Hp);
            Assert.AreEqual(1, r.Count(SimEventType.UltimateNotReady), "one press, one shake");
        }

        [Test]
        public void AnEarlySpecialDoesNotInterruptAnAttack()
        {
            var r = Rig.Empty();
            r.Press(Btn.Attack); r.Tick(3);
            r.Press(Btn.Special);
            Assert.AreEqual(FighterState.Attack, r.Body().State); Assert.AreEqual(MoveId.Jab1, r.Body().Move.Id);
        }

        [Test]
        public void AFullMeterWithNobodyToHitIsKept()
        {
            var r = Rig.Empty(); r.Slot().Meter = 100;
            r.Press(Btn.Special); r.Tick(30);
            Assert.AreEqual(FighterState.Free, r.Body().State); Assert.AreEqual(100, r.Slot().Meter);
            Assert.AreEqual(0, r.Count(SimEventType.UltimateNotReady), "the bar is ready, so it does not shake");
        }

        [Test]
        public void HeroesDifferOnlyByTheirFourNumbers()
        {
            var r = Rig.Empty(4);
            for (var i = 0; i < 4; i++) Assert.AreEqual(100, r.Body(i).MaxHp);
            float Reach(int hero) { var f = r.Body(hero); f.Facing = 1; var b = f.HitBox(r.Sim.Content.HeroMove(MoveId.Jab1).Hits[0]); return b.Center.X + b.Half.X - f.Pos.X; }
            Assert.Greater(Reach(3), Reach(0));
        }
    }
}
