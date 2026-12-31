using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace PencilCase.EditorTools
{
    /// <summary>Makes the browser version. Needs the Web Build Support module for this Unity version.</summary>
    public static class WebBuild
    {
        public const string Folder = "Builds/Web";
        /// <summary>A browser cannot use the fonts of the computer. The licence is next to the page, in Assets/WebGLTemplates.</summary>
        private const string FontPath = "Assets/_Project/Fonts/VarelaRound-Regular.ttf";

        /// <summary>Unity rewrites these during a build. They are put back, so a build leaves nothing to commit.</summary>
        private static readonly string[] Rewritten =
        {
            "Assets/DefaultVolumeProfile.asset",
            "Assets/UniversalRenderPipelineGlobalSettings.asset",
            "Assets/_Project/Settings/URP.asset",
        };

        [MenuItem("Pencil Case/Build For Browser", priority = 20)]
        public static void Run()
        {
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.WebGL, BuildTarget.WebGL))
                throw new InvalidOperationException("Add the Web Build Support module to this Unity version in Unity Hub first.");

            // Lets the compressed files load from any web server, without special headers.
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.template = "PROJECT:PencilCase"; // The page around the game: Assets/WebGLTemplates.

            var font = AssetDatabase.LoadAssetAtPath<Font>(FontPath);
            if (font == null) throw new InvalidOperationException("The font for browsers is missing: " + FontPath);

            AssetDatabase.SaveAssets(); // Anything being edited right now is kept.
            var before = Rewritten.Select(File.ReadAllBytes).ToArray();
            var splash = PlayerSettings.SplashScreen.show;
            var preloaded = PlayerSettings.GetPreloadedAssets();
            BuildReport report;
            try
            {
                // The page has its own loading screen, so Unity's dark splash straight after it would only look like a glitch.
                PlayerSettings.SplashScreen.show = false;
                PlayerSettings.SetPreloadedAssets(preloaded.Append(font).ToArray()); // Only this build carries the font.
                report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                {
                    scenes = EditorBuildSettingsScene.GetActiveSceneList(EditorBuildSettings.scenes),
                    locationPathName = Folder,
                    target = BuildTarget.WebGL,
                    targetGroup = BuildTargetGroup.WebGL,
                });
            }
            finally
            {
                PlayerSettings.SplashScreen.show = splash;
                PlayerSettings.SetPreloadedAssets(preloaded);
                AssetDatabase.SaveAssets(); // Write Unity's changes now, so that it does not do so after they are undone.
                for (var i = 0; i < Rewritten.Length; i++)
                {
                    File.WriteAllBytes(Rewritten[i], before[i]);
                    AssetDatabase.ImportAsset(Rewritten[i], ImportAssetOptions.ForceUpdate);
                }
            }
            if (report.summary.result != BuildResult.Succeeded)
                throw new InvalidOperationException("Browser build " + report.summary.result + " with " + report.summary.totalErrors + " errors.");
            Debug.Log("Browser build finished in " + Folder + ".");
        }
    }
}
