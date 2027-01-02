using System;
using System.Collections.Generic;
using System.Reflection;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>Level 3, and what is new in it: meatballs that can be hit back, steam, a conveyor belt and four kinds of angry food.</summary>
    public class CafeteriaTests
    {
        private const int Cafe = 2, MilkFight = 1, DeckFight = 2, BaronFight = 3, BeltFight = 4, TrayFight = 5, KingFight = 6;

        // ---- Helpers ----

        private static void Set(StageDirector s, string what, object to) => typeof(StageDirector).GetProperty(what).SetValue(s, to);

        private static void Put(Rig r, Fighter f, float x, float z) { f.Ground = r.Sim.Stage.Terrain.Floor(x, z); f.Vel = default; f.Pos = f.PrevPos = new Vec3(x, f.Ground, z); }

        /// <summary>The real cafeteria with the view on one of its fights. Nobody comes except whoever a test adds.</summary>
        private static Rig At(int fight, float x, float z, int players = 1)
        {
            var r = new Rig(players, false, 1, c => c.Levels[0] = DefaultContent.Create().Levels[Cafe]);
            var s = r.Sim.Stage; Set(s, "ArenaIndex", fight); Set(s, "CameraX", s.Arena.LockX); Set(s, "PrevCameraX", s.CameraX); Set(s, "Phase", StagePhase.WaveBreak);
            typeof(StageDirector).GetField("_timer", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(s, int.MaxValue);
            for (var i = 0; i < players; i++) Put(r, r.Body(i), x + i, z);
            return r;
        }

        private static Rig Flat(params BlockDef[] blocks) => Rig.Empty(1, c => c.Levels[0].Stage = EnemyTests.Field(blocks));

        /// <summary>An enemy that wants to attack the first hero, and nobody else.</summary>
        private static Fighter Foe(Rig r, EnemyKind kind, float x, float z, int cooldown = 0)
        {
            var e = r.AddEnemy(kind, 0f); Put(r, e, x, z); e.Cooldown = cooldown; e.TargetId = 1; e.Retarget = int.MaxValue; e.Facing = r.Body().Pos.X >= x ? 1 : -1;
            return e;
        }

        private static Fighter Attacking(Rig r, EnemyKind kind, MoveId move, float x, float z)
        {
            var e = Foe(r, kind, x, z, 99999); e.Aim = r.Body().Pos; e.StartMove(e.Def.Move(move));
            return e;
        }

        /// <summary>Attacks as soon as something comes within reach, like somebody who is waiting for the ball.</summary>
        private static Btn Bat(Rig r, float reach = 2.3f)
        {
            var f = r.Body(); var h = r.Sim.Hazards.Find(q => !q.Returned);
            return h != null && f.State == FighterState.Free && Math.Abs(h.Pos.X - f.Pos.X) < reach && h.Pos.Y < f.Pos.Y + 2.6f ? Btn.Attack : Btn.None;
        }

        private static Rig Thrown(EnemyKind kind, MoveId move, float away, out Fighter e, Action<Rig> more = null)
        {
            var r = Flat(); var x = 0f; Put(r, r.Body(), x, r.Body().Pos.Z); r.Body().Facing = Math.Sign(away); e = Attacking(r, kind, move, x + away, r.Body().Pos.Z); more?.Invoke(r);
            return r;
        }

        // ---- Meatballs ----

        [Test]
        public void AMeatballHurtsWhoeverStaysOnItsMarkAndNobodyWhoStepsAside([Values(true, false)] bool stay)
        {
            var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _);
            for (var t = 0; t < 120; t++) r.Press(Btn.None, 0, stay || t < 40 ? 0 : 1);
            Assert.AreEqual(stay ? 92f : 100f, r.Body().Hp); Assert.AreEqual(1, r.Count(SimEventType.HazardLanded)); Assert.AreEqual(0, r.Sim.Hazards.Count);
        }

        [Test]
        public void HittingAMeatballSendsItBackIntoTheSlinger([Values(5f, -5f, 2.5f)] float away)
        {
            var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, away, out var e); float came = 0f, back = 0f;
            for (var t = 0; t < 200 && e.Hp >= e.MaxHp; t++)
            {
                r.Press(Bat(r));
                foreach (var h in r.Sim.Hazards)
                {
                    var step = Math.Abs(h.Pos.X - h.PrevPos.X) + Math.Abs(h.Pos.Y - h.PrevPos.Y);
                    if (h.Returned) { if (h.Freeze == 0) back = Math.Max(back, step); } else came = Math.Max(came, step);
                }
            }
            Assert.AreEqual(1, r.Count(SimEventType.HazardReturned)); Assert.AreEqual(0, r.Count(SimEventType.HazardBatted));
            Assert.AreEqual(e.MaxHp - 28f, e.Hp, 0.001f); Assert.AreEqual(100f, r.Body().Hp); Assert.AreEqual(FighterState.Launched, e.State, "off its feet");
            Assert.AreEqual(Math.Sign(away), Math.Sign(e.Vel.X), "and away from the hero"); if (Math.Abs(away) > 4f) Assert.Greater(back, came * 1.1f, "faster than it came");
            Assert.AreEqual(6f * r.Sim.Tuning.MeterGain, r.Slot().Meter, 0.001f); Assert.AreEqual(28f, r.Slot().Stats.Damage, 0.001f); Assert.AreEqual(1, r.Slot().Stats.Hits);
        }

        [Test]
        public void EveryAttackOfEveryHeroCanHitOneBack([Values(MoveId.Jab1, MoveId.Hook, MoveId.Finisher, MoveId.Launcher, MoveId.Sweep, MoveId.DashAttack, MoveId.Air1, MoveId.Air2, MoveId.Air3, MoveId.Dive)] MoveId id, [Values(0, 1, 2, 3)] int hero)
        {
            var good = 0;
            for (var at = 52; at < 104; at += 2)
            {
                var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _); var f = r.Body(); f.Stats = r.Sim.Heroes[hero]; var m = r.Sim.Content.HeroMove(id);
                for (var t = 0; t < 110 && r.Count(SimEventType.HazardReturned) == 0; t++)
                {
                    if (t == at) { if (m.Air) { f.Pos.Y = 1.2f; f.Vel.Y = 1f; } f.Set(FighterState.Free); f.StartMove(m); }
                    r.Tick();
                }
                if (r.Count(SimEventType.HazardReturned) > 0) good += 2;
            }
            Assert.GreaterOrEqual(good, 8, "ticks in which to press");
        }

        [Test]
        public void TheMomentOfTheHitStandsStillAndThenItFlies()
        {
            var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _); while (r.Count(SimEventType.HazardReturned) == 0) r.Press(Bat(r));
            var h = r.Sim.Hazards[0]; var at = h.Pos; var freeze = r.Sim.Tuning.BackFreeze; Assert.AreEqual(r.Body(), h.By); Assert.AreEqual(freeze, r.Body().Freeze);
            r.Tick(freeze); Assert.AreEqual(at.X, h.Pos.X); Assert.AreEqual(at.X, h.PrevPos.X); r.Tick(); Assert.Greater(h.Pos.X, at.X);
        }

        [Test]
        public void WithoutItsThrowerAMeatballGoesForTheNearestEnemy()
        {
            Fighter near = null, far = null;
            var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out var e, q => { near = Foe(q, EnemyKind.Grunt, q.Body().Pos.X - 3f, 1f, 99999); far = Foe(q, EnemyKind.Grunt, q.Body().Pos.X + 6f, 5f, 99999); });
            near.Def = far.Def = r.Sim.Content.Enemy(EnemyKind.Dummy); // They stand still.
            r.Tick(45); r.Sim.Hurt(e, null, 999f);
            for (var t = 0; t < 140 && near.Hp >= near.MaxHp && far.Hp >= far.MaxHp; t++) r.Press(Bat(r));
            Assert.Less(near.Hp, near.MaxHp); Assert.AreEqual(far.MaxHp, far.Hp);
        }

        [Test]
        public void WithNobodyLeftItSimplyFliesAwayAndHurtsNoHero()
        {
            var r = Rig.Empty(2, c => c.Levels[0].Stage = EnemyTests.Field()); var f = r.Body(); var e = Attacking(r, EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, f.Pos.X + 5f, f.Pos.Z); f.Facing = 1;
            Put(r, r.Body(1), f.Pos.X + 1.9f, f.Pos.Z); r.Tick(45); r.Sim.Fighters.Remove(e);
            for (var t = 0; t < 200; t++) r.Press(Bat(r));
            Assert.AreEqual(1, r.Count(SimEventType.HazardReturned)); Assert.AreEqual(0, r.Sim.Hazards.Count); Assert.AreEqual(100f, r.Body(1).Hp); Assert.AreEqual(100f, f.Hp);
        }

        [Test]
        public void AMeatballKnocksOverEvenABruteThatShrugsOffEverythingElse()
        {
            Fighter brute = null; var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _, q => brute = Foe(q, EnemyKind.Brute, q.Body().Pos.X + 3f, q.Body().Pos.Z, 99999));
            brute.Retarget = 0; brute.TargetId = 0; for (var t = 0; t < 200 && brute.Hp >= brute.MaxHp; t++) { brute.Vel = default; Put(r, brute, r.Body().Pos.X + 3f, r.Body().Pos.Z); r.Press(Bat(r, 1.6f)); }
            Assert.LessOrEqual(brute.Hp, brute.MaxHp - 28f + 0.001f); Assert.AreEqual(FighterState.Launched, brute.State);
        }

        [Test]
        public void ABlockStopsAMeatballAndAnUltimateSweepsItAway()
        {
            var r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _); r.Press(Btn.Guard); for (var t = 0; t < 120; t++) r.Hold(Btn.Guard);
            Assert.AreEqual(100f, r.Body().Hp); Assert.AreEqual(1, r.Count(SimEventType.Blocked));
            r = Thrown(EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, 5f, out _); r.Tick(42); r.Slot().Meter = 100f; r.Press(Btn.Special); r.Tick(45); Assert.AreEqual(0, r.Sim.Hazards.Count); Assert.AreEqual(100f, r.Body().Hp);
        }

        [Test]
        public void ChalkStillSimplyBursts()
        {
            var r = Thrown(EnemyKind.Tosser, MoveId.TosserThrow, 5f, out var e);
            for (var t = 0; t < 130; t++) r.Press(Bat(r, 1.4f));
            Assert.AreEqual(0, r.Count(SimEventType.HazardReturned)); Assert.AreEqual(e.MaxHp, e.Hp);
        }

        [Test]
        public void ItIsFasterAlongTheBelt()
        {
            float Speed(int fight, float x, float z)
            {
                var r = At(fight, x, z); r.Body().Facing = -1; var e = Attacking(r, EnemyKind.SpaghettiSlinger, MoveId.SlingerFling, x - 5f, z);
                while (r.Count(SimEventType.HazardReturned) == 0) { Put(r, r.Body(), x, z); r.Press(Bat(r)); if (r.Count(SimEventType.HazardLanded) > 0) Assert.Fail("missed"); }
                var h = r.Sim.Hazards[0]; r.Tick(5); return (float)Math.Sqrt(Math.Pow(h.Pos.X - h.PrevPos.X, 2) + Math.Pow(h.Pos.Y - h.PrevPos.Y, 2)) / h.Speed;
            }
            Assert.AreEqual(1.3f, Speed(BeltFight, 120f, 2f) / Speed(KingFight, 161f, 2f), 0.02f);
        }

        // ---- The king ----

        [Test]
        public void PunchingTheKingWhileHeThrowsDoesNotSendItStraightBack([Values(-2.2f, -1.4f, 1.6f, 2.2f)] float beside, [Values(5, 7, 10)] int every)
        {
            var r = At(KingFight, 155f, 3f, 2); var e = Attacking(r, EnemyKind.KingMegaMelt, MoveId.MegaToss, 161.5f, 3f); var f = r.Body(1); Put(r, r.Body(), 155f, 0.3f); Put(r, f, 161.5f - beside, 3f); f.Facing = Math.Sign(beside); r.Body().Invuln = f.Invuln = 9999;
            for (var t = 0; t < 72; t++) { r.Cmd[1] = new PlayerCommand(0, 0, t % every == 0 ? Btn.Attack : Btn.None); r.Tick(); }
            Assert.AreEqual(1, r.Count(SimEventType.HazardSpawned)); Assert.AreEqual(0, r.Count(SimEventType.HazardReturned)); Assert.IsFalse(e.Dizzy);
        }

        [Test]
        public void TheMegaMeatballComesDownTheMiddleAndLeavesTheKingDizzy([Values(0.6f, 3f, 5.4f)] float z)
        {
            var r = At(KingFight, 157f, z); var e = Attacking(r, EnemyKind.KingMegaMelt, MoveId.MegaToss, 163f, 3f); r.Tick(58);
            Assert.AreEqual(3f, r.Sim.Hazards[0].Target.Z, 0.001f); Put(r, r.Body(), 157f, 2.6f); r.Body().Facing = 1;
            for (var t = 0; t < 130 && !e.Dizzy; t++) r.Press(Bat(r));
            Assert.AreEqual(e.MaxHp - 65f, e.Hp, 0.001f); Assert.AreEqual(FighterState.Tired, e.State); Assert.AreEqual(180, e.TiredFor); Assert.AreEqual(1, r.Count(SimEventType.Bonked));
        }

        [Test]
        public void ASmallMeatballHurtsTheKingButDoesNotStopHim()
        {
            var r = At(KingFight, 157f, 3f); var e = Attacking(r, EnemyKind.KingMegaMelt, MoveId.MeatballToss, 163f, 3f); r.Body().Facing = 1; var thrown = new HashSet<int>();
            for (var t = 0; t < 200; t++) { r.Press(Bat(r)); foreach (var h in r.Sim.Hazards) thrown.Add(h.Id); }
            Assert.AreEqual(2, thrown.Count); Assert.AreEqual(2, r.Count(SimEventType.HazardReturned), "there is time to hit both"); Assert.AreEqual(e.MaxHp - 56f, e.Hp, 0.001f); Assert.AreEqual(0, r.Count(SimEventType.Bonked));
        }

        [Test]
        public void ASecondBallDoesNotKeepTheKingDizzyForEver()
        {
            var r = At(KingFight, 157f, 3f); var e = Foe(r, EnemyKind.KingMegaMelt, 163f, 3f, 9999); EnemyBrain.Stun(e, 180, r.Sim); r.Tick(100); EnemyBrain.Stun(e, 180, r.Sim); r.Tick(81);
            Assert.AreNotEqual(FighterState.Tired, e.State); Assert.AreEqual(1, r.Count(SimEventType.Bonked));
        }

        [Test]
        public void TheKingHasARhythmAndAnotherOnceHeIsAngry()
        {
            var r = At(KingFight, 156f, 2f); var e = Foe(r, EnemyKind.KingMegaMelt, 163f, 2f); var seen = new List<MoveId>();
            void Watch(int moves) { seen.Clear(); var was = e.Move; for (var t = 0; t < 3600 && seen.Count < moves; t++) { r.Body().Invuln = 9; r.Tick(); if (e.Move != null && e.Move != was) seen.Add(e.Move.Id); was = e.Move; } }
            Watch(4); CollectionAssert.AreEqual(new[] { MoveId.BossSlam, MoveId.BossCharge, MoveId.MeatballToss, MoveId.BossSlam }, seen);
            e.Hp = e.MaxHp * 0.49f; Watch(4); CollectionAssert.AreEqual(new[] { MoveId.BossInkSlam, MoveId.BossCharge, MoveId.MegaToss, MoveId.BossInkSlam }, seen); Assert.IsTrue(e.Enraged);
        }

        [Test]
        public void TheKingChargesIntoTheTraysAndIsDizzy([Values(true, false)] bool left)
        {
            var r = At(KingFight, left ? 155.3f : 164.7f, 3.6f); r.Body().Invuln = 9999; var e = Attacking(r, EnemyKind.KingMegaMelt, MoveId.BossCharge, left ? 160.5f : 159.5f, 3.6f);
            for (var t = 0; t < 110 && e.State == FighterState.Attack; t++) r.Tick();
            Assert.IsTrue(e.Dizzy); Assert.AreEqual(e.Def.BonkTicks, e.TiredFor);
        }

        [Test]
        public void WhenTheKingGetsAngryTheJelloWakesUpAndAHeartDropsOnTheTrays()
        {
            var r = At(KingFight, 160f, 1f); var s = r.Sim.Stage; var e = Foe(r, EnemyKind.KingMegaMelt, 164f, 2f); foreach (var p in s.Pads) Assert.AreEqual(!p.Late, s.PadIsUp(p));
            e.Hp = e.MaxHp * 0.4f; r.Tick(2); foreach (var p in s.Pads) Assert.IsTrue(s.PadIsUp(p));
            Assert.AreEqual(1, s.Pickups.Count); var heart = s.Pickups[0].Pos; Assert.AreEqual(3.3f, heart.Y, 0.001f);
            r.Sim.Fighters.Remove(e); r.HurtHero(0, 50); Put(r, r.Body(), 155.4f, heart.Z); r.Press(Btn.Jump, -1); for (var t = 0; t < 90; t++) r.Press(Btn.None, r.Body().Pos.X > heart.X ? -1 : 0);
            Assert.AreEqual(85f, r.Body().Hp, "a jump gets it");
        }

        [Test]
        public void TheSizzleRingIsClearedWithOneJump([Values(true, false)] bool jump, [Values(4.5f, 6.5f)] float away)
        {
            var r = Flat(); var f = r.Body(); Attacking(r, EnemyKind.KingMegaMelt, MoveId.BossInkSlam, f.Pos.X + away, f.Pos.Z); var jumped = false;
            for (var t = 0; t < 200; t++) { var h = r.Sim.Hazards.Count > 0 ? r.Sim.Hazards[0] : null; var now = jump && !jumped && h != null && Math.Abs(h.Pos.X - f.Pos.X) - h.Radius < 1.5f; jumped |= now; r.Press(now ? Btn.Jump : Btn.None); }
            Assert.AreEqual(jump ? 100f : 88f, f.Hp);
        }

        // ---- The baron and the tot ----

        [Test]
        public void TheSweepOfTheBaronCanBeJumpedAndHisSmashCannotBeShruggedOff([Values(0.9f, 2f, 2.6f)] float away)
        {
            foreach (var jump in new[] { false, true })
            {
                var r = Flat(); Attacking(r, EnemyKind.BaronBrainfreeze, MoveId.CaptainSweep, r.Body().Pos.X + away, r.Body().Pos.Z); for (var t = 0; t < 62; t++) r.Press(jump && t == 32 ? Btn.Jump : Btn.None);
                Assert.AreEqual(!jump, r.Body().Hp < 100f);
            }
            var b = Flat(); Attacking(b, EnemyKind.BaronBrainfreeze, MoveId.CaptainSlam, b.Body().Pos.X + away, b.Body().Pos.Z); b.Press(Btn.Guard); for (var t = 0; t < 72; t++) b.Hold(Btn.Guard);
            Assert.That(b.Body().Hp, Is.InRange(90f, 99f), "a block takes most of it");
        }

        [Test]
        public void ATaterTotTumblesSoonerAndFasterThanAPaperBall()
        {
            int Lands(EnemyKind kind) { var r = Flat(); r.Body().Invuln = 9999; var e = Foe(r, kind, r.Body().Pos.X + 4f, r.Body().Pos.Z); var t = 0; while (e.State != FighterState.Attack) r.Tick(); var flew = false; while (!flew || e.Airborne) { r.Tick(); t++; flew |= e.Airborne; } return t; }
            Assert.Less(Lands(EnemyKind.TaterTot), Lands(EnemyKind.Hopper) - 3);
            var s = Flat(); var tot = Foe(s, EnemyKind.TaterTot, s.Body().Pos.X + 4f, s.Body().Pos.Z); for (var t = 0; t < 400 && s.Body().Hp >= 100f; t++) s.Tick(); Assert.AreEqual(91f, s.Body().Hp);
            Assert.AreEqual(EnemyKind.Hopper, tot.Def.Like);
        }

        [Test]
        public void ASlingerStaysUpOnItsTrays()
        {
            var r = At(DeckFight, 55f, 1f); r.Body().Invuln = 99999; var e = Foe(r, EnemyKind.SpaghettiSlinger, 55f, 4.3f);
            for (var t = 0; t < 1500; t++) { r.Body().Invuln = 9; r.Press(Btn.None, t % 300 < 150 ? 1 : -1); Assert.AreEqual(3.4f, e.Pos.Y, 0.01f, "at " + e.Pos); }
            Assert.Greater(r.Count(SimEventType.HazardSpawned), 5);
        }

        // ---- The conveyor belt ----

        [Test]
        public void TheBeltCarriesEverybodyOnItToTheLeft([Values(true, false)] bool hero)
        {
            var r = At(BeltFight, 121f, 2f); var f = hero ? r.Body() : Foe(r, EnemyKind.Dummy, 121f, 2f); Put(r, f, 121f, 2f); r.Tick(60);
            Assert.AreEqual(121f - r.Sim.Tuning.BeltSpeed, f.Pos.X, 0.01f); Assert.AreEqual(2f, f.Pos.Z); Assert.AreEqual(f.MaxHp, f.Hp); Assert.AreEqual(hero ? FighterState.Free : f.State, f.State);
        }

        [Test]
        public void JumpingAndStandingOnTheRackAreOffTheBelt()
        {
            var r = At(BeltFight, 127f, 5f); Put(r, r.Body(), 125f, 5f); r.Tick(60); Assert.AreEqual(125f, r.Body().Pos.X); Assert.AreEqual(2f, r.Body().Pos.Y);
            Put(r, r.Body(), 121f, 2f); r.Press(Btn.Jump); var x = r.Body().Pos.X; r.Tick(20); Assert.IsTrue(r.Body().Airborne); Assert.AreEqual(x, r.Body().Pos.X, 0.001f);
            r = At(KingFight, 160f, 2f); r.Tick(60); Assert.AreEqual(160f, r.Body().Pos.X, 0.001f, "the counter stands still");
        }

        [Test]
        public void EveryHeroCanRunAgainstTheBelt([Values(0, 1, 2, 3)] int hero)
        {
            var r = At(BeltFight, 116f, 2f); r.Body().Stats = r.Sim.Heroes[hero]; var x = r.Body().Pos.X; for (var t = 0; t < 60; t++) r.Press(Btn.None, 1); Assert.Greater(r.Body().Pos.X - x, 3f);
            var back = At(BeltFight, 124f, 2f); back.Body().Stats = back.Sim.Heroes[hero]; x = back.Body().Pos.X; for (var t = 0; t < 30; t++) back.Press(Btn.None, -1); Assert.Less(back.Body().Pos.X - x, -3f);
        }

        [Test]
        public void RubbingAlongTheRackIsNoWayAroundTheBelt()
        {
            float Runs(float z, float up) { var r = At(BeltFight, 123f, z); Set(r.Sim.Stage, "CameraX", 127f); var x = r.Body().Pos.X; for (var t = 0; t < 60; t++) r.Press(Btn.None, 1, up); return r.Body().Pos.X - x; }
            Assert.AreEqual(Runs(2f, 0f), Runs(4.1f, 0.3f), 0.15f);
        }

        [Test]
        public void TheBeltDoesNotFeedAnIdleHeroToTheJello([Values(122.4f, 124f, 127f)] float x, [Values(1f, 3f, 4.2f)] float z)
        {
            var r = At(BeltFight, x, z); r.Tick(900); Assert.AreEqual(0, r.Count(SimEventType.Bounced));
        }

        [Test]
        public void TheBeltTakesNobodyOffTheScreenOrThroughTheTrays()
        {
            var r = At(BeltFight, 118.6f, 4.6f); r.Tick(200); Assert.Greater(r.Body().Pos.X, 117.4f + r.Body().Girth - 0.11f, "stopped by the trays"); Assert.AreEqual(0.8f, r.Body().Pos.Y, 0.001f);
            Put(r, r.Body(), 114f, 1f); r.Tick(400); Assert.GreaterOrEqual(r.Body().Pos.X, 112f + 1f); Assert.AreEqual(100f, r.Body().Hp);
        }

        [Test]
        public void ADashAgainstTheBeltEndsWhereItsWarningSays()
        {
            var r = At(BeltFight, 124f, 1.5f); r.Body().Invuln = 9999; var e = Attacking(r, EnemyKind.Dasher, MoveId.DasherDash, 117f, 1.5f);
            while (e.MoveTime < 39f) r.Tick(); var plan = new DangerPath(); plan.Plan(e, r.Sim); var ends = plan.Stretches[plan.Stretches.Count - 1].X1; while (e.State == FighterState.Attack && e.MoveTime < 78f) r.Tick();
            var box = e.Move != null ? e.Move.Hits[0] : e.Def.Moves[0].Hits[0]; Assert.AreEqual(ends, e.Pos.X + box.Offset.X + box.Half.X, 0.3f);
        }

        // ---- Steam ----

        private static void Puff(Rig r, FanDef v) { while (r.Sim.Stage.Blowing(v)) r.Tick(); while (!r.Sim.Stage.Blowing(v)) r.Tick(); }

        [Test]
        public void SteamLiftsAJumpMuchHigherAndNeverHurts()
        {
            float Top(bool steam)
            {
                var r = At(BaronFight, 90f, 1.7f); var v = r.Sim.Stage.Fans[1]; Put(r, r.Body(), steam ? v.X : v.X + 2.5f, v.Z); while (r.Sim.Stage.Blowing(v)) r.Tick(); while (r.Sim.Stage.UntilGust(v) > 8) r.Tick();
                Put(r, r.Body(), steam ? v.X : v.X + 2.5f, v.Z); r.Press(Btn.Jump); var top = 0f; for (var t = 0; t < 160; t++) { r.Tick(); top = Math.Max(top, r.Body().Pos.Y - 3.4f); }
                Assert.AreEqual(100f, r.Body().Hp); Assert.IsFalse(r.Body().Airborne, "and it lets go again"); return top;
            }
            Assert.That(Top(false), Is.InRange(1.6f, 1.9f)); Assert.That(Top(true), Is.InRange(3f, 5.2f));
        }

        [Test]
        public void FromInsideTheSteamOneLandsOnTheGlass([Values(1, 2)] int vent, [Values(0, 1, 2, 3)] int hero)
        {
            var r = At(BaronFight, 90f, 1.7f); var v = r.Sim.Stage.Fans[vent]; r.Body().Stats = r.Sim.Heroes[hero]; while (r.Sim.Stage.Blowing(v)) r.Tick(); while (r.Sim.Stage.UntilGust(v) > 8) r.Tick();
            Put(r, r.Body(), v.X, v.Z); r.Press(Btn.Jump, 0, 1); for (var t = 0; t < 160; t++) r.Press(Btn.None, 0, 1);
            Assert.IsFalse(r.Body().Airborne); Assert.AreEqual(4.7f, r.Body().Pos.Y, 0.01f);
        }

        [Test]
        public void SteamNudgesWalkersAsideButNotWhoBlocks()
        {
            var r = At(BaronFight, 90f, 1.7f); var v = r.Sim.Stage.Fans[1]; Puff(r, v); Put(r, r.Body(), v.X - 0.3f, v.Z); r.Tick(20); Assert.Less(r.Body().Pos.X, v.X - 0.8f); Assert.AreEqual(v.Z, r.Body().Pos.Z, 0.001f); Assert.AreEqual(3.4f, r.Body().Pos.Y, 0.001f);
            Puff(r, v); Put(r, r.Body(), v.X - 0.3f, v.Z); r.Press(Btn.Guard); var x = r.Body().Pos.X; for (var t = 0; t < 20; t++) r.Hold(Btn.Guard); Assert.AreEqual(x, r.Body().Pos.X, 0.001f);
            while (r.Sim.Stage.Blowing(v)) r.Tick(); Put(r, r.Body(), v.X - 0.3f, v.Z); r.Tick(20); Assert.AreEqual(v.X - 0.3f, r.Body().Pos.X, 0.001f, "between puffs nothing happens");
        }

        [Test]
        public void ADiveGoesThroughSteamAndTheBaronDoesNotNotice()
        {
            var r = At(BaronFight, 90f, 1.7f); var v = r.Sim.Stage.Fans[1]; Puff(r, v); var f = r.Body(); Put(r, f, v.X, v.Z); f.Pos.Y += 2.5f; f.StartMove(r.Sim.Content.HeroMove(MoveId.Dive)); f.Vel.Y = -12f; r.Tick(20); Assert.AreEqual(3.4f, f.Pos.Y, 0.01f);
            var b = Foe(r, EnemyKind.BaronBrainfreeze, v.X + 0.3f, v.Z, 9999); b.StartMove(b.Def.Moves[0]); Puff(r, v); Put(r, b, v.X + 0.3f, v.Z); b.StartMove(b.Def.Moves[0]); r.Tick(20); Assert.AreEqual(v.X + 0.3f, b.Pos.X, 0.001f);
        }

        [Test]
        public void TheTwoVentsInTheFightTakeTurns()
        {
            var r = At(BaronFight, 90f, 1f); var s = r.Sim.Stage; for (var t = 0; t < 300; t++) { r.Tick(); Assert.IsFalse(s.Blowing(s.Fans[1]) && s.Blowing(s.Fans[2])); Assert.IsTrue(s.Blowing(s.Fans[3])); Assert.AreEqual(0, s.UntilGust(s.Fans[3])); }
        }

        [Test]
        public void SteamBesideThePathIsRefused()
        {
            var c = DefaultContent.Create(); c.Levels[Cafe].Stage.Fans[0].Z = 9f; StringAssert.Contains("steam", c.Validate());
        }

        // ---- The place ----

        [Test]
        public void EveryJelloLeadsUpOntoItsLedge([Values(0, 1, 2)] int which)
        {
            var c = DefaultContent.Create().Levels[Cafe].Stage; var p = c.Pads[which]; var fight = new[] { MilkFight, BaronFight, BeltFight }[which]; var onto = new[] { 3.4f, 4.7f, 2.0f }[which];
            var r = At(fight, p.X, p.Z); Set(r.Sim.Stage, "CameraX", p.X); Put(r, r.Body(), p.X, p.Z); var up = false;
            // One way or another: to the right, and back towards the wall.
            for (var t = 0; t < 200 && !up; t++) { r.Press(Btn.None, 1, r.Body().Pos.Z < 4.7f ? 1 : 0); up = !r.Body().Airborne && Math.Abs(r.Body().Pos.Y - onto) < 0.01f; }
            Assert.IsTrue(up, "ended at " + r.Body().Pos); Assert.Greater(r.Count(SimEventType.Bounced), 0);
        }

        [Test]
        public void SpilledMilkIsSlippery()
        {
            float SlidesOn(float z) { var r = At(MilkFight, 35.5f, z); while (r.Body().Pos.X < 37.8f) r.Press(Btn.None, 1); var x = r.Body().Pos.X; r.Tick(15); return r.Body().Pos.X - x; }
            Assert.Greater(SlidesOn(2f), 0.6f); Assert.Less(SlidesOn(4.5f), 0.01f);
        }

        [Test]
        public void NobodyIsSafeBesideAStepOfTheCafeteria()
        {
            void Try(int fight, EnemyKind kind, float from, float x, float z)
            {
                var r = At(fight, x, z); var e = Foe(r, kind, from, z); for (var t = 0; t < 2400 && r.Body().Hp >= 100f; t++) r.Tick();
                Assert.Less(r.Body().Hp, 100f, $"{kind} from {from} never got to a hero at {x}, {z}. It is at {e.Pos} {e.State}");
            }
            foreach (var kind in new[] { EnemyKind.Grunt, EnemyKind.Brute, EnemyKind.Dasher, EnemyKind.TaterTot })
            {
                foreach (var z in new[] { 0.4f, 3f, 5.4f }) { foreach (var x in new[] { 139.4f, 139.6f, 140.3f }) Try(TrayFight, kind, 128f, x, z); Try(TrayFight, kind, 140.5f, 134f, z); Try(DeckFight, kind, 48.5f, 61f, z); }
                foreach (var x in new[] { 45.5f, 50f, 52f, 57f, 60f }) foreach (var z in new[] { 1f, 3.2f, 4.6f })
                    if (kind != EnemyKind.Dasher || x < 59.3f || z > 1.8f) Try(DeckFight, kind, x > 54f ? 48.5f : 61f, Math.Max(x, 48.6f), z); // Behind the mustard a dasher only hurts itself. That is what it is there for.
            }
        }

        [Test]
        public void OneJumpClearsARollingAppleOnTheBelt()
        {
            foreach (var (fight, z) in new[] { (BeltFight, 2.2f), (TrayFight, 1.2f), (TrayFight, 2.9f) })
            for (var off = -5f; off <= 4f; off += 1.5f)
            {
                var good = 0; var x = DefaultContent.Create().Levels[Cafe].Arenas[fight].LockX + off;
                var arrives = (int)((DefaultContent.Create().Levels[Cafe].Arenas[fight].LockX + 12f - x) / DefaultContent.Create().Hazard(HazardKind.Apple).Speed * 60f); // Jumping long before that is no use.
                for (var at = arrives - 50; at < arrives + 6; at += 2)
                {
                    var r = At(fight, x, z); HazardRules.Roll(HazardKind.Apple, z, r.Sim);
                    // Right below the steps it comes down from above, too high for a single jump. There a second one in the air does it.
                    for (var t = 0; t < 320 && r.Sim.Hazards.Count > 0 && r.Sim.Hazards[0].Pos.X > r.Body().Pos.X - 2f; t++) r.Press(t == at || x > 136f && t == at + 14 ? Btn.Jump : Btn.None, 0.29f);
                    if (r.Body().Hp >= 100f) good += 2;
                }
                Assert.GreaterOrEqual(good, 8, $"at {x}, {z}");
            }
        }

        // ---- How hard it is ----

        /// <summary>Whoever only mashes should not find it easier than the hallway, and nothing in it is a gift or a wall.</summary>
        [Test]
        public void TheCafeteriaIsAtLeastAsHardAsTheHallway()
        {
            float[] hall = null, cafe = null; System.Threading.Tasks.Parallel.Invoke(() => hall = HallwayTests.Hurt(1), () => cafe = HallwayTests.Hurt(Cafe));
            float Sum(float[] a, int from, int to) { var s = 0f; for (var i = from; i < to; i++) s += a[i]; return s; }
            Assert.GreaterOrEqual(Sum(cafe, 0, 7), Sum(hall, 0, 7), "all seven fights together");
            Assert.Greater(Sum(cafe, 3, 6), Sum(cafe, 0, 3) * 1.1f, "it rises"); Assert.Greater(cafe[KingFight], hall[6] * 0.85f, "although his own meatballs help against him"); Assert.Greater(cafe[KingFight], cafe[BaronFight] * 1.1f, "the king is the hardest");
            foreach (var h in cafe) Assert.That(h, Is.InRange(15f, 330f));
        }
    }
}
