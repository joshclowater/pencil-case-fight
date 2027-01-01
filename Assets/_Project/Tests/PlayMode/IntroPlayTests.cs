using System;
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Sound;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>The opening scene with real controllers: skipping, pausing, joining halfway and going home. PCF_SHOTS saves what it looks like.</summary>
    public class IntroPlayTests
    {
        private readonly List<InputDevice> _devices = new List<InputDevice>();
        private GameRunner _runner; private SoundView _sound; private BeltView _belt;
        private GameSim Sim => _runner.Sim;

        [UnitySetUp]
        public IEnumerator Load()
        {
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            GameRunner.SkipIntro = false;
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            _runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); _sound = UnityEngine.Object.FindFirstObjectByType<SoundView>(); _belt = UnityEngine.Object.FindFirstObjectByType<BeltView>();
        }

        [UnityTearDown]
        public IEnumerator Unload()
        {
            GameRunner.SkipIntro = true;
            foreach (var d in _devices) if (d.added) InputSystem.RemoveDevice(d);
            _devices.Clear();
            yield return null;
        }

        private Gamepad Pad() { var p = InputSystem.AddDevice<Gamepad>(); _devices.Add(p); return p; }
        private static void Send(Gamepad p, params GamepadButton[] buttons) { var s = new GamepadState(); foreach (var b in buttons) s = s.WithButton(b); InputSystem.QueueStateEvent(p, s); }
        private static IEnumerator Tap(Gamepad p, GamepadButton b) { Send(p, b); yield return null; yield return null; Send(p); yield return null; yield return null; }

        /// <summary>Press start, take the first hero, and begin.</summary>
        private IEnumerator Start(Gamepad p)
        {
            yield return Tap(p, GamepadButton.South); Assert.AreEqual(GamePhase.Select, Sim.Phase);
            yield return Tap(p, GamepadButton.South); Assert.IsTrue(Sim.AllReady); yield return new WaitForSeconds(0.7f);
            yield return Tap(p, GamepadButton.South); Assert.AreEqual(GamePhase.Intro, Sim.Phase, "after the heroes comes the story");
        }

        private static IEnumerator Until(Func<bool> done, float seconds, string what)
        {
            var end = Time.realtimeSinceStartup + seconds;
            while (!done()) { if (Time.realtimeSinceStartup > end) Assert.Fail("timed out: " + what); yield return null; }
        }

        [UnityTest]
        public IEnumerator HoldingASkipsAndEverybodyStandsReady()
        {
            var a = Pad(); var b = Pad(); yield return null;
            yield return Start(a); Assert.IsFalse(Sim.SkipWanted, "the press that begins is not a wish to skip");
            yield return new WaitForSeconds(2f);
            Assert.AreEqual(Tune.Intro, _sound.Playing);
            yield return Tap(b, GamepadButton.South);
            Assert.AreEqual(2, Sim.OccupiedCount); Assert.AreEqual(GamePhase.Intro, Sim.Phase, "a friend can join without ending it");
            Send(b, GamepadButton.South); yield return new WaitForSeconds(0.6f);
            Assert.Greater(Sim.SkipHeld, 0.3f); Pictures.Shot("intro-skip");
            yield return Until(() => Sim.Phase == GamePhase.Playing, 2f, "holding skips");
            Assert.IsFalse(Sim.SawIntro);
            yield return null; yield return null;
            Assert.IsNotNull(GameObject.Find("Cameo Boss"), "whoever skipped still sees who has the pencil case"); // Right away, for it is gone in a moment.
            yield return new WaitForSeconds(0.1f); Pictures.Shot("intro-skipped");
            yield return new WaitForSeconds(0.5f); Send(b);
            for (var i = 0; i < 2; i++) { Assert.IsFalse(Sim.Slots[i].Body.Airborne, "nobody jumps"); Assert.AreEqual(PartyRules.StartSpots[i], Sim.Slots[i].Body.Pos.X, 0.05f); }
            Assert.AreEqual(Tune.Stage, _sound.Playing); Assert.IsNull(GameObject.Find("Opening Scene"), "nothing of the scene stays behind");
            Assert.AreEqual(Sim.Tuning.HalfWidth, _belt.HalfWidth);
        }

        [Test]
        public void ThePencilRattlesAndThenLiesFlat()
        {
            const float desk = 2f, flat = 0.0543f, length = 2.48f;
            var fall = new PencilFall(new Vector3(10.5f, 4.5f, 4.1f), new Vector3(0.99f, -0.12f, -0.07f).normalized, length, flat, desk, new Vector2(-0.9f, -0.5f));
            Assert.Greater(fall.Hits.Count, 4, "it does not land dead"); Assert.Less(fall.Hits[fall.Hits.Count - 1].hard, 0.35f, "and it calms down");
            for (var t = 0f; t < fall.Seconds + 0.5f; t += 1f / 60f)
            {
                var m = fall.At(t); Assert.Greater(m.Tip.y, desk - 0.01f, "through the desk at " + t); Assert.Greater((m.Tip + m.Way * length).y, desk + flat * 0.7f, "through the desk at " + t); Assert.AreEqual(1f, m.Way.magnitude, 0.01f);
            }
            Assert.AreEqual(0f, fall.End.Way.y, 0.0001f); Assert.AreEqual(desk + flat, fall.End.Tip.y, 0.0001f); Assert.AreEqual(0f, Mathf.Repeat(Mathf.Abs(fall.End.Roll) + 1f, 60f) - 1f, 0.1f, "on one of its sides");
        }

        [UnityTest]
        public IEnumerator TheKeyboardSeesItsOwnKey()
        {
            var k = InputSystem.AddDevice<Keyboard>(); _devices.Add(k); k.MakeCurrent(); yield return null;
            IEnumerator Press(params Key[] keys) { InputSystem.QueueStateEvent(k, new KeyboardState(keys)); yield return null; yield return null; }
            yield return Press(Key.Space); yield return Press(); Sim.Begin(); yield return null;
            Assert.AreEqual(GamePhase.Intro, Sim.Phase); yield return new WaitForSeconds(0.5f);
            Assert.IsNull(GameObject.Find("Skip"), "nothing is in the way until somebody presses something");
            yield return Press(Key.Space); yield return new WaitForSeconds(0.7f);
            Assert.AreEqual("Space", GameObject.Find("Skip/Dial/Key/Letter").GetComponent<UnityEngine.UI.Text>().text); Pictures.Shot("intro-skip-key");
            yield return Press(); yield return new WaitForSeconds(0.5f); Assert.AreEqual(GamePhase.Intro, Sim.Phase, "letting go keeps watching");
            yield return Until(() => GameObject.Find("Skip") == null, 5f, "the corner clears again");
        }

        [UnityTest]
        public IEnumerator PausingHoldsThePictureAndTheMusic()
        {
            var a = Pad(); yield return null;
            yield return Start(a); yield return new WaitForSeconds(1.5f);
            Send(a, GamepadButton.Start); yield return new WaitForSeconds(0.1f); Send(a); yield return new WaitForSeconds(0.2f);
            Assert.AreEqual(PauseReason.Player, Sim.Paused);
            var ticks = Sim.IntroTicks; Pictures.Shot("intro-paused");
            yield return new WaitForSeconds(0.6f);
            Assert.AreEqual(ticks, Sim.IntroTicks); Assert.IsFalse(MusicIsMoving(), "the music waits as well");
            Send(a, GamepadButton.Start); yield return new WaitForSeconds(0.1f); Send(a); yield return new WaitForSeconds(0.4f);
            Assert.Greater(Sim.IntroTicks, ticks); Assert.IsTrue(MusicIsMoving());
            Assert.AreEqual(Sim.IntroTicks / 60f, IntroMusic().time, 0.3f, "and goes on in step with the picture");
        }

        private AudioSource IntroMusic()
        {
            foreach (var s in _sound.GetComponents<AudioSource>()) if (s.clip != null && s.clip == _runner.Config.sound.introMusic) return s;
            return null;
        }
        private bool MusicIsMoving() => IntroMusic() != null && IntroMusic().isPlaying;

        [UnityTest]
        public IEnumerator LeavingGoesHomeAndItCanBeginAgain()
        {
            var a = Pad(); yield return null;
            for (var round = 0; round < 2; round++)
            {
                yield return Start(a);
                yield return new WaitForSeconds(0.5f);
                Send(a, GamepadButton.Start); yield return Until(() => Sim.Phase == GamePhase.Title, 4f, "holding Menu leaves"); Send(a); yield return null; yield return null;
                Assert.IsNull(GameObject.Find("Opening Scene"));
            }
        }

        [UnityTest, Timeout(120000)]
        public IEnumerator PlayingAloneOrAsFourEndsOnTheRightSpots([Values(1, 4)] int players)
        {
            for (var i = 0; i < players; i++) Sim.Join(i); Sim.Begin();
            Time.captureDeltaTime = 1f / 15f; _runner.FilmStep = 1f / 15f; var shot = false;
            try
            {
                for (var n = 0; Sim.Phase == GamePhase.Intro; n++)
                {
                    Assert.Less(n, 900);
                    if (!shot && Sim.IntroTicks > 2990) { shot = true; Pictures.Shot("intro-last-" + players); }
                    yield return null;
                }
                yield return null; Pictures.Shot("intro-first-" + players);
            }
            finally { Time.captureDeltaTime = 0f; }
            Assert.IsTrue(Sim.SawIntro);
            for (var i = 0; i < players; i++) { Assert.AreEqual(PartyRules.StartSpots[i], Sim.Slots[i].Body.Pos.X, 0.01f); Assert.AreEqual(FighterState.Free, Sim.Slots[i].Body.State); }
            Assert.IsNull(GameObject.Find("Cameo Boss"), "they have just seen it");
        }
    }
}
