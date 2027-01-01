using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Config;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Watches attacks and walking in motion instead of as still poses. Real rules drive a real view one tick at a time, and
    /// the body may never snap, jitter or whirl. With PCF_SHOTS set it also saves a film strip per hero.
    /// </summary>
    public class MotionTests
    {
        private struct Frame { public float Tilt, Width; public FighterState State; }

        [UnityTest]
        public IEnumerator MotionFlowsWithoutSnappingOrWhirling()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config;
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            GameObject.Find("Title View").SetActive(false);
            var problems = new List<string>();

            foreach (var routine in new[] { "mash", "turn", "rolled-turn", "walk", "wiggle", "rolling", "mash-wiggle", "mash-rolling" })
            for (var hero = 0; hero < config.heroes.Length; hero++)
            {
                var root = new GameObject("Motion").transform;
                var effects = new Effects(root, config.art);
                var stats = new HeroStats[config.heroes.Length];
                for (var i = 0; i < stats.Length; i++) config.heroes[i].CopyTo(stats[i] = new HeroStats());
                var sim = new GameSim(config.content, stats, 1, true);
                sim.Join(0, hero); sim.Begin();
                var cmd = new PlayerCommand[GameSim.MaxPlayers];
                for (var i = 0; i < 70; i++) sim.Tick(cmd);
                var slot = sim.Slots[0]; var f = slot.Body;
                f.Pos = new Vec3(-5, 0, 2); f.PrevPos = f.Pos; f.Invuln = 0;
                var view = new GameObject("View").AddComponent<PuppetFighterView>();
                view.transform.SetParent(root); view.Setup(config, f, slot, effects);
                var pivot = view.transform.Find("Pivot");

                // Once it has rolled, everything has to look just the same as before.
                for (var t = 0; routine.StartsWith("rolled") && t < 45; t++)
                {
                    cmd[0] = new PlayerCommand(t == 0 ? 1f : 0f, 0f, t == 0 ? Btn.Guard : Btn.None);
                    sim.Tick(cmd); view.Render(f, slot, 1f, 1f / 60f);
                    if (t == 0) Assert.AreEqual(FighterState.Dodge, f.State);
                }

                var frames = new List<Frame>(); var strip = new List<Texture2D>();
                for (var t = 0; t < 100; t++)
                {
                    var b = Btn.None; float x = 0f, z = 0f;
                    if ((routine.StartsWith("mash") || routine.EndsWith("turn")) && t >= 6 && t % 8 == 0) b = Btn.Attack;
                    if (routine.EndsWith("turn")) x = t / 25 % 2 == 0 ? 1f : -1f;
                    if (routine == "walk") { x = t / 10 % 2 == 0 ? 1f : -1f; z = t / 15 % 3 - 1f; } // A child wiggling WASD.
                    if (routine.EndsWith("wiggle")) x = t / 5 % 2 == 0 ? 1f : -1f; // A and D as fast as fingers go.
                    if (routine.EndsWith("rolling")) x = t % 6 < 2 ? 0f : t / 6 % 2 == 0 ? 1f : -1f; // The same with both keys down for a moment, which cancels out.
                    cmd[0] = new PlayerCommand(x, z, b);
                    sim.Tick(cmd);
                    f.Hp = f.MaxHp;
                    view.Render(f, slot, 1f, 1f / 60f);
                    var turn = Quaternion.Inverse(ViewMap.Upright) * pivot.rotation;
                    frames.Add(new Frame { Tilt = Mathf.DeltaAngle(0, turn.eulerAngles.z), Width = pivot.localScale.x, State = f.State });
                    if (t >= 5 && t < 65 && (routine != "mash" && !routine.EndsWith("turn") || t % 3 == 2)) strip.Add(Snap(f));
                }
                Judge(routine + " " + config.heroes[hero].displayName, routine, frames, problems);
                Save(strip, $"film-{routine}-{hero}");
                UnityEngine.Object.Destroy(root.gameObject);
                yield return null;
            }
            Assert.IsEmpty(problems, string.Join("\n", problems));
        }

        /// <summary>
        /// Turns every character round in the middle of every attack, fresh and after it has rolled or been knocked over. It may
        /// only swivel on the spot. A roll that still counts as a lean spins it right round instead.
        /// </summary>
        [UnityTest]
        public IEnumerator TurningDuringAnAttackStaysOnTheSpot([Values(false, true)] bool enemies)
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config;
            runner.enabled = false;
            var problems = new List<string>();
            var many = enemies ? config.content.Enemies.Length : config.heroes.Length;
            for (var who = 0; who < many; who++)
            {
                var name = enemies ? config.content.Enemies[who].Kind.ToString() : config.heroes[who].displayName;
                foreach (var move in enemies ? config.content.Enemies[who].Moves : config.content.HeroMoves)
                {
                    var plain = Swivel(config, enemies, who, move, "fresh", -1);
                    foreach (var before in new[] { "fresh", "rolled", "launched", "dashed" })
                    {
                        if (move.Id == MoveId.DashAttack && !enemies) continue; // Can not be steered, and one hero rolls through it.
                        if (enemies && (before == "rolled" || before == "dashed")) continue;
                        var spin = 0f;
                        foreach (var at in new[] { 0f, 0.35f, 0.7f, 1f })
                        {
                            // An enemy only turns as it starts to swing. A hero may turn at any moment that does not hit.
                            if (enemies && at > 0f) continue;
                            spin = Mathf.Max(spin, Swivel(config, enemies, who, move, before, Mathf.FloorToInt(at * (move.Duration - 1))));
                        }
                        Debug.Log($"SWIVEL {name} {move.Id} {before}: {spin:0} deg/frame, without turning {plain:0}");
                        if (spin > Mathf.Max(20f, plain + 12f)) problems.Add($"{name} {move.Id} after {before}: spins {spin:0} degrees in one frame while turning");
                    }
                }
                yield return null;
            }
            Assert.IsEmpty(problems, string.Join("\n", problems));
        }

        /// <summary>The fastest the body turned in one tick, in degrees.</summary>
        private static float Swivel(GameConfig config, bool enemy, int who, MoveDef move, string before, int turnAt)
        {
            var root = new GameObject("Swivel").transform;
            var slot = enemy ? null : new PlayerSlot(0) { Occupied = true, HeroIndex = who };
            var def = enemy ? config.content.Enemies[who] : null;
            var f = enemy ? new Fighter { Id = 100, Def = def, BodyHalf = def.BodyHalf } : slot.Body;
            f.Hp = f.MaxHp = 100; f.Facing = 1;
            if (!enemy) config.heroes[who].CopyTo(f.Stats);
            var view = new GameObject("View").AddComponent<PuppetFighterView>();
            view.transform.SetParent(root); view.Setup(config, f, slot, new Effects(root, config.art));
            float worst = 0f, last = 0f;
            void Show()
            {
                f.StateTicks++;
                if (f.Move != null) { f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f; if (f.MoveTime >= f.Move.Duration) f.Set(FighterState.Free); }
                f.PrevPos = f.Pos;
                view.Render(f, slot, 1f, 1f / 60f);
            }
            void Do(FighterState s, int ticks) { f.Set(s); for (var i = 0; i < ticks; i++) Show(); }

            Do(FighterState.Free, 5);
            if (before == "rolled") Do(FighterState.Dodge, 22);
            if (before == "launched") { Do(FighterState.Launched, 32); Do(FighterState.Knockdown, 30); }
            if (before == "dashed") { var dash = config.content.HeroMove(MoveId.DashAttack); f.StartMove(dash); for (var i = 0; i < dash.Duration; i++) Show(); }
            Do(FighterState.Free, 20);

            var pivot = view.transform.Find("Pivot"); var flat = Quaternion.Inverse(ViewMap.Upright);
            f.StartMove(move);
            for (var t = 0; t < move.Duration + 15; t++)
            {
                if (t == turnAt) f.Facing = -f.Facing;
                Show();
                var angle = (flat * pivot.rotation).eulerAngles.z;
                if (t > 0) worst = Mathf.Max(worst, Mathf.Abs(Mathf.DeltaAngle(last, angle)));
                last = angle;
            }
            UnityEngine.Object.DestroyImmediate(root.gameObject);
            return worst;
        }

        private static void Judge(string label, string routine, List<Frame> frames, List<string> problems)
        {
            float worstTilt = 0, worstWidth = 0, thinnest = float.MaxValue; int mirrored = 0, reversals = 0; var direction = 0;
            for (var i = 1; i < frames.Count; i++)
            {
                var tilt = Mathf.DeltaAngle(frames[i - 1].Tilt, frames[i].Tilt);
                worstTilt = Mathf.Max(worstTilt, Mathf.Abs(tilt));
                // Turning flips the drawing at nearly full width, so only its size counts.
                float now = Mathf.Abs(frames[i].Width), before = Mathf.Abs(frames[i - 1].Width);
                thinnest = Mathf.Min(thinnest, now);
                worstWidth = Mathf.Max(worstWidth, Mathf.Abs(now - before));
                if (frames[i].Width * frames[i - 1].Width < 0f) mirrored++;
                if (Mathf.Abs(tilt) > 1.5f && Math.Sign(tilt) != direction) { reversals++; direction = Math.Sign(tilt); }
            }
            Debug.Log($"MOTION {label}: tilt {worstTilt:0.0} deg/frame, width {worstWidth:0.00}/frame, thinnest {thinnest:0.00}, mirrored {mirrored}, reversals {reversals}");
            var turns = routine.EndsWith("turn") ? 4 : routine == "walk" ? 9 : routine == "mash" ? 0 : 1;
            if (worstTilt > 9f) problems.Add($"{label}: the body snaps {worstTilt:0} degrees in one frame");
            if (worstWidth > 0.65f) problems.Add($"{label}: the body changes width by {worstWidth:0.00} in one frame");
            if (thinnest < 0.75f) problems.Add($"{label}: the body squashes to {thinnest:0.00} of its width");
            if (mirrored > turns) problems.Add($"{label}: the drawing flips {mirrored} times, expected at most {turns}");
        }

        private static Texture2D Snap(Fighter f)
        {
            if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("PCF_SHOTS"))) return null;
            const int size = 190;
            var cam = Camera.main; var rt = RenderTexture.GetTemporary(size, size, 24);
            cam.targetTexture = rt; Diorama.Flatten(cam, 1.9f); cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            cam.transform.position = ViewMap.World(f.Pos) + ViewMap.Upright * Vector3.up * 1.15f - cam.transform.forward * 30f;
            cam.Render();
            RenderTexture.active = rt;
            var t = new Texture2D(size, size, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, size, size), 0, 0); t.Apply();
            RenderTexture.active = null; cam.targetTexture = null; RenderTexture.ReleaseTemporary(rt);
            return t;
        }

        private static void Save(List<Texture2D> strip, string name)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir) || strip.Count == 0) return;
            Directory.CreateDirectory(dir);
            var w = strip[0].width; const int across = 10; var rows = Mathf.CeilToInt(strip.Count / (float)across);
            var sheet = new Texture2D(w * across, w * rows, TextureFormat.RGB24, false);
            for (var i = 0; i < strip.Count; i++) { sheet.SetPixels(i % across * w, (rows - 1 - i / across) * w, w, w, strip[i].GetPixels()); UnityEngine.Object.Destroy(strip[i]); }
            sheet.Apply();
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), sheet.EncodeToPNG());
            UnityEngine.Object.Destroy(sheet);
        }
    }
}
