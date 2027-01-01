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

        private sealed class FanArt
        {
            public FanDef Def; public Prop Body, Blades; public Vector3 Foot;
            public SpriteRenderer[] Bits; public float Blow, Turn, Wind;
        }

        /// <summary>Where the blades of the fan sit when it faces the player.</summary>
        private static readonly Vector3 FanHub = new Vector3(0f, 2.98f, -0.17f);

        private ArtSet _art;
        private DioramaSet _set;
        private Effects _effects;
        private GameObject _stage;
        private Terrain _terrain, _shown;
        private bool _asBackground, _built;
        private readonly List<Chunk> _chunks = new List<Chunk>();
        private readonly List<Mesh> _meshes = new List<Mesh>();
        private readonly List<BlockArt> _blocks = new List<BlockArt>();
        private readonly List<PadArt> _pads = new List<PadArt>();
        private readonly List<FanArt> _fans = new List<FanArt>();
        private Prop _case;
        private SpriteRenderer _caseShade;
        private Vector3 _stand;
        private float _caseFall, _shelf;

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
            foreach (var f in _fans) if (Near(f.Foot.x, 10f, cameraX)) RenderFan(f, sim, dt);
            if (Near(_stand.x, 4f, cameraX)) RenderCase(dt);
        }

        private static bool Near(float x, float width, float cameraX) => Mathf.Abs(x - cameraX) < Sight + width * 0.5f;

        public void OnEvent(in SimEvent e)
        {
            if (_stage == null) return;
            switch (e.Type)
            {
                case SimEventType.BlockHit:
                    foreach (var b in _blocks) if (b.Block.Index == (int)e.Value) b.Wobble = 1f;
                    _effects.Bits(ViewMap.World(e.Pos), Crayons, 4, 3f);
                    break;
                case SimEventType.Bounced:
                    foreach (var p in _pads) if (Mathf.Abs(p.Def.X - e.Pos.X) < p.Def.Half + 0.6f && Mathf.Abs(p.Def.Z - e.Pos.Z) < p.Def.Half + 0.6f) p.Boing = 1f;
                    break;
                case SimEventType.StageCleared:
                    if (_caseFall > 0f) break;
                    _caseFall = 0.0001f;
                    _effects.Sparkles(_stand + ViewMap.Up * 1.8f, 10, new Color(1f, 0.9f, 0.45f));
                    break;
            }
        }

        // ---- Building ----

        private void Build(GameSim sim)
        {
            foreach (var m in _meshes) Destroy(m);
            if (_stage != null) Destroy(_stage);
            _meshes.Clear(); _chunks.Clear(); _blocks.Clear(); _pads.Clear(); _fans.Clear();
            _caseFall = 0f; _built = true; _asBackground = false;
            _terrain = sim.Stage.Terrain;
            // The training room has a flat floor and no level of its own, so it borrows the look of the real one.
            _shown = _terrain.Flat ? new Terrain(sim.Content.Stage, sim.Tuning.Depth) : _terrain;
            _stage = new GameObject("Stage");
            _stage.transform.SetParent(transform, false);
            BuildWalls(sim.Content.Stage);
            foreach (var p in _set.level)
                if (p.order == PartOrder.Ground || p.order == PartOrder.Set)
                    new Prop(Part(p.name, p.x0, p.x1), _set, p, p.order == PartOrder.Ground ? ViewMap.GroundOrder : ViewMap.Order(p.z)).Place(p.foot);
            foreach (var b in _shown.Blocks) _blocks.Add(MakeBlock(b));
            foreach (var p in sim.Stage.Pads)
            {
                var foot = new Vector3(p.X, _shown.Base(p.X), p.Z); var part = Part("Spring", p.X - 1f, p.X + 1f);
                var body = Loose(part, "Spring", ViewMap.BlockOrder(p.Z + p.Half)); body.Floor = foot.y;
                _pads.Add(new PadArt { Def = p, Body = body, Shade = Shadow(part, foot, 1.7f, 1.2f), Foot = foot, Rise = sim.Stage.PadIsUp(p) ? 1f : 0f });
            }
            foreach (var f in sim.Stage.Fans) _fans.Add(MakeFan(f, Part("Fan", f.X - f.Reach, f.X + 1.5f)));
            BuildCase(sim.Content);
        }

        /// <summary>A new piece of the stage that covers this stretch.</summary>
        private Transform Part(string label, float from, float to)
        {
            var go = new GameObject(label);
            go.transform.SetParent(_stage.transform, false);
            _chunks.Add(new Chunk { Go = go, From = from, To = to });
            return go.transform;
        }

        private Prop Loose(Transform part, string name, int order) => new Prop(part, _set, _set.Find(name) ?? new LevelPart { name = name, order = PartOrder.Loose }, order);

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
            for (var i = 0; i < zones.Length; i++)
            {
                var from = zones[i].FromX; var to = i + 1 < zones.Length ? zones[i + 1].FromX : last;
                // Far things slide past more slowly, so they are in sight a little longer.
                if (to > from) Wall(Part("Wall " + zones[i].Name, from - 4f, to + 4f), i, from, to, to - from, _shown.Base(from));
            }
        }

        /// <summary>
        /// How far each wall really is behind the path, one per zone. The lens does the rest: what is close stays sharp, and what is
        /// far away is soft and slides past more slowly. In the first zone that is the room behind the desk, in the others a
        /// shelf or a wall right behind the path.
        /// </summary>
        private static readonly float[] WallAway = { 8f, 0f, 0f, 0f, 0f };
        private static Vector3 Away(Vector3 foot, int zone) => foot + ViewMap.Upright * Vector3.forward * (zone < WallAway.Length ? WallAway[zone] : 0f);

        /// <summary>A picture standing far behind the floor and facing the lens. Wide is how much of the world the whole picture covers.</summary>
        private void Wall(Transform parent, int zone, float from, float to, float wide, float floor)
        {
            var picture = ArtSet.Pick(_set.backdrops, zone);
            Vector3 low = Away(new Vector3(0f, floor, TableEnd), zone) - ViewMap.Up * WallFoot, high = low + ViewMap.Up * WallHigh; Vector3 a = Vector3.right * from, b = Vector3.right * to;
            var go = new GameObject("Wall");
            go.transform.SetParent(parent, false);
            // Where the path climbs, the lens looks over the top of the picture. There it goes on as its own mirror image.
            var more = high + ViewMap.Up * WallHigh * 0.4f; var u = (to - from) / wide;
            var mesh = new Mesh { name = "Wall", vertices = new[] { a + low, b + low, b + high, a + high, b + more, a + more }, triangles = new[] { 0, 3, 1, 1, 3, 2, 3, 5, 2, 2, 5, 4 } };
            mesh.uv = new[] { Vector2.zero, new Vector2(u, 0f), new Vector2(u, 1f), Vector2.up, new Vector2(u, 0.6f), new Vector2(0f, 0.6f) };
            mesh.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = _set.backdrop; r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; r.receiveShadows = false;
            var block = new MaterialPropertyBlock();
            if (StandIn.Needed(picture, "wall " + (zone + 1))) block.SetColor("_Color", Color.HSVToRGB(0.08f + zone * 0.13f, 0.2f, 0.85f)); else block.SetTexture("_MainTex", picture);
            r.SetPropertyBlock(block);
            _meshes.Add(mesh);
        }

        private BlockArt MakeBlock(Block block)
        {
            var d = block.Def; var middle = (d.X0 + d.X1) * 0.5f; var deep = d.Z1 - d.Z0; var tall = Mathf.Max(d.Top0, d.Top1);
            var b = new BlockArt { Block = block, Foot = new Vector3(middle, _shown.Base(middle), (d.Z0 + d.Z1) * 0.5f), Width = d.X1 - d.X0, Scale = Vector3.one };
            LevelPart art = null;
            foreach (var p in _set.level) if (p.block == block.Index) art = p;
            var part = Part(d.Kind.ToString(), d.X0 - 1f, d.X1 + 1f);
            if (art != null && art.size.x > 0f && art.size.y > 0f && art.size.z > 0f) b.Scale = new Vector3(b.Width / art.size.x, (tall - b.Foot.y) / art.size.y, deep / art.size.z);
            b.Height = ViewMap.Screen(tall - b.Foot.y, deep);
            b.Body = new Prop(part, _set, art ?? new LevelPart { name = d.Kind + " " + block.Index, order = PartOrder.Block, foot = b.Foot }, ViewMap.BlockOrder(d.Z1));
            b.Body.Place(b.Foot, Quaternion.identity, b.Scale);
            // What stands still has its shadow in the photograph of the floor.
            b.Shade = Shadow(part, b.Foot, b.Width + 0.7f, deep + 0.7f);
            b.Shade.gameObject.SetActive(d.Hits > 0);
            return b;
        }

        private FanArt MakeFan(FanDef def, Transform part)
        {
            // The fan is a real one and much bigger than the rules think. Its picture stands one unit back along the wind, or its foot would reach into the path.
            var x = def.X - FanDef.WayX; var z = def.Z - FanDef.WayZ;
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

        /// <summary>The treasure lies on its books behind the last arena.</summary>
        private void BuildCase(GameContent content)
        {
            var x = content.Arenas[content.Arenas.Length - 1].LockX;
            _stand = new Vector3(x, _shown.Base(x), 7.7f);
            var books = _set.Find("Stand"); _shelf = books != null ? books.foot.y + 1f : _stand.y;
            var part = Part("Pencil Case", x - 3f, x + 3f);
            _case = Loose(part, "PencilCase", 0); _case.Floor = _stand.y;
            _caseShade = Shadow(part, _stand, 1f, 1f); _caseShade.sortingOrder = ViewMap.ShadowOrder; _caseShade.enabled = false;
            RenderCase(0f);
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
            b.Remains = Loose(b.Body.Go.transform.parent, "Broken", ViewMap.RemainsOrder); b.Remains.Floor = b.Foot.y;
            b.Remains.Place(b.Foot);
            var front = new Vector3(b.Foot.x, b.Foot.y, d.Z0); var middle = front + ViewMap.Up * (b.Height * 0.5f);
            _effects.Bits(middle, Crayons, 18, 6.5f);
            foreach (var c in Crayons) _effects.Sparkles(middle, 2, c);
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
            var squash = 1f - 0.5f * p.Boing * p.Boing * Mathf.Cos((1f - p.Boing) * 16f) + 0.03f * Mathf.Sin(Time.time * 3f + i * 1.7f);
            var size = p.Def.Half / 0.75f * Mathf.Max(0.01f, pop); var wide = size * (1f + (1f - squash) * 0.25f);
            p.Body.Place(p.Foot, Quaternion.identity, new Vector3(wide, size * squash, wide));
        }

        private void RenderFan(FanArt f, GameSim sim, float dt)
        {
            f.Blow = Mathf.MoveTowards(f.Blow, sim.Stage.FanBlowing ? 1f : 0f, dt * 5f);
            f.Turn += dt * Mathf.Lerp(90f, 1300f, f.Blow); f.Wind += dt * Mathf.Lerp(2f, 7f, f.Blow);
            var shake = Quaternion.Euler(0f, 0f, Mathf.Sin(f.Wind * 9f) * 0.9f * f.Blow); var way = shake * Quaternion.Euler(0f, FanDef.Turn, 0f);
            f.Body.Place(f.Foot, shake, Vector3.one);
            f.Blades.Place(f.Foot + way * FanHub, way * Quaternion.Euler(0f, 0f, f.Turn), Vector3.one);
            // Scraps of paper and streaks shoot out of the fan and fill exactly the beam that pushes, so it is clear where not to stand.
            var streaks = ViewMap.Upright * Quaternion.Euler(0f, 0f, Mathf.Atan2(FanDef.WayZ * ViewMap.DepthOnScreen, FanDef.WayX) * Mathf.Rad2Deg);
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var r = f.Bits[i]; r.enabled = f.Blow > 0f;
                if (!r.enabled) continue;
                var along = Mathf.Repeat(i * 0.618f + f.Wind * (0.9f + 0.12f * (i % 4)) / f.Def.Reach, 1f);
                var far = along * f.Def.Reach; var side = (Mathf.Repeat(i * 0.37f + 0.08f, 1f) * 2f - 1f) * f.Def.HalfWidthAt(far);
                var x = f.Def.X + FanDef.WayX * far + FanDef.WayZ * side; var z = f.Def.Z + FanDef.WayZ * far - FanDef.WayX * side;
                // They leave the cage at its own height and sink to where the fighters are.
                var y = _shown.Base(x) + Mathf.Lerp(FanHub.y + (Mathf.Repeat(i * 0.77f, 1f) - 0.5f) * 2f, 0.35f + Mathf.Repeat(i * 0.77f, 1f) * 1.1f, along * 2f); var streak = i % 3 == 0;
                if (!streak) y += Mathf.Sin(f.Wind * 1.6f + i) * 0.18f;
                r.transform.SetPositionAndRotation(new Vector3(x, y, z), streak ? streaks : ViewMap.Upright * Quaternion.Euler(0, 0, f.Wind * 70f + i * 50f));
                r.sortingOrder = ViewMap.Order(z);
                var c = r.color; c.a = f.Blow * Mathf.Clamp01(Mathf.Min(along, 1f - along) * 6f) * (streak ? 0.7f : 1f); r.color = c;
            }
        }

        /// <summary>The stolen pencil case waits on its pile of books. Once the boss is beaten it tumbles down to the heroes.</summary>
        private void RenderCase(float dt)
        {
            const float fall = 0.7f, bounce = 0.35f, middle = 0.62f; // Half as high as it is.
            var before = _caseFall;
            if (_caseFall > 0f) _caseFall += dt;
            var t = Mathf.Clamp01(_caseFall / fall); var hop = Mathf.Clamp01((_caseFall - fall) / bounce);
            var foot = Vector3.Lerp(new Vector3(_stand.x, _shelf, _stand.z), new Vector3(_stand.x, _stand.y, 2.2f), t);
            foot.y += 7f * t * (1f - t) + 1.2f * hop * (1f - hop);
            // It is so long that it may only turn while it is high up, or its ends would go through the books and the page.
            var turn = Quaternion.Euler(0f, 0f, _caseFall > 0f ? Mathf.SmoothStep(360f, 0f, (t - 0.3f) / 0.55f) - 6f * Mathf.Sin(hop * Mathf.PI) : Mathf.Sin(Time.time * 1.7f) * 0.8f);
            _case.Place(foot + Vector3.up * middle - turn * Vector3.up * middle, turn, Vector3.one);
            _case.Order = ViewMap.Order(foot.z) + 4;
            _caseShade.enabled = _caseFall > 0f;
            if (!_caseShade.enabled) return;
            StandIn.Flat(_caseShade, new Vector3(foot.x, _stand.y, foot.z), 4.3f * (0.6f + 0.4f * t), 1.7f * (0.6f + 0.4f * t));
            if (before >= fall || _caseFall < fall) return;
            _effects.Dust(foot, 0f, 6); _effects.Sparkles(foot + ViewMap.Up * 0.8f, 14, new Color(1f, 0.9f, 0.45f)); _effects.Bits(foot + ViewMap.Up, Crayons, 14, 5f);
        }
    }
}
