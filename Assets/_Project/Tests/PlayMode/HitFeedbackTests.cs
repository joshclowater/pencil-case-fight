using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>A hit that does not stagger must still be seen to land. With PCF_SHOTS set it also saves a film strip.</summary>
    public class HitFeedbackTests
    {
        private const int Size = 300, Frames = 10;

        [UnityTest]
        public IEnumerator AShruggedOffHitFlashesWhite([Values(false, true)] bool windingUp)
        {
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>();
            var config = runner.Config;
            foreach (var c in UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None)) c.gameObject.SetActive(false);
            runner.enabled = false;
            GameObject.Find("Belt View").SetActive(false);
            GameObject.Find("Title View").SetActive(false);

            var root = new GameObject("Hit").transform;
            var effects = new Effects(root, config.art);
            var def = Array.Find(config.content.Enemies, e => e.Kind == EnemyKind.Brute);
            var f = new Fighter { Id = 100, Def = def, Hp = def.MaxHp, MaxHp = def.MaxHp, Facing = 1, BodyHalf = def.BodyHalf };
            if (windingUp) { f.StartMove(def.Moves[0]); f.MoveTime = f.PrevMoveTime = 30f; }
            var view = new GameObject("View").AddComponent<PuppetFighterView>();
            view.transform.SetParent(root); view.Setup(config, f, null, effects);
            for (var i = 0; i < 20; i++) view.Render(f, null, 1f, 1f / 60f);

            var film = new Texture2D(Size * Frames, Size, TextureFormat.RGB24, false);
            float whitest = 0f, after = 1f;
            for (var t = 0; t < Frames; t++)
            {
                if (t == 1) { view.OnHit(); view.OnResisted(); effects.Clank(ViewMap.World(f.Pos) + Vector3.up); }
                view.Render(f, null, 1f, 1f / 60f);
                effects.Step(1f / 60f);
                after = White(view); whitest = Mathf.Max(whitest, after);
                Snap(film, t);
            }
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (!string.IsNullOrEmpty(dir)) { Directory.CreateDirectory(dir); File.WriteAllBytes(Path.Combine(dir, $"resisted-{(windingUp ? "windup" : "idle")}.png"), film.EncodeToPNG()); }
            UnityEngine.Object.Destroy(root.gameObject);
            Assert.Greater(whitest, 0.6f, "the hit shows");
            Assert.Less(after, 0.1f, "and is over quickly, so a wind-up can be read again");
        }

        /// <summary>How white the most flashed part is. Red flashes count for next to nothing.</summary>
        private static float White(Component view)
        {
            var most = 0f; var block = new MaterialPropertyBlock();
            foreach (var r in view.GetComponentsInChildren<Renderer>())
            {
                r.GetPropertyBlock(block);
                var c = block.GetColor("_FlashColor");
                if (Mathf.Min(c.g, c.b) > 0.9f) most = Mathf.Max(most, block.GetFloat("_Flash"));
            }
            return most;
        }

        private static void Snap(Texture2D film, int at)
        {
            var cam = Camera.main; var rt = RenderTexture.GetTemporary(Size, Size, 24);
            cam.targetTexture = rt; Diorama.Flatten(cam, 2.1f); cam.backgroundColor = new Color(0.93f, 0.85f, 0.7f);
            cam.transform.position = ViewMap.Upright * Vector3.up * 1.25f - cam.transform.forward * 30f;
            cam.Render();
            RenderTexture.active = rt;
            film.ReadPixels(new Rect(0, 0, Size, Size), at * Size, 0); film.Apply();
            RenderTexture.active = null; cam.targetTexture = null; RenderTexture.ReleaseTemporary(rt);
        }
    }
}
