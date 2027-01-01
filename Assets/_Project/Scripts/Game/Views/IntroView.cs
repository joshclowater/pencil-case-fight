using System;
using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Random = UnityEngine.Random;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// The opening scene, "The Unfinished Wizard". A child draws a wizard next to the four heroes, but the bell rings before he is
    /// coloured in. Lightning brings the page to life; he scribbles a little cat into Scribble Cat, takes the pencil case, and the
    /// heroes go after him. docs/opening_cutscene.md tells it in full. Only a show: the rules know nothing but its length, and
    /// everything here follows from their clock.
    /// </summary>
    public sealed class IntroView : MonoBehaviour
    {
        /// <summary>What the camera looks at in the middle of the path, and how much of the world it shows to each side.</summary>
        public struct Shot { public Vector3 Focus; public float HalfWidth; }

        /// <summary>Where somebody goes: from wherever they are to here, in this time. High makes it a jump.</summary>
        private struct Way { public float From, To, High; public Vec3 Place; }

        private sealed class Actor
        {
            public Fighter Body; public PlayerSlot Slot; public PuppetFighterView View;
            public Vec3 Start; public float In, Out = 1000f;
            public readonly List<Way> Ways = new List<Way>();
            public readonly List<(float at, int side)> Looks = new List<(float, int)>();
            public Vector3 Spot => ViewMap.World(Body.Pos);

            public Actor Go(float from, float to, float x, float z, float high = 0f, float y = Desk) { Ways.Add(new Way { From = from, To = to, Place = new Vec3(x, y, z), High = high }); return this; }
            public Actor Look(float at, int side) { Looks.Add((at, side)); return this; }
        }

        private struct Key { public float At, X, Y, Half; }
        private struct Cast { public float At; public Action Do; }

        // ---- The clock, in seconds ----

        /// <summary>The bell, the lightning, the moment the pencil is taken, the cat's end, and the way back to the heroes. The music has the same marks.</summary>
        public const float Draws = 2.1f, Drawn = 10.6f, Bell = 12.6f, Drops = 13.05f, Leave = 14.1f, Door = 17.2f, Bolt = 19.6f, Snap = 31.3f, Scribbles = 33.6f, Reborn = 35.3f, Flee = 40.5f, Nods = 44.2f, Pan = 45.9f;

        /// <summary>
        /// The drawing was given this much more time later on. So the clock of the scene runs slower while it is drawn, and every mark above stays as it is.
        /// Tools/Audio/generate_intro.py stretches its music in the same place.
        /// </summary>
        private const float Longer = 2.12f;
        private static float Story(float seconds) => seconds < Draws ? seconds : seconds < Drawn + Longer ? Draws + (seconds - Draws) * (Drawn - Draws) / (Drawn - Draws + Longer) : seconds - Longer;

        // ---- The place ----

        private const float Desk = 2f, PageAt = 8.02f, PageLine = 3.45f; // The height of the desk, how deep the page stands, and the line most drawings stand on.
        private static readonly Vector2 WizardAt = new Vector2(9.65f, PageLine), CatAt = new Vector2(13.1f, 3.44f);
        private const float WizardHigh = 2.9f, CatHigh = 1.62f;
        /// <summary>On the hill, in the dip, on the mound and on the low cloud of Tools/Art/diorama/doodles.py, and none of them quite straight.</summary>
        private static readonly Vector3[] HeroesAt = { new Vector3(-1.75f, 5.67f), new Vector3(0.8f, 2.99f), new Vector3(3.15f, 4.60f), new Vector3(4.05f, 8.04f) };
        private static readonly float[] Lean = { -5f, 3f, -4f, 5f };
        private const float PencilLong = 2.48f, PencilFlat = 0.0543f; // From its axis to one of its sides.
        private static readonly Vector2 Push = new Vector2(-0.9f, -0.5f); // How the hand sends it off, over the desk.
        private static readonly Vec3 CaseAt = new Vec3(13.55f, Desk, 5.55f); // Between the crayons, the jar and the eraser.
        private static readonly Color Gold = new Color(1f, 0.78f, 0.28f), Purple = new Color(0.72f, 0.42f, 1f);

        private GameConfig _config;
        private ArtSet _art;
        private IntroSet _set;
        private Effects _effects;
        private Strokes _strokes;
        private Material _solid;

        // What is on the page. It stays there when the scene is over.
        private Transform _page;
        private readonly PageDrawing[] _onPage = new PageDrawing[6]; // The heroes, the wizard and the cat.
        private readonly float[] _leaves = { 22.1f, 22.7f, 23.2f, 21.5f, 26.2f, 23.8f };

        // Only during the scene.
        private Transform _stage;
        private readonly Actor[] _heroes = new Actor[4];
        private readonly Actor[] _grunts = new Actor[2];
        private Actor _wizard, _cat, _boss;
        private Prop _pencil, _case;
        private SpriteRenderer _caseShade;
        private PencilFall _fall;
        private PencilCase.Sim.Terrain _terrain;
        private readonly SpriteRenderer[] _rings = new SpriteRenderer[GameSim.MaxPlayers];
        private PageDrawing _hand, _thumb, _index, _handShade, _scribble, _pencilGlow, _pencilCast, _pencilTouch;
        private readonly PageDrawing[] _curls = new PageDrawing[2], _children = new PageDrawing[7];
        private Volume _storm, _lens;
        private DepthOfField _focus;
        private readonly List<Cast> _cues = new List<Cast>();
        private int _next;
        private bool _taken;
        private float _time, _shake, _skipFade;
        private bool _on;
        private GamePhase _phase = GamePhase.Title;
        private Vector3 _tip;
        private readonly int[] _playerOf = new int[4];

        /// <summary>Called for every sound: which, how far left or right, and how high.</summary>
        public Action<Cue, float, float> Sound;
        /// <summary>A colour over the whole picture, for the lightning and for skipping.</summary>
        public Color Veil { get; private set; }
        /// <summary>The lightning: how strong it is, where it strikes, and how much of the world it is high.</summary>
        public float BoltStrength { get; private set; }
        public static Vector3 BoltAt => new Vector3(WizardAt.x - 0.05f, WizardAt.y + WizardHigh - 0.05f, PageAt - 0.2f);
        public const float BoltHigh = 9f;
        public float Shake => _shake;

        public void Init(GameConfig config, Effects effects)
        {
            _config = config; _art = config.art; _set = _art.intro; _effects = effects;
            _strokes = _set.strokes != null ? JsonUtility.FromJson<Strokes>(_set.strokes.text) : new Strokes { wizard = new Stroke(), scribble = new Stroke() };
            if (_set.page != null) { _solid = new Material(_set.page) { name = "Page Solid", hideFlags = HideFlags.DontSave }; _solid.SetFloat("_Solid", 1f); _solid.SetFloat("_Src", (float)BlendMode.SrcAlpha); _solid.SetFloat("_Dst", (float)BlendMode.OneMinusSrcAlpha); }
        }

        private void OnDestroy() { End(); ClearPage(); if (_solid != null) Destroy(_solid); }

        /// <summary>Call every frame. Returns where the camera should be, or nothing when it is the game's own business. DeltaTime is 0 while paused.</summary>
        public Shot? Render(GameSim sim, float alpha, float dt)
        {
            if (_set.page == null || _set.wizard == null) return null; // Not set up yet.
            _skipFade = Mathf.MoveTowards(_skipFade, 0f, Time.deltaTime / 0.45f);
            Veil = new Color(0.10f, 0.07f, 0.09f, _skipFade);
            var intro = sim.Phase == GamePhase.Intro;
            if (sim.Phase != _phase)
            {
                if (intro) Begin(sim);
                else if (_phase == GamePhase.Intro) { if (sim.Phase == GamePhase.Playing && !sim.SawIntro) _skipFade = 1f; End(); }
                _phase = sim.Phase;
            }
            var here = !sim.Stage.Terrain.Flat && sim.LevelIndex == 0; // The notebook lies on the desk of the first level.
            if (_page == null && here) BuildPage();
            if (_page != null)
            {
                _page.gameObject.SetActive(here);
                _page.position = sim.Phase == GamePhase.Title ? Vector3.down * Desk : Vector3.zero; // The title is acted out at height 0.
            }
            // While they choose, the page is still as it was before the story. Only after it there are gaps.
            var before = sim.Phase == GamePhase.Title || sim.StoryNext;
            if (!intro) { PaintPage(before ? 0f : 1000f, before); return null; }

            _time = Story((sim.IntroTicks + (dt > 0f ? alpha : 0f)) / 60f);
            while (_next < _cues.Count && _cues[_next].At <= _time) _cues[_next++].Do();
            _shake = Mathf.MoveTowards(_shake, 0f, dt * 0.9f);
            Seats(sim);
            PaintPage(_time, false);
            Act(dt);
            Light();
            var shot = Camera(_time);
            Focus(shot);
            return shot;
        }

        // ---- The page ----

        private void BuildPage()
        {
            _page = new GameObject("Page").transform;
            _page.SetParent(transform, false);
            for (var i = 0; i < 4; i++)
            {
                var hero = _config.heroes[i]; var picture = hero.sprite.texture; var high = hero.rig.artHeight * picture.height / hero.rig.texture.height;
                _onPage[i] = new PageDrawing(_page, hero.displayName, _set.page, picture, null, ViewMap.Order(PageAt + 0.1f) + 10 + i);
                var lean = Quaternion.AngleAxis(Lean[i], Vector3.forward);
                _onPage[i].Place(new Vector3(HeroesAt[i].x, HeroesAt[i].y, PageAt), lean * Vector3.left * high * picture.width / picture.height, lean * Vector3.up * high);
            }
            _onPage[4] = new PageDrawing(_page, "Wizard", _set.page, _set.wizardPage, _set.wizardWhen, ViewMap.Order(PageAt + 0.1f) + 14);
            _onPage[4].Place(new Vector3(WizardAt.x, WizardAt.y, PageAt), Vector3.right * WizardWide, Vector3.up * WizardHigh);
            _onPage[5] = new PageDrawing(_page, "Cat", _set.page, _set.doodlePage, null, ViewMap.Order(PageAt + 0.1f) + 15);
            _onPage[5].Place(new Vector3(CatAt.x, CatAt.y, PageAt), Vector3.right * CatHigh * Aspect(_set.doodlePage), Vector3.up * CatHigh);
        }

        private float WizardWide => WizardHigh * Aspect(_set.wizardPage);
        private static float Aspect(Texture t) => t != null ? (float)t.width / t.height : 1f;

        private void ClearPage()
        {
            if (_page == null) return;
            foreach (var p in _onPage) p?.Destroy();
            Destroy(_page.gameObject); _page = null;
        }

        private void PaintPage(float t, bool title)
        {
            if (_page == null) return;
            // The lightning runs along every line, and then they glow until they climb out.
            var life = t < Bolt ? 0f : 0.55f * Mathf.Exp(-(t - Bolt) * 1.6f) + 0.5f + 0.18f * Mathf.Sin(t * 7f);
            for (var i = 0; i < _onPage.Length; i++)
            {
                var gone = t >= _leaves[i]; var wizard = i == 4;
                var drawn = wizard ? (t - Draws) * Hurry / _strokes.wizard.seconds : 2f;
                var ink = title ? i == 5 ? 0.85f : 0f : wizard ? 1f : i == 5 ? Mathf.Lerp(0.85f, 1f, Ramp(t, Bolt, Bolt + 1f)) : 0.9f * Ramp(t, 0.15f + i * 0.12f, 0.7f + i * 0.12f);
                var pop = gone ? Mathf.Exp(-(t - _leaves[i]) * 5f) : 0f;
                var glow = wizard ? Purple : Gold; glow.a = gone ? pop * 1.4f : life * (wizard && t < Bolt ? 0f : 1f) * (1f + 2.6f * (_storm != null ? _storm.weight : 0f));
                if (gone && t > 900f) glow.a = 0f;
                if (i >= 4) _onPage[i].Texture(gone ? wizard ? _set.wizardGap : _set.doodleGap : wizard ? _set.wizardPage : _set.doodlePage);
                _onPage[i].Paint(wizard ? Mathf.Max(0f, drawn) : 2f, gone ? 0f : ink, gone ? 1f : 0f, glow, 0.035f);
            }
        }

        /// <summary>The strokes were measured at an easy pace. This child is quicker.</summary>
        private float Hurry => _strokes.wizard.seconds / (Drawn - Draws);

        // ---- Setting the scene ----

        private void Begin(GameSim sim)
        {
            End();
            ClearPage(); BuildPage();
            _stage = new GameObject("Opening Scene").transform;
            _stage.SetParent(transform, false);
            _time = _shake = 0f; _next = 0; _taken = false; _cues.Clear(); _terrain = sim.Stage.Terrain;

            for (var i = 0; i < 4; i++)
            {
                var slot = new PlayerSlot(i) { Occupied = true, HeroIndex = i };
                _heroes[i] = Add(slot.Body, slot, null, new Vec3(HeroesAt[i].x, HeroesAt[i].y, PageAt - 0.1f), _leaves[i], 1000f, 1);
            }
            _wizard = Add(Stranger(EnemyKind.Tosser, 60), null, _set.wizard, new Vec3(WizardAt.x, WizardAt.y - 0.05f, PageAt - 0.1f), _leaves[4], 1000f, 1);
            _cat = Add(Stranger(EnemyKind.Grunt, 61), null, _set.doodle, new Vec3(CatAt.x, CatAt.y, PageAt - 0.1f), _leaves[5], Reborn, -1);
            _boss = Add(Stranger(EnemyKind.Boss, 62), null, null, new Vec3(7.2f, Desk, 3.3f), Reborn, 1000f, -1);
            for (var i = 0; i < 2; i++) _grunts[i] = Add(Stranger(EnemyKind.Grunt, 63 + i), null, null, new Vec3(i == 0 ? 7.2f : 8.5f, Desk, i == 0 ? 4.0f : 2.4f), GruntIn(i), 43.6f, -1);

            var room = _art.diorama;
            _case = new Prop(_stage, room, room.Find(0, "PencilCase") ?? new LevelPart { name = "PencilCase" }, 0) { Floor = Desk };
            _pencil = new Prop(_stage, "MagicPencil", room, room.Get(Config.Extra.MagicPencil), 0, new Vector3(PencilLong, 0.125f, 0.125f), false) { Floor = Desk };
            var shade = new Color(0.20f, 0.11f, 0.06f, 0.32f);
            _caseShade = Draw.Sprite(_stage, "Case Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, shade);
            for (var i = 0; i < _rings.Length; i++) _rings[i] = Draw.Sprite(_stage, "Ring", _art.playerRing, _art.cutout, ViewMap.ShadowOrder + 1, _config.playerColors[i]);

            _hand = new PageDrawing(_stage, "Hand", _solid, _set.hand, null, ViewMap.EffectOrder - 500);
            _index = new PageDrawing(_stage, "Index Finger", _solid, _set.handIndex, null, ViewMap.EffectOrder - 499);
            _thumb = new PageDrawing(_stage, "Thumb", _solid, _set.handThumb, null, ViewMap.EffectOrder - 497);
            _pencilCast = new PageDrawing(_stage, "Shadow of the Pencil", _set.page, _set.pencilShadow, null, ViewMap.ShadowOrder); _pencilTouch = new PageDrawing(_stage, "Pencil on the Wood", _set.page, _set.pencilShadow, null, ViewMap.ShadowOrder + 1);
            _handShade = new PageDrawing(_stage, "Shadow of the Hand", _set.page, _set.handShadow, null, ViewMap.Order(PageAt) + 60);
            _scribble = new PageDrawing(_stage, "Scribble", _solid, _set.scribble, _set.scribbleWhen, 0);
            for (var i = 0; i < 2; i++) _curls[i] = new PageDrawing(_stage, "Curl", _solid, _set.scribble, _set.scribbleWhen, 0);
            _pencilGlow = new PageDrawing(_stage, "Pencil Glow", _set.page, _set.glow, null, 0);
            for (var i = 0; i < _children.Length; i++) _children[i] = new PageDrawing(_stage, "Shadow of a Child", _set.page, ArtSet.Pick(_set.children, i % Mathf.Max(1, _set.children.Length)), null, ViewMap.EffectOrder - 400 + i);

            var held = HandTip(Drops, out _); _fall = new PencilFall(Closer(held, Drops, Near), InPlane(-10.6f + HandTurn(Drops, held)), PencilLong, PencilFlat, Desk, Push);
            Direct();
            Films();
            Script();
            Seats(sim);
        }

        private Fighter Stranger(EnemyKind kind, int id)
        {
            var def = _config.content.Enemy(kind);
            return new Fighter { Id = id, Def = def, BodyHalf = def.BodyHalf };
        }

        private Actor Add(Fighter f, PlayerSlot slot, PuppetRig costume, Vec3 at, float from, float to, int facing)
        {
            f.Pos = f.PrevPos = at; f.Facing = facing; f.Hp = f.MaxHp = 100;
            var view = new GameObject("Actor").AddComponent<PuppetFighterView>();
            view.transform.SetParent(_stage, false);
            view.HidePlayerMarks = true; view.Costume = costume;
            view.Setup(_config, f, slot, _effects);
            view.gameObject.SetActive(false);
            return new Actor { Body = f, Slot = slot, View = view, Start = at, In = from, Out = to }.Look(0f, facing);
        }

        private void End()
        {
            if (_stage == null) return;
            foreach (var p in new[] { _hand, _thumb, _index, _handShade, _scribble, _pencilGlow, _pencilCast, _pencilTouch }) p?.Destroy();
            foreach (var p in _curls) p?.Destroy();
            foreach (var p in _children) p?.Destroy();
            if (_storm != null) Destroy(_storm.profile);
            if (_lens != null) Destroy(_lens.profile);
            Destroy(_stage.gameObject);
            _stage = null; _storm = _lens = null; _cues.Clear(); _shake = BoltStrength = 0f;
        }

        /// <summary>The sunlight is part of the photographs, so the room goes dark the way film does it. The second one only moves the focus.</summary>
        private void Films()
        {
            _storm = Film("Storm", 10f);
            var tone = _storm.profile.Add<ColorAdjustments>();
            tone.postExposure.Override(-1.35f); tone.colorFilter.Override(new Color(0.60f, 0.68f, 1f)); tone.saturation.Override(-22f); tone.contrast.Override(10f);
            var edge = _storm.profile.Add<Vignette>();
            edge.color.Override(new Color(0.03f, 0.02f, 0.10f)); edge.intensity.Override(0.42f); edge.smoothness.Override(0.6f);
            _lens = Film("Lens", 11f); _lens.weight = 1f;
            _focus = _lens.profile.Add<DepthOfField>(); _focus.focusDistance.Override(20f);
            var bloom = _lens.profile.Add<Bloom>();
            bloom.threshold.Override(0.95f); bloom.intensity.Override(0.55f); bloom.scatter.Override(0.62f);
        }

        private Volume Film(string label, float priority)
        {
            var v = new GameObject(label).AddComponent<Volume>();
            v.transform.SetParent(_stage, false);
            v.isGlobal = true; v.priority = priority; v.weight = 0f; v.profile = ScriptableObject.CreateInstance<VolumeProfile>();
            return v;
        }

        // ---- Where everybody goes ----

        private static float GruntIn(int i) => 38.25f + i * 0.42f;

        private void Direct()
        {
            Actor dragon = _heroes[0], unicorn = _heroes[1], potato = _heroes[2], kiwi = _heroes[3];
            kiwi.Go(21.5f, 22.35f, 3.9f, 4.7f, 1.7f).Go(22.4f, 22.75f, 3.2f, 4.5f, 0.7f).Go(22.85f, 23.15f, 3.9f, 4.4f, 0.5f);
            dragon.Go(22.1f, 23.3f, -1.6f, 4.2f, 0.9f);
            unicorn.Go(22.7f, 23.4f, 1.0f, 3.5f, 1.2f);
            potato.Go(23.2f, 23.95f, 3.3f, 1.5f, 0.9f).Go(24.9f, 25.5f, 4.6f, 1.6f);
            _cat.Go(23.8f, 24.5f, 9.9f, 3.0f, 0.9f).Look(24.6f, -1).Go(24.7f, 26.1f, 6.1f, 1.9f);
            _wizard.Go(26.2f, 26.75f, 9.7f, 4.3f, 0.25f);

            // The deed.
            _cat.Look(31.6f, 1).Go(31.7f, 32.7f, 8.0f, 3.1f);
            dragon.Go(35.45f, 35.95f, -2.7f, 3.3f, 0.6f); unicorn.Go(35.5f, 35.95f, -0.4f, 3.7f, 0.7f); kiwi.Go(35.4f, 35.95f, 2.6f, 4.6f, 0.9f);
            potato.Go(41.4f, 42.2f, 2.1f, 2.0f);
            kiwi.Go(41.5f, 42.2f, 4.2f, 3.7f);

            // The getaway.
            _boss.Look(37.2f, 1).Go(37.3f, 38.0f, 11.5f, 4.6f, 0.8f).Go(40.75f, 43.2f, 24.5f, 3.6f);
            _wizard.Look(38.95f, -1).Look(40.3f, 1).Go(Flee, 42.7f, 26f, 3.9f);
            // The little ones are off with them, as fast as their legs go.
            _grunts[0].Look(39.1f, 1).Go(40.85f, 43.1f, 24f, 4.3f); _grunts[1].Look(39.2f, 1).Go(40.98f, 43.2f, 25.5f, 2.5f);

            // The nod: who turns to whom.
            dragon.Look(42.9f, 1).Look(45.8f, 1); unicorn.Look(43.1f, -1).Look(45.8f, 1);
            kiwi.Look(43.3f, -1).Look(45.85f, 1); potato.Look(42.3f, -1).Look(43.7f, 1);
        }

        /// <summary>Players may still join or leave, so who stays and who runs off is decided at the very end.</summary>
        private void Seats(GameSim sim)
        {
            for (var h = 0; h < 4; h++) _playerOf[h] = -1;
            for (var i = 0; i < _rings.Length; i++) _rings[i].enabled = false;
            var order = 0; var z = sim.Stage.Terrain.Middle(PartyRules.StartSpots[0]);
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) continue;
                var spot = PartyRules.StartSpots[order++];
                if (s.HeroIndex >= 4 || _playerOf[s.HeroIndex] >= 0) continue;
                _playerOf[s.HeroIndex] = s.Index;
                if (_time < HomeFrom) SetHome(_heroes[s.HeroIndex], spot, z);
            }
            for (var h = 0; h < 4; h++) if (_playerOf[h] < 0 && _time < HomeFrom) SetHome(_heroes[h], -14f - h, 1.2f + h * 1.1f);
        }

        private const float HomeFrom = 46.9f;

        private static void SetHome(Actor a, float x, float z)
        {
            var away = x < -10f; var w = new Way { From = HomeFrom + (away ? 0.95f : 0f), To = HomeFrom + (away ? 2.95f : 1.2f), Place = new Vec3(x, Desk, z) };
            if (a.Ways.Count > 0 && a.Ways[a.Ways.Count - 1].From >= HomeFrom) a.Ways[a.Ways.Count - 1] = w; else a.Ways.Add(w);
        }

        // ---- Acting ----

        private static float Ramp(float t, float from, float to) => Mathf.SmoothStep(0f, 1f, (t - from) / Mathf.Max(0.001f, to - from));
        /// <summary>Up and down again, 0-1-0.</summary>
        private static float Bump(float t, float from, float to) => t <= from || t >= to ? 0f : Mathf.Sin((t - from) / (to - from) * Mathf.PI);
        private static float During(float t, float from, float to, float ease = 0.25f) => Ramp(t, from, from + ease) * (1f - Ramp(t, to - ease, to));

        /// <summary>Puts somebody where the script has them now, moving the way they would by themselves.</summary>
        private void Put(Actor a, float t)
        {
            Act(a, t); var f = a.Body;
            if (f.Airborne || f.Pos.Y > Desk + 0.01f) return;
            // The rules lift everybody over a flat eraser, so here they have to walk over it as well.
            var floor = _terrain.Floor(f.Pos.X, f.Pos.Z); if (floor > Desk && floor < Desk + 0.45f) { f.Pos.Y = f.PrevPos.Y = f.Ground = floor; }
        }

        private static void Act(Actor a, float t)
        {
            var f = a.Body; var at = a.Start; f.Vel = default; f.Ground = Desk; var landed = 1000f;
            foreach (var w in a.Ways)
            {
                if (t < w.From) break;
                if (t >= w.To) { if (w.High > 0f) landed = t - w.To; at = w.Place; continue; }
                var k = (t - w.From) / (w.To - w.From); var way = w.Place + at * -1f; var time = 1f / (w.To - w.From);
                f.Vel = way * time;
                f.Vel.Y += w.High * 4f * (1f - 2f * k) * time;
                at = at + way * k; at.Y += w.High * 4f * k * (1f - k);
                if (Mathf.Abs(way.X) > 0.8f && w.High <= 0f) f.Facing = way.X > 0f ? 1 : -1;
                f.Pos = f.PrevPos = at;
                if (w.High <= 0f) { f.Ground = at.Y; f.Vel.Y = 0f; }
                a.View.Act = default;
                return;
            }
            f.Pos = f.PrevPos = at; f.Ground = Mathf.Min(at.Y, a.Ways.Count > 0 && t >= a.Ways[0].To ? Desk : at.Y);
            foreach (var l in a.Looks) if (t >= l.at) f.Facing = l.side;
            // A landing squashes everybody a little.
            var flat = landed < 0.3f ? (1f - landed / 0.3f) * (1f - landed / 0.3f) : 0f;
            a.View.Act = new PuppetFighterView.Acting { Tall = -0.2f * flat, Wide = 0.16f * flat };
        }

        private void Act(float dt)
        {
            var t = _time;
            foreach (var h in _heroes) Put(h, t);
            foreach (var g in _grunts) Put(g, t);
            Put(_wizard, t); Put(_cat, t); Put(_boss, t);
            ActHeroes(t); ActCat(t); ActWizard(t); ActGrunts(t); ActBoss(t);
            foreach (var a in Everybody())
            {
                var here = t >= a.In && t < a.Out;
                if (a.View.gameObject.activeSelf != here) a.View.gameObject.SetActive(here);
                // Out of the page with a pop.
                var pop = t - a.In;
                if (here && pop < 0.4f) { var k = Mathf.Exp(-pop * 9f) * Mathf.Cos(pop * 26f); a.View.Act.Wide += 0.35f * k; a.View.Act.Tall += 0.35f * k; }
                if (here) a.View.Render(a.Body, a.Slot, 1f, dt);
            }
            ActPencil(t, dt); ActHand(t); ActScribbles(t); ActChildren(t); ActCase(t); ActBolt(t); ActRings(t);
        }

        private IEnumerable<Actor> Everybody()
        {
            foreach (var h in _heroes) yield return h;
            foreach (var g in _grunts) yield return g;
            yield return _cat; yield return _boss; yield return _wizard;
        }

        private void ActHeroes(float t)
        {
            for (var i = 0; i < 4; i++)
            {
                ref var act = ref _heroes[i].View.Act;
                // Leaning in to see who the new one is, and jumping back from what he does.
                act.Tilt += 5f * During(t, 27.2f, 31f, 0.5f); act.Nod += -6f * During(t, 27.4f, 30.8f, 0.4f);
                if (i != 2) { act.Tilt -= 9f * During(t, 35.6f, 38.6f, 0.3f); act.Hop += Shiver(t, 35.9f, 37.6f) * 0.02f; }
                act.Tilt += 3f * During(t, 41.8f, 43.2f, 0.4f);
            }
            void Nod(int hero, float at, float deep, float slow)
            {
                ref var act = ref _heroes[hero].View.Act; var k = Bump(t, at, at + slow);
                act.Nod += 26f * deep * k; act.Tilt += 7f * deep * k; act.Tall -= 0.05f * deep * k; act.Wide += 0.03f * deep * k;
            }
            Nod(0, Nods, 1f, 0.42f); Nod(1, Nods + 0.4f, 0.9f, 0.4f);
            for (var n = 0; n < 3; n++) Nod(3, Nods + 0.75f + n * 0.17f, 0.8f, 0.16f);
            Nod(2, Nods + 1.3f, 1.5f, 0.6f);

            ref var dragon = ref _heroes[0].View.Act; ref var unicorn = ref _heroes[1].View.Act; ref var potato = ref _heroes[2].View.Act; ref var kiwi = ref _heroes[3].View.Act;
            dragon.Tilt += Shiver(t, 23.5f, 24.3f) * 4f; unicorn.Nod += -22f * Bump(t, 23.7f, 24.4f); unicorn.Tilt -= 5f * Bump(t, 23.7f, 24.4f);
            // Flat on its belly, and delighted.
            var flop = During(t, 23.95f, 24.75f, 0.16f); potato.Tall -= 0.22f * flop; potato.Wide += 0.12f * flop; potato.Hop += 0.35f * Mathf.Abs(Mathf.Sin((t - 24.75f) * 9f)) * During(t, 24.75f, 25.45f, 0.1f);
            kiwi.Hop += 0.45f * Mathf.Abs(Mathf.Sin(t * 8.5f)) * During(t, 23.3f, 27f, 0.4f);
            // The cat rubs against Potato.
            potato.Tilt += -5f * During(t, 26.2f, 27.6f, 0.4f) + 3f * Shiver(t, 26.3f, 27.5f) * 0.4f;
            // One paw out, where the cat was.
            potato.Tilt += 7f * During(t, 35.7f, 39.5f, 0.6f); potato.Nod += 6f * During(t, 35.7f, 39.5f, 0.6f);
            potato.Tall -= 0.05f * During(t, 42.2f, 43.8f, 0.4f);
            // Right. Together!
            for (var i = 0; i < 4; i++) { ref var act = ref _heroes[i].View.Act; var k = Bump(t, 46.25f + i * 0.04f, 46.6f + i * 0.04f); act.Hop += 0.6f * k; act.Tall += 0.06f * k; act.Nod -= 10f * k; }
            for (var i = 0; i < 4; i++) if (_playerOf[i] < 0) _heroes[i].View.Act.Hop += 0.55f * (Bump(t, HomeFrom + 0.2f, HomeFrom + 0.52f) + Bump(t, HomeFrom + 0.54f, HomeFrom + 0.86f));
        }

        private static float Shiver(float t, float from, float to) => Mathf.Sin(t * 52f) * During(t, from, to, 0.1f);

        private void ActCat(float t)
        {
            ref var act = ref _cat.View.Act;
            var rub = During(t, 26.2f, 27.6f, 0.3f) + During(t, 32.75f, 33.55f, 0.2f);
            act.Tilt += Mathf.Sin(t * 5.5f) * 6f * rub; act.Push += Mathf.Sin(t * 5.5f) * 0.12f * rub; act.EyesShut = rub > 0.4f;
            act.Hop += 0.12f * Mathf.Abs(Mathf.Sin(t * 11f)) * (Mathf.Abs(_cat.Body.Vel.X) > 0.5f ? 1f : 0f);
            // From here on it is being scribbled over.
            var fright = During(t, Scribbles, Reborn + 1f, 0.12f); act.Tall -= 0.22f * fright; act.Wide += 0.1f * fright; act.Push += Mathf.Sin(t * 60f) * 0.05f * fright;
            act.EyesShut |= t > Scribbles + 0.25f;
        }

        private void ActWizard(float t)
        {
            ref var act = ref _wizard.View.Act; var p = new EnemyPose();
            var running = Mathf.Abs(_wizard.Body.Vel.X) > 0.5f; var c = t * 2.4f;
            p.Arm = Mathf.Sin(c) * 3f; p.Hand = -Mathf.Sin(c) * 4f; p.Hat = Mathf.Sin(c - 0.8f) * 1.5f;

            // Climbing out: one tug, another, and the hat stays behind. He yanks it down, looks round and straightens it.
            float stuck = During(t, 26.75f, 27.35f, 0.05f), yank = Ramp(t, 27.35f, 27.5f);
            if (t < 27.6f) { p.HatUp += (1f - yank) * Ramp(t, 26.35f, 26.75f) * 150f; p.Hat += Mathf.Sin(t * 38f) * 6f * stuck; act.Tall -= 0.05f * Mathf.Abs(Mathf.Sin(t * 19f)) * stuck; p.Hand += 100f * During(t, 26.7f, 27.5f, 0.15f); }
            act.Tall -= 0.14f * Bump(t, 27.42f, 27.8f); act.Wide += 0.1f * Bump(t, 27.42f, 27.8f); p.Hat += 14f * Bump(t, 27.45f, 28.1f);
            act.Tilt += -6f * Bump(t, 27.75f, 28.15f) + 6f * Bump(t, 28.1f, 28.5f);

            // At the heroes, down at his own white robe, over to the colours, and then the eyebrows.
            act.Tilt += -7f * During(t, 28.4f, 28.95f, 0.15f); act.Tilt += 5f * During(t, 28.95f, 29.45f, 0.15f); act.Tall -= 0.05f * During(t, 28.95f, 29.45f, 0.15f); act.Tilt += 8f * During(t, 29.45f, 29.95f, 0.15f);
            p.Brow = 16f * (1f - Ramp(t, 29.9f, 30.05f)) - 7f * Bump(t, 29.9f, 30.3f);
            // Come here, pencil.
            var pull = During(t, 30.1f, Snap, 0.25f); p.Hand += 78f * pull; act.Tilt -= 7f * pull; act.Push += Mathf.Sin(t * 48f) * 0.035f * During(t, 30.6f, Snap, 0.3f);
            p.Hand += 118f * During(t, Snap, 32.5f, 0.12f); act.Tall += 0.1f * Bump(t, Snap, Snap + 0.35f); act.Hop += 0.35f * Bump(t, Snap, Snap + 0.35f);
            // Down at the cat. For a moment he might be nice.
            act.Tilt -= 6f * During(t, 32.7f, Scribbles, 0.3f); p.Brow += 12f * During(t, 32.9f, Scribbles - 0.15f, 0.2f); p.Hand += 40f * During(t, 33f, Scribbles, 0.3f);
            // He is not.
            var mad = During(t, Scribbles, Reborn, 0.1f); p.Hand += (62f + Mathf.Sin(t * 31f) * 34f) * mad; act.Tilt -= (9f + Mathf.Sin(t * 31f) * 3f) * mad; act.Hop += Mathf.Abs(Mathf.Sin(t * 15f)) * 0.08f * mad; p.Hat += Mathf.Sin(t * 31f - 1f) * 7f * mad;
            act.Tilt += 6f * During(t, Reborn, 36.8f, 0.3f); p.Hand += 60f * During(t, Reborn, 36.8f, 0.3f);
            // That! And two little ones for you.
            p.Arm += 34f * During(t, 37f, 37.9f, 0.14f); act.Tilt += 7f * During(t, 37f, 37.9f, 0.14f);
            for (var i = 0; i < 2; i++) { var at = GruntIn(i) - 0.3f; p.Hand += 95f * Bump(t, at, at + 0.36f); act.Tilt -= 7f * Bump(t, at, at + 0.36f); }
            p.Arm += 30f * During(t, 39f, 39.6f, 0.12f); act.Tilt += 9f * During(t, 39f, 39.6f, 0.12f);
            var laugh = During(t, 39.6f, Flee, 0.12f); act.Tilt -= 11f * laugh; act.Tall += 0.045f * Mathf.Sin(t * 27f) * laugh; act.Hop += 0.05f * Mathf.Abs(Mathf.Sin(t * 13.5f)) * laugh; p.Hat += Mathf.Sin(t * 27f) * 4f * laugh; p.Arm += Mathf.Sin(t * 27f) * 5f * laugh;
            if (running) { act.Tilt += 9f; p.Hand += 74f + Mathf.Sin(t * 24f) * 9f; p.Arm += 16f + Mathf.Sin(t * 24f) * 8f; p.Hat += -9f + Mathf.Sin(t * 24f) * 4f; p.HatUp += 6f * Mathf.Abs(Mathf.Sin(t * 12f)); }
            if (laugh > 0.3f || running || During(t, Snap, 32.4f, 0.05f) > 0f || During(t, Scribbles + 0.1f, 36.9f, 0.05f) > 0f) act.Face = _set.wizardLaughs;
            act.Pose = p;
        }

        private void ActGrunts(float t)
        {
            for (var i = 0; i < 2; i++)
            {
                ref var act = ref _grunts[i].View.Act; var age = t - GruntIn(i);
                if (age < 0f) continue;
                act.Tall += -0.45f * Mathf.Exp(-age * 7f) * Mathf.Cos(age * 22f); act.Wide += 0.4f * Mathf.Exp(-age * 7f) * Mathf.Cos(age * 22f);
                // They find it all very funny, and then they scurry after him in little jumps.
                var glee = During(t, 39.5f, 40.85f, 0.15f); act.Hop += 0.35f * Mathf.Abs(Mathf.Sin(t * 12f + i)) * glee; act.Tall += 0.06f * Mathf.Sin(t * 24f + i * 2f) * glee;
                if (_grunts[i].Body.Vel.X > 0.5f) { act.Tilt += 10f; act.Hop += 0.4f * Mathf.Abs(Mathf.Sin(t * 13f + i * 1.3f)); }
            }
        }

        private void ActBoss(float t)
        {
            ref var act = ref _boss.View.Act; var age = t - Reborn;
            if (age < 0f) return;
            act.Tall += -0.5f * Mathf.Exp(-age * 5f) * Mathf.Cos(age * 17f); act.Wide += 0.42f * Mathf.Exp(-age * 5f) * Mathf.Cos(age * 17f);
            var roar = During(t, 35.75f, 36.75f, 0.18f);
            var p = new EnemyPose { Body = roar > 0f, Tall = 0.16f * roar + Mathf.Sin(t * 38f) * 0.03f * roar, Wide = 0.2f * roar - Mathf.Sin(t * 38f) * 0.03f * roar, Push = Mathf.Sin(t * 74f) * 0.06f * roar, Tilt = -6f * roar, Ear = 34f * roar, Step = 16f * roar };
            if (roar <= 0f) p.Ear = 8f * Mathf.Max(0f, Mathf.Sin(t * 1.7f));
            act.Pose = p;
            if (_boss.Body.Vel.X > 0.5f && !_boss.Body.Airborne) act.Tilt += 8f;

        }

        // ---- Things ----

        private static Vector3 InPlane(float degrees) => ViewMap.Upright * new Vector3(Mathf.Cos(degrees * Mathf.Deg2Rad), Mathf.Sin(degrees * Mathf.Deg2Rad), 0f);

        /// <summary>The way of a stroke on the page: where its point is in the world.</summary>
        private Vector3 OnPage(float t, out bool down)
        {
            var at = _strokes.wizard.At(t * Hurry, out down);
            return new Vector3(WizardAt.x + (at.x - 0.5f) * WizardWide, WizardAt.y + at.y * WizardHigh, PageAt);
        }

        /// <summary>The same spot on the screen, but this much closer to the lens, so that nothing dips into the page.</summary>
        private static Vector3 Closer(Vector3 at, float t, float by)
        {
            var eye = Camera(t).Focus - ViewMap.Upright * Vector3.forward * Diorama.Distance;
            return at + (eye - at).normalized * by;
        }
        private const float Near = 1.7f;

        private Vector3 HandTip(float t, out bool down)
        {
            down = false;
            var idle = new Vector3(12.4f, 0.6f, 6.5f); var ready = OnPage(0f, out _);
            if (t < Draws) return Vector3.Lerp(idle, ready, Ramp(t, 1.0f, Draws));
            var end = OnPage(1000f, out _);
            if (t < Drawn) return OnPage(t - Draws, out down) + new Vector3(0f, 0.05f, -0.42f) * _strokes.wizard.Up((t - Draws) * Hurry);
            // Leans back to look, and then he is off to fetch a colour, with the pencil still in his hand. He never gets there.
            var look = end + new Vector3(1.0f, 0.3f, -0.8f);
            if (t < 11.55f) return Vector3.Lerp(end, look, Ramp(t, Drawn, Drawn + 0.45f)) + Vector3.up * 0.04f * Mathf.Sin(t * 20f) * During(t, 10.95f, 11.4f, 0.15f);
            var way = Ramp(t, 11.55f, Bell + 0.1f); var stop = Vector3.Lerp(look, LetGo, way) + Vector3.up * 0.35f * Mathf.Sin(way * Mathf.PI);
            // The bell: a start, and nothing moves. Then home!
            stop += new Vector3(0.05f, 0.16f, -0.05f) * (Ramp(t, Bell + 0.1f, Bell + 0.17f) - 0.5f * Ramp(t, Bell + 0.17f, Bell + 0.34f));
            return stop; // From here on ActHand takes it away.
        }
        /// <summary>Where the point of the pencil is when the hand lets go of it.</summary>
        private static readonly Vector3 LetGo = new Vector3(10.4f, 3.75f, 5.6f);

        /// <summary>The picture of the hand in units: how large it is, and where in it the point of the pencil is, from its upper left. As in Tools/Art/intro/hand.py.</summary>
        private const float HandWide = 11f, HandX = 1.2f, HandY = 1.0f;

        /// <summary>The elbow rests somewhere below the picture, so the whole arm swings around it while the point travels over the page.</summary>
        private float HandTurn(float t, Vector3 tip)
        {
            var arm = new Vector2(4.6f, -7.5f); var rest = new Vector2(WizardAt.x - 0.2f, WizardAt.y + 1.7f) + arm;
            var free = Ramp(t, Drawn, Drawn + 0.9f); var calm = new Vector2(tip.x, tip.y); var small = 0f;
            if (t < Drawn + 0.9f)
            {
                // The arm only follows the big movements. The small ones come out of the hand, which rocks on its heel.
                calm = Vector2.zero; for (var i = -4; i <= 4; i++) { var p = HandTip(t + i * 0.055f, out _); calm += new Vector2(p.x, p.y) / 9f; }
                var heel = calm + new Vector2(1.5f, -1.3f); small = Vector2.SignedAngle(heel - calm, heel - new Vector2(tip.x, tip.y));
            }
            var swing = (Vector2.SignedAngle(arm, rest - calm) * 0.8f + Mathf.Clamp(small, -14f, 14f) * 0.32f) * (1f - free);
            return swing - 5f * free * (1f - Ramp(t, 11.55f, Bell)) + 7f * Ramp(t, Bell + 0.1f, Bell + 0.18f);
        }

        /// <summary>A finger on its own sheet, in units from the point of the pencil: the middle of the sheet's lower edge, its size, and the joint it turns around. Printed by hand.py.</summary>
        private static readonly Vector2 ThumbFoot = new Vector2(0.713f, -0.838f), ThumbSize = new Vector2(0.823f, 0.810f), ThumbJoint = new Vector2(0.940f, -0.704f),
            IndexFoot = new Vector2(0.753f, -0.058f), IndexSize = new Vector2(0.898f, 0.496f), IndexJoint = new Vector2(1.025f, 0.269f);

        /// <summary>
        /// A startled hand pulls back the way the pencil points, so the pencil slides out between the fingertips and hangs in the air for a
        /// moment. It starts to fall a little later, and until it is clear the hand goes down with it: they only ever move apart along the
        /// pencil, and nothing goes through a finger.
        /// </summary>
        private const float Falls = 0.09f, Clear = 0.20f, ClearBy = 2.45f;
        private static float Slid(float k) => k < Clear ? ClearBy * Mathf.Pow(Mathf.Max(0f, k) / Clear, 1.7f) : ClearBy * (1f + 1.7f * (k - Clear) / Clear);
        private void PullAway(float t, out Vector3 at, out float turned)
        {
            var k = t - Drops; var pencil = _fall.At(Mathf.Min(k, Clear) - Falls); var late = Mathf.Max(0f, k - Clear);
            at = pencil.Tip + pencil.Way * Slid(k) - ViewMap.Up * (2.0f * late + 9f * late * late);
            turned = Mathf.Atan2(Vector3.Dot(pencil.Way, ViewMap.Up), Vector3.Dot(pencil.Way, ViewMap.Upright * Vector3.right)) * Mathf.Rad2Deg + 10.6f - 40f * late;
        }

        private void ActHand(float t)
        {
            var on = t < Drops + 0.75f; _hand.Visible = _handShade.Visible = on; var open = t >= Drops; _thumb.Visible = _index.Visible = on && open;
            if (!on) return;
            var tip = HandTip(t, out _); var at = Closer(tip, t, Near); var turned = HandTurn(t, tip); if (open) PullAway(t, out at, out turned);
            var turn = Quaternion.AngleAxis(turned, ViewMap.Upright * Vector3.forward); var right = turn * ViewMap.Upright * Vector3.right; var up = turn * ViewMap.Up;
            _hand.Place(at + right * (HandWide * 0.5f - HandX) - up * (HandWide - HandY), right * HandWide, up * HandWide);
            _hand.Texture(open ? _set.handPalm : _set.hand);
            // The fingers let go of it: it lies in front of the palm and behind the thumb while the hand slips off.
            void Finger(PageDrawing sheet, Vector2 foot, Vector2 size, Vector2 joint, float degrees)
            {
                var bend = Quaternion.AngleAxis(degrees, Vector3.forward); Vector2 f = joint + (Vector2)(bend * (foot - joint)), r = bend * Vector2.right * size.x, u = bend * Vector2.up * size.y;
                sheet.Place(at + right * f.x + up * f.y, right * r.x + up * r.y, right * u.x + up * u.y);
            }
            var wide = Ramp(t, Drops, Drops + 0.09f);
            Finger(_thumb, ThumbFoot, ThumbSize, ThumbJoint, 15f * wide); Finger(_index, IndexFoot, IndexSize, IndexJoint, -11f * wide);
            // The sun comes from the left, so the shadow falls to the right of the hand, and further the further the arm is from the page.
            var off = 0.05f + (PageAt - 0.12f - tip.z) * 0.9f; var fade = 0.62f * (1f - Ramp(t, 11.6f, Bell)); const float slant = -0.32f, tall = 1.1f;
            var flat = Quaternion.AngleAxis(HandTurn(t, tip), Vector3.forward); var side = flat * Vector3.right; var high = flat * new Vector3(slant, tall, 0f);
            _handShade.Place(new Vector3(tip.x + off, tip.y - off * 0.6f, PageAt - 0.02f) + side * (HandWide * 0.5f - HandX) - high * (HandWide - HandY), side * HandWide, high * HandWide);
            _handShade.Paint(2f, fade, 0f, Color.clear);
        }

        /// <summary>The shadow it throws away from the sun, which runs to meet it as it comes down, and the dark line where it touches the wood.</summary>
        private void ShadeThePencil(Vector3 tip, Vector3 way, bool on)
        {
            _pencilCast.Visible = _pencilTouch.Visible = on;
            if (!on) return;
            void Lay(PageDrawing sheet, float far, float wide, float dark)
            {
                Vector3 On(Vector3 p) { var air = Mathf.Max(0f, p.y - Desk); return new Vector3(p.x + 1.6f * far * air, Desk + 0.01f, p.z + 0.52f * far * air); }
                var a = On(tip + way * 0.04f); var b = On(tip + way * PencilLong); var along = b - a; var across = Vector3.Cross(along.normalized, Vector3.up) * wide; if (across.z < 0f) across = -across;
                sheet.Place((a + b) * 0.5f - across * 0.5f, along, across); sheet.Paint(2f, dark, 0f, Color.clear);
            }
            var high = Mathf.Max(0f, (tip + way * PencilLong * 0.5f).y - Desk - 0.06f); var low = Mathf.Max(0f, Mathf.Min(tip.y, (tip + way * PencilLong).y) - Desk - 0.06f);
            Lay(_pencilCast, 1f, 0.38f + 0.30f * high, 0.85f / (1f + 1.3f * high)); Lay(_pencilTouch, 0.25f, 0.46f, 0.80f * Mathf.Exp(-low * 9f) * Mathf.Exp(-high * 3f));
        }

        private void ActPencil(float t, float dt)
        {
            // Lies along its own X from the point to the rubber.
            Vector3 tip, way; var roll = 0f; var order = ViewMap.EffectOrder - 510; var evil = t >= Snap; var glow = 0.35f;
            if (t < Drops) { var at = HandTip(t, out _); tip = Closer(at, t, Near); way = InPlane(-10.6f + HandTurn(t, at)); } // In the hand it is part of the photograph.
            else if (t < 29.9f)
            {
                var now = _fall.At(t - Drops - Falls); tip = now.Tip; way = now.Way; roll = now.Roll;
                order = t < Drops + 0.75f ? ViewMap.EffectOrder - 498 : ViewMap.Order(tip.z) + 4; // First between the palm and the thumb. glow = 0.75f * (1f - 0.7f * Ramp(t, 21.5f, 23f));
            }
            else
            {
                var lying = _fall.End.Tip; var hover = new Vector3(8.0f, 3.5f, 3.2f); var hand = _wizard.View.Spot(BoneRole.Hand, new Vector2(60f, 672f)) + ViewMap.Up * 0.02f;
                var up = Ramp(t, 29.9f, 30.5f); var lead = InPlane(80f + 10f * Mathf.Sin(t * 26f) * During(t, 30.35f, 30.85f, 0.1f));
                if (t < Snap)
                {
                    // Shakes its head, backs away, and is dragged over all the same.
                    var drag = Ramp(t, 30.8f, Snap); drag = drag * drag;
                    tip = Vector3.Lerp(Vector3.Lerp(lying, hover, up) + new Vector3(-0.5f * Bump(t, 30.5f, 31.1f) + Mathf.Sin(t * 60f) * 0.04f * During(t, 30.8f, Snap, 0.1f), 0f, 0f), hand - lead * 1.05f, drag);
                    way = Vector3.Slerp(_fall.End.Way, lead, up); roll = _fall.End.Roll; glow = 0.8f; order = ViewMap.EffectOrder - 600;
                }
                else
                {
                    // In his fist, held by the middle. While he scribbles its point follows the scribble.
                    var scribbling = t >= Scribbles && t < Reborn; way = InPlane(_wizard.Body.Facing > 0 ? 62f : 118f);
                    if (scribbling) way = (hand - ScribblePoint(t)).normalized;
                    tip = scribbling ? ScribblePoint(t) : hand - way * 1.05f; glow = 0.75f + 0.25f * Mathf.Sin(t * 9f);
                    order = ViewMap.Order(_wizard.Body.Pos.Z) + 30;
                }
            }
            _tip = tip;
            _pencil.Visible = t >= Drops && t < 43f;
            _pencil.Place(tip, Quaternion.FromToRotation(Vector3.right, way) * Quaternion.Euler(roll, 0f, 0f), Vector3.one);
            _pencil.Order = order;
            // In the air it is meant to shine by itself a little.
            var bright = t < 29.9f ? 1.15f : 1.5f; _pencil.Tint = new Color(bright, bright, bright);
            if (evil != _taken) { _taken = evil; if (evil) _pencil.Colors = _set.pencilTaken; }
            var middle = tip + way * PencilLong * 0.5f; const float size = 3.9f; var c = evil ? Purple : Gold; c.a = glow * Mathf.Lerp(0.55f, 1.9f, _storm != null ? _storm.weight : 0f);
            _pencilGlow.Visible = t >= Bolt && t < 43f; // An ordinary pencil, until the lightning. _pencilGlow.Order = order - 1;
            _pencilGlow.Place(middle - ViewMap.Up * size * 0.5f, ViewMap.Upright * Vector3.right * size, ViewMap.Up * size); _pencilGlow.Paint(2f, 0f, 0f, c, 0.001f);
            ShadeThePencil(tip, way, t >= Drops && t < 30.3f);

        }

        private static float ScribbleWide(float t) => Mathf.Lerp(1.9f, 3.5f, Ramp(t, Scribbles, Reborn));
        private static readonly Vector3 ScribbleFoot = new Vector3(7.75f, Desk - 0.15f, 3.0f);
        private Vector3 ScribblePoint(float t)
        {
            var s = _strokes.scribble; var at = s.At((t - Scribbles) / (Reborn - Scribbles) * s.seconds, out _); var wide = ScribbleWide(t);
            return ScribbleFoot + ViewMap.Upright * new Vector3((at.x - 0.5f) * wide, at.y * wide, -0.1f);
        }

        private void ActScribbles(float t)
        {
            var on = t >= Scribbles && t < Reborn + 0.1f; _scribble.Visible = on;
            if (on)
            {
                var wide = ScribbleWide(t);
                _scribble.Order = ViewMap.Order(3.0f) + 40; _scribble.Place(ScribbleFoot + ViewMap.Upright * new Vector3(Mathf.Sin(t * 57f) * 0.04f, 0f, 0f), ViewMap.Upright * Vector3.right * wide, ViewMap.Up * wide);
                _scribble.Paint(Mathf.Clamp01((t - Scribbles) / (Reborn - Scribbles)) * 1.02f, 1f, 0f, new Color(Purple.r, Purple.g, Purple.b, 0.25f), 0.02f);
            }
            for (var i = 0; i < 2; i++)
            {
                // A quick curl in the air that drops and lands as a grunt.
                var at = GruntIn(i); var k = (t - (at - 0.36f)) / 0.36f; _curls[i].Visible = k > 0f && k < 1f;
                if (k <= 0f || k >= 1f) continue;
                var land = ViewMap.World(_grunts[i].Start); var from = new Vector3(9.3f, 4.8f, 3.8f); var fall = Mathf.Clamp01((k - 0.35f) / 0.65f);
                var foot = Vector3.Lerp(from, land, fall) + ViewMap.Up * 1.1f * 4f * fall * (1f - fall) * 0.6f; var size = Mathf.Lerp(0.7f, 1.6f, k);
                _curls[i].Order = ViewMap.Order(land.z) + 40; _curls[i].Place(foot, Quaternion.AngleAxis(fall * 300f, Vector3.back) * ViewMap.Upright * Vector3.right * size, Quaternion.AngleAxis(fall * 300f, Vector3.back) * ViewMap.Up * size);
                _curls[i].Paint(k * 1.7f, 1f, 0f, new Color(Purple.r, Purple.g, Purple.b, 0.4f), 0.03f);
            }
        }

        /// <summary>Nobody is ever seen, only their shadows on the page, as large as they are themselves: heads, shoulders and school bags, for the rest of them is below the edge of the desk.</summary>
        private void ActChildren(float t)
        {
            for (var i = 0; i < _children.Length; i++)
            {
                var from = Leave + 0.1f + i * 0.34f + (i % 3) * 0.06f; var k = (t - from) / (1.35f - 0.05f * i); _children[i].Visible = k > 0f && k < 1f;
                if (k <= 0f || k >= 1f) continue;
                var way = i == 2 ? 1f : -1f; var x = 6.5f + way * Mathf.Lerp(-18f, 18f, k); var high = 9.8f + (i * 37 % 5) * 0.6f; var step = t * 10.5f + i; var bob = Mathf.Abs(Mathf.Sin(step)) * 0.6f;
                var texture = ArtSet.Pick(_set.children, i % Mathf.Max(1, _set.children.Length)); var wide = high * Aspect(texture);
                var lean = Quaternion.AngleAxis(-way * (3f + 2.5f * Mathf.Sin(step)), Vector3.forward);
                _children[i].Place(new Vector3(x, 0.5f + bob, 7.6f), lean * Vector3.right * wide * way, lean * Vector3.up * high);
                _children[i].Paint(2f, 0.5f, 0f, Color.clear);
            }
        }

        private void ActCase(float t)
        {
            var at = ViewMap.World(CaseAt); var turn = Quaternion.identity; var order = ViewMap.Order(CaseAt.Z - 0.66f); const float grab = 38.0f;
            var rattle = During(t, Leave + 0.2f, Door, 0.3f); at += new Vector3(Mathf.Sin(t * 47f) * 0.02f, Mathf.Abs(Mathf.Sin(t * 31f)) * 0.03f, 0f) * rattle;
            if (t >= grab)
            {
                var b = _boss.Body; var run = Mathf.Abs(b.Vel.X) > 0.5f; var bob = Mathf.Abs(Mathf.Sin(t * (run ? 11f : 2.6f))) * 0.2f;
                var held = _boss.Spot + new Vector3(2.75f * b.Facing, 0.85f + bob, -0.72f); var k = Ramp(t, grab, grab + 0.2f);
                at = Vector3.Lerp(at, held, k); turn = Quaternion.Euler(0f, 0f, (Mathf.Sin(t * (run ? 14f : 2.6f)) * 4.5f - 5f * b.Facing) * k); order = ViewMap.Order(b.Pos.Z) + 4;
            }
            _case.Visible = t < 43.4f; _case.Place(at, turn, Vector3.one); _case.Order = order;
            _caseShade.enabled = t >= grab && t < 43.4f; StandIn.Flat(_caseShade, new Vector3(at.x, Desk, at.z), 2.8f, 1.15f);
        }

        private void ActBolt(float t)
        {
            // It is laid over the finished picture, or the dark room would swallow it.
            var k = t - Bolt + 0.09f;
            BoltStrength = k > 0f && k < 0.42f ? 1f - Ramp(k, 0.15f, 0.42f) : 0f;
        }

        private void ActRings(float t)
        {
            for (var h = 0; h < 4; h++)
            {
                if (_playerOf[h] < 0) continue;
                var r = _rings[_playerOf[h]]; var k = t - 48.3f - 0.1f * _playerOf[h]; r.enabled = k > 0f;
                if (k <= 0f) continue;
                var s = 1f + Mathf.Exp(-k * 7f) * Mathf.Cos(k * 18f) * 0.6f; var at = _heroes[h].Spot;
                StandIn.Flat(r, new Vector3(at.x, Desk, at.z), 1.75f * s, 1.35f * s);
            }
        }

        // ---- Light and camera ----

        private void Light()
        {
            var t = _time;
            // The lamps click off, a cloud takes the sun, and it all comes back after the lightning. The deed has a shadow of its own.
            var dark = 0.42f * Ramp(t, 17.5f, 17.57f) + 0.58f * Ramp(t, 17.7f, 18.9f); dark *= 1f - Ramp(t, 21.4f, 23.4f);
            dark = Mathf.Max(dark, 0.42f * Ramp(t, Snap, Snap + 0.5f) * (1f - 0.55f * Ramp(t, 36.8f, 38f)) * (1f - Ramp(t, 41.5f, 43f)));
            if (_storm != null) _storm.weight = dark;
            var flash = t < Bolt ? 0f : Mathf.Pow(Mathf.Clamp01(1f - (t - Bolt) / 0.65f), 2f) * 0.94f; // Exactly one, and it only fades. Never make it flicker.
            if (flash > 0f) Veil = new Color(1f, 0.98f, 0.94f, flash);
        }

        /// <summary>Where the camera has to look for this spot on the page to be in the middle, showing this much of the page to each side.</summary>
        private static Key Page(float at, float x, float y, float half) => new Key { At = at, X = x, Y = y + (PageAt - 2.75f) * Mathf.Tan(ViewMap.CameraPitch * Mathf.Deg2Rad), Half = half * Diorama.Distance / (Diorama.Distance + (PageAt - 2.75f) / ViewMap.HeightOnScreen) };
        private static Key On(float at, float x, float y, float half) => new Key { At = at, X = x, Y = y, Half = half };

        private static readonly Key[] Moves =
        {
            On(0f, 0f, 4.2f, 8f), Page(1.9f, 5.9f, 5.0f, 9.8f), Page(2.6f, 6.2f, 5.0f, 9.7f), Page(6.4f, 9.6f, 5.2f, 6.4f), Page(9.4f, 10.2f, 5.0f, 5.0f), Page(10.8f, 10.2f, 5.0f, 4.9f),
            Page(12.4f, 10.1f, 3.0f, 6.8f), Page(14.0f, 9.8f, 2.6f, 7.0f), Page(15.3f, 7.4f, 4.3f, 9.2f), Page(17.2f, 6.0f, 4.6f, 9.6f), Page(19.6f, 5.6f, 4.6f, 9.3f), Page(21.5f, 5.5f, 4.6f, 9.3f),
            On(23.4f, 4.9f, 4.1f, 8.2f), On(26f, 6.2f, 4.0f, 7.0f), On(27.4f, 7.9f, 3.9f, 5.8f), On(30f, 8.4f, 3.9f, 5.2f), On(33.4f, 8.2f, 3.8f, 4.9f), On(35.1f, 7.8f, 3.9f, 5.2f), On(35.8f, 7.4f, 4.2f, 6.8f),
            On(37.4f, 9.0f, 4.1f, 7.2f), On(40.4f, 9.6f, 4.0f, 7.3f), On(41.7f, 12.6f, 4.0f, 7.2f), On(42.7f, 1.2f, 3.6f, 5.3f), On(45.9f, 1.0f, 3.5f, 4.9f), On(47.3f, 0.6f, 3.8f, 6.2f), On(49.0f, 0f, 4.2f, 8f), On(60f, 0f, 4.2f, 8f)
        };

        /// <summary>Smooth through all the marks, never past them.</summary>
        private static Shot Camera(float t)
        {
            var i = 0; while (i < Moves.Length - 2 && t >= Moves[i + 1].At) i++;
            float Of(int k, int what) => what == 0 ? Moves[k].X : what == 1 ? Moves[k].Y : Moves[k].Half;
            float Slope(int k, int what)
            {
                if (k <= 0 || k >= Moves.Length - 1) return 0f;
                var a = (Of(k, what) - Of(k - 1, what)) / (Moves[k].At - Moves[k - 1].At); var b = (Of(k + 1, what) - Of(k, what)) / (Moves[k + 1].At - Moves[k].At);
                return a * b <= 0f ? 0f : 2f * a * b / (a + b);
            }
            float Along(int what)
            {
                var h = Moves[i + 1].At - Moves[i].At; var s = Mathf.Clamp01((t - Moves[i].At) / h); float s2 = s * s, s3 = s2 * s;
                return (2f * s3 - 3f * s2 + 1f) * Of(i, what) + (s3 - 2f * s2 + s) * h * Slope(i, what) + (3f * s2 - 2f * s3) * Of(i + 1, what) + (s3 - s2) * h * Slope(i + 1, what);
            }
            return new Shot { Focus = new Vector3(Along(0), Along(1), 2.75f), HalfWidth = Along(2) };
        }

        /// <summary>The page is further away than the path, so the lens has to follow the story.</summary>
        private void Focus(Shot shot)
        {
            if (_focus == null) return;
            var page = 1f - Ramp(_time, 22f, 24f);
            _focus.focusDistance.value = Mathf.Lerp(20f, Diorama.Distance + (PageAt - 2.75f) * ViewMap.HeightOnScreen + (shot.Focus.y - 4.8f) * 0.5f, page * Ramp(_time, 0.3f, 1.8f));
        }

        // ---- Sounds and sparks, once each ----

        private void At(float time, Action what) => _cues.Add(new Cast { At = time, Do = what });
        private void Hear(float time, Cue cue, float pan = 0f, float pitch = 1f) => At(time, () => Sound?.Invoke(cue, pan, pitch));

        private void Script()
        {
            // Someone new. One recording for the whole drawing, cut to the strokes by Tools/Audio/recorded.py.
            Hear(Draws, Cue.Drawing, 0.1f); Hear(10.72f, Cue.Giggle, 0.1f); Hear(11.0f, Cue.Giggle, -0.3f, 1.13f); // His friend is watching.
            // The only twinkle: the moment the eyebrows turn him into a villain.
            At(Drawn, () => { foreach (var side in new[] { -0.42f, 0.30f }) _effects.Sparkles(new Vector3(WizardAt.x + side, WizardAt.y + 1.78f, PageAt - 0.3f), 4, Gold); });

            // The bell. Everything stops for a moment, the pencil falls, and only then does the class get going.
            Hear(Bell, Cue.SchoolBell, -0.15f); Hear(Drops + Falls + _fall.Hits[0].at, Cue.PencilDrop, 0.15f); Hear(Leave - 0.1f, Cue.ClassLeaves, -0.1f);
            for (var i = 0; i < 8; i++) At(Leave + 0.4f + i * 0.38f, () => _shake = Mathf.Max(_shake, 0.05f));
            Hear(Leave + 0.5f, Cue.Rattle, 0.05f, 1.2f); Hear(Leave + 1.6f, Cue.Rattle, 0.05f, 1.3f);
            At(Door, () => _shake = 0.12f); Hear(Door, Cue.DoorShuts, -0.4f); Hear(17.5f, Cue.LightSwitch, -0.4f, 0.75f);
            for (var i = 0; i < 4; i++) Hear(17.85f + i * 0.45f, Cue.ClockTick, 0.2f, i % 2 == 0 ? 1f : 0.86f);
            Hear(17.95f, Cue.FarThunder, 0.3f);

            // Lightning.
            Hear(Bolt - 0.03f, Cue.Thunder, 0.05f); At(Bolt, () => _shake = 0.45f);

            // Off the page.
            for (var i = 0; i < _leaves.Length; i++)
            {
                var n = i; var at = _leaves[i]; var x = i < 4 ? HeroesAt[i].x : i == 4 ? WizardAt.x : CatAt.x; var y = i < 4 ? HeroesAt[i].y : PageLine;
                At(at, () => { _effects.Sparkles(new Vector3(x, y + 1f, PageAt - 0.4f), 12, n == 4 ? Purple : Gold); _effects.Bits(new Vector3(x, y + 1f, PageAt - 0.4f), Paper, 7, 3f); });
                Hear(at - 0.08f, Cue.PaperPop, x * 0.03f, i == 4 ? 0.62f : 0.86f + (at - 21.5f) * 0.11f);
            }
            foreach (var a in Everybody())
                foreach (var w in a.Ways)
                {
                    if (w.High <= 0f) continue;
                    var spot = ViewMap.World(w.Place); var big = a == _boss || a == _heroes[2];
                    At(w.To, () => { _effects.Dust(spot, 0f, big ? 6 : 3); if (big) _shake = Mathf.Max(_shake, 0.08f); });
                    Hear(w.To, big ? Cue.Thud : Cue.Land, spot.x * 0.03f - 0.1f);
                }
            Hear(24.6f, Cue.Mew, 0.2f); Hear(26.45f, Cue.Purr, 0f);
            Hear(26.8f, Cue.Rattle, 0.2f, 0.7f); Hear(27.36f, Cue.PaperPop, 0.2f, 0.75f);

            // The deed.
            Hear(29.92f, Cue.Slash, 0.2f, 0.8f); Hear(30.0f, Cue.Shimmer, 0.05f); Hear(30.5f, Cue.Shimmer, 0.05f, 1.15f);
            At(Snap, () => { _effects.Sparkles(_tip, 26, Purple); _effects.Rage(_tip - ViewMap.Up * 0.5f); _shake = 0.22f; }); Hear(Snap - 0.05f, Cue.Snatch, 0.15f);
            Hear(31.75f, Cue.Mew, 0f, 1.1f); At(32.75f, () => _effects.Hearts(_cat.Spot + Vector3.up * 1.6f)); Hear(32.6f, Cue.Purr, 0.05f, 1.05f);
            Hear(Scribbles - 0.02f, Cue.Scrawl, 0.05f); Hear(Scribbles + 0.05f, Cue.Mew, 0f, 1.35f);
            At(Reborn, () => { _effects.Rage(_boss.Spot + Vector3.up * 1.4f); _effects.Splat(_boss.Spot + Vector3.up * 1.4f, new Color(0.49f, 0.30f, 0.72f), 14); _shake = 0.4f; }); Hear(Reborn, Cue.BossAppear); Hear(35.7f, Cue.Roar);
            At(35.8f, () => _shake = 0.35f);

            // The getaway.
            Hear(37.1f, Cue.BigGrowl, 0.1f); Hear(38f, Cue.Rattle, 0.3f, 0.9f);
            for (var i = 0; i < 2; i++) { var g = _grunts[i]; Hear(GruntIn(i) - 0.32f, Cue.Stroke, 0.1f, 1.3f); At(GruntIn(i), () => { _effects.Splat(g.Spot + Vector3.up * 0.7f, new Color(0.49f, 0.30f, 0.72f), 8); _effects.Dust(g.Spot, 0f, 4); }); Hear(GruntIn(i), Cue.Splat, 0f, 1f + 0.15f * i); }
            Hear(39.02f, Cue.Throw, 0.1f, 0.8f); Hear(39.55f, Cue.WizardLaugh, 0.15f);
            Hear(Flee, Cue.Dash, 0.3f); Hear(40.8f, Cue.BossCharge, 0.4f); Hear(41.0f, Cue.Rattle, 0.4f); Hear(41.6f, Cue.Rattle, 0.6f);

            // The nod itself belongs to the drums in the music.
            for (var i = 0; i < 2; i++) { Hear(40.9f + i * 0.13f, Cue.Hop, 0.1f, 1.2f + 0.1f * i); Hear(41.3f + i * 0.13f, Cue.Hop, 0.35f, 1.25f + 0.1f * i); }
            Hear(46.3f, Cue.Jump, -0.1f); Hear(46.65f, Cue.Land, -0.1f);
            Hear(HomeFrom + 0.2f, Cue.Jump, -0.2f); Hear(HomeFrom + 0.54f, Cue.Jump, -0.15f, 1.1f); Hear(48.3f, Cue.Join, -0.3f);
            _cues.Sort((a, b) => a.At.CompareTo(b.At));
        }

        private static readonly Color[] Paper = { new Color(0.97f, 0.95f, 0.90f), new Color(0.90f, 0.87f, 0.82f) };
    }
}
