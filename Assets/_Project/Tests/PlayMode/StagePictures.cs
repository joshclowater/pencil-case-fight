using System;
using System.Collections;
using System.Collections.Generic;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Visits every part of the level without playing it, with heroes and enemies standing around, to compare the classroom with
    /// the mockups of the art direction. With PCF_SHOTS set to a folder it saves a picture of each. Nothing may be drawn with a stand-in.
    /// </summary>
    public class StagePictures
    {
        private static readonly float[] Stops = { 0f, 10f, 21f, 31f, 41f, 54f, 68f, 80f, 92f, 100f, 112f, 126f, 138f, 149f, 162f };

        [UnityTest]
        public IEnumerator EveryPartOfTheLevelIsBuilt()
        {
            var missing = new List<string>();
            void Listen(string text, string trace, LogType type) { if (text.StartsWith("There is nothing to draw") || type == LogType.Error || type == LogType.Exception) missing.Add(text); }
            Application.logMessageReceived += Listen;
            try
            {
                yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
                yield return null;
                var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
                yield return new WaitForSeconds(0.6f);
                Pictures.Shot("stage-title");
                for (var i = 0; i < 4; i++) sim.Join(i, i);
                sim.Begin();
                yield return new WaitForSeconds(1.2f);
                runner.enabled = false;
                var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>();
                var foes = new[] { EnemyKind.Grunt, EnemyKind.Hopper, EnemyKind.Brute, EnemyKind.Tosser, EnemyKind.Dasher, EnemyKind.Captain, EnemyKind.Boss };
                for (var n = 0; n < Stops.Length; n++)
                {
                    var x = Stops[n];
                    for (var i = 0; i < 4; i++) Stand(sim, sim.Slots[i].Body, x - 5.6f + i * 1.9f, i % 2 == 0 ? 1.4f : 3.2f, 1);
                    sim.Fighters.RemoveAll(f => !f.IsHero);
                    for (var i = 0; i < 2; i++)
                    {
                        var def = sim.Content.Enemy(n == Stops.Length - 1 && i == 1 ? EnemyKind.Boss : foes[(n + i * 3) % 6]);
                        var foe = new Fighter { Id = 500 + n * 2 + i, Def = def, BodyHalf = def.BodyHalf, Hp = 50, MaxHp = 100 };
                        Stand(sim, foe, x + 2.4f + i * 2.9f, i == 0 ? 1.1f : 3.6f, -1);
                        sim.Fighters.Add(foe);
                    }
                    belt.LookAt = x;
                    // A few frames, for arms and tails to settle.
                    for (var k = 0; k < 12; k++) { belt.Render(sim, 1f, true); yield return null; }
                    Pictures.Shot($"stage-{x:000}");
                }
            }
            finally { Application.logMessageReceived -= Listen; }
            Assert.IsEmpty(missing, string.Join("\n", missing));
        }

        /// <summary>Obstacles are real things: they stay solid, whoever is behind them, and none may hide anybody completely.</summary>
        [UnityTest]
        public IEnumerator ObstaclesStaySolidInFrontOfAHero()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
            sim.Join(0, 0); sim.Begin();
            yield return new WaitForSeconds(1.2f);
            runner.enabled = false;
            var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>(); var ground = sim.Stage.Terrain; var hero = sim.Slots[0].Body;
            var colors = new MaterialPropertyBlock(); var tried = 0;
            foreach (var b in ground.Blocks)
            {
                var x = (b.Def.X0 + b.Def.X1) * 0.5f; var behind = b.Def.Z1 + 0.3f;
                if (behind > ground.ZMax(x)) continue;
                sim.Fighters.RemoveAll(f => !f.IsHero);
                Stand(sim, hero, x, behind, 1); belt.LookAt = x; tried++;
                for (var k = 0; k < 12; k++) { belt.Render(sim, 1f, true); yield return null; }
                Pictures.Shot($"behind-{b.Index:00}-{b.Def.Kind}");
                foreach (var r in UnityEngine.Object.FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                {
                    if (!r.enabled || r.sharedMaterial == null || r.sharedMaterial.shader.name != "PencilCase/Photo") continue;
                    r.GetPropertyBlock(colors);
                    if (colors.HasColor("_BaseColor")) Assert.AreEqual(1f, colors.GetColor("_BaseColor").a, 0.001f, $"{r.name} with a hero behind {b.Def.Kind}");
                }
                Assert.Greater(ViewMap.Screen(hero.Pos.Y + hero.BodyHalf.Y * 2f, behind), ViewMap.Screen(Mathf.Max(b.Def.Top0, b.Def.Top1), b.Def.Z1) + 0.4f, $"A hero behind {b.Def.Kind} is out of sight");
                // A heart in the same place is drawn before it, and one in front of it stays where it is.
                var spot = new Vector3(x, ground.Floor(x, behind), behind);
                if (ViewMap.Screen(spot.y, spot.z) < ViewMap.Screen(b.Top(x), b.Def.Z1) - 0.8f) Assert.LessOrEqual(StageView.InSight(ground, spot, 0.85f), b.Def.Z1);
                var near = new Vector3(x, spot.y, b.Def.Z0 - 0.3f);
                Assert.AreEqual(near.z, StageView.InSight(ground, near, 0.85f));
            }
            Assert.Greater(tried, 5);
        }

        private static void Stand(GameSim sim, Fighter f, float x, float z, int facing)
        {
            var y = sim.Stage.Terrain.Floor(x, z);
            f.Pos = f.PrevPos = new Vec3(x, y, z); f.Ground = y; f.Vel = new Vec3(0, 0, 0); f.Facing = facing; f.Invuln = 0;
        }
    }
}
