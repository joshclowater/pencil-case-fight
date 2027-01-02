using System.Collections;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UI;

namespace PencilCase.PlayTests
{
    /// <summary>The map between two levels, in every state it can be in. With PCF_SHOTS set to a folder it saves a picture of each.</summary>
    public class MapPictures
    {
        private GameRunner _runner;
        private GameSim Sim => _runner.Sim;
        private static readonly PlayerCommand[] Nothing = new PlayerCommand[GameSim.MaxPlayers];

        private IEnumerator Open(int players, int level = 0)
        {
            yield return SceneManager.LoadSceneAsync("Game");
            yield return null;
            _runner = Object.FindFirstObjectByType<GameRunner>();
            Screen(1920, 1080);
            for (var i = 0; i < players; i++) Sim.Join(i, i);
            Sim.Begin();
            if (level > 0) _runner.GoTo(level);
            yield return null;
        }

        private static object Call(GameSim sim, string what, params object[] with) => typeof(GameSim).GetMethod(what, System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(sim, with);

        /// <summary>As if the level had been won and somebody had pressed a button at the scores.</summary>
        private void WinThis() { Call(Sim, "Win"); Call(Sim, "ToMap"); }

        private Camera _screen;

        /// <summary>A screen of this size, whatever the size of the window the test runs in, so that the map is laid out for the picture that is taken.</summary>
        private void Screen(int w, int h)
        {
            if (_screen == null) { _screen = new GameObject("Screen").AddComponent<Camera>(); _screen.cullingMask = 0; _screen.depth = -50; }
            if (_screen.targetTexture == null || _screen.targetTexture.width != w || _screen.targetTexture.height != h) _screen.targetTexture = new RenderTexture(w, h, 24);
            var canvas = GameObject.Find("HUD").GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = _screen;
        }

        private IEnumerator Shot(string name, int w = 1920, int h = 1080)
        {
            if (string.IsNullOrEmpty(System.Environment.GetEnvironmentVariable("PCF_SHOTS"))) yield break;
            Screen(w, h); if (w != 1920) { yield return null; yield return null; }
            Pictures.Shot(name, w, h); Screen(1920, 1080);
        }

        private IEnumerator Ready() { var end = Time.realtimeSinceStartup + 10f; while (!Sim.CanPick) { Assert.Less(Time.realtimeSinceStartup, end); yield return null; } }

        private IEnumerator PickAndBegin() { Call(Sim, "Map", new object[] { Press(0, Btn.Jump) }); var end = Time.realtimeSinceStartup + 10f; while (Sim.Phase != GamePhase.Playing) { Assert.Less(Time.realtimeSinceStartup, end); yield return null; } }

        private static PlayerCommand[] Press(int slot, Btn b, float x = 0f) { var c = new PlayerCommand[GameSim.MaxPlayers]; c[slot] = new PlayerCommand(x, 0f, b); return c; }

        private static Transform Map => GameObject.Find("HUD").transform.Find("Map");

        private static float Seen() => Map.Find("Board/World").GetComponent<RectTransform>().anchoredPosition.x;

        private static void NothingIsMissing()
        {
            foreach (var i in Map.GetComponentsInChildren<Image>()) if (i.enabled) Assert.IsNotNull(i.sprite, i.transform.parent.name + "/" + i.name + " has no picture");
            foreach (var t in Map.GetComponentsInChildren<Text>()) Assert.LessOrEqual(t.preferredWidth, Mathf.Max(t.rectTransform.rect.width, 1f) * (t.text.Contains("\n") ? 1f : 2f), t.text + " does not fit");
        }

        [UnityTest]
        public IEnumerator TheNewsIsToldStepByStep([Values(0, 1, 2)] int level)
        {
            yield return Open(level == 0 ? 2 : level == 1 ? 4 : 3);
            for (var l = 0; l < level; l++) { WinThis(); yield return Ready(); yield return PickAndBegin(); Assert.AreEqual(l + 1, Sim.LevelIndex); }
            WinThis();
            foreach (var at in new[] { 0.1f, 0.5f, 0.9f, 1.3f, 1.6f, 2.0f, 2.4f, 2.8f })
            {
                while (Sim.PhaseTicks < at * 60f) yield return null;
                yield return null; yield return Shot($"map{level + 1}-news-{at:0.0}");
            }
            yield return Ready(); yield return new WaitForSeconds(0.5f);
            yield return Shot($"map{level + 1}-ready"); yield return Shot($"map{level + 1}-macbook", 1512, 982); yield return Shot($"map{level + 1}-wide", 3440, 1440); NothingIsMissing();
            Assert.IsTrue(Map.gameObject.activeInHierarchy); Assert.IsTrue(Map.Find("Board/Play").gameObject.activeInHierarchy);
            if (level == 2)
            {
                Call(Sim, "Map", new object[] { Press(0, Btn.None) }); Call(Sim, "Map", new object[] { Press(0, Btn.None, 1f) }); Assert.AreEqual(2, Sim.MapLevel, "the sign blocks the way");
                yield return new WaitForSeconds(0.12f); yield return Shot("map-sign"); Assert.IsTrue(Map.Find("Board/World/Things/Coming Soon").gameObject.activeInHierarchy);
            }
            StringAssert.Contains(Sim.Content.Levels[Sim.MapLevel].Name, Map.Find("Board/Card/Name").GetComponent<Text>().text);
        }

        /// <summary>More levels than fit on a screen: the sheet gets longer, the view goes along it with the heroes, and the tower stays at the end.</summary>
        [UnityTest]
        public IEnumerator WithSixLevelsTheViewGoesAlongTheSheet()
        {
            yield return Open(4); var levels = _runner.Config.content.Levels;
            try
            {
                var six = new LevelDef[6];
                for (var i = 0; i < 6; i++) { var l = levels[i % 3]; six[i] = new LevelDef { Name = "Level number " + (i + 1), Place = "Place " + (i + 1), Goal = l.Goal, Stage = l.Stage, Arenas = l.Arenas, MapX = -590f + i * 525f, MapY = l.MapY }; }
                _runner.Config.content.Levels = six; yield return null;
                for (var l = 0; l < 2; l++) { WinThis(); yield return Ready(); yield return PickAndBegin(); }
                WinThis(); foreach (var at in new[] { 1.2f, 1.7f, 2.3f }) { while (Sim.PhaseTicks < at * 60f) yield return null; yield return null; yield return Shot($"map-six-{at:0.0}"); }
                yield return Ready(); yield return new WaitForSeconds(0.6f); Assert.AreEqual(3, Sim.MapLevel); yield return Shot("map-six-4");
                Assert.AreEqual(-985f, Seen(), 15f, "level 4 is in the middle"); Assert.Greater(Map.Find("Board/World/Tower").GetComponent<RectTransform>().anchoredPosition.x, six[5].MapX + 200f, "the tower comes after the last level");
                Call(Sim, "Map", new object[] { Press(0, Btn.None) }); Call(Sim, "Map", new object[] { Press(0, Btn.None, -1f) }); yield return new WaitForSeconds(0.9f);
                Assert.AreEqual(2, Sim.MapLevel); Assert.AreEqual(-460f, Seen(), 15f, "the view goes back with them"); yield return Shot("map-six-3");
                for (var l = 0; l < 3; l++) { if (l == 0) { Call(Sim, "Map", new object[] { Press(0, Btn.None) }); yield return new WaitForSeconds(0.3f); Call(Sim, "Map", new object[] { Press(0, Btn.None, 1f) }); } yield return Ready(); yield return PickAndBegin(); WinThis(); }
                yield return Ready(); yield return new WaitForSeconds(0.8f); Assert.AreEqual(5, Sim.MapLevel);
                for (var l = 0; l < 5; l++) { Call(Sim, "Map", new object[] { Press(0, Btn.None) }); yield return new WaitForSeconds(0.3f); Call(Sim, "Map", new object[] { Press(0, Btn.None, -1f) }); }
                yield return new WaitForSeconds(1.2f); Assert.AreEqual(0, Sim.MapLevel); Assert.AreEqual(0f, Seen(), 15f, "all the way to the beginning");
                for (var l = 0; l < 5; l++) { Call(Sim, "Map", new object[] { Press(0, Btn.None) }); yield return new WaitForSeconds(0.3f); Call(Sim, "Map", new object[] { Press(0, Btn.None, 1f) }); }
                yield return new WaitForSeconds(1.2f); Assert.AreEqual(5, Sim.MapLevel); Assert.AreEqual(-2035f, Seen(), 15f); yield return Shot("map-six-6");
            }
            finally { _runner.Config.content.Levels = levels; }
        }

        [UnityTest]
        public IEnumerator MovingAndPickingCanBeSeen()
        {
            yield return Open(2); WinThis(); yield return Ready(); yield return new WaitForSeconds(0.4f);
            Call(Sim, "Map", new object[] { Press(0, Btn.None) }); Call(Sim, "Map", new object[] { Press(0, Btn.None, -1f) }); Assert.AreEqual(0, Sim.MapLevel);
            yield return new WaitForSeconds(0.14f); yield return Shot("map-moving"); yield return new WaitForSeconds(0.9f); yield return Shot("map-again"); NothingIsMissing();
            StringAssert.Contains("back", Map.Find("Board/Card/Goal").GetComponent<Text>().text);
            Call(Sim, "Map", new object[] { Press(1, Btn.Jump) }); Assert.IsTrue(Sim.MapPicked);
            foreach (var at in new[] { 0.3f, 0.75f, 0.85f }) { while (Sim.MapPicked && Sim.MapGoing < at) yield return null; yield return null; yield return Shot($"map-go-{at:0.00}"); }
            var end = Time.realtimeSinceStartup + 5f; while (Sim.Phase != GamePhase.Playing) { Assert.Less(Time.realtimeSinceStartup, end); yield return null; }
            yield return null; yield return null; yield return Shot("map-begins-0"); yield return new WaitForSeconds(0.15f); yield return Shot("map-begins-1");
            yield return new WaitForSeconds(0.5f); Assert.IsFalse(Map.gameObject.activeSelf, "the map is gone once the level is there"); yield return Shot("map-begins-2");
        }

        [UnityTest]
        public IEnumerator ToTheHeroScreenAndBack()
        {
            yield return Open(3); WinThis(); yield return Ready();
            Call(Sim, "Map", new object[] { Press(0, Btn.Guard) }); Assert.AreEqual(GamePhase.Select, Sim.Phase);
            yield return new WaitForSeconds(1.2f); yield return Shot("map-heroes"); Assert.IsFalse(Map.gameObject.activeSelf);
            Sim.Begin(); Assert.AreEqual(GamePhase.Map, Sim.Phase); yield return Ready(); yield return new WaitForSeconds(0.8f); yield return Shot("map-back"); NothingIsMissing();
            Sim.Join(3, 3); yield return new WaitForSeconds(0.1f); Sim.SetAway(1, true); yield return new WaitForSeconds(0.5f); yield return Shot("map-joined");
            Assert.IsTrue(Map.Find("Board/World/P4").gameObject.activeInHierarchy, "whoever joins stands on the map too");
        }
    }
}
