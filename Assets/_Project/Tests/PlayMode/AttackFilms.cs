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
    /// Saves the attacks and movements of every hero and every enemy as film strips, one row each, for checking animation by eye. The pose sheets
    /// show one moment of each move; most ugly frames are in between. Does nothing unless PCF_SHOTS is set to a folder.
    /// </summary>
    public class AttackFilms
    {
        private const int Size = 240, Across = 15;

        [UnityTest]
        public IEnumerator EveryAttackAndMovementAsAFilm([Values(0, 1, 2, 3)] int hero)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) yield break;
            Directory.CreateDirectory(dir);
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config;
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            GameObject.Find("Title View").SetActive(false);

            var attacks = new List<Color[]>(); var moves = new List<Color[]>();
            // The combo runs on without a pause, the way it is played. Every other attack starts from standing.
            Film(config, hero, attacks, 30, (f, t) =>
            {
                var chain = new[] { MoveId.Jab1, MoveId.Jab2, MoveId.Hook, MoveId.Finisher };
                for (int i = 0, at = 0; i < chain.Length; i++) { var m = config.content.HeroMove(chain[i]); if (t == at) f.StartMove(m); at += i < 3 ? (int)m.ChainFrom : 0; }
            }, 2);
            foreach (var m in config.content.HeroMoves) Film(config, hero, attacks, Across, (f, t) => { if (t == 0) { f.Pos.Y = m.Air ? 1f : 0f; f.StartMove(m); } }, 2);
            Film(config, hero, moves, Across, (f, t) => { }, 8);
            Film(config, hero, moves, Across, (f, t) => f.Vel = new Vec3(4, 0, 0), 3);
            Film(config, hero, moves, Across, (f, t) => { f.Pos.Y = Mathf.Max(0f, 9f * t / 60f - 13f * t * t / 3600f); f.Vel = new Vec3(0, f.Pos.Y > 0f || t == 0 ? 9f - 26f * t / 60f : 0f, 0); }, 3);
            foreach (var s in new[] { FighterState.Dodge, FighterState.Block, FighterState.Hitstun, FighterState.Launched, FighterState.Downed, FighterState.Ultimate })
                Film(config, hero, moves, Across, (f, t) =>
                {
                    if (t == 0) f.Set(s);
                    if (s == FighterState.Ultimate) f.UltimateFired = t > 40;
                    if (t == (s == FighterState.Dodge ? 20 : s == FighterState.Ultimate ? 70 : 34)) f.Set(FighterState.Free);
                }, s == FighterState.Ultimate ? 6 : 3);
            Save(attacks, Path.Combine(dir, $"attacks-{hero}.png"));
            Save(moves, Path.Combine(dir, $"moves-{hero}.png"));
        }

        private static void Film(GameConfig config, int hero, List<Color[]> film, int frames, Action<Fighter, int> act, int every)
        {
            var root = new GameObject("Film").transform;
            var slot = new PlayerSlot(0) { Occupied = true, HeroIndex = hero };
            var f = slot.Body; f.Hp = f.MaxHp = 100; f.Facing = 1;
            config.heroes[hero].CopyTo(f.Stats); // Reach is part of the picture: the streak sits on the edge of the hit box.
            var v = new GameObject("View").AddComponent<PuppetFighterView>();
            v.transform.SetParent(root); v.Setup(config, f, slot, new Effects(root, config.art));
            for (var t = -10; t < frames * every; t++)
            {
                f.StateTicks++;
                if (f.Move != null) { f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f; if (f.MoveTime >= f.Move.Duration) f.Set(FighterState.Free); }
                if (t >= 0) act(f, t);
                f.PrevPos = f.Pos;
                v.Render(f, slot, 1f, 1f / 60f);
                if (t >= 0 && t % every == 0) film.Add(Snap());
            }
            UnityEngine.Object.DestroyImmediate(root.gameObject);
        }

        /// <summary>The same for the enemies: standing, walking and every move from beginning to end, looking right and then left.</summary>
        [UnityTest]
        public IEnumerator EveryEnemyMoveAsAFilm([ValueSource(nameof(Kinds))] EnemyKind kind)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) yield break;
            Directory.CreateDirectory(dir);
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config; var def = config.content.Enemy(kind);
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            GameObject.Find("Title View").SetActive(false);

            var film = new List<Color[]>();
            foreach (var facing in new[] { 1, -1 })
            {
                Film(config, def, facing, film, 6, (f, t) => { });
                Film(config, def, facing, film, 3, (f, t) => f.Vel = new Vec3(def.Speed * facing, 0, 0));
                foreach (var m in def.Moves) Film(config, def, facing, film, Mathf.CeilToInt(m.Duration / Across), (f, t) => { if (t == 0) { f.Aim = new Vec3(f.Pos.X + 2.5f * facing, 0, 0); f.StartMove(m); } });
                foreach (var s in new[] { FighterState.Hitstun, FighterState.Launched, FighterState.Tired })
                    Film(config, def, facing, film, 3, (f, t) => { if (t == 0) f.Set(s); if (t == 34) f.Set(FighterState.Free); });
            }
            Save(film, Path.Combine(dir, $"enemy-{kind}.png"));
        }

        /// <summary>
        /// One move after the other by the real rules against two heroes who stand still, for everything that only shows up then:
        /// where a dive goes, whom a pull drags along, and what is thrown.
        /// </summary>
        [UnityTest]
        public IEnumerator NewMovesAgainstHeroesAsAFilm([Values(EnemyKind.Swooper, EnemyKind.MagnetImp, EnemyKind.HallMonitor, EnemyKind.TaterTot, EnemyKind.SpaghettiSlinger, EnemyKind.KingMegaMelt)] EnemyKind kind)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) yield break;
            Directory.CreateDirectory(dir);
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config; var def = config.content.Enemy(kind);
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            GameObject.Find("Title View").SetActive(false);

            var film = new List<Color[]>();
            foreach (var move in def.Moves)
            {
                var stats = new HeroStats[config.heroes.Length];
                for (var i = 0; i < stats.Length; i++) config.heroes[i].CopyTo(stats[i] = new HeroStats());
                var sim = new GameSim(config.content, stats, 1, true); var cmd = new PlayerCommand[GameSim.MaxPlayers];
                sim.Join(0, 0); sim.Join(1, 3); sim.Begin();
                for (var i = 0; i < 70; i++) sim.Tick(cmd);
                sim.Fighters.RemoveAll(x => !x.IsHero);
                var far = kind == EnemyKind.HallMonitor || def.Kind == EnemyKind.KingMegaMelt || def.Like == EnemyKind.Tosser ? 5f : 2.8f;
                for (var i = 0; i < 2; i++) { var b = sim.Slots[i].Body; b.Pos = new Vec3(i * -0.9f, b.Pos.Y, 1.6f + i * 1.3f); b.PrevPos = b.Pos; b.Invuln = 0; }
                var at = new Vec3(far, sim.Slots[0].Body.Ground + def.Hover, 1.9f);
                var f = new Fighter { Id = sim.NextId(), Def = def, BodyHalf = def.BodyHalf, Hp = def.MaxHp, MaxHp = def.MaxHp, Pos = at, PrevPos = at, Cooldown = 9999, Facing = -1 };
                sim.Fighters.Add(f);

                var root = new GameObject("Film").transform; var effects = new Effects(root, config.art);
                var hazards = new GameObject("Hazards").AddComponent<HazardView>(); hazards.transform.SetParent(root); hazards.Init(config.art, effects);
                var views = new Dictionary<Fighter, FighterView>();
                foreach (var x in sim.Fighters)
                {
                    var v = new GameObject("View").AddComponent<PuppetFighterView>(); v.transform.SetParent(root); v.Sim = sim;
                    v.Setup(config, x, x.IsHero ? sim.Slots[x.Slot] : null, effects); views[x] = v;
                }
                f.Aim = new Vec3(sim.Slots[0].Body.Pos.X, sim.Slots[0].Body.Ground, sim.Slots[0].Body.Pos.Z); f.TargetId = sim.Slots[0].Body.Id; f.StartMove(move);
                var every = Mathf.CeilToInt(move.Duration * 1.2f / Across);
                for (var t = 0; t < Across * every; t++)
                {
                    sim.Tick(cmd);
                    foreach (var v in views) if (sim.Fighters.Contains(v.Key)) v.Value.Render(v.Key, v.Key.IsHero ? sim.Slots[v.Key.Slot] : null, 1f, 1f / 60f);
                    hazards.Render(sim, 0f, 1f, 1f / 60f); effects.Step(1f / 60f);
                    if (t % every == 0) film.Add(Snap(3.4f, far * 0.45f));
                }
                UnityEngine.Object.DestroyImmediate(root.gameObject);
            }
            Save(film, Path.Combine(dir, $"against-{kind}.png"));
        }

        private static IEnumerable<EnemyKind> Kinds() => (EnemyKind[])Enum.GetValues(typeof(EnemyKind));

        private static void Film(GameConfig config, EnemyDef def, int facing, List<Color[]> film, int every, Action<Fighter, int> act)
        {
            var root = new GameObject("Film").transform; var high = Mathf.Max(2.1f, def.BodyHalf.Y * 1.7f);
            var f = new Fighter { Id = 100, Def = def, BodyHalf = def.BodyHalf, Facing = facing, Hp = 100, MaxHp = 100 };
            f.Pos.Y = f.PrevPos.Y = def.Hover;
            var v = new GameObject("View").AddComponent<PuppetFighterView>();
            v.transform.SetParent(root); v.Setup(config, f, null, new Effects(root, config.art));
            for (var t = -10; t < Across * every; t++)
            {
                f.StateTicks++;
                if (f.Move != null) { f.PrevMoveTime = f.MoveTime; f.MoveTime += 1f; if (f.MoveTime >= f.Move.Duration) f.Set(FighterState.Free); }
                if (t >= 0) act(f, t);
                if (def.Hover > 0f && f.Move != null && f.MoveTime >= f.Move.Hits[0].From && f.MoveTime < f.Move.Hits[0].To)
                {
                    // The dive of EnemyBrain, on the spot.
                    var d = (f.MoveTime - f.Move.Hits[0].From) / (f.Move.Hits[0].To - f.Move.Hits[0].From) * 2f - 1f;
                    f.Pos.Y = 0.15f + (def.Hover - 0.15f) * d * d;
                }
                else if (def.Hover > 0f) f.Pos.Y = f.Flying ? def.Hover : Mathf.Max(0f, f.Pos.Y - 0.12f);
                f.PrevPos = f.Pos;
                v.Render(f, null, 1f, 1f / 60f);
                if (t >= 0 && t % every == 0) film.Add(Snap(high));
            }
            UnityEngine.Object.DestroyImmediate(root.gameObject);
        }

        private static Color[] Snap(float high = 2.1f, float x = 0.1f)
        {
            var cam = Camera.main; var rt = RenderTexture.GetTemporary(Size, Size, 24);
            cam.targetTexture = rt; Diorama.Flatten(cam, high); cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            cam.transform.position = ViewMap.Upright * Vector3.up * (high * 0.6f) + Vector3.right * x - cam.transform.forward * 30f;
            cam.Render();
            RenderTexture.active = rt;
            var t = new Texture2D(Size, Size, TextureFormat.RGB24, false);
            t.ReadPixels(new Rect(0, 0, Size, Size), 0, 0); t.Apply();
            RenderTexture.active = null; cam.targetTexture = null; RenderTexture.ReleaseTemporary(rt);
            var pixels = t.GetPixels(); UnityEngine.Object.DestroyImmediate(t);
            return pixels;
        }

        private static void Save(List<Color[]> film, string path)
        {
            var rows = Mathf.CeilToInt(film.Count / (float)Across);
            var sheet = new Texture2D(Size * Across, Size * rows, TextureFormat.RGB24, false);
            for (var i = 0; i < film.Count; i++) sheet.SetPixels(i % Across * Size, (rows - 1 - i / Across) * Size, Size, Size, film[i]);
            sheet.Apply();
            File.WriteAllBytes(path, sheet.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(sheet);
        }
    }
}
