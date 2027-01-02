using System;
using System.Collections.Generic;
using System.Reflection;
using NUnit.Framework;

namespace PencilCase.Sim.Tests
{
    /// <summary>Level 2, and what is new in it.</summary>
    public class HallwayTests
    {
        private const int Hall = 1, TrollFight = 3, FountainFight = 4, StampedeFight = 5, MonitorFight = 6;

        // ---- Helpers ----

        private static void Set(StageDirector s, string what, object to) => typeof(StageDirector).GetProperty(what).SetValue(s, to);

        private static void Put(Rig r, Fighter f, float x, float z)
        {
            f.Ground = r.Sim.Stage.Terrain.Floor(x, z); f.Vel = default;
            f.Pos = f.PrevPos = new Vec3(x, f.Ground + (f.Def?.Hover ?? 0f), z);
        }

        /// <summary>The real hallway with the view on one of its fights, before it has begun.</summary>
        private static Rig Before(int fight, float x, float z, int players = 1)
        {
            var r = new Rig(players, false, 1, c => c.Levels[0] = DefaultContent.Create().Levels[Hall]);
            var s = r.Sim.Stage; Set(s, "ArenaIndex", fight); Set(s, "CameraX", s.Arena.LockX); Set(s, "PrevCameraX", s.CameraX);
            for (var i = 0; i < players; i++) Put(r, r.Body(i), x + i, z);
            return r;
        }

        /// <summary>The same, but the fight never begins: the view stands still and nobody comes except whoever a test adds.</summary>
        private static Rig At(int fight, float x, float z, int players = 1)
        {
            var r = Before(fight, x, z, players); Set(r.Sim.Stage, "Phase", StagePhase.WaveBreak);
            typeof(StageDirector).GetField("_timer", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(r.Sim.Stage, int.MaxValue);
            return r;
        }

        /// <summary>An enemy that wants to attack the first hero, and nobody else.</summary>
        private static Fighter Foe(Rig r, EnemyKind kind, float x, float z)
        {
            var e = r.AddEnemy(kind, 0f); Put(r, e, x, z); e.Cooldown = 0; e.TargetId = 1; e.Retarget = int.MaxValue;
            e.Facing = r.Body().Pos.X >= x ? 1 : -1;
            return e;
        }

        private static Fighter Attacking(Rig r, EnemyKind kind, MoveId move, float x, float z)
        {
            var e = Foe(r, kind, x, z); e.Aim = r.Body().Pos; e.StartMove(e.Def.Move(move)); e.Cooldown = 99999;
            return e;
        }

        private static Rig Flat(params BlockDef[] blocks) => Rig.Empty(1, c => c.Levels[0].Stage = EnemyTests.Field(blocks));
        private static BlockDef Box(float x0, float x1, float z0, float z1, float top) => new BlockDef { X0 = x0, X1 = x1, Z0 = z0, Z1 = z1, Top0 = top, Top1 = top };

        // ---- One level after the other ----

        /// <summary>All levels with nothing but their bosses, right at the start.</summary>
        private static Rig OnlyBosses(int players, int firstLevel = 0, bool training = false)
        {
            var c = DefaultContent.Create();
            foreach (var l in c.Levels) l.Arenas = new[] { new ArenaDef { LockX = 18f, Waves = l.Arenas[l.Arenas.Length - 1].Waves } };
            var r = new Rig(new GameSim(c, DefaultContent.Heroes(), 1, training, firstLevel: firstLevel));
            for (var i = 0; i < players; i++) r.Sim.Join(i, 3 - i);
            r.Sim.Begin(); r.Tick(60);
            return r;
        }

        private static void Win(Rig r)
        {
            Fighter Boss() => r.Sim.Fighters.Find(f => f.Def != null && f.Def.Rank == EnemyRank.Boss);
            for (var t = 0; t < 700 && Boss() == null; t++) { foreach (var s in r.Sim.Slots) { s.Body.Invuln = 99; r.Cmd[s.Index] = new PlayerCommand(1, 0, s.Body.Bumped ? Btn.Jump : Btn.None); } r.Tick(); }
            r.Sim.Hurt(Boss(), r.Body(), 1e9f); r.Tick(80);
            Assert.AreEqual(GamePhase.Results, r.Sim.Phase);
        }

        /// <summary>Any button after the scores, and A on the map, which already looks at the next level.</summary>
        private static void PressOn(Rig r)
        {
            r.Tick(r.Sim.Tuning.ResultsLockTicks + 1); r.Press(Btn.Attack); Assert.AreEqual(GamePhase.Map, r.Sim.Phase);
            for (var t = 0; t < 600 && !r.Sim.CanPick; t++) r.Tick();
            r.Press(Btn.Jump); r.Tick(r.Sim.Tuning.MapGoTicks + 1); Assert.AreEqual(GamePhase.Playing, r.Sim.Phase);
        }

        [Test]
        public void TheHallwayFollowsTheClassroomThenTheCafeteriaAndThenItStartsAllOver()
        {
            var r = OnlyBosses(2); var sim = r.Sim;
            Assert.AreEqual(0, sim.LevelIndex); Assert.IsFalse(sim.IsLastLevel);
            r.Slot(1).Meter = 60f; r.HurtHero(0, 40); Win(r);
            Assert.AreEqual(0, sim.LevelIndex, "the scores belong to the level that was just won"); Assert.AreEqual(1, r.Slot(0).Stats.KOs);
            PressOn(r);
            Assert.AreEqual(Hall, sim.LevelIndex); Assert.IsFalse(sim.IsLastLevel); Assert.AreEqual("Hall Pass Havoc", sim.Level.Name);
            Assert.AreEqual(3, sim.Stage.Fans.Length, "the place has changed too");
            Assert.IsFalse(sim.Stage.BossAngry); Assert.AreEqual(0, sim.Stage.Pickups.Count); Assert.AreEqual(0f, sim.Stage.CameraX, 0.2f);
            for (var i = 0; i < 2; i++)
            {
                Assert.AreEqual(100f, r.Body(i).Hp); Assert.AreEqual(0f, r.Slot(i).Meter); Assert.AreEqual(0, r.Slot(i).Stats.KOs); Assert.AreEqual(0f, r.Slot(i).Stats.Damage);
                Assert.AreEqual(3 - i, r.Slot(i).HeroIndex, "and everyone keeps their hero");
                Assert.Less(r.Body(i).Pos.X, 0f, "everyone starts on the left, like in a new game");
            }
            Win(r); Assert.AreEqual(Hall, sim.LevelIndex); PressOn(r);
            Assert.AreEqual(Hall + 1, sim.LevelIndex); Assert.IsTrue(sim.IsLastLevel); Assert.AreEqual("Food Fight Frenzy", sim.Level.Name);
            Win(r); r.Tick(sim.Tuning.ResultsLockTicks + 1); r.Press(Btn.Attack); Assert.AreEqual(Hall + 1, sim.MapLevel, "there is nothing after it yet");
            while (!sim.CanPick) r.Tick();
            while (sim.MapLevel > 0) { r.Cmd[0] = new PlayerCommand(-1, 0); r.Tick(sim.Tuning.MapRestTicks + 2); }
            r.Press(Btn.Jump); r.Tick(sim.Tuning.MapGoTicks + 1);
            Assert.AreEqual(0, sim.LevelIndex); Assert.AreEqual(1, sim.Stage.Fans.Length, "the classroom is back"); Assert.AreEqual(2, sim.StandingCount);
        }

        [Test]
        public void TheOpeningSceneBelongsToTheClassroom()
        {
            GameSim Make(int level) { var s = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), 1, false, true, level); s.Join(0); return s; }
            var first = Make(0); Assert.IsTrue(first.StoryNext); first.Begin(); Assert.AreEqual(GamePhase.Intro, first.Phase);
            var later = Make(Hall); Assert.AreEqual(Hall, later.LevelIndex, "they choose in front of the place they go to"); Assert.IsFalse(later.StoryNext);
            later.Begin(); Assert.AreEqual(GamePhase.Playing, later.Phase); Assert.AreEqual(Hall, later.LevelIndex);
        }

