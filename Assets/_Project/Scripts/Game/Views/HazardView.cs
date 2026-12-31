using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Draws chalk, paper planes, markers and ink, each with its warning: a ring where it lands or an arrow at the edge it comes from.</summary>
    public sealed class HazardView : MonoBehaviour
    {
        private const int Dashes = 6, Drops = 9;
        private static readonly Color Shade = new Color(0.25f, 0.16f, 0.1f, 0.35f), Pencil = new Color(0.42f, 0.42f, 0.48f);
        private static readonly Color InkDark = new Color(0.42f, 0.24f, 0.62f), InkBright = new Color(0.68f, 0.45f, 0.92f);
        private static readonly Color[] Paper = { Color.white, new Color(0.80f, 0.88f, 0.98f), new Color(0.88f, 0.88f, 0.90f) };

        private sealed class Toy
        {
            public Hazard Body; public Transform Root;
            public SpriteRenderer Main, Shadow, Ring, Closing, Glint, Arrow;
            public SpriteRenderer[] Trail;
            public Sheet Low, High;
            public Vector3 Last;
            /// <summary>It already went out with a bang.</summary>
            public bool Done;
            public float Dust;
        }

        private ArtSet _art;
        private Effects _effects;
        private readonly Dictionary<int, Toy> _toys = new Dictionary<int, Toy>();
        private readonly HashSet<int> _seen = new HashSet<int>();
        private readonly List<int> _gone = new List<int>();

        public void Init(ArtSet art, Effects effects) { _art = art; _effects = effects; }

        public void Clear()
        {
            foreach (var t in _toys.Values) Drop(t);
            _toys.Clear();
        }

        public void OnEvent(in SimEvent e)
        {
            if (e.Type != SimEventType.HazardLanded && e.Type != SimEventType.HazardBatted) return;
            if (_toys.TryGetValue(e.Id, out var t)) t.Done = true;
            var at = ViewMap.World(e.Pos);
            if (e.Type == SimEventType.HazardLanded) { _effects.Splat(at + Vector3.up * 0.2f, Color.white, 6); _effects.Dust(at, 0f, 4); _effects.Bits(at, Paper, 5, 3.5f); }
            else { _effects.Bits(at, Paper, 9, 5f); _effects.Sparkles(at, 5, Color.white); }
        }

        /// <summary>DeltaTime is 0 while the game is paused.</summary>
        public void Render(GameSim sim, float cameraX, float alpha, float dt)
        {
            _seen.Clear();
            foreach (var h in sim.Hazards)
            {
                _seen.Add(h.Id);
                if (!_toys.TryGetValue(h.Id, out var t)) _toys[h.Id] = t = Make(h);
                var at = t.Last = ViewMap.World(h.PrevPos, h.Pos, alpha); var age = Mathf.Max(0f, h.Age - 1f + alpha);
                switch (h.Kind)
                {
                    case HazardKind.Chalk: Chalk(t, sim, at, age); break;
                    case HazardKind.PaperPlane: Plane(t, sim, at, age); break;
                    case HazardKind.Marker: Marker(t, at, age, dt); break;
                    case HazardKind.InkWave: Ink(t, at, age, Mathf.Lerp(h.PrevRadius, h.Radius, alpha), dt); break;
                }
                if (t.Arrow != null) Warn(t.Arrow, sim, at, cameraX);
            }
            _gone.Clear();
            foreach (var id in _toys.Keys) if (!_seen.Contains(id)) _gone.Add(id);
            foreach (var id in _gone)
            {
                var t = _toys[id];
                // Hit somebody, or was swept away by an Ultimate. Whatever leaves the screen or fades just goes.
                if (!t.Done && sim.Phase == GamePhase.Playing && Mathf.Abs(t.Last.x - cameraX) < sim.Tuning.HalfWidth && t.Body.Age < t.Body.Def.Life)
                {
                    if (t.Body.Kind == HazardKind.Marker || t.Body.Kind == HazardKind.InkWave) _effects.Splat(t.Last, InkBright, 6); else _effects.Bits(t.Last, Paper, 8, 4f);
                }
                Drop(t);
                _toys.Remove(id);
            }
        }

        private Toy Make(Hazard h)
        {
            var root = new GameObject(h.Kind + " " + h.Id).transform;
            root.SetParent(transform, false);
            var t = new Toy { Body = h, Root = root };
            if (h.Kind == HazardKind.InkWave)
            {
                var ring = StandIn.Needed(_art.inkRing, "InkRing") ? _art.playerRing : _art.inkRing;
                t.Low = new Sheet(root, "Ring", _art, ring.texture, ViewMap.MarkerOrder + 20, Color.white);
                t.High = new Sheet(root, "Ring Top", _art, ring.texture, ViewMap.MarkerOrder + 21, Color.white);
                t.Trail = Row(root, "Splash", _art.puff, Drops, InkBright);
                return t;
            }
            t.Shadow = Draw.Sprite(root, "Shadow", _art.shadow, _art.cutout, ViewMap.ShadowOrder, Shade);
            switch (h.Kind)
            {
                case HazardKind.Chalk:
                    t.Main = StandIn.Sprite(root, "Chalk", _art.chalk, _art, 0, Color.white);
                    t.Ring = StandIn.Needed(_art.landingRing, "LandingRing") ? Draw.Sprite(root, "Ring", _art.playerRing, _art.cutout, 0, new Color(0.92f, 0.25f, 0.22f)) : Draw.Sprite(root, "Ring", _art.landingRing, _art.cutout, 0, Color.white);
                    t.Closing = Draw.Sprite(root, "Closing Ring", t.Ring.sprite, _art.cutout, 0, t.Ring.color);
                    break;
                case HazardKind.PaperPlane:
                    t.Main = StandIn.Sprite(root, "PaperPlane", _art.paperPlane, _art, 0, Paper[1]);
                    t.Trail = Row(root, "Dash", _art.square, Dashes, Pencil);
                    t.Arrow = StandIn.Sprite(root, "Warning", _art.goArrow, _art, ViewMap.EffectOrder + 5, StageView.Crayons[1]);
                    break;
                default:
                    t.Main = StandIn.Sprite(root, "Marker", _art.marker, _art, 0, StageView.Crayons[4]);
                    t.Glint = Draw.Sprite(root, "Glint", _art.square, _art.cutout, 0, Color.white);
                    t.Trail = Row(root, "Streak", _art.square, 4, new Color(0.45f, 0.58f, 0.80f));
                    t.Arrow = StandIn.Sprite(root, "Warning", _art.goArrow, _art, ViewMap.EffectOrder + 5, StageView.Crayons[1]);
                    break;
            }
            return t;
        }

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
            var h = t.Body; var ground = sim.Stage.Terrain;
            t.Main.transform.SetPositionAndRotation(at, ViewMap.Upright * Quaternion.Euler(0, 0, age * 17f));
            Draw.Size(t.Main, 0.72f, 0.31f); // A little bigger than life, so it is easy to follow.
            t.Main.sortingOrder = ViewMap.Order(at.z) + 20;

            var floor = ground.Floor(at.x, at.z); var near = Mathf.Lerp(1f, 0.5f, Mathf.Clamp01((at.y - floor) / 4f));
            StandIn.Flat(t.Shadow, new Vector3(at.x, floor, at.z), 0.8f * near, 0.5f * near);
            t.Shadow.sortingOrder = ViewMap.OnFloor(ground, t.Shadow.transform.position, ViewMap.ShadowOrder);

            // The steady ring is as big as the splash. The other one shuts on it exactly when the chalk lands.
            var left = 1f - Mathf.Clamp01(age / h.Def.Life); var pulse = 1f + 0.05f * Mathf.Sin(age * 0.5f);
            var target = ViewMap.World(h.Target); float wide = h.Def.Half.X * 2.3f, deep = h.Def.Half.Z * 2.3f;
            StandIn.Flat(t.Ring, target, wide * pulse, deep * pulse);
            StandIn.Flat(t.Closing, target, wide * (1f + left * 1.3f), deep * (1f + left * 1.3f));
            Fade(t.Ring, 0.75f + 0.25f * Mathf.Sin(age * 0.5f)); Fade(t.Closing, 0.8f * (1f - left * 0.75f));
            t.Ring.sortingOrder = ViewMap.OnFloor(ground, target, ViewMap.MarkerOrder + 10);
            t.Closing.sortingOrder = t.Ring.sortingOrder + 1;
        }

        private void Plane(Toy t, GameSim sim, Vector3 at, float age)
        {
            var ground = sim.Stage.Terrain;
            var floor = ground.Floor(at.x, at.z);
            t.Main.transform.SetPositionAndRotation(at + Vector3.up * Bob(age), ViewMap.Upright * Quaternion.Euler(0, 0, Mathf.Cos(age * 0.11f) * 5f));
            Draw.Size(t.Main, 1.1f, 0.55f);
            t.Main.sortingOrder = ViewMap.Order(at.z);
            StandIn.Flat(t.Shadow, new Vector3(at.x, floor, at.z), 1.0f, 0.5f);
            t.Shadow.sortingOrder = ViewMap.OnFloor(ground, t.Shadow.transform.position, ViewMap.ShadowOrder);
            // The dashes stay where they were drawn while the plane flies on, like a pencil line in a comic.
            const float gap = 0.42f;
            var speed = Mathf.Max(0.1f, t.Body.Def.Speed) / 60f; var slip = Mathf.Repeat(at.x, gap);
            for (var i = 0; i < Dashes; i++)
            {
                var behind = 0.7f + (i + 1) * gap - slip;
                t.Trail[i].transform.SetPositionAndRotation(at + new Vector3(behind, Bob(age - behind / speed), 0f), ViewMap.Upright);
                Draw.Size(t.Trail[i], 0.24f, 0.05f);
                Fade(t.Trail[i], Mathf.Clamp01(1f - (behind - 0.7f) / (gap * Dashes)));
                t.Trail[i].sortingOrder = t.Main.sortingOrder - 1;
            }
        }

        private static float Bob(float age) => Mathf.Sin(age * 0.11f) * 0.09f;

        private void Marker(Toy t, Vector3 at, float age, float dt)
        {
            const float wide = 0.75f, tall = 1.9f, round = wide * Mathf.PI;
            var def = t.Body.Def; var rolled = age * def.Speed / 60f; var floor = at.y - def.Height;
            var foot = new Vector3(at.x, floor + Mathf.Abs(Mathf.Sin(rolled / round * Mathf.PI * 2f)) * 0.05f, at.z - def.Half.Z);
            var turn = Mathf.Sin(rolled / round * Mathf.PI * 2f) * 2.5f;
            StandIn.Up(t.Main, foot, wide, tall, turn);
            var order = t.Main.sortingOrder = ViewMap.BlockOrder(at.z + def.Half.Z); // Whoever jumps over it is drawn over it.
            // A shine that wanders over the top from right to left, again and again, makes it roll.
            var over = Mathf.Repeat(rolled / (round * 0.5f), 1f);
            t.Glint.transform.SetPositionAndRotation(t.Main.transform.position + ViewMap.Upright * new Vector3(Mathf.Cos(over * Mathf.PI) * wide * 0.4f, 0.12f, 0f), t.Main.transform.rotation);
            Draw.Size(t.Glint, 0.1f * Mathf.Sin(over * Mathf.PI) + 0.01f, 1.0f);
            Fade(t.Glint, 0.6f * Mathf.Sin(over * Mathf.PI)); t.Glint.sortingOrder = order + 1;
            StandIn.Flat(t.Shadow, new Vector3(at.x + 0.08f, floor, at.z), wide * 1.9f, def.Half.Z * 2.3f);
            for (var i = 0; i < t.Trail.Length; i++)
            {
                var length = 0.55f + 0.35f * Mathf.Sin(age * 0.4f + i * 2.1f);
                var z = at.z - def.Half.Z + (i + 0.5f) / t.Trail.Length * def.Half.Z * 2f;
                t.Trail[i].transform.SetPositionAndRotation(new Vector3(at.x + 0.6f + length * 0.5f, floor + 0.25f, z), ViewMap.Upright);
                Draw.Size(t.Trail[i], length, 0.05f);
                Fade(t.Trail[i], 0.7f); t.Trail[i].sortingOrder = order - 1;
            }
            if (dt <= 0f || (t.Dust -= dt) > 0f) return;
            t.Dust = 0.12f;
            _effects.Dust(new Vector3(at.x + 0.4f, floor, at.z + Random.Range(-1f, 1f) * def.Half.Z), 1.2f, 1);
        }

        private void Ink(Toy t, Vector3 at, float age, float radius, float dt)
        {
            const float line = 0.88f; // How far out in the picture its ring is.
            var def = t.Body.Def; var fade = Mathf.Clamp01((def.Life - age) / 22f);
            var size = Mathf.Max(0.05f, radius) / line;
            Lay(t.Low, at + Vector3.up * 0.02f, size); Lay(t.High, at + Vector3.up * (def.Half.Y * 0.32f), size);
            t.Low.Paint(new Color(0.55f, 0.45f, 0.62f, 0.95f * fade)); t.High.Paint(new Color(1f, 1f, 1f, fade));
            for (var i = 0; i < Drops; i++)
            {
                var a = Mathf.PI * (1f + (i + 0.5f) / Drops + 0.02f * Mathf.Sin(age * 0.3f + i * 2f));
                var spot = at + new Vector3(Mathf.Cos(a) * radius, 0f, Mathf.Sin(a) * radius); var r = t.Trail[i];
                r.enabled = spot.z > StageView.FrontEdge && fade > 0f;
                if (!r.enabled) continue;
                var jump = Mathf.Abs(Mathf.Sin(age * 0.22f + i * 1.9f)); var big = Mathf.Lerp(0.4f, 0.65f, jump);
                r.transform.SetPositionAndRotation(spot + Vector3.up * (0.1f + jump * def.Half.Y * 0.6f), ViewMap.Upright * Quaternion.Euler(0, 0, i * 40f));
                Draw.Size(r, big, big * 0.8f);
                r.color = Color.Lerp(InkDark, InkBright, jump); Fade(r, fade);
                r.sortingOrder = ViewMap.Order(spot.z);
            }
            if (dt <= 0f || (t.Dust -= dt) > 0f || fade < 0.5f) return;
            t.Dust = 0.09f;
            var side = Random.Range(Mathf.PI, Mathf.PI * 2f); var drip = at + new Vector3(Mathf.Cos(side) * radius, 0.4f, Mathf.Sin(side) * radius);
            if (drip.z > StageView.FrontEdge) _effects.Sparkles(drip, 1, InkBright);
        }

        /// <summary>Puts the ring on the floor and cuts it off where the floor ends, so it never climbs the wall or hangs in the air.</summary>
        private static void Lay(Sheet s, Vector3 middle, float size)
        {
            float near = Mathf.Min(Mathf.Max(middle.z - size, StageView.FrontEdge), middle.z), far = Mathf.Max(Mathf.Min(middle.z + size, StageView.BackWall), middle.z);
            float left = middle.x - size, right = middle.x + size;
            s.Place(new Vector3(left, middle.y, near), new Vector3(right, middle.y, near), new Vector3(right, middle.y, far), new Vector3(left, middle.y, far));
            s.Cut(0f, 0.5f + (near - middle.z) / (size * 2f), 1f, 0.5f + (far - middle.z) / (size * 2f));
        }

        /// <summary>A blinking arrow at the right edge, at the depth it will come in, until it can be seen itself.</summary>
        private static void Warn(SpriteRenderer arrow, GameSim sim, Vector3 at, float cameraX)
        {
            var edge = cameraX + sim.Tuning.HalfWidth;
            arrow.enabled = at.x > edge + 0.2f && Mathf.Repeat(Time.time * 5f, 1f) < 0.65f;
            if (!arrow.enabled) return;
            var push = Mathf.Repeat(Time.time * 5f, 1f) * 0.25f; var x = edge - 0.75f;
            arrow.transform.SetPositionAndRotation(new Vector3(x - push, sim.Stage.Terrain.Floor(x, at.z) + 0.6f, at.z), ViewMap.Upright);
            arrow.flipX = true;
            Draw.Size(arrow, 1.15f, 0.65f);
        }
    }
}
