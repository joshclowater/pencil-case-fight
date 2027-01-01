using System;
using System.IO;
using PencilCase.Game.Views;
using UnityEngine;

namespace PencilCase.PlayTests
{
    /// <summary>Saves what the player would see. Only when PCF_SHOTS is set to a folder.</summary>
    public static class Pictures
    {
        /// <summary>Draws the camera and HUD into an image. Works without a visible game window.</summary>
        public static void Shot(string name, int w = 1920, int h = 1080)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SHOTS");
            if (string.IsNullOrEmpty(dir)) return;
            Directory.CreateDirectory(dir);
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), Whole(w, h).EncodeToPNG());
        }

        private static Texture2D _whole;

        /// <summary>The whole picture. The same texture is used again for the next one.</summary>
        public static Texture2D Whole(int w, int h, bool scores = true)
        {
            var cam = Camera.main; var canvas = UnityEngine.Object.FindFirstObjectByType<Canvas>();
            // The scores lie over the finished picture, untouched by lens and film, so they are drawn on their own: once on black
            // and once on white, which tells how see-through they are.
            var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>(); var wide = belt != null ? belt.HalfWidth : 8f;
            Diorama.Frame(cam, wide, (float)w / h);
            var room = Grab(cam, w, h);
            Diorama.Frame(cam, wide, cam.aspect);
            if (!scores) return Keep(room, w, h);
            var over = new GameObject("Score Camera").AddComponent<Camera>();
            over.CopyFrom(cam); over.clearFlags = CameraClearFlags.SolidColor; over.cullingMask = 1 << canvas.gameObject.layer;
            over.transform.position = Vector3.up * 5000f; over.nearClipPlane = 0.5f; over.farClipPlane = 5f;
            canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = over; canvas.planeDistance = 1f; canvas.sortingOrder = 32000;
            over.backgroundColor = Color.black; var dark = Grab(over, w, h);
            over.backgroundColor = Color.white; var bright = Grab(over, w, h);
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            UnityEngine.Object.Destroy(over.gameObject);
            for (var i = 0; i < room.Length; i++)
            {
                Color32 d = dark[i], b = bright[i], r = room[i]; var through = Mathf.Clamp((b.r - d.r + b.g - d.g + b.b - d.b) / 3, 0, 255);
                room[i] = new Color32((byte)Mathf.Min(255, d.r + r.r * through / 255), (byte)Mathf.Min(255, d.g + r.g * through / 255), (byte)Mathf.Min(255, d.b + r.b * through / 255), 255);
            }
            return Keep(room, w, h);
        }

        private static Texture2D Keep(Color32[] room, int w, int h)
        {
            if (_whole == null || _whole.width != w || _whole.height != h) { if (_whole != null) UnityEngine.Object.Destroy(_whole); _whole = new Texture2D(w, h, TextureFormat.RGB24, false); }
            _whole.SetPixels32(room); _whole.Apply();
            return _whole;
        }

        private static Color32[] Grab(Camera cam, int w, int h)
        {
            var rt = new RenderTexture(w, h, 24); var before = cam.targetTexture;
            cam.targetTexture = rt;
            Canvas.ForceUpdateCanvases();
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0); tex.Apply();
            var pixels = tex.GetPixels32();
            RenderTexture.active = null; cam.targetTexture = before;
            UnityEngine.Object.Destroy(rt); UnityEngine.Object.Destroy(tex);
            return pixels;
        }
    }
}
