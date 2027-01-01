using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>Bends one drawing with a handful of joints. Works in picture units with Y up, feet at zero.</summary>
    public sealed class PuppetMesh
    {
        private const float CellPixels = 9f; // Small enough that gaps between parts hold whole cells, so only empty space stretches.
        private const int Links = 24;
        /// <summary>The mesh is this many pixels larger than the drawing on every side, so that the paper rim has somewhere to go.</summary>
        public const float Margin = 27f;

        private struct Shape
        {
            public Vector3[] Rest; public Vector2[] Uv; public int[] Triangles; public float[] Weights, RimWeights;
            // Only for a part with a line: where each point sits along it (in links), beside it, and past its ends.
            public Vector3[] Beside; public float[] Turn; public Vector2 Root; public float Link;
        }
        private static readonly Dictionary<Bone[], Shape> Cache = new Dictionary<Bone[], Shape>();

        private readonly Bone[] _bones;
        private readonly Shape _shape;
        private readonly Vector3[] _points, _rimPoints;
        private readonly Matrix4x4[] _pose;
        private readonly float[] _angle, _speed, _stretch;
        private readonly Vector2[] _pivots;
        private readonly Vector2 _canvas;
        private readonly Vector2[] _line, _normal;

        public readonly Mesh Mesh = new Mesh();
        /// <summary>
        /// The same shape for the paper rim. The rim lies outside the part that a joint moves, so there it follows the joint
        /// from further away; otherwise bits of it would stay behind. What that does to its inside is hidden by the drawing.
        /// </summary>
        public readonly Mesh RimMesh;
        public readonly float[] Target;
        public readonly float[] Stretch;
        /// <summary>Above zero, the joint goes straight for its target at this rate. A springy strike would land after the hit.</summary>
        public readonly float[] Drive;
        /// <summary>
        /// For a part with a line: from 1 to -1 as it swings round behind the body to the other side, and how far its root
        /// moves, in pixels. Only the line narrows on the way round, so the part itself never turns into a sliver.
        /// </summary>
        public float Around = 1f;
        public Vector2 Slide;
        private float _around = 1f;
        private Vector2 _slide;

        /// <summary>
        /// A part is a cut-out: its first bone carries all of it, and only the area around its bones gets a mesh. Canvas is the
        /// size of the main picture, which every joint is measured on.
        /// </summary>
        public PuppetMesh(Vector2 canvas, Texture2D texture, Bone[] bones, Part part = null)
        {
            _bones = bones; _canvas = canvas;
            if (!Cache.TryGetValue(bones, out _shape) || _shape.Weights.Length != _shape.Rest.Length * bones.Length)
            {
                _shape = Build(canvas, texture, bones, part != null);
                if (part != null && part.line.Length > 1) Follow(ref _shape, canvas, part.line);
                Cache[bones] = _shape;
            }
            _line = new Vector2[Links + 1]; _normal = new Vector2[Links + 1];
            var n = bones.Length;
            _points = (Vector3[])_shape.Rest.Clone();
            _pose = new Matrix4x4[n]; _angle = new float[n]; _speed = new float[n]; _stretch = new float[n];
            Target = new float[n]; Stretch = new float[n]; Drive = new float[n]; _pivots = new Vector2[n];
            for (var i = 0; i < n; i++) { _pivots[i] = Flip(canvas, bones[i].pivot); _stretch[i] = Stretch[i] = 1f; }
            Mesh.MarkDynamic();
            Mesh.vertices = _points; Mesh.uv = _shape.Uv; Mesh.triangles = _shape.Triangles;
            // Generous fixed bounds: limbs swing outside the picture.
            Mesh.bounds = new Bounds(new Vector3(0, canvas.y * 0.5f, 0), Vector3.one * canvas.x * 4f);
            RimMesh = Mesh;
            if (_shape.RimWeights == null || _shape.Beside != null) return;
            _rimPoints = (Vector3[])_shape.Rest.Clone();
            RimMesh = new Mesh();
            RimMesh.MarkDynamic();
            RimMesh.vertices = _rimPoints; RimMesh.uv = _shape.Uv; RimMesh.triangles = _shape.Triangles; RimMesh.bounds = Mesh.bounds;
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
            _around = Mathf.Lerp(_around, Around, turn); _slide = Vector2.Lerp(_slide, Slide, turn);
            if (_shape.Beside != null) BendAlong(); else Bend();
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
            }
            Move(_shape.Weights, _points, Mesh);
            if (_rimPoints != null) Move(_shape.RimWeights, _rimPoints, RimMesh);
        }

        /// <summary>Where a pixel of the drawing is now, if its first joint carries it.</summary>
        public Vector2 Carry(Vector2 px) => _pose.Length == 0 ? Flip(_canvas, px) : (Vector2)_pose[0].MultiplyPoint3x4(Flip(_canvas, px));

        private void Move(float[] w, Vector3[] points, Mesh mesh)
        {
            var n = Target.Length;
            for (var v = 0; v < points.Length; v++)
            {
                var rest = _shape.Rest[v]; var moved = rest;
                for (var b = 0; b < n; b++)
                {
                    var k = w[v * n + b];
                    if (k > 0.001f) moved += (_pose[b].MultiplyPoint3x4(rest) - rest) * k;
                }
                points[v] = moved;
            }
            mesh.vertices = points;
        }

        public void Dispose()
        {
            if (RimMesh != Mesh) Object.Destroy(RimMesh);
            Object.Destroy(Mesh);
        }

        /// <summary>
        /// Tails and arms. The line is redrawn link by link from its angles, then every point is put back beside it. However far
        /// it bends or stretches, it stays one smooth stroke of the same thickness.
        /// </summary>
        private void BendAlong()
        {
            var swing = _angle[0]; var curl = _angle.Length > 1 ? _angle[1] : 0f;
            var step = _shape.Link * _stretch[0];
            _line[0] = _shape.Root + _slide;
            for (var i = 0; i <= Links; i++)
            {
                var a = (_shape.Turn[i] + swing + curl * i / Links) * Mathf.Deg2Rad;
                var way = new Vector2(Mathf.Cos(a) * _around, Mathf.Sin(a));
                if (i < Links) _line[i + 1] = _line[i] + way * step;
                // Side on, a level line has no direction left. Lifting it a little lets the tip roll over instead of jumping.
                way.y += (1f - Mathf.Abs(_around)) * 0.5f;
                _normal[i] = new Vector2(-way.y, way.x).normalized;
            }
            for (var v = 0; v < _points.Length; v++)
            {
                var at = _shape.Beside[v];
                var i = Mathf.Min((int)at.x, Links - 1); var t = at.x - i;
                var side = Vector2.Lerp(_normal[i], _normal[i + 1], t).normalized;
                _points[v] = Vector2.Lerp(_line[i], _line[i + 1], t) + side * at.y + new Vector2(side.y, -side.x) * at.z;
            }
            Mesh.vertices = _points;
        }

        /// <summary>Lays a smooth line through the marked points and notes where every point of the picture sits beside it.</summary>
        private static void Follow(ref Shape s, Vector2 canvas, Vector2[] marks)
        {
            const int fine = 16;
            var smooth = new List<Vector2>();
            Vector2 Mark(int i) => i < 0 ? 2f * marks[0] - marks[1] : i >= marks.Length ? 2f * marks[marks.Length - 1] - marks[marks.Length - 2] : marks[i];
            for (var i = 0; i < marks.Length - 1; i++)
            for (var k = 0; k < fine; k++)
            {
                var t = k / (float)fine; Vector2 a = Mark(i - 1), b = Mark(i), c = Mark(i + 1), d = Mark(i + 2);
                smooth.Add(Flip(canvas, 0.5f * (2f * b + (c - a) * t + (2f * a - 5f * b + 4f * c - d) * t * t + (3f * b - a - 3f * c + d) * t * t * t)));
            }
            smooth.Add(Flip(canvas, marks[marks.Length - 1]));
            var length = 0f;
            for (var i = 1; i < smooth.Count; i++) length += (smooth[i] - smooth[i - 1]).magnitude;

            // Even links, so stretching and curling spread evenly too.
            var line = new Vector2[Links + 1]; line[0] = smooth[0]; line[Links] = smooth[smooth.Count - 1];
            var walked = 0f; var next = 1;
            for (var i = 1; i < smooth.Count; i++)
            {
                var piece = (smooth[i] - smooth[i - 1]).magnitude;
                while (next < Links && next * length / Links <= walked + piece) { line[next] = Vector2.Lerp(smooth[i - 1], smooth[i], (next * length / Links - walked) / piece); next++; }
                walked += piece;
            }
            s.Root = line[0]; s.Link = length / Links; s.Turn = new float[Links + 1];
            for (var i = 0; i < Links; i++)
            {
                var way = line[i + 1] - line[i]; var turn = Mathf.Atan2(way.y, way.x) * Mathf.Rad2Deg;
                s.Turn[i] = i == 0 ? turn : s.Turn[i - 1] + Mathf.DeltaAngle(s.Turn[i - 1], turn);
            }
            s.Turn[Links] = s.Turn[Links - 1];

            // Measured against the line exactly as BendAlong draws it at rest, so a resting part looks just like its picture.
            var normal = new Vector2[Links + 1];
            for (var i = 0; i <= Links; i++)
            {
                var way = new Vector2(Mathf.Cos(s.Turn[i] * Mathf.Deg2Rad), Mathf.Sin(s.Turn[i] * Mathf.Deg2Rad));
                if (i < Links) line[i + 1] = line[i] + way * s.Link;
                normal[i] = new Vector2(-way.y, way.x);
            }
            s.Beside = new Vector3[s.Rest.Length];
            for (var v = 0; v < s.Rest.Length; v++)
            {
                Vector2 p = s.Rest[v]; var best = float.MaxValue;
                for (var i = 0; i < Links; i++)
                {
                    var ab = line[i + 1] - line[i]; var t = Mathf.Clamp01(Vector2.Dot(p - line[i], ab) / ab.sqrMagnitude);
                    var off = p - line[i] - ab * t;
                    if (off.sqrMagnitude >= best) continue;
                    best = off.sqrMagnitude;
                    var side = Vector2.Lerp(normal[i], normal[i + 1], t).normalized;
                    s.Beside[v] = new Vector3(i + t, Vector2.Dot(off, side), Vector2.Dot(off, new Vector2(side.y, -side.x)));
                }
            }
        }

        private static Vector2 Flip(Vector2 canvas, Vector2 px) => new Vector2(px.x - canvas.x * 0.5f, canvas.y - px.y);

        private static Shape Build(Vector2 canvas, Texture2D texture, Bone[] bones, bool part)
        {
            float w = texture.width, h = texture.height;
            var box = new Rect(-Margin, -Margin, w + 2f * Margin, h + 2f * Margin);
            if (part)
            {
                Vector2 min = bones[0].area[0], max = min;
                foreach (var b in bones) foreach (var c in b.area) { min = Vector2.Min(min, c); max = Vector2.Max(max, c); }
                box = Rect.MinMaxRect(Mathf.Max(0, min.x) - Margin, Mathf.Max(0, min.y) - Margin, Mathf.Min(w, max.x) + Margin, Mathf.Min(h, max.y) + Margin);
            }
            int nx = Mathf.CeilToInt(box.width / CellPixels), ny = Mathf.CeilToInt(box.height / CellPixels);
            if (bones.Length == 0) nx = ny = 1;
            var s = new Shape { Rest = new Vector3[(nx + 1) * (ny + 1)], Uv = new Vector2[(nx + 1) * (ny + 1)], Triangles = new int[nx * ny * 6] };
            s.Weights = new float[s.Rest.Length * bones.Length];
            if (bones.Length > (part ? 1 : 0)) s.RimWeights = new float[s.Weights.Length]; // Otherwise everything moves as one.
            for (var y = 0; y <= ny; y++)
            for (var x = 0; x <= nx; x++)
            {
                var i = y * (nx + 1) + x; var px = new Vector2(box.x + box.width * x / nx, box.yMax - box.height * y / ny);
                s.Uv[i] = new Vector2(px.x / w, 1f - px.y / h);
                s.Rest[i] = Flip(canvas, px);
                Weigh(bones, px, s.Weights, i * bones.Length, part, 0f);
                if (s.RimWeights != null) Weigh(bones, px, s.RimWeights, i * bones.Length, part, Margin);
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

        private static void Weigh(Bone[] bones, Vector2 p, float[] weights, int at, bool part, float beyond)
        {
            for (var b = 0; b < bones.Length; b++)
            {
                if (part && b == 0) { weights[at] = 1f; continue; }
                var bone = bones[b];
                var outside = Distance(bone.area, p);
                var k = 1f - Mathf.Clamp01((outside - beyond) / 6f);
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
