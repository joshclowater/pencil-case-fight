using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Bends one drawing with a handful of joints. Works in picture units with Y up, feet at zero.</summary>
    public sealed class PuppetMesh
    {
        private const float CellPixels = 9f; // Small enough that gaps between parts hold whole cells, so only empty space stretches.
        private struct Shape { public Vector3[] Rest; public Vector2[] Uv; public int[] Triangles; public float[] Weights; }
        private static readonly Dictionary<Bone[], Shape> Cache = new Dictionary<Bone[], Shape>();

        private readonly Bone[] _bones;
        private readonly Shape _shape;
        private readonly Vector3[] _points;
        private readonly Matrix4x4[] _pose;
        private readonly float[] _angle, _speed, _stretch;
        private readonly Vector2[] _pivots;

        public readonly Mesh Mesh = new Mesh();
        public readonly float[] Target;
        public readonly float[] Stretch;
        /// <summary>Above zero, the joint goes straight for its target at this rate. A springy strike would land after the hit.</summary>
        public readonly float[] Drive;
        /// <summary>For a separate part: its width from 1 to -1 as it swings round, and how far it slides, in pixels.</summary>
        public float Width = 1f;
        public Vector2 Slide;
        private float _width = 1f;
        private Vector2 _slide;

        /// <summary>A part is a cut-out: its first bone carries all of it, and only the area around its bones gets a mesh.</summary>
        public PuppetMesh(Texture2D texture, Bone[] bones, bool part = false)
        {
            _bones = bones;
            if (!Cache.TryGetValue(bones, out _shape) || _shape.Weights.Length != _shape.Rest.Length * bones.Length)
                Cache[bones] = _shape = Build(texture, bones, part);
            var n = bones.Length;
            _points = (Vector3[])_shape.Rest.Clone();
            _pose = new Matrix4x4[n]; _angle = new float[n]; _speed = new float[n]; _stretch = new float[n];
            Target = new float[n]; Stretch = new float[n]; Drive = new float[n]; _pivots = new Vector2[n];
            for (var i = 0; i < n; i++) { _pivots[i] = Flip(texture, bones[i].pivot); _stretch[i] = Stretch[i] = 1f; }
            Mesh.MarkDynamic();
            Mesh.vertices = _points; Mesh.uv = _shape.Uv; Mesh.triangles = _shape.Triangles;
            // Generous fixed bounds: limbs swing outside the picture.
            Mesh.bounds = new Bounds(new Vector3(0, texture.height * 0.5f, 0), Vector3.one * texture.width * 4f);
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearCache() => Cache.Clear();

        /// <summary>Moves each joint toward its target like a spring, so poses flow and tails follow through.</summary>
        public void Step(float dt)
        {
            if (dt <= 0f) return;
            var steps = Mathf.Clamp(Mathf.CeilToInt(dt / 0.008f), 1, 12);
            var h = Mathf.Min(dt, 0.1f) / steps;
            for (var s = 0; s < steps; s++)
            for (var i = 0; i < Target.Length; i++)
            {
                _stretch[i] = Mathf.Lerp(_stretch[i], Stretch[i], 1f - Mathf.Exp(-Mathf.Max(30f, Drive[i]) * h));
                if (Drive[i] > 0f) { _angle[i] = Mathf.Lerp(_angle[i], Target[i], 1f - Mathf.Exp(-Drive[i] * h)); _speed[i] = 0f; continue; }
                var loose = _bones[i].role == BoneRole.Tail || _bones[i].role == BoneRole.TailTip;
                var stiff = loose ? 260f : 1100f; var damp = loose ? 17f : 50f;
                _speed[i] += ((Target[i] - _angle[i]) * stiff - _speed[i] * damp) * h;
                _angle[i] += _speed[i] * h;
            }
            var turn = 1f - Mathf.Exp(-60f * Mathf.Min(dt, 0.1f));
            _width = Mathf.Lerp(_width, Width, turn); _slide = Vector2.Lerp(_slide, Slide, turn);
            Bend();
        }

        private void Bend()
        {
            var n = Target.Length;
            for (var i = 0; i < n; i++)
            {
                var p = _pivots[i];
                var local = Matrix4x4.TRS(p, Quaternion.Euler(0, 0, _angle[i]), new Vector3(_stretch[i], _stretch[i], 1f)) * Matrix4x4.Translate(-p);
                var parent = _bones[i].parent;
                _pose[i] = parent >= 0 && parent < i ? _pose[parent] * local : local;
                if (i == 0 && (_width < 0.999f || _slide != Vector2.zero))
                    _pose[0] = Matrix4x4.Translate(new Vector3(p.x + _slide.x, _slide.y)) * Matrix4x4.Scale(new Vector3(_width, 1f, 1f)) * Matrix4x4.Translate(new Vector3(-p.x, 0f)) * _pose[0];
            }
            var w = _shape.Weights;
            for (var v = 0; v < _points.Length; v++)
            {
                var rest = _shape.Rest[v]; var moved = rest;
                for (var b = 0; b < n; b++)
                {
                    var k = w[v * n + b];
                    if (k > 0.001f) moved += (_pose[b].MultiplyPoint3x4(rest) - rest) * k;
                }
                _points[v] = moved;
            }
            Mesh.vertices = _points;
        }

        private static Vector2 Flip(Texture2D texture, Vector2 px) => new Vector2(px.x - texture.width * 0.5f, texture.height - px.y);

        private static Shape Build(Texture2D texture, Bone[] bones, bool part)
        {
            float w = texture.width, h = texture.height;
            var box = new Rect(0, 0, w, h);
            if (part)
            {
                Vector2 min = bones[0].area[0], max = min;
                foreach (var b in bones) foreach (var c in b.area) { min = Vector2.Min(min, c); max = Vector2.Max(max, c); }
                box = Rect.MinMaxRect(Mathf.Max(0, min.x), Mathf.Max(0, min.y), Mathf.Min(w, max.x), Mathf.Min(h, max.y));
            }
            int nx = Mathf.CeilToInt(box.width / CellPixels), ny = Mathf.CeilToInt(box.height / CellPixels);
            if (bones.Length == 0) nx = ny = 1;
            var s = new Shape { Rest = new Vector3[(nx + 1) * (ny + 1)], Uv = new Vector2[(nx + 1) * (ny + 1)], Triangles = new int[nx * ny * 6] };
            s.Weights = new float[s.Rest.Length * bones.Length];
            for (var y = 0; y <= ny; y++)
            for (var x = 0; x <= nx; x++)
            {
                var i = y * (nx + 1) + x; var px = new Vector2(box.x + box.width * x / nx, box.yMax - box.height * y / ny);
                s.Uv[i] = new Vector2(px.x / w, 1f - px.y / h);
                s.Rest[i] = Flip(texture, px);
                Weigh(bones, px, s.Weights, i * bones.Length, part);
            }
            var t = 0;
            for (var y = 0; y < ny; y++)
            for (var x = 0; x < nx; x++)
            {
                var i = y * (nx + 1) + x;
                s.Triangles[t++] = i; s.Triangles[t++] = i + nx + 1; s.Triangles[t++] = i + 1;
                s.Triangles[t++] = i + 1; s.Triangles[t++] = i + nx + 1; s.Triangles[t++] = i + nx + 2;
            }
            return s;
        }

        private static void Weigh(Bone[] bones, Vector2 p, float[] weights, int at, bool part)
        {
            for (var b = 0; b < bones.Length; b++)
            {
                if (part && b == 0) { weights[at] = 1f; continue; }
                var bone = bones[b];
                var outside = Distance(bone.area, p);
                var k = 1f - Mathf.Clamp01(outside / 6f);
                if (k <= 0f) continue;
                var middle = Vector2.zero;
                foreach (var c in bone.area) middle += c;
                middle /= bone.area.Length;
                var along = Vector2.Dot(p - bone.pivot, (middle - bone.pivot).normalized);
                k *= Mathf.SmoothStep(0f, 1f, (along + bone.soft * 0.35f) / Mathf.Max(1f, bone.soft));
                // Later bones take over from earlier ones where they overlap.
                for (var e = 0; e < b; e++) weights[at + e] *= 1f - k;
                weights[at + b] = k;
            }
        }

        /// <summary>0 inside the outline, otherwise how far outside.</summary>
        private static float Distance(Vector2[] poly, Vector2 p)
        {
            var inside = false; var best = float.MaxValue;
            for (int i = 0, j = poly.Length - 1; i < poly.Length; j = i++)
            {
                Vector2 a = poly[i], b = poly[j];
                if (a.y > p.y != b.y > p.y && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) inside = !inside;
                var ab = b - a;
                var t = Mathf.Clamp01(Vector2.Dot(p - a, ab) / Mathf.Max(0.001f, ab.sqrMagnitude));
                best = Mathf.Min(best, (a + ab * t - p).sqrMagnitude);
            }
            return inside ? 0f : Mathf.Sqrt(best);
        }
    }
}
