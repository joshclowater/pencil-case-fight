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
    /// Saves every hero's attacks and movements as film strips, one row each, for checking animation by eye. The pose sheets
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

        private static Color[] Snap()
        {
            var cam = Camera.main; var rt = RenderTexture.GetTemporary(Size, Size, 24);
            cam.targetTexture = rt; cam.orthographicSize = 2.1f; cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            cam.transform.position = ViewMap.Upright * Vector3.up * 1.25f + Vector3.right * 0.1f - cam.transform.forward * 30f;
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
