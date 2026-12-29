using System;
using System.Collections.Generic;
using System.IO;
using PencilCase.Game;
using PencilCase.Game.Config;
using PencilCase.Game.Input;
using PencilCase.Sim;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PencilCase.EditorTools
{
    /// <summary>
    /// Builds everything that would otherwise be wired by hand. Safe to run again: it only creates what is
    /// missing, so tuning done in the Inspector is never overwritten.
    /// </summary>
    public static class ProjectSetup
    {
        private const string Root = "Assets/_Project/";
        private const string ConfigPath = Root + "Config/GameConfig.asset";
        private const string SeatPath = Root + "Prefabs/SeatInput.prefab";
        private const string ScenePath = Root + "Scenes/Game.unity";
        private static readonly List<string> Notes = new List<string>();

        [MenuItem("Pencil Case/Set Up Project", priority = 0)]
        public static void Run()
        {
            Notes.Clear();
            foreach (var d in new[] { "Config", "Prefabs", "Materials", "Settings", "Scenes" }) Directory.CreateDirectory(Root + d);
            AssetDatabase.Refresh();
            if (PlayerSettings.companyName == "DefaultCompany") PlayerSettings.companyName = "Pencil Case";
            if (PlayerSettings.productName == "pencil-case-fight") PlayerSettings.productName = "Pencil Case Fight";
            UseNewInputSystem();
            ImportArt();
            SetUpUrp();
            var config = MakeConfig();
            MakeSeatPrefab();
            AssetDatabase.SaveAssets();
            MakeScene();

            config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
            var problem = config.content.Validate();
            if (problem != null) Notes.Add("PROBLEM: GameConfig: " + problem);
            Debug.Log("Pencil Case setup finished.\n" + (Notes.Count == 0 ? "Everything was already in place." : string.Join("\n", Notes)));
        }

        [MenuItem("Pencil Case/Reset Rules To Defaults", priority = 50)]
        public static void ResetContent()
        {
            if (!Application.isBatchMode && !EditorUtility.DisplayDialog("Reset rules?",
                "Replaces moves, enemies, waves and shared tuning in GameConfig with the defaults from code. Heroes are not changed.", "Reset", "Cancel")) return;
            var config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
            Undo.RecordObject(config, "Reset Rules");
            config.content = DefaultContent.Create();
            EditorUtility.SetDirty(config);
            AssetDatabase.SaveAssets();
            Debug.Log("GameConfig rules reset to defaults.");
        }

        [MenuItem("Pencil Case/Open Game Scene", priority = 1)]
        public static void OpenScene()
        {
            if (EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) EditorSceneManager.OpenScene(ScenePath);
        }

        /// <summary>Unity has no public setter for this, so it is written straight into Project Settings.</summary>
        private static void UseNewInputSystem()
        {
            var all = AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset");
            if (all.Length == 0) { Notes.Add("PROBLEM: could not read Project Settings. Set Player > Active Input Handling to 'Input System Package (New)' by hand."); return; }
            var so = new SerializedObject(all[0]);
            var p = so.FindProperty("activeInputHandler");
            if (p == null) { Notes.Add("PROBLEM: set Player > Active Input Handling to 'Input System Package (New)' by hand."); return; }
            if (p.intValue == 1) return;
            p.intValue = 1;
            so.ApplyModifiedPropertiesWithoutUndo();
            Notes.Add("Switched to the new Input System. RESTART UNITY once before pressing Play.");
        }

        private static void ImportArt()
        {
            foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { Root + "Art" }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var imp = (TextureImporter)AssetImporter.GetAtPath(path);
                if (imp.textureType == TextureImporterType.Sprite && imp.spriteImportMode == SpriteImportMode.Single) continue;
                imp.textureType = TextureImporterType.Sprite;
                imp.spriteImportMode = SpriteImportMode.Single;
                imp.spritePixelsPerUnit = 100;
                imp.mipmapEnabled = true;
                imp.alphaIsTransparency = true;
                var s = new TextureImporterSettings();
                imp.ReadTextureSettings(s);
                s.spriteMeshType = SpriteMeshType.FullRect;
                // Characters stand on their feet; effects are placed by their centre.
                var stands = path.Contains("/Heroes/") || path.EndsWith("Grunt.png") || path.EndsWith("Brute.png") || path.EndsWith("Boss.png") || path.EndsWith("Dummy.png");
                s.spriteAlignment = (int)(stands ? SpriteAlignment.BottomCenter : SpriteAlignment.Center);
                if (path.EndsWith("Paper.png")) s.wrapMode = TextureWrapMode.Repeat;
                imp.SetTextureSettings(s);
                imp.SaveAndReimport();
                Notes.Add("Imported " + Path.GetFileName(path));
            }
        }

        private static void SetUpUrp()
        {
            const string assetPath = Root + "Settings/URP.asset";
            var urp = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(assetPath);
            if (urp == null)
            {
                var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, Root + "Settings/URP Renderer.asset");
                ResourceReloader.ReloadAllNullIn(renderer, UniversalRenderPipelineAsset.packagePath);
                EditorUtility.SetDirty(renderer);
                urp = UniversalRenderPipelineAsset.Create(renderer);
                AssetDatabase.CreateAsset(urp, assetPath);
                Notes.Add("Created the URP asset.");
            }
            if (GraphicsSettings.defaultRenderPipeline == null) GraphicsSettings.defaultRenderPipeline = urp;
            var level = QualitySettings.GetQualityLevel();
            for (var i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                if (QualitySettings.renderPipeline == null) QualitySettings.renderPipeline = urp;
            }
            QualitySettings.SetQualityLevel(level, false);
        }

        private static T Make<T>(string path, Func<T> create) where T : UnityEngine.Object
        {
            var existing = AssetDatabase.LoadAssetAtPath<T>(path);
            if (existing != null) return existing;
            var made = create();
            AssetDatabase.CreateAsset(made, path);
            Notes.Add("Created " + Path.GetFileName(path));
            return made;
        }

        private static Sprite Art(string name)
        {
            var s = AssetDatabase.LoadAssetAtPath<Sprite>(Root + "Art/" + name + ".png");
            if (s == null) Notes.Add("PROBLEM: missing art " + name);
            return s;
        }

        private static GameConfig MakeConfig()
        {
            var material = Make(Root + "Materials/Cutout.mat", () =>
            {
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(Root + "Shaders/Cutout.shader");
                if (shader == null) throw new InvalidOperationException("Cutout.shader did not import.");
                return new Material(shader);
            });

            var stats = DefaultContent.Heroes();
            var files = new[] { "SunflowerDragon", "Unicorny", "Potato", "FireIceKiwi" };
            var feels = new[] { "Balanced all-rounder.", "Quick: slightly faster feet and attacks.", "Heavy hitter: slightly stronger hits and launches.", "Long reach: fire-and-ice tail sweeps." };
            var heights = new[] { 2.1f, 1.95f, 1.6f, 1.95f };
            var heroes = new CharacterProfile[4];
            for (var i = 0; i < heroes.Length; i++)
            {
                var n = i;
                heroes[i] = Make(Root + "Config/Hero_" + files[i] + ".asset", () =>
                {
                    var p = ScriptableObject.CreateInstance<CharacterProfile>();
                    p.displayName = DefaultContent.HeroNames[n]; p.feel = feels[n];
                    p.moveSpeed = stats[n].MoveSpeed; p.attackPower = stats[n].AttackPower;
                    p.attackSpeed = stats[n].AttackSpeed; p.attackRange = stats[n].AttackRange;
                    p.sprite = Art("Heroes/" + files[n]); p.artHeight = heights[n];
                    return p;
                });
            }

            return Make(ConfigPath, () =>
            {
                var c = ScriptableObject.CreateInstance<GameConfig>();
                c.content = DefaultContent.Create();
                c.heroes = heroes;
                c.cutout = material;
                c.enemies = new[]
                {
                    new EnemyLook { kind = EnemyKind.Grunt, sprite = Art("Placeholders/Grunt"), artHeight = 1.75f },
                    new EnemyLook { kind = EnemyKind.Brute, sprite = Art("Placeholders/Brute"), artHeight = 2.5f },
                    new EnemyLook { kind = EnemyKind.Boss, sprite = Art("Placeholders/Boss"), artHeight = 3.5f },
                    new EnemyLook { kind = EnemyKind.Dummy, sprite = Art("Placeholders/Dummy"), artHeight = 1.75f }
                };
                c.disc = Art("Placeholders/Disc"); c.ring = Art("Placeholders/Ring"); c.square = Art("Placeholders/Square");
                c.swoosh = Art("Placeholders/Swoosh"); c.heart = Art("Placeholders/Heart"); c.paper = Art("Placeholders/Paper");
                return c;
            });
        }

        private static void MakeSeatPrefab()
        {
            if (AssetDatabase.LoadAssetAtPath<GameObject>(SeatPath) != null) return;
            var actions = AssetDatabase.LoadAssetAtPath<InputActionAsset>(Root + "Input/PencilCase.inputactions");
            if (actions == null) throw new InvalidOperationException("PencilCase.inputactions did not import.");
            var go = new GameObject("SeatInput");
            go.SetActive(false); // Stops PlayerInput from pairing with a device while it is being built.
            var pi = go.AddComponent<PlayerInput>();
            pi.actions = actions;
            pi.defaultActionMap = "Gameplay";
            pi.neverAutoSwitchControlSchemes = true;
            pi.notificationBehavior = PlayerNotifications.InvokeCSharpEvents;
            go.AddComponent<SeatInput>();
            go.SetActive(true);
            PrefabUtility.SaveAsPrefabAsset(go, SeatPath);
            UnityEngine.Object.DestroyImmediate(go);
            Notes.Add("Created SeatInput.prefab");
        }

        private static void MakeScene()
        {
            if (!File.Exists(ScenePath))
            {
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                // Loaded only now: opening a new scene unloads assets nothing refers to yet.
                var config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
                var seat = AssetDatabase.LoadAssetAtPath<GameObject>(SeatPath);
                var cam = new GameObject("Main Camera") { tag = "MainCamera" };
                var camera = cam.AddComponent<Camera>();
                camera.orthographic = true;
                cam.AddComponent<AudioListener>();

                var game = new GameObject("Game");
                var manager = game.AddComponent<PlayerInputManager>();
                manager.joinBehavior = PlayerJoinBehavior.JoinPlayersManually;
                manager.notificationBehavior = PlayerNotifications.InvokeCSharpEvents;
                manager.playerPrefab = seat;
                game.AddComponent<InputHub>();
                var runner = game.AddComponent<GameRunner>();
                var so = new SerializedObject(runner);
                so.FindProperty("config").objectReferenceValue = config;
                so.FindProperty("gameCamera").objectReferenceValue = camera;
                so.ApplyModifiedPropertiesWithoutUndo();
                if (so.FindProperty("config").objectReferenceValue == null || manager.playerPrefab == null)
                    Notes.Add("PROBLEM: the Game object is missing its config or seat prefab. See docs/SCENE_WIRING.md.");
                EditorSceneManager.SaveScene(scene, ScenePath);
                Notes.Add("Created Game.unity");
            }
            if (EditorBuildSettings.scenes.Length == 0 || EditorBuildSettings.scenes[0].path != ScenePath)
                EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        }
    }
}