        [Test]
        public void WhoeverJoinsDuringTheScoresIsThereInTheHallway()
        {
            var r = OnlyBosses(1); Win(r);
            r.Sim.Join(2); r.Tick(); Assert.AreEqual(GamePhase.Results, r.Sim.Phase); Assert.AreEqual(0, r.Sim.LevelIndex);
            PressOn(r);
            Assert.AreEqual(Hall, r.Sim.LevelIndex); Assert.AreEqual(2, r.Sim.StandingCount); Assert.AreEqual(100f, r.Body(2).Hp);
            Assert.Greater(Math.Abs(r.Body(0).Pos.X - r.Body(2).Pos.X), 1.5f, "next to each other, not inside each other");
        }

        [Test]
        public void LeavingTheHallwayForTheTitleStartsAgainInTheClassroom()
        {
            var r = OnlyBosses(1); Win(r); PressOn(r); Assert.AreEqual(Hall, r.Sim.LevelIndex);
            for (var t = 0; t < 130 && r.Sim.Phase != GamePhase.Title; t++) r.Hold(Btn.Start);
            Assert.AreEqual(GamePhase.Title, r.Sim.Phase); Assert.AreEqual(0, r.Sim.LevelIndex); Assert.AreEqual(1, r.Sim.Stage.Fans.Length, "the title shows the classroom");
            r.Sim.Join(0); r.Sim.Begin(); r.Tick();
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase); Assert.AreEqual(0, r.Sim.LevelIndex);
        }

        [Test]
        public void EveryoneGoingDownInTheHallwayContinuesInTheHallway()
        {
            var r = OnlyBosses(1, Hall); r.HurtHero(0, 1000); r.Tick(70); Assert.AreEqual(GamePhase.Continue, r.Sim.Phase);
            r.Press(Btn.Attack);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase); Assert.AreEqual(Hall, r.Sim.LevelIndex); Assert.AreEqual(100f, r.Body().Hp);
        }

        [Test]
        public void AGameCanBeginInTheHallway()
        {
            var r = OnlyBosses(1, Hall); Assert.AreEqual(Hall, r.Sim.LevelIndex); Win(r); PressOn(r); Assert.AreEqual(Hall + 1, r.Sim.LevelIndex);
            Assert.AreEqual(Hall + 1, OnlyBosses(1, 99).Sim.LevelIndex, "there is nothing after the last one");
            Assert.IsTrue(OnlyBosses(1, Hall, true).Sim.Stage.Terrain.Flat, "the training room stays as it is");
        }

        [Test]
        public void ClearingTheLevelsInTheInspectorDoesNotStopAGame()
        {
            var r = OnlyBosses(1); var empty = DefaultContent.Create(); empty.Levels = new LevelDef[0];
            r.Sim.UseContent(empty); r.Tick(5);
            Assert.AreEqual("The Great Desk Escape", r.Sim.Level.Name);
        }

        [Test]
        public void AProblemInTheSecondLevelIsFoundAndSaysWhereItIs()
        {
            void Bad(Action<GameContent> edit, string why) { var c = DefaultContent.Create(); edit(c); StringAssert.Contains(why, c.Validate() ?? "nothing"); }
            Bad(c => c.Levels[Hall].Stage.Blocks[0].Top0 = c.Levels[Hall].Stage.Blocks[0].Top1 = 9f, "Hall Pass Havoc: Block 0");
            Bad(c => c.Levels[Hall] = null, "Level 2: It is empty");
            Bad(c => c.Levels = new LevelDef[0], "no levels");
            Bad(c => c.Levels[Hall].Arenas[2].LockX = 1f, "Hall Pass Havoc: Arena LockX");
            Bad(c => c.Enemy(EnemyKind.HallMonitor).AngryRhythm = new[] { MoveId.BossSlam }, "does not know");
            Bad(c => c.Enemy(EnemyKind.HallMonitor).Move(MoveId.WhistleBlast).ThrowGap = 90, "lets go");
        }

        // ---- The swooper ----

        [Test]
        public void ASwooperKeepsItsHeightOverThingsAndUpSteps()
        {
            var r = At(StampedeFight, 126f, 3f); var e = Foe(r, EnemyKind.Swooper, 137f, 3f); e.Cooldown = 99999; var high = 0;
            for (var t = 0; t < 1200; t++)
            {
                // Back and forth past the steps and the bag, so that it has to follow.
                r.Body().Invuln = 9; r.Press(Btn.None, t % 400 < 200 ? 1 : -1, t % 400 < 200 ? 0.3f : 0f);
                Assert.Greater(e.Pos.Y, e.Ground + 0.2f, "at " + e.Pos); if (Math.Abs(e.Pos.Y - e.Ground - e.Def.Hover) < 0.35f) high++;
            }
            Assert.Greater(high, 1000, "and it is soon back at its height");
        }

        /// <summary>The height is right, or it could never start a dive.</summary>
        [Test]
        public void ASwooperDivesAtEveryPlaceOfEveryFight([Values(0, 1, 2, 3, 4, 5, 6)] int fight)
        {
            var c = DefaultContent.Create(); var view = c.Levels[Hall].Arenas[fight].LockX; var ground = new Terrain(c.Levels[Hall].Stage, 0f);
            // Also from the side with hardly any room, where it has to fly over the hero first.
            foreach (var (off, outer) in new[] { (-6f, false), (-3f, false), (0f, false), (3f, false), (6f, false), (-4.5f, true), (4.4f, true), (4.5f, true), (4.6f, true) })
            for (var share = 0.02f; share < 1f; share += 0.32f)
            {
                var x = view + off; var z = ground.ZMin(x) + (ground.ZMax(x) - ground.ZMin(x)) * share;
                var r = At(fight, x, z); var e = Foe(r, EnemyKind.Swooper, x > view != outer ? view - 6f : view + 6f, ground.Middle(view));
                for (var t = 0; t < 900 && r.Body().Hp >= 100f; t++) r.Tick();
                Assert.Less(r.Body().Hp, 100f, $"never got to a hero at {x}, {z}. It is at {e.Pos} {e.State}");
            }
        }

        /// <summary>Steps in the floor and the sides of things are where an enemy could turn back and forth for ever.</summary>
        [Test]
        public void NobodyIsSafeBesideAStepOfTheHallway()
        {
            void Try(int fight, EnemyKind kind, float from, float x, float z)
            {
                var r = At(fight, x, z); var e = Foe(r, kind, from, z);
                for (var t = 0; t < 2400 && r.Body().Hp >= 100f; t++) r.Tick();
                Assert.Less(r.Body().Hp, 100f, $"{kind} from {from} never got to a hero at {x}, {z}. It is at {e.Pos} {e.State}");
            }
            foreach (var z in new[] { 0.4f, 3f, 5.4f })
            {
                foreach (var from in new[] { 125f, 137.3f }) foreach (var x in new[] { 136.1f, 136.8f, 137.5f }) Try(5, EnemyKind.Dasher, from, x, z);
                foreach (var x in new[] { 135f, 135.4f, 135.8f }) Try(5, EnemyKind.Brute, 137.3f, x, z);
            }
            foreach (var from in new[] { 49f, 61f })
            {
                foreach (var x in new[] { 58.7f, 59.4f, 60f }) Try(2, EnemyKind.Dasher, from, x, 3f);
                foreach (var x in new[] { 57.6f, 58.2f }) Try(2, EnemyKind.Brute, from, x, 3f);
            }
            foreach (var x in new[] { 113.9f, 114.5f, 115.3f, 122.6f, 123.5f }) Try(4, EnemyKind.MagnetImp, 111.5f, x, 1.5f);
            foreach (var x in new[] { 111.8f, 119.5f, 120.6f }) Try(4, EnemyKind.MagnetImp, 124.5f, x, 1.5f);
        }

        [TestCase(0, TestName = "ASwooperHitsWhoeverStaysOnItsMark")]
        [TestCase(1, TestName = "AStepAsideDodgesASwooper")]
        [TestCase(3, TestName = "AnUppercutSwatsASwooper")]
        public void Dive(int answer)
        {
            var r = Flat(); var f = r.Body(); f.Pos.Z = 2f; var e = Foe(r, EnemyKind.Swooper, f.Pos.X + 3f, 2f);
            for (var t = 0; t < 120 && e.State != FighterState.Attack; t++) r.Tick();
            Assert.AreEqual(FighterState.Attack, e.State); var mark = e.Aim; var low = 99f; var lowAt = 0f; e.Cooldown = 99999;
            for (var t = 0; t < 200 && (e.Move != null || e.State == FighterState.Launched); t++)
            {
                var diving = e.Move != null && e.MoveTime >= e.Move.Hits[0].From; var gap = Math.Abs(e.Pos.X - f.Pos.X);
                var b = answer == 3 && diving && gap < 2.2f && f.State == FighterState.Free ? Btn.Attack : Btn.None;
                r.Press(b, 0, answer == 1 && t < 25 ? 1 : b == Btn.Attack ? 1 : 0);
                if (diving && e.Pos.Y < low) { low = e.Pos.Y; lowAt = e.Pos.X; }
            }
            Assert.AreEqual(answer == 0, f.Hp < 100f);
            if (answer == 3) Assert.Less(e.Hp, e.MaxHp);
            else { Assert.AreEqual(mark.X, lowAt, 0.5f, "lowest at the mark"); Assert.Less(low, 0.4f); Assert.Less(e.Pos.X, mark.X - 1f, "and back up on the other side"); }
        }

        [Test]
        public void ThereIsTimeToJumpOverADive([Values(2.1f, 2.5f, 3.3f)] float away)
        {
            var good = 0;
            for (var at = 0; at < 30; at++)
            {
                var r = Flat(); var f = r.Body(); var e = Attacking(r, EnemyKind.Swooper, MoveId.SwooperSwoop, f.Pos.X + away, f.Pos.Z);
                for (var t = 0; t < 84; t++) r.Press(e.Move != null && e.MoveTime == e.Move.Hits[0].From - 10f + at ? Btn.Jump : Btn.None);
                if (f.Hp >= 100f) good++;
            }
            Assert.GreaterOrEqual(good, 10, "ticks");
        }

        [Test]
        public void ADiveIsLowestAtItsMarkHoweverFarAwayItBegan([Values(2f, 2.5f, 3.3f, 5f)] float away)
        {
            var r = Flat(); var f = r.Body(); var e = Foe(r, EnemyKind.Swooper, f.Pos.X + away, f.Pos.Z); var low = 99f; var lowAt = 0f; f.Invuln = 9999;
            for (var t = 0; t < 400 && e.State != FighterState.Attack; t++) r.Tick();
            var mark = e.Aim; while (e.State == FighterState.Attack) { r.Tick(); if (e.Pos.Y < low) { low = e.Pos.Y; lowAt = e.Pos.X; } }
            Assert.AreEqual(mark.X, lowAt, 0.5f);
        }

        [Test]
        public void SwoopersWaitForTheirTurnLikeEveryoneElse([Values(1, 4)] int players)
        {
            var r = At(1, 43f, 2.8f, players); var most = 0; var dives = 0; for (var i = 0; i < 6; i++) Foe(r, i < 4 ? EnemyKind.Swooper : EnemyKind.Grunt, 39f + i * 2f, 1f + i * 0.7f).Cooldown = i * 5;
            for (var t = 0; t < 1500; t++)
            {
                for (var i = 0; i < players; i++) r.Body(i).Invuln = 9;
                r.Tick(); var busy = r.Sim.Fighters.FindAll(f => !f.IsHero && f.State == FighterState.Attack); most = Math.Max(most, busy.Count); if (busy.Exists(f => f.Def.Hover > 0f && f.MoveTime == 1f)) dives++;
            }
            Assert.AreEqual(r.Sim.Tuning.AttackersAtOnce[players - 1] + r.Sim.Stage.Arena.ExtraAttackers, most); Assert.Greater(dives, 8);
        }

        [Test]
        public void ASwooperThatIsHitFallsAndTakesOffAgain()
        {
            var r = Flat(); var e = Foe(r, EnemyKind.Swooper, r.Body().Pos.X + 1f, r.Body().Pos.Z); e.Cooldown = 99999; e.Hp = e.MaxHp = 500f;
            r.Press(Btn.Attack); r.Tick(8);
            Assert.AreEqual(FighterState.Launched, e.State); Assert.IsFalse(e.Flying);
            for (var t = 0; t < 120 && e.State != FighterState.Knockdown; t++) r.Tick();
            Assert.AreEqual(FighterState.Knockdown, e.State); Assert.AreEqual(0f, e.Pos.Y, 0.001f, "it lies on the floor");
            for (var t = 0; t < 120 && e.Pos.Y < e.Def.Hover - 0.1f; t++) r.Tick();
            Assert.IsTrue(e.Flying); Assert.AreEqual(e.Def.Hover, e.Pos.Y, 0.1f);
        }

        [Test]
        public void AnUltimateAndAContinueBringSwoopersDown()
        {
            var r = Flat(); var e = Foe(r, EnemyKind.Swooper, r.Body().Pos.X + 3f, 3f); r.HurtHero(0, 1000); r.Tick(70); r.Press(Btn.Attack);
            Assert.AreEqual(FighterState.Launched, e.State); r.Tick(150); Assert.IsTrue(e.Flying, "and it takes off again");
            r.Slot().Meter = 100f; r.Press(Btn.Special); r.Tick(41); Assert.IsFalse(e.Alive); r.Tick(40); Assert.AreEqual(0f, e.Pos.Y, 0.01f);
        }

        // ---- The magnet imp ----

        /// <summary>How far the pull of an imp gets a hero within one of its attacks.</summary>
        private static float Pulled(Rig r, Func<int, PlayerCommand> play = null)
        {
            var f = r.Body(); var from = f.Pos.X; var e = r.Sim.Fighters.Find(x => x.Def != null);
            for (var t = 0; t < 46; t++) { r.Cmd[0] = play?.Invoke(t) ?? default; r.Tick(); }
            Assert.AreEqual(FighterState.Attack, e.State, "the pull is over and the butt comes next");
            return f.Pos.X - from;
        }

        private static Rig Imp(float away, params BlockDef[] blocks) { var r = Flat(blocks); Attacking(r, EnemyKind.MagnetImp, MoveId.ImpTug, r.Body().Pos.X + away, r.Body().Pos.Z); return r; }

        [Test]
        public void AnImpPullsWhoeverIsNearAndStandsThere()
        {
            Assert.AreEqual(1.6f, Pulled(Imp(2.7f)), 0.2f);
            Assert.AreEqual(0f, Pulled(Imp(3.6f)), 0.001f, "out of its range");
            Assert.That(Pulled(Imp(1.2f)), Is.InRange(0.2f, 0.31f), "never right up to itself");
            var far = Imp(2.7f); far.Body().Pos.Y = 3f; far.Body().Vel.Y = 5f; far.Tick(14); Assert.AreEqual(far.Body().PrevPos.X, far.Body().Pos.X, 0.001f, "high above it nothing pulls");
        }

        [Test]
        public void BlockingAndDodgingAndWalkingGetOutOfAPull()
        {
            Assert.AreEqual(0f, Pulled(Imp(2.5f), t => new PlayerCommand(0, 0, t == 2 ? Btn.Guard : Btn.None, Btn.Guard)), 0.001f, "blocking holds on");
            Assert.Less(Pulled(Imp(2.0f), t => new PlayerCommand(-1, 0, t == 16 ? Btn.Guard : Btn.None)), -2f, "dodging slips out");
            for (var hero = 0; hero < 4; hero++)
            {
                var r = Imp(2.0f); r.Body().Stats = r.Sim.Heroes[hero]; r.Tick(14);
                for (var t = 0; t < 30; t++) { var x = r.Body().Pos.X; r.Press(Btn.None, -1); Assert.Less(r.Body().Pos.X, x, "every step gets away"); }
            }
        }

        [Test]
        public void EvenTwoImpsTogetherCanBeWalkedAwayFrom()
        {
            var r = Imp(2.2f); Attacking(r, EnemyKind.MagnetImp, MoveId.ImpTug, r.Body().Pos.X + 2.2f, r.Body().Pos.Z + 0.5f); r.Tick(14);
            var from = r.Body().Pos.X; for (var t = 0; t < 30; t++) r.Press(Btn.None, -1);
            Assert.Less(r.Body().Pos.X, from - 0.6f);
            r = Imp(2.2f); Attacking(r, EnemyKind.MagnetImp, MoveId.ImpTug, r.Body().Pos.X - 2.2f, r.Body().Pos.Z);
            Assert.AreEqual(0f, Pulled(r), 0.05f, "from both sides at once they cancel out");
        }

        [Test]
        public void APullIsSeenAsMovingAndNotAsJumping()
        {
            var r = Imp(2.7f); r.Tick(14); var before = r.Body().Pos;
            for (var t = 0; t < 25; t++) { r.Tick(); Assert.AreEqual(before.X, r.Body().PrevPos.X, 0.0001f, "each step starts where the last one ended"); before = r.Body().Pos; }
        }

        [Test]
        public void APullNeverGoesThroughAWallOrOffThePath()
        {
            var r = Imp(3.2f, Box(-2.3f, -1.9f, 0f, 5.5f, 1.2f)); Pulled(r);
            Assert.Less(r.Body().Pos.X, -2.3f - r.Body().Girth + 0.11f); Assert.AreEqual(0f, r.Body().Pos.Y);
            // On the narrow chalk rail, with the imp right at the edge.
            var rail = At(0, 15f, 1.2f); Attacking(rail, EnemyKind.MagnetImp, MoveId.ImpTug, 17.5f, 1.1f); var from = rail.Body().Pos.X;
            for (var t = 0; t < 46; t++) { rail.Tick(); Assert.GreaterOrEqual(rail.Body().Pos.Z, 1.1f - 0.0001f); }
            Assert.Greater(rail.Body().Pos.X, from + 1f, "it did pull");
        }

        [Test]
        public void AnImpLeavesThoseAloneWhoAreDownOrAway()
        {
            // Somebody has to be standing somewhere, or the whole game would wait.
            var r = Rig.Empty(3); var imp = Attacking(r, EnemyKind.MagnetImp, MoveId.ImpTug, -1f, 2.75f); Put(r, r.Body(2), -5.5f, 0.2f);
            Put(r, r.Body(0), -3f, 2.75f); Put(r, r.Body(1), 1.5f, 2.75f); r.HurtHero(0, 1000); r.Sim.SetAway(1, true); r.Tick(46);
            Assert.AreEqual(GamePhase.Playing, r.Sim.Phase); Assert.Greater(imp.MoveTime, 44f, "the pull is over");
            Assert.AreEqual(-3f, r.Body(0).Pos.X, 0.001f); Assert.AreEqual(1.5f, r.Body(1).Pos.X, 0.001f);
        }

        [Test]
        public void AfterThePullComesAButtAndThenItCatchesItsBreath()
        {
            var r = Imp(2.5f); var e = r.Sim.Fighters.Find(x => x.Def != null);
            r.Tick(50); Assert.AreEqual(100f, r.Body().Hp, "the pull itself does not hurt");
            r.Tick(12); Assert.AreEqual(88f, r.Body().Hp); r.Tick(20);
            Assert.AreEqual(FighterState.Tired, e.State); r.Tick(e.Def.TiredTicks); Assert.AreNotEqual(FighterState.Tired, e.State);
        }

        // ---- The magnets on the wall ----

        private static void Gust(Rig r, FanDef m) { while (r.Sim.Stage.Blowing(m)) r.Tick(); while (!r.Sim.Stage.Blowing(m)) r.Tick(); }

        [Test]
        public void TheSecondMagnetPullsToTheWallAndTheThirdPushesAway([Values(1, 2)] int which, [Values(true, false)] bool hero)
        {
            var r = At(TrollFight, 86f, 1f); var m = r.Sim.Stage.Fans[which]; Gust(r, m);
            var f = hero ? r.Body() : Foe(r, EnemyKind.Dummy, 86f, 1f); var z = which == 1 ? 1f : 3.4f; var way = which == 1 ? 1 : -1; Put(r, f, m.X, z);
            r.Tick(30); Assert.Greater((f.Pos.Z - z) * way, 1f); Assert.AreEqual(m.X, f.Pos.X, 0.001f, "straight out of the wall, not sideways"); Assert.AreEqual(f.MaxHp, f.Hp);
            while (r.Sim.Stage.Blowing(m)) r.Tick();
            z = f.Pos.Z; r.Tick(20); Assert.AreEqual(z, f.Pos.Z, 0.001f, "between its gusts nothing happens");
        }

        [Test]
        public void TheTwoMagnetsInTheTrollFightTakeTurns()
        {
            var r = At(TrollFight, 86f, 1f); var s = r.Sim.Stage; var n = new int[2]; r.Tick(2);
            for (var t = 0; t < 2 * r.Sim.Tuning.FanCycle; t++)
            {
                r.Tick(); Assert.IsFalse(s.Blowing(s.Fans[1]) && s.Blowing(s.Fans[2]), "both at once");
                for (var i = 0; i < 2; i++) { if (s.Blowing(s.Fans[i + 1])) n[i]++; Assert.AreEqual(s.Blowing(s.Fans[i + 1]), s.UntilGust(s.Fans[i + 1]) == 0); }
            }
            Assert.AreEqual(r.Sim.Tuning.FanCycle, n[0]); Assert.AreEqual(n[0], n[1]);
        }

        [Test]
        public void TheTrollIsTooHeavyForAMagnetAndADiveGoesThroughIt()
        {
            var r = At(TrollFight, 92f, 0.5f); var m = r.Sim.Stage.Fans[1]; Gust(r, m);
            var troll = Attacking(r, EnemyKind.LockerTroll, MoveId.CaptainSlam, m.X, 2f); r.Tick(30); Assert.AreEqual(2f, troll.Pos.Z, 0.001f);
            Gust(r, m); var bird = Attacking(r, EnemyKind.Swooper, MoveId.SwooperSwoop, m.X + 2.5f, 2f); bird.Aim = new Vec3(m.X, 3.4f, 2f); bird.Facing = -1; bird.MoveTime = 33f;
            r.Tick(30); Assert.AreEqual(2f, bird.Pos.Z, 0.05f);
        }

        // ---- The Locker Troll ----

        [Test]
        public void TheSweepOfTheTrollCanBeJumpedOrBlocked([Values(0, 1, 2)] int answer, [Values(0.9f, 2f)] float away)
        {
            var r = Flat(); var e = Attacking(r, EnemyKind.LockerTroll, MoveId.CaptainSweep, r.Body().Pos.X + away, r.Body().Pos.Z);
            for (var t = 0; t < 60; t++) r.Press(answer == 1 && t == 32 ? Btn.Jump : answer == 2 && t == 5 ? Btn.Guard : Btn.None); // A tap of guard is over long before the swing.
            Assert.AreEqual(answer != 1, r.Body().Hp < 100f);
            r = Flat(); Attacking(r, EnemyKind.LockerTroll, MoveId.CaptainSweep, r.Body().Pos.X + away, r.Body().Pos.Z); r.Press(Btn.Guard); for (var t = 0; t < 60; t++) r.Hold(Btn.Guard);
            Assert.AreEqual(100f, r.Body().Hp); Assert.IsTrue(e.Armored);
        }

        // ---- The Hall Monitor ----

        private static List<MoveId> Rhythm(Rig r, Fighter e, int moves, Func<int, PlayerCommand> play = null)
        {
            var seen = new List<MoveId>(); var was = e.Move;
            for (var t = 0; t < 60 * 60 && seen.Count < moves; t++)
            {
                r.Body().Invuln = 9; r.Cmd[0] = play?.Invoke(t) ?? default; r.Tick();
                if (e.Move != null && e.Move != was) seen.Add(e.Move.Id); was = e.Move;
            }
            return seen;
        }

        [Test]
        public void TheHallMonitorHasARhythmAndAnotherOnceItIsAngry()
        {
            var r = At(MonitorFight, 153f, 2f); var e = Foe(r, EnemyKind.HallMonitor, 160f, 2f);
            CollectionAssert.AreEqual(new[] { MoveId.BossCharge, MoveId.WhistleSlam, MoveId.BossCharge, MoveId.WhistleSlam }, Rhythm(r, e, 4)); Assert.IsFalse(e.Enraged);
            e.Hp = e.MaxHp * 0.49f;
            CollectionAssert.AreEqual(new[] { MoveId.WhistleBlast, MoveId.BossCharge, MoveId.SlipToss, MoveId.WhistleBlast }, Rhythm(r, e, 4)); Assert.IsTrue(e.Enraged);
            Assert.AreEqual(1, r.Count(SimEventType.BossEnraged));
        }

        /// <summary>It wants room for a throw. Whoever stays right next to it must not keep it from ever throwing.</summary>
        [Test]
        public void StayingCloseDoesNotKeepTheHallMonitorFromThrowing([Values(154f, 161f)] float x)
        {
            var r = At(MonitorFight, x, 1.5f); var e = Foe(r, EnemyKind.HallMonitor, x + 1f, 1.5f); e.Enraged = true; e.Pattern = 2; var wait = 0;
            while (e.State != FighterState.Attack && wait < 600) { r.Body().Invuln = 9; wait++; r.Press(Btn.None, Math.Sign(e.Pos.X - r.Body().Pos.X)); }
            Assert.AreEqual(MoveId.SlipToss, e.Move.Id); Assert.Less(wait, 120, "a long time for free hits");
        }

        [Test]
        public void TheWhistleSendsTwoRingsAndOneJumpClearsEach([Values(0, 1, 2)] int jumps, [Values(4f, 6.5f)] float away)
        {
            var r = Flat(); var f = r.Body(); Attacking(r, EnemyKind.HallMonitor, MoveId.WhistleBlast, f.Pos.X + away, f.Pos.Z); var rings = new List<int>(); var jumped = new List<int>();
            for (var t = 0; t < 260; t++)
            {
                var jump = false;
                foreach (var h in r.Sim.Hazards)
                {
                    if (!rings.Contains(h.Id)) rings.Add(h.Id);
                    var gap = Math.Abs(h.Pos.X - f.Pos.X) - h.Radius;
                    if (jumped.Count < jumps && !jumped.Contains(h.Id) && gap < 1.5f) { jumped.Add(h.Id); jump = true; }
                }
                r.Press(jump ? Btn.Jump : Btn.None);
            }
            Assert.AreEqual(2, rings.Count); Assert.AreEqual(jumps, jumped.Count); Assert.AreEqual(jumps == 2 ? 100f : jumps == 1 ? 88f : 76f, f.Hp);
        }

        [Test]
        public void DetentionSlipsFlyBothWaysAndKnockTheWayTheyFly([Values(1, -1)] int way, [Values(1f, 4f)] float z)
        {
            var r = Flat(); var f = r.Body(); Put(r, f, 0f, z); Attacking(r, EnemyKind.HallMonitor, MoveId.SlipToss, -4f * way, 2.75f); r.Tick(46);
            Assert.AreEqual(2, r.Sim.Hazards.Count); var near = r.Sim.Hazards[0]; var other = r.Sim.Hazards[1];
            Assert.AreEqual(z, near.Pos.Z, 0.01f, "one comes down the lane of the hero"); Assert.Greater(Math.Abs(other.Pos.Z - z), 2f, "and there is room between the two");
            for (var t = 0; t < 90 && f.Hp >= 100f; t++) r.Tick();
            Assert.AreEqual(94f, f.Hp); Assert.Greater(f.Vel.X * way, 0f); Assert.AreEqual(-way, f.Facing); CollectionAssert.DoesNotContain(r.Sim.Hazards, near);
            var x = other.Pos.X; r.Tick(); Assert.Greater((other.Pos.X - x) * way, 0f);
            r.Tick(200); Assert.AreEqual(0, r.Sim.Hazards.Count, "and the other one is gone"); Assert.Greater(other.Pos.X * way, r.Sim.Tuning.HalfWidth);
        }

        [Test]
        public void ADetentionSlipCanBeBattedAwayFromEitherSide([Values(1, -1)] int way)
        {
            var r = Flat(); var f = r.Body(); Put(r, f, 0f, 1f); Attacking(r, EnemyKind.HallMonitor, MoveId.SlipToss, -5f * way, 1f); r.Tick(46); var slip = r.Sim.Hazards[0];
            for (var t = 0; t < 90 && r.Count(SimEventType.HazardBatted) == 0; t++) r.Press(Math.Abs(slip.Pos.X - f.Pos.X) < 2.2f && f.State == FighterState.Free ? Btn.Attack : Btn.None, t == 0 ? -way * 0.4f : 0f);
            Assert.AreEqual(1, r.Count(SimEventType.HazardBatted)); Assert.AreEqual(100f, f.Hp);
        }

        [Test]
        public void TheHallMonitorChargesIntoTheYearbooksAndIsDizzy([Values(true, false)] bool left)
        {
            // Right in front of the books, where a player would lure it.
            var r = At(MonitorFight, left ? 151.3f : 160.7f, 3.6f); r.Body().Invuln = 9999;
            var e = Attacking(r, EnemyKind.HallMonitor, MoveId.BossCharge, left ? 156.5f : 155.5f, 3.6f);
            for (var t = 0; t < 110 && e.State == FighterState.Attack; t++) r.Tick();
            Assert.IsTrue(e.Dizzy); Assert.AreEqual(e.Def.BonkTicks, e.TiredFor); Assert.AreEqual(1, r.Count(SimEventType.Bonked));
        }

        [Test]
        public void WhenTheHallMonitorGetsAngryTheSpringsPopUpAndAHeartDropsOnTheBooks()
        {
            var r = At(MonitorFight, 156f, 1f); var stage = r.Sim.Stage; var e = Foe(r, EnemyKind.HallMonitor, 161f, 2f);
            foreach (var p in stage.Pads) Assert.AreEqual(!p.Late, stage.PadIsUp(p)); Assert.AreEqual(0, stage.Pickups.Count);
            e.Hp = e.MaxHp * 0.4f; r.Tick(2);
            foreach (var p in stage.Pads) Assert.IsTrue(stage.PadIsUp(p)); Assert.AreEqual(1, stage.Pickups.Count);
            var heart = stage.Pickups[0].Pos; Assert.AreEqual(3.3f, heart.Y, 0.001f, "on top of the books");
            r.Sim.Fighters.Remove(e); r.HurtHero(0, 50); Put(r, r.Body(), 151.5f, heart.Z); r.Press(Btn.Jump, -1); for (var t = 0; t < 90; t++) r.Press(Btn.None, r.Body().Pos.X > heart.X ? -1 : 0);
            Assert.AreEqual(85f, r.Body().Hp, "a jump gets it");
        }

        [Test]
        public void TheWholeBossFightEndsWithItsHelpersAndNothingInTheAir()
        {
            var r = Before(MonitorFight, 153f, 2f); Fighter Boss() => r.Sim.Fighters.Find(f => f.Def != null && f.Def.Kind == EnemyKind.HallMonitor);
            for (var t = 0; t < 1200; t++) { r.Body().Invuln = 9; r.Tick(); if (Boss() != null && t == 100) Boss().Hp = Boss().MaxHp * 0.4f; }
            Assert.IsTrue(r.Sim.Fighters.Exists(f => f.Helper && f.Alive && f.Def.Hover > 0f), "a swooper came to help"); Assert.IsTrue(Boss().Enraged);
            HazardRules.Roll(HazardKind.TennisBall, 2f, r.Sim); r.Sim.Hurt(Boss(), r.Body(), 1e9f); r.Tick();
            Assert.AreEqual(0, r.Sim.Hazards.Count); Assert.IsFalse(r.Sim.Fighters.Exists(f => !f.IsHero && f.Alive));
            r.Tick(80); Assert.AreEqual(GamePhase.Results, r.Sim.Phase);
        }

        // ---- What comes rolling by ----

        /// <summary>Stands still at one spot of a fight while something rolls by in the same lane. Jumps this long after it set off, and maybe again in the air.</summary>
        private static Rig RollBy(HazardKind kind, int fight, float x, float z, int jumpAt, bool block = false, bool twice = false)
        {
            var r = At(fight, x, z); HazardRules.Roll(kind, z, r.Sim); var h = r.Sim.Hazards[0]; if (block) r.Press(Btn.Guard);
            for (var t = 0; t < 400 && r.Sim.Hazards.Count > 0 && h.Pos.X > x - 2f; t++) { r.Cmd[0] = block ? new PlayerCommand(0, 0, Btn.None, Btn.Guard) : new PlayerCommand(0, 0, t == jumpAt || twice && t == jumpAt + 14 ? Btn.Jump : Btn.None); r.Tick(); }
            return r;
        }

        [TestCase(HazardKind.FeltEraser, 0)]
        [TestCase(HazardKind.TennisBall, StampedeFight)]
        [TestCase(HazardKind.Apple, StampedeFight)]
        public void OneJumpFromStandingClearsWhateverRollsBy(HazardKind kind, int fight)
        {
            var c = DefaultContent.Create(); var a = c.Levels[Hall].Arenas[fight]; var speed = c.Hazard(kind).Speed; var bad = "";
            foreach (var z in new HashSet<float>(Array.ConvertAll(Array.FindAll(a.Cues, q => q.Kind == kind), q => q.Z)))
            for (var x = a.LockX - 6.5f; x <= a.LockX + 6.5f; x += 0.5f)
            {
                Assert.Less(RollBy(kind, fight, x, z, -1).Body().Hp, 100f, $"and it does hit at {x}");
                Assert.AreEqual(100f, RollBy(kind, fight, x, z, -1, true).Body().Hp, "a block stops it");
                // Right below a step it comes down from above, too high for a single jump. There a second one in the air does it.
                var foot = a.LockX == 131f && (x >= 134f && x < 136f || x >= 137f && x < 139f);
                var arrives = (int)((a.LockX + 12f - x) / speed * 60f); var good = 0;
                for (var at = arrives - 40; at < arrives; at += 2) if (RollBy(kind, fight, x, z, at, false, foot).Body().Hp >= 100f) good += 2;
                if (good < 8) bad += $"{x}:{good} ";
            }
            Assert.AreEqual("", bad, "too few ticks to jump in time");
        }

        [Test]
        public void WhatRollsDownTheStepsFallsInsteadOfJumping([Values(HazardKind.TennisBall, HazardKind.Apple)] HazardKind kind)
        {
            var r = At(StampedeFight, 126f, 5.5f); HazardRules.Roll(kind, 1.1f, r.Sim); var h = r.Sim.Hazards[0]; var rest = h.Def.Height; var air = 0;
            Assert.AreEqual(2f + rest, h.Pos.Y, 0.001f);
            while (h.Pos.X > 132f)
            {
                r.Tick(); Assert.That(h.PrevPos.Y - h.Pos.Y, Is.InRange(0f, 0.13f), "at " + h.Pos.X);
                if (h.Pos.Y > r.Sim.Stage.Terrain.Base(h.Pos.X) + rest + 0.01f) air++;
            }
            Assert.AreEqual(rest, h.Pos.Y, 0.001f); Assert.That(air, Is.InRange(25, 40), "down two steps");
        }

        [Test]
        public void NothingRollsOnOnceTheFightIsWon([Values(0, StampedeFight)] int fight)
        {
            var r = Before(fight, DefaultContent.Create().Levels[Hall].Arenas[fight].LockX - 4f, 2f); var seen = new HashSet<HazardKind>();
            for (var t = 0; t < 800; t++) { r.Body().Invuln = 9; r.Tick(); foreach (var h in r.Sim.Hazards) seen.Add(h.Kind); }
            foreach (var c in r.Sim.Stage.Arena.Cues) Assert.IsTrue(seen.Contains(c.Kind));
            for (var t = 0; t < 600 && r.Sim.Stage.Locked; t++)
            {
                if (r.Sim.Hazards.Count == 0) HazardRules.Roll(HazardKind.TennisBall, 2f, r.Sim);
                foreach (var f in r.Sim.Fighters) if (!f.IsHero && f.Alive) r.Sim.Hurt(f, null, 1e9f);
                r.Body().Invuln = 9; r.Tick();
            }
            Assert.AreEqual(0, r.Sim.Hazards.Count); Assert.AreEqual(StagePhase.Travel, r.Sim.Stage.Phase); r.Tick(600); Assert.AreEqual(0, r.Sim.Hazards.Count);
        }

        // ---- The place ----

        [Test]
        public void TheWetFloorIsSlippery()
        {
            float SlidesOn(float z)
            {
                var r = At(FountainFight, 115f, z); while (r.Body().Pos.X < 118f) r.Press(Btn.None, 1);
                var x = r.Body().Pos.X; r.Tick(15); return r.Body().Pos.X - x;
            }
            Assert.Greater(SlidesOn(2.5f), 0.6f); Assert.Less(SlidesOn(0.6f), 0.01f, "but not beside the puddle");
        }

        [Test]
        public void WhatBreaksGivesItsHeartOrFillsTheBlueBar([Values(0, 1, 2)] int level)
        {
            var r = new Rig(1, false, 1, c => c.Levels[0] = DefaultContent.Create().Levels[level]); int hearts = 0, others = 0;
            foreach (var b in r.Sim.Stage.Terrain.Blocks)
            {
                if (b.Def.Hits == 0) continue;
                var was = r.Sim.Stage.Pickups.Count; r.Slot().Meter = 0f; for (var i = 0; i < b.Def.Hits; i++) { Assert.IsFalse(b.Broken); r.Sim.Stage.HitBlock(b, r.Body()); }
                Assert.IsTrue(b.Broken); Assert.AreEqual(b.Def.Heart ? 1 : 0, r.Sim.Stage.Pickups.Count - was); Assert.AreEqual(!b.Def.Heart, r.Slot().Meter > 0f);
                if (b.Def.Heart) { hearts++; var p = r.Sim.Stage.Pickups[was].Pos; Assert.AreEqual(r.Sim.Stage.Terrain.Base(p.X), p.Y, 0.001f, "it lies on the floor"); } else others++;
            }
            Assert.AreEqual(2, hearts); if (level < 2) Assert.Greater(others, 0); // Both boxes of the cafeteria have a heart in them.
        }

        // ---- How hard it is ----

        /// <summary>What a single player who only mashes loses in each of the seven fights, on average.</summary>
        internal static float[] Hurt(int level)
        {
            const int runs = 5; var hurt = new float[7]; var cmd = new PlayerCommand[4];
            for (uint seed = 1; seed <= runs; seed++)
            {
                var sim = new GameSim(DefaultContent.Create(), DefaultContent.Heroes(), seed, false, firstLevel: level); sim.Join(0); sim.Begin();
                for (var t = 0; t < 60 * 60 * 12 && sim.Phase != GamePhase.Results; t++)
                {
                    cmd[0] = Bots.OnlyMash(sim, sim.Slots[0], t); var fight = Math.Min(6, sim.Stage.ArenaIndex); sim.Tick(cmd);
                    foreach (var e in sim.Events) if (e.Type == SimEventType.Hit && e.Id == 1) hurt[fight] += e.Value / runs;
                }
                Assert.AreEqual(GamePhase.Results, sim.Phase, $"seed {seed}: stuck in {sim.Stage.Phase} fight {sim.Stage.ArenaIndex}");
            }
            TestContext.WriteLine($"level {level + 1}: " + string.Join(", ", Array.ConvertAll(hurt, h => h.ToString("0"))));
            return hurt;
        }

        /// <summary>It begins about as hard as the middle of the classroom and ends harder. Nothing on the way is a gift or a wall.</summary>
        [Test]
        public void TheHallwayIsHarderThanTheClassroom()
        {
            var desk = Hurt(0); var hall = Hurt(Hall);
            Assert.Greater(hall[0] + hall[1] + hall[2], (desk[0] + desk[1] + desk[2]) * 1.1f, "no warming up again");
            Assert.Greater(hall[3] + hall[4] + hall[5], (hall[0] + hall[1] + hall[2]) * 1.3f, "and then it rises");
            Assert.Greater(hall[MonitorFight], desk[6] * 1.1f); Assert.Greater(hall[MonitorFight], hall[TrollFight] * 1.2f, "the boss is the hardest of them all");
            foreach (var h in hall) Assert.That(h, Is.InRange(25f, 280f));
        }
    }
}
