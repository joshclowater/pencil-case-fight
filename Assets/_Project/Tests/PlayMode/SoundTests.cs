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
            Assert.IsNotNull(set.titleMusic); Assert.IsNotNull(set.stageMusic); Assert.IsNotNull(set.bossMusic); Assert.IsNotNull(set.victoryMusic);
            foreach (var hero in _runner.Config.heroes) Assert.IsNotNull(hero.ultimateMusic, hero.displayName + " has no Ultimate music");
            yield break;
        }

        [UnityTest]
        public IEnumerator EachHeroHasItsOwnUltimateMusicAndTheStageTuneReturns()
        {
            var heroes = _runner.Config.heroes;
            for (var i = 0; i < heroes.Length; i++) Sim.Join(i, i);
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
            var body = Sim.Slots[0].Body;
            yield return Until(() => { body.Pos.X += 0.2f; return _sound.Count(Cue.Windup) > 0; }, 20, "a warning is heard");
            Assert.AreEqual(0, _sound.Count(Cue.HeroHurt), "and it comes before the hit");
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
