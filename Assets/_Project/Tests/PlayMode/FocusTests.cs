using System.Collections;
using System.Reflection;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Leaves the game window with keys held down and comes back. The system does not tell a window about keys let
    /// go of elsewhere, so the keyboard here remembers them as still down, and says so when it is asked to sync.
    /// </summary>
    public class FocusTests
    {
        private InputSettings.BackgroundBehavior _background;
        private InputSettings.EditorInputBehaviorInPlayMode _gameView;
        private GameRunner _runner;
        private Keyboard _keys;
        /// <summary>What the system believes is held down.</summary>
        private KeyboardState _system;
        private GameSim Sim => _runner.Sim;
        private Fighter Hero => Sim.Slots[0].Body;

        [UnitySetUp]
        public IEnumerator Load()
        {
            // The settings the real game runs with. The other tests replace them.
            _background = InputSystem.settings.backgroundBehavior; _gameView = InputSystem.settings.editorInputBehaviorInPlayMode;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.ResetAndDisableNonBackgroundDevices;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.PointersAndKeyboardsRespectGameViewFocus;
            _system = new KeyboardState();
            Listen(true);
            Focus(true);
            yield return SceneManager.LoadSceneAsync("Game", LoadSceneMode.Single);
            yield return null;
            _runner = Object.FindFirstObjectByType<GameRunner>();
            _keys = InputSystem.AddDevice<Keyboard>(); _keys.MakeCurrent(); yield return null;
            yield return Tap(Key.Space);
            Assert.IsTrue(Sim.Slots[0].Occupied, "joined");
            Sim.Begin();
            yield return new WaitForSeconds(1.2f);
        }

        [UnityTearDown]
        public IEnumerator Unload()
        {
            Listen(false);
            if (_keys != null && _keys.added) InputSystem.RemoveDevice(_keys);
            InputSystem.settings.backgroundBehavior = _background; InputSystem.settings.editorInputBehaviorInPlayMode = _gameView;
            yield return null;
        }

        private unsafe void Listen(bool on)
        {
            if (on) InputSystem.onDeviceCommand += Answer; else InputSystem.onDeviceCommand -= Answer;
        }

        private unsafe long? Answer(InputDevice device, InputDeviceCommand* command)
        {
            if (device != _keys) return null;
            if (command->type == RequestResetCommand.Type) { _system = new KeyboardState(); return InputDeviceCommand.GenericSuccess; }
            if (command->type != RequestSyncCommand.Type) return null;
            InputSystem.QueueStateEvent(_keys, _system);
            return InputDeviceCommand.GenericSuccess;
        }

        /// <summary>Tells the Input System what the window tells it. There is no public way to do this in this version.</summary>
        private static void Focus(bool on)
        {
            const BindingFlags any = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
            var type = typeof(InputSystem).Assembly.GetType("UnityEngine.InputSystem.LowLevel.NativeInputRuntime");
            object runtime = null;
            foreach (var f in type.GetFields(any)) if (f.IsStatic && f.FieldType == type) runtime = f.GetValue(null);
            Assert.IsNotNull(runtime, "the Input System has changed inside");
            type.GetMethod("OnFocusChanged", any).Invoke(runtime, new object[] { on });
        }

        private void Press(Key key, bool down = true) { _system.Set(key, down); InputSystem.QueueStateEvent(_keys, _system); }

        private IEnumerator Tap(Key key)
        {
            Press(key); yield return null; yield return null;
            Press(key, false); yield return null; yield return null;
        }

        /// <summary>Lets go of everything while away, which the system never hears about.</summary>
        private static IEnumerator GoAwayAndComeBack()
        {
            Focus(false); yield return new WaitForSeconds(0.3f);
            Focus(true); yield return new WaitForSeconds(0.2f);
        }

        [UnityTest]
        public IEnumerator AShieldHeldWhileLeavingTheWindowDoesNotStick()
        {
            Press(Key.LeftShift); yield return new WaitForSeconds(0.2f);
            Assert.AreEqual(FighterState.Block, Hero.State, "blocking before leaving");

            Focus(false); yield return new WaitForSeconds(0.5f);
            Assert.AreEqual(FighterState.Free, Hero.State, "leaving lets go of the shield");
            Focus(true);
            for (var end = Time.realtimeSinceStartup + 0.3f; Time.realtimeSinceStartup < end;)
            {
                yield return null;
                Assert.AreEqual(FighterState.Free, Hero.State, "nobody is holding the shield any more, not even for a moment");
            }

            Press(Key.F); yield return new WaitForSeconds(0.1f);
            Assert.AreEqual(FighterState.Attack, Hero.State, "the first attack works");
            Press(Key.F, false); yield return new WaitForSeconds(0.8f);

            Press(Key.LeftShift); yield return new WaitForSeconds(0.2f);
            Assert.AreEqual(FighterState.Block, Hero.State, "the first press of the shield works too");
            Press(Key.LeftShift, false); yield return new WaitForSeconds(0.4f);
            Assert.AreEqual(FighterState.Free, Hero.State, "and it lets go");
        }

        [UnityTest]
        public IEnumerator AHeroWalkingWhileLeavingTheWindowStops()
        {
            Press(Key.D); yield return new WaitForSeconds(0.2f);
            yield return GoAwayAndComeBack();
            var x = Hero.Pos.X; yield return new WaitForSeconds(0.3f);
            Assert.AreEqual(x, Hero.Pos.X, 0.01f, "nobody is holding the key any more");
            Press(Key.D); yield return new WaitForSeconds(0.3f);
            Assert.Greater(Hero.Pos.X, x + 0.1f, "and it walks again at the first press");
            Press(Key.D, false); yield return null;
        }
    }
}
