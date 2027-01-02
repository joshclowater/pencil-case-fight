using System;
using System.Collections;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Config;
using PencilCase.Game.Sound;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>Sounds and music in the real scene. Seats are taken directly, so no controllers are needed.</summary>
    public class SoundTests
    {
        private GameRunner _runner;
        private SoundView _sound;
        private GameSim Sim => _runner.Sim;

        [UnitySetUp]
        public IEnumerator Load()
        {
            yield return SceneManager.LoadSceneAsync("Game", LoadSceneMode.Single);
            yield return null;
            _runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            _sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
        }

        private static IEnumerator Until(Func<bool> done, float seconds, string what)
        {
            var end = Time.realtimeSinceStartup + seconds;
            while (!done())
            {
                if (Time.realtimeSinceStartup > end) Assert.Fail("timed out: " + what);
                yield return null;
            }
        }

        [UnityTest]
        public IEnumerator EverySoundAndTuneIsFilledIn()
        {
            var set = _runner.Config.sound;
            foreach (Cue cue in Enum.GetValues(typeof(Cue)))
            {
                var s = set.Find(cue);
                Assert.IsNotNull(s, cue + " is missing from GameConfig");
                Assert.IsNotEmpty(s.clips, cue + " has no clips");
                foreach (var c in s.clips) Assert.IsNotNull(c, cue + " has an empty clip slot");
                Assert.AreEqual(1, Array.FindAll(set.cues, x => x.cue == cue).Length, cue + " is listed twice");
            }
            Assert.IsNotNull(set.titleMusic); Assert.IsNotNull(set.stageMusic); Assert.IsNotNull(set.bossMusic); Assert.IsNotNull(set.victoryMusic); Assert.IsNotNull(set.introMusic);
            foreach (var hero in _runner.Config.heroes) Assert.IsNotNull(hero.ultimateMusic, hero.displayName + " has no Ultimate music");
            yield break;
        }

        [UnityTest]
        public IEnumerator EachHeroHasItsOwnUltimateMusicAndTheStageTuneReturns()
        {
            var heroes = _runner.Config.heroes;
            for (var i = 0; i < heroes.Length; i++) Sim.Join(i, i);
            Sim.Begin();
            yield return Until(() => _sound.Playing == Tune.Stage, 1, "the stage tune starts");
            for (var i = 0; i < heroes.Length; i++)
            {
                Sim.Emit(SimEventType.UltimateStarted, Sim.Slots[i].Body, Sim.Slots[i].Body, 0);
                var theme = heroes[i].ultimateMusic;
                yield return Until(() => _sound.Soloing == theme, 1, heroes[i].displayName + "'s theme plays");
            }
            Assert.AreEqual(Tune.Stage, _sound.Playing, "the stage tune waits underneath");
            yield return Until(() => _sound.Soloing == null, 6, "and comes back");
        }

        [UnityTest]
        public IEnumerator MusicFollowsTheGame()
        {
            var set = _runner.Config.sound;
            Assert.AreEqual(Tune.Title, _sound.Playing);
            yield return Until(() => _sound.Count(Cue.Stamp) == 1, 3, "the logo landing is heard");
            Sim.Join(0);
            yield return Until(() => _sound.Count(Cue.Join) == 1, 1, "joining is heard"); // Frames can be shorter than a game tick.
            Assert.AreEqual(Tune.Title, _sound.Playing, "the title tune plays on while everyone chooses");
            Sim.Begin();
            yield return Until(() => _sound.Count(Cue.DropIn) == 1, 1, "the run starts");
            Assert.AreEqual(Tune.Stage, _sound.Playing);
            Assert.AreEqual(set.stageMusic, _sound.Music);
            Assert.AreEqual(1, _sound.Count(Cue.DropIn));
            yield return Until(() => _sound.Count(Cue.Land) > 0, 2, "the hero lands");
            Assert.AreEqual(0, _sound.Count(Cue.Jump), "dropping in is not a jump");

            var body = Sim.Slots[0].Body;
            body.Invuln = 0; Sim.Hurt(body, null, 9999f);
            yield return Until(() => _sound.Count(Cue.Oops) == 1, 1, "everyone falling is heard");
            Assert.AreEqual(0, _sound.Count(Cue.Downed), "one sad sound is enough");
            Sim.Leave(0);
        }

        [UnityTest]
        public IEnumerator AnEnemyWarnsBeforeItSwings()
        {
            Sim.Join(0);
            Sim.Begin();
            var body = Sim.Slots[0].Body;
            yield return Until(() => { body.Pos.X += 0.2f; return _sound.Count(Cue.Windup) > 0; }, 20, "a warning is heard");
            Assert.AreEqual(0, _sound.Count(Cue.HeroHurt), "and it comes before the hit");
        }

        [UnityTest]
        public IEnumerator EveryNewMomentHasItsOwnSound()
        {
            Sim.Join(0);
            Sim.Begin();
            yield return Until(() => _sound.Count(Cue.Land) > 0, 2, "the hero lands");
            var at = Sim.Slots[0].Body.Pos;
            var crate = Array.FindIndex(Sim.Level.Stage.Blocks, b => b.Hits > 0);
            void Hazard(SimEventType type, HazardKind kind) => Sim.Emit(type, 999, null, (float)kind, at);
            var moments = new (Cue, Action)[]
            {
                (Cue.Bonk, () => Sim.Emit(SimEventType.Bonked, 999, null, 0, at)),
                (Cue.Roar, () => Sim.Emit(SimEventType.BossEnraged, 999, null, 0, at)),
                (Cue.Boing, () => Sim.Emit(SimEventType.Bounced, 999, null, 0, at)),
                (Cue.Crack, () => Sim.Emit(SimEventType.BlockHit, 0, null, crate, at)),
                (Cue.Smash, () => Sim.Emit(SimEventType.BlockBroken, 0, null, crate, at)),
                (Cue.Throw, () => Hazard(SimEventType.HazardSpawned, HazardKind.Chalk)),
                (Cue.Whoosh, () => Hazard(SimEventType.HazardSpawned, HazardKind.PaperPlane)),
                (Cue.Roll, () => Hazard(SimEventType.HazardSpawned, HazardKind.Marker)),
                (Cue.Ink, () => Hazard(SimEventType.HazardSpawned, HazardKind.InkWave)),
                (Cue.Whistle, () => Hazard(SimEventType.HazardSpawned, HazardKind.WhistleWave)),
                (Cue.Slide, () => Hazard(SimEventType.HazardSpawned, HazardKind.FeltEraser)),
                (Cue.Tumble, () => Hazard(SimEventType.HazardSpawned, HazardKind.TennisBall)),
                (Cue.Page, () => Hazard(SimEventType.HazardBatted, HazardKind.DetentionSlip)),
                (Cue.Splat, () => Hazard(SimEventType.HazardLanded, HazardKind.Chalk)),
                (Cue.Squish, () => Hazard(SimEventType.HazardLanded, HazardKind.Meatball)),
                (Cue.Bat, () => Hazard(SimEventType.HazardReturned, HazardKind.Meatball)),
                (Cue.Sizzle, () => Hazard(SimEventType.HazardSpawned, HazardKind.SizzleWave))
            };
            foreach (var (cue, happen) in moments)
            {
                happen();
                yield return Until(() => _sound.Count(cue) == 1, 1, cue + " is heard");
            }

            Sim.Emit(SimEventType.Hit, 999, Sim.Slots[0].Body, 5f, at); Sim.Emit(SimEventType.Resisted, 999, Sim.Slots[0].Body, 5f, at);
            yield return Until(() => _sound.Count(Cue.Clank) == 1, 1, "a hit that is shrugged off is heard");
            Assert.AreEqual(0, _sound.Count(Cue.HitLight), "and does not sound like one that worked");
        }

        [UnityTest]
        public IEnumerator ACrowdOfHoppersDoesNotChatter()
        {
            Sim.Join(0);
            Sim.Begin();
            yield return Until(() => _sound.Count(Cue.Land) == 1, 2, "the hero lands");
            var hopper = Sim.Content.Enemy(EnemyKind.Hopper); var hero = Sim.Slots[0].Body.Pos;
            for (var i = 0; i < 6; i++)
            {
                var at = new Vec3(hero.X + 5f, hero.Y, 0.5f + i * 0.8f); at.Y = Sim.Stage.Terrain.Floor(at.X, at.Z);
                Sim.Fighters.Add(new Fighter { Id = Sim.NextId(), Def = hopper, BodyHalf = hopper.BodyHalf, Hp = 35, MaxHp = 35, Pos = at, PrevPos = at, Ground = at.Y, Cooldown = 9999 });
            }
            yield return new WaitForSecondsRealtime(3f);
            Assert.Greater(_sound.Count(Cue.Hop), 0, "hopping is heard");
            Assert.Less(_sound.Count(Cue.Hop), 10, "but only now and then");
            Assert.AreEqual(1, _sound.Count(Cue.Land), "and little hops land without a thud");
        }

        /// <summary>A flat, empty place of its own with a hero in it, so that nothing else in the scene is heard or gets in the way.</summary>
        private GameSim Quiet(params FanDef[] fans)
        {
            var content = DefaultContent.Create();
            var far = new ArenaDef { LockX = 100000f, Waves = content.Levels[0].Arenas[0].Waves };
            var ground = new[] { new GroundPoint { X = -20f, ZMax = 5.5f }, new GroundPoint { X = 100020f, ZMax = 5.5f } };
            content.Levels = new[] { new LevelDef { Arenas = new[] { far }, Stage = new StageDef { Ground = ground, Fans = fans } } };
            _runner.enabled = false;
            _sound = new GameObject("Quiet").AddComponent<SoundView>();
            _sound.Init(_runner.Config);
            var sim = new GameSim(content, DefaultContent.Heroes());
            sim.Join(0); sim.Begin();
            return sim;
        }

        private readonly PlayerCommand[] _nothing = new PlayerCommand[GameSim.MaxPlayers];

        /// <summary>One tick per frame, because the same sound twice in one frame counts as one.</summary>
        private IEnumerator Run(GameSim sim, int ticks)
        {
            for (var i = 0; i < ticks; i++) { sim.Tick(_nothing); _sound.OnTick(sim); yield return null; }
        }

        [UnityTest]
        public IEnumerator OnlyAMilkCartonSplashesWhenItBreaks()
        {
            var sim = Quiet(); sim.Level.Stage.Blocks = new[] { new BlockDef { Kind = BlockKind.FlashCards }, new BlockDef { Kind = BlockKind.MilkCarton } };
            for (var i = 0; i < 2; i++)
            {
                sim.Emit(SimEventType.BlockBroken, 0, null, i, sim.Slots[0].Body.Pos);
                yield return Run(sim, 1); yield return new WaitForSecondsRealtime(0.1f); // The same sound twice within a moment counts as one.
                Assert.AreEqual(i + 1, _sound.Count(Cue.Smash)); Assert.AreEqual(i, _sound.Count(Cue.Splat));
            }
        }

        private static Fighter Add(GameSim sim, EnemyKind kind, float dx, float dz = 0f)
        {
            var def = sim.Content.Enemy(kind); var hero = sim.Slots[0].Body.Pos;
            var at = new Vec3(hero.X + dx, def.Hover, hero.Z + dz);
            var f = new Fighter { Id = sim.NextId(), Def = def, BodyHalf = def.BodyHalf, Hp = def.MaxHp, MaxHp = def.MaxHp, Pos = at, PrevPos = at, Cooldown = 9999, Facing = -1 };
            sim.Fighters.Add(f);
            return f;
        }

        [UnityTest]
        public IEnumerator EverythingThatComesAlongIsHeard()
        {
            var sim = Quiet();
            yield return Run(sim, 60);
            int All() { var n = 0; foreach (Cue cue in Enum.GetValues(typeof(Cue))) n += _sound.Count(cue); return n; }
            foreach (HazardKind kind in Enum.GetValues(typeof(HazardKind)))
            {
                if (kind == HazardKind.None) continue;
                var before = All();
                sim.Emit(SimEventType.HazardSpawned, 999, null, (float)kind, sim.Slots[0].Body.Pos);
                yield return Run(sim, 1);
                Assert.AreEqual(before + 1, All(), kind + " makes one sound");
                yield return new WaitForSecondsRealtime(0.06f);
            }
            Assert.AreEqual(2, _sound.Count(Cue.Whoosh), "a detention slip flies like a paper plane");
        }

        [UnityTest]
        public IEnumerator WhatFliesIsQuietUntilItIsKnockedDown()
        {
            var sim = Quiet();
            yield return Run(sim, 60);
            var steps = _sound.Count(Cue.Land);
            var swoopers = new[] { Add(sim, EnemyKind.Swooper, 4f), Add(sim, EnemyKind.Swooper, -4f) };
            yield return Run(sim, 120);
            Assert.AreEqual(steps, _sound.Count(Cue.Land), "it never lands");
            Assert.AreEqual(0, _sound.Count(Cue.Hop) + _sound.Count(Cue.Jump) + _sound.Count(Cue.Thud), "or hops, or jumps, or falls");
            swoopers[0].Set(FighterState.Launched); swoopers[0].Vel = new Vec3(0f, 4f, 0f);
            yield return Run(sim, 90);
            Assert.AreEqual(1, _sound.Count(Cue.Thud), "until it is knocked down");
            Assert.AreEqual(steps, _sound.Count(Cue.Land));
        }

        [UnityTest]
        public IEnumerator TheHallwayEnemiesSoundLikeWhatTheyDo()
        {
            var sim = Quiet();
            yield return Run(sim, 60);

            var swooper = Add(sim, EnemyKind.Swooper, 4f);
            yield return Run(sim, 1); // Seen once before it starts, like in the game.
            swooper.Aim = sim.Slots[0].Body.Pos; swooper.StartMove(swooper.Def.Moves[0]);
            yield return Run(sim, 20);
            Assert.AreEqual(1, _sound.Count(Cue.Windup), "the swooper warns");
            Assert.AreEqual(0, _sound.Count(Cue.Flap));
            yield return Run(sim, 80);
            Assert.AreEqual(1, _sound.Count(Cue.Flap), "and dives on paper wings");
            sim.Fighters.Remove(swooper);

            var imp = Add(sim, EnemyKind.MagnetImp, 2f); var swings = _sound.Count(Cue.SwingBig);
            yield return Run(sim, 1);
            imp.StartMove(imp.Def.Moves[0]);
            yield return Run(sim, 30);
            Assert.AreEqual(1, _sound.Count(Cue.Magnet), "the imp starts to pull");
            Assert.AreEqual(swings, _sound.Count(Cue.SwingBig));
            yield return Run(sim, 60);
            Assert.AreEqual(1, _sound.Count(Cue.Magnet), "which is heard once");
            Assert.AreEqual(swings + 1, _sound.Count(Cue.SwingBig), "and then butts");
            sim.Fighters.Remove(imp);

            var monitor = Add(sim, EnemyKind.HallMonitor, 7f);
            yield return Run(sim, 1);
            monitor.StartMove(monitor.Def.Move(MoveId.WhistleSlam));
            yield return Run(sim, 30);
            Assert.AreEqual(1, _sound.Count(Cue.Whistle), "the Hall Monitor whistles");
            Assert.AreEqual(0, _sound.Count(Cue.BossSlam), "before he slams");
            yield return Run(sim, 50);
            Assert.AreEqual(1, _sound.Count(Cue.BossSlam));
            monitor.StartMove(monitor.Def.Move(MoveId.WhistleBlast));
            yield return Run(sim, 130);
            Assert.AreEqual(3, _sound.Count(Cue.Whistle), "and whistles once for each of the two rings");
        }

        [UnityTest]
        public IEnumerator MagnetsInSightAreHeardOnceAGust()
        {
            FanDef Magnet(float x, float force, int late = 0) =>
                new FanDef { Kind = FanKind.Magnet, X = x, Z = 6f, Reach = 0.1f, Mouth = 0.1f, Spread = 0.1f, Force = force, Late = late };
            var sim = Quiet(Magnet(-3f, -1f), Magnet(3f, -1f), Magnet(60f, 1f, 40), new FanDef { X = 2f, Z = 6f, Late = 20 });
            var cycle = sim.Tuning.FanCycle;
            yield return Run(sim, cycle * 3 + cycle / 2);
            Assert.AreEqual(3, _sound.Count(Cue.Magnet), "two together are one sound, and neither the one far away nor a desk fan makes any");
        }

        [UnityTest]
        public IEnumerator SteamHissesOnceAPuffAndJelloWobbles()
        {
            FanDef Vent(float x) => new FanDef { Kind = FanKind.Steam, X = x, Z = 1f, Mouth = 0.5f };
            var sim = Quiet(Vent(3f), Vent(5f), Vent(60f), new FanDef { Kind = FanKind.Conveyor, X = 50f, Reach = 5f }); var cycle = sim.Tuning.FanCycle;
            yield return Run(sim, cycle * 3 + cycle / 2);
            Assert.AreEqual(3, _sound.Count(Cue.Hiss), "two together are one sound, and a belt makes none"); Assert.AreEqual(0, _sound.Count(Cue.Magnet));
            sim.Level.Stage.Pads = new[] { new PadDef { X = 1f, Z = 1f }, new PadDef { Kind = PadKind.LimeJello, X = 6f, Z = 1f } }; sim.Stage.Restart(false);
            sim.Emit(SimEventType.Bounced, 999, null, 0, new Vec3(6f, 0f, 1f)); yield return Run(sim, 1);
            Assert.AreEqual(1, _sound.Count(Cue.Jiggle)); Assert.AreEqual(0, _sound.Count(Cue.Boing));
            sim.Emit(SimEventType.Bounced, 999, null, 0, new Vec3(1f, 0f, 1f)); yield return Run(sim, 1);
            Assert.AreEqual(1, _sound.Count(Cue.Boing), "an eraser still sounds like a spring");
        }

        [UnityTest]
        public IEnumerator ACrowdOfSoundsStaysSmall()
        {
            var cues = new CuePlayer(new GameObject("Crowd"), _runner.Config.sound);
            for (var i = 0; i < 50; i++) cues.Play(Cue.HitLight);
            Assert.AreEqual(1, cues.Count(Cue.HitLight), "the same moment makes one sound");
            var end = Time.realtimeSinceStartup + 1f;
            while (Time.realtimeSinceStartup < end)
            {
                foreach (Cue cue in Enum.GetValues(typeof(Cue))) cues.Play(cue);
                yield return null;
            }
            Assert.LessOrEqual(GameObject.Find("Crowd").GetComponents<AudioSource>().Length, 20);
        }
    }
}
