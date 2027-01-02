using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using PencilCase.Game.Config;
using PencilCase.Game.Web;
using PencilCase.Sim;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace PencilCase.EditorTools
{
    /// <summary>Makes the browser version. Needs the Web Build Support module for this Unity version.</summary>
    public static class WebBuild
    {
        public const string Folder = "Builds/Web";

        private const string ConfigPath = "Assets/_Project/Config/GameConfig.asset", Temporary = "Assets/_Project/WebTemporary", Packs = "Builds/WebPacks", PackFolder = "Level";

        /// <summary>Unity rewrites these during a build. They are put back, so a build leaves nothing to commit.</summary>
        private static readonly string[] Rewritten =
        {
            "Assets/DefaultVolumeProfile.asset",
            "Assets/UniversalRenderPipelineGlobalSettings.asset",
            "Assets/_Project/Settings/URP.asset",
            // By this command itself: see Split.
            ConfigPath,
            "Assets/_Project/Config/Hero_FireIceKiwi.asset", "Assets/_Project/Config/Hero_Potato.asset", "Assets/_Project/Config/Hero_SunflowerDragon.asset", "Assets/_Project/Config/Hero_Unicorny.asset",
        };

        [MenuItem("Pencil Case/Build For Browser", priority = 20)]
        public static void Run()
        {
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.WebGL, BuildTarget.WebGL))
                throw new InvalidOperationException("Add the Web Build Support module to this Unity version in Unity Hub first.");

            // Lets the compressed files load from any web server, without special headers.
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.nameFilesAsHashes = true; // Or a browser mixes files it kept from an older version with new ones.
            PlayerSettings.WebGL.template = "PROJECT:PencilCase"; // The page around the game: Assets/WebGLTemplates.

            AssetDatabase.SaveAssets(); // Anything being edited right now is kept.
            var before = Rewritten.Select(File.ReadAllBytes).ToArray();
            var splash = PlayerSettings.SplashScreen.show;
            BuildReport report;
            try
            {
                var packs = Split();
                if (Directory.Exists(Folder + "/Build")) Directory.Delete(Folder + "/Build", true); // Files of earlier builds, which had other names.
                // The page has its own loading screen, so Unity's dark splash straight after it would only look like a glitch.
                PlayerSettings.SplashScreen.show = false;
                report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                {
                    scenes = EditorBuildSettingsScene.GetActiveSceneList(EditorBuildSettings.scenes),
                    locationPathName = Folder,
                    target = BuildTarget.WebGL,
                    targetGroup = BuildTargetGroup.WebGL,
                    assetBundleManifestPath = Packs + "/" + Path.GetFileName(Packs) + ".manifest", // Keeps what only the packs need.
                });
                var to = Folder + "/" + PackFolder;
                if (Directory.Exists(to)) Directory.Delete(to, true); // Packs of earlier builds.
                Directory.CreateDirectory(to);
                foreach (var p in packs) File.Copy(Packs + "/" + p.Key, Folder + "/" + p.Value);
            }
            finally
            {
                AssetDatabase.DeleteAsset(Temporary);
                PlayerSettings.SplashScreen.show = splash;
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

        /// <summary>
        /// Packs the art that the title does not need into files of their own and takes it out of the config, so that the game
        /// starts sooner. LateArt fetches it again. Returns where each file goes, in the order they are needed.
        /// </summary>
        private static List<KeyValuePair<string, string>> Split()
        {
            var config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath); var levels = config.art.diorama.levels;
            Pack scene = new Pack("scene", config), desk = new Pack("desk", config), far = new Pack("far", config);
            var packs = new List<Pack> { scene, desk, far }; // In the order LateArt expects.
            for (var l = 1; l < levels.Length; l++) packs.Add(new Pack("level" + (l + 1), config));
            AssetDatabase.DeleteAsset(Temporary);
            AssetDatabase.CreateFolder(Path.GetDirectoryName(Temporary), Path.GetFileName(Temporary));

            foreach (var f in typeof(IntroSet).GetFields())
            {
                var path = "art/intro/" + f.Name;
                if (f.GetValue(config.art.intro) is Array list) for (var i = 0; i < list.Length; i++) scene.Add(path + "/" + i);
                else if (f.FieldType != typeof(Material) && f.FieldType != typeof(TextAsset)) scene.Add(path); // Those two are read right at the start.
            }
            scene.Add("sound/introMusic");

            for (var l = 0; l < levels.Length; l++)
            {
                var place = LateArt.Levels + l + "/"; var later = l > 0 ? packs[2 + l] : null;
                for (var i = 0; i < levels[l].parts.Length; i++)
                {
                    var p = levels[l].parts[i]; var anywhere = p.order == PartOrder.Loose && p.block < 0;
                    if (p.model == null || p.photo == null || l == 0 && (p.name == levels[0].treasure || !anywhere && p.x0 < LateArt.TitleEnd)) continue;
                    var pack = later ?? (anywhere || p.x0 < LateArt.DeskEnd ? desk : far); var part = place + LateArt.Parts + "/" + i;
                    pack.Add(part + "/model", Bare(p.model, l + "-" + i)); pack.Add(part + "/photo", Fitting(p.photo, l + "-" + i));
                }
                for (var i = l == 0 ? 1 : 0; i < levels[l].backdrops.Length; i++) (later ?? (i < LateArt.DeskWalls ? desk : far)).Add(place + LateArt.Walls + "/" + i);
                later?.Add(place + nameof(LevelArt.sunMap));
                if (l < config.art.levelNames.Length) (later ?? far).Add("art/" + nameof(ArtSet.levelNames) + "/" + l);
            }
            // These three are in the title scene.
            var title = new[] { EnemyKind.Boss, EnemyKind.Brute, EnemyKind.Grunt };
            for (var i = 0; i < config.enemies.Length; i++)
            {
                if (title.Contains(config.enemies[i].kind)) continue;
                var (level, x) = First(config.content, config.enemies[i].kind); var pack = level > 0 ? packs[2 + level] : x < LateArt.DeskEnd ? desk : far;
                pack.Add("enemies/" + i + "/" + nameof(EnemyLook.rig)); pack.Add("enemies/" + i + "/" + nameof(EnemyLook.bossFrame));
            }

            foreach (var n in new[] { nameof(ArtSet.levelClear), nameof(ArtSet.ruler), nameof(ArtSet.scoreCard), nameof(ArtSet.scoreCardEdge), nameof(ArtSet.burst), nameof(ArtSet.ribbon) }) far.Add("art/" + n);
            for (var i = 0; i < config.heroes.Length; i++) far.Add("heroes/" + i + "/" + nameof(CharacterProfile.sticker));

            Directory.CreateDirectory(Packs);
            var made = BuildPipeline.BuildAssetBundles(Packs, packs.Select(p => p.Build).ToArray(), BuildAssetBundleOptions.ChunkBasedCompression | BuildAssetBundleOptions.StrictMode, BuildTarget.WebGL);
            if (made == null) throw new InvalidOperationException("Could not pack the art that is loaded later.");
            // The name changes with what is inside, so a browser never mixes an old file with a new game.
            var files = packs.Select(p => new KeyValuePair<string, string>(p.Name, PackFolder + "/" + p.Name + "-" + made.GetAssetBundleHash(p.Name).ToString().Substring(0, 12) + ".pack")).ToList();

            config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath); // Packing loads everything anew.
            foreach (var name in packs.SelectMany(p => p.Names)) ArtPath.Set(config, name, null);
            config.later = files.Select(f => f.Value).ToArray();
            EditorUtility.SetDirty(config);
            foreach (var h in config.heroes) EditorUtility.SetDirty(h);
            AssetDatabase.SaveAssets();
            return files;
        }

        /// <summary>The level and the place where this enemy comes up for the first time. Ones that are never in a fight are only for training.</summary>
        private static (int level, float x) First(GameContent content, EnemyKind kind)
        {
            for (var l = 0; l < content.Levels.Length; l++)
            {
                var at = content.Levels[l].Arenas.Where(a => a.Waves.Any(w => w.Groups.Concat(w.Helpers).Any(g => g.Kind == kind))).Select(a => a.LockX).ToArray();
                if (at.Length > 0) return (l, at.Min());
            }
            return (0, 0f);
        }

        /// <summary>
        /// Null if the photograph is fine as it is. Otherwise a copy in a shape that can be compressed, which works in blocks of 4 pixels.
        /// It is only stretched, and shown exactly as large as before.
        /// </summary>
        private static Texture2D Fitting(Texture2D photo, string name)
        {
            if (photo.width % 4 == 0 && photo.height % 4 == 0) return null;
            var from = AssetDatabase.GetAssetPath(photo); var to = Temporary + "/" + name + Path.GetExtension(from);
            AssetDatabase.CopyAsset(from, to);
            var imp = (TextureImporter)AssetImporter.GetAtPath(to);
            imp.npotScale = TextureImporterNPOTScale.ToLarger;
            imp.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(to);
        }

        /// <summary>The shape without its materials, stored a little tighter. The game brings its own, and the ones in the file would drag their shaders along.</summary>
        private static GameObject Bare(GameObject model, string name)
        {
            var copy = UnityEngine.Object.Instantiate(model);
            foreach (var r in copy.GetComponentsInChildren<Renderer>(true)) r.sharedMaterials = new Material[1];
            foreach (var f in copy.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = UnityEngine.Object.Instantiate(f.sharedMesh);
                MeshUtility.SetMeshCompression(mesh, ModelImporterMeshCompression.Low); // More would shift the photograph on it.
                AssetDatabase.CreateAsset(mesh, AssetDatabase.GenerateUniqueAssetPath(Temporary + "/" + name + ".asset"));
                f.sharedMesh = mesh;
            }
            var bare = PrefabUtility.SaveAsPrefabAsset(copy, Temporary + "/" + name + ".prefab");
            UnityEngine.Object.DestroyImmediate(copy);
            return bare;
        }

        /// <summary>One file. What is in it is named after its place in the config.</summary>
        private sealed class Pack
        {
            public readonly string Name;
            public readonly List<string> Names = new List<string>();
            private readonly List<string> _paths = new List<string>();
            private readonly GameConfig _config;
            public Pack(string name, GameConfig config) { Name = name; _config = config; }

            /// <summary>Empty places stay empty. Instead goes into the file in place of what is there.</summary>
            public void Add(string name, UnityEngine.Object instead = null)
            {
                var asset = instead != null ? instead : ArtPath.Get(_config, name) as UnityEngine.Object;
                if (asset == null) return;
                Names.Add(name); _paths.Add(AssetDatabase.GetAssetPath(asset));
            }

            public AssetBundleBuild Build => new AssetBundleBuild { assetBundleName = Name, assetNames = _paths.ToArray(), addressableNames = Names.ToArray() };
        }
    }
}
