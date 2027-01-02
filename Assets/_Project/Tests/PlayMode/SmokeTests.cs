using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Config;
using PencilCase.Game.Sound;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Plays the real scene with virtual controllers. Set PCF_SHOTS to a folder to also save screenshots, and
    /// PCF_SOUND to save a recording of the whole stage.
    /// </summary>
    public class SmokeTests
    {
        private readonly List<InputDevice> _devices = new List<InputDevice>();
        private readonly List<InputDevice> _real = new List<InputDevice>();
        private GameRunner _runner;
        private GameSim Sim => _runner.Sim;
        /// <summary>In front of the name of every picture, so that the levels do not overwrite each other's.</summary>
        private string _prefix = "";

        [UnitySetUp]
        public IEnumerator Load()
        {
            // The test runner window may not have focus; virtual pads must work anyway.
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            // Whoever types on this computer meanwhile must not join the test.
            foreach (var d in InputSystem.devices) if (d.native && d.enabled) { InputSystem.DisableDevice(d); _real.Add(d); }
            yield return SceneManager.LoadSceneAsync("Game", LoadSceneMode.Single);
            yield return null;
            _runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); _prefix = "";
            Assert.IsNotNull(Sim, "the game did not start");
        }

        [UnityTearDown]
        public IEnumerator Unload()
        {
            foreach (var d in _devices) if (d.added) InputSystem.RemoveDevice(d);
            _devices.Clear();
            foreach (var d in _real) if (d.added) InputSystem.EnableDevice(d);
            _real.Clear();
            AudioListener.volume = 0f; // A recording that failed halfway must not leave the sound on.
            yield return null;
        }

        private Gamepad Pad() { var p = InputSystem.AddDevice<Gamepad>(); _devices.Add(p); return p; }
        private Keyboard Keys() { var k = InputSystem.AddDevice<Keyboard>(); _devices.Add(k); k.MakeCurrent(); return k; }

        private static void Send(Gamepad p, Vector2 stick, params GamepadButton[] buttons)
        {
            var s = new GamepadState { leftStick = stick };
            foreach (var b in buttons) s = s.WithButton(b);
            InputSystem.QueueStateEvent(p, s);
        }

        private static IEnumerator Tap(Gamepad p, GamepadButton b, Vector2 stick = default)
        {
            Send(p, stick, b); yield return null; yield return null;
            Send(p, stick); yield return null; yield return null;
        }

        private static IEnumerator Push(Gamepad p, Vector2 stick)
        {
            Send(p, stick); yield return new WaitForSeconds(0.1f);
            Send(p, Vector2.zero); yield return new WaitForSeconds(0.1f);
        }

        private static IEnumerator Tap(Keyboard k, params Key[] keys)
        {
            InputSystem.QueueStateEvent(k, new KeyboardState(keys)); yield return null; yield return null;
            InputSystem.QueueStateEvent(k, new KeyboardState()); yield return null; yield return null;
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
        public IEnumerator FourPadsJoinPlayAndLeave()
        {
            Assert.AreEqual(GamePhase.Title, Sim.Phase);
            var pads = new[] { Pad(), Pad(), Pad(), Pad() };
            yield return new WaitForSeconds(3.1f);
            Pictures.Shot("1-title"); Pictures.Shot("1-title-macbook", 1512, 982);
            yield return Tap(pads[1], GamepadButton.North);
            Assert.AreEqual(GamePhase.Title, Sim.Phase, "looking at How to Play must not start the game");
            yield return new WaitForSeconds(0.2f); Pictures.Shot("1-how-to-play");
            yield return Tap(pads[1], GamepadButton.North);
            for (var i = 0; i < 4; i++)
            {
                yield return Tap(pads[i], GamepadButton.South);
                Assert.IsTrue(Sim.Slots[i].Occupied, "pad " + i + " joins");
                Assert.AreEqual(i, Sim.Slots[i].HeroIndex);
                if (i == 0) { yield return new WaitForSeconds(0.9f); Pictures.Shot("1-select-one"); }
            }
            Assert.AreEqual(GamePhase.Select, Sim.Phase);
            Assert.IsFalse(Sim.Slots[0].Ready || Sim.Slots[3].Ready, "the join press must not also choose");

            // The stick looks around, one hero per push. The first two trade.
            yield return Push(pads[1], Vector2.left); yield return Push(pads[0], Vector2.down);
            Assert.AreEqual(0, Sim.Slots[1].HeroIndex); Assert.AreEqual(1, Sim.Slots[0].HeroIndex);
            yield return new WaitForSeconds(0.5f); Pictures.Shot("1-select-four");
            yield return Tap(pads[0], GamepadButton.South); Assert.IsTrue(Sim.Slots[0].Ready);
            yield return Push(pads[2], Vector2.left); Assert.AreEqual(0, Sim.Slots[2].HeroIndex, "steps over the one that is taken");
            yield return Tap(pads[1], GamepadButton.South);
            Assert.IsTrue(Sim.Slots[1].Ready); Assert.AreEqual(2, Sim.Slots[2].HeroIndex, "moves on when somebody takes it");
            yield return new WaitForSeconds(0.6f); Pictures.Shot("1-select-taken");
            yield return Tap(pads[2], GamepadButton.South);
            Assert.IsTrue(Sim.Slots[2].Ready);
            yield return Tap(pads[2], GamepadButton.East); Assert.IsFalse(Sim.Slots[2].Ready, "B changes your mind");
            yield return Tap(pads[2], GamepadButton.South); yield return Tap(pads[3], GamepadButton.South);
            Assert.AreEqual(GamePhase.Select, Sim.Phase, "waits for one more press");
            yield return new WaitForSeconds(0.8f);
            Pictures.Shot("1-select-ready"); Pictures.Shot("1-select-ready-macbook", 1512, 982);
            yield return Tap(pads[3], GamepadButton.South);
            Assert.AreEqual(GamePhase.Playing, Sim.Phase);
            yield return new WaitForSeconds(0.2f); Pictures.Shot("1-start");
            yield return new WaitForSeconds(1.5f);
            for (var i = 0; i < 4; i++) Assert.IsFalse(Sim.Slots[i].Body.Airborne, "the join press must not jump");
            Pictures.Shot("2-four-players");
            Pictures.Shot("2-four-players-macbook", 1512, 982);

            var x = Sim.Slots[2].Body.Pos.X;
            Send(pads[2], Vector2.left); yield return new WaitForSeconds(0.3f); Send(pads[2], Vector2.zero);
            Assert.Less(Sim.Slots[2].Body.Pos.X, x, "each pad moves its own hero");

            yield return Tap(pads[1], GamepadButton.LeftShoulder);
            Assert.AreEqual(0, Sim.Slots[1].HeroIndex, "nobody is free to swap to");
            yield return new WaitForSeconds(0.1f); Pictures.Shot("2-swap-refused");

            Send(pads[0], Vector2.zero, GamepadButton.East); Send(pads[1], Vector2.zero, GamepadButton.East);
            yield return new WaitForSeconds(0.3f);
            Assert.AreEqual(FighterState.Block, Sim.Slots[0].Body.State);
            Pictures.Shot("2-block");
            Send(pads[0], Vector2.zero); Send(pads[1], Vector2.zero);

            Send(pads[3], Vector2.zero, GamepadButton.Start);
            yield return Until(() => !Sim.Slots[3].Occupied, 4, "holding Menu leaves");
            Send(pads[3], Vector2.zero); yield return null; yield return null;
            yield return Tap(pads[1], GamepadButton.LeftShoulder);
            Assert.AreEqual(3, Sim.Slots[1].HeroIndex, "LB swaps to the hero who is free now");
            yield return Tap(pads[3], GamepadButton.South);
            Assert.IsTrue(Sim.Slots[3].Occupied, "and the same pad can come back");
            Assert.AreEqual(0, Sim.Slots[3].HeroIndex, "as the hero nobody has");

            foreach (var p in pads) Send(p, Vector2.zero, GamepadButton.Start);
            yield return Until(() => Sim.Phase == GamePhase.Title, 5, "everyone leaving goes back to the title");
            foreach (var p in pads) Send(p, Vector2.zero);
            yield return null; yield return null;
            yield return Tap(pads[2], GamepadButton.South);
            Assert.AreEqual(GamePhase.Select, Sim.Phase, "and it can be started again");
            yield return Tap(pads[2], GamepadButton.East);
            Assert.AreEqual(GamePhase.Title, Sim.Phase, "B goes back");
        }

        [UnityTest]
        public IEnumerator TwoPeopleShareOneKeyboard()
        {
            var k = Keys(); yield return null;
            yield return Tap(k, Key.Space);
            yield return Tap(k, Key.Period);
            Assert.AreEqual(2, Sim.OccupiedCount);
            yield return Tap(k, Key.DownArrow); yield return Tap(k, Key.DownArrow);
            Assert.AreEqual(3, Sim.Slots[1].HeroIndex); Assert.AreEqual(0, Sim.Slots[0].HeroIndex);
            yield return Tap(k, Key.Space); yield return new WaitForSeconds(0.8f); Pictures.Shot("1-select-keyboard");
            yield return Tap(k, Key.Period); yield return new WaitForSeconds(0.7f); Pictures.Shot("1-select-two-ready");
            yield return Tap(k, Key.Period);
            Assert.AreEqual(GamePhase.Playing, Sim.Phase);
            yield return new WaitForSeconds(1.2f);
            float a = Sim.Slots[0].Body.Pos.X, b = Sim.Slots[1].Body.Pos.X;
            InputSystem.QueueStateEvent(k, new KeyboardState(Key.A, Key.RightArrow));
            yield return new WaitForSeconds(0.3f);
            Assert.Less(Sim.Slots[0].Body.Pos.X, a);
            Assert.Greater(Sim.Slots[1].Body.Pos.X, b);
            InputSystem.QueueStateEvent(k, new KeyboardState(Key.H));
            yield return new WaitForSeconds(0.1f);
            Assert.AreEqual(FighterState.Block, Sim.Slots[0].Body.State);
            Assert.AreNotEqual(FighterState.Block, Sim.Slots[1].Body.State);
            InputSystem.QueueStateEvent(k, new KeyboardState());
        }

        [UnityTest]
        public IEnumerator ALostPadKeepsItsSeatForAnotherPad()
        {
            var one = Pad(); var two = Pad(); yield return null;
            yield return Tap(one, GamepadButton.South); yield return Tap(two, GamepadButton.South); Sim.Begin();
            InputSystem.RemoveDevice(one); yield return null; yield return null;
            Assert.IsTrue(Sim.Slots[0].Occupied && Sim.Slots[0].Away, "seat kept");
            Pictures.Shot("3-controller-lost");
            var spare = Pad(); yield return null;
            yield return Tap(spare, GamepadButton.South);
            Assert.IsFalse(Sim.Slots[0].Away, "spare pad takes the waiting seat");
            Assert.AreEqual(2, Sim.OccupiedCount);
            yield return new WaitForSeconds(1f);
            var x = Sim.Slots[0].Body.Pos.X;
            Send(spare, Vector2.right); yield return new WaitForSeconds(0.3f);
            Assert.Greater(Sim.Slots[0].Body.Pos.X, x);

            // The original pad comes back on a new seat, not on top of someone else.
            InputSystem.AddDevice(one); yield return null; yield return null;
            Assert.AreEqual(2, Sim.OccupiedCount);
        }

        [UnityTest]
        public IEnumerator APadFallingAsleepWhilePausedMakesNoSound()
        {
            var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
            var pad = Pad(); yield return null;
            yield return Tap(pad, GamepadButton.South); Sim.Begin(); yield return new WaitForSeconds(0.2f);
            Send(pad, Vector2.zero, GamepadButton.Start); yield return new WaitForSeconds(0.1f); Send(pad, Vector2.zero);
            yield return Until(() => sound.Count(Cue.Pause) == 1, 1, "pausing is heard");
            yield return new WaitForSeconds(0.25f);
            var hud = GameObject.Find("HUD").transform;
            Assert.IsTrue(hud.Find("Pause Menu/Card").gameObject.activeSelf, "compact pause menu is shown");
            Assert.IsFalse(hud.Find("Card").gameObject.activeSelf, "controls table is hidden by default");
            Pictures.Shot("3-paused"); Pictures.Shot("3-paused-macbook", 1512, 982);
            InputSystem.RemoveDevice(pad); yield return new WaitForSeconds(0.2f);
            Assert.AreEqual(PauseReason.AllControllersLost, Sim.Paused);
            Pictures.Shot("3-all-controllers-lost");
            var spare = Pad(); yield return null;
            yield return Tap(spare, GamepadButton.South); yield return new WaitForSeconds(0.2f);
            Assert.AreEqual(PauseReason.Player, Sim.Paused);
            Assert.AreEqual(1, sound.Count(Cue.Pause), "still paused, so nothing to hear");
            Send(spare, Vector2.zero, GamepadButton.Start); yield return new WaitForSeconds(0.1f); Send(spare, Vector2.zero);
            yield return Until(() => sound.Count(Cue.Pause) == 2, 1, "carrying on is heard");
        }

        [UnityTest]
        public IEnumerator PauseMenuOpensControlsResumesAndExitsToTitle()
        {
            var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
            var pad = Pad(); yield return null;
            yield return Tap(pad, GamepadButton.South); Sim.Begin(); yield return new WaitForSeconds(1.2f);
            var hud = GameObject.Find("HUD").transform;

            yield return Tap(pad, GamepadButton.Start); yield return new WaitForSeconds(0.25f);
            Assert.AreEqual(PauseReason.Player, Sim.Paused);
            Assert.AreEqual(PauseItem.Resume, Sim.PauseSelection);
            Assert.IsTrue(hud.Find("Pause Menu/Card").gameObject.activeSelf);
            Assert.IsFalse(hud.Find("Card").gameObject.activeSelf);

            yield return Push(pad, Vector2.down);
            Assert.AreEqual(PauseItem.Controls, Sim.PauseSelection);
            Assert.Greater(sound.Count(Cue.Swap), 0);
            yield return Tap(pad, GamepadButton.South); yield return new WaitForSeconds(0.15f);
            Assert.IsTrue(Sim.PauseControls);
            Assert.IsFalse(hud.Find("Pause Menu/Card").gameObject.activeSelf);
            Assert.IsTrue(hud.Find("Card").gameObject.activeSelf);
            Pictures.Shot("3-paused-controls");

            yield return Tap(pad, GamepadButton.East); yield return new WaitForSeconds(0.15f);
            Assert.IsFalse(Sim.PauseControls);
            Assert.IsTrue(hud.Find("Pause Menu/Card").gameObject.activeSelf);
            Assert.IsFalse(hud.Find("Card").gameObject.activeSelf);

            yield return Push(pad, Vector2.up);
            Assert.AreEqual(PauseItem.Resume, Sim.PauseSelection);
            yield return Tap(pad, GamepadButton.South); yield return new WaitForSeconds(0.15f);
            Assert.AreEqual(PauseReason.None, Sim.Paused);
            Assert.IsFalse(Sim.Slots[0].Body.Airborne, "resuming must not jump");

            yield return Tap(pad, GamepadButton.Start); yield return new WaitForSeconds(0.25f);
            yield return Push(pad, Vector2.down); yield return Push(pad, Vector2.down);
            Assert.AreEqual(PauseItem.Exit, Sim.PauseSelection);
            yield return new WaitForSeconds(0.15f); Pictures.Shot("3-paused-exit");
            yield return Tap(pad, GamepadButton.South); yield return new WaitForSeconds(0.15f);
            Assert.AreEqual(GamePhase.Title, Sim.Phase);
            Assert.AreEqual(0, Sim.OccupiedCount);
            yield return Tap(pad, GamepadButton.South);
            Assert.AreEqual(GamePhase.Select, Sim.Phase, "can start again right after exiting");
        }

        [UnityTest]
        public IEnumerator EveryDeviceMovesDiagonallyAndTurnsWhileMashing()
        {
            var k = Keys(); var pad = Pad(); yield return null;
            yield return Tap(k, Key.Space); yield return Tap(k, Key.Period); yield return Tap(pad, GamepadButton.South); Sim.Begin();
            yield return new WaitForSeconds(1.2f);
            var ways = new (string, int, Action, Action)[]
            {
                ("WASD", 0, () => InputSystem.QueueStateEvent(k, new KeyboardState(Key.W, Key.A)), () => InputSystem.QueueStateEvent(k, new KeyboardState())),
                ("arrows", 1, () => InputSystem.QueueStateEvent(k, new KeyboardState(Key.UpArrow, Key.LeftArrow)), () => InputSystem.QueueStateEvent(k, new KeyboardState())),
                ("stick", 2, () => Send(pad, new Vector2(-0.7f, 0.7f)), () => Send(pad, Vector2.zero)),
                ("d-pad", 2, () => Send(pad, Vector2.zero, GamepadButton.DpadUp, GamepadButton.DpadLeft), () => Send(pad, Vector2.zero)),
            };
            foreach (var (name, slot, press, release) in ways)
            {
                foreach (var s in Sim.Slots) { s.Body.Pos = new Vec3(s.Index * 2f - 5f, s.Body.Ground, 1.5f); s.Body.PrevPos = s.Body.Pos; }
                var from = Sim.Slots[slot].Body.Pos;
                press(); yield return new WaitForSeconds(0.3f); release(); yield return null;
                var to = Sim.Slots[slot].Body.Pos;
                Debug.Log($"DIAG {name}: dx {to.X - from.X:0.00} dz {to.Z - from.Z:0.00}");
                Assert.Less(to.X, from.X - 0.4f, name + " left"); Assert.Greater(to.Z, from.Z + 0.4f, name + " up");
            }

            // Mash right, then hold left and keep mashing.
            for (var i = 0; i < 24; i++) { InputSystem.QueueStateEvent(k, i % 6 < 3 ? new KeyboardState(Key.D, Key.F) : new KeyboardState(Key.D)); yield return null; }
            var body = Sim.Slots[0].Body; Assert.AreEqual(1, body.Facing);
            var began = Time.realtimeSinceStartup;
            for (var i = 0; body.Facing > 0 && i < 200; i++) { InputSystem.QueueStateEvent(k, i % 6 < 3 ? new KeyboardState(Key.A, Key.F) : new KeyboardState(Key.A)); yield return null; }
            Debug.Log($"DIAG turn took {Time.realtimeSinceStartup - began:0.000}s");
            Assert.Less(Time.realtimeSinceStartup - began, 0.1f, "turning while mashing must feel instant");
            InputSystem.QueueStateEvent(k, new KeyboardState());
        }

#if UNITY_EDITOR
        [UnityTest]
        public IEnumerator InspectorEditsReachTheRunningGame()
        {
            var config = UnityEditor.AssetDatabase.LoadAssetAtPath<PencilCase.Game.Config.GameConfig>("Assets/_Project/Config/GameConfig.asset");
            var so = new UnityEditor.SerializedObject(config);
            var p = so.FindProperty("content.Tuning.RunSpeed"); var before = p.floatValue;
            try
            {
                p.floatValue = 9.5f; so.ApplyModifiedPropertiesWithoutUndo();
                yield return null;
                Assert.AreEqual(9.5f, Sim.Tuning.RunSpeed);
            }
            finally { p.floatValue = before; so.ApplyModifiedPropertiesWithoutUndo(); }
        }
#endif

        [UnityTest]
        public IEnumerator AnEarlySpecialShakesOnlyThatPlayersBar()
        {
            var a = Pad(); var b = Pad();
            yield return Tap(a, GamepadButton.South);
            yield return Tap(b, GamepadButton.South);
            Sim.Begin();
            yield return Until(() => Sim.Slots[1].Occupied && !Sim.Slots[0].Body.Airborne && Sim.Slots[0].Body.State == FighterState.Free, 5f, "both heroes land");
            var bar = (RectTransform)GameObject.Find("HUD").transform.Find("P1/Filled/Super");
            var other = (RectTransform)GameObject.Find("HUD").transform.Find("P2/Filled/Super");
            Assert.AreEqual(0f, bar.anchoredPosition.x);
            var hud = GameObject.Find("HUD").transform;
            Assert.IsTrue(hud.Find("P3/Empty").gameObject.activeSelf, "the next seat invites somebody");
            Assert.IsFalse(hud.Find("P4/Empty").gameObject.activeSelf, "and only that one"); Assert.IsFalse(hud.Find("P1/Empty").gameObject.activeSelf);
            Send(a, default, GamepadButton.North);
            float swing = 0f, otherSwing = 0f; var end = Time.realtimeSinceStartup + 0.3f; var shot = false;
            while (Time.realtimeSinceStartup < end)
            {
                yield return null;
                swing = Mathf.Max(swing, Mathf.Abs(bar.anchoredPosition.x));
                otherSwing = Mathf.Max(otherSwing, Mathf.Abs(other.anchoredPosition.x));
                if (!shot && swing > 4f) { shot = true; Pictures.Shot("early-special"); }
                Assert.AreNotEqual(FighterState.Attack, Sim.Slots[0].Body.State);
                Assert.AreNotEqual(FighterState.Ultimate, Sim.Slots[0].Body.State);
            }
            Assert.Greater(swing, 3f, "the bar shakes");
            Assert.AreEqual(1, UnityEngine.Object.FindFirstObjectByType<SoundView>().Count(Cue.NotReady), "one press, one sound");
            Assert.AreEqual(0f, otherSwing, "the friend's bar stays still");
            yield return new WaitForSecondsRealtime(0.4f);
            Assert.AreEqual(0f, bar.anchoredPosition.x, "and settles");
        }

        [UnityTest, Timeout(300000)]
        public IEnumerator TwoPlayersCanFightThroughTheWholeStage()
        {
            var recorder = SoundRecorder.Attach(); var tunes = new HashSet<Tune>();
            var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
            var pads = new[] { Pad(), Pad() }; yield return null;
            if (recorder != null) yield return new WaitForSeconds(4f); // Some of the title tune.
            else _runner.Speed = 5f; // It is a long level. A recording needs the real speed.
            foreach (var p in pads) yield return Tap(p, GamepadButton.South);
            Sim.Begin();
            yield return PlayToTheEnd(pads, tunes, sound);
            _runner.Speed = 1f;
            yield return new WaitForSeconds(3.2f);
            Pictures.Shot("9-results");
            yield return Until(() => sound.Playing == Tune.Results, 5, "the title tune returns after the fanfare");
            if (recorder != null) { yield return new WaitForSeconds(3f); recorder.Save("stage"); }

            CollectionAssert.IsSupersetOf(tunes, new[] { Tune.Stage, Tune.Boss, Tune.Victory });
            foreach (var cue in new[] { Cue.Swing, Cue.SwingBig, Cue.HitLight, Cue.HitHeavy, Cue.Ko, Cue.Thud, Cue.WaveStart, Cue.WaveClear, Cue.Go, Cue.BossAppear, Cue.BossWindup })
                Assert.Greater(sound.Count(cue), 0, cue + " was never heard");
            var heard = "SOUND";
            foreach (Cue cue in Enum.GetValues(typeof(Cue))) heard += $" {cue} {sound.Count(cue)}";
            Debug.Log(heard);

            // Everybody goes on together, and nobody has to join again.
            Assert.AreEqual(0, Sim.LevelIndex);
            var heroes = new[] { Sim.Slots[0].HeroIndex, Sim.Slots[1].HeroIndex };
            foreach (var p in pads) Send(p, Vector2.zero);
            yield return null; yield return null;
            yield return OverTheMap(pads[1], 1);
            CollectionAssert.AreEqual(heroes, new[] { Sim.Slots[0].HeroIndex, Sim.Slots[1].HeroIndex });
            yield return new WaitForSeconds(1.6f);
            Assert.AreEqual(2, Sim.OccupiedCount); Assert.IsTrue(Sim.Slots[0].Standing && Sim.Slots[1].Standing);
            Pictures.Shot("level2-0-start");
        }

        [UnityTest, Timeout(300000)]
        public IEnumerator TwoPlayersCanFightThroughLevelTwo()
        {
            var tunes = new HashSet<Tune>(); var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
            var k = Keys(); var pads = new[] { Pad(), Pad() }; yield return null;
            foreach (var p in pads) yield return Tap(p, GamepadButton.South);
            Sim.Begin();
            yield return Tap(pads[1], GamepadButton.LeftShoulder);
            var hero = Sim.Slots[1].HeroIndex;
            yield return Tap(k, Key.F3);
            Assert.AreEqual(1, Sim.LevelIndex, "F3 jumps ahead"); Assert.AreEqual(2, Sim.OccupiedCount); Assert.AreEqual(hero, Sim.Slots[1].HeroIndex);
            yield return Tap(k, Key.F2); Assert.IsTrue(Sim.Training);
            yield return Tap(k, Key.F2); Assert.IsFalse(Sim.Training); Assert.AreEqual(1, Sim.LevelIndex, "and the training room leads back to it");
            _prefix = "level2-"; _runner.Speed = 5f;
            yield return PlayToTheEnd(pads, tunes, sound);
            _runner.Speed = 1f;
            yield return new WaitForSeconds(3.2f);
            Pictures.Shot("level2-9-results");
            CollectionAssert.IsSupersetOf(tunes, new[] { Tune.Stage, Tune.Boss, Tune.Victory });
            foreach (var p in pads) Send(p, Vector2.zero);
            yield return null; yield return null;
            yield return OverTheMap(pads[0], 2);
            yield return new WaitForSeconds(1.6f); Pictures.Shot("level3-0-start");
        }

        [UnityTest, Timeout(300000)]
        public IEnumerator TwoPlayersCanFightThroughLevelThree()
        {
            var tunes = new HashSet<Tune>(); var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>();
            var k = Keys(); var pads = new[] { Pad(), Pad() }; yield return null;
            foreach (var p in pads) yield return Tap(p, GamepadButton.South);
            Sim.Begin(); yield return null;
            yield return Tap(k, Key.F3); yield return Tap(k, Key.F3);
            Assert.AreEqual(2, Sim.LevelIndex, "F3 twice"); Assert.AreEqual(2, Sim.OccupiedCount);
            _prefix = "level3-"; _runner.Speed = 5f;
            yield return PlayToTheEnd(pads, tunes, sound);
            _runner.Speed = 1f;
            yield return new WaitForSeconds(3.2f);
            Pictures.Shot("level3-9-results");
            CollectionAssert.IsSupersetOf(tunes, new[] { Tune.Stage, Tune.Boss, Tune.Victory });
            foreach (var cue in new[] { Cue.Hiss, Cue.Squish, Cue.Cloche }) Assert.Greater(sound.Count(cue), 0, cue + " was never heard");
            foreach (var p in pads) Send(p, Vector2.zero);
            yield return null; yield return null;
            yield return OverTheMap(pads[0], 0); // F3 skipped the first two, so they are still to be won.
        }

        /// <summary>Any button after the scores, and A on the map once it has told its news. The map already looks at the next level.</summary>
        private IEnumerator OverTheMap(Gamepad pad, int next)
        {
            yield return Tap(pad, GamepadButton.South);
            Assert.AreEqual(GamePhase.Map, Sim.Phase); Assert.AreEqual(next, Sim.MapLevel);
            yield return Until(() => Sim.CanPick, 8, "the map is ready");
            yield return Tap(pad, GamepadButton.South);
            Assert.IsTrue(Sim.MapPicked);
            yield return Until(() => Sim.Phase == GamePhase.Playing, 4, "the level begins");
            Assert.AreEqual(next, Sim.LevelIndex);
        }

        private IEnumerator PlayToTheEnd(Gamepad[] pads, HashSet<Tune> tunes, SoundView sound)
        {
            var shots = new HashSet<string>();
            var end = Time.realtimeSinceStartup + 280f; var frame = 0;
            while (Sim.Phase != GamePhase.Results)
            {
                Assert.Less(Time.realtimeSinceStartup, end, $"stuck in {Sim.Phase} {Sim.Stage.Phase} arena {Sim.Stage.ArenaIndex}");
                frame++;
                for (var i = 0; i < 2; i++) Drive(pads[i], Sim.Slots[i], frame + i * 3);
                Snap(shots);
                tunes.Add(sound.Playing);
                yield return null;
            }
            Assert.AreEqual(2, Sim.Results.Count);
        }

        private void Drive(Gamepad pad, PlayerSlot s, int frame)
        {
            Fighter best = null; var bestD = float.MaxValue;
            foreach (var e in Sim.Fighters)
            {
                if (e.IsHero || !e.Alive) continue;
                var d = Mathf.Abs(e.Pos.X - s.Body.Pos.X) + Mathf.Abs(e.Pos.Z - s.Body.Pos.Z);
                if (d < bestD) { bestD = d; best = e; }
            }
            var stick = Vector2.right;
            // Anything in the way gets jumped, like a player would.
            if (s.Body.Bumped && frame % 16 < 8) { Send(pad, stick, GamepadButton.South); return; }
            if (best != null)
            {
                float dx = best.Pos.X - s.Body.Pos.X, dz = best.Pos.Z - s.Body.Pos.Z;
                stick = new Vector2(Mathf.Abs(dx) > 1f ? Mathf.Sign(dx) : Mathf.Sign(dx) * 0.4f, Mathf.Abs(dz) > 0.3f ? Mathf.Sign(dz) : 0f);
            }
            var press = frame % 12 < 6;
            if (press && s.Meter >= 100f) Send(pad, stick, GamepadButton.North);
            else if (press) Send(pad, stick, GamepadButton.West);
            else Send(pad, stick);
        }

        private void Snap(HashSet<string> done)
        {
            void Once(string name, bool when) { if (when && done.Add(name)) Pictures.Shot(_prefix + name); }
            var hit = false; var boss = false; var bossWarn = false;
            foreach (var f in Sim.Fighters)
            {
                hit |= !f.IsHero && f.State == FighterState.Launched && f.Pos.Y > f.Ground + 0.45f;
                if (f.Def == null || f.Def.Rank != EnemyRank.Boss) continue;
                boss = true; bossWarn |= f.Telegraphing && f.MoveTime > 35f;
            }
            // Every fight a moment after it starts, and every stretch between them.
            var arena = Sim.Stage.ArenaIndex + 1; var foes = 0; foreach (var f in Sim.Fighters) if (!f.IsHero && !f.Entering) foes++;
            Once($"level-{arena}-fight-{Sim.Stage.WaveIndex + 1}", Sim.Stage.Phase == StagePhase.Fighting && foes >= 2);
            Once($"level-{arena}-boss", boss && arena == 7);
            if (Sim.Stage.Phase == StagePhase.Travel) Once($"level-x{Mathf.FloorToInt(Sim.Stage.CameraX / 7f) * 7:000}", true);
            foreach (var h in Sim.Hazards) Once("hazard-" + h.Kind, h.Age > 20 && Mathf.Abs(h.Pos.X - Sim.Stage.CameraX) < 6f);
            foreach (var h in Sim.Hazards) Once("warning-" + h.Kind, h.Pos.X > Sim.Stage.CameraX + Sim.Tuning.HalfWidth + 1f && Mathf.Repeat(Time.time * 5f, 1f) < 0.5f);
            foreach (var f in Sim.Fighters)
            {
                if (f.IsHero) continue;
                Once("tired-" + f.Def.Kind, f.State == FighterState.Tired && f.StateTicks > 15);
                Once("move-" + (f.Move != null ? f.Move.Id.ToString() : ""), f.Move != null && f.MoveTime > f.Move.Hits[0].From);
                Once("roar", f.State == FighterState.Roar && f.StateTicks > 25);
            }
            Once("4-launch", hit);
            Once("5-go", Sim.Stage.ShowGo && Sim.PhaseTicks % 60 == 20);
            Once("6-boss-warning", boss && bossWarn);
            Once("7-ultimate", Sim.Slots[0].Body.UltimateFired && Sim.Slots[0].Body.State == FighterState.Ultimate);
            Once("8-downed", Sim.Slots[0].Vital == Vital.Downed || Sim.Slots[1].Vital == Vital.Downed);
        }
    }
}
