using NUnit.Framework;
using PencilCase.Sim;

namespace PencilCase.Sim.Tests
{
    /// <summary>The opening scene: the rules only keep its time, let people in and out, and put everyone in place at the end.</summary>
    public class IntroTests
    {
        private readonly PlayerCommand[] _commands = new PlayerCommand[GameSim.MaxPlayers];

        private static GameSim Make() => new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), 1, false, true);

        private void Run(GameSim sim, int ticks, Btn held = 0, int slot = 0, Btn pressed = 0)
        {
            for (var i = 0; i < ticks; i++)
            {
                for (var n = 0; n < _commands.Length; n++) _commands[n] = default;
                _commands[slot] = new PlayerCommand(0, 0, i == 0 ? pressed | held : 0, held);
                sim.Tick(_commands);
            }
        }

        [Test]
        public void StartingFromTheTitleTellsTheStoryFirst()
        {
            var sim = Make();
            sim.Join(0); sim.Begin();
            Assert.AreEqual(GamePhase.Intro, sim.Phase);
            Assert.IsEmpty(sim.Fighters);
            Run(sim, sim.Tuning.IntroTicks - 1);
            Assert.AreEqual(GamePhase.Intro, sim.Phase);
            Run(sim, 1);
            Assert.AreEqual(GamePhase.Playing, sim.Phase);
            Assert.IsTrue(sim.SawIntro);
        }

        [Test]
        public void ItEndsWithEveryoneStandingOnTheirSpots()
        {
            var sim = Make();
            for (var i = 0; i < 4; i++) sim.Join(i); sim.Begin();
            Run(sim, sim.Tuning.IntroTicks);
            for (var i = 0; i < 4; i++)
            {
                var f = sim.Slots[i].Body;
                Assert.AreEqual(PartyRules.StartSpots[i], f.Pos.X, 0.001f, "player " + (i + 1));
                Assert.IsFalse(f.Airborne); Assert.AreEqual(f.Ground, f.Pos.Y); Assert.AreEqual(1, f.Facing);
                Assert.AreEqual(f.MaxHp, f.Hp);
            }
        }

        [Test]
        public void HoldingJumpSkipsItButTheJoinPressDoesNot()
        {
            var sim = Make();
            sim.Join(0); sim.Begin();
            Run(sim, 200, Btn.Jump); // Still the press that joined.
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.IsFalse(sim.SkipWanted);
            Run(sim, 1);
            Run(sim, sim.Tuning.IntroSkipTicks - 1, Btn.Jump);
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.IsTrue(sim.SkipWanted); Assert.Greater(sim.SkipHeld, 0.9f);
            Run(sim, 1); // Letting go starts it over.
            Assert.AreEqual(0f, sim.SkipHeld);
            Run(sim, sim.Tuning.IntroSkipTicks, Btn.Jump);
            Assert.AreEqual(GamePhase.Playing, sim.Phase); Assert.IsFalse(sim.SawIntro);
            Run(sim, 30, Btn.Jump);
            Assert.IsFalse(sim.Slots[0].Body.Airborne, "the button that skipped must not jump");
        }

        [Test]
        public void TitleThenHeroesThenTheStoryThenLevelOne()
        {
            var sim = Make(); sim.Join(0); Run(sim, 5);
            Assert.AreEqual(GamePhase.Select, sim.Phase, "first they choose"); Assert.IsTrue(sim.StoryNext);
            Run(sim, 1, Btn.Jump); Run(sim, 40); Assert.IsTrue(sim.CanBegin);
            Run(sim, 60, Btn.Jump); // The press that begins, held much too long.
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.AreEqual(0f, sim.SkipHeld, "it is not a wish to skip"); Assert.IsFalse(sim.SkipWanted); Assert.IsFalse(sim.StoryNext);
            Run(sim, 1); Run(sim, sim.Tuning.IntroTicks);
            Assert.AreEqual(GamePhase.Playing, sim.Phase); Assert.AreEqual(1, sim.StandingCount);
        }

        [Test]
        public void EverybodyKeepsTheHeroTheyChose()
        {
            var sim = Make(); sim.Join(0, 3); sim.Join(1, 2); sim.Begin(); Run(sim, 20); sim.Join(2);
            Assert.AreEqual(3, sim.Slots[0].HeroIndex); Assert.AreEqual(2, sim.Slots[1].HeroIndex); Assert.AreEqual(0, sim.Slots[2].HeroIndex, "a late friend gets one that is free");
            Run(sim, sim.Tuning.IntroTicks); Assert.AreEqual(GamePhase.Playing, sim.Phase); Assert.AreEqual(3, sim.Slots[0].HeroIndex); Assert.AreEqual(3, sim.StandingCount);
        }

        [Test]
        public void TheStoryStartsTheTeamsScoreAtZero()
        {
            var sim = Make(); sim.Join(0); sim.Begin(); Run(sim, sim.Tuning.IntroTicks + 50);
            Assert.AreEqual(GamePhase.Playing, sim.Phase); Assert.Greater(sim.Team.Ticks, 0);
            sim.Team.KOs = 7; sim.Team.Hits = 30; sim.Slots[0].Streak = 9;
            Run(sim, sim.Tuning.StartHoldLeaveTicks + 1, Btn.Start); Assert.AreEqual(GamePhase.Title, sim.Phase); sim.Join(0); sim.Begin();
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.AreEqual(0, sim.Team.KOs); Assert.AreEqual(0, sim.Team.Hits); Assert.AreEqual(0, sim.Slots[0].Streak);
            Run(sim, sim.Tuning.IntroTicks);
            Assert.AreEqual(GamePhase.Playing, sim.Phase); Assert.LessOrEqual(sim.Team.Ticks, 1, "watching is not playing time");
        }

        [Test]
        public void AnyButtonShowsHowToSkipForAWhile()
        {
            var sim = Make();
            sim.Join(0); sim.Join(1); sim.Begin(); Run(sim, 10);
            Assert.IsFalse(sim.SkipWanted);
            Run(sim, 1, Btn.Attack, 1);
            Assert.IsTrue(sim.SkipWanted); Assert.AreEqual(1, sim.SkipBy, "it shows the button of whoever pressed"); Assert.AreEqual(0f, sim.SkipHeld);
            Run(sim, 100); Assert.IsTrue(sim.SkipWanted);
            Run(sim, 100); Assert.IsFalse(sim.SkipWanted, "and then it goes away again");
        }

        [Test]
        public void PausingStopsTheScene()
        {
            var sim = Make();
            sim.Join(0); sim.Begin(); Run(sim, 10);
            Run(sim, 5, Btn.Start); Run(sim, 1);
            Assert.AreEqual(PauseReason.Player, sim.Paused);
            var at = sim.IntroTicks; Run(sim, 50);
            Assert.AreEqual(at, sim.IntroTicks);
            Run(sim, 5, Btn.Start); Run(sim, 10);
            Assert.Greater(sim.IntroTicks, at);
        }

        [Test]
        public void ExitingFromPauseDuringTheIntroReturnsToTitle()
        {
            var sim = Make();
            sim.Join(0); sim.Begin(); Run(sim, 20);
            Run(sim, 5, Btn.Start); Run(sim, 2);
            Assert.AreEqual(PauseReason.Player, sim.Paused);
            // Move down twice to Exit, then confirm.
            for (var step = 0; step < 2; step++)
            {
                _commands[0] = new PlayerCommand(0, -1f); sim.Tick(_commands);
                _commands[0] = default; sim.Tick(_commands);
            }
            Assert.AreEqual(PauseItem.Exit, sim.PauseSelection);
            Run(sim, 1, Btn.Jump);
            Assert.AreEqual(GamePhase.Title, sim.Phase);
            Assert.AreEqual(0, sim.OccupiedCount);
        }

        [Test]
        public void FriendsCanJoinAndEverybodyCanLeave()
        {
            var sim = Make();
            sim.Join(0); sim.Begin(); Run(sim, 500); Assert.IsTrue(sim.Join(1));
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.Greater(sim.IntroTicks, 400, "joining does not start it again");
            sim.Leave(0); Run(sim, 10);
            Assert.AreEqual(GamePhase.Intro, sim.Phase);
            Run(sim, sim.Tuning.StartHoldLeaveTicks + 1, Btn.Start, 1);
            Assert.AreEqual(GamePhase.Title, sim.Phase);
            sim.Join(2); Assert.AreEqual(GamePhase.Select, sim.Phase); sim.Begin();
            Assert.AreEqual(GamePhase.Intro, sim.Phase); Assert.AreEqual(0, sim.IntroTicks);
        }

        [Test]
        public void TrainingHasNoStory()
        {
            var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), 1, true, true);
            sim.Join(0); sim.Begin();
            Assert.AreEqual(GamePhase.Playing, sim.Phase);
        }
    }
}
