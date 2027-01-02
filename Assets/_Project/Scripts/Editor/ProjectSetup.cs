using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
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
            if (TooOld()) return;
            foreach (var d in new[] { "Config", "Prefabs", "Materials", "Settings", "Scenes" }) Directory.CreateDirectory(Root + d);
            AssetDatabase.Refresh();
            if (PlayerSettings.companyName == "DefaultCompany") PlayerSettings.companyName = "Pencil Case";
            if (PlayerSettings.productName == "pencil-case-fight") PlayerSettings.productName = "Pencil Case Fight";
            UseNewInputSystem();
            ImportArt();
            ImportSounds();
            SetUpUrp();
            DioramaSetup.Film(Notes);
            DioramaSetup.Import(Notes);
            var config = MakeConfig();
            MakeSeatPrefab();
            AssetDatabase.SaveAssets();
            MakeScene();

            config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
            var problem = config.content.Validate();
            if (problem != null) Notes.Add("PROBLEM: GameConfig: " + problem);
            else if (config.content.Levels.Length < DefaultContent.Create().Levels.Length)
                Notes.Add("PROBLEM: This GameConfig is older and has fewer levels than the game. Pencil Case > Reset Rules To Defaults adds the new ones, but replaces your own changes to the rules.");
            Debug.Log("Pencil Case setup finished.\n" + (Notes.Count == 0 ? "Everything was already in place." : string.Join("\n", Notes)));
        }

        /// <summary>Saving a config from before there were several levels would throw away its stage and fights, so nothing is touched then.</summary>
        private static bool TooOld()
        {
            var old = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
            if (old == null || old.content == null || old.content.Levels != null && old.content.Levels.Length > 0) return false;
            Debug.LogError("PROBLEM: This GameConfig has no levels. In an older one the Stage and Arenas were directly under Content; now they belong to Content > Levels. " +
                           "Nothing was changed. Take GameConfig.asset from main and put your own changes in again, or run Pencil Case > Reset Rules To Defaults.");
            return true;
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

        /// <summary>For after the drawings are cut differently. Rigs are changed in place, so everything that uses them keeps working.</summary>
        [MenuItem("Pencil Case/Reset Hero Rigs To Defaults", priority = 51)]
        public static void ResetHeroRigs()
        {
            if (!Application.isBatchMode && !EditorUtility.DisplayDialog("Reset hero rigs?",
                "Replaces the joints and parts of all four heroes with the defaults from code. Changes made to them in the Inspector are lost.", "Reset", "Cancel")) return;
            Notes.Clear();
            AssetDatabase.Refresh();
            ImportArt();
            for (var i = 0; i < Files.Length; i++)
            {
                var n = i; var path = Root + "Config/Rigs/" + Files[i] + ".asset";
                var rig = Make(path, () => HeroRig(n)); var fresh = HeroRig(n);
                fresh.name = rig.name;
                Undo.RecordObject(rig, "Reset Hero Rigs");
                EditorUtility.CopySerialized(fresh, rig);
                UnityEngine.Object.DestroyImmediate(fresh);
                EditorUtility.SetDirty(rig);
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Hero rigs reset to defaults.\n" + string.Join("\n", Notes));
        }

        /// <summary>The same for every enemy. Needed once after new enemy drawings, because rigs that exist already are never touched otherwise.</summary>
        [MenuItem("Pencil Case/Reset Enemy Rigs To Defaults", priority = 52)]
        public static void ResetEnemyRigs()
        {
            if (!Application.isBatchMode && !EditorUtility.DisplayDialog("Reset enemy rigs?",
                "Replaces the joints and parts of every enemy with the defaults from code. Changes made to them in the Inspector are lost.", "Reset", "Cancel")) return;
            Notes.Clear();
            AssetDatabase.Refresh();
            ImportArt();
            Directory.CreateDirectory(Root + "Config/Rigs");
            foreach (EnemyKind kind in Enum.GetValues(typeof(EnemyKind)))
            {
                var rig = Make(EnemyRigPath(kind), () => RigDefaults.Enemy(kind, Picture)); var fresh = RigDefaults.Enemy(kind, Picture);
                fresh.name = rig.name;
                Undo.RecordObject(rig, "Reset Enemy Rigs");
                EditorUtility.CopySerialized(fresh, rig);
                UnityEngine.Object.DestroyImmediate(fresh);
                EditorUtility.SetDirty(rig);
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Enemy rigs reset to defaults.\n" + string.Join("\n", Notes));
        }

        private static string EnemyRigPath(EnemyKind kind) => Root + "Config/Rigs/" + kind + ".asset";

        private static readonly string[] Files = { "SunflowerDragon", "Unicorny", "Potato", "FireIceKiwi" };
        private static PuppetRig HeroRig(int i) => RigDefaults.Hero(i, Picture("Heroes/" + Files[i]), Picture("Characters/" + Files[i] + "Blink"), Picture, Art);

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
                if (path.Contains("/Diorama/")) continue; // DioramaSetup takes care of those.
                var imp = (TextureImporter)AssetImporter.GetAtPath(path);
                var s = new TextureImporterSettings();
                imp.ReadTextureSettings(s);
                // Feet and claws hang from the ankle and wrist; heroes stand on their feet; the rest is centred.
                var file = Path.GetFileNameWithoutExtension(path);
                var align = path.Contains("/Heroes/") ? SpriteAlignment.BottomCenter : file == "Foot" || file == "Claw" ? SpriteAlignment.Custom : SpriteAlignment.Center;
                var pivot = file == "Foot" ? new Vector2(0.79f, 0.94f) : file == "Claw" ? new Vector2(0.78f, 0.97f) : new Vector2(0.5f, 0.5f);
                var border = file == "Danger" ? new Vector4(40, 40, 40, 40) : Vector4.zero;
                var times = file.EndsWith("When"); // Not a picture but numbers, so nothing may touch them up.
                var fine = imp.GetPlatformTextureSettings("Standalone"); // 16 bits, or a line would appear in chunks.
                var wide = path.EndsWith("Map/Sheet.jpg") ? 8192 : imp.maxTextureSize; // The only picture that is longer than a screen.
                var done = imp.maxTextureSize == wide && (!times || !imp.sRGBTexture && fine.overridden && fine.format == TextureImporterFormat.R16) && imp.textureType == TextureImporterType.Sprite && imp.spriteImportMode == SpriteImportMode.Single && s.spriteAlignment == (int)align &&
                           s.spriteBorder == border && (align != SpriteAlignment.Custom || s.spritePivot == pivot) &&
                           s.wrapMode == TextureWrapMode.Clamp;
                if (done) continue;
                s.textureType = TextureImporterType.Sprite; s.spriteMode = (int)SpriteImportMode.Single;
                s.spritePixelsPerUnit = 100; s.mipmapEnabled = true; s.alphaIsTransparency = true;
                s.spriteMeshType = SpriteMeshType.FullRect; s.wrapMode = TextureWrapMode.Clamp;
                s.spriteAlignment = (int)align; s.spritePivot = pivot; s.spriteBorder = border;
                if (times) { s.sRGBTexture = false; s.mipmapEnabled = false; s.alphaIsTransparency = false; imp.textureCompression = TextureImporterCompression.Uncompressed; fine.overridden = true; fine.format = TextureImporterFormat.R16; imp.SetPlatformTextureSettings(fine); }
                imp.maxTextureSize = wide;
                imp.SetTextureSettings(s);
                imp.SaveAndReimport();
                Notes.Add("Imported " + Path.GetFileName(path));
            }
        }

        /// <summary>Short sounds are kept ready to play at once; music stays compressed to save memory.</summary>
        private static void ImportSounds()
        {
            foreach (var guid in AssetDatabase.FindAssets("t:AudioClip", new[] { Root + "Audio" }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                var imp = (AudioImporter)AssetImporter.GetAtPath(path);
                var music = path.EndsWith("Music.wav");
                var load = music ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
                var format = music ? AudioCompressionFormat.Vorbis : AudioCompressionFormat.PCM;
                var s = imp.defaultSampleSettings;
                // Anything but Unity's own defaults was set here before, or by you.
                if (s.loadType != AudioClipLoadType.DecompressOnLoad || s.compressionFormat != AudioCompressionFormat.Vorbis || s.quality < 1f) continue;
                s.loadType = load; s.compressionFormat = format; s.quality = 0.6f;
                s.preloadAudioData = true; // Or the first play of each sound comes late.
                imp.defaultSampleSettings = s;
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
            var s = AssetDatabase.LoadAssetAtPath<Sprite>(Root + "Art/" + name + ".png") ?? AssetDatabase.LoadAssetAtPath<Sprite>(Root + "Art/" + name + ".jpg");
            if (s == null) Notes.Add("PROBLEM: missing art " + name);
            return s;
        }

        private static GameConfig MakeConfig()
        {
            Make(Root + "Materials/Cutout.mat", () => new Material(LoadShader("Cutout")));
            Make(Root + "Materials/Puppet.mat", () => new Material(LoadShader("Puppet")));

            var stats = DefaultContent.Heroes();
            var files = Files;
            var feels = new[] { "Balanced all-rounder.", "Quick: slightly faster feet and attacks.", "Heavy hitter: slightly stronger hits and launches.", "Long reach: fire-and-ice tail sweeps." };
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
                    
                    return p;
                });
            }

            var config = Make(ConfigPath, () =>
            {
                var c = ScriptableObject.CreateInstance<GameConfig>();
                c.content = DefaultContent.Create();
                c.heroes = heroes;
                return c;
            });
            FillArt(config, files);
            FillSound(config, files);
            return config;
        }

        private static Shader LoadShader(string name)
        {
            var shader = AssetDatabase.LoadAssetAtPath<Shader>(Root + "Shaders/" + name + ".shader");
            if (shader == null) throw new InvalidOperationException(name + ".shader did not import.");
            return shader;
        }

        /// <summary>Fills only empty slots, so art you have swapped in yourself is kept. Also upgrades older configs.</summary>
        private static void FillArt(GameConfig c, string[] files)
        {
            Directory.CreateDirectory(Root + "Config/Rigs");
            for (var i = 0; i < Math.Min(files.Length, c.heroes.Length); i++)
            {
                var n = i; var hero = c.heroes[i];
                if (hero == null) { Notes.Add("PROBLEM: hero slot " + (i + 1) + " in GameConfig is empty."); continue; }
                if (hero.sprite == null) hero.sprite = Art("Heroes/" + files[i]);
                if (hero.sticker == null) hero.sticker = Art("Results/" + files[i]);
                if (hero.rig == null) hero.rig = Make(Root + "Config/Rigs/" + files[i] + ".asset", () => HeroRig(n));
                EditorUtility.SetDirty(hero);
            }

            // Older configs only know the first few kinds, so whichever are missing are added.
            var looks = (c.enemies ?? new EnemyLook[0]).ToList();
            foreach (EnemyKind k in Enum.GetValues(typeof(EnemyKind)))
                if (!looks.Exists(e => e.kind == k)) looks.Add(new EnemyLook { kind = k });
            c.enemies = looks.ToArray();
            foreach (var e in c.enemies)
            {
                var kind = e.kind;
                if (e.rig == null) e.rig = Make(EnemyRigPath(kind), () => RigDefaults.Enemy(kind, Picture));
                if (string.IsNullOrEmpty(e.title)) e.title = Title(kind);
                if (kind == EnemyKind.Boss) Fill(ref e.bossFrame, "Hud/BossFrame"); else if (kind == EnemyKind.HallMonitor) Fill(ref e.bossFrame, "Hud/BossFrameHallMonitor"); else if (kind == EnemyKind.KingMegaMelt) Fill(ref e.bossFrame, "Hud/BossFrameKingMegaMelt");
            }

            foreach (var hero in c.heroes)
                if (hero != null && hero.viewPrefab == null && (hero.rig == null || hero.rig.texture == null)) Notes.Add("PROBLEM: " + hero.name + " has no rig, or its rig has no texture.");
            foreach (var e in c.enemies)
                if (e.viewPrefab == null && (e.rig == null || e.rig.texture == null)) Notes.Add("PROBLEM: " + e.kind + " has no rig, or its rig has no texture.");

            var a = c.art ??= new ArtSet();
            a.cutout = a.cutout != null ? a.cutout : AssetDatabase.LoadAssetAtPath<Material>(Root + "Materials/Cutout.mat");
            a.puppet = a.puppet != null ? a.puppet : AssetDatabase.LoadAssetAtPath<Material>(Root + "Materials/Puppet.mat");
            a.limb = a.limb != null ? a.limb : Picture("Characters/Limb");
            DioramaSetup.Fill(a.diorama ??= new DioramaSet(), Notes);
            FillIntro(a.intro ??= new IntroSet());
            FillMap(a.map ??= new MapSet(), c.content);
            Fill(ref a.square, "Effects/Square");
            Fill(ref a.landingRing, "Effects/LandingRing"); Fill(ref a.inkRing, "Effects/InkRing");
            Fill(ref a.whistleRing, "Effects/WhistleRing"); Fill(ref a.magnetArc, "Effects/MagnetArc");
            Fill(ref a.sizzleRing, "Effects/SizzleRing"); Fill(ref a.frost, "Effects/Frost"); Fill(ref a.steamPuff, "Effects/SteamPuff"); Fill(ref a.flameTrail, "Effects/FlameTrail"); Fill(ref a.megaGlow, "Effects/MegaGlow");
            Fill(ref a.chalkDust, "Effects/ChalkDust"); Fill(ref a.crayonStroke, "Effects/CrayonStroke");
            Fill(ref a.foot, "Characters/Foot"); Fill(ref a.fist, "Characters/Fist"); Fill(ref a.claw, "Characters/Claw");
            Fill(ref a.shadow, "Effects/Shadow"); Fill(ref a.playerRing, "Effects/PlayerRing"); Fill(ref a.swing, "Effects/Swing");
            Fill(ref a.danger, "Effects/Danger"); Fill(ref a.hitStar, "Effects/HitStar"); Fill(ref a.sparkle, "Effects/Sparkle");
            Fill(ref a.puff, "Effects/Puff"); Fill(ref a.heart, "Effects/Heart");
            if (a.shield == null || a.shield.Length == 0 || a.shield.Any(x => x == null))
                a.shield = new[] { Art("Effects/Shield1"), Art("Effects/Shield2"), Art("Effects/Shield3") };
            Fill(ref a.card, "Hud/Card"); Fill(ref a.rounded, "Hud/Rounded"); Fill(ref a.sketch, "Hud/Sketch"); Fill(ref a.pad, "Hud/Pad");
            Fill(ref a.barBack, "Hud/BarBack"); Fill(ref a.barFill, "Hud/BarFill"); Fill(ref a.barFrame, "Hud/BarFrame");
            Fill(ref a.goArrow, "Hud/GoArrow"); Fill(ref a.notePage, "Hud/Page");
            Fill(ref a.bossFill, "Hud/BossFill"); Fill(ref a.bossEmpty, "Hud/BossEmpty");
            var names = new[] { "LevelOne", "LevelTwo", "LevelThree" };
            a.levelNames ??= new Sprite[0];
            if (a.levelNames.Length < names.Length) Array.Resize(ref a.levelNames, names.Length);
            for (var i = 0; i < names.Length; i++) if (a.levelNames[i] == null) a.levelNames[i] = Art("Results/" + names[i]);
            Fill(ref a.levelClear, "Results/Clear"); Fill(ref a.ruler, "Results/Ruler"); Fill(ref a.scoreCard, "Results/ScoreCard"); Fill(ref a.scoreCardEdge, "Results/ScoreCardEdge");
            Fill(ref a.burst, "Results/Burst"); Fill(ref a.ribbon, "Results/Ribbon");
            Fill(ref a.logoTop, "Title/LogoTop"); Fill(ref a.logoBig, "Title/LogoBig");
            Fill(ref a.buttonA, "Title/ButtonA"); Fill(ref a.buttonB, "Title/ButtonB"); Fill(ref a.buttonX, "Title/ButtonX"); Fill(ref a.startCard, "Hud/StartCard"); Fill(ref a.buttonY, "Title/ButtonY");
            Fill(ref a.playerCard, "Hud/PlayerCard"); Fill(ref a.playerCardEdge, "Hud/PlayerCardEdge");
            Fill(ref a.playerFace, "Hud/PlayerFace"); Fill(ref a.captainCard, "Hud/CaptainCard"); Fill(ref a.zoneCard, "Hud/ZoneCard"); Fill(ref a.levelCard, "Hud/LevelCard");
            Fill(ref a.cardPaused, "Hud/CardPaused"); Fill(ref a.cardHelp, "Hud/CardHelp"); Fill(ref a.cardOops, "Hud/CardOops");
            Fill(ref a.cardLost, "Hud/CardLost"); Fill(ref a.cardNobody, "Hud/CardNobody"); Fill(ref a.cardControls, "Hud/CardControls");
            Fill(ref a.controlsPage, "Hud/ControlsPage"); Fill(ref a.pausePage, "Hud/PausePage");
            Fill(ref a.pickPanel, "Hud/PickPanel"); Fill(ref a.pickBase, "Hud/PickBase"); Fill(ref a.pickFrame, "Hud/PickFrame");
            Fill(ref a.pickRim, "Hud/PickRim"); Fill(ref a.pickSketch, "Hud/PickSketch"); Fill(ref a.pickArrow, "Hud/PickArrow");
            Fill(ref a.pickHeading, "Hud/PickHeading"); Fill(ref a.pickReady, "Hud/PickReady"); Fill(ref a.pickReadyRim, "Hud/PickReadyRim");
            Fill(ref a.pickStart, "Hud/PickStart"); Fill(ref a.pickKey, "Hud/PickKey"); Fill(ref a.pickKeyWide, "Hud/PickKeyWide");
            if (a.pickStars == null || a.pickStars.Length == 0 || a.pickStars.Any(x => x == null))
                a.pickStars = new[] { Art("Hud/PickStar1"), Art("Hud/PickStar2"), Art("Hud/PickStar3") };
            if (a.pickStarsEmpty == null || a.pickStarsEmpty.Length == 0 || a.pickStarsEmpty.Any(x => x == null))
                a.pickStarsEmpty = new[] { Art("Hud/PickStarEmpty1"), Art("Hud/PickStarEmpty2"), Art("Hud/PickStarEmpty3") };
            if (a.letters == null) a.letters = AssetDatabase.LoadAssetAtPath<Font>(Root + "Fonts/PencilCaseCrayon.ttf");
            if (a.letters == null) Notes.Add("PROBLEM: missing font PencilCaseCrayon");
            Fill(ref a.skipRing, "Hud/SkipRing"); Fill(ref a.skipKey, "Hud/SkipKey");
            EditorUtility.SetDirty(c);
        }

        /// <summary>The name over its health bar. Only captains and bosses have one of their own.</summary>
        private static string Title(EnemyKind kind)
        {
            switch (kind)
            {
                case EnemyKind.Captain: return "CAPTAIN SCRIBBLE";
                case EnemyKind.Boss: return "SCRIBBLE CAT";
                case EnemyKind.LockerTroll: return "THE LOCKER TROLL";
                case EnemyKind.HallMonitor: return "THE HALL MONITOR";
                case EnemyKind.BaronBrainfreeze: return "BARON BRAINFREEZE";
                case EnemyKind.KingMegaMelt: return "KING MEGA-MELT";
                default: return "";
            }
        }

        /// <summary>What Tools/Art/intro makes for the opening scene.</summary>
        private static void FillIntro(IntroSet n)
        {
            if (n.wizard == null) n.wizard = Make(Root + "Config/Rigs/Wizard.asset", () => RigDefaults.Wizard(Picture));
            if (n.doodle == null) n.doodle = Make(Root + "Config/Rigs/Doodle.asset", () => RigDefaults.Doodle(Picture));
            void Pic(ref Texture2D slot, string name) { if (slot == null) slot = Picture("Intro/" + name); }
            Pic(ref n.wizardPage, "WizardPage"); Pic(ref n.wizardWhen, "WizardWhen"); Pic(ref n.doodlePage, "DoodlePage"); Pic(ref n.scribble, "Scribble"); Pic(ref n.scribbleWhen, "ScribbleWhen");
            Pic(ref n.hand, "Hand"); Pic(ref n.handPalm, "HandPalm"); Pic(ref n.handThumb, "HandThumb"); Pic(ref n.handIndex, "HandIndex"); Pic(ref n.pencilShadow, "PencilShadow"); Pic(ref n.handShadow, "HandShadow"); Pic(ref n.wizardGap, "WizardGap"); Pic(ref n.doodleGap, "DoodleGap");
            Pic(ref n.wizardLaughs, "WizardLaugh"); Pic(ref n.pencilTaken, "PencilTaken"); Pic(ref n.glow, "Glow"); Pic(ref n.bolt, "Bolt");
            if (n.children == null || n.children.Length == 0 || n.children.Any(x => x == null)) n.children = new[] { Picture("Intro/Child1"), Picture("Intro/Child2"), Picture("Intro/Child3") };
            if (n.strokes == null) n.strokes = AssetDatabase.LoadAssetAtPath<TextAsset>(Root + "Art/Intro/Strokes.json");
            if (n.page == null) n.page = Make(Root + "Materials/Page.mat", () => new Material(LoadShader("Page")));
        }

        /// <summary>What Tools/Art/draw_map.py makes for the map between two levels.</summary>
        private static void FillMap(MapSet m, GameContent content)
        {
            var known = DefaultContent.Create().Levels; var levels = known.Length;
            // Levels from before there was a map do not know where they are on it.
            for (var i = 0; i < Math.Min(levels, content.Levels.Length); i++)
                if (content.Levels[i] is LevelDef l && string.IsNullOrEmpty(l.Place) && string.IsNullOrEmpty(l.Goal) && l.MapX == 0f && l.MapY == 0f) { l.Place = known[i].Place; l.Goal = known[i].Goal; l.MapX = known[i].MapX; l.MapY = known[i].MapY; }
            void Each(ref Sprite[] slots, string name)
            {
                slots ??= new Sprite[0];
                if (slots.Length < levels) Array.Resize(ref slots, levels);
                for (var i = 0; i < levels; i++) if (slots[i] == null) slots[i] = Art("Map/" + name + (i + 1));
            }
            Each(ref m.places, "Place"); Each(ref m.treasures, "Treasure"); Each(ref m.missing, "Missing"); Each(ref m.bosses, "Boss"); Each(ref m.mysteries, "Mystery"); Each(ref m.photos, "Photo");
            Fill(ref m.sheet, "Map/Sheet"); Fill(ref m.sign, "Map/Sign"); Fill(ref m.scribble, "Map/Scribble"); Fill(ref m.step, "Map/Step"); Fill(ref m.stepPencil, "Map/StepPencil"); Fill(ref m.spot, "Map/Spot"); Fill(ref m.crayon, "Map/Crayon");
            Fill(ref m.card, "Map/Card"); Fill(ref m.frame, "Map/Frame"); Fill(ref m.heading, "Map/Heading"); Fill(ref m.headingAll, "Map/HeadingAll");
            if (m.colouring == null) m.colouring = Make(Root + "Materials/Colouring.mat", () => new Material(LoadShader("Colouring")));
        }

        private static AudioClip Clip(string name)
        {
            var c = AssetDatabase.LoadAssetAtPath<AudioClip>(Root + "Audio/" + name + ".wav");
            if (c == null) Notes.Add("PROBLEM: missing sound " + name);
            return c;
        }

        /// <summary>Adds what is missing, so clips and volumes you have changed yourself are kept.</summary>
        private static void FillSound(GameConfig c, string[] files)
        {
            for (var i = 0; i < Math.Min(files.Length, c.heroes.Length); i++)
            {
                var hero = c.heroes[i];
                if (hero == null || hero.ultimateMusic != null) continue;
                hero.ultimateMusic = Clip(files[i] + "Music");
                EditorUtility.SetDirty(hero);
            }
            var s = c.sound ??= new SoundSet();
            if (s.titleMusic == null) s.titleMusic = Clip("TitleMusic");
            if (s.stageMusic == null) s.stageMusic = Clip("FightMusic");
            if (s.bossMusic == null) s.bossMusic = Clip("BossMusic");
            if (s.victoryMusic == null) s.victoryMusic = Clip("VictoryMusic");
            if (s.introMusic == null) s.introMusic = Clip("IntroMusic");
            foreach (var d in SoundDefaults.All())
            {
                if (s.Find(d.cue) != null) continue;
                var n = d.name;
                var takes = d.cue == Cue.Swing || d.cue == Cue.HitLight || d.cue == Cue.Stroke ? new[] { n + "1", n + "2", n + "3" } : new[] { n };
                d.clips = takes.Select(t => Clip("Sfx/" + t)).ToArray();
                if (!d.clips.Contains(null)) s.cues = s.cues.Append(d).ToArray(); // Otherwise the next run tries again.
            }
            EditorUtility.SetDirty(c);
        }

        private static void Fill(ref Sprite slot, string art) { if (slot == null) slot = Art(art); }

        private static Texture2D Picture(string name)
        {
            var t = AssetDatabase.LoadAssetAtPath<Texture2D>(Root + "Art/" + name + ".png");
            if (t == null) Notes.Add("PROBLEM: missing art " + name);
            return t;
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
