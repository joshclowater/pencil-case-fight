using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Draws the place itself: walls, floors, steps, blocks, puddles, springs, the fan and the scenery. It is built from the
    /// same numbers the rules use, so what looks solid is solid. The title and the training room get a plain desk instead.
    /// </summary>
    public sealed class StageView : MonoBehaviour
    {
        /// <summary>The floor is drawn a little deeper than anyone can walk.</summary>
        public const float FrontEdge = -0.6f, BackWall = 6.8f;
        /// <summary>The camera looks at a spot this far above the floor.</summary>
        public const float FocusHeight = 2.2f;
        private const float FloorTile = 6f, FrontHigh = 3f, WallWide = 18f, WallHigh = 9f, Sight = 14f, SeeThrough = 0.45f;

        private static readonly Color Ink = new Color(0.23f, 0.18f, 0.16f), Shade = new Color(0.25f, 0.16f, 0.1f, 0.35f);
        public static readonly Color[] Crayons =
        {
            new Color(0.91f, 0.34f, 0.32f), new Color(0.96f, 0.62f, 0.25f), new Color(0.98f, 0.82f, 0.32f),
            new Color(0.45f, 0.75f, 0.42f), new Color(0.36f, 0.62f, 0.90f), new Color(0.64f, 0.44f, 0.84f)
        };

        /// <summary>A piece of the stage that is switched off while it is far away.</summary>
        private struct Chunk { public GameObject Go; public float From, To; }

        private sealed class BlockArt
        {
            public Block Block; public SpriteRenderer Body, Shade;
            public Vector3 Foot; public float Width, Height, Wobble, Gone; public bool Broken;
        }

        private sealed class PadArt { public PadDef Def; public SpriteRenderer Body; public Vector3 Foot; public float Rise, Boing; }

        private sealed class FanArt
        {
            public SurfaceDef Def; public SpriteRenderer Body; public Transform Blades; public Vector3 Foot;
            public SpriteRenderer[] Bits; public float Blow, Turn, Wind;
        }

        private ArtSet _art;
        private Effects _effects;
        private GameObject _flat, _stage;
        private Terrain _terrain;
        private Tuning _tuning;
        private GroundPoint[] _ground;
        private float _cameraEnd, _screen;
        private readonly List<Chunk> _chunks = new List<Chunk>();
        private readonly List<Sheet> _sheets = new List<Sheet>();
        private readonly List<BlockArt> _blocks = new List<BlockArt>();
        private readonly List<PadArt> _pads = new List<PadArt>();
        private readonly List<FanArt> _fans = new List<FanArt>();
        private SpriteRenderer _case, _caseShade;
        private Vector3 _stand;
        private float _caseFall;

        public void Init(GameConfig config, Effects effects)
        {
            _art = config.art; _effects = effects;
            BuildDesk(config.content.Tuning.Depth + 0.6f);
        }

        /// <summary>How high the camera should ride here. The title scene is acted out at 0.</summary>
        public static float CameraHeight(GameSim sim, float cameraX) => sim.Phase == GamePhase.Title ? 0f : sim.Stage.Terrain.CameraHeight(cameraX);

        /// <summary>DeltaTime is 0 while the game is paused.</summary>
        public void Render(GameSim sim, float cameraX, float dt)
        {
            if (_terrain != sim.Stage.Terrain) Build(sim); // Every run gets a fresh one, with all its boxes whole again.
            var flat = _stage == null || sim.Phase == GamePhase.Title;
            if (_flat.activeSelf != flat) _flat.SetActive(flat);
            if (_stage != null && _stage.activeSelf == flat) _stage.SetActive(!flat);
            if (flat) return;

            foreach (var c in _chunks)
            {
                var near = c.To > cameraX - Sight && c.From < cameraX + Sight;
                if (c.Go.activeSelf != near) c.Go.SetActive(near);
            }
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

        /// <summary>A notebook page behind a desk, flat and endless.</summary>
        private void BuildDesk(float back)
        {
            _flat = new GameObject("Desk");
            _flat.transform.SetParent(transform, false);
            const float from = -18f, to = 84f, plank = 6f, front = -8f;
            var pageSize = new Vector2(18f, 18f * 1.08f * (_art.page != null ? _art.page.bounds.size.y / _art.page.bounds.size.x : 0.34f));
            for (var x = from + pageSize.x * 0.5f; x < to; x += pageSize.x)
                StandIn.Up(StandIn.Sprite(_flat.transform, "Page", _art.page, _art, ViewMap.GroundOrder, new Color(0.99f, 0.97f, 0.90f)), new Vector3(x, 0, back), pageSize.x + 0.02f, pageSize.y);
            for (var x = from + plank * 0.5f; x < to; x += plank)
                StandIn.Flat(StandIn.Sprite(_flat.transform, "Floor", _art.floor, _art, ViewMap.FloorOrder, new Color(0.88f, 0.70f, 0.47f)), new Vector3(x, 0, (back + front) * 0.5f), plank + 0.02f, back - front);
            StandIn.Flat(Draw.Sprite(_flat.transform, "Edge", _art.square, _art.cutout, ViewMap.LineOrder, Ink), new Vector3((from + to) * 0.5f, 0f, back), to - from, 0.09f);
        }

        private void Build(GameSim sim)
        {
            foreach (var s in _sheets) s.Destroy();
            if (_stage != null) Destroy(_stage);
            _sheets.Clear(); _chunks.Clear(); _blocks.Clear(); _pads.Clear(); _fans.Clear();
            _stage = null; _case = null; _caseFall = 0f;
            _terrain = sim.Stage.Terrain;
            if (_terrain.Flat) return;

            _stage = new GameObject("Stage");
            _stage.transform.SetParent(transform, false);
            var def = sim.Content.Stage; var arenas = sim.Content.Arenas;
            _tuning = sim.Tuning; _ground = def.Ground; _cameraEnd = arenas[arenas.Length - 1].LockX;
            _screen = _tuning.HalfWidth * 0.75f + 0.5f; // Half the height of the squarest screen, and some room for shaking.
            BuildWalls(def.Zones);
            for (var i = 0; i + 1 < _ground.Length; i++)
            {
                if (_ground[i + 1].X - _ground[i].X > 0.001f) BuildGround(i);
                else if (Mathf.Abs(_ground[i + 1].Y - _ground[i].Y) > 0.001f) BuildStep(_ground[i].X, _ground[i].Y, _ground[i + 1].Y);
            }
            foreach (var b in _terrain.Blocks) _blocks.Add(MakeBlock(b));
            BuildSurfaces(sim.Stage.Surfaces);
            foreach (var p in sim.Stage.Pads)
            {
                var foot = new Vector3(p.X, _terrain.Base(p.X), p.Z - p.Half);
                var body = StandIn.Sprite(Part("Spring", p.X - 1f, p.X + 1f), "SpringPad", _art.springPad, _art, ViewMap.BlockOrder(p.Z + p.Half), Crayons[0]);
                _pads.Add(new PadArt { Def = p, Body = body, Foot = foot, Rise = sim.Stage.PadIsUp(p) ? 1f : 0f });
            }
            BuildScenery();
        }

        /// <summary>A new piece of the stage that covers this stretch.</summary>
        private Transform Part(string label, float from, float to)
        {
            var go = new GameObject(label);
            go.transform.SetParent(_stage.transform, false);
            _chunks.Add(new Chunk { Go = go, From = from, To = to });
            return go.transform;
        }

        private Sheet Make(Transform parent, string label, Texture picture, int order, Color color)
        {
            var s = new Sheet(parent, label, _art, picture, order, color);
            _sheets.Add(s);
            return s;
        }

        /// <summary>A straight crayon line up the screen, from below the foot to above it.</summary>
        private void Line(Transform parent, Vector3 foot, float below, float above, float width, int order, Color color)
        {
            var side = new Vector3(width * 0.5f, 0, 0); Vector3 low = foot - ViewMap.Up * below, high = foot + ViewMap.Up * above;
            Make(parent, "Line", null, order, color).Place(low - side, low + side, high + side, high - side);
        }

        private static readonly ZoneDef[] OneZone = { new ZoneDef() };

        private void BuildWalls(ZoneDef[] zones)
        {
            if (zones == null || zones.Length == 0) zones = OneZone;
            float first = _ground[0].X, last = _ground[_ground.Length - 1].X, lowBefore = 0f, highBefore = 0f;
            for (var i = 0; i < zones.Length; i++)
            {
                var from = i == 0 ? first : zones[i].FromX; var to = i + 1 < zones.Length ? zones[i + 1].FromX : last;
                if (to <= from) continue;
                // It starts at the lowest floor and ends above the highest view, so nothing ever shows past it.
                var low = Mathf.Min(_terrain.Base(from), _terrain.Base(to - 0.001f));
                foreach (var g in _ground) if (g.X >= from && g.X <= to) low = Mathf.Min(low, g.Y);
                low -= 0.2f;
                CameraRange(from, to, out _, out var highest);
                var high = Mathf.Max(WallHigh, ViewMap.Screen(FocusHeight + highest, _tuning.Depth * 0.5f) + _screen - ViewMap.Screen(low, BackWall));
                var part = Part("Wall " + zones[i].Name, from, to);
                var picture = ArtSet.Pick(_art.backs, i);
                var wall = Make(part, "Wall", picture, ViewMap.GroundOrder, StandIn.Needed(picture, "wall " + (i + 1)) ? Color.HSVToRGB(0.08f + i * 0.13f, 0.12f, 0.93f) : Color.white);
                Vector3 a = new Vector3(from, low, BackWall), b = new Vector3(to, low, BackWall);
                wall.Place(a, b, b + ViewMap.Up * high, a + ViewMap.Up * high).Cut(0f, 0f, (to - from) / (WallWide * high / WallHigh), 1f);
                if (i > 0)
                {
                    // A wooden post, so one room does not simply stop where the next begins.
                    var post = Part("Post", from - 0.2f, from + 0.2f); var foot = new Vector3(from, Mathf.Min(low, lowBefore), BackWall); var tall = Mathf.Max(high, highBefore) + 1f;
                    Line(post, foot, 0f, tall, 0.36f, ViewMap.PostOrder, Ink);
                    Line(post, foot, 0f, tall, 0.24f, ViewMap.PostOrder + 1, new Color(0.47f, 0.32f, 0.22f));
                    Line(post, foot - Vector3.right * 0.06f, 0f, tall, 0.05f, ViewMap.PostOrder + 2, new Color(0.62f, 0.45f, 0.31f));
                }
                lowBefore = low; highBefore = high;
            }
        }

        /// <summary>How low and high the camera gets while any of this stretch is on screen.</summary>
        private void CameraRange(float from, float to, out float lowest, out float highest)
        {
            lowest = float.MaxValue; highest = float.MinValue;
            float start = Mathf.Clamp(from - _tuning.HalfWidth, 0f, _cameraEnd), end = Mathf.Clamp(to + _tuning.HalfWidth, 0f, _cameraEnd);
            for (var x = start; ; x += 1f)
            {
                var h = _terrain.CameraHeight(Mathf.Min(x, end));
                lowest = Mathf.Min(lowest, h); highest = Mathf.Max(highest, h);
                if (x >= end) return;
            }
        }

        /// <summary>How far a front face has to hang down from here to pass the bottom of the screen.</summary>
        private float Hang(float from, float to, float y)
        {
            CameraRange(from, to, out var lowest, out _);
            return Mathf.Max(1f, ViewMap.Screen(y, FrontEdge) - ViewMap.Screen(FocusHeight + lowest, _tuning.Depth * 0.5f) + _screen);
        }

        private void BuildGround(int i)
        {
            GroundPoint a = _ground[i], b = _ground[i + 1];
            var part = Part("Ground " + a.Kind, a.X, b.X); var kind = (int)a.Kind;
            Texture2D floor = ArtSet.Pick(_art.floors, kind), front = ArtSet.Pick(_art.fronts, kind);
            var plain = Color.HSVToRGB(kind * 0.17f % 1f, 0.3f, 0.86f);
            var tone = StandIn.Needed(floor, "floor " + a.Kind) ? plain : Color.white;
            if (Mathf.Abs(a.Y - b.Y) > 0.01f) tone *= new Color(0.94f, 0.93f, 0.92f, 1f); // Tilted away from the light.

            Vector3 left = new Vector3(a.X, a.Y, FrontEdge), right = new Vector3(b.X, b.Y, FrontEdge), deep = new Vector3(0, 0, BackWall - FrontEdge);
            float u0 = a.X / FloorTile, u1 = b.X / FloorTile;
            Make(part, "Floor", floor, ViewMap.FloorOrder, tone).Place(left, right, right + deep, left + deep).Cut(u0, 0f, u1, deep.z / FloorTile);

            tone = StandIn.Needed(front, "front " + a.Kind) ? plain * new Color(0.75f, 0.73f, 0.72f, 1f) : Color.white;
            var hang = Hang(a.X, b.X, Mathf.Max(a.Y, b.Y)); var first = Mathf.Min(hang, FrontHigh); var down = ViewMap.Up * first;
            Make(part, "Front", front, ViewMap.FrontOrder, tone).Place(left - down, right - down, right, left).Cut(u0, 1f - first / FrontHigh, u1, 1f);
            if (hang > FrontHigh)
            {
                // Further down the picture is mirrored, because its top has a dark edge that may only be there once. Only a pile of
                // books simply goes on: that looks right, and upside down titles would not.
                var bottom = ViewMap.Up * hang; var more = Mathf.Min(0.9f, hang / FrontHigh - 1f); var pile = a.Kind == GroundKind.Textbook;
                Make(part, "Front Below", front, ViewMap.FrontOrder, tone).Place(left - bottom, right - bottom, right - down, left - down).Cut(u0, pile ? 1f - more : more, u1, pile ? 1f : 0f);
            }

            var thin = new Vector3(0, 0, 0.07f);
            Make(part, "Edge", null, ViewMap.LineOrder, Ink).Place(left + deep - thin, right + deep - thin, right + deep + thin, left + deep + thin);
            // A thin seam where one material carries on into another.
            if (i + 2 < _ground.Length && _ground[i + 2].X > b.X + 0.001f && b.Kind != a.Kind)
                Line(part, right, hang, deep.z * ViewMap.DepthOnScreen, 0.05f, ViewMap.LineOrder, new Color(Ink.r, Ink.g, Ink.b, 0.55f));
        }

        /// <summary>
        /// Looking straight at the stage, the side of a step cannot be seen. A dark line down its whole edge and a shadow on
        /// the lower floor show that one side is higher.
        /// </summary>
        private void BuildStep(float x, float before, float after)
        {
            float high = Mathf.Max(before, after), low = Mathf.Min(before, after);
            var part = Part("Step", x - 1.2f, x + 1.2f);
            Line(part, new Vector3(x, high, FrontEdge), Hang(x, x, high), (BackWall - FrontEdge) * ViewMap.DepthOnScreen, 0.1f, ViewMap.LineOrder + 2, Ink);
            var side = after > before ? -1f : 1f;
            for (var k = 1; k <= 3; k++)
            {
                var far = x + side * (0.1f + 0.27f * k);
                Make(part, "Shade", null, ViewMap.LineOrder + 1, new Color(Shade.r, Shade.g, Shade.b, 0.13f))
                    .Place(new Vector3(x, low, FrontEdge), new Vector3(far, low, FrontEdge), new Vector3(far, low, BackWall), new Vector3(x, low, BackWall));
            }
        }

        private BlockArt MakeBlock(Block block)
        {
            var d = block.Def; var x = (d.X0 + d.X1) * 0.5f; var deep = d.Z1 - d.Z0;
            var b = new BlockArt { Block = block, Foot = new Vector3(x, _terrain.Base(x), d.Z0) };
            var picture = d.Kind == BlockKind.Paperclip && deep > 2.5f ? _art.paperclipLong : ArtSet.Pick(_art.blocks, (int)d.Kind);
            // These two are thinner in the rules than they can be drawn.
            b.Width = d.Kind == BlockKind.Pencil ? 0.5f : d.Kind == BlockKind.Paperclip ? 0.6f : d.X1 - d.X0;
            var part = Part(d.Kind.ToString(), d.X0 - 1f, d.X1 + 1f);
            b.Body = StandIn.Sprite(part, d.Kind.ToString(), picture, _art, ViewMap.BlockOrder(d.Z1), Color.HSVToRGB((int)d.Kind * 0.19f % 1f, 0.4f, 0.8f));
            b.Height = picture != null ? b.Width * picture.bounds.size.y / picture.bounds.size.x : ViewMap.Screen(Mathf.Max(d.Top0, d.Top1) - b.Foot.y, deep);
            b.Body.flipX = d.Top0 > d.Top1; // Drawn rising to the right.
            b.Shade = Draw.Sprite(part, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder - 10, Shade);
            StandIn.Flat(b.Shade, new Vector3(x, b.Foot.y, d.Z0 + deep * 0.45f), b.Width + 0.8f, deep + 0.9f);
            StandIn.Up(b.Body, b.Foot, b.Width, b.Height);
            return b;
        }

        private void BuildSurfaces(SurfaceDef[] surfaces)
        {
            var paints = 0;
            foreach (var s in surfaces)
            {
                var part = Part(s.Kind.ToString(), s.X - s.HalfX - 1f, s.X + s.HalfX + 1f);
                if (s.Kind == SurfaceKind.Fan) { _fans.Add(MakeFan(s, part)); continue; }
                var glue = s.Kind == SurfaceKind.Glue; var blue = !glue && paints++ % 2 == 0;
                var r = StandIn.Sprite(part, glue ? "GluePuddle" : blue ? "PaintBlue" : "PaintPink", glue ? _art.gluePuddle : blue ? _art.paintBlue : _art.paintPink, _art,
                    ViewMap.PuddleOrder, glue ? new Color(0.95f, 0.95f, 0.92f) : blue ? Crayons[4] : Crayons[0]);
                StandIn.Flat(r, new Vector3(s.X, _terrain.Base(s.X), s.Z), s.HalfX * 2f, s.HalfZ * 2f);
            }
        }

        private FanArt MakeFan(SurfaceDef s, Transform part)
        {
            var x = s.X + s.HalfX - 1f; // At the right end, behind the belt so nobody walks through it.
            var f = new FanArt { Def = s, Foot = new Vector3(x, _terrain.Base(x), _terrain.ZMax(x) + 0.35f), Bits = new SpriteRenderer[18] };
            var order = ViewMap.Order(f.Foot.z);
            f.Body = StandIn.Sprite(part, "DeskFan", _art.deskFan, _art, order, Crayons[4]);
            if (_art.deskFanBlades != null)
            {
                // Seen a little from the side, so the whirl turns inside a squeezed parent.
                f.Blades = new GameObject("Blades").transform;
                f.Blades.SetParent(part, false);
                f.Blades.localScale = new Vector3(0.786f, 1f, 1f);
                Draw.Size(Draw.Sprite(f.Blades, "Whirl", _art.deskFanBlades, _art.cutout, order + 1, Color.white), 1.6f, 1.6f);
            }
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var streak = i % 3 == 0;
                f.Bits[i] = Draw.Sprite(part, "Paper Bit", _art.square, _art.cutout, 0, streak ? new Color(0.52f, 0.66f, 0.82f) : Crayons[i % Crayons.Length]);
                Draw.Size(f.Bits[i], streak ? 1.5f : 0.24f, streak ? 0.05f : 0.18f);
            }
            return f;
        }

        private void BuildScenery()
        {
            Scenery("BinsBack", _art.binsBack, 69.5f, 5.3f, 12f, 3.2f);
            Scenery("BinsFront", _art.binsFront, 69.5f, -0.55f, 12f, 0.8f);
            // Out on the table just before the steps. Further back, its big letters would be behind the player cards.
            Scenery("BossArch", _art.bossArch, 146.7f, 4.4f, 3.9f, 4.25f);
            _stand = Scenery("BookStand", _art.bookStand, 162f, 6.4f, 3f, 1.4f);
            var part = Part("Pencil Case", _stand.x - 3f, _stand.x + 3f);
            _case = StandIn.Sprite(part, "Pencil Case", _art.pencilCase, _art, 0, Crayons[3]);
            _caseShade = Draw.Sprite(part, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, Shade);
        }

        private Vector3 Scenery(string label, Sprite picture, float x, float z, float width, float height)
        {
            var foot = new Vector3(x, _terrain.Base(x), z);
            var r = StandIn.Sprite(Part(label, x - width * 0.5f, x + width * 0.5f), label, picture, _art, ViewMap.Order(z), new Color(0.72f, 0.58f, 0.44f));
            StandIn.Up(r, foot, width, height);
            return foot;
        }

        // ---- Things that move ----

        private void RenderBlock(BlockArt b, GameSim sim, float dt)
        {
            if (b.Block.Broken && !b.Broken) Break(b); // May change its colour.
            var c = b.Body.color;
            if (b.Broken)
            {
                b.Gone += dt;
                c.a = Mathf.Clamp01(5f - b.Gone); b.Body.color = c;
                return;
            }
            // See-through while somebody stands behind it.
            c.a = Mathf.MoveTowards(c.a, Hides(b, sim) ? SeeThrough : 1f, dt * (1f - SeeThrough) / 0.15f);
            b.Body.color = c;
            if (b.Wobble <= 0f) return;
            b.Wobble = Mathf.MoveTowards(b.Wobble, 0f, dt * 3f);
            var squash = 1f - 0.08f * b.Wobble * Mathf.Abs(Mathf.Cos(b.Wobble * 14f));
            StandIn.Up(b.Body, b.Foot, b.Width * (2f - squash), b.Height * squash, Mathf.Sin(b.Wobble * 22f) * 6f * b.Wobble);
        }

        private bool Hides(BlockArt b, GameSim sim)
        {
            var low = ViewMap.Screen(b.Foot.y, b.Foot.z);
            // Heroes who are down count too: their friends have to find them.
            foreach (var f in sim.Fighters)
                if (f.State != FighterState.Dead && f.Pos.Z > b.Block.Def.Z1 && Covered(b, low, f.Pos, f.BodyHalf.X, f.BodyHalf.Y * 2.1f)) return true;
            foreach (var p in sim.Stage.Pickups)
                if (p.Pos.Z > b.Block.Def.Z1 && Covered(b, low, p.Pos, 0.45f, 1.3f)) return true;
            return false;
        }

        /// <summary>Whether more than just the feet are out of sight. Otherwise every low thing would flicker as people walk by behind it.</summary>
        private static bool Covered(BlockArt b, float low, Vec3 at, float half, float tall)
        {
            var feet = ViewMap.Screen(at.Y, at.Z);
            return Mathf.Abs(at.X - b.Foot.x) < b.Width * 0.5f + half - 0.1f && feet < low + b.Height - 0.4f && feet + tall > low;
        }

        private void Break(BlockArt b)
        {
            var d = b.Block.Def; b.Broken = true; b.Shade.enabled = false;
            var picture = _art.crayonBoxBroken;
            if (!StandIn.Needed(picture, "CrayonBoxBroken")) { b.Body.sprite = picture; b.Body.color = Color.white; }
            b.Body.flipX = false; b.Body.sortingOrder = ViewMap.RemainsOrder;
            StandIn.Up(b.Body, b.Foot + new Vector3(0, 0, 0.15f), b.Width, picture != null ? b.Width * picture.bounds.size.y / picture.bounds.size.x : 0.4f);
            var middle = b.Foot + ViewMap.Up * (b.Height * 0.5f);
            _effects.Bits(middle, Crayons, 18, 6.5f);
            foreach (var c in Crayons) _effects.Sparkles(middle, 2, c);
            _effects.Dust(b.Foot + new Vector3(0, 0, (d.Z1 - d.Z0) * 0.5f), 0f, 7);
        }

        private void RenderPad(PadArt p, int i, GameSim sim, float dt)
        {
            var up = sim.Stage.PadIsUp(p.Def);
            if (up && p.Rise <= 0f && dt > 0f)
            {
                _effects.Sparkles(p.Foot + ViewMap.Up * 0.6f, 12, new Color(1f, 0.9f, 0.45f));
                _effects.Dust(new Vector3(p.Foot.x, p.Foot.y, p.Def.Z), 0f, 5);
            }
            p.Rise = up ? Mathf.MoveTowards(p.Rise, 1f, dt / 0.4f) : 0f;
            p.Body.enabled = p.Rise > 0f;
            if (!p.Body.enabled) return;
            p.Boing = Mathf.MoveTowards(p.Boing, 0f, dt / 0.6f);
            var t = p.Rise - 1f; var pop = 1f + 2.7f * t * t * t + 1.7f * t * t; // Shoots past its size and settles.
            var squash = 1f - 0.5f * p.Boing * p.Boing * Mathf.Cos((1f - p.Boing) * 16f) + 0.03f * Mathf.Sin(Time.time * 3f + i * 1.7f);
            var size = p.Def.Half / 0.75f * Mathf.Max(0.01f, pop);
            StandIn.Up(p.Body, p.Foot, 1.5f * size * (1f + (1f - squash) * 0.4f), 0.95f * size * squash);
        }

        private void RenderFan(FanArt f, GameSim sim, float dt)
        {
            f.Blow = Mathf.MoveTowards(f.Blow, sim.Stage.FanBlowing ? 1f : 0f, dt * 5f);
            f.Turn += dt * Mathf.Lerp(90f, 1300f, f.Blow); f.Wind += dt * Mathf.Lerp(2f, 7f, f.Blow);
            StandIn.Up(f.Body, f.Foot, 1.9f, 2.3f, Mathf.Sin(f.Wind * 9f) * 0.9f * f.Blow);
            if (f.Blades != null)
            {
                f.Blades.SetPositionAndRotation(f.Foot + ViewMap.Upright * new Vector3(-0.15f, 1.42f, 0f), ViewMap.Upright);
                f.Blades.GetChild(0).localRotation = Quaternion.Euler(0, 0, f.Turn);
            }
            // Scraps of paper and streaks race across the whole windy area, so the push can be seen coming.
            var wide = f.Def.HalfX * 2f + 1f;
            for (var i = 0; i < f.Bits.Length; i++)
            {
                var r = f.Bits[i]; r.enabled = f.Blow > 0f;
                if (!r.enabled) continue;
                var along = Mathf.Repeat(i * 0.618f + f.Wind * (0.9f + 0.12f * (i % 4)) / wide, 1f);
                var x = f.Def.X + f.Def.HalfX - along * wide; var z = f.Def.Z + (Mathf.Repeat(i * 0.37f + 0.08f, 1f) * 2f - 1f) * f.Def.HalfZ;
                var y = _terrain.Base(x) + 0.35f + Mathf.Repeat(i * 0.77f, 1f) * 1.1f; var streak = i % 3 == 0;
                if (!streak) y += Mathf.Sin(f.Wind * 1.6f + i) * 0.18f;
                r.transform.SetPositionAndRotation(new Vector3(x, y, z), streak ? ViewMap.Upright : ViewMap.Upright * Quaternion.Euler(0, 0, f.Wind * 70f + i * 50f));
                r.sortingOrder = ViewMap.Order(z);
                var c = r.color; c.a = f.Blow * Mathf.Clamp01(Mathf.Min(along, 1f - along) * 6f) * (streak ? 0.7f : 1f); r.color = c;
            }
        }

        /// <summary>The stolen pencil case waits on its pile of books. Once the boss is beaten it tumbles down to the heroes.</summary>
        private void RenderCase(float dt)
        {
            const float fall = 0.7f, bounce = 0.35f;
            var size = _case.sprite.bounds.size; const float wide = 1.75f; var tall = wide * size.y / size.x;
            var before = _caseFall;
            if (_caseFall > 0f) _caseFall += dt;
            var t = Mathf.Clamp01(_caseFall / fall); var hop = Mathf.Clamp01((_caseFall - fall) / bounce);
            var foot = Vector3.Lerp(_stand + new Vector3(0, 1.2f, 0), new Vector3(_stand.x, _stand.y, 2.2f), t);
            foot.y += 5f * t * (1f - t) + 1.6f * hop * (1f - hop);
            var turn = _caseFall > 0f ? Mathf.Lerp(360f, 0f, t) - 6f * hop : Mathf.Sin(Time.time * 1.7f) * 1.5f;
            _case.transform.SetPositionAndRotation(foot + ViewMap.Up * tall * 0.5f, ViewMap.Upright * Quaternion.Euler(0, 0, turn));
            Draw.Size(_case, wide, tall);
            _case.sortingOrder = ViewMap.Order(foot.z) + 4;
            _caseShade.enabled = _caseFall > 0f;
            if (!_caseShade.enabled) return;
            StandIn.Flat(_caseShade, new Vector3(foot.x, _stand.y, foot.z), 1.8f * (0.6f + 0.4f * t), 0.9f * (0.6f + 0.4f * t));
            if (before >= fall || _caseFall < fall) return;
            _effects.Dust(foot, 0f, 6); _effects.Sparkles(foot + ViewMap.Up * 0.8f, 14, new Color(1f, 0.9f, 0.45f)); _effects.Bits(foot + ViewMap.Up, Crayons, 14, 5f);
        }
    }
}
