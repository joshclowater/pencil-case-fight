using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    public class PartyTests
    {
        private static void Apart(Rig r) { for (var i = 0; i < 4; i++) r.Body(i).Pos = new Vec3(-6 + i * 4, 0, 2); }

        [Test]
        public void StandingCloseRevivesAndPausesTheCountdown()
        {
            var r = Rig.Empty(2); Apart(r);
            r.HurtHero(1, 1000);
            r.Tick(60);
            var left = r.Slot(1).DownedTicks;
            Assert.AreEqual(540, left);
            r.Body(0).Pos = r.Body(1).Pos;
            r.Tick(119);
            Assert.AreEqual(Vital.Downed, r.Slot(1).Vital);
            Assert.AreEqual(left, r.Slot(1).DownedTicks);
            r.Tick();
            Assert.AreEqual(Vital.Standing, r.Slot(1).Vital);
            Assert.AreEqual(50, r.Body(1).Hp);
            Assert.AreEqual(1, r.Slot(0).Stats.Revives);
        }

        [Test]
        public void AnEmptyRingDropsThePlayerBackInByThemselves()
        {
            var r = Rig.Empty(2); Apart(r);
            r.HurtHero(1, 1000); r.Tick(600);
            Assert.AreEqual(Vital.Out, r.Slot(1).Vital);
            Assert.IsFalse(r.Sim.Fighters.Contains(r.Body(1)));
            r.Tick(480);
            Assert.AreEqual(Vital.Standing, r.Slot(1).Vital);
            Assert.IsTrue(r.Sim.Fighters.Contains(r.Body(1)));
        }

        [Test]
        public void EveryoneDownContinuesWithFullHealthAndMashingDoesNotSkipIt([Values(1, 2, 3, 4)] int players)
        {
            var r = Rig.Empty(players);
            var enemy = r.AddEnemy(EnemyKind.Dummy, 6f); enemy.Hp = 77;
            for (var i = 0; i < players; i++) r.HurtHero(i, 1000);
            r.Tick();
            Assert.AreEqual(GamePhase.Continue, r.Sim.Phase);
            for (var t = 0; t < 55; t++) r.Press(t % 7 == 0 ? Btn.Attack : Btn.None);
            Assert.AreEqual(GamePhase.Continue, r.Sim.Phase);
            r.Tick(10); r.Press(Btn.Attack);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
            Assert.AreEqual(77, enemy.Hp, "enemies keep their damage");
            for (var i = 0; i < players; i++) { Assert.AreEqual(100, r.Body(i).Hp); Assert.AreEqual(Vital.Standing, r.Slot(i).Vital); }
        }

        [Test]
        public void OnePickupHealsEveryoneStanding()
        {
            var r = Rig.Empty(4); Apart(r);
            for (var i = 0; i < 3; i++) r.HurtHero(i, 50);
            r.HurtHero(3, 1000);
            r.Sim.Stage.Pickups.Add(new Pickup { Id = 99, Pos = r.Body(0).Pos });
            r.Tick();
            for (var i = 0; i < 3; i++) Assert.AreEqual(85, r.Body(i).Hp);
            Assert.AreEqual(Vital.Downed, r.Slot(3).Vital);
            Assert.AreEqual(70, r.Slot(0).Stats.TeamHeals, "only what teammates received");
            Assert.AreEqual(0, r.Sim.Stage.Pickups.Count);
        }

        [Test]
        public void APickupWaitsWhenNobodyIsHurt()
        {
            var r = Rig.Empty();
            r.Sim.Stage.Pickups.Add(new Pickup { Id = 99, Pos = r.Body(0).Pos }); r.Tick(30);
            Assert.AreEqual(1, r.Sim.Stage.Pickups.Count);
        }

        [Test]
        public void LeavingWhileDownedBringsUpContinueForTheRest()
        {
            var r = Rig.Empty(3); Apart(r);
            r.HurtHero(0, 1000); r.HurtHero(1, 1000); r.Tick();
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
            r.Sim.Leave(0); r.Tick();
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
            r.Sim.Leave(2); r.Tick();
            Assert.AreEqual(GamePhase.Continue, r.Sim.Phase);
        }

        [Test]
        public void ALostControllerWithTheOtherPlayerOutStillComesBack()
        {
            var r = Rig.Empty(2); Apart(r);
            r.HurtHero(0, 1000); r.Tick(620);
            Assert.AreEqual(Vital.Out, r.Slot(0).Vital);
            r.Sim.SetAway(1, true); r.Tick(70);
            Assert.AreEqual(GamePhase.Continue, r.Sim.Phase, "an absent hero does not count as standing");
            r.Press(Btn.Jump);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
            Assert.AreEqual(Vital.Standing, r.Slot(0).Vital);
        }

        [Test]
        public void AnAbsentHeroCannotReviveAndIsNotHurt()
        {
            var r = Rig.Empty(3); Apart(r);
            r.HurtHero(0, 1000); r.Sim.SetAway(1, true); r.Body(1).Pos = r.Body(0).Pos;
            var g = r.AddEnemy(EnemyKind.Grunt, 0); g.Pos = new Vec3(r.Body(1).Pos.X + 1f, 0, r.Body(1).Pos.Z); g.Facing = -1;
            r.Body(1).Invuln = 0; g.StartMove(g.Def.Moves[0]);
            r.Tick(200);
            Assert.AreEqual(Vital.Downed, r.Slot(0).Vital);
            Assert.AreEqual(100, r.Body(1).Hp);
        }

        [Test]
        public void LeavingAndRejoiningIsNotAFreeHeal()
        {
            var r = new Rig(2); // The real stage: walk into the first arena.
            for (var i = 0; i < 900 && !r.Sim.Stage.Locked; i++) { r.Cmd[1] = new PlayerCommand(1, 0); r.Press(Btn.None, 1); }
            Assert.IsTrue(r.Sim.Stage.Locked);
            r.Slot(1).Stats.KOs = 4;
            r.Sim.Leave(1); r.Tick(30); r.Sim.Join(1); r.Tick();
            Assert.AreEqual(Vital.Out, r.Slot(1).Vital);
            Assert.AreEqual(4, r.Slot(1).Stats.KOs, "a quick return keeps the score");
        }

        [Test]
        public void ANewPlayerInAnOldSeatStartsFromZero()
        {
            var r = Rig.Empty(2); r.Slot(1).Stats.KOs = 9; r.Slot(1).LeftDuringWave = -5;
            r.Sim.Leave(1); r.Slot(1).LeftDuringWave = -5; r.Sim.Join(1);
            Assert.AreEqual(0, r.Slot(1).Stats.KOs);
        }

        [Test]
        public void ASoloBatterySwapPausesInsteadOfEndingTheRun()
        {
            var r = Rig.Empty();
            r.Sim.SetAway(0, true); r.Tick(5000);
            Assert.AreEqual(PauseReason.AllControllersLost, r.Sim.Paused);
            Assert.IsTrue(r.Slot().Occupied);
            r.Sim.SetAway(0, false); r.Tick();
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
        }

        [Test]
        public void EveryoneLeavingFreezesThenReturnsToTheTitle()
        {
            var r = new Rig(2); r.Sim.Leave(0); r.Sim.Leave(1); r.Tick(10);
            Assert.AreEqual(PauseReason.NobodyHere, r.Sim.Paused);
            r.Sim.Join(2); r.Tick(3);
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
            r.Sim.Leave(2); r.Tick(3601);
            Assert.AreEqual(GamePhase.Title, r.Sim.Phase);
        }

        [Test]
        public void StartTapsPauseAndHoldingLeaves()
        {
            var r = Rig.Empty(2);
            r.Press(Btn.Start); r.Tick();
            Assert.AreEqual(PauseReason.Player, r.Sim.Paused);
            r.Press(Btn.Start, 0, 0, 1); r.Tick();
            Assert.AreEqual(PauseReason.None, r.Sim.Paused, "anyone can unpause");
            for (var i = 0; i < 121; i++) r.Hold(Btn.Start);
            Assert.IsFalse(r.Slot(0).Occupied);
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
        }

        [Test]
        public void TheLastPlayerHoldingStartGoesBackToTheTitle()
        {
            var r = new Rig(1);
            for (var i = 0; i < 125; i++) r.Hold(Btn.Start);
            Assert.AreEqual(GamePhase.Title, r.Sim.Phase);
            r.Sim.Join(0); r.Tick();
            Assert.AreEqual(GamePhase.Select, r.Sim.Phase);
        }

        [Test]
        public void TheJoinPressDoesNotAlsoJump()
        {
            var r = Rig.Empty(1); r.Sim.Join(1);
            for (var i = 0; i < 80; i++) r.Hold(Btn.Jump, 0, 0, 1);
            Assert.AreEqual(0, r.Body(1).Pos.Y);
            r.Tick(); r.Press(Btn.Jump, 0, 0, 1);
            Assert.Greater(r.Body(1).Vel.Y, 0);
        }

        [Test]
        public void HeroesCanBeSwappedWhileMashing()
        {
            var r = Rig.Empty(); r.Press(Btn.Attack); r.Tick(3);
            r.Press(Btn.CycleHero | Btn.Attack);
            Assert.AreEqual(1, r.Slot().HeroIndex);
            Assert.AreEqual(FighterState.Attack, r.Body().State);
        }

        [Test]
        public void ChangingSharedHealthAppliesStraightAway()
        {
            var r = Rig.Empty(); r.HurtHero(0, 50); r.Sim.Tuning.MaxHp = 200; r.Tick();
            Assert.AreEqual(200, r.Body().MaxHp); Assert.AreEqual(100, r.Body().Hp);
        }

        [Test]
        public void AutoPickGivesEveryoneADifferentHero()
        {
            var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes());
            for (var i = 0; i < 4; i++) { sim.Join(i); Assert.AreEqual(i, sim.Slots[i].HeroIndex); }
            sim.Leave(1); sim.Join(1);
            Assert.AreEqual(1, sim.Slots[1].HeroIndex);
        }

        [Test]
        public void MvpNamesEveryoneAndSharesTies()
        {
            var r = Rig.Empty(3);
            r.Slot(0).Stats = new PlayerStats { KOs = 5, Damage = 100 };
            r.Slot(1).Stats = new PlayerStats { KOs = 5, Damage = 100 };
            r.Slot(2).Stats = new PlayerStats { Revives = 1 };
            var rows = Mvp.Build(r.Sim.Slots, r.Sim.Tuning);
            Assert.IsTrue(rows[0].IsMvp); Assert.IsTrue(rows[1].IsMvp); Assert.IsFalse(rows[2].IsMvp);
            Assert.AreEqual("Best Buddy", rows[2].Title);
        }

        [Test]
        public void NobodyIsPraisedForTheSameThing()
        {
            var r = Rig.Empty(4);
            // The first is best at everything, and the last has only just joined.
            r.Slot(0).Stats = new PlayerStats { KOs = 40, Damage = 900, Hits = 200, BestStreak = 30 };
            r.Slot(1).Stats = new PlayerStats { KOs = 20, Damage = 500, Hits = 150, BestStreak = 12 };
            r.Slot(2).Stats = new PlayerStats { KOs = 10, Damage = 300, Hits = 90, BestStreak = 20 };
            var rows = Mvp.Build(r.Sim.Slots, r.Sim.Tuning);
            CollectionAssert.AllItemsAreUnique(rows.ConvertAll(x => x.Title));
            Assert.AreEqual(Feat.None, rows[3].Feat);
            for (var i = 0; i < 3; i++) Assert.Greater(Mvp.Amount(rows[i].Stats, rows[i].Feat), 0f);
            Assert.AreEqual(System.Enum.GetValues(typeof(Feat)).Length, Mvp.Titles.Length);
        }

        [Test]
        public void StreaksEndWhenHurtOrTooSlow()
        {
            var r = Rig.Empty(2);
            for (var i = 0; i < 3; i++) r.Sim.CountHit(r.Body());
            r.HurtHero(0, 1);
            for (var i = 0; i < 2; i++) r.Sim.CountHit(r.Body());
            Assert.AreEqual(2, r.Slot().Streak);
            r.Tick(r.Sim.Tuning.StreakTicks - 1); Assert.AreEqual(2, r.Slot().Streak);
            r.Tick(); Assert.AreEqual(0, r.Slot().Streak);
            r.Sim.CountHit(r.Body(1));
            Assert.AreEqual(5, r.Slot().Stats.Hits); Assert.AreEqual(3, r.Slot().Stats.BestStreak);
            Assert.AreEqual(6, r.Sim.Team.Hits); Assert.AreEqual(3, r.Sim.Team.BestStreak);
        }

        [Test]
        public void TheTeamKeepsWhatALeaverDidAndThePauseIsFree()
        {
            var r = Rig.Empty(2);
            var foe = r.AddEnemy(EnemyKind.Grunt, 3f);
            r.Sim.Hurt(foe, r.Body(1), 9999f);
            r.Sim.Leave(1);
            Assert.AreEqual(1, r.Sim.Team.KOs);
            r.Hold(Btn.Start); r.Tick();
            Assert.AreEqual(PauseReason.Player, r.Sim.Paused);
            var before = r.Sim.Team.Ticks; r.Tick(30);
            Assert.AreEqual(before, r.Sim.Team.Ticks);
        }

        [Test]
        public void PauseMenuNavigatesResumeControlsAndExit()
        {
            var r = Rig.Empty(2);
            r.Press(Btn.Start); r.Tick();
            Assert.AreEqual(PauseReason.Player, r.Sim.Paused);
            Assert.AreEqual(PauseItem.Resume, r.Sim.PauseSelection);
            Assert.IsFalse(r.Sim.PauseControls);

            // Clamped at the top: pushing up from Resume never wraps onto Exit.
            r.Tick(); r.Hold(Btn.None, 0, 1); r.Tick();
            Assert.AreEqual(PauseItem.Resume, r.Sim.PauseSelection);

            // Down moves to Controls, then Exit, clamped at the bottom.
            r.Hold(Btn.None, 0, -1); r.Tick();
            Assert.AreEqual(PauseItem.Controls, r.Sim.PauseSelection);
            r.Hold(Btn.None, 0, -1); r.Tick();
            Assert.AreEqual(PauseItem.Exit, r.Sim.PauseSelection);
            r.Hold(Btn.None, 0, -1); r.Tick();
            Assert.AreEqual(PauseItem.Exit, r.Sim.PauseSelection);

            // Up back to Controls, A opens Controls, B closes it back to the pause menu on Controls.
            r.Hold(Btn.None, 0, 1); r.Tick();
            Assert.AreEqual(PauseItem.Controls, r.Sim.PauseSelection);
            r.Press(Btn.Jump);
            Assert.IsTrue(r.Sim.PauseControls);
            Assert.AreEqual(PauseReason.Player, r.Sim.Paused);
            r.Press(Btn.Guard, 0, 0, 1);
            Assert.IsFalse(r.Sim.PauseControls);
            Assert.AreEqual(PauseItem.Controls, r.Sim.PauseSelection);
            Assert.AreEqual(1, r.Sim.PauseBy);

            // Up to Resume, holding A resumes without jumping.
            r.Tick(); r.Hold(Btn.None, 0, 1); r.Tick();
            Assert.AreEqual(PauseItem.Resume, r.Sim.PauseSelection);
            r.Press(Btn.Jump);
            for (var i = 0; i < 10; i++) r.Hold(Btn.Jump);
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
            Assert.IsFalse(r.Body(0).Airborne, "confirming Resume must not jump");

            // Pressing B on the pause menu also resumes without blocking.
            r.Press(Btn.Start); r.Tick();
            Assert.AreEqual(PauseReason.Player, r.Sim.Paused);
            r.Press(Btn.Guard);
            for (var i = 0; i < 10; i++) r.Hold(Btn.Guard);
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
            Assert.AreNotEqual(FighterState.Block, r.Body(0).State, "closing pause with B must not block");

            // Selecting Exit returns to Title with all seats cleared so players can start again.
            r.Press(Btn.Start); r.Tick();
            r.Tick(); r.Hold(Btn.None, 0, -1); r.Tick();
            r.Hold(Btn.None, 0, -1); r.Tick();
            Assert.AreEqual(PauseItem.Exit, r.Sim.PauseSelection);
            r.Press(Btn.Jump);
            Assert.AreEqual(GamePhase.Title, r.Sim.Phase);
            Assert.AreEqual(PauseReason.None, r.Sim.Paused);
            Assert.AreEqual(0, r.Sim.OccupiedCount);
            r.Sim.Join(0); r.Tick();
            Assert.AreEqual(GamePhase.Select, r.Sim.Phase);
        }
    }
}
