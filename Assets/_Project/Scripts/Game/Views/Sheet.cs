using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>A picture spread over four corners: floors, walls and whatever else has to slope, repeat or be cut off. Sprites cannot do that.</summary>
    public sealed class Sheet
    {
        private static readonly int MainTexId = Shader.PropertyToID("_MainTex");
        private static readonly int ColorId = Shader.PropertyToID("_Color");
        private static readonly int[] Triangles = { 0, 3, 1, 1, 3, 2 };

        public readonly GameObject Go;
        private readonly Mesh _mesh = new Mesh();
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

        public void Paint(Color c) { _block.SetColor(ColorId, c); _renderer.SetPropertyBlock(_block); }

        public void Destroy() { Object.Destroy(_mesh); if (Go != null) Object.Destroy(Go); }
    }

    /// <summary>For stage pictures that are not there: says so once and carries on with a plain coloured shape.</summary>
    public static class StandIn
    {
        private static readonly HashSet<string> Told = new HashSet<string>();

        public static bool Needed(Object picture, string name)
        {
            if (picture != null) return false;
            if (Told.Add(name)) Debug.LogWarning("There is no picture for " + name + ", so a plain shape is drawn. Run Pencil Case > Set Up Project.");
            return true;
        }

        public static SpriteRenderer Sprite(Transform parent, string name, Sprite picture, ArtSet art, int order, Color instead) =>
            Needed(picture, name) ? Draw.Sprite(parent, name, art.square, art.cutout, order, instead) : Draw.Sprite(parent, name, picture, art.cutout, order, Color.white);

        /// <summary>Stands a picture up with the middle of its bottom edge at the foot. Turning it swings it around that foot.</summary>
        public static void Up(SpriteRenderer r, Vector3 foot, float width, float height, float turn = 0f)
        {
            var way = turn == 0f ? ViewMap.Upright : ViewMap.Upright * Quaternion.Euler(0, 0, turn);
            r.transform.SetPositionAndRotation(foot + way * Vector3.up * (height * 0.5f), way);
            Draw.Size(r, width, height);
        }

        public static void Flat(SpriteRenderer r, Vector3 middle, float width, float depth)
        {
            r.transform.SetPositionAndRotation(middle, ViewMap.Flat);
            Draw.Size(r, width, depth);
        }
    }
}
