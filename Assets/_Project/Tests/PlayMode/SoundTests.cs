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
            var crate = Array.FindIndex(Sim.Content.Stage.Blocks, b => b.Hits > 0);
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
                (Cue.Splat, () => Hazard(SimEventType.HazardLanded, HazardKind.Chalk))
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
