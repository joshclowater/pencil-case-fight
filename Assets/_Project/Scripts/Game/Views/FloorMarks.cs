using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// Warnings that are not a red box: the spot somebody dives at, how far a pull reaches and whom it has got, and where a blast
    /// starts. Everything is read off the move itself, so what is drawn always fits the rules.
    /// </summary>
    public sealed class FloorMarks
    {
        private const int Rings = 3, Dashes = 9, Lines = GameSim.MaxPlayers * 2;
        /// <summary>A pull never drags anybody closer than this, so its rings stop there too.</summary>
        private const float Near = 0.9f;
        private static readonly Color Red = new Color(0.92f, 0.25f, 0.22f), Gold = new Color(1f, 0.70f, 0.16f);

        private readonly SpriteRenderer _edge;
        private readonly SpriteRenderer[] _rings = new SpriteRenderer[Rings];
        private readonly SpriteRenderer[] _dashes = new SpriteRenderer[0], _lines = new SpriteRenderer[0];
        private Vec3 _start;
        private bool _shown;

        /// <summary>Null for everybody whose moves need none of this.</summary>
        public static FloorMarks For(Transform parent, ArtSet art, EnemyDef def)
        {
            bool dives = def.Hover > 0f, pulls = false, blasts = false;
            foreach (var m in def.Moves) { pulls |= m.PullSpeed > 0f; blasts |= m.ThrowGap > 0 && !m.ThrowOnly; } // What is only thrown marks its own spot.
            return dives || pulls || blasts ? new FloorMarks(parent, art, dives, pulls) : null;
        }

        private FloorMarks(Transform parent, ArtSet art, bool dives, bool pulls)
        {
            var ring = dives && art.landingRing != null ? art.landingRing : art.playerRing;
            var tone = ring == art.playerRing ? Red : Color.white;
            _edge = Draw.Sprite(parent, "Mark", ring, art.cutout, 0, tone);
            for (var i = 0; i < Rings; i++) _rings[i] = Draw.Sprite(parent, "Mark Ring", ring, art.cutout, 0, tone);
            if (dives) _dashes = Row(parent, "Mark Dash", art.crayonStroke != null ? art.crayonStroke : art.square, Dashes, art, Red);
            if (pulls) _lines = Row(parent, "Pull Line", art.magnetArc != null ? art.magnetArc : art.square, Lines, art, art.magnetArc != null ? Color.white : Red);
            Hide();
        }

        private static SpriteRenderer[] Row(Transform parent, string name, Sprite sprite, int many, ArtSet art, Color color)
        {
            var row = new SpriteRenderer[many];
            for (var i = 0; i < many; i++) row[i] = Draw.Sprite(parent, name, sprite, art.cutout, 0, color);
            return row;
        }

        private void Hide()
        {
            _edge.enabled = false; _shown = false;
            foreach (var r in _rings) r.enabled = false;
            foreach (var r in _dashes) r.enabled = false;
            foreach (var r in _lines) r.enabled = false;
        }

        /// <summary>At is where it is drawn right now, and floor the height of the ground below it. Sim may be null.</summary>
        public void Render(Fighter f, GameSim sim, Vector3 at, float floor)
        {
            if (_shown) Hide();
            if (f.State != FighterState.Attack || f.Move == null) return;
            _shown = true;
            if (f.Def.Hover > 0f) Dive(f, sim, floor);
            else if (f.Move.PullSpeed > 0f) Pull(f, sim, new Vector3(at.x, floor, at.z));
            else if (f.Move.ThrowGap > 0 && !f.Move.ThrowOnly) Blast(f, sim, new Vector3(at.x, floor, at.z));
        }

        /// <summary>The steady ring is the spot, and the other one shuts on it just when the dive gets there. Dashes show the way in and out.</summary>
        private void Dive(Fighter f, GameSim sim, float floor)
        {
            var h = f.Move.Hits[0]; var middle = (h.From + h.To) * 0.5f;
            if (f.MoveTime < h.From) _start = f.Pos;
            if (f.MoveTime >= h.To) return;
            var spot = ViewMap.World(f.Aim); var left = 1f - Mathf.Clamp01(f.MoveTime / middle); var gone = Mathf.Clamp01((f.MoveTime - middle) / 6f);
            float wide = h.Half.X * 2.7f, deep = h.Half.Z * 2.7f, pulse = 1f + 0.05f * Mathf.Sin(f.MoveTime * 0.5f);
            if (gone < 1f)
            {
                Flat(_edge, sim, spot, wide * pulse, deep * pulse, (0.8f + 0.2f * Mathf.Sin(f.MoveTime * 0.5f)) * (1f - gone));
                Flat(_rings[0], sim, spot, wide * (1f + left * 1.3f), deep * (1f + left * 1.3f), 0.8f * (1f - left * 0.75f) * (1f - gone));
            }
            // As far past the mark as it starts before it.
            var from = ViewMap.World(_start); var way = new Vector3(spot.x - from.x, 0f, spot.z - from.z) * 2f;
            var ready = Mathf.Clamp01(f.MoveTime / (h.From * 0.7f)); var flown = (f.MoveTime - h.From) / (h.To - h.From);
            var turn = Quaternion.Euler(0f, -Mathf.Atan2(way.z, way.x) * Mathf.Rad2Deg, 0f) * ViewMap.Flat;
            for (var i = 0; i < _dashes.Length; i++)
            {
                var t = (i + 0.5f) / _dashes.Length;
                if (t > ready || t < flown || Mathf.Abs(t - 0.5f) * way.magnitude < wide * 0.55f) continue; // Not inside the ring.
                var p = from + way * t; p.y = sim != null ? sim.Stage.Terrain.Floor(p.x, p.z) : floor;
                Flat(_dashes[i], sim, p, way.magnitude / _dashes.Length * 0.62f, 0.17f, 0.75f);
                _dashes[i].transform.rotation = turn;
            }
        }

        /// <summary>A still ring as wide as the pull reaches, rings that run inwards while it pulls, and lines to everybody it has got.</summary>
        private void Pull(Fighter f, GameSim sim, Vector3 at)
        {
            var m = f.Move; var t = f.MoveTime;
            if (t >= m.PullTo) return;
            var ready = Mathf.Clamp01(t / m.PullFrom);
            Flat(_edge, sim, at, m.PullRange * 2f * ready, m.PullRange * 2f * ready, 0.3f + 0.25f * ready);
            if (!m.Pulls(t)) return;
            for (var i = 0; i < Rings; i++)
            {
                var run = Mathf.Repeat((t - m.PullFrom) / 26f + i / (float)Rings, 1f); var wide = Mathf.Lerp(m.PullRange, Near * 0.6f, run) * 2f;
                Flat(_rings[i], sim, at, wide, wide, 0.6f * Mathf.Sin(run * Mathf.PI));
                _rings[i].transform.rotation = Quaternion.Euler(0f, 75f + i * 120f, 0f) * ViewMap.Flat; // Or their crayon strokes would all end in the same place.
            }
            if (sim == null) return;
            for (var i = 0; i < sim.Slots.Length; i++)
            {
                // The same heroes that Motor.Drag moves. It leans back while it pulls, so its poles are right above its spot.
                var s = sim.Slots[i]; var v = s.Body; var to = ViewMap.World(v.Pos); var far = new Vector2(to.x - at.x, to.z - at.z).magnitude;
                if (!s.Standing || sim.IsAway(v) || !v.CanBeHit || v.State == FighterState.Block || v.State == FighterState.Dodge || v.State == FighterState.Launched) continue;
                if (far > m.PullRange || Mathf.Abs(v.Pos.Y - f.Pos.Y) > 1.5f) continue;
                var poles = at + new Vector3((v.Pos.X < f.Pos.X ? -1f : 1f) * 0.05f, 0.65f, 0f); to += Vector3.up * v.BodyHalf.Y;
                for (var k = 0; k < 2; k++) Line(_lines[i * 2 + k], poles, to, k == 0 ? 1f : -1f, 0.6f + 0.25f * Mathf.Sin(t * 0.7f + k * 2.2f));
            }
        }

        /// <summary>A bowed line across the picture from one place to the other.</summary>
        private static void Line(SpriteRenderer r, Vector3 from, Vector3 to, float bow, float strength)
        {
            var way = to - from; var seen = new Vector2(way.x, ViewMap.Screen(way.y, way.z)); var length = seen.magnitude;
            if (length < 0.35f) return;
            var turn = ViewMap.Upright * Quaternion.Euler(0f, 0f, Mathf.Atan2(seen.y, seen.x) * Mathf.Rad2Deg); var high = Mathf.Min(0.55f, length * 0.3f);
            r.enabled = true; r.sortingOrder = ViewMap.Order(Mathf.Min(from.z, to.z)) + 12;
            r.transform.SetPositionAndRotation((from + to) * 0.5f + turn * Vector3.up * (high * 0.5f * bow), turn);
            Draw.Size(r, length, high);
            r.transform.localScale = Vector3.Scale(r.transform.localScale, new Vector3(1f, bow, 1f));
            Fade(r, strength);
        }

        /// <summary>A ring swells up at its feet before each blast, as a hint of what is about to run outwards from there.</summary>
        private void Blast(Fighter f, GameSim sim, Vector3 at)
        {
            var m = f.Move; var first = m.Hits[0].From;
            for (var i = 0; i < m.ThrowCount; i++)
            {
                var due = first + i * m.ThrowGap; var ready = Mathf.Clamp01(1f - (due - f.MoveTime) / 28f);
                if (ready <= 0f || f.MoveTime >= due) continue;
                _edge.color = Gold;
                var wide = Mathf.Lerp(0.8f, f.BodyHalf.X * 3.4f, ready * ready) * (1f + 0.04f * Mathf.Sin(f.MoveTime * 1.6f) * ready);
                Flat(_edge, sim, at, wide, wide * 0.8f, 0.9f * ready);
            }
        }

        private static void Flat(SpriteRenderer r, GameSim sim, Vector3 middle, float wide, float deep, float strength)
        {
            r.enabled = true;
            StandIn.Flat(r, middle, wide, deep);
            r.sortingOrder = sim != null ? ViewMap.OnFloor(sim.Stage.Terrain, middle, ViewMap.MarkerOrder + 10) : ViewMap.MarkerOrder + 10;
            Fade(r, strength);
        }

        private static void Fade(SpriteRenderer r, float a) { var c = r.color; c.a = Mathf.Clamp01(a); r.color = c; }
    }
}
