using System.IO;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

namespace PencilCase.EditorTools
{
    /// <summary>
    /// Makes the pictures smaller to download, only in browser builds. The photographed classroom gets a tighter compression,
    /// which is kept in the Web section of its import settings. The drawings cannot have that, because their joints sit on
    /// exact pixels and the format wants other sizes, so their colours are rounded a little, which packs much better.
    /// </summary>
    public sealed class WebTextures : AssetPostprocessor
    {
        private const string Art = "Assets/_Project/Art/";
        private const int Quality = 75, Step = 8;
        /// <summary>Some phones and older computers cannot show anything bigger in a browser.</summary>
        private const int Largest = 4096;

        public override uint GetVersion() => 4;

        /// <summary>For photographs. Returns whether anything changed. Bumps and the map of the sun are measurements and stay exact.</summary>
        public static bool Tighten(TextureImporter imp)
        {
            var map = IsMap(imp.assetPath);
            if (imp.textureType == TextureImporterType.NormalMap || map && imp.maxTextureSize <= Largest) return false;
            var web = imp.GetPlatformTextureSettings("WebGL");
            if (web.overridden) return false;
            web.overridden = true;
            web.maxTextureSize = Mathf.Min(imp.maxTextureSize, Largest);
            if (map) web.textureCompression = imp.textureCompression;
            else web.format = imp.DoesSourceTextureHaveAlpha() ? TextureImporterFormat.DXT5Crunched : TextureImporterFormat.DXT1Crunched;
            web.compressionQuality = Quality;
            imp.SetPlatformTextureSettings(web);
            return true;
        }

        private void OnPostprocessTexture(Texture2D picture)
        {
            if (context.selectedBuildTarget != BuildTarget.WebGL || !Loose(picture)) return;
            for (var mip = 0; mip < picture.mipmapCount; mip++)
            {
                var all = picture.GetPixels32(mip);
                for (var i = 0; i < all.Length; i++) all[i] = new Color32(Round(all[i].r), Round(all[i].g), Round(all[i].b), Round(all[i].a));
                picture.SetPixels32(all, mip);
            }
        }

        /// <summary>The big drawings, and photographs that cannot be compressed because that works in blocks of 4 pixels.</summary>
        private bool Loose(Texture2D picture)
        {
            foreach (var folder in Drawings) if (assetPath.StartsWith(Art + folder)) return !Soft.IsMatch(Path.GetFileNameWithoutExtension(assetPath));
            return assetPath.StartsWith(Art + "Diorama/") && !IsMap(assetPath) && (picture.width % 4 != 0 || picture.height % 4 != 0);
        }

        private static readonly string[] Drawings = { "Characters/", "Heroes/", "Title/", "Hud/", "Intro/", "Results/" };
        /// <summary>Soft light would show steps, and the numbers that say when a line is drawn have to stay exact.</summary>
        private static readonly Regex Soft = new Regex("Glow|Shadow|Bolt|When$");

        private static bool IsMap(string path) => Path.GetFileNameWithoutExtension(path) == "SunMap";

        /// <summary>To the nearest step. Black, white, clear and solid stay exactly that.</summary>
        private static byte Round(byte v) => (byte)(v > 255 - Step ? 255 : (v + Step / 2) / Step * Step);
    }
}
