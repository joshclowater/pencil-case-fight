using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>A drawing spread over four corners, for marks on the floor that have to be cut off where it ends. Sprites cannot do that.</summary>
    public sealed class Sheet
    {
        private static readonly int MainTexId = Shader.PropertyToID("_MainTex");
        private static readonly int ColorId = Shader.PropertyToID("_Color");
        private static readonly int[] Triangles = { 0, 3, 1, 1, 3, 2 };

        public readonly GameObject Go;
        private readonly Mesh _mesh = new Mesh();
        /// <summary>For owners that throw it away themselves instead of calling Destroy.</summary>
        public Mesh Mesh => _mesh;
        private readonly MeshRenderer _renderer;
        private readonly MaterialPropertyBlock _block = new MaterialPropertyBlock();
        private readonly Vector3[] _corners = new Vector3[4];
        private readonly Vector2[] _cut = { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) };

        /// <summary>Without a picture it is one plain colour.</summary>
        public Sheet(Transform parent, string name, ArtSet art, Texture picture, int order, Color color)
        {
            Go = new GameObject(name);
            Go.transform.SetParent(parent, false);
            Go.AddComponent<MeshFilter>().sharedMesh = _mesh;
            _renderer = Go.AddComponent<MeshRenderer>();
            _renderer.sharedMaterial = art.puppet; _renderer.sortingOrder = order;
            _block.SetTexture(MainTexId, picture != null ? picture : Texture2D.whiteTexture);
            _mesh.vertices = _corners; _mesh.uv = _cut; _mesh.triangles = Triangles;
            Paint(color);
        }

        /// <summary>Corners in the world: bottom left, bottom right, top right, top left.</summary>
        public Sheet Place(Vector3 a, Vector3 b, Vector3 c, Vector3 d)
        {
            _corners[0] = a; _corners[1] = b; _corners[2] = c; _corners[3] = d;
            _mesh.vertices = _corners;
            _mesh.RecalculateBounds();
            return this;
        }

        /// <summary>Which part of the picture to show, from its bottom left (0, 0) to its top right (1, 1). Beyond that it repeats.</summary>
        public Sheet Cut(float left, float bottom, float right, float top)
        {
            _cut[0] = new Vector2(left, bottom); _cut[1] = new Vector2(right, bottom); _cut[2] = new Vector2(right, top); _cut[3] = new Vector2(left, top);
            _mesh.uv = _cut;
            return this;
        }

        public int Order { set => _renderer.sortingOrder = value; }

        public void Paint(Color c) { _block.SetColor(ColorId, c); _renderer.SetPropertyBlock(_block); }

        public void Destroy() { Object.Destroy(_mesh); if (Go != null) Object.Destroy(Go); }
    }

    /// <summary>For stage pictures and models that are not there: says so once and carries on with a plain coloured shape.</summary>
    public static class StandIn
    {
        private static readonly HashSet<string> Told = new HashSet<string>();
        /// <summary>Says everything again, for a test that listens.</summary>
        public static void TellAgain() => Told.Clear();

        /// <summary>Some art is still on its way, so nothing is wrong if it is missing.</summary>
        public static bool Waiting;

        public static bool Needed(Object picture, string name)
        {
            if (picture != null) return false;
            if (Waiting) return true;
            if (Told.Add(name)) Debug.LogWarning("There is nothing to draw for " + name + ", so a plain shape is drawn. Run Pencil Case > Set Up Project.");
            return true;
        }

        public static SpriteRenderer Sprite(Transform parent, string name, Sprite picture, ArtSet art, int order, Color instead) =>
            Needed(picture, name) ? Draw.Sprite(parent, name, art.square, art.cutout, order, instead) : Draw.Sprite(parent, name, picture, art.cutout, order, Color.white);

        public static void Flat(SpriteRenderer r, Vector3 middle, float width, float depth)
        {
            r.transform.SetPositionAndRotation(middle, ViewMap.Flat);
            Draw.Size(r, width, depth);
        }
    }
}
