using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Takes the photographs on the card of the map: the first thing one sees of every level, without anybody in it. Set PCF_MAP to the folder
    /// Assets/_Project/Art/Map and run it again after the beginning of a level has changed.
    /// </summary>
    public class MapPhotos
    {
        [UnityTest]
        public IEnumerator TheBeginningOfEveryLevel()
        {
            var dir = Environment.GetEnvironmentVariable("PCF_MAP");
            if (string.IsNullOrEmpty(dir)) Assert.Ignore("Only with PCF_MAP set to a folder.");
            yield return SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); runner.Sim.Join(0, 0); runner.Sim.Begin();
            for (var level = 0; level < runner.Config.content.Levels.Length; level++)
            {
                runner.enabled = true; runner.GoTo(level);
                var sim = runner.Sim; typeof(GameSim).GetProperty(nameof(GameSim.SawIntro)).SetValue(sim, true); // Or the boss runs through the picture with his treasure.
                yield return new WaitForSeconds(0.3f);
                Assert.AreEqual(level, sim.LevelIndex); runner.enabled = false; sim.Fighters.Clear();
                var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>(); belt.LookAt = 0f;
                for (var k = 0; k < 12; k++) { belt.Render(sim, 1f, true); yield return null; }
                File.WriteAllBytes(Path.Combine(dir, "Photo" + (level + 1) + ".jpg"), Pictures.Whole(1920, 1080, false).EncodeToJPG(88));
            }
        }
    }
}
