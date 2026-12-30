using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>One inked arm or leg: a bent stroke with a hand or foot on the end.</summary>
    public sealed class InkLimb
    {
        private const int Parts = 10;
        private readonly Limb _limb;
        private readonly Mesh _mesh = new Mesh();
        private readonly Vector3[] _points = new Vector3[(Parts + 1) * 2];
        private readonly MeshRenderer _line;
        private readonly SpriteRenderer _end;
        private Vector2 _tip;
        private bool _placed;

        public InkLimb(Transform parent, Limb limb, ArtSet art)
        {
            _limb = limb;
            var go = new GameObject(limb.leg ? "Leg" : "Arm");
            go.transform.SetParent(parent, false);
            var uv = new Vector2[_points.Length]; var tris = new int[Parts * 6];
            for (var i = 0; i <= Parts; i++) { uv[i * 2] = new Vector2(i / (float)Parts, 0); uv[i * 2 + 1] = new Vector2(i / (float)Parts, 1); }
            for (var i = 0; i < Parts; i++)
            {
                int a = i * 2, t = i * 6;
                tris[t] = a; tris[t + 1] = a + 1; tris[t + 2] = a + 2; tris[t + 3] = a + 2; tris[t + 4] = a + 1; tris[t + 5] = a + 3;
            }
            _mesh.MarkDynamic(); _mesh.vertices = _points; _mesh.uv = uv; _mesh.triangles = tris;
            _mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 20f);
            go.AddComponent<MeshFilter>().sharedMesh = _mesh;
            _line = go.AddComponent<MeshRenderer>();
            _line.sharedMaterial = art.puppet;
            var sprite = limb.end == LimbEnd.Foot ? art.foot : limb.end == LimbEnd.Fist ? art.fist : art.claw;
            _end = Draw.Sprite(parent, "End", sprite, art.cutout, 0, Color.white);
        }

        public void Dispose()
        {
            Object.Destroy(_mesh); Object.Destroy(_line.gameObject); Object.Destroy(_end.gameObject);
        }

        /// <summary>Target is where the hand or foot wants to be. Movement is eased, so it never snaps.</summary>
        public void Place(Vector2 anchor, Vector2 target, float angle, float size, int order, float dt, float speed)
        {
            var reach = _limb.length * 1.15f;
            var d = target - anchor;
            if (d.magnitude > reach) target = anchor + d.normalized * reach;
            _tip = _placed ? Vector2.Lerp(_tip, target, 1f - Mathf.Exp(-speed * dt)) : target;
            _placed = true;

            // Knees bend forward, elbows bend back.
            d = _tip - anchor;
            var slack = Mathf.Sqrt(Mathf.Max(0f, _limb.length * _limb.length - d.sqrMagnitude)) * 0.5f;
            var side = new Vector2(-d.y, d.x).normalized * (_limb.leg ? 1f : -1f);
            var elbow = anchor + d * 0.5f + side * slack;
            for (var i = 0; i <= Parts; i++)
            {
                var t = i / (float)Parts;
                var p = Vector2.Lerp(Vector2.Lerp(anchor, elbow, t), Vector2.Lerp(elbow, _tip, t), t);
                var tangent = Vector2.Lerp(elbow - anchor, _tip - elbow, t).normalized;
                var half = new Vector2(-tangent.y, tangent.x) * _limb.width * 0.5f * Mathf.Lerp(1.15f, 0.9f, t);
                _points[i * 2] = p - half; _points[i * 2 + 1] = p + half;
            }
            _mesh.vertices = _points;
            var layer = order + (_limb.far ? -4 : -2); // Behind the body, so the cut ends never show.
            _line.sortingOrder = layer; _end.sortingOrder = layer + 1;
            _end.transform.localPosition = _tip;
            _end.transform.localRotation = Quaternion.Euler(0, 0, angle);
            var s = _limb.endSize * size / Mathf.Max(0.01f, _end.sprite.bounds.size.y);
            // The drawings point left and forward is right. A back claw is the mirror image of the front one.
            var mirror = !_limb.leg && _limb.end == LimbEnd.Claw && _limb.rest.x < _limb.anchor.x;
            _end.transform.localScale = new Vector3(mirror ? s : -s, s, 1f);
        }

        public void Paint(MaterialPropertyBlock line, MaterialPropertyBlock end, Color color)
        {
            _line.SetPropertyBlock(line);
            _end.color = color;
            _end.SetPropertyBlock(end);
        }
    }
}
