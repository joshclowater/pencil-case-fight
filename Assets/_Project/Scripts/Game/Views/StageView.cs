using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Lays out the place itself: the photographed parts of the level, the far walls behind them, and the things in it that
    /// move, break or fade. The photographs were taken with every obstacle exactly where the rules have it. If a block was
    /// changed since then it is moved and stretched to its new place, but its shadow stays behind until the level is
    /// photographed again. The title and the training room show the very beginning of the level, brought down to height 0.
    /// </summary>
    public sealed class StageView : MonoBehaviour
    {
        /// <summary>The floor is drawn a little deeper than anyone can walk.</summary>
        public const float FrontEdge = -0.6f, BackWall = 6.8f;
        /// <summary>Where the tables end and the walls stand. The same as WALL in level.py.</summary>
        private const float TableEnd = 9.4f;
        /// <summary>The camera looks at a spot this far above the floor.</summary>
        public const float FocusHeight = 2.2f;
        private const float Sight = 16f;
        /// <summary>How the pictures of the far walls are made: their height, and how far up the line is where the wall meets the floor.</summary>
        private const float WallHigh = 12.5f, WallFoot = 3.5f;
        private static readonly Color Shade = new Color(0.20f, 0.11f, 0.06f, 0.30f);
        public static readonly Color[] Crayons =
        {
            new Color(0.91f, 0.34f, 0.32f), new Color(0.96f, 0.62f, 0.25f), new Color(0.98f, 0.82f, 0.32f),
            new Color(0.45f, 0.75f, 0.42f), new Color(0.36f, 0.62f, 0.90f), new Color(0.64f, 0.44f, 0.84f)
        };

        /// <summary>A piece of the stage that is switched off while it is far away.</summary>
        private struct Chunk { public GameObject Go; public float From, To; }

        private sealed class BlockArt
        {
            public Block Block; public Prop Body, Remains; public SpriteRenderer Shade;
            public Vector3 Foot, Scale; public float Width, Height, Wobble, Gone; public bool Broken;
        }

        private sealed class PadArt { public PadDef Def; public Prop Body; public SpriteRenderer Shade; public Vector3 Foot; public float Rise, Boing; }

        /// <summary>A desk fan has blades and blows scraps of paper. A magnet has arcs on the floor and a few on itself. Steam is nothing but puffs, and a conveyor belt is a row of tiles.</summary>
        private sealed class FanArt
        {
            public FanDef Def; public Prop Body, Blades; public Prop[] Tiles; public Vector3 Foot;
            public SpriteRenderer[] Bits; public Sheet[] Arcs; public float Blow, Turn, Wind;
        }

        /// <summary>What flies out of a block that is hit, and what is left of it.</summary>
        private sealed class Stuffing
        {
            public readonly string Remains; public readonly Color[] Bits;
            public Stuffing(string remains, params Color[] bits) { Remains = remains; Bits = bits; }
        }

        private static readonly Stuffing Crayon = new Stuffing("Broken", Crayons);
        private static readonly Stuffing Chalks = new Stuffing("BrokenChalk", Color.white, new Color(0.98f, 0.94f, 0.70f), Color.white, new Color(0.97f, 0.78f, 0.80f), new Color(0.74f, 0.86f, 0.95f), new Color(0.77f, 0.91f, 0.76f));
        /// <summary>White and pastel cards, with a little red from the box they were in.</summary>
        private static readonly Stuffing Cards = new Stuffing("BrokenCards", Color.white, new Color(0.99f, 0.95f, 0.72f), Color.white, new Color(0.98f, 0.80f, 0.84f), new Color(0.76f, 0.88f, 0.97f), new Color(0.85f, 0.24f, 0.21f), new Color(0.79f, 0.93f, 0.78f));
        /// <summary>Mostly milk, and scraps of the blue and white carton.</summary>
        private static readonly Stuffing Milk = new Stuffing("BrokenMilk", Color.white, new Color(0.97f, 0.97f, 0.93f), new Color(0.24f, 0.46f, 0.80f), Color.white);

        private static readonly Stuffing Crackers = new Stuffing("BrokenCrackers", new Color(0.93f, 0.66f, 0.28f), new Color(0.98f, 0.80f, 0.45f), new Color(0.85f, 0.24f, 0.18f), new Color(0.88f, 0.57f, 0.22f));
        private static readonly Stuffing Snack = new Stuffing("BrokenSnack", new Color(1f, 0.79f, 0.27f), new Color(0.55f, 0.72f, 0.36f), new Color(0.93f, 0.74f, 0.47f), new Color(0.66f, 0.83f, 0.74f), new Color(0.50f, 0.25f, 0.45f));

        private static Stuffing Inside(BlockKind kind)
        {
            switch (kind)
            {
                case BlockKind.ChalkBox: return Chalks;
                case BlockKind.FlashCards: return Cards;
                case BlockKind.MilkCarton: return Milk;
                case BlockKind.CrackerPack: return Crackers;
                case BlockKind.SnackTray: return Snack;
                default: return Crayon;
            }
        }

        /// <summary>Where the blades of the fan sit when it faces the player.</summary>
        private static readonly Vector3 FanHub = new Vector3(0f, 2.98f, -0.17f);
        /// <summary>How many rings a magnet has on their way at once, and how many fainter ones follow each, so that even a still picture shows which way they go.</summary>
        private const int MagnetRings = 6, Echoes = 3;
        /// <summary>A magnet and a steam vent warn this many ticks before their gust.</summary>
        private const float MagnetWarns = 40f;
        private const int SteamPuffs = 16;
        /// <summary>How long one piece of the belt is, in units. The same as in cafe_belt.py.</summary>
        private const float BeltTile = 6f;
        /// <summary>The lid is off for this long before the treasure jumps out.</summary>
        private const float LidFirst = 0.22f;

        private ArtSet _art;
        private DioramaSet _set;
        private Effects _effects;
        private GameObject _stage;
        private LevelArt _look;
        private int _level;
        private Terrain _terrain, _shown;
        private bool _asBackground, _built;
        private readonly List<Chunk> _chunks = new List<Chunk>();
        private readonly List<Mesh> _meshes = new List<Mesh>();
        private readonly List<BlockArt> _blocks = new List<BlockArt>();
        private readonly List<PadArt> _pads = new List<PadArt>();
        private readonly List<FanArt> _fans = new List<FanArt>();
        private readonly Dictionary<int, MeshRenderer> _walls = new Dictionary<int, MeshRenderer>();
        private Prop _treasure, _lid;
        private SpriteRenderer _treasureShade;
        private Vector3 _stand;
        private float _treasureFall, _shelf;

        public void Init(GameConfig config, Effects effects) { _art = config.art; _set = _art.diorama; _effects = effects; }

        /// <summary>How high the camera should ride here. The title scene is acted out at 0.</summary>
        public static float CameraHeight(GameSim sim, float cameraX) => sim.Phase == GamePhase.Title ? 0f : sim.Stage.Terrain.CameraHeight(cameraX);

        /// <summary>DeltaTime is 0 while the game is paused.</summary>
        public void Render(GameSim sim, float cameraX, float dt)
        {
            // Every run gets a fresh one, with all its boxes whole again.
            if (!_built || _terrain != sim.Stage.Terrain) Build(sim);
            var background = _terrain.Flat || sim.Phase == GamePhase.Title;
            if (background != _asBackground)
            {
                _asBackground = background;
                _stage.transform.position = background ? Vector3.down * _shown.Base(0f) : Vector3.zero;
                // In the training room nothing may stand around that one can walk through.
                foreach (var b in _blocks) { b.Body.Visible = !_terrain.Flat; b.Shade.enabled = !_terrain.Flat; }
            }
            foreach (var c in _chunks)
            {
                var near = c.To > cameraX - Sight && c.From < cameraX + Sight;
                if (c.Go.activeSelf != near) c.Go.SetActive(near);
            }
            if (background) return;
            foreach (var b in _blocks) if (Near(b.Foot.x, b.Width, cameraX)) RenderBlock(b, sim, dt);
            for (var i = 0; i < _pads.Count; i++) if (Near(_pads[i].Foot.x, 2f, cameraX)) RenderPad(_pads[i], i, sim, dt);
            foreach (var f in _fans)
                switch (f.Def.Kind)
                {
                    case FanKind.Conveyor: if (Near(f.Foot.x, f.Def.Reach + BeltTile, cameraX)) RenderConveyor(f, sim, cameraX, dt); break;
                    case FanKind.Steam: if (Near(f.Foot.x, 4f, cameraX)) RenderSteam(f, sim, dt); break;
                    case FanKind.Magnet: if (Near(f.Foot.x, 10f, cameraX)) RenderMagnet(f, sim, dt); break;
                    default: if (Near(f.Foot.x, 10f, cameraX)) RenderFan(f, sim, dt); break;
                }
            if (Near(_stand.x, 4f, cameraX)) RenderTreasure(dt);
        }

        private static bool Near(float x, float width, float cameraX) => Mathf.Abs(x - cameraX) < Sight + width * 0.5f;

        public void OnEvent(in SimEvent e)
        {
            if (_stage == null) return;
            switch (e.Type)
            {
                case SimEventType.BlockHit:
                    foreach (var b in _blocks)
                    {
                        if (b.Block.Index != (int)e.Value) continue;
                        b.Wobble = 1f;
                        _effects.Bits(ViewMap.World(e.Pos), Inside(b.Block.Def.Kind).Bits, 4, 3f);
                    }
                    break;
                case SimEventType.Bounced:
                    foreach (var p in _pads) if (Mathf.Abs(p.Def.X - e.Pos.X) < p.Def.Half + 0.6f && Mathf.Abs(p.Def.Z - e.Pos.Z) < p.Def.Half + 0.6f) p.Boing = 1f;
                    break;
                case SimEventType.StageCleared:
                    if (_treasureFall > 0f) break;
                    _treasureFall = 0.0001f;
                    _effects.Sparkles(_stand + ViewMap.Up * 1.8f, 10, new Color(1f, 0.9f, 0.45f));
                    break;
            }
        }

        // ---- Building ----

        private void Build(GameSim sim)
        {
            foreach (var m in _meshes) Destroy(m);
            if (_stage != null) Destroy(_stage);
            _meshes.Clear(); _chunks.Clear(); _blocks.Clear(); _pads.Clear(); _fans.Clear(); _walls.Clear();
            _treasureFall = 0f; _built = true; _asBackground = false;
            _terrain = sim.Stage.Terrain; _level = sim.LevelIndex; _look = _set.Level(_level);
            Diorama.Sunshine(_look);
            // The training room has a flat floor and no level of its own, so it borrows the look of the real one.
            _shown = _terrain.Flat ? new Terrain(sim.Level.Stage, sim.Tuning.Depth) : _terrain;
            _stage = new GameObject("Stage");
            _stage.transform.SetParent(transform, false);
            BuildWalls(sim.Level.Stage);
            foreach (var p in _look.parts)
                if (p.model != null || !StandIn.Waiting) Lay(p);
            foreach (var b in _shown.Blocks) _blocks.Add(MakeBlock(b));
            foreach (var p in sim.Stage.Pads)
            {
                var foot = new Vector3(p.X, _shown.Base(p.X), p.Z); var name = p.Kind == PadKind.RedJello ? "JelloRed" : p.Kind == PadKind.LimeJello ? "JelloLime" : "Spring"; var part = Part(name, p.X - 1f, p.X + 1f);
                var body = Loose(part, name, ViewMap.BlockOrder(p.Z + p.Half)); body.Floor = foot.y;
                _pads.Add(new PadArt { Def = p, Body = body, Shade = Shadow(part, foot, 1.7f, 1.2f), Foot = foot, Rise = sim.Stage.PadIsUp(p) ? 1f : 0f });
            }
            foreach (var f in sim.Stage.Fans)
                switch (f.Kind)
                {
                    case FanKind.Magnet: _fans.Add(MakeMagnet(f, Part("Magnet", f.X - f.Spread, f.X + f.Spread))); break;
                    case FanKind.Steam: _fans.Add(MakeSteam(f, Part("Steam", f.X - 2f, f.X + 2f))); break;
                    case FanKind.Conveyor: _fans.Add(MakeConveyor(f, Part("Conveyor", f.X - BeltTile, f.X + f.Reach + BeltTile))); break;
                    default: _fans.Add(MakeFan(f, Part("Fan", f.X - f.Reach, f.X + 1.5f))); break;
                }
            BuildTreasure(sim.Level);
        }

        /// <summary>What simply lies or stands there.</summary>
        private void Lay(LevelPart p)
        {
            if (p.order != PartOrder.Ground && p.order != PartOrder.Set) return;
            new Prop(Part(p.name, p.x0, p.x1), _set, p, p.order == PartOrder.Ground ? ViewMap.GroundOrder : ViewMap.Order(p.z)).Place(p.foot);
        }

        /// <summary>If this level is being shown, everything is laid out again the next time it is drawn.</summary>
        public void Renew(int level) { if (level == _level) _built = false; }

        /// <summary>A part that was downloaded during the game takes its place.</summary>
        public void Add(LevelPart p)
        {
            if (!_built || System.Array.IndexOf(_look.parts, p) < 0) return; // It may be for a later level.
            Lay(p);
            foreach (var b in _blocks)
            {
                if (b.Block.Index != p.block || b.Broken) continue;
                var part = b.Body.Go.transform.parent;
                Destroy(b.Body.Go);
                b.Body = new Prop(part, _set, p, ViewMap.BlockOrder(b.Block.Def.Z1)) { Visible = !_terrain.Flat };
                b.Body.Place(b.Foot, Quaternion.identity, b.Scale);
            }
        }

        public void AddWall(int level, int zone) { if (_built && level == _level && _walls.TryGetValue(zone, out var r)) Paint(r, zone); }

        /// <summary>A new piece of the stage that covers this stretch.</summary>
        private Transform Part(string label, float from, float to)
        {
            var go = new GameObject(label);
            go.transform.SetParent(_stage.transform, false);
            _chunks.Add(new Chunk { Go = go, From = from, To = to });
            return go.transform;
        }

        /// <summary>Size is only used for the box that stands in for a missing one.</summary>
        private Prop Loose(Transform part, string name, int order, Vector3 size = default) => new Prop(part, _set, _set.Find(_level, name) ?? new LevelPart { name = name, order = PartOrder.Loose, size = size }, order);

        private SpriteRenderer Shadow(Transform part, Vector3 foot, float wide, float deep)
        {
            var r = Draw.Sprite(part, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder - 10, Shade);
            r.transform.localPosition = foot; r.transform.localRotation = ViewMap.Flat;
            Draw.Size(r, wide, deep);
            return r;
        }

        private static readonly ZoneDef[] OneZone = { new ZoneDef { FromX = -20f } };

        private void BuildWalls(StageDef def)
        {
            var zones = def.Zones == null || def.Zones.Length == 0 ? OneZone : def.Zones; var last = def.Ground[def.Ground.Length - 1].X;
            float From(int i) => i >= zones.Length ? last : _look.wallFrom != null && i < _look.wallFrom.Length ? _look.wallFrom[i] : zones[i].FromX;
            // Each stands on the floor of its zone, which may still be climbing or falling where it begins.
            float Floor(int i) => _look.wallFloor != null && i < _look.wallFloor.Length ? _look.wallFloor[i] : _shown.Base((From(i) + From(i + 1)) * 0.5f);
            // From the lens: a wall on a lower floor is farther away.
            float Depth(int i) => (_look.wallAway != null && i < _look.wallAway.Length ? _look.wallAway[i] : 0f) - Floor(i) * ViewMap.DepthOnScreen;
            for (var i = 0; i < zones.Length; i++)
            {
                float from = From(i), to = From(i + 1);
                // Far things slide past more slowly, so they are in sight a little longer.
                if (to > from) Wall(Part("Wall " + zones[i].Name, from - 6f, to + 6f), i, from, to, Floor(i), i > 0 && Depth(i) > Depth(i - 1), i + 1 < zones.Length && Depth(i) > Depth(i + 1));
            }
        }

        private Vector3 Away(Vector3 foot, int zone) => foot + ViewMap.Upright * Vector3.forward * (_look.wallAway != null && zone < _look.wallAway.Length ? _look.wallAway[zone] : 0f);

        /// <summary>
        /// A picture standing far behind the floor and facing the lens. Next to a nearer wall it runs on behind that one, or one could
        /// look between the two. There, and above its top where the path climbs, it goes on as its own mirror image.
        /// </summary>
        private void Wall(Transform parent, int zone, float from, float to, float floor, bool onLeft, bool onRight)
        {
            Vector3 low = Away(new Vector3(0f, floor, TableEnd), zone) - ViewMap.Up * WallFoot, high = low + ViewMap.Up * WallHigh, more = high + ViewMap.Up * WallHigh * 0.4f;
            var go = new GameObject("Wall");
            go.transform.SetParent(parent, false);
            const float past = 3f; var fold = past / (to - from);
            var columns = new List<Vector2> { new Vector2(from, 0f), new Vector2(to, 1f) }; // Where, and which part of the picture.
            if (onLeft) columns.Insert(0, new Vector2(from - past, fold));
            if (onRight) columns.Add(new Vector2(to + past, 1f - fold));
            var spots = new List<Vector3>(); var uv = new List<Vector2>(); var faces = new List<int>();
            foreach (var c in columns)
            {
                var x = Vector3.right * c.x; var n = spots.Count;
                spots.Add(x + low); spots.Add(x + high); spots.Add(x + more);
                uv.Add(new Vector2(c.y, 0f)); uv.Add(new Vector2(c.y, 1f)); uv.Add(new Vector2(c.y, 0.6f));
                if (n > 0) for (var k = n - 3; k < n - 1; k++) faces.AddRange(new[] { k, k + 1, k + 3, k + 3, k + 1, k + 4 });
            }
            var mesh = new Mesh { name = "Wall" };
            mesh.SetVertices(spots); mesh.SetUVs(0, uv); mesh.SetTriangles(faces, 0);
            mesh.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = _set.backdrop; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false;
            Paint(r, zone);
            _walls[zone] = r;
            _meshes.Add(mesh);
        }

        private void Paint(MeshRenderer r, int zone)
        {
            var picture = ArtSet.Pick(_look.backdrops, zone); var block = new MaterialPropertyBlock();
            if (StandIn.Needed(picture, "wall " + (zone + 1))) block.SetColor("_Color", Color.HSVToRGB(0.08f + zone * 0.13f, 0.2f, 0.85f)); else block.SetTexture("_MainTex", picture);
            r.SetPropertyBlock(block);
        }

        private BlockArt MakeBlock(Block block)
        {
            var d = block.Def; var middle = (d.X0 + d.X1) * 0.5f; var deep = d.Z1 - d.Z0; var tall = Mathf.Max(d.Top0, d.Top1);
            var b = new BlockArt { Block = block, Foot = new Vector3(middle, _shown.Base(middle), (d.Z0 + d.Z1) * 0.5f), Width = d.X1 - d.X0, Scale = Vector3.one };
            LevelPart art = null;
            foreach (var p in _look.parts) if (p.block == block.Index) art = p;
            var part = Part(d.Kind.ToString(), d.X0 - 1f, d.X1 + 1f);
            if (art != null && art.size.x > 0f && art.size.y > 0f && art.size.z > 0f) b.Scale = new Vector3(b.Width / art.size.x, (tall - b.Foot.y) / art.size.y, deep / art.size.z);
            b.Height = ViewMap.Screen(tall - b.Foot.y, deep);
            b.Body = new Prop(part, _set, art ?? new LevelPart { name = d.Kind + " " + block.Index, order = PartOrder.Block, foot = b.Foot, size = new Vector3(b.Width, tall - b.Foot.y, deep) }, ViewMap.BlockOrder(d.Z1));
            b.Body.Place(b.Foot, Quaternion.identity, b.Scale);
            // What stands still has its shadow in the photograph of the floor.
            b.Shade = Shadow(part, b.Foot, b.Width + 0.7f, deep + 0.7f);
            b.Shade.gameObject.SetActive(d.Hits > 0);
            return b;
        }

        private FanArt MakeFan(FanDef def, Transform part)
        {
            // The fan is a real one and much bigger than the rules think. Its picture stands one unit back along the wind, or its foot would reach into the path.
            var x = def.X - def.WayX; var z = def.Z - def.WayZ;
            var f = new FanArt { Def = def, Foot = new Vector3(x, _shown.Base(x), z), Bits = new SpriteRenderer[30] };
            var order = ViewMap.Order(f.Foot.z - 0.3f);
            // The blades are drawn first, so that the cage goes over them.
            f.Blades = new Prop(part, "DeskFanBlades", _set, _set.Get(Extra.DeskFanBlades), order, new Vector3(2.5f, 2.5f, 0.17f)) { Floor = f.Foot.y };
            f.Body = Loose(part, "Fan", order + 1); f.Body.Floor = f.Foot.y;
            Shadow(part, f.Foot, 4.4f, 2.9f);
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var streak = i % 3 == 0;
                f.Bits[i] = Draw.Sprite(part, "Paper Bit", _art.square, _art.cutout, 0, streak ? new Color(1f, 1f, 1f) : Crayons[i % Crayons.Length]);
                Draw.Size(f.Bits[i], streak ? 1.5f : 0.24f, streak ? 0.07f : 0.18f);
            }
            return f;
        }

        /// <summary>It hangs on the wall behind the path and looks straight at the player.</summary>
        private FanArt MakeMagnet(FanDef def, Transform part)
        {
            var f = new FanArt { Def = def, Foot = new Vector3(def.X, _shown.Base(def.X), def.Z), Bits = new SpriteRenderer[3], Arcs = new Sheet[MagnetRings * Echoes] };
            var order = ViewMap.Order(f.Foot.z);
            f.Body = Loose(part, "Magnet", order, new Vector3(2f, 3.7f, 0.5f)); f.Body.Floor = f.Foot.y;
            var picture = StandIn.Needed(_art.magnetArc, "MagnetArc") ? _art.square : _art.magnetArc;
            for (var i = 0; i < f.Bits.Length; i++) f.Bits[i] = Draw.Sprite(part, "Shimmer", picture, _art.cutout, order + 2 + i, Color.clear);
            for (var i = 0; i < f.Arcs.Length; i++) { f.Arcs[i] = new Sheet(part, "Arc", _art, picture.texture, ViewMap.MarkerOrder, Color.clear); _meshes.Add(f.Arcs[i].Mesh); }
            return f;
        }

        /// <summary>The grate is in the photograph of the floor. Only the steam is added.</summary>
        private FanArt MakeSteam(FanDef def, Transform part)
        {
            var f = new FanArt { Def = def, Foot = new Vector3(def.X, _shown.Base(def.X), def.Z), Bits = new SpriteRenderer[SteamPuffs] }; var picture = StandIn.Needed(_art.steamPuff, "SteamPuff") ? _art.puff : _art.steamPuff;
            for (var i = 0; i < f.Bits.Length; i++) { f.Bits[i] = Draw.Sprite(part, "Steam", picture, _art.cutout, 0, Color.clear); f.Bits[i].sharedMaterial = Effects.Behind(_art.cutout); }
            return f;
        }

        /// <summary>Copies of one photographed piece of the belt, which fit each other. Their ends go under the chute and the stairs.</summary>
        private FanArt MakeConveyor(FanDef def, Transform part)
        {
            var low = _shown.Base(def.X + def.Reach * 0.5f); var f = new FanArt { Def = def, Foot = new Vector3(def.X + def.Reach * 0.5f, low, 0f), Tiles = new Prop[Mathf.CeilToInt(def.Reach / BeltTile) + 2] };
            var tile = _set.Find(_level, "BeltTile") ?? new LevelPart { name = "BeltTile", size = new Vector3(BeltTile * 0.98f, 0.02f, 6f) };
            var floor = new LevelPart { name = tile.name, order = PartOrder.Ground, model = tile.model, photo = tile.photo, size = tile.size, foot = new Vector3(tile.foot.x, low, tile.foot.z) };
            for (var i = 0; i < f.Tiles.Length; i++) { f.Tiles[i] = new Prop(part, _set, floor, ViewMap.GroundOrder + 1); f.Tiles[i].Slides(); }
            f.Foot.z = tile.model != null ? tile.foot.z : 3f;
            return f;
        }

        /// <summary>The treasure lies on its stand behind the last arena.</summary>
        private void BuildTreasure(LevelDef level)
        {
            var x = level.Arenas[level.Arenas.Length - 1].LockX;
            _stand = new Vector3(x, _shown.Base(x), 7.7f);
            var stand = _look.Find("Stand"); var lid = _look.Find("Lid");
            _shelf = stand != null ? stand.foot.y + (lid != null ? 0.35f : 1f) : _stand.y; // On a cushion, or flat on a plate under its lid.
            var part = Part("Treasure", x - 3f, x + 3f); var size = _look.treasureSize;
            _lid = lid != null ? Loose(part, "Lid", ViewMap.Order(_stand.z) + 8) : null;
            if (_lid != null) _lid.Floor = _stand.y;
            _treasure = Loose(part, _look.treasure, 0, new Vector3(size.x, size.y, 0.3f)); _treasure.Floor = _stand.y;
            _treasureShade = Shadow(part, _stand, 1f, 1f); _treasureShade.sortingOrder = ViewMap.ShadowOrder; _treasureShade.enabled = false;
            RenderTreasure(0f);
        }

        // ---- Things that move ----

        private void RenderBlock(BlockArt b, GameSim sim, float dt)
        {
            if (b.Block.Broken && !b.Broken) Break(b);
            if (b.Broken)
            {
                b.Gone += dt;
                b.Remains.Tint = new Color(1f, 1f, 1f, Mathf.Clamp01(5f - b.Gone));
                b.Remains.Visible = b.Gone < 5f;
                return;
            }
            if (b.Wobble <= 0f) return;
            b.Wobble = Mathf.MoveTowards(b.Wobble, 0f, dt * 3f);
            var squash = 1f - 0.08f * b.Wobble * Mathf.Abs(Mathf.Cos(b.Wobble * 14f));
            b.Body.Place(b.Foot, Quaternion.Euler(0f, 0f, Mathf.Sin(b.Wobble * 22f) * 6f * b.Wobble), Vector3.Scale(b.Scale, new Vector3(2f - squash, squash, 1f)));
        }

        /// <summary>
        /// The depth at which something small that floats above the floor has to be drawn. Obstacles are real things and never turn
        /// see-through. All of them are lower than a hero, but a heart could float behind one unseen, so it is drawn before it.
        /// </summary>
        public static float InSight(Terrain ground, Vector3 at, float high)
        {
            var depth = at.z;
            foreach (var b in ground.Blocks)
            {
                var d = b.Def;
                if (!b.Broken && depth > d.Z1 && at.x > d.X0 && at.x < d.X1 && ViewMap.Screen(at.y + high, at.z) < ViewMap.Screen(b.Top(at.x), d.Z1)) depth = d.Z1;
            }
            return depth;
        }

        private void Break(BlockArt b)
        {
            var d = b.Block.Def; b.Broken = true; b.Shade.enabled = false; b.Body.Visible = false;
            var inside = Inside(d.Kind);
            b.Remains = Loose(b.Body.Go.transform.parent, inside.Remains, ViewMap.RemainsOrder); b.Remains.Floor = b.Foot.y;
            b.Remains.Place(b.Foot);
            var front = new Vector3(b.Foot.x, b.Foot.y, d.Z0); var middle = front + ViewMap.Up * (b.Height * 0.5f);
            _effects.Bits(middle, inside.Bits, 18, 6.5f);
            if (inside == Milk) _effects.Splat(middle, Color.white, 12);
            foreach (var c in inside.Bits) _effects.Sparkles(middle, 2, c);
            _effects.Dust(b.Foot, 0f, 7);
        }

        private void RenderPad(PadArt p, int i, GameSim sim, float dt)
        {
            var up = sim.Stage.PadIsUp(p.Def);
            if (up && p.Rise <= 0f && dt > 0f)
            {
                _effects.Sparkles(p.Foot + ViewMap.Up * 0.6f, 12, new Color(1f, 0.9f, 0.45f));
                _effects.Dust(p.Foot, 0f, 5);
            }
            p.Rise = up ? Mathf.MoveTowards(p.Rise, 1f, dt / 0.4f) : 0f;
            p.Body.Visible = p.Shade.enabled = p.Rise > 0f;
            if (p.Rise <= 0f) return;
            p.Boing = Mathf.MoveTowards(p.Boing, 0f, dt / 0.6f);
            var t = p.Rise - 1f; var pop = 1f + 2.7f * t * t * t + 1.7f * t * t; // Shoots past its size and settles.
            var soft = p.Def.Kind == PadKind.Eraser ? 1f : 1.25f; // Jello gives more, and never quite stands still.
            var squash = 1f - 0.5f * soft * p.Boing * p.Boing * Mathf.Cos((1f - p.Boing) * 16f) + 0.03f * soft * Mathf.Sin(Time.time * 3f + i * 1.7f);
            var size = p.Def.Half / 0.75f * Mathf.Max(0.01f, pop); var wide = size * (1f + (1f - squash) * 0.25f);
            p.Body.Place(p.Foot, Quaternion.identity, new Vector3(wide, size * squash, wide));
        }

        private void RenderFan(FanArt f, GameSim sim, float dt)
        {
            f.Blow = Mathf.MoveTowards(f.Blow, sim.Stage.Blowing(f.Def) ? 1f : 0f, dt * 5f);
            f.Turn += dt * Mathf.Lerp(90f, 1300f, f.Blow); f.Wind += dt * Mathf.Lerp(2f, 7f, f.Blow);
            var shake = Quaternion.Euler(0f, 0f, Mathf.Sin(f.Wind * 9f) * 0.9f * f.Blow); var way = shake * Quaternion.Euler(0f, FanDef.Turn, 0f);
            f.Body.Place(f.Foot, shake, Vector3.one);
            f.Blades.Place(f.Foot + way * FanHub, way * Quaternion.Euler(0f, 0f, f.Turn), Vector3.one);
            // Scraps of paper and streaks shoot out of the fan and fill exactly the beam that pushes, so it is clear where not to stand.
            var streaks = ViewMap.Upright * Quaternion.Euler(0f, 0f, Mathf.Atan2(f.Def.WayZ * ViewMap.DepthOnScreen, f.Def.WayX) * Mathf.Rad2Deg);
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var r = f.Bits[i]; r.enabled = f.Blow > 0f;
                if (!r.enabled) continue;
                var along = Mathf.Repeat(i * 0.618f + f.Wind * (0.9f + 0.12f * (i % 4)) / f.Def.Reach, 1f);
                var far = along * f.Def.Reach; var side = (Mathf.Repeat(i * 0.37f + 0.08f, 1f) * 2f - 1f) * f.Def.HalfWidthAt(far);
                var x = f.Def.X + f.Def.WayX * far + f.Def.WayZ * side; var z = f.Def.Z + f.Def.WayZ * far - f.Def.WayX * side;
                // They leave the cage at its own height and sink to where the fighters are.
                var y = _shown.Base(x) + Mathf.Lerp(FanHub.y + (Mathf.Repeat(i * 0.77f, 1f) - 0.5f) * 2f, 0.35f + Mathf.Repeat(i * 0.77f, 1f) * 1.1f, along * 2f); var streak = i % 3 == 0;
                if (!streak) y += Mathf.Sin(f.Wind * 1.6f + i) * 0.18f;
                r.transform.SetPositionAndRotation(new Vector3(x, y, z), streak ? streaks : ViewMap.Upright * Quaternion.Euler(0, 0, f.Wind * 70f + i * 50f));
                r.sortingOrder = ViewMap.Order(z);
                var c = r.color; c.a = f.Blow * Mathf.Clamp01(Mathf.Min(along, 1f - along) * 6f) * (streak ? 0.7f : 1f); r.color = c;
            }
        }

        /// <summary>Thin wisps first, as a warning. Then thick clouds shoot up, as high as they lift and as wide as the grate.</summary>
        private void RenderSteam(FanArt f, GameSim sim, float dt)
        {
            var on = sim.Stage.Blowing(f.Def);
            f.Blow = Mathf.MoveTowards(f.Blow, on ? 1f : 0f, dt * (on ? 7f : 2.2f)); // It hangs in the air a little longer than it pushes.
            var warn = on ? 0f : Mathf.Clamp01(1f - sim.Stage.UntilGust(f.Def) / MagnetWarns);
            f.Wind += dt * Mathf.Lerp(0.45f, 1.5f, f.Blow); var show = Mathf.Max(f.Blow, warn * 0.45f); var high = Mathf.Lerp(1.1f, FanDef.SteamTall, f.Blow);
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var r = f.Bits[i]; r.enabled = show > 0.01f && (f.Blow > 0.05f || i % 3 == 0);
                if (!r.enabled) continue;
                var t = Mathf.Repeat(i * 0.618f + f.Wind, 1f); var side = Luck(i, 12.9f) * 2f - 1f; var deep = Luck(i, 78.2f) * 2f - 1f;
                var at = f.Foot + new Vector3(side * f.Def.Mouth * (0.55f + 0.35f * t) + Mathf.Sin(t * 7f + i) * 0.16f * t, t * high, deep * f.Def.Mouth * 0.5f);
                var big = Mathf.Lerp(0.55f, 1.9f, t) * Mathf.Lerp(0.6f, 1f, f.Blow);
                r.transform.SetPositionAndRotation(at, ViewMap.Upright * Quaternion.Euler(0f, 0f, i * 67f + t * 70f * Mathf.Sign(side)));
                Draw.Size(r, big, big); r.sortingOrder = ViewMap.Order(at.z) + 6;
                r.color = new Color(1f, 1f, 1f, show * 0.62f * Mathf.Clamp01(t * 8f) * Mathf.Clamp01((1f - t) * 2.2f));
            }
        }

        /// <summary>From 0 to 1, always the same for the same number, and with no pattern in it.</summary>
        private static float Luck(int i, float salt) => Mathf.Repeat(Mathf.Sin(i * salt + salt) * 4375.5f, 1f);

        /// <summary>The pieces run to the left as fast as the rules carry people, and begin again on the right.</summary>
        private void RenderConveyor(FanArt f, GameSim sim, float cameraX, float dt)
        {
            f.Turn = Mathf.Repeat(f.Turn + dt * sim.Tuning.BeltSpeed * f.Def.Force, BeltTile);
            for (var i = 0; i < f.Tiles.Length; i++) f.Tiles[i].Place(new Vector3(f.Def.X + (i - 0.5f) * BeltTile - f.Turn, f.Foot.y, f.Foot.z));
        }

        /// <summary>
        /// Before a gust it shimmers and trembles, faster and faster. During one, rings of polished light run over the floor: away
        /// from the magnet when it pushes and towards it when it pulls. They are exactly as wide and as long as the beam that moves people.
        /// </summary>
        private void RenderMagnet(FanArt f, GameSim sim, float dt)
        {
            var def = f.Def; var pulls = def.Force < 0f;
            f.Blow = Mathf.MoveTowards(f.Blow, sim.Stage.Blowing(def) ? 1f : 0f, dt * 6f);
            var warn = sim.Stage.Blowing(def) ? 0f : Mathf.Clamp01(1f - sim.Stage.UntilGust(def) / MagnetWarns);
            f.Turn += dt * Mathf.Lerp(14f, 52f, warn); f.Wind += dt * Mathf.Lerp(1.2f, 5f, f.Blow);
            var hum = Mathf.Max(warn * 0.8f, f.Blow); var flicker = 0.5f + 0.5f * Mathf.Sin(f.Turn);
            f.Body.Place(f.Foot + Vector3.right * (Mathf.Sin(f.Turn * 2.3f) * 0.025f * hum), Quaternion.Euler(0f, 0f, Mathf.Sin(f.Turn * 1.7f) * 1.3f * hum), Vector3.one);

            // Between the two ends of the magnet, which point down, they still stand upright.
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var r = f.Bits[i]; var t = Mathf.Repeat((i + f.Wind * (pulls ? -1.6f : 1.6f)) / f.Bits.Length, 1f); var wide = Mathf.Lerp(0.8f, 2f, t);
                r.transform.SetPositionAndRotation(f.Foot + new Vector3(0f, Mathf.Lerp(1.95f, 1.3f, t), -0.5f), ViewMap.Upright * Quaternion.Euler(0f, 0f, 180f));
                Draw.Size(r, wide, wide * 0.3f);
                r.enabled = hum > 0f; r.color = new Color(1f, 1f, 1f, Mathf.Clamp01(Mathf.Min(t, 1f - t) * 5f) * Mathf.Max(f.Blow, warn * 0.9f * flicker));
            }

            const float deep = 1.1f, tip = 0.3f; // How deep the picture of a ring is, and how far its tip is ahead of its middle.
            for (var i = 0; i < f.Arcs.Length; i++)
            {
                var echo = i % Echoes; var ring = Mathf.Repeat((i / Echoes + f.Wind * (pulls ? -1f : 1f)) / MagnetRings, 1f) * def.Reach + echo * (pulls ? 0.17f : -0.17f);
                var along = Mathf.Clamp(ring, 0f, def.Reach - tip); var near = Mathf.Clamp01(1f - along / (def.Reach * 0.55f));
                var see = Mathf.Max(f.Blow * Mathf.Clamp01(Mathf.Min(along + 0.1f, def.Reach - tip - along + 0.1f) * 2.5f), warn * 0.8f * flicker * near) * (echo == 0 ? 1f : echo == 1 ? 0.45f : 0.2f);
                f.Arcs[i].Go.SetActive(see > 0.01f);
                if (see <= 0.01f) continue;
                Vector3 On(float way, float side)
                {
                    var half = def.HalfWidthAt(Mathf.Clamp(along, 0f, def.Reach)) * side; var x = def.X + def.WayX * way + def.WayZ * -half; var z = def.Z + def.WayZ * way - def.WayX * -half;
                    // They glide down from a shelf instead of jumping.
                    var middle = def.Z + def.WayZ * along;
                    return new Vector3(x, (_terrain.Floor(x, middle - 0.3f) + _terrain.Floor(x, middle) + _terrain.Floor(x, middle + 0.3f)) / 3f + 0.03f, z);
                }
                f.Arcs[i].Place(On(along - deep * 0.52f, -1f), On(along - deep * 0.52f, 1f), On(along + deep * 0.48f, 1f), On(along + deep * 0.48f, -1f));
                f.Arcs[i].Paint(new Color(1f, 1f, 1f, see));
                var spot = new Vector3(def.X + def.WayX * along, 0f, def.Z + def.WayZ * along); spot.y = _terrain.Floor(spot.x, spot.z);
                f.Arcs[i].Order = ViewMap.OnFloor(_terrain, spot, ViewMap.MarkerOrder);
            }
        }

        /// <summary>The silver lid sits still until the boss is beaten. Then it pops off and flies up out of the picture, tumbling.</summary>
        private void RenderLid(float time)
        {
            var t = Mathf.Max(0f, time); var foot = new Vector3(_stand.x, _shelf - 0.25f, _stand.z); // Its rim is in the plate, and the treasure on the napkin above that.
            _lid.Visible = t < 1.6f;
            _lid.Place(foot + new Vector3(4.6f * t, 16f * t - 7.5f * t * t, 0.4f * t), Quaternion.Euler(0f, 0f, -230f * t), Vector3.one);
        }

        /// <summary>What was stolen waits on its stand. Once the boss is beaten it tumbles down to the heroes.</summary>
        private void RenderTreasure(float dt)
        {
            const float fall = 0.7f, bounce = 0.35f;
            var size = _look.treasureSize; var middle = size.y * 0.5f;
            var wait = _lid != null ? LidFirst : 0f; var before = _treasureFall - wait;
            if (_treasureFall > 0f) _treasureFall += dt;
            var time = _treasureFall - wait; var falls = _treasureFall > 0f && time > 0f;
            if (_lid != null) RenderLid(_treasureFall);
            _treasure.Visible = _lid == null || falls;
            var t = Mathf.Clamp01(time / fall); var hop = Mathf.Clamp01((time - fall) / bounce);
            var foot = Vector3.Lerp(new Vector3(_stand.x, _shelf, _stand.z), new Vector3(_stand.x, _stand.y, 2.2f), t);
            foot.y += 7f * t * (1f - t) + 1.2f * hop * (1f - hop);
            // It may be so long that it may only turn while it is high up, or its ends would go through its stand and the floor.
            var turn = Quaternion.Euler(0f, 0f, falls ? Mathf.SmoothStep(360f, 0f, (t - 0.3f) / 0.55f) - 6f * Mathf.Sin(hop * Mathf.PI) : Mathf.Sin(Time.time * 1.7f) * 0.8f);
            _treasure.Place(foot + Vector3.up * middle - turn * Vector3.up * middle, turn, Vector3.one);
            _treasure.Order = ViewMap.Order(foot.z) + 4;
            _treasureShade.enabled = falls;
            if (!_treasureShade.enabled) return;
            StandIn.Flat(_treasureShade, new Vector3(foot.x, _stand.y, foot.z), size.x * (0.6f + 0.4f * t), size.x * 0.4f * (0.6f + 0.4f * t));
            if (before >= fall || time < fall) return;
            _effects.Dust(foot, 0f, 6); _effects.Sparkles(foot + ViewMap.Up * 0.8f, 14, new Color(1f, 0.9f, 0.45f)); _effects.Bits(foot + ViewMap.Up, Crayons, 14, 5f);
        }
    }
}
