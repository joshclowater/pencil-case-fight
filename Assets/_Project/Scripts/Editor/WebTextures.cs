using System.IO;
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

        public override uint GetVersion() => 2;

        /// <summary>For photographs. Bumps and the map of the sun are measurements and stay exact.</summary>
        public static void Tighten(TextureImporter imp)
        {
            if (imp.textureType == TextureImporterType.NormalMap || IsMap(imp.assetPath)) return;
            var web = imp.GetPlatformTextureSettings("WebGL");
            web.overridden = true;
            web.maxTextureSize = imp.maxTextureSize;
            web.format = imp.DoesSourceTextureHaveAlpha() ? TextureImporterFormat.DXT5Crunched : TextureImporterFormat.DXT1Crunched;
            web.compressionQuality = Quality;
            imp.SetPlatformTextureSettings(web);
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
        private bool Loose(Texture2D picture) =>
            assetPath.StartsWith(Art + "Characters/") || assetPath.StartsWith(Art + "Heroes/") || assetPath.StartsWith(Art + "Title/") ||
            assetPath.StartsWith(Art + "Diorama/") && !IsMap(assetPath) && (picture.width % 4 != 0 || picture.height % 4 != 0);

        private static bool IsMap(string path) => Path.GetFileNameWithoutExtension(path) == "SunMap";

        /// <summary>To the nearest step. Black, white, clear and solid stay exactly that.</summary>
        private static byte Round(byte v) => (byte)(v > 255 - Step ? 255 : (v + Step / 2) / Step * Step);
    }
}
