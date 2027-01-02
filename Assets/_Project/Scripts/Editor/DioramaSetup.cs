using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PencilCase.EditorTools
{
    /// <summary>The part of the setup command that builds the 3D classroom: import settings, materials, light and lens. Like the rest, it only adds what is missing.</summary>
    public static class DioramaSetup
    {
        private const string Root = "Assets/_Project/", Art = Root + "Art/Diorama/", FilmPath = Root + "Settings/Film.asset", Done = "pencil-case";
        /// <summary>In the order the config wants them, with how shiny each one is.</summary>
        private static readonly (string name, float smooth, float metal)[] Finishes = { ("Matte", 0.14f, 0f), ("Satin", 0.45f, 0f), ("Gloss", 0.92f, 0f), ("Metal", 0.72f, 1f) };

        // ---- Light and lens ----

        /// <summary>Real light needs linear colours, soft shadows and the effects that come after the picture. Older projects have none of these.</summary>
        public static void Film(List<string> notes)
        {
            if (PlayerSettings.colorSpace != ColorSpace.Linear) { PlayerSettings.colorSpace = ColorSpace.Linear; notes.Add("Switched to linear colours."); }
            if (File.Exists(FilmPath)) return; // Set up before. From then on these settings are yours.
            var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(Root + "Settings/URP.asset");
            var so = urp != null ? new SerializedObject(urp) : null;
            var renderer = so?.FindProperty("m_RendererDataList.Array.data[0]")?.objectReferenceValue as UniversalRendererData;
            if (renderer == null) { notes.Add("PROBLEM: the URP asset or its renderer is missing, so there is no light."); return; }
            if (renderer.postProcessData == null) renderer.postProcessData = AssetDatabase.LoadAssetAtPath<PostProcessData>("Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.asset");
            EditorUtility.SetDirty(renderer);
            urp.msaaSampleCount = 4;
            urp.shadowDistance = 40f; urp.shadowCascadeCount = 1; urp.mainLightShadowmapResolution = 4096;
            so.Update();
            so.FindProperty("m_SoftShadowsSupported").boolValue = true;
            so.FindProperty("m_SoftShadowQuality").intValue = (int)SoftShadowQuality.High;
            so.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(urp);
            notes.Add("Set up soft shadows and depth of field.");
        }

        private static VolumeProfile MakeFilm()
        {
            var film = AssetDatabase.LoadAssetAtPath<VolumeProfile>(FilmPath);
            if (film != null) return film;
            film = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(film, FilmPath);
            T Add<T>() where T : VolumeComponent { var c = film.Add<T>(); c.name = typeof(T).Name; AssetDatabase.AddObjectToAsset(c, film); return c; }
            var lens = Add<DepthOfField>();
            lens.mode.Override(DepthOfFieldMode.Bokeh);
            // The path is between 16.7 and 21.5 away and stays sharp, and so does what stands right behind it. The room is 30 away.
            lens.focusDistance.Override(20f); lens.focalLength.Override(300f); lens.aperture.Override(5.6f);
            var dim = Add<Vignette>();
            dim.color.Override(new Color(0.22f, 0.11f, 0.05f)); dim.intensity.Override(0.12f); dim.smoothness.Override(0.55f);
            EditorUtility.SetDirty(film);
            return film;
        }

        // ---- Models and pictures ----

        public static void Import(List<string> notes)
        {
            Directory.CreateDirectory(Root + "Materials/Finishes");
            var shader = AssetDatabase.LoadAssetAtPath<Shader>(Root + "Shaders/Diorama.shader");
            if (shader == null) throw new InvalidOperationException("Diorama.shader did not import.");
            foreach (var f in Finishes)
                Material("Finishes/" + f.name, "Diorama", m => { m.SetFloat("_Smoothness", f.smooth); m.SetFloat("_Metallic", f.metal); m.renderQueue = (int)RenderQueue.Transparent; }, notes);

            foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { Art.TrimEnd('/') }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var imp = (TextureImporter)AssetImporter.GetAtPath(path);
                if (imp.userData == Done) // From then on they are yours to change.
                {
                    if (WebTextures.Tighten(imp)) imp.SaveAndReimport(); // Only pictures from before there was a browser version need this.
                    continue;
                }
                bool bumps = imp.textureType == TextureImporterType.NormalMap || Path.GetFileNameWithoutExtension(path).EndsWith("Normal"), wall = path.Contains("/Backdrops/") || path.Contains("/Level"), clear = path.EndsWith(".png");
                var type = bumps ? TextureImporterType.NormalMap : TextureImporterType.Default;
                const TextureWrapMode wrap = TextureWrapMode.Clamp;
                imp.GetSourceTextureWidthAndHeight(out var wide, out var high);
                var size = wall ? Mathf.Max(wide, high) > 4096 ? 8192 : 4096 : bumps ? 1024 : 2048; // A long thing has the pictures of both its sides next to its own.
                // Pictures with smaller copies are only compressed when their sides are powers of two. Photographs are shown at the size they were taken.
                var fit = wall ? TextureImporterNPOTScale.None : TextureImporterNPOTScale.ToNearest;
                imp.textureType = type; imp.wrapMode = wrap; imp.anisoLevel = 1; imp.maxTextureSize = size; imp.mipmapEnabled = !wall; imp.npotScale = fit;
                imp.textureCompression = TextureImporterCompression.CompressedHQ; imp.userData = Done; imp.alphaIsTransparency = clear;
                WebTextures.Tighten(imp);
                imp.SaveAndReimport();
                notes.Add("Imported " + Path.GetFileName(path));
            }

            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { Art + "Props" }.Concat(Levels.Select(l => Art + l.folder)).Where(AssetDatabase.IsValidFolder).ToArray()))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var imp = (ModelImporter)AssetImporter.GetAtPath(path);
                if (imp.userData == Done) continue;
                imp.importAnimation = false; imp.importCameras = false; imp.importLights = false; imp.animationType = ModelImporterAnimationType.None;
                imp.importTangents = ModelImporterTangents.CalculateMikk; imp.meshCompression = ModelImporterMeshCompression.Medium;
                imp.userData = Done;
                if (path.Contains("/Level")) { imp.materialImportMode = ModelImporterMaterialImportMode.None; imp.importTangents = ModelImporterTangents.None; imp.meshCompression = ModelImporterMeshCompression.Off; imp.SaveAndReimport(); continue; }
                imp.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
                foreach (var f in Finishes)
                {
                    var slot = new AssetImporter.SourceAssetIdentifier(typeof(Material), f.name);
                    if (!imp.GetExternalObjectMap().ContainsKey(slot)) imp.AddRemap(slot, AssetDatabase.LoadAssetAtPath<Material>(Root + "Materials/Finishes/" + f.name + ".mat"));
                }
                imp.SaveAndReimport();
                notes.Add("Imported " + Path.GetFileName(path));
            }
        }

        private static Material Material(string name, string shader, Action<Material> tune, List<string> notes)
        {
            var path = Root + "Materials/" + name + ".mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m != null) return m;
            m = new Material(AssetDatabase.LoadAssetAtPath<Shader>(Root + "Shaders/" + shader + ".shader"));
            tune?.Invoke(m);
            AssetDatabase.CreateAsset(m, path);
            notes.Add("Created " + Path.GetFileName(path));
            return m;
        }

        // ---- The config ----

        /// <summary>
        /// Where the photographs of each level are, and its far walls, one per zone, with where they begin and how far away they stand. Then what
        /// was stolen, how big it is, and where the boss runs past with it.
        /// </summary>
        private static readonly (string folder, string rules, string[] walls, float[] from, float[] away, float[] floor, string treasure, Vector2 size, float cameo)[] Levels =
        {
            // Behind the desk is the whole room. Everywhere else a shelf or a wall stands right behind the path.
            ("Level", "level.json", new[] { "Desk", "Cubby", "Sill", "ArtTable", "Throne" }, new float[0], new[] { 8f, 0f, 0f, 0f, 0f }, new float[0], "PencilCase", new Vector2(4.2f, 1.28f), 121f),
            // The first wall is seen through the door of the classroom. It runs on until the corner of the hallway hides the next one. The one behind the water fountain begins early, behind the last locker.
            ("Level2", "level2.json", new[] { "Tray", "Hooks", "Lockers", "Fountain", "Trophy" }, new[] { -20f, 31.5f, 62f, 96f, 139f }, new[] { 6f, 0f, 0f, 0f, 0f }, new float[0], "HallPass", new Vector2(2.3f, 1.3f), 109.5f),
            // The first two are one long room, so they stand on the same floor although the path climbs in front of them. The last one hangs a little lower, or the players' cards would hide what is written on it. The one of the dish return is hidden behind real tiles.
            ("Level3", "level3.json", new[] { "Bench", "Table", "Serving", "Belt", "Counter" }, new[] { -20f, 30f, 68f, 108f, 144f }, new[] { 8f, 8f, 3f, 4f, 9f }, new[] { 1.2f, 1.2f, 3.4f, 0.8f, 0.9f }, "Spork", new Vector2(3.2f, 0.8f), 111.5f)
        };

        /// <summary>Fills only empty slots, so models and pictures you have swapped in yourself are kept.</summary>
        public static void Fill(DioramaSet d, List<string> notes)
        {
            if (d.photoGround == null) d.photoGround = Material("PhotoGround", "Photo", null, notes);
            if (d.photo == null) d.photo = Material("Photo", "Photo", m => { m.SetFloat("_Kind", 1f); m.renderQueue = (int)RenderQueue.Transparent; }, notes);
            if (d.photoCard == null) d.photoCard = Material("PhotoCard", "Photo", m => { m.SetFloat("_Kind", 2f); m.SetFloat("_Test", (float)CompareFunction.Always); m.renderQueue = (int)RenderQueue.Transparent; }, notes);
            if (d.backdrop == null) d.backdrop = Material("Backdrop", "Backdrop", null, notes);
            if (d.edge == null) d.edge = Material("Edge", "Edge", null, notes);
            if (d.film == null) d.film = MakeFilm();
            if (d.finishes == null || d.finishes.Length < Finishes.Length) Array.Resize(ref d.finishes, Finishes.Length);
            for (var i = 0; i < Finishes.Length; i++) if (d.finishes[i] == null) d.finishes[i] = AssetDatabase.LoadAssetAtPath<Material>(Root + "Materials/Finishes/" + Finishes[i].name + ".mat");

            Grow(ref d.levels, Levels.Length);
            for (var n = 0; n < Levels.Length; n++)
            {
                var l = d.levels[n]; var walls = Levels[n].walls;
                if (l.backdrops == null || l.backdrops.Length < walls.Length) Array.Resize(ref l.backdrops, walls.Length);
                for (var i = 0; i < walls.Length; i++) if (l.backdrops[i] == null) l.backdrops[i] = Load<Texture2D>("Backdrops/" + walls[i] + ".jpg", notes);
                if (l.wallFrom == null || l.wallFrom.Length == 0) l.wallFrom = (float[])Levels[n].from.Clone();
                if (l.wallAway == null || l.wallAway.Length == 0) l.wallAway = (float[])Levels[n].away.Clone();
                if (l.wallFloor == null || l.wallFloor.Length == 0) l.wallFloor = (float[])Levels[n].floor.Clone();
                if (string.IsNullOrEmpty(l.treasure)) { l.treasure = Levels[n].treasure; l.treasureSize = Levels[n].size; l.cameoAt = Levels[n].cameo; }
                ReadLevel(l, Levels[n].folder, notes);
            }
            Props(ref d.extras, Enum.GetNames(typeof(Extra)), notes);
        }

        private static void Grow<T>(ref T[] list, int count) where T : new()
        {
            list ??= new T[0];
            if (list.Length < count) Array.Resize(ref list, count);
            for (var i = 0; i < list.Length; i++) if (list[i] == null) list[i] = new T();
        }

        [Serializable] private sealed class Index { public Entry[] parts; }
        [Serializable] private sealed class Entry { public string name, order; public float x0, x1, z, x, y, depth, width, height, deep; public int block; public bool clear; }

        /// <summary>The list of parts comes from the photographs, so it is read again every time.</summary>
        private static void ReadLevel(LevelArt l, string folder, List<string> notes)
        {
            var index = Load<TextAsset>(folder + "/index.json", notes);
            if (index == null) return;
            var parts = JsonUtility.FromJson<Index>(index.text).parts; l.parts = new LevelPart[parts.Length];
            for (var i = 0; i < parts.Length; i++)
            {
                var e = parts[i];
                l.parts[i] = new LevelPart
                {
                    name = e.name, order = (PartOrder)Enum.Parse(typeof(PartOrder), e.order, true), clear = e.clear, block = e.block, x0 = e.x0, x1 = e.x1, z = e.z,
                    foot = new Vector3(e.x, e.y, e.depth), size = new Vector3(e.width, e.height, e.deep),
                    model = Load<GameObject>(folder + "/" + e.name + ".fbx", notes), photo = Load<Texture2D>(folder + "/" + e.name + (e.clear ? ".png" : ".jpg"), notes)
                };
            }
            l.sunMap = Load<Texture2D>(folder + "/SunMap.jpg", notes);
        }

        [Serializable] private sealed class Rules { public List<RuleGround> ground = new List<RuleGround>(); public List<RuleBlock> blocks = new List<RuleBlock>(); public List<RuleSurface> surfaces = new List<RuleSurface>(); }
        [Serializable] private sealed class RuleGround { public string kind; public float x, y, zMin, zMax; }
        [Serializable] private sealed class RuleBlock { public string kind; public float x0, x1, z0, z1, top0, top1; public bool breaks; }
        [Serializable] private sealed class RuleSurface { public string kind; public float x, z, halfX, halfZ; }

        /// <summary>Tells level.py where everything stands in every level. Run it after changing a stage in GameConfig, and then photograph.py.</summary>
        [MenuItem("Pencil Case/Export Level For Blender", priority = 53)]
        public static void ExportLevel()
        {
            var all = AssetDatabase.LoadAssetAtPath<GameConfig>(Root + "Config/GameConfig.asset").content.Levels;
            for (var i = 0; i < Math.Min(all.Length, Levels.Length); i++) Export(all[i].Stage, "Tools/Art/diorama/" + Levels[i].rules);
        }

        private static void Export(StageDef stage, string file)
        {
            var r = new Rules();
            foreach (var g in stage.Ground) r.ground.Add(new RuleGround { kind = g.Kind.ToString(), x = g.X, y = g.Y, zMin = g.ZMin, zMax = g.ZMax });
            foreach (var b in stage.Blocks) r.blocks.Add(new RuleBlock { kind = b.Kind.ToString(), x0 = b.X0, x1 = b.X1, z0 = b.Z0, z1 = b.Z1, top0 = b.Top0, top1 = b.Top1, breaks = b.Hits > 0 });
            foreach (var s in stage.Surfaces) r.surfaces.Add(new RuleSurface { kind = s.Kind.ToString(), x = s.X, z = s.Z, halfX = s.HalfX, halfZ = s.HalfZ });
            File.WriteAllText(file, JsonUtility.ToJson(r, true));
            Debug.Log("Wrote " + file + ". Now run photograph.py to photograph that level again.");
        }

        private static void Props(ref PropArt[] list, string[] names, List<string> notes)
        {
            Grow(ref list, names.Length);
            for (var i = 0; i < names.Length; i++)
            {
                if (list[i].model == null) list[i].model = Load<GameObject>("Props/" + names[i] + ".fbx", notes);
                if (list[i].color == null) list[i].color = Load<Texture2D>("Props/" + names[i] + ".jpg", notes);
                if (list[i].bumps == null) list[i].bumps = Load<Texture2D>("Props/" + names[i] + "Normal.jpg", notes);
            }
        }

        private static T Load<T>(string file, List<string> notes) where T : UnityEngine.Object
        {
            var x = AssetDatabase.LoadAssetAtPath<T>(Art + file);
            if (x == null) notes.Add("PROBLEM: missing art Diorama/" + file);
            return x;
        }
    }
}
