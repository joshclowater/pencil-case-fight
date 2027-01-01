using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>One sheet of Page.shader: a drawing on the notebook, the gap it leaves, a scribble in the air or a soft light.</summary>
    public sealed class PageDrawing
    {
        private static readonly int MainTexId = Shader.PropertyToID("_MainTex"), WhenId = Shader.PropertyToID("_When"), DrawnId = Shader.PropertyToID("_Drawn"), InkId = Shader.PropertyToID("_Ink"),
            GapId = Shader.PropertyToID("_Gap"), GlowId = Shader.PropertyToID("_GlowColor"), HaloId = Shader.PropertyToID("_Halo"), WetId = Shader.PropertyToID("_Wet");
        /// <summary>The sheet is this much larger than the drawing on every side, as a share of it, so that the glow fits.</summary>
        private const float Room = 0.2f;

        public readonly GameObject Go;
        private readonly Mesh _mesh;
        private readonly MeshRenderer _renderer;
        private readonly MaterialPropertyBlock _block = new MaterialPropertyBlock();
        private readonly Vector3[] _corners = new Vector3[4];

        public PageDrawing(Transform parent, string name, Material material, Texture picture, Texture when, int order)
        {
            Go = new GameObject(name);
            Go.transform.SetParent(parent, false);
            _mesh = new Mesh { name = name, vertices = _corners, uv = new[] { new Vector2(-Room, -Room), new Vector2(1 + Room, -Room), new Vector2(1 + Room, 1 + Room), new Vector2(-Room, 1 + Room) }, triangles = new[] { 0, 3, 1, 1, 3, 2 } };
            Go.AddComponent<MeshFilter>().sharedMesh = _mesh;
            _renderer = Go.AddComponent<MeshRenderer>();
            _renderer.sharedMaterial = material; _renderer.sortingOrder = order;
            _renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            if (picture != null) _block.SetTexture(MainTexId, picture);
            if (when != null) _block.SetTexture(WhenId, when);
            Paint(2f, 1f, 0f, Color.clear);
        }

        /// <summary>Foot is the middle of its lower edge. Right and up are the sides of the drawing, in units; a negative right mirrors it.</summary>
        public void Place(Vector3 foot, Vector3 right, Vector3 up)
        {
            Vector3 low = foot - up * Room, high = foot + up * (1f + Room), half = right * (0.5f + Room);
            _corners[0] = low - half; _corners[1] = low + half; _corners[2] = high + half; _corners[3] = high - half;
            _mesh.vertices = _corners; _mesh.RecalculateBounds();
        }

        /// <summary>Drawn is how much of it is there, gap turns it into the hole it leaves, and the alpha of the glow is its strength.</summary>
        public void Paint(float drawn, float ink, float gap, Color glow, float halo = 0.03f, float wet = 0.04f)
        {
            _block.SetFloat(DrawnId, drawn); _block.SetFloat(InkId, ink); _block.SetFloat(GapId, gap);
            _block.SetColor(GlowId, glow); _block.SetFloat(HaloId, halo); _block.SetFloat(WetId, wet);
            _renderer.SetPropertyBlock(_block);
        }

        public void Texture(Texture picture) { if (picture != null) _block.SetTexture(MainTexId, picture); _renderer.SetPropertyBlock(_block); }
        public int Order { set => _renderer.sortingOrder = value; }
        public bool Visible { set { if (Go.activeSelf != value) Go.SetActive(value); } }

        public void Destroy() { Object.Destroy(_mesh); if (Go != null) Object.Destroy(Go); }
    }
}
