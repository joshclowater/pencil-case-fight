using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>The map between two levels: what is open, who moves, and what a press does.</summary>
    public class MapTests
    {
        private Rig _r;
        private GameSim Sim => _r.Sim;

        /// <summary>All levels with nothing but their bosses, right at the start.</summary>
        private void Start(int players, int firstLevel = 0, bool intro = false)
        {
            var c = DefaultContent.Create();
            foreach (var l in c.Levels) l.Arenas = new[] { new ArenaDef { LockX = 18f, Waves = l.Arenas[l.Arenas.Length - 1].Waves } };
            _r = new Rig(new GameSim(c, DefaultContent.Heroes(), 1, false, intro, firstLevel));
            for (var i = 0; i < players; i++) Sim.Join(i, 3 - i);
            Sim.Begin(); _r.Tick(60);
        }

        private void Win()
        {
            Fighter Boss() => Sim.Fighters.Find(f => f.Def != null && f.Def.Rank == EnemyRank.Boss);
            for (var t = 0; t < 700 && Boss() == null; t++) { foreach (var s in Sim.Slots) { s.Body.Invuln = 99; _r.Cmd[s.Index] = new PlayerCommand(1, 0, s.Body.Bumped ? Btn.Jump : Btn.None); } _r.Tick(); }
            Sim.Hurt(Boss(), _r.Body(), 1e9f); _r.Tick(80);
            Assert.AreEqual(GamePhase.Results, Sim.Phase);
        }

        /// <summary>From the scores to the map, and on until picks count.</summary>
        private void ToMap() { _r.Tick(Sim.Tuning.ResultsLockTicks + 1); _r.Press(Btn.Attack); Assert.AreEqual(GamePhase.Map, Sim.Phase); while (!Sim.CanPick) _r.Tick(); }
        private void Push(float x, float z = 0f, int slot = 0) { _r.Cmd[slot] = new PlayerCommand(x, z); _r.Tick(1 + Sim.Tuning.MapRestTicks); }
        private void Pick(int slot = 0) { _r.Press(Btn.Jump, 0, 0, slot); _r.Tick(Sim.Tuning.MapGoTicks + 1); }

        /// <summary>Wins every level, and ends on the map.</summary>
        private void WinAll(int players)
        {
            Start(players);
            for (var l = 0; l < Sim.Content.Levels.Length; l++) { Assert.AreEqual(l, Sim.LevelIndex); Win(); ToMap(); if (!Sim.IsLastLevel) Pick(); }
        }

        [Test]
        public void AfterTheScoresTheNextPlaceOpensAndOnePressGoesThere()
        {
            Start(2); Assert.AreEqual(0, Sim.Reached); Assert.IsFalse(Sim.IsWon(0));
            Win(); Assert.IsTrue(Sim.IsWon(0)); Assert.AreEqual(1, Sim.Reached);
            _r.Tick(Sim.Tuning.ResultsLockTicks + 1); _r.Press(Btn.Attack);
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.AreEqual(1, Sim.MapLevel); Assert.AreEqual(1, Sim.MapOpens); Assert.AreEqual(0, Sim.LevelIndex, "nobody has left yet");
            while (!Sim.CanPick) _r.Tick();
            _r.Press(Btn.Jump, 0, 0, 1);
            Assert.IsTrue(Sim.MapPicked); Assert.AreEqual(GamePhase.Map, Sim.Phase, "a moment to see what was picked");
            _r.Tick(Sim.Tuning.MapGoTicks + 1);
            Assert.AreEqual(GamePhase.Playing, Sim.Phase); Assert.AreEqual(1, Sim.LevelIndex); Assert.AreEqual(2, Sim.StandingCount); Assert.IsFalse(Sim.MapPicked);
        }

        [Test]
        public void MashingThroughTheScoresStillShowsTheNewPlace()
        {
            Start(1); Win(); var shown = 0;
            for (var t = 0; t < 1200 && Sim.Phase != GamePhase.Playing; t++) { if (t % 8 == 0) _r.Press(Btn.Jump); else _r.Tick(); if (Sim.Phase == GamePhase.Map && !Sim.MapPicked) shown++; }
            Assert.AreEqual(GamePhase.Playing, Sim.Phase); Assert.AreEqual(1, Sim.LevelIndex);
            Assert.GreaterOrEqual(shown, Sim.Tuning.MapOpenTicks);
        }

        [Test]
        public void AHeldButtonPicksNothing()
        {
            Start(1); Win(); _r.Tick(Sim.Tuning.ResultsLockTicks + 1); _r.Press(Btn.Jump); Assert.AreEqual(GamePhase.Map, Sim.Phase);
            for (var t = 0; t < 400; t++) { _r.Cmd[0] = new PlayerCommand(1, 0, Btn.None, Btn.Jump); _r.Tick(); }
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.IsFalse(Sim.MapPicked); Assert.AreEqual(1, Sim.MapLevel, "nor does a stick that was never let go");
        }

        [Test]
        public void EverybodyMovesTheSameMarkerOnePlaceForEveryPush()
        {
            Start(2); Win(); ToMap();
            Push(-1f); Assert.AreEqual(0, Sim.MapLevel); Assert.AreEqual(1, _r.Count(SimEventType.MapMoved));
            Push(1f, 0f, 1); Assert.AreEqual(1, Sim.MapLevel, "the other one may as well");
            for (var t = 0; t < 30; t++) { _r.Cmd[0] = new PlayerCommand(-1, 0); _r.Tick(); }
            Assert.AreEqual(0, Sim.MapLevel); Assert.AreEqual(3, _r.Count(SimEventType.MapMoved), "holding it is one push");
        }

        [Test]
        public void AClosedPlaceOnlyShakes()
        {
            Start(1); Win(); ToMap();
            Push(1f); Assert.AreEqual(1, Sim.MapLevel); Assert.AreEqual(1, _r.Count(SimEventType.MapClosed)); Assert.AreEqual(0, _r.Count(SimEventType.MapMoved));
        }

        [Test]
        public void APushGoesWhereThePlaceIsOnTheMap()
        {
            WinAll(1); var l = Sim.Content.Levels;
            while (Sim.MapLevel != 1) Push(Sim.MapLevel > 1 ? -1f : 1f);
            foreach (var to in new[] { 2, 0 })
            {
                Push(l[to].MapX - l[1].MapX > 0f ? 1f : -1f); Assert.AreEqual(to, Sim.MapLevel, "sideways");
                float dx = l[1].MapX - l[to].MapX, dy = l[1].MapY - l[to].MapY, far = (float)System.Math.Sqrt(dx * dx + dy * dy);
                Push(dx / far, dy / far); Assert.AreEqual(1, Sim.MapLevel, "along the path");
            }
        }

        [Test]
        public void AWonLevelCanBePlayedAgainWithoutLosingAnything()
        {
            Start(1); Win(); ToMap(); Push(-1f); Pick();
            Assert.AreEqual(0, Sim.LevelIndex); Assert.AreEqual(GamePhase.Playing, Sim.Phase); Assert.AreEqual(1, Sim.Reached); Assert.AreEqual(0, _r.Slot().Stats.KOs);
            Win(); ToMap();
            Assert.AreEqual(1, Sim.MapLevel); Assert.AreEqual(-1, Sim.MapOpens, "it was open already"); Assert.AreEqual(1, Sim.Reached);
        }

        [Test]
        public void NobodyGetsPastTheLastLevel()
        {
            WinAll(1); Assert.AreEqual(Last, Sim.MapLevel, "they stay in front of what is still to come");
            for (var n = 0; n < 3; n++) Push(1f);
            Assert.AreEqual(Last, Sim.MapLevel); Assert.AreEqual(3, _r.Count(SimEventType.MapClosed)); Assert.AreEqual(GamePhase.Map, Sim.Phase);
        }

        [Test]
        public void AfterTheLastLevelEverythingIsOpen()
        {
            WinAll(2); var last = Sim.Content.Levels.Length - 1;
            for (var l = 0; l <= last; l++) Assert.IsTrue(Sim.IsWon(l));
            Assert.AreEqual(last, Sim.Reached); Assert.AreEqual(-1, Sim.MapOpens); Assert.LessOrEqual(Sim.MapLevel, last);
            while (Sim.MapLevel > 0) Push(-1f);
            Pick(1); Assert.AreEqual(0, Sim.LevelIndex); Assert.AreEqual(GamePhase.Playing, Sim.Phase, "without the opening scene");
        }

        [Test]
        public void HeroesCanBeChosenAgainOnTheWay()
        {
            Start(2, 0, false); Win(); ToMap();
            _r.Press(Btn.Guard, 0, 0, 1); Assert.AreEqual(GamePhase.Select, Sim.Phase); Assert.IsFalse(Sim.Slots[0].Ready);
            _r.Tick(2); Push(1f); var hero = Sim.Slots[0].HeroIndex;
            _r.Press(Btn.Jump); _r.Tick(); _r.Press(Btn.Jump, 0, 0, 1); _r.Tick(Sim.Tuning.SelectLockTicks + 2); _r.Press(Btn.Jump);
            Assert.AreEqual(GamePhase.Map, Sim.Phase, "back to the map"); Assert.AreEqual(1, Sim.MapLevel); Assert.IsTrue(Sim.IsWon(0)); Assert.AreEqual(-1, Sim.MapOpens, "it is coloured in only once");
            while (!Sim.CanPick) _r.Tick();
            Pick(); Assert.AreEqual(1, Sim.LevelIndex); Assert.AreEqual(hero, Sim.Slots[0].HeroIndex);
        }

        [Test]
        public void SomebodyElseCanCallAPickOff()
        {
            Start(2); Win(); ToMap();
            _r.Press(Btn.Jump); _r.Tick(10); _r.Press(Btn.Guard, 0, 0, 1);
            Assert.IsFalse(Sim.MapPicked); Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.AreEqual(1, _r.Count(SimEventType.MapUnpicked));
            _r.Tick(Sim.Tuning.MapGoTicks * 2); Assert.AreEqual(GamePhase.Map, Sim.Phase, "and it stays off");
            Pick(); Assert.AreEqual(GamePhase.Playing, Sim.Phase);
        }

        [Test]
        public void CallingOffTwiceDoesNotLeaveTheMap()
        {
            Start(1); Win(); ToMap();
            _r.Press(Btn.Jump); _r.Tick(5); _r.Press(Btn.Guard); _r.Tick(4); _r.Press(Btn.Guard);
            Assert.AreEqual(GamePhase.Map, Sim.Phase);
        }

        [Test]
        public void BackOnTheHeroScreenLeadsToTheMapAndNotOutOfTheGame()
        {
            Start(1); Win(); ToMap();
            _r.Press(Btn.Guard); _r.Tick(2); Assert.AreEqual(GamePhase.Select, Sim.Phase);
            _r.Press(Btn.Guard); Assert.AreEqual(GamePhase.Select, Sim.Phase, "two who press B together do not cancel each other out"); Assert.AreEqual(1, Sim.OccupiedCount);
            _r.Tick(Sim.Tuning.SelectLockTicks); _r.Press(Btn.Guard);
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.AreEqual(1, Sim.OccupiedCount); Assert.IsTrue(Sim.IsWon(0));
        }

        [Test]
        public void TwoWhoPullInDifferentDirectionsTakeTurns()
        {
            WinAll(2); while (Sim.MapLevel != 1) Push(Sim.MapLevel > 1 ? -1f : 1f);
            _r.Cmd[0] = new PlayerCommand(-1, 0); _r.Cmd[1] = new PlayerCommand(1, 0, Btn.Jump); _r.Tick();
            Assert.AreEqual(0, Sim.MapLevel); Assert.IsFalse(Sim.MapPicked, "nobody picks a place that has only just changed");
        }

        [Test]
        public void EveryFirstWinIsNewsAlsoTheLastOne()
        {
            Start(1, Last); Win(); Assert.AreEqual(Last, Sim.MapWon); Assert.AreEqual(-1, Sim.MapOpens);
            _r.Tick(Sim.Tuning.ResultsLockTicks + 1); _r.Press(Btn.Attack); _r.Tick(Sim.Tuning.MapLockTicks + 5);
            Assert.IsFalse(Sim.MapReady, "the treasure is still on its way"); _r.Tick(Sim.Tuning.MapOpenTicks); Assert.IsTrue(Sim.MapReady);
            while (Sim.MapLevel < Last) Push(1f);
            Pick(); Win(); Assert.AreEqual(-1, Sim.MapWon, "the second time it is not");
        }
        private static readonly int Last = DefaultContent.Create().Levels.Length - 1;

        [Test]
        public void TheMapLeadsToTheFirstLevelThatIsNotWon()
        {
            Start(1); Win(); ToMap(); Pick(); Win(); ToMap(); Assert.AreEqual(2, Sim.MapLevel);
            Push(-1f); Push(-1f); Assert.AreEqual(0, Sim.MapLevel); Pick(); Win(); ToMap();
            Assert.AreEqual(2, Sim.MapLevel, "not to the hallway, which is won already");
        }

        [Test]
        public void PressesThatDoNothingMakeTheHeroHop()
        {
            Start(2); Win(); ToMap(); var before = _r.Count(SimEventType.MapHop);
            _r.Press(Btn.Attack, 0, 0, 1);
            Assert.AreEqual(before + 1, _r.Count(SimEventType.MapHop)); Assert.AreEqual(2, _r.Log[_r.Log.Count - 1].Id); Assert.AreEqual(GamePhase.Map, Sim.Phase);
        }

        [Test]
        public void OnlyLookingAtHeroesChangesNobody()
        {
            Start(2); Win(); ToMap(); int a = Sim.Slots[0].HeroIndex, b = Sim.Slots[1].HeroIndex;
            _r.Press(Btn.Guard, 0, 0, 1); _r.Tick(Sim.Tuning.SelectLockTicks + 2);
            for (var t = 0; t < 4 && Sim.Slots[1].HeroIndex != a; t++) { _r.Cmd[1] = new PlayerCommand(1, 0); _r.Tick(2); }
            Assert.AreEqual(a, Sim.Slots[1].HeroIndex, "looks at the hero of the first one"); Sim.Join(2, a);
            _r.Press(Btn.Guard, 0, 0, 1);
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.AreEqual(a, Sim.Slots[0].HeroIndex); Assert.AreEqual(b, Sim.Slots[1].HeroIndex);
            Assert.AreNotEqual(a, Sim.Slots[2].HeroIndex, "whoever is new makes room"); Assert.AreNotEqual(b, Sim.Slots[2].HeroIndex);
        }

        [Test]
        public void AFlatBatteryDoesNotEmptyTheMap([Values(true, false)] bool choosing)
        {
            Start(1); Win(); ToMap(); if (choosing) { _r.Press(Btn.Guard); Assert.AreEqual(GamePhase.Select, Sim.Phase); }
            var phase = Sim.Phase; Sim.SetAway(0, true); _r.Tick(Sim.Tuning.AwayLeaveTicks + Sim.Tuning.IdleResetTicks + 10);
            Assert.AreEqual(phase, Sim.Phase); Assert.AreEqual(1, Sim.OccupiedCount); Assert.IsTrue(Sim.IsWon(0));
        }

        [Test]
        public void HoldingMenuStillLeavesWhenTheScreenChanges()
        {
            Start(2); Win(); ToMap();
            for (var t = 0; t < Sim.Tuning.StartHoldLeaveTicks + 2; t++)
            {
                if (t == 10) _r.Cmd[0] = new PlayerCommand(0, 0, Btn.Guard);
                _r.Cmd[1] = new PlayerCommand(0, 0, Btn.None, Btn.Start); _r.Tick();
                Assert.IsFalse(Sim.Slots[1].Ready, "it is no press of A");
            }
            Assert.AreEqual(GamePhase.Select, Sim.Phase); Assert.IsFalse(Sim.Slots[1].Occupied);
        }

        [Test]
        public void TappingMenuWhileTheLevelBeginsDoesNotPauseIt()
        {
            Start(2); Win(); ToMap(); _r.Press(Btn.Jump);
            while (Sim.Phase == GamePhase.Map) { _r.Cmd[1] = new PlayerCommand(0, 0, Btn.None, Sim.MapGoing > 0.9f ? Btn.Start : Btn.None); _r.Tick(); }
            _r.Tick(3); Assert.AreEqual(GamePhase.Playing, Sim.Phase); Assert.AreEqual(PauseReason.None, Sim.Paused);
        }

        [Test]
        public void PushingAtAClosedPlaceDoesNotKeepOthersFromPicking()
        {
            Start(2); Win(); ToMap();
            _r.Cmd[0] = new PlayerCommand(1, 0); _r.Cmd[1] = new PlayerCommand(0, 0, Btn.Jump); _r.Tick();
            Assert.AreEqual(1, _r.Count(SimEventType.MapClosed)); Assert.IsTrue(Sim.MapPicked); Assert.AreEqual(1, Sim.MapLevel);
        }

        [Test]
        public void AStickPushedDuringTheNewsHasToComeBackFirst()
        {
            Start(1); Win(); _r.Tick(Sim.Tuning.ResultsLockTicks + 1); _r.Press(Btn.Attack); _r.Tick(20);
            for (var t = 0; t < Sim.Tuning.MapOpenTicks + 30; t++) { _r.Cmd[0] = new PlayerCommand(-1, 0); _r.Tick(); }
            Assert.IsTrue(Sim.MapReady); Assert.AreEqual(1, Sim.MapLevel); _r.Tick(2); Push(-1f); Assert.AreEqual(0, Sim.MapLevel);
        }

        [Test]
        public void TakingLevelsAwayWhileTheMapIsOpenIsHarmless()
        {
            Start(1); Win(); ToMap(); var less = DefaultContent.Create(); less.Levels = new[] { less.Levels[0] };
            Sim.UseContent(less); Assert.AreEqual(0, Sim.MapLevel); Assert.AreEqual(0, Sim.Reached); Push(1f); Push(-1f); Pick(); Assert.AreEqual(0, Sim.LevelIndex);
        }

        [Test]
        public void JoiningOnTheMapMovesAndPicksNothing()
        {
            Start(1); Win(); ToMap();
            Sim.Join(2); _r.Cmd[2] = new PlayerCommand(0, 0, Btn.Jump, Btn.Jump); _r.Tick(3);
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.IsFalse(Sim.MapPicked); Assert.AreEqual(1, Sim.MapLevel);
            Pick(); Assert.AreEqual(2, Sim.StandingCount);
        }

        [Test]
        public void WhenTheLastOneLeavesTheMapIsEmptyAgain()
        {
            Start(1); Win(); ToMap();
            for (var t = 0; t < 130 && Sim.Phase != GamePhase.Title; t++) _r.Hold(Btn.Start);
            Assert.AreEqual(GamePhase.Title, Sim.Phase); Assert.AreEqual(0, Sim.Reached); Assert.IsFalse(Sim.IsWon(0));
            Sim.Join(0); _r.Tick(); Sim.Begin(); Assert.AreEqual(0, Sim.LevelIndex); Assert.AreEqual(GamePhase.Playing, Sim.Phase);
        }

        [Test]
        public void ALostControllerDoesNotHoldUpTheOthers()
        {
            Start(2); Win(); ToMap(); Sim.SetAway(0, true); _r.Tick();
            Push(-1f, 0f, 1); Assert.AreEqual(0, Sim.MapLevel); Push(1f, 0f, 1); Pick(1);
            Assert.AreEqual(1, Sim.LevelIndex); Assert.AreEqual(PauseReason.None, Sim.Paused);
        }

        [Test]
        public void EveryLevelHasAPlaceOfItsOwnOnTheMap()
        {
            var l = DefaultContent.Create().Levels;
            for (var i = 0; i < l.Length; i++)
            {
                Assert.IsNotEmpty(l[i].Place); Assert.IsNotEmpty(l[i].Goal);
                for (var k = 0; k < i; k++) Assert.Greater(System.Math.Abs(l[i].MapX - l[k].MapX) + System.Math.Abs(l[i].MapY - l[k].MapY), 250f, l[i].Place + " and " + l[k].Place);
            }
        }
    }
}
