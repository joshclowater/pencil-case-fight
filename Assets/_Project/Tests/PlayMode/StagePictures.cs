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
    /// Visits every part of both levels without playing them, with heroes and enemies standing around, to compare the school with
    /// the mockups of the art direction. With PCF_SHOTS set to a folder it saves a picture of each. Nothing may be drawn with a stand-in.
    /// </summary>
    public class StagePictures
    {
        private static readonly float[][] Stops =
        {
            new[] { 0f, 10f, 21f, 31f, 41f, 54f, 68f, 80f, 92f, 100f, 112f, 126f, 138f, 149f, 162f },
            new[] { 0f, 15f, 22f, 30f, 38f, 45f, 55f, 60f, 72f, 86f, 95f, 103f, 118f, 131f, 140f, 156f }
        };
        private static readonly EnemyKind[][] Foes =
        {
            new[] { EnemyKind.Grunt, EnemyKind.Hopper, EnemyKind.Brute, EnemyKind.Tosser, EnemyKind.Dasher, EnemyKind.Captain },
            new[] { EnemyKind.Swooper, EnemyKind.Grunt, EnemyKind.Tosser, EnemyKind.MagnetImp, EnemyKind.LockerTroll, EnemyKind.Dasher }
        };
        private static readonly EnemyKind[] Bosses = { EnemyKind.Boss, EnemyKind.HallMonitor };
        private static string Prefix(int level) => level == 0 ? "" : "level" + (level + 1) + "-";

        [UnityTest]
        public IEnumerator EveryPartOfTheLevelIsBuilt([Values(0, 1)] int level)
        {
            using (new NothingMissing())
            {
                yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
                yield return null;
                var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
                yield return new WaitForSeconds(0.6f);
                if (level == 0) Pictures.Shot("stage-title");
                for (var i = 0; i < 4; i++) sim.Join(i, i);
                sim.Begin();
                if (level > 0) { runner.GoTo(level); sim = runner.Sim; }
                yield return new WaitForSeconds(1.2f);
                runner.enabled = false;
                var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>();
                var stops = Stops[level];
                for (var n = 0; n < stops.Length; n++)
                {
                    var x = stops[n];
                    for (var i = 0; i < 4; i++) Stand(sim, sim.Slots[i].Body, x - 5.6f + i * 1.9f, i % 2 == 0 ? 1.4f : 3.2f, 1);
                    sim.Fighters.RemoveAll(f => !f.IsHero);
                    for (var i = 0; i < 2; i++)
                    {
                        var def = sim.Content.Enemy(n == stops.Length - 1 && i == 1 ? Bosses[level] : Foes[level][(n + i * 3) % 6]);
                        var foe = new Fighter { Id = 500 + n * 2 + i, Def = def, BodyHalf = def.BodyHalf, Hp = 50, MaxHp = 100 };
                        Stand(sim, foe, x + 2.4f + i * 2.9f, i == 0 ? 1.1f : 3.6f, -1);
                        sim.Fighters.Add(foe);
                    }
                    belt.LookAt = x;
                    // A few frames, for arms and tails to settle.
                    for (var k = 0; k < 12; k++) { belt.Render(sim, 1f, true); yield return null; }
                    Pictures.Shot($"{(level == 0 ? "stage-" : Prefix(level))}{x:000}");
                }
            }
        }

        /// <summary>Fails at the end if anything was drawn with a stand-in meanwhile. All of them are reported together.</summary>
        private sealed class NothingMissing : IDisposable
        {
            private readonly List<string> _missing = new List<string>();
            public NothingMissing() { Application.logMessageReceived += Listen; StandIn.TellAgain(); LogAssert.ignoreFailingMessages = true; }
            private void Listen(string text, string trace, LogType type) { if (text.StartsWith("There is nothing to draw") || type == LogType.Error || type == LogType.Exception) _missing.Add(text); }
            public void Dispose() { Application.logMessageReceived -= Listen; Assert.IsEmpty(_missing, string.Join("\n", _missing)); }
        }

        /// <summary>Obstacles are real things: they stay solid, whoever is behind them, and none may hide anybody completely.</summary>
        [UnityTest]
        public IEnumerator ObstaclesStaySolidInFrontOfAHero([Values(0, 1)] int level)
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
            sim.Join(0, 0); sim.Begin();
            if (level > 0) { runner.GoTo(level); sim = runner.Sim; }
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
                Pictures.Shot($"{Prefix(level)}behind-{b.Index:00}-{b.Def.Kind}");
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

        /// <summary>Decorative set props have no collision, so every one of them must stand outside the playable belt.</summary>
        [UnityTest]
        public IEnumerator SetPropsStayOutsideThePlayableBelt([Values(0, 1)] int level)
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var sim = runner.Sim;
            sim.Join(0, 0); sim.Begin();
            if (level > 0) { runner.GoTo(level); sim = runner.Sim; }
            yield return new WaitForSeconds(0.5f);
            runner.enabled = false;
            var ground = sim.Stage.Terrain;
            var config = typeof(GameRunner).GetField("config", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)?.GetValue(runner) as PencilCase.Game.Config.GameConfig;
            Assert.IsNotNull(config);
            var checkedAny = 0;
            foreach (var p in config.art.diorama.Level(level).parts)
            {
                if (p.order != PencilCase.Game.Config.PartOrder.Set) continue;
                checkedAny++;
                var x = p.foot.x != 0f || p.foot.z != 0f ? p.foot.x : (p.x0 + p.x1) * 0.5f;
                if (p.z > ground.Middle(x)) Assert.Greater(p.z, ground.ZMax(x) + 0.1f, $"{p.name} at X {x:0.0} stands inside the back of the belt");
                else Assert.Less(p.z, ground.ZMin(x) - 0.1f, $"{p.name} at X {x:0.0} stands inside the front of the belt");
            }
            Assert.Greater(checkedAny, 10);
            if (level == 0)
            {
                var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>();
                sim.Fighters.RemoveAll(f => !f.IsHero);
                Stand(sim, sim.Slots[0].Body, 61.6f, ground.ZMax(61.6f), 1);
                belt.LookAt = 61.6f;
                for (var k = 0; k < 12; k++) { belt.Render(sim, 1f, true); yield return null; }
                Pictures.Shot("glue-bottle");
            }
        }

        /// <summary>Everything of level 2 that flies, slides, rolls or spreads, caught on its way past, a magnet before and during its gust, what breaks, and the treasure.</summary>
        [UnityTest]
        public IEnumerator EverythingThatMovesInTheHallway()
        {
            using var complete = new NothingMissing();
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            runner.Sim.Join(0, 0); runner.Sim.Begin(); runner.GoTo(1);
            var sim = runner.Sim; var still = new PlayerCommand[GameSim.MaxPlayers];
            yield return new WaitForSeconds(0.9f);
            runner.enabled = false;
            var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>();
            IEnumerator Ticks(int count) { for (var i = 0; i < count; i++) { sim.Tick(still); belt.OnEvents(sim); belt.Render(sim, 1f, true); yield return null; } }

            foreach (var kind in new[] { HazardKind.FeltEraser, HazardKind.TennisBall, HazardKind.Apple, HazardKind.DetentionSlip })
            {
                sim.Hazards.Clear(); HazardRules.Roll(kind, 1.9f, sim);
                yield return Ticks(4); Pictures.Shot("hallway-" + kind + "-warning");
                yield return Until(sim, Ticks, 3f); Pictures.Shot("hallway-" + kind + "-a");
                yield return Ticks(9); Pictures.Shot("hallway-" + kind + "-b");
            }
            // Down the steps in front of the trophy case the ball flies and springs back, and the apple thuds.
            belt.LookAt = 136f;
            foreach (var kind in new[] { HazardKind.TennisBall, HazardKind.Apple })
            {
                sim.Hazards.Clear(); HazardRules.Roll(kind, 1.9f, sim);
                var h = sim.Hazards[0]; h.Pos = h.PrevPos = h.From = new Vec3(141f, sim.Stage.Terrain.Base(141f) + h.Def.Height, 1.9f);
                for (var x = 139.5f; x > 132.5f; x -= 1.2f) { yield return Until(sim, Ticks, x); Pictures.Shot($"hallway-{kind}-steps-{x * 10f:0000}"); }
            }
            belt.LookAt = null;
            // The boss throws to both sides. What he throws needs no arrow.
            sim.Hazards.Clear();
            var boss = new Fighter { Id = 900, Def = sim.Content.Enemy(EnemyKind.HallMonitor), Hp = 800, MaxHp = 800, Aim = new Vec3(0f, 3f, 1.6f) };
            boss.BodyHalf = boss.Def.BodyHalf; Stand(sim, boss, -5f, 2.6f, 1);
            boss.StartMove(boss.Def.Move(MoveId.SlipToss)); HazardRules.Throw(boss, sim);
            yield return Ticks(50); Pictures.Shot("hallway-slips-to-the-right");
            Assert.Greater(sim.Hazards.Count, 1);
            foreach (var h in sim.Hazards) Assert.Greater(h.Vel.X, 0f);
            sim.Hazards.Clear(); Stand(sim, boss, 2f, 2.6f, -1);
            boss.StartMove(boss.Def.Move(MoveId.WhistleBlast)); HazardRules.Throw(boss, sim);
            yield return Ticks(14); Pictures.Shot("hallway-whistle-a");
            yield return Ticks(24); HazardRules.Throw(boss, sim); yield return Ticks(16); belt.ShowBoxes = true; yield return Ticks(1); Pictures.Shot("hallway-whistle-b");
            belt.ShowBoxes = false; sim.Hazards.Clear();

            foreach (var f in sim.Stage.Fans)
            {
                belt.LookAt = f.X + 2f;
                while (sim.Stage.UntilGust(f) != 60) yield return Ticks(1);
                yield return Ticks(48); Pictures.Shot($"hallway-magnet-{f.X:00}-warning");
                yield return Ticks(40); Assert.IsTrue(sim.Stage.Blowing(f)); Pictures.Shot($"hallway-magnet-{f.X:00}-gust");
                belt.ShowBoxes = true; yield return Ticks(6); Pictures.Shot($"hallway-magnet-{f.X:00}-outlines"); belt.ShowBoxes = false;
            }

            // What breaks leaves its own kind of rest behind, and the treasure comes down to the heroes.
            foreach (var b in sim.Stage.Terrain.Blocks)
            {
                if (b.Def.Hits == 0) continue;
                belt.LookAt = b.Def.X0; yield return Ticks(1);
                while (!b.Broken) sim.Stage.HitBlock(b, sim.Slots[0].Body);
                yield return Ticks(8); Pictures.Shot($"hallway-broken-{b.Index:00}-{b.Def.Kind}");
            }
            belt.LookAt = sim.Level.Arenas[^1].LockX; yield return Ticks(1); Pictures.Shot("hallway-treasure-before");
            sim.Emit(SimEventType.StageCleared, null, null, 0);
            yield return Ticks(1);
            for (var t = 0f; t < 1.3f; t += Time.deltaTime) yield return Ticks(1);
            Pictures.Shot("hallway-treasure-after");
        }

        /// <summary>Lets the one hazard there is come as far as this.</summary>
        private static IEnumerator Until(GameSim sim, Func<int, IEnumerator> ticks, float x)
        {
            for (var i = 0; i < 300 && sim.Hazards.Count > 0 && sim.Hazards[0].Pos.X > x; i++) yield return ticks(1);
            Assert.AreEqual(1, sim.Hazards.Count);
        }

        /// <summary>Whatever flies hovers at its own height.</summary>
        private static void Stand(GameSim sim, Fighter f, float x, float z, int facing)
        {
            var y = sim.Stage.Terrain.Floor(x, z);
            f.Pos = f.PrevPos = new Vec3(x, y + (f.Def != null ? f.Def.Hover : 0f), z); f.Ground = y; f.Vel = new Vec3(0, 0, 0); f.Facing = facing; f.Invuln = 0;
        }
    }
}
