using System;
using System.Collections.Generic;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>The hard requirement: no attack may ever trap the player.</summary>
    public class CancelTests
    {
        private static IEnumerable<MoveId> Attacks()
        {
            for (var id = MoveId.Jab1; id <= MoveId.Dive; id++) yield return id;
        }

        /// <summary>Puts the hero into a move at a given move tick, as if it had been played normally.</summary>
        private static Rig InMove(MoveId id, int hero, int tick, int freeze)
        {
            var r = Rig.Empty();
            var f = r.Body();
            f.Stats = r.Sim.Heroes[hero];
            var m = r.Sim.Content.HeroMove(id);
            if (m.Air) { f.Pos.Y = 50f; f.Vel.Y = 0.01f; }
            f.StartMove(m);
            for (var i = 0; i < tick; i++) r.Tick();
            Assert.AreEqual(FighterState.Attack, f.State, "setup");
            f.Freeze = freeze;
            return r;
        }

        private static int LiveTicks(MoveId id, int hero)
        {
            var c = DefaultContent.Create();
            return (int)Math.Ceiling(c.HeroMove(id).Duration / DefaultContent.Heroes()[hero].AttackSpeed - 0.001f);
        }

        [TestCaseSource(nameof(Attacks))]
        public void EveryTickOfEveryAttackCancelsIntoEveryDefence(MoveId id)
        {
            for (var hero = 0; hero < 4; hero++)
            for (var tick = 0; tick < LiveTicks(id, hero); tick++)
            foreach (var freeze in new[] { 0, 7 })
            {
                var at = $"{id} hero {hero} tick {tick} freeze {freeze}";

                var r = InMove(id, hero, tick, freeze);
                r.Press(Btn.Guard);
                Assert.AreEqual(FighterState.Block, r.Body().State, "Block from " + at);

                r = InMove(id, hero, tick, freeze);
                r.Press(Btn.Guard, 1);
                Assert.AreEqual(FighterState.Dodge, r.Body().State, "Dodge from " + at);
                Assert.Greater(r.Body().Invuln, 0, "Dodge protects from " + at);

                r = InMove(id, hero, tick, freeze);
                r.Press(Btn.Jump);
                Assert.AreEqual(FighterState.Free, r.Body().State, "Jump from " + at);
                Assert.Greater(r.Body().Vel.Y, 5f, "Jump rises from " + at);
            }
        }

        [TestCaseSource(nameof(Attacks))]
        public void EveryAttackReachesADashAttackThroughADodge(MoveId id)
        {
            for (var tick = 0; tick < LiveTicks(id, 0); tick++)
            {
                var r = InMove(id, 0, tick, 0);
                r.Press(Btn.Guard, 1);
                r.Tick(r.Sim.Tuning.DashAttackFrom - 1);
                r.Press(Btn.Attack);
                Assert.AreEqual(MoveId.DashAttack, r.Body().Move?.Id, $"{id} tick {tick}");
                Assert.Greater(r.Body().Invuln, 0, "keeps the dodge protection");
            }
        }

        [Test]
        public void MashingNeverTurnsAPanicBlockOrDodgeIntoAnAttack()
        {
            foreach (var gap in new[] { 6, 7, 10 })
            for (var guardAt = 5; guardAt < 90; guardAt++)
            foreach (var x in new[] { 0f, 1f })
            {
                var r = Rig.Empty();
                for (var t = 0; t < guardAt; t++) { if (t % gap == 0) r.Press(Btn.Attack); else r.Tick(); }
                // Guard, with the mash carrying on for a few leftover ticks.
                for (var t = guardAt; t < guardAt + 7; t++)
                {
                    var mash = t % gap == 0 ? Btn.Attack : Btn.None;
                    r.Cmd[0] = new PlayerCommand(x, 0, mash | (t == guardAt ? Btn.Guard : Btn.None), Btn.Guard);
                    r.Tick();
                    Assert.AreEqual(x == 0 ? FighterState.Block : FighterState.Dodge, r.Body().State, $"gap {gap} guard {guardAt} tick {t}");
                }
            }
        }

        [Test]
        public void ABlockAskedForDuringADodgeSurvivesLeftoverMashing()
        {
            for (var guard = 2; guard < 14; guard++)
            for (var mash = Math.Max(guard + 1, 8); mash < 15; mash++)
            {
                var r = Rig.Empty(); r.Press(Btn.Guard, 1);
                for (var t = 1; t < 18; t++)
                    if (t < guard) r.Tick();
                    else { r.Cmd[0] = new PlayerCommand(0, 0, (t == guard ? Btn.Guard : 0) | (t == mash ? Btn.Attack : 0), Btn.Guard); r.Tick(); }
                Assert.AreEqual(FighterState.Block, r.Body().State, $"guard {guard} mash {mash}");
            }
        }

        [Test]
        public void HoldingBlockWhileMashingStaysSafe()
        {
            var r = Rig.Empty();
            r.Press(Btn.Guard);
            for (var t = 0; t < 120; t++)
            {
                r.Cmd[0] = new PlayerCommand(0, 0, t % 7 == 0 ? Btn.Attack : Btn.None, Btn.Guard);
                r.Tick();
                Assert.AreEqual(FighterState.Block, r.Body().State);
            }
        }

        [Test]
        public void GuardPressedAtAnyMomentOfBeingHitAlwaysComesOut()
        {
            for (var pressAt = 0; pressAt < 18; pressAt++)
            {
                var r = Rig.Empty();
                var f = r.Body();
                f.Set(FighterState.Hitstun); f.StunTicks = r.Sim.Tuning.MaxHeroHitstun; f.Freeze = 4; f.SinceHitstun = 0;
                var blocked = false;
                for (var t = 0; t < 40 && !blocked; t++)
                {
                    if (t == pressAt) r.Press(Btn.Guard); else if (t > pressAt) r.Hold(Btn.Guard); else r.Tick();
                    blocked = f.State == FighterState.Block;
                }
                Assert.IsTrue(blocked, "pressed at " + pressAt);
            }
        }

        [Test]
        public void DodgeHeldEndsInBlockEvenWithTheStickPushed()
        {
            var r = Rig.Empty();
            r.Press(Btn.Guard, 1);
            for (var i = 0; i < 40; i++) r.Hold(Btn.Guard, 1);
            Assert.AreEqual(FighterState.Block, r.Body().State);
        }

        [Test]
        public void PushingTheStickWhileBlockingRolls()
        {
            var r = Rig.Empty();
            r.Press(Btn.Guard);
            r.Hold(Btn.Guard); r.Hold(Btn.Guard, -1);
            Assert.AreEqual(FighterState.Dodge, r.Body().State);
            Assert.AreEqual(-1, r.Body().Facing);
        }

        [Test]
        public void DodgeSpamIsNotPermanentInvincibility()
        {
            var r = Rig.Empty();
            int safe = 0, total = 600;
            for (var t = 0; t < total; t++)
            {
                var b = t % 14 == 0 ? Btn.Guard : t % 14 == 8 ? Btn.Attack : Btn.None;
                r.Press(b, 1);
                if (r.Body().Invuln > 0) safe++;
            }
            Assert.Less(safe / (float)total, 0.55f);
        }
    }
}
