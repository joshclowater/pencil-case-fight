using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace PencilCase.Game.Hud
{
    /// <summary>
    /// A smooth outline for text. Unity's own Outline stamps only four diagonal copies, which leaves square, stepped
    /// corners. This stamps a full ring of them, so the edge is equally thick all the way round.
    /// </summary>
    public sealed class RoundOutline : BaseMeshEffect
    {
        private const int Copies = 16;
        private static readonly List<UIVertex> From = new List<UIVertex>(), To = new List<UIVertex>();

        public Color Color = Color.white;
        public float Width = 3f;

        public override void ModifyMesh(VertexHelper mesh)
        {
            if (!IsActive()) return;
            From.Clear(); To.Clear();
            mesh.GetUIVertexStream(From);
            for (var i = 0; i < Copies; i++)
            {
                var angle = i * Mathf.PI * 2f / Copies;
                var shift = new Vector3(Mathf.Cos(angle), Mathf.Sin(angle)) * Width;
                foreach (var v in From)
                {
                    var copy = v;
                    copy.position += shift;
                    copy.color = Color;
                    To.Add(copy);
                }
            }
            To.AddRange(From); // The words themselves go on top.
            mesh.Clear();
            mesh.AddUIVertexTriangleStream(To);
        }
    }
}
