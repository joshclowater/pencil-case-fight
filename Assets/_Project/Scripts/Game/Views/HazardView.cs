using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Draws everything that flies, rolls or spreads, each with its warning: a ring where it lands or an arrow at the edge it comes
    /// from. How a thing moves decides how it is drawn, so most kinds only bring their own shape and colours.
    /// </summary>
    public sealed class HazardView : MonoBehaviour
    {
        private const int Dashes = 6, Drops = 9, Strokes = 26;
        private static readonly Color Shade = new Color(0.25f, 0.16f, 0.1f, 0.35f), Pencil = new Color(0.42f, 0.42f, 0.48f);
        private static readonly Color InkDark = new Color(0.42f, 0.24f, 0.62f), InkBright = new Color(0.68f, 0.45f, 0.92f);
        private static readonly Color Ember = new Color(0.93f, 0.42f, 0.06f), Gold = new Color(1f, 0.74f, 0.22f);
        private static readonly Color[] Paper = { Color.white, new Color(0.80f, 0.88f, 0.98f), new Color(0.88f, 0.88f, 0.90f) };
        private static readonly Color[] Note = { new Color(0.95f, 0.89f, 0.56f), new Color(0.86f, 0.78f, 0.45f) };
        private static readonly Color[] PinkPaper = { new Color(0.98f, 0.74f, 0.80f), new Color(0.95f, 0.62f, 0.71f), Color.white };
        private static readonly Color[] Fuzz = { new Color(0.80f, 0.89f, 0.27f), new Color(0.93f, 0.96f, 0.68f), new Color(0.66f, 0.77f, 0.20f) };
        private static readonly Color[] Fruit = { new Color(0.72f, 0.14f, 0.11f), new Color(0.98f, 0.93f, 0.75f), new Color(0.85f, 0.30f, 0.20f) };
        private static readonly Color[] Meat = { new Color(0.45f, 0.25f, 0.14f), new Color(0.58f, 0.34f, 0.19f), new Color(0.80f, 0.20f, 0.12f), new Color(0.36f, 0.19f, 0.11f) };
        private static readonly Color Sauce = new Color(0.82f, 0.24f, 0.13f), GreaseDark = new Color(0.86f, 0.42f, 0.06f), GreaseBright = new Color(1f, 0.82f, 0.25f);
        /// <summary>Half as wide as the two sizes of meatball. The model is half a unit.</summary>
        private const float SmallBall = 0.62f, MegaBall = 1.2f;
        /// <summary>Half as wide as the round things really are, and for the apple half as high too, because it is flatter than a ball. The box that hurts is lower.</summary>
        private const float Ball = 0.67f, Apple = 0.75f, AppleHigh = 0.66f;

        /// <summary>What flies off when it is hit or stopped.</summary>
        private static Color[] BitsOf(HazardKind kind)
        {
            switch (kind)
            {
                case HazardKind.PaperPlane: return Note;
                case HazardKind.DetentionSlip: return PinkPaper;
                case HazardKind.TennisBall: return Fuzz;
                case HazardKind.Apple: return Fruit;
                case HazardKind.Meatball: case HazardKind.MegaMeatball: return Meat;
                default: return Paper;
            }
        }

        private sealed class Toy
        {
            public Hazard Body; public Transform Root;
            public Prop Main;
            public SpriteRenderer Shadow, Ring, Closing, Arrow, Flame, Glow;
            public SpriteRenderer[] Trail;
            public Sheet Low, High;
            public Vector3 Last;
            /// <summary>It already went out with a bang.</summary>
            public bool Done;
            public float Dust;
            /// <summary>For what bounces: how high its lower edge is, how fast that goes up, its age at the last look and how often it has touched the floor.</summary>
            public float Foot, Lift, Clock; public int Bounces;
            /// <summary>1 when it goes to the right, and -1 to the left.</summary>
            public int Way = -1;
        }

        private ArtSet _art;
        private DioramaSet _set;
        private Effects _effects;
        private int _level;
        private readonly Dictionary<int, Toy> _toys = new Dictionary<int, Toy>();
        private readonly HashSet<int> _seen = new HashSet<int>();
        private readonly List<int> _gone = new List<int>();

        public void Init(ArtSet art, Effects effects) { _art = art; _set = art.diorama; _effects = effects; }

        public void Clear()
        {
            foreach (var t in _toys.Values) Drop(t);
            _toys.Clear();
        }

        public void OnEvent(in SimEvent e)
        {
            if (e.Type == SimEventType.HazardReturned)
            {
                var high = 0f;
                if (_toys.TryGetValue(e.Id, out var hit)) high = hit.Lift = hit.Foot; // From here on it comes down to where the rules have it.
                _effects.Homerun(ViewMap.World(e.Pos) + Vector3.up * high);
                return;
            }
            if (e.Type != SimEventType.HazardLanded && e.Type != SimEventType.HazardBatted) return;
            if (_toys.TryGetValue(e.Id, out var t)) t.Done = true;
            var at = ViewMap.World(e.Pos); var bits = BitsOf((HazardKind)(int)e.Value);
            if (bits == Meat)
            {
                var big = (HazardKind)(int)e.Value == HazardKind.MegaMeatball;
                _effects.Splat(at + Vector3.up * 0.3f, Sauce, big ? 14 : 7); _effects.Bits(at + Vector3.up * 0.2f, Meat, big ? 18 : 8, big ? 7f : 4.5f);
            }
            else if (e.Type == SimEventType.HazardLanded) { _effects.Splat(at + Vector3.up * 0.2f, Color.white, 6); _effects.Dust(at, 0f, 4); _effects.Bits(at, bits, 5, 3.5f); }
            else { _effects.Bits(at, bits, 9, 5f); _effects.Sparkles(at, 5, Color.white); }
        }

        /// <summary>DeltaTime is 0 while the game is paused.</summary>
        public void Render(GameSim sim, float cameraX, float alpha, float dt)
        {
            _level = sim.LevelIndex;
            _seen.Clear();
            foreach (var h in sim.Hazards)
            {
                _seen.Add(h.Id);
                if (!_toys.TryGetValue(h.Id, out var t)) _toys[h.Id] = t = Make(h, sim);
                var at = t.Last = ViewMap.World(h.PrevPos, h.Pos, alpha); var age = h.Freeze > 0 ? h.Age : Mathf.Max(0f, h.Age - 1f + alpha);
                switch (h.Def.Motion)
                {
                    case HazardMotion.Lob: if (h.Def.FliesBack) Meatball(t, sim, at, age); else Chalk(t, sim, at, age); break;
                    case HazardMotion.Ring: Spread(t, at, age, Mathf.Lerp(h.PrevRadius, h.Radius, alpha), dt); break;
                    default: if (IsPaper(h.Kind)) Glide(t, sim, at, age); else Roll(t, sim, at, age, dt); break;
                }
                if (t.Arrow != null) Warn(t, sim, at, cameraX);
            }
            _gone.Clear();
            foreach (var id in _toys.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone)
            {
                var t = _toys[id];
                // Hit somebody, or was swept away by an Ultimate. Whatever leaves the screen or fades just goes.
                if (!t.Done && sim.Phase == GamePhase.Playing && Mathf.Abs(t.Last.x - cameraX) < sim.Tuning.HalfWidth && t.Body.Age < t.Body.Def.Life)
                    switch (t.Body.Kind)
                    {
                        case HazardKind.Marker: case HazardKind.InkWave: _effects.Splat(t.Last, InkBright, 6); break;
                        case HazardKind.WhistleWave: _effects.Splat(t.Last, Gold, 6); break;
                        case HazardKind.SizzleWave: _effects.Splat(t.Last, GreaseBright, 6); break;
                        case HazardKind.FeltEraser: _effects.Chalk(t.Last, 0f, 8); break;
                        default: _effects.Bits(t.Last, BitsOf(t.Body.Kind), 8, 4f); break;
                    }
                Drop(t);
                _toys.Remove(id);
            }
        }

        private static bool IsPaper(HazardKind kind) => kind == HazardKind.PaperPlane || kind == HazardKind.DetentionSlip;

        private Toy Make(Hazard h, GameSim sim)
        {
            var root = new GameObject(h.Kind + " " + h.Id).transform;
            root.SetParent(transform, false);
            var t = new Toy { Body = h, Root = root, Way = h.Vel.X > 0f ? 1 : -1 };
            if (h.Def.Motion == HazardMotion.Ring)
            {
                var whistle = h.Kind == HazardKind.WhistleWave; var sizzle = h.Kind == HazardKind.SizzleWave; var drawn = whistle ? _art.whistleRing : sizzle ? _art.sizzleRing : _art.inkRing;
                var ring = StandIn.Needed(drawn, whistle ? "WhistleRing" : sizzle ? "SizzleRing" : "InkRing") ? _art.playerRing : drawn;
                t.Low = new Sheet(root, "Ring", _art, ring.texture, ViewMap.MarkerOrder + 20, Color.white);
                t.High = new Sheet(root, "Ring Top", _art, ring.texture, ViewMap.MarkerOrder + 21, Color.white);
                t.Trail = whistle ? Row(root, "Stroke", _art.crayonStroke != null ? _art.crayonStroke : _art.square, Strokes, Gold) : Row(root, "Splash", _art.puff, Drops, sizzle ? GreaseBright : InkBright);
                return t;
            }
            t.Shadow = Draw.Sprite(root, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, Shade);
            // Whatever comes in from outside the picture is announced. What the boss throws can be seen leaving his hand.
            if (h.Def.Motion == HazardMotion.Straight && Mathf.Abs(h.From.X - sim.Stage.CameraX) > sim.Tuning.HalfWidth + 1.5f)
                t.Arrow = StandIn.Sprite(root, "Warning", _art.goArrow, _art, ViewMap.EffectOrder + 5, StageView.Crayons[1]);
            switch (h.Kind)
            {
                case HazardKind.Chalk:
                    t.Main = new Prop(root, "Chalk", _set, _set.Get(Extra.Chalk), 0, new Vector3(1.5f, 0.21f, 0.21f));
                    Target(t);
                    break;
                case HazardKind.Meatball:
                case HazardKind.MegaMeatball:
                    t.Main = new Prop(root, "Meatball", _set, _set.Get(Extra.Meatball), 0, Vector3.one);
                    Target(t);
                    t.Flame = StandIn.Sprite(root, "FlameTrail", _art.flameTrail, _art, 0, Ember); t.Flame.enabled = false;
                    if (h.Kind == HazardKind.MegaMeatball) { t.Glow = StandIn.Sprite(root, "MegaGlow", _art.megaGlow, _art, 0, Gold); t.Glow.sharedMaterial = Effects.Behind(_art.cutout); }
                    break;
                case HazardKind.PaperPlane:
                case HazardKind.DetentionSlip:
                    t.Main = Loose(root, h);
                    t.Trail = Row(root, "Dash", _art.square, Dashes, Pencil);
                    break;
                case HazardKind.FeltEraser:
                    t.Main = Loose(root, h);
                    t.Trail = new SpriteRenderer[0]; // The dust is its trail.
                    break;
                case HazardKind.TennisBall: t.Main = Round(root, Extra.TennisBall, Ball, Ball); t.Trail = Row(root, "Streak", Stroke, 3, Streak); break;
                case HazardKind.Apple: t.Main = Round(root, Extra.Apple, Apple, AppleHigh); t.Trail = Row(root, "Streak", Stroke, 3, Streak); break;
                default:
                    t.Main = new Prop(root, "Marker", _set, _set.Get(Extra.Marker), 0, new Vector3(0.7f, 0.7f, 3f));
                    t.Trail = Row(root, "Streak", Stroke, 4, Streak);
                    break;
            }
            return t;
        }

        /// <summary>The ring where it will land, and the one that shuts on it.</summary>
        private void Target(Toy t)
        {
            t.Ring = StandIn.Needed(_art.landingRing, "LandingRing") ? Draw.Sprite(t.Root, "Ring", _art.playerRing, _art.cutout, 0, new Color(0.92f, 0.25f, 0.22f)) : Draw.Sprite(t.Root, "Ring", _art.landingRing, _art.cutout, 0, Color.white);
            t.Closing = Draw.Sprite(t.Root, "Closing Ring", t.Ring.sprite, _art.cutout, 0, t.Ring.color);
        }

        /// <summary>Everything drawn into this world is drawn with a crayon.</summary>
        private Sprite Stroke => _art.crayonStroke != null ? _art.crayonStroke : _art.square;
        private static readonly Color Streak = new Color(0.45f, 0.58f, 0.80f);
        private static Vector3 Size(Hazard h) => new Vector3(h.Def.Half.X, h.Def.Half.Y, h.Def.Half.Z) * 2f;
        /// <summary>A photographed part with the name of its kind.</summary>
        private Prop Loose(Transform root, Hazard h) { var name = h.Kind.ToString(); return new Prop(root, _set, _set.Find(_level, name) ?? new LevelPart { name = name, order = PartOrder.Loose, size = Size(h) }, 0); }
        /// <summary>It turns over and over, so it is lit while the game runs.</summary>
        private Prop Round(Transform root, Extra extra, float wide, float high) => new Prop(root, extra.ToString(), _set, _set.Get(extra), 0, new Vector3(wide, high, wide) * 2f);

        private SpriteRenderer[] Row(Transform root, string label, Sprite sprite, int count, Color color)
        {
            var row = new SpriteRenderer[count];
            for (var i = 0; i < count; i++) row[i] = Draw.Sprite(root, label, sprite, _art.cutout, 0, color);
            return row;
        }

        private static void Drop(Toy t)
        {
            t.Low?.Destroy(); t.High?.Destroy();
            if (t.Root != null) Destroy(t.Root.gameObject);
        }

        private static void Fade(SpriteRenderer r, float a) { var c = r.color; c.a = a; r.color = c; }

        private void Chalk(Toy t, GameSim sim, Vector3 at, float age)
        {
            t.Main.Place(at, Quaternion.Euler(0f, 0f, age * 17f), Vector3.one);
            t.Main.Order = ViewMap.Order(at.z) + 20;
            Under(t, sim, at, 0.8f); Aim(t, sim, age);
        }

        /// <summary>The shadow of something in the air, smaller the higher it is.</summary>
        private static void Under(Toy t, GameSim sim, Vector3 at, float wide)
        {
            var ground = sim.Stage.Terrain; var floor = ground.Floor(at.x, at.z); var near = Mathf.Lerp(1f, 0.5f, Mathf.Clamp01((at.y - floor) / 4f));
            StandIn.Flat(t.Shadow, new Vector3(at.x, floor, at.z), wide * near, wide * 0.62f * near);
            t.Shadow.sortingOrder = ViewMap.OnFloor(ground, t.Shadow.transform.position, ViewMap.ShadowOrder);
        }

        /// <summary>
        /// It tumbles towards its mark like the chalk. Hit back, it turns into a comet: flames behind it, spinning fast. The rules let
        /// its middle land on the floor, so on the way down it is drawn a little higher, to come to rest on its lower edge.
        /// </summary>
        private static void Meatball(Toy t, GameSim sim, Vector3 at, float age)
        {
            var h = t.Body; var mega = h.Kind == HazardKind.MegaMeatball; var half = mega ? MegaBall : SmallBall; var back = h.Returned;
            t.Foot = back ? t.Lift * (1f - Mathf.Clamp01(age / 10f)) : half * Mathf.Clamp01(age / h.Def.Life);
            var spot = at + Vector3.up * t.Foot; var way = h.Vel.X < 0f || !back && h.Target.X < h.From.X ? 1f : -1f; var turn = age * (back ? 27f : mega ? 5f : 9f) * way;
            var order = ViewMap.Order(at.z) + 20; var squash = h.Freeze > 0 ? 0.72f : 1f; // Flat for the moment it is hit.
            t.Main.Place(spot, Quaternion.Euler(turn * 0.37f, 0f, turn), new Vector3(squash, 2f - squash, 1f) * (half * 2f));
            t.Main.Order = order; t.Main.Floor = sim.Stage.Terrain.Floor(at.x, at.z);
            Under(t, sim, at, half * 2.3f);
            if (t.Glow != null)
            {
                t.Glow.transform.SetPositionAndRotation(spot, ViewMap.Upright * Quaternion.Euler(0f, 0f, age * 1.3f)); t.Glow.sortingOrder = order - 2;
                var big = half * (4.3f + 0.3f * Mathf.Sin(age * 0.45f)); Draw.Size(t.Glow, big, big);
            }
            t.Ring.enabled = t.Closing.enabled = !back; t.Flame.enabled = back && h.Freeze == 0;
            if (!back) { Aim(t, sim, age); return; }
            var line = new Vector2(h.Vel.X, ViewMap.Screen(h.Vel.Y, h.Vel.Z)); var lean = ViewMap.Upright * Quaternion.Euler(0f, 0f, Mathf.Atan2(line.y, line.x) * Mathf.Rad2Deg);
            var length = half * 5.6f * Mathf.Clamp01(0.3f + age * 0.12f) * (1f + 0.08f * Mathf.Sin(age * 1.9f));
            t.Flame.transform.SetPositionAndRotation(spot - lean * Vector3.right * (length * 0.5f - half * 0.55f), lean);
            Draw.Size(t.Flame, length, half * 2.5f); t.Flame.flipY = Mathf.Repeat(age, 6f) < 3f; t.Flame.sortingOrder = order - 1;
        }

        private static void Aim(Toy t, GameSim sim, float age)
        {
            var h = t.Body; var ground = sim.Stage.Terrain;

            // The steady ring is as big as the splash. The other one shuts on it exactly when the chalk lands.
            var left = 1f - Mathf.Clamp01(age / h.Def.Life); var pulse = 1f + 0.05f * Mathf.Sin(age * 0.5f);
            var target = ViewMap.World(h.Target); float wide = h.Def.Half.X * 2.3f, deep = h.Def.Half.Z * 2.3f;
            StandIn.Flat(t.Ring, target, wide * pulse, deep * pulse);
            StandIn.Flat(t.Closing, target, wide * (1f + left * 1.3f), deep * (1f + left * 1.3f));
            Fade(t.Ring, 0.75f + 0.25f * Mathf.Sin(age * 0.5f)); Fade(t.Closing, 0.8f * (1f - left * 0.75f));
            t.Ring.sortingOrder = ViewMap.OnFloor(ground, target, ViewMap.MarkerOrder + 10);
            t.Closing.sortingOrder = t.Ring.sortingOrder + 1;
        }

        /// <summary>Paper on the wind. It is drawn flying to the left and mirrored when it goes to the right.</summary>
        private void Glide(Toy t, GameSim sim, Vector3 at, float age)
        {
            var ground = sim.Stage.Terrain;
            var floor = ground.Floor(at.x, at.z);
            var order = ViewMap.Order(at.z);
            t.Main.Place(at + Vector3.up * Bob(age), Quaternion.Euler(Mathf.Sin(age * 0.07f) * 14f, 0f, -t.Way * Mathf.Cos(age * 0.11f) * 5f), new Vector3(-t.Way, 1f, 1f));
            t.Main.Order = order;
            StandIn.Flat(t.Shadow, new Vector3(at.x, floor, at.z), 1.0f, 0.5f);
            t.Shadow.sortingOrder = ViewMap.OnFloor(ground, t.Shadow.transform.position, ViewMap.ShadowOrder);
            // The dashes stay where they were drawn while the plane flies on, like a pencil line in a comic.
            const float gap = 0.42f, tail = 0.95f;
            var speed = Mathf.Max(0.1f, t.Body.Def.Speed) / 60f; var slip = Mathf.Repeat(-t.Way * at.x, gap);
            for (var i = 0; i < Dashes; i++)
            {
                var behind = tail + (i + 1) * gap - slip;
                t.Trail[i].transform.SetPositionAndRotation(at + new Vector3(-t.Way * behind, Bob(age - behind / speed), 0f), ViewMap.Upright);
                Draw.Size(t.Trail[i], 0.24f, 0.05f);
                Fade(t.Trail[i], Mathf.Clamp01(1f - (behind - tail) / (gap * Dashes)));
                t.Trail[i].sortingOrder = order - 1;
            }
        }

        private static float Bob(float age) => Mathf.Sin(age * 0.11f) * 0.09f;

        /// <summary>Everything that comes along the floor: a marker and an apple roll, an eraser slides, and a tennis ball bounces.</summary>
        private void Roll(Toy t, GameSim sim, Vector3 at, float age, float dt)
        {
            const float thick = 0.35f, made = 3f;
            var def = t.Body.Def; var half = def.Half; var rolled = age * def.Speed / 60f; var low = at.y - def.Height; var ground = sim.Stage.Terrain;
            var floor = Mathf.Min(low, ground.Base(at.x)); var wide = half.X * 2.2f; var deep = half.Z * 2.3f; var back = half.X + 0.25f; // Down a step it falls for a moment, and its shadow does not.
            float landed = 0f, streak = 1f;
            switch (t.Body.Kind)
            {
                case HazardKind.Marker:
                    // It really rolls: once around for every circumference of the way.
                    t.Main.Place(new Vector3(at.x, low + thick, at.z), Quaternion.Euler(0f, 0f, rolled / thick * Mathf.Rad2Deg), new Vector3(1f, 1f, half.Z * 2f / made));
                    wide = thick * 3.6f;
                    break;
                case HazardKind.FeltEraser:
                    // It stays flat on its felt and only rattles a little. On a slope it leans with the floor.
                    var lean = Mathf.Clamp(Mathf.Atan2(ground.Base(at.x + half.X) - ground.Base(at.x - half.X), half.X * 2f) * Mathf.Rad2Deg, -20f, 20f);
                    t.Main.Place(new Vector3(at.x, low + 0.025f * Mathf.Abs(Mathf.Sin(age * 0.9f)), at.z), Quaternion.Euler(0f, Mathf.Sin(age * 0.37f) * 2.5f, lean + Mathf.Sin(age * 1.3f) * 1.1f), Vector3.one);
                    break;
                default:
                    // Round things turn once for every circumference of the way, whichever way they go. A ball springs back from the floor, an apple hardly does.
                    var ball = t.Body.Kind == HazardKind.TennisBall; var size = ball ? Ball : Apple; var high = ball ? Ball : AppleHigh;
                    landed = Bounce(t, ground.Base(at.x), age, sim.Tuning.Gravity, ball ? 0.5f : 0.25f, ball ? 2.6f : 0f); low = t.Foot;
                    var turn = (t.Body.From.X - at.x) * 2f / (size + high); var sway = 0f;
                    // An apple is no ball: it hurries over its edge, lingers on its flat ends and sways from side to side.
                    if (!ball) { sway = Mathf.Sin(turn * 0.5f) * 16f; turn -= Mathf.Sin(turn * 2f) * 0.22f; }
                    // Its lower edge stays on the floor, however it lies.
                    float tip = size * Mathf.Sin(turn), side = high * Mathf.Cos(turn);
                    t.Main.Place(new Vector3(at.x, low + Mathf.Sqrt(tip * tip + side * side), at.z), Quaternion.Euler(0f, sway, turn * Mathf.Rad2Deg), Vector3.one);
                    wide = deep = size * 2.1f * Mathf.Lerp(1f, 0.6f, low - floor); back = size + 0.15f; streak = 0.6f;
                    break;
            }
            var order = ViewMap.BlockOrder(at.z + half.Z); // Whoever jumps over it is drawn over it.
            t.Main.Order = order; t.Main.Floor = floor;
            StandIn.Flat(t.Shadow, new Vector3(at.x + 0.08f, floor, at.z), wide, deep);
            for (var i = 0; i < t.Trail.Length; i++)
            {
                var length = (0.55f + 0.35f * Mathf.Sin(age * 0.4f + i * 2.1f)) * streak;
                var z = at.z - half.Z + (i + 0.5f) / t.Trail.Length * half.Z * 2f;
                t.Trail[i].transform.SetPositionAndRotation(new Vector3(at.x + back + length * 0.5f, low + 0.25f, z), ViewMap.Upright);
                Draw.Size(t.Trail[i], length, 0.12f);
                Fade(t.Trail[i], 0.7f); t.Trail[i].sortingOrder = order - 1;
            }
            // One puff for a little hop, and a few more where it came down a step.
            if (dt > 0f && landed > 1f) _effects.Dust(new Vector3(at.x, floor, at.z - half.Z * 0.5f), 0.8f, landed > 4f ? 4 : 1);
            if (dt <= 0f || t.Body.Kind == HazardKind.TennisBall || (t.Dust -= dt) > 0f) return;
            var spot = new Vector3(at.x + half.X + 0.05f, floor, at.z + Random.Range(-1f, 1f) * half.Z);
            if (t.Body.Kind == HazardKind.FeltEraser) { t.Dust = 0.035f; _effects.Chalk(spot, 0.6f, 2); }
            else { t.Dust = 0.12f; _effects.Dust(spot, 1.2f, 1); }
        }

        /// <summary>
        /// The rules only know that it rolls, and that it drops where there is a step. The picture springs back from the floor, higher the further
        /// it fell, and never less than the given hop. It counts in the ticks of the game, so it waits when the game does. Returns how fast it hit the floor, or 0.
        /// </summary>
        private static float Bounce(Toy t, float floor, float age, float gravity, float spring, float hop)
        {
            var time = Mathf.Max(0f, age - t.Clock) / 60f; t.Clock = age;
            t.Foot += (t.Lift - gravity * time * 0.5f) * time; t.Lift -= gravity * time;
            if (t.Foot > floor) return 0f;
            var speed = Mathf.Max(0f, -t.Lift); t.Foot = floor;
            t.Lift = Mathf.Max(speed * spring, hop * (0.7f + 0.3f * Mathf.Sin(t.Bounces++ * 2.3f))); // No two hops are quite the same.
            return speed;
        }

        /// <summary>A ring over the floor: ink or hot grease with splashes that stand up from it, or the sound of the whistle in crayon, with short strokes.</summary>
        private void Spread(Toy t, Vector3 at, float age, float radius, float dt)
        {
            const float line = 0.88f; // How far out in the picture its ring is.
            var whistle = t.Body.Kind == HazardKind.WhistleWave; var sizzle = t.Body.Kind == HazardKind.SizzleWave; var def = t.Body.Def; var fade = Mathf.Clamp01((def.Life - age) / 22f);
            var size = Mathf.Max(0.05f, radius) / line;
            Lay(t.Low, at + Vector3.up * 0.02f, size); Lay(t.High, at + Vector3.up * (def.Half.Y * 0.32f), size);
            t.Low.Paint(whistle ? new Color(0.50f, 0.26f, 0.20f, 0.55f * fade) : sizzle ? new Color(0.72f, 0.44f, 0.20f, 0.9f * fade) : new Color(0.55f, 0.45f, 0.62f, 0.95f * fade)); t.High.Paint(new Color(1f, 1f, 1f, fade));
            if (whistle) Flicks(t, at, age, radius, fade);
            else for (var i = 0; i < Drops; i++)
            {
                var a = Mathf.PI * (1f + (i + 0.5f) / Drops + 0.02f * Mathf.Sin(age * 0.3f + i * 2f));
                var spot = at + new Vector3(Mathf.Cos(a) * radius, 0f, Mathf.Sin(a) * radius); var r = t.Trail[i];
                r.enabled = spot.z > StageView.FrontEdge && fade > 0f;
                if (!r.enabled) continue;
                var jump = Mathf.Abs(Mathf.Sin(age * 0.22f + i * 1.9f)); var big = Mathf.Lerp(0.4f, 0.65f, jump);
                r.transform.SetPositionAndRotation(spot + Vector3.up * (0.1f + jump * def.Half.Y * 0.6f), ViewMap.Upright * Quaternion.Euler(0, 0, i * 40f));
                Draw.Size(r, big, big * 0.8f);
                r.color = sizzle ? Color.Lerp(GreaseDark, GreaseBright, jump) : Color.Lerp(InkDark, InkBright, jump); Fade(r, fade);
                r.sortingOrder = ViewMap.Order(spot.z);
            }
            if (dt <= 0f || (t.Dust -= dt) > 0f || fade < 0.5f) return;
            t.Dust = 0.09f;
            var side = Random.Range(Mathf.PI, Mathf.PI * 2f); var drip = at + new Vector3(Mathf.Cos(side) * radius, 0.4f, Mathf.Sin(side) * radius);
            if (drip.z > StageView.FrontEdge) _effects.Sparkles(drip, 1, whistle ? Gold : sizzle ? GreaseBright : InkBright);
        }

        /// <summary>Short strokes that fly off the ring. They are drawn anew every few ticks, like a cartoon made with crayons.</summary>
        private static void Flicks(Toy t, Vector3 at, float age, float radius, float fade)
        {
            var drawing = Mathf.FloorToInt(age / 5f);
            for (var i = 0; i < t.Trail.Length; i++)
            {
                float Luck(float n) => Mathf.Repeat(Mathf.Sin((i * 12.9f + drawing * 78.2f + n * 37.7f) * 1.7f) * 4375.5f, 1f);
                var a = (i + Luck(1f) * 0.8f) / t.Trail.Length * Mathf.PI * 2f; var length = Mathf.Lerp(0.45f, 0.95f, Luck(2f)) * Mathf.Clamp01(0.4f + radius * 0.3f);
                var far = radius + Mathf.Lerp(0.18f, 0.4f, Luck(3f)) + length * 0.5f; var r = t.Trail[i];
                var spot = at + new Vector3(Mathf.Cos(a) * far, t.Body.Def.Half.Y * 0.32f, Mathf.Sin(a) * far);
                r.enabled = spot.z > StageView.FrontEdge && spot.z < StageView.BackWall && fade > 0f;
                if (!r.enabled) continue;
                r.transform.SetPositionAndRotation(spot, ViewMap.Flat * Quaternion.Euler(0f, 0f, a * Mathf.Rad2Deg + 24f));
                Draw.Size(r, length, 0.17f);
                r.color = Color.Lerp(Ember, Gold, Luck(4f)); Fade(r, fade); r.sortingOrder = ViewMap.MarkerOrder + 22;
            }
        }

        /// <summary>Puts the ring on the floor and cuts it off where the floor ends, so it never climbs the wall or hangs in the air.</summary>
        private static void Lay(Sheet s, Vector3 middle, float size)
        {
            float near = Mathf.Min(Mathf.Max(middle.z - size, StageView.FrontEdge), middle.z), far = Mathf.Max(Mathf.Min(middle.z + size, StageView.BackWall), middle.z);
            float left = middle.x - size, right = middle.x + size;
            s.Place(new Vector3(left, middle.y, near), new Vector3(right, middle.y, near), new Vector3(right, middle.y, far), new Vector3(left, middle.y, far));
            s.Cut(0f, 0.5f + (near - middle.z) / (size * 2f), 1f, 0.5f + (far - middle.z) / (size * 2f));
        }

        /// <summary>A blinking arrow at the edge it comes from, at the depth it will come in, until it can be seen itself.</summary>
        private static void Warn(Toy t, GameSim sim, Vector3 at, float cameraX)
        {
            var arrow = t.Arrow; var side = -t.Way;
            arrow.enabled = (at.x - cameraX) * side > sim.Tuning.HalfWidth + 0.2f && Mathf.Repeat(Time.time * 5f, 1f) < 0.65f;
            if (!arrow.enabled) return;
            var push = Mathf.Repeat(Time.time * 5f, 1f) * 0.25f; var x = cameraX + side * (Diorama.HalfWidthAt(at.z, sim.Tuning.HalfWidth, sim.Tuning.Depth * 0.5f) - 0.75f);
            arrow.transform.SetPositionAndRotation(new Vector3(x - side * push, sim.Stage.Terrain.Floor(x, at.z) + 0.6f, at.z), ViewMap.Upright);
            arrow.flipX = side > 0;
            Draw.Size(arrow, 1.15f, 0.65f);
        }
    }
}
