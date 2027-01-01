using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>The screen between the title and the run, and the rule that no two players share a hero.</summary>
    public class SelectTests
    {
        private GameSim _sim;
        private readonly PlayerCommand[] _cmd = new PlayerCommand[GameSim.MaxPlayers];

        [SetUp] public void New() => _sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes());

        private void Tick(int n = 1)
        {
            for (; n > 0; n--) { _sim.Tick(_cmd); for (var i = 0; i < _cmd.Length; i++) _cmd[i] = default; }
        }

        private void Press(int slot, Btn b) { _cmd[slot] = new PlayerCommand(0, 0, b); Tick(); Tick(); }
        private void Push(int slot, float x, float z = 0) { _cmd[slot] = new PlayerCommand(x, z); Tick(); Tick(); }
        private void Join(int players) { for (var i = 0; i < players; i++) _sim.Join(i); Tick(); }
        private int Hero(int slot) => _sim.Slots[slot].HeroIndex;

        [Test]
        public void JoiningOpensTheSelectScreenAndNothingHappensBehindIt()
        {
            Join(1); Tick(600);
            Assert.AreEqual(GamePhase.Select, _sim.Phase);
            Assert.AreEqual(0, _sim.Fighters.Count);
            _sim.Join(1); Tick();
            Assert.AreEqual(GamePhase.Select, _sim.Phase);
            Assert.AreEqual(2, _sim.OccupiedCount);
        }

        [Test]
        public void TheRunStartsOnlyWhenEveryoneIsReadyAndSomebodyPressesAgain()
        {
            Join(2);
            Press(0, Btn.Jump); Tick(60); Press(0, Btn.Jump);
            Assert.AreEqual(GamePhase.Select, _sim.Phase, "waits for the second player");
            Press(1, Btn.Jump);
            Press(1, Btn.Jump);
            Assert.AreEqual(GamePhase.Select, _sim.Phase, "a double tap does not start it");
            Tick(40);
            _sim.Join(2); Tick(); Press(0, Btn.Jump);
            Assert.AreEqual(GamePhase.Select, _sim.Phase, "somebody new gets to choose too");
            Press(2, Btn.Jump); Tick(40); Press(1, Btn.Jump);
            Assert.AreEqual(GamePhase.Playing, _sim.Phase);
            Assert.AreEqual(3, _sim.StandingCount);
        }

        [Test]
        public void MenuWorksLikeA()
        {
            Join(1); Press(0, Btn.Start);
            Assert.IsTrue(_sim.Slots[0].Ready);
            Tick(40); Press(0, Btn.Start);
            Assert.AreEqual(GamePhase.Playing, _sim.Phase);
            Assert.AreEqual(PauseReason.None, _sim.Paused);
        }

        [Test]
        public void TheButtonThatJoinedDoesNotAlsoChoose()
        {
            _sim.Join(0);
            for (var i = 0; i < 60; i++) { _cmd[0] = new PlayerCommand(1, 0, Btn.Jump); Tick(); }
            Assert.IsFalse(_sim.Slots[0].Ready);
            Assert.AreEqual(0, Hero(0), "nor does a stick that was already pushed");
        }

        [Test]
        public void OnePushIsOneStepInEitherDirection()
        {
            Join(1);
            for (var i = 0; i < 30; i++) { _cmd[0] = new PlayerCommand(1, 0); Tick(); }
            Assert.AreEqual(1, Hero(0));
            Tick(); Push(0, 0, -1); Assert.AreEqual(2, Hero(0), "down is next");
            Push(0, -1); Push(0, 0, 1); Push(0, -1); Assert.AreEqual(3, Hero(0), "and it goes round");
            Press(0, Btn.CycleHero); Assert.AreEqual(0, Hero(0));
        }

        [Test]
        public void OnlyFreeHeroesAreShown()
        {
            Join(2);
            Push(1, -1); Assert.AreEqual(0, Hero(1), "looking at the same one is fine");
            Press(0, Btn.Jump);
            Assert.AreEqual(1, Hero(1), "but once it is taken the other player moves on");
            Push(1, -1); Assert.AreEqual(3, Hero(1), "and steps over it");
            Push(1, 1); Assert.AreEqual(1, Hero(1));
            Press(0, Btn.Guard); Push(1, -1);
            Assert.AreEqual(0, Hero(1), "free again");
        }

        [Test]
        public void TheSlowerOfTwoDoesNotSelectTheNextHeroByAccident()
        {
            Join(2); Push(1, -1);
            _cmd[0] = new PlayerCommand(0, 0, Btn.Jump); _cmd[1] = new PlayerCommand(0, 0, Btn.Jump); Tick();
            Assert.IsTrue(_sim.Slots[0].Ready); Assert.IsFalse(_sim.Slots[1].Ready);
            Assert.IsTrue(_sim.Events.Exists(e => e.Type == SimEventType.HeroTaken && e.Id == 2));
            Tick(); Press(1, Btn.Jump); Assert.IsFalse(_sim.Slots[1].Ready);
            Tick(40); Press(1, Btn.Jump); Assert.IsTrue(_sim.Slots[1].Ready, "a moment later it counts");
            Assert.AreEqual(1, Hero(1));
        }

        [Test]
        public void FourPlayersCanStillTradeBeforeTheyAreReady()
        {
            Join(4);
            for (var i = 0; i < 4; i++) Push(i, 1);
            for (var i = 0; i < 4; i++) Press(i, Btn.Jump);
            for (var i = 0; i < 4; i++) Assert.AreEqual((i + 1) % 4, Hero(i));
            Assert.IsTrue(_sim.AllReady);
        }

        [Test]
        public void BackUndoesReadyThenLeavesAndTheLastOneReturnsToTheTitle()
        {
            Join(2); Press(0, Btn.Jump); Push(0, 1);
            Assert.AreEqual(0, Hero(0), "ready means decided");
            Press(0, Btn.Guard); Assert.IsFalse(_sim.Slots[0].Ready); Assert.IsTrue(_sim.Slots[0].Occupied);
            Press(0, Btn.Guard); Assert.IsFalse(_sim.Slots[0].Occupied);
            Assert.AreEqual(GamePhase.Select, _sim.Phase);
            Press(1, Btn.Guard);
            Assert.AreEqual(GamePhase.Title, _sim.Phase);
        }

        [Test]
        public void ALostControllerDoesNotHoldUpTheRestOrShareTheirHero()
        {
            Join(2); Push(1, -1); _sim.SetAway(1, true);
            Press(0, Btn.Jump); Tick(40); Press(0, Btn.Jump);
            Assert.AreEqual(GamePhase.Playing, _sim.Phase);
            Assert.AreNotEqual(Hero(0), Hero(1));
        }

        [Test]
        public void TheLastLostControllerGivesUpItsSeatInTheEnd()
        {
            Join(1); _sim.SetAway(0, true); Tick(_sim.Tuning.AwayLeaveTicks + 2);
            Assert.AreEqual(GamePhase.Title, _sim.Phase);
        }

        [Test]
        public void SwappingInGameSkipsHeroesOthersHave()
        {
            var r = Rig.Empty(2);
            r.Press(Btn.CycleHero); Assert.AreEqual(2, r.Slot(0).HeroIndex);
            r.Tick(); r.Press(Btn.CycleHero, 0, 0, 1); Assert.AreEqual(3, r.Slot(1).HeroIndex);
            r.Tick(); r.Press(Btn.CycleHero); Assert.AreEqual(0, r.Slot(0).HeroIndex);
        }

        [Test]
        public void WithFourPlayersThereIsNobodyToSwapTo()
        {
            var r = Rig.Empty(4);
            r.Press(Btn.CycleHero, 0, 0, 2);
            Assert.AreEqual(2, r.Slot(2).HeroIndex);
            Assert.AreEqual(0, r.Count(SimEventType.HeroChanged)); Assert.AreEqual(1, r.Count(SimEventType.HeroTaken));
            r.Sim.Leave(0); r.Tick(); r.Press(Btn.CycleHero, 0, 0, 2);
            Assert.AreEqual(0, r.Slot(2).HeroIndex, "a hero who left is free");
            r.Sim.Join(0, 0); Assert.AreEqual(2, r.Slot(0).HeroIndex, "and asking for a taken one gives a free one");
        }
    }
}
