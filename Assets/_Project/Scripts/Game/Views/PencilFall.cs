using System.Collections.Generic;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// A pencil that is let go above a desk. It is a stiff rod: whichever end comes down first is thrown back up, which whips the other
    /// one down, so it rattles from end to end, a little less every time, and then rolls until it lies on one of its six sides.
    /// Worked out once, when the scene begins, and then only looked up.
    /// </summary>
    public sealed class PencilFall
    {
        public struct Moment { public Vector3 Tip, Way; public float Roll; }

        /// <summary>When an end hits the wood, in seconds after it was let go, and how hard, from 0 to 1.</summary>
        public readonly List<(float at, float hard)> Hits = new List<(float, float)>();
        private const float Step = 1f / 1920f, Gravity = 75f, Cone = 0.22f;
        private const int Keep = 16;
        private readonly List<Moment> _way = new List<Moment>();
        private readonly float _high;

        /// <summary>How long it takes until nothing moves any more.</summary>
        public float Seconds => (_way.Count - 1) * Step * Keep;
        public Moment End => _way[_way.Count - 1];

        /// <summary>Way points from the tip to the rubber. Flat is the distance from its axis to one of its sides, drift how the hand sent it off.</summary>
        public PencilFall(Vector3 tip, Vector3 way, float length, float flat, float floor, Vector2 drift)
        {
            _high = floor + flat;
            float half = length * 0.5f, inertia = length * length / 12f, edge = flat / Mathf.Cos(Mathf.PI / 6f);
            var middle = tip + way * half; float up = 0f, tilt = Mathf.Asin(way.y), spin = -1.2f, yaw = Mathf.Atan2(way.z, way.x), turn = 0f, roll = 0f, rolls = 0f, still = 0f;
            // Along the pencil: the lead, where the cone begins, and the rubber, each with its distance from the axis.
            var at = new[] { -half, -half + Cone, half }; var thick = new[] { 0.008f, flat, flat };
            for (var n = 0; n < 1920 * 4; n++)
            {
                if (n % Keep == 0) _way.Add(new Moment { Tip = middle - Ahead(tilt, yaw) * half, Way = Ahead(tilt, yaw), Roll = roll });
                up -= Gravity * Step; middle.y += up * Step; tilt += spin * Step;
                var touching = false;
                for (var i = 0; i < 3; i++)
                {
                    var arm = at[i] * Mathf.Cos(tilt); var low = middle.y + at[i] * Mathf.Sin(tilt) - thick[i] * Mathf.Cos(tilt) - floor;
                    if (low > 0f) continue;
                    touching = true; middle.y -= low; var speed = up + spin * arm;
                    if (speed >= 0f) continue;
                    var hard = -speed; var push = (1f + (hard > 1.1f ? 0.60f : 0f)) * hard / (1f + arm * arm / inertia);
                    up += push; spin += push * arm / inertia;
                    if (hard < 1.1f) continue;
                    if (Hits.Count == 0 || n * Step - Hits[Hits.Count - 1].at > 0.025f) Hits.Add((n * Step, Mathf.Clamp01(hard / 22f)));
                    // Wood on wood: it slows down, is knocked a little round, and starts to roll.
                    drift.x *= 0.82f; turn += Mathf.Sign(arm) * hard * 0.012f; rolls += (drift.y / flat * Mathf.Rad2Deg - rolls) * 0.35f;
                }
                middle.x += drift.x * Step; middle.z += drift.y * Step; yaw += turn * Step; roll += rolls * Step;
                if (!touching) { still = 0f; continue; }
                still += Step; turn *= 1f - 6f * Step; drift.x *= 1f - 7f * Step;
                if (still < 0.02f) continue;
                drift.y = Mathf.MoveTowards(drift.y, 0f, 1.5f * Step); rolls = drift.y / flat * Mathf.Rad2Deg;
                if (drift.y == 0f && Mathf.Abs(up) < 0.2f && Mathf.Abs(spin) < 0.2f) break;
            }
            // It comes to rest on a side and not on an edge, and while it rolls it goes over the edges.
            var last = _way[_way.Count - 1]; var sides = Mathf.Max(1f, Mathf.Round(Mathf.Abs(last.Roll) / 60f)) * 60f; var k = Mathf.Abs(last.Roll) < 1f ? 1f : sides / Mathf.Abs(last.Roll);
            for (var i = 0; i < _way.Count; i++)
            {
                var m = _way[i]; m.Roll *= k;
                if (i * Step * Keep > (Hits.Count > 0 ? Hits[Hits.Count - 1].at : 0f)) m.Tip.y += LiftOver(m.Roll, edge, flat);
                _way[i] = m;
            }
            last = _way[_way.Count - 1]; last.Way = new Vector3(last.Way.x, 0f, last.Way.z).normalized; last.Tip.y = _high; _way[_way.Count - 1] = last;
        }

        private static float LiftOver(float roll, float edge, float flat) => edge * Mathf.Cos((Mathf.Repeat(Mathf.Abs(roll), 60f) - 30f) * Mathf.Deg2Rad) - flat;
        private static Vector3 Ahead(float tilt, float yaw) => new Vector3(Mathf.Cos(tilt) * Mathf.Cos(yaw), Mathf.Sin(tilt), Mathf.Cos(tilt) * Mathf.Sin(yaw));

        public Moment At(float seconds)
        {
            var f = Mathf.Clamp(seconds / (Step * Keep), 0f, _way.Count - 1); var i = Mathf.Min((int)f, _way.Count - 1); if (i == _way.Count - 1) return End;
            var a = _way[i]; var b = _way[i + 1]; f -= i;
            return new Moment { Tip = Vector3.Lerp(a.Tip, b.Tip, f), Way = Vector3.Slerp(a.Way, b.Way, f), Roll = Mathf.Lerp(a.Roll, b.Roll, f) };
        }
    }
}
