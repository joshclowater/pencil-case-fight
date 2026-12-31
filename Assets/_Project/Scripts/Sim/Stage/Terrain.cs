using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    /// <summary>One solid thing on the stage and whether it is still there.</summary>
    public sealed class Block
    {
        public readonly int Index;
        public readonly BlockDef Def;
        public int HitsLeft;
        public bool Broken => Def.Hits > 0 && HitsLeft <= 0;
        public Block(int index, BlockDef def) { Index = index; Def = def; HitsLeft = def.Hits; }

        public bool Covers(float x, float z) => x >= Def.X0 && x <= Def.X1 && z >= Def.Z0 && z <= Def.Z1;
        public float Top(float x) =>
            Def.X1 - Def.X0 < 0.001f ? Def.Top1 : Def.Top0 + (Def.Top1 - Def.Top0) * MathS.Clamp((x - Def.X0) / (Def.X1 - Def.X0), 0f, 1f);
    }

    /// <summary>
    /// How high the floor is everywhere. There is exactly one height for every spot, the top of whatever stands there,
    /// so nobody can ever fall into a hole, get stuck underneath something or land on nothing.
    /// </summary>
    public sealed class Terrain
    {
        private readonly GroundPoint[] _ground;
        private readonly float _depth;
        public readonly Block[] Blocks;

        /// <summary>Without a stage it is a flat, empty floor.</summary>
        public Terrain(StageDef stage, float depth)
        {
            _ground = stage?.Ground ?? new GroundPoint[0];
            _depth = depth;
            var blocks = stage?.Blocks ?? new BlockDef[0];
            Blocks = new Block[blocks.Length];
            for (var i = 0; i < blocks.Length; i++) Blocks[i] = new Block(i, blocks[i]);
        }

        public bool Flat => _ground.Length == 0;

        /// <summary>The floor without anything standing on it.</summary>
        public float Base(float x)
        {
            if (Flat) return 0f;
            Find(x, out var a, out var b, out var t);
            return a.Y + (b.Y - a.Y) * t;
        }

        /// <summary>The front edge of the belt, closest to the player.</summary>
        public float ZMin(float x)
        {
            if (Flat) return 0f;
            Find(x, out var a, out var b, out var t);
            return a.ZMin + (b.ZMin - a.ZMin) * t;
        }

        /// <summary>The back edge of the belt.</summary>
        public float ZMax(float x)
        {
            if (Flat) return _depth;
            Find(x, out var a, out var b, out var t);
            return a.ZMax + (b.ZMax - a.ZMax) * t;
        }

        /// <summary>Halfway between the front and the back.</summary>
        public float Middle(float x) => (ZMin(x) + ZMax(x)) * 0.5f;

        /// <summary>The space a block takes up, for hitting it.</summary>
        public Box BoxOf(Block b)
        {
            var x = (b.Def.X0 + b.Def.X1) * 0.5f; var low = Base(x); var top = Math.Max(b.Def.Top0, b.Def.Top1);
            return new Box(new Vec3(x, (low + top) * 0.5f, (b.Def.Z0 + b.Def.Z1) * 0.5f), new Vec3((b.Def.X1 - b.Def.X0) * 0.5f, (top - low) * 0.5f, (b.Def.Z1 - b.Def.Z0) * 0.5f));
        }

        /// <summary>
        /// The highest upright side between two spots, or minus infinity: blocks and steps, but not ramps, which are walked up.
        /// Away says which way leads out of it, as seen from x.
        /// </summary>
        public float Wall(float x, float reach, float z, out int away)
        {
            float from = Math.Min(x, x + reach), to = Math.Max(x, x + reach), top = float.NegativeInfinity; away = 0;
            foreach (var b in Blocks)
            {
                if (b.Broken || b.Def.Top0 != b.Def.Top1 || z < b.Def.Z0 || z > b.Def.Z1 || to <= b.Def.X0 || from >= b.Def.X1 || b.Def.Top0 <= top) continue;
                var side = x < (b.Def.X0 + b.Def.X1) * 0.5f ? -1 : 1;
                // A ramp that leads up to it leaves no side to bump into.
                if (Floor(side < 0 ? b.Def.X0 - 0.05f : b.Def.X1 + 0.05f, z) > b.Def.Top0 - 0.1f) continue;
                top = b.Def.Top0; away = side;
            }
            for (var i = 1; i < _ground.Length; i++)
            {
                GroundPoint a = _ground[i - 1], b = _ground[i];
                if (a.X != b.X || a.Y == b.Y || a.X <= from || a.X >= to) continue;
                var side = b.Y > a.Y ? -1 : 1; // The low side is the way out.
                if ((x - a.X) * side < 0f || Math.Max(a.Y, b.Y) <= top) continue; // Already up on it.
                top = Math.Max(a.Y, b.Y); away = side;
            }
            return top;
        }

        /// <summary>Every X between two others where the floor may step or bend.</summary>
        public void Edges(float from, float to, float z, List<float> into)
        {
            into.Clear();
            foreach (var g in _ground) if (g.X > from && g.X < to) into.Add(g.X);
            foreach (var b in Blocks)
            {
                if (b.Broken || z < b.Def.Z0 || z > b.Def.Z1) continue;
                if (b.Def.X0 > from && b.Def.X0 < to) into.Add(b.Def.X0);
                if (b.Def.X1 > from && b.Def.X1 < to) into.Add(b.Def.X1);
            }
        }

        /// <summary>Where feet end up here: the top of the highest thing.</summary>
        public float Floor(float x, float z)
        {
            var y = Base(x);
            foreach (var b in Blocks) if (!b.Broken && b.Covers(x, z)) y = Math.Max(y, b.Top(x));
            return y;
        }

        /// <summary>How high the camera should ride: the floor around it, averaged so that steps and slides never make it jump.</summary>
        public float CameraHeight(float cameraX)
        {
            if (Flat) return 0f;
            const float reach = 5f;
            float from = cameraX - reach, to = cameraX + reach, sum = 0f;
            // The exact average, one stretch at a time. Taking samples would jerk whenever one of them crosses a step.
            for (var i = 0; i <= _ground.Length; i++)
            {
                var a = i == 0 ? from : Math.Max(from, _ground[i - 1].X);
                var b = i == _ground.Length ? to : Math.Min(to, _ground[i].X);
                if (b <= a) continue;
                sum += (b - a) * (Along(i, a) + Along(i, b)) * 0.5f;
            }
            return sum / (to - from);
        }

        /// <summary>Height on the stretch that ends at a point, without looking at the ones next to it.</summary>
        private float Along(int end, float x)
        {
            if (end == 0) return _ground[0].Y;
            if (end == _ground.Length) return _ground[end - 1].Y;
            GroundPoint a = _ground[end - 1], b = _ground[end];
            return a.Y + (b.Y - a.Y) * (x - a.X) / (b.X - a.X);
        }

        private void Find(float x, out GroundPoint a, out GroundPoint b, out float t)
        {
            var last = _ground.Length - 1;
            if (x <= _ground[0].X) { a = b = _ground[0]; t = 0f; return; }
            if (x >= _ground[last].X) { a = b = _ground[last]; t = 0f; return; }
            var i = 1;
            while (_ground[i].X <= x) i++; // Past a step, not before it.
            a = _ground[i - 1]; b = _ground[i];
            t = (x - a.X) / (b.X - a.X);
        }
    }
}
