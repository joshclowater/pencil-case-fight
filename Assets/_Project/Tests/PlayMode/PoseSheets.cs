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
            GameObject.Find("Title View").SetActive(false);
            var effects = new Effects(root, config.art);

            var rows = enemies ? Enum.GetValues(typeof(EnemyKind)).Length : config.heroes.Length;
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
            cam.targetTexture = rt; Diorama.Flatten(cam, rows * StepY * 0.5f); cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            var centre = new Vector3((Columns - 1) * StepX * 0.5f, 0, 0) + ViewMap.Upright * Vector3.up * ((rows * 0.5f - 0.5f) * StepY + 1.1f);
            cam.transform.position = centre - cam.transform.forward * 40f; cam.farClipPlane = 200f;
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0); tex.Apply();
            File.WriteAllBytes(Path.Combine(dir, enemies ? "poses-enemies.png" : "poses-heroes.png"), tex.EncodeToPNG());
            cam.targetTexture = null; RenderTexture.active = null;
        }

        /// <summary>GameConfig is a copy of the defaults, so forgetting to refresh it would quietly leave out the level or an enemy.</summary>
        [UnityTest]
        public IEnumerator TheSavedConfigHasTheWholeLevel()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var config = UnityEngine.Object.FindFirstObjectByType<GameRunner>().Config;
            Assert.IsNull(config.content.Validate());
            Assert.AreEqual(DefaultContent.Create().Levels.Length, config.content.Levels.Length);
            foreach (var level in config.content.Levels) Assert.Greater(level.Stage.Ground.Length, 0);
            foreach (EnemyKind kind in Enum.GetValues(typeof(EnemyKind)))
            {
                Assert.IsNotNull(config.content.Enemy(kind));
                var look = Array.Find(config.enemies, e => e.kind == kind);
                Assert.IsTrue(look != null && look.rig != null && look.rig.texture != null, kind + " has no drawing");
            }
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
                    if (move.Id == MoveId.Dive) continue;
                    Assert.AreNotSame(act, AttackMoves.Find(hero.rig.attackStyle, move.Next), hero.displayName + " repeats " + move.Id);
                }
            }
        }

        /// <summary>
        /// Every part of every hero, on every tick of every attack: nothing may tear or fold out, claws and tail tips keep their
        /// size however far they reach, and the hidden end of the kiwi's tail stays behind its body.
        /// </summary>
        [UnityTest]
        public IEnumerator PartsNeverTearSwellOrShowTheirCutEnds()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var config = UnityEngine.Object.FindFirstObjectByType<GameRunner>().Config;
            var root = new GameObject("Parts Test").transform;
            var effects = new Effects(root, config.art);
            var weapons = 0; var inFront = 0;
            var pictures = new System.Collections.Generic.Dictionary<Texture2D, Color32[]>(); var worst = new System.Collections.Generic.SortedDictionary<string, float>();
            for (var hero = 0; hero < config.heroes.Length; hero++)
            foreach (var move in config.content.HeroMoves)
            {
                var rig = config.heroes[hero].rig;
                var slot = new PlayerSlot(0) { Occupied = true, HeroIndex = hero };
                var f = slot.Body; f.Hp = f.MaxHp = 100; f.Facing = 1;
                var v = new GameObject("View").AddComponent<PuppetFighterView>();
                v.transform.SetParent(root); v.Setup(config, f, slot, effects);
                v.Render(f, slot, 1f, 1f / 60f);
                f.StartMove(move);
                for (var t = 0; t < move.Duration; t++)
                {
                    f.StateTicks++; f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f;
                    v.Render(f, slot, 1f, 1f / 60f);
                    foreach (var part in rig.parts)
                    {
                        var mesh = v.transform.Find("Pivot/Body/" + part.name).GetComponent<MeshFilter>().sharedMesh;
                        var points = mesh.vertices; var uv = mesh.uv; var size = new Vector2(part.texture.width, part.texture.height);
                        var label = $"{config.heroes[hero].displayName} {part.name}, {move.Id} tick {t}";
                        var triangles = mesh.triangles; var longest = 0f;
                        if (!pictures.TryGetValue(part.texture, out var picture)) pictures[part.texture] = picture = Read(part.texture);
                        for (var i = 0; i < triangles.Length; i += 6)
                        {
                            // Both straight edges of a cell, against their length in the picture.
                            Vector2 a = points[triangles[i]], up = points[triangles[i + 1]], across = points[triangles[i + 2]];
                            var ua = uv[triangles[i]];
                            if (Empty(picture, part.texture, ua, uv[triangles[i + 5]])) continue;
                            longest = Mathf.Max(longest, (up - a).magnitude / Vector2.Scale(uv[triangles[i + 1]] - ua, size).magnitude);
                            longest = Mathf.Max(longest, (across - a).magnitude / Vector2.Scale(uv[triangles[i + 2]] - ua, size).magnitude);
                        }
                        var key = config.heroes[hero].displayName + " " + part.name;
                        worst[key] = Mathf.Max(longest, worst.TryGetValue(key, out var w) ? w : 0f);
                        Assert.Less(longest, 2.6f, label + ": the picture tears");
                        if (!part.weapon) continue;

                        weapons++;
                        var tip = part.line[part.line.Length - 1]; var before = part.line[part.line.Length - 2]; var way = (tip - before).normalized;
                        int near = -1, far = -1; var nearest = float.MaxValue; var furthest = 0f;
                        for (var i = 0; i < points.Length; i++)
                        {
                            var px = new Vector2(uv[i].x * size.x, (1f - uv[i].y) * size.y); var past = Vector2.Dot(px - tip, way);
                            if (past < 4f || (px - tip).magnitude > 60f) continue; // Only the stiff end.
                            if (past < nearest) { nearest = past; near = i; }
                            if (past > furthest) { furthest = past; far = i; }
                        }
                        var drawn = Vector2.Scale(uv[far] - uv[near], size).magnitude;
                        Assert.AreEqual(1f, ((Vector2)(points[far] - points[near])).magnitude / drawn, 0.03f, label + ": the tip changes size");

                        if (rig.attackStyle != AttackStyle.Tail || points[far].x > -150f) continue; // Art faces left, so this is not in front yet.
                        inFront++;
                        for (var i = 0; i < points.Length; i++)
                        {
                            // The cut end of the tail, against the round body, in pixels.
                            if (uv[i].x > 0.535f || uv[i].y < 0.14f || uv[i].y > 0.25f) continue;
                            var off = new Vector2((points[i].x + 88f) / 180f, (points[i].y - 239f) / 190f);
                            Assert.Less(off.magnitude, 1f, label + ": the cut end of the tail shows");
                        }
                    }
                }
                UnityEngine.Object.DestroyImmediate(v.gameObject);
            }
            foreach (var w in worst) Debug.Log($"STRETCH {w.Key}: {w.Value:0.00}");
            Assert.Greater(weapons, 500);
            Assert.Greater(inFront, 40, "the tail should spend time in front");
        }

        /// <summary>
        /// What a child sees has to be what hits. While a swing can hit, the kiwi's fire and ice is drawn over its tail, just past
        /// the end of the hit box so it stays clear of the body, and the flame itself ends where the hit box does.
        /// </summary>
        [UnityTest]
        public IEnumerator TheKiwisBlastAndFlameMatchTheHitBox()
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var config = UnityEngine.Object.FindFirstObjectByType<GameRunner>().Config;
            var root = new GameObject("Blast Test").transform;
            var effects = new Effects(root, config.art);
            var hero = Array.FindIndex(config.heroes, h => h.rig.attackStyle == AttackStyle.Tail);
            var part = Array.Find(config.heroes[hero].rig.parts, p => p.weapon);
            var picture = Read(part.texture); var problems = new System.Collections.Generic.List<string>();
            foreach (var move in config.content.HeroMoves)
            foreach (var facing in new[] { 1, -1 })
            {
                var slot = new PlayerSlot(0) { Occupied = true, HeroIndex = hero };
                var f = slot.Body; f.Hp = f.MaxHp = 100; f.Facing = facing; config.heroes[hero].CopyTo(f.Stats);
                f.Pos.Y = f.PrevPos.Y = move.Air ? 1f : 0f;
                var v = new GameObject("View").AddComponent<PuppetFighterView>();
                v.transform.SetParent(root); v.Setup(config, f, slot, effects);
                for (var t = 0; t < 10; t++) v.Render(f, slot, 1f, 1f / 60f);
                f.StartMove(move);
                float bestGap = float.MaxValue, gapSum = 0f; var live = 0; var log = "";
                while (f.MoveTime < Mathf.Min(move.Duration, 24))
                {
                    f.StateTicks++; f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f;
                    v.Render(f, slot, 1f, 1f / 60f);
                    if (!f.IsActive(move.Hits[0])) continue;
                    var box = f.HitBox(move.Hits[0]); var end = (box.Center.X - f.Pos.X) * facing + box.Half.X;
                    var tail = v.transform.Find("Pivot/Body/" + part.name); var swing = v.transform.Find("Swing").GetComponent<SpriteRenderer>();
                    var mesh = tail.GetComponent<MeshFilter>().sharedMesh; var points = mesh.vertices; var uv = mesh.uv;
                    var flame = new Bounds(); var any = false;
                    for (var i = 0; i < points.Length; i++)
                    {
                        // The flame and the snowflake, without the stem and the little lines around it.
                        if (uv[i].y < 0.48f || uv[i].y > 0.875f || picture[Mathf.Min(part.texture.height - 1, (int)(uv[i].y * part.texture.height)) * part.texture.width + Mathf.Min(part.texture.width - 1, (int)(uv[i].x * part.texture.width))].a < 40) continue;
                        var at = tail.TransformPoint(points[i]) - ViewMap.World(f.Pos);
                        var seen = new Vector3(at.x * facing, Vector3.Dot(at, ViewMap.Upright * Vector3.up), 0f);
                        if (any) flame.Encapsulate(seen); else flame = new Bounds(seen, Vector3.zero);
                        any = true;
                    }
                    var blast = (swing.bounds.center.x - f.Pos.X) * facing + swing.bounds.extents.x;
                    // The box as the tilted camera sees it, including its depth.
                    float low = (box.Center.Y - box.Half.Y - f.Pos.Y) * 0.866f - box.Half.Z * 0.5f, high = (box.Center.Y + box.Half.Y - f.Pos.Y) * 0.866f + box.Half.Z * 0.5f;
                    log += $"\n   t{f.MoveTime:0}: box to {end:0.00}, blast to {blast:0.00}, flame {flame.min.x:0.00}..{flame.max.x:0.00} high {flame.min.y:0.00}..{flame.max.y:0.00} (box {low:0.00}..{high:0.00})";
                    var label = $"{move.Id} facing {facing} tick {f.MoveTime:0}: ";
                    if (!swing.enabled || swing.sortingOrder <= tail.GetComponent<MeshRenderer>().sortingOrder) problems.Add(label + "the blast is not in front of the tail");
                    if (blast < end || blast > end + config.heroes[hero].rig.swingAhead + 0.05f) problems.Add(label + $"the blast ends at {blast:0.00}, the hit box at {end:0.00}");
                    live++; var gap = flame.max.x - end; gapSum += gap;
                    // The first tick is still on its way in. After that a flame far outside the box would be a lie.
                    if (live > 1 && gap > 0.3f) problems.Add(label + $"the flame sticks out {gap:0.00} past the hit box");
                    if (live > 1 && flame.center.y > high + 0.1f) problems.Add(label + $"the flame is {flame.center.y - high:0.00} above the hit box");
                    var inside = flame.center.y > low && flame.center.y < high;
                    if (inside && Mathf.Abs(gap) < Mathf.Abs(bestGap)) bestGap = gap;
                }
                if (facing == 1) Debug.Log($"BLAST {move.Id}: nearest {bestGap:0.00}, average {gapSum / live:0.00}{log}\nBLASTEND");
                if (Mathf.Abs(bestGap) > 0.2f) problems.Add($"{move.Id} facing {facing}: the flame never reaches the end of the hit box, nearest {bestGap:0.00}");
                UnityEngine.Object.DestroyImmediate(v.gameObject);
            }
            Assert.IsEmpty(problems, string.Join("\n", problems));
        }

        /// <summary>The drawings are not readable from code, so this goes by way of the graphics card.</summary>
        private static Color32[] Read(Texture2D t)
        {
            var rt = RenderTexture.GetTemporary(t.width, t.height, 0);
            Graphics.Blit(t, rt);
            RenderTexture.active = rt;
            var copy = new Texture2D(t.width, t.height, TextureFormat.RGBA32, false);
            copy.ReadPixels(new Rect(0, 0, t.width, t.height), 0, 0);
            RenderTexture.active = null; RenderTexture.ReleaseTemporary(rt);
            var pixels = copy.GetPixels32(); UnityEngine.Object.DestroyImmediate(copy);
            return pixels;
        }

        /// <summary>Stretching a piece of the mesh with nothing drawn on it does no harm.</summary>
        private static bool Empty(Color32[] picture, Texture2D t, Vector2 a, Vector2 b)
        {
            for (var y = Mathf.Max(0, (int)(a.y * t.height)); y < Mathf.Min(t.height, b.y * t.height); y += 2)
            for (var x = Mathf.Max(0, (int)(a.x * t.width)); x < Mathf.Min(t.width, b.x * t.width); x += 2)
                if (picture[y * t.width + x].a > 40) return false;
            return true;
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
            void Move(MoveDef m, float to) { f.Aim = new Vec3(f.Pos.X + 1.2f, 0f, 0f); f.StartMove(m); until = to; ticks = Mathf.CeilToInt(to); }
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
