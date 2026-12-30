using System;
using System.Collections;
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
    /// Draws every character in every pose, for checking joints and limbs by eye. Set PCF_SHOTS to a folder to
    /// save the sheets. It also proves that no pose throws or produces broken geometry.
    /// </summary>
    public class PoseSheets
    {
        private const int Columns = 14;
        private const float StepX = 3.4f, StepY = 3.6f;

        [UnityTest]
        public IEnumerator EveryCharacterInEveryPose([Values(false, true)] bool enemies)
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config;
            var root = new GameObject("Sheet").transform;
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            var cam = runner.Sim != null ? Camera.main : null;
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            var effects = new Effects(root, config.art);

            var rows = enemies ? 4 : config.heroes.Length;
            for (var row = 0; row < rows; row++)
            for (var col = 0; col < Columns; col++)
            {
                var slot = enemies ? null : new PlayerSlot(row) { Occupied = true, HeroIndex = row, Meter = col == 0 ? 100 : 0 };
                var f = enemies ? Enemy(config, (EnemyKind)row) : slot.Body;
                f.Facing = 1; f.Hp = f.MaxHp = 100;
                f.Pos = new Vec3(col * StepX, (rows - 1 - row) * StepY * 1.155f + 0.0001f, 0);
                f.PrevPos = f.Pos;
                var v = new GameObject("View").AddComponent<PuppetFighterView>();
                v.transform.SetParent(root); v.Setup(config, f, slot, effects);
                Act(config, f, col, enemies, v, slot);
                foreach (var m in v.GetComponentsInChildren<MeshFilter>())
                    foreach (var p in m.sharedMesh.vertices) Assert.IsFalse(float.IsNaN(p.x + p.y + p.z), $"row {row} pose {col}");
            }

            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) yield break;
            Directory.CreateDirectory(dir);
            const int w = 2380; var h = (int)(w * rows * StepY / (Columns * StepX));
            var rt = new RenderTexture(w, h, 24);
            cam.targetTexture = rt; cam.orthographicSize = rows * StepY * 0.5f; cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            var centre = new Vector3((Columns - 1) * StepX * 0.5f, 0, 0) + ViewMap.Upright * Vector3.up * ((rows * 0.5f - 0.5f) * StepY + 1.1f);
            cam.transform.position = centre - cam.transform.forward * 40f; cam.farClipPlane = 200f;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, enemies ? "poses-enemies.png" : "poses-heroes.png"), tex.EncodeToPNG());
            cam.targetTexture = null; RenderTexture.active = null;
        }

        /// <summary>A combo should never show the same move twice in a row, and no hero may fall back to the plain lean.</summary>
        [UnityTest]
        public IEnumerator EveryHeroHasItsOwnMoveForEveryAttack()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var config = UnityEngine.Object.FindFirstObjectByType<GameRunner>().Config;
            foreach (var hero in config.heroes)
            {
                foreach (var part in hero.rig.parts) Assert.IsNotNull(part.texture, hero.displayName + " " + part.name);
                foreach (var move in config.content.HeroMoves)
                {
                    var act = AttackMoves.Find(hero.rig.attackStyle, move.Id);
                    Assert.IsNotNull(act, hero.displayName + " " + move.Id);
                    if (move.Id == MoveId.Spin || move.Id == MoveId.Dive) continue;
                    Assert.AreNotSame(act, AttackMoves.Find(hero.rig.attackStyle, move.Next), hero.displayName + " repeats " + move.Id);
                }
            }
        }

        /// <summary>With the tail out in front, its cut end must stay hidden behind the body instead of sticking out of the kiwi's back.</summary>
        [UnityTest]
        public IEnumerator TheTailNeverPokesOutOfTheKiwisBack()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var config = UnityEngine.Object.FindFirstObjectByType<GameRunner>().Config;
            var root = new GameObject("Tail Test").transform;
            var effects = new Effects(root, config.art);
            var hero = Array.FindIndex(config.heroes, h => h.rig.attackStyle == AttackStyle.Tail);
            var inFront = 0;
            foreach (var move in config.content.HeroMoves)
            {
                var slot = new PlayerSlot(0) { Occupied = true, HeroIndex = hero };
                var f = slot.Body; f.Hp = f.MaxHp = 100; f.Facing = 1;
                var v = new GameObject("View").AddComponent<PuppetFighterView>();
                v.transform.SetParent(root); v.Setup(config, f, slot, effects);
                v.Render(f, slot, 1f, 1f / 60f);
                var mesh = v.transform.Find("Pivot/Body/Tail").GetComponent<MeshFilter>().sharedMesh;
                var uv = mesh.uv;
                f.StartMove(move);
                for (var t = 0; t < move.Duration; t++)
                {
                    f.StateTicks++; f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f;
                    v.Render(f, slot, 1f, 1f / 60f);
                    var points = mesh.vertices; float flame = 0; var count = 0;
                    for (var i = 0; i < points.Length; i++) if (uv[i].y > 0.6f && uv[i].x > 0.65f) { flame += points[i].x; count++; }
                    if (flame / count > -150f) continue; // Art faces left, so this is not in front yet.
                    inFront++;
                    for (var i = 0; i < points.Length; i++)
                    {
                        // The first bit of the tail, against the round body, in pixels.
                        if (uv[i].x < 0.535f || uv[i].x > 0.57f || uv[i].y < 0.14f || uv[i].y > 0.25f) continue;
                        var off = new Vector2((points[i].x + 85f) / 168f, (points[i].y - 239f) / 178f);
                        Assert.Less(off.magnitude, 1f, $"{move.Id} tick {t}: the tail's root shows");
                    }
                }
            }
            Assert.Greater(inFront, 40, "the tail should spend time in front");
        }

        private static Fighter Enemy(GameConfig config, EnemyKind kind)
        {
            var def = config.content.Enemy(kind);
            return new Fighter { Id = 20 + (int)kind, Def = def, BodyHalf = def.BodyHalf };
        }

        /// <summary>Runs the view through real ticks up to the pose, so springs and easing settle as they would in play.</summary>
        private static void Act(GameConfig config, Fighter f, int col, bool enemy, FighterView v, PlayerSlot slot)
        {
            var heroMoves = new[] { MoveId.Jab1, MoveId.Jab2, MoveId.Hook, MoveId.Launcher, MoveId.Finisher, MoveId.Sweep };
            var ticks = 24; var y = f.Pos.Y; float until = 0;
            void Move(MoveDef m, float to) { f.StartMove(m); until = to; ticks = Mathf.CeilToInt(to); }
            switch (col)
            {
                case 0: break;
                case 1: f.Vel = new Vec3(4, 0, 0); ticks = 26; break;
                case 2: f.Vel = new Vec3(4, 0, 0); ticks = 38; break;
                case 3: f.Vel = new Vec3(0, 7, 0); ticks = 10; break;
                default:
                    if (col <= 9 && !enemy) { var m = config.content.HeroMove(heroMoves[col - 4]); Move(m, m.Hits[0].To); }
                    else if (col <= 9 && f.Def.Moves.Length > 0)
                    {
                        var m = f.Def.Moves[col >= 7 && f.Def.Moves.Length > 1 ? 1 : 0]; var from = m.Hits[0].From;
                        Move(m, col % 3 == 1 ? from * 0.55f : col % 3 == 2 ? from * 0.88f : from + 4);
                    }
                    else if (col == 10) f.Set(enemy ? FighterState.Tired : FighterState.Block);
                    else if (col == 11) { f.Set(FighterState.Hitstun); ticks = 8; }
                    else if (col == 12) f.Set(enemy ? FighterState.Dead : FighterState.Downed);
                    else if (col == 13) { f.Set(enemy ? FighterState.Launched : FighterState.Ultimate); ticks = enemy ? 6 : 44; f.UltimateFired = !enemy; }
                    break;
            }
            // Standing poses need the feet on the ground, but each row is drawn at its own height.
            for (var i = 0; i < ticks; i++)
            {
                f.StateTicks++;
                if (f.Move != null) { f.PrevMoveTime = f.MoveTime; f.MoveTime = Mathf.Min(until, f.MoveTime + 1f); }
                f.Pos.Y = col == 3 ? y : 0f; f.PrevPos = f.Pos;
                v.Render(f, slot, 1f, 1f / 60f);
            }
            if (col != 3) v.transform.position = ViewMap.Upright * Vector3.up * (y / 1.155f);
        }
    }
}
