using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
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
    /// Plays the real scene with virtual controllers. Set PCF_SHOTS to a folder to also save screenshots.
    /// </summary>
    public class SmokeTests
    {
        private readonly List<InputDevice> _devices = new List<InputDevice>();
        private GameRunner _runner;
        private GameSim Sim => _runner.Sim;

        [UnitySetUp]
        public IEnumerator Load()
        {
            // The test runner window may not have focus; virtual pads must work anyway.
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            yield return SceneManager.LoadSceneAsync("Game", LoadSceneMode.Single);
            yield return null;
            _runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            Assert.IsNotNull(Sim, "the game did not start");
        }

        [UnityTearDown]
        public IEnumerator Unload()
        {
            foreach (var d in _devices) if (d.added) InputSystem.RemoveDevice(d);
            _devices.Clear();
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
            Shot("1-title");
            var pads = new[] { Pad(), Pad(), Pad(), Pad() };
            yield return null;
            for (var i = 0; i < 4; i++)
            {
                yield return Tap(pads[i], GamepadButton.South);
                Assert.IsTrue(Sim.Slots[i].Occupied, "pad " + i + " joins");
                Assert.AreEqual(i, Sim.Slots[i].HeroIndex);
            }
            yield return new WaitForSeconds(1.5f);
            for (var i = 0; i < 4; i++) Assert.AreEqual(0f, Sim.Slots[i].Body.Pos.Y, "the join press must not jump");
            Shot("2-four-players");
            Shot("2-four-players-macbook", 1512, 982);

            var x = Sim.Slots[2].Body.Pos.X;
            Send(pads[2], Vector2.left); yield return new WaitForSeconds(0.3f); Send(pads[2], Vector2.zero);
            Assert.Less(Sim.Slots[2].Body.Pos.X, x, "each pad moves its own hero");

            var hero = Sim.Slots[1].HeroIndex;
            yield return Tap(pads[1], GamepadButton.LeftShoulder);
            Assert.AreNotEqual(hero, Sim.Slots[1].HeroIndex, "LB swaps hero");

            Send(pads[3], Vector2.zero, GamepadButton.Start);
            yield return Until(() => !Sim.Slots[3].Occupied, 4, "holding Menu leaves");
            Send(pads[3], Vector2.zero); yield return null; yield return null;
            yield return Tap(pads[3], GamepadButton.South);
            Assert.IsTrue(Sim.Slots[3].Occupied, "and the same pad can come back");
        }

        [UnityTest]
        public IEnumerator TwoPeopleShareOneKeyboard()
        {
            var k = Keys(); yield return null;
            yield return Tap(k, Key.Space);
            yield return Tap(k, Key.Period);
            Assert.AreEqual(2, Sim.OccupiedCount);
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
            yield return Tap(one, GamepadButton.South); yield return Tap(two, GamepadButton.South);
            InputSystem.RemoveDevice(one); yield return null; yield return null;
            Assert.IsTrue(Sim.Slots[0].Occupied && Sim.Slots[0].Away, "seat kept");
            Shot("3-controller-lost");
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

        [UnityTest, Timeout(180000)]
        public IEnumerator TwoPlayersCanFightThroughTheWholeStage()
        {
            var pads = new[] { Pad(), Pad() }; yield return null;
            foreach (var p in pads) yield return Tap(p, GamepadButton.South);
            var shots = new HashSet<string>();
            var end = Time.realtimeSinceStartup + 170f; var frame = 0;
            while (Sim.Phase != GamePhase.Results)
            {
                Assert.Less(Time.realtimeSinceStartup, end, $"stuck in {Sim.Phase} {Sim.Stage.Phase} arena {Sim.Stage.ArenaIndex}");
                frame++;
                for (var i = 0; i < 2; i++) Drive(pads[i], Sim.Slots[i], frame + i * 3);
                Snap(shots);
                yield return null;
            }
            Assert.AreEqual(2, Sim.Results.Count);
            yield return new WaitForSeconds(3.2f);
            Shot("9-results");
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
            void Once(string name, bool when) { if (when && done.Add(name)) Shot(name); }
            var hit = false; var boss = false; var bossWarn = false;
            foreach (var f in Sim.Fighters)
            {
                hit |= !f.IsHero && f.State == FighterState.Launched && f.Pos.Y > 0.8f;
                if (f.Def == null || f.Def.Kind != EnemyKind.Boss) continue;
                boss = true; bossWarn |= f.Telegraphing && f.MoveTime > 35f;
            }
            Once("4-launch", hit);
            Once("5-go", Sim.Stage.ShowGo && Sim.PhaseTicks % 60 == 20);
            Once("6-boss-warning", boss && bossWarn);
            Once("7-ultimate", Sim.Slots[0].Body.UltimateFired && Sim.Slots[0].Body.State == FighterState.Ultimate);
            Once("8-downed", Sim.Slots[0].Vital == Vital.Downed || Sim.Slots[1].Vital == Vital.Downed);
        }

        /// <summary>Draws the camera and HUD into an image. Works without a visible game window.</summary>
        private void Shot(string name, int w = 1920, int h = 1080)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) return;
            Directory.CreateDirectory(dir);
            var cam = Camera.main; var canvas = UnityEngine.Object.FindFirstObjectByType<Canvas>();
            var rt = new RenderTexture(w, h, 24);
            canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = cam; canvas.planeDistance = 1f; canvas.sortingOrder = 32000;
            var size = cam.orthographicSize;
            cam.targetTexture = rt; cam.orthographicSize = 8f * h / w;
            Canvas.ForceUpdateCanvases();
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            RenderTexture.active = null; cam.targetTexture = null; cam.orthographicSize = size;
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            UnityEngine.Object.Destroy(rt); UnityEngine.Object.Destroy(tex);
        }
    }
}
