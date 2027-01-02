using System.Collections;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Skips to the boss, beats it and looks at the scores, for every number of players. With PCF_SHOTS set to a folder it saves
    /// a picture of each.
    /// </summary>
    public class ResultsPictures
    {
        [UnityTest]
        public IEnumerator TheScoresFitEveryNumberOfPlayers([Values(1, 2, 3, 4)] int players) => Scores(0, players);

        [UnityTest]
        public IEnumerator TheScoresOfLevelTwoHaveTheirOwnHeading() => Scores(1, 3);

        [UnityTest]
        public IEnumerator TheScoresOfLevelThreeHaveTheirOwnHeading() => Scores(2, 2);

        private static IEnumerator Scores(int level, int players)
        {
            var label = level == 0 ? "results-" : "results-level" + (level + 1) + "-";
            yield return SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
            for (var i = 0; i < players; i++) sim.Join(i, i);
            sim.Begin();
            if (level > 0) { runner.GoTo(level); sim = runner.Sim; }
            yield return SkipToBoss(sim);
            yield return Beat(sim);
            foreach (var at in players == 4 ? new[] { 0.75f, 1.35f, 2.45f } : new float[0])
            {
                while (sim.PhaseTicks < at * 60f) yield return null;
                Pictures.Shot($"results-at-{at:0.00}");
            }
            while (sim.PhaseTicks < sim.Tuning.ResultsLockTicks + 20) yield return null;
            Pictures.Shot(label + players); Pictures.Shot($"{label}{players}-macbook", 1512, 982);
            Assert.AreEqual(new[] { "LevelOne", "LevelTwo", "LevelThree" }[level], GameObject.Find("HUD").transform.Find("Results/Page/Level").GetComponent<UnityEngine.UI.Image>().sprite.name);

            var hud = GameObject.Find("HUD").transform; var cards = 0;
            for (var i = 0; i < GameSim.MaxPlayers; i++)
            {
                var card = hud.Find("Results/Page/Card P" + (i + 1)).gameObject;
                if (!card.activeInHierarchy) continue;
                cards++;
                foreach (var image in card.GetComponentsInChildren<UnityEngine.UI.Image>()) Assert.IsNotNull(image.sprite, image.name + " has no picture");
            }
            Assert.AreEqual(players, cards, "one card for each player");
            Assert.IsFalse(hud.Find("P1").gameObject.activeInHierarchy, "the health bars make room");

            if (players == 4) { yield return OnAWideScreen((RectTransform)hud); yield break; }
            sim.Join(3, 3); yield return null; yield return null;
            StringAssert.Contains("P4", hud.Find("Results/Page/Late").GetComponent<UnityEngine.UI.Text>().text, "joining now is noticed");
            sim.Leave(0); yield return null; yield return null; // Leaving must not upset the card.
            Pictures.Shot($"{label}{players}-changed");
        }

        /// <summary>A very wide screen is less high, so everything has to shrink to stay in the picture.</summary>
        private static IEnumerator OnAWideScreen(RectTransform hud)
        {
            const int w = 2560, h = 1080;
            var canvas = hud.GetComponent<Canvas>(); var screen = new RenderTexture(w, h, 24);
            var cam = new GameObject("Wide Screen").AddComponent<Camera>(); cam.cullingMask = 0; cam.targetTexture = screen;
            canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = cam;
            yield return null; yield return null;
            var page = (RectTransform)hud.Find("Results/Page");
            Assert.AreEqual(1920f * h / w, hud.rect.height, 2f, "the canvas is as wide as the screen");
            Assert.LessOrEqual(page.rect.height * page.localScale.y, hud.rect.height + 1f);
            Pictures.Shot("results-4-wide", w, h);
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            Object.Destroy(cam.gameObject); Object.Destroy(screen);
        }

        private static IEnumerator SkipToBoss(GameSim sim)
        {
            var stage = sim.Stage; var last = sim.Level.Arenas.Length - 1;
            void Set(string name, object value) => typeof(StageDirector).GetProperty(name).SetValue(stage, value);
            var x = sim.Level.Arenas[last].LockX;
            Set(nameof(StageDirector.ArenaIndex), last); Set(nameof(StageDirector.CameraX), x); Set(nameof(StageDirector.PrevCameraX), x);
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) continue;
                var f = s.Body; f.Pos = new Vec3(x - 1f + s.Index * 1.6f, 0, 1.4f + s.Index % 2 * 1.6f);
                f.Ground = f.Pos.Y = stage.Terrain.Floor(f.Pos.X, f.Pos.Z); f.PrevPos = f.Pos;
            }
            var end = Time.realtimeSinceStartup + 20f;
            while (stage.Phase != StagePhase.Fighting)
            {
                Assert.Less(Time.realtimeSinceStartup, end, "the last arena never began");
                yield return null;
            }
        }

        /// <summary>Numbers like those after a real run. Nobody has done anything yet, because the test skipped the level.</summary>
        private static void Pretend(GameSim sim)
        {
            var stats = new[]
            {
                new PlayerStats { KOs = 41, Damage = 2360, Hits = 238, BestStreak = 27, Revives = 1, TeamHeals = 20 },
                new PlayerStats { KOs = 22, Damage = 1275, Hits = 164, BestStreak = 34, TeamHeals = 75 },
                new PlayerStats { KOs = 19, Damage = 1410, Hits = 97, BestStreak = 12, Revives = 4 },
                new PlayerStats { KOs = 9, Damage = 540, Hits = 71, BestStreak = 15 }
            };
            var team = new TeamStats { Ticks = 407 * 60 };
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) continue;
                s.Stats = stats[s.Index]; team.KOs += s.Stats.KOs; team.Hits += s.Stats.Hits; team.BestStreak = Mathf.Max(team.BestStreak, s.Stats.BestStreak);
            }
            sim.Team = team;
        }

        private static IEnumerator Beat(GameSim sim)
        {
            var end = Time.realtimeSinceStartup + 40f;
            while (sim.Stage.Phase != StagePhase.Cleared)
            {
                Assert.Less(Time.realtimeSinceStartup, end, $"stuck in {sim.Stage.Phase}");
                for (var i = sim.Fighters.Count - 1; i >= 0; i--)
                    if (!sim.Fighters[i].IsHero && sim.Fighters[i].Alive && sim.Fighters[i].EnterTicks <= 0) sim.Hurt(sim.Fighters[i], sim.Slots[0].Body, 9999f);
                yield return null;
            }
            Pretend(sim);
            while (sim.Phase != GamePhase.Results) yield return null;
        }
    }
}
