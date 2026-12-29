using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>The one place that decides where sim space is in the world, and who is drawn in front.</summary>
    public static class ViewMap
    {
        public const float CameraPitch = 30f;
        public const int GroundOrder = -30000, MarkerOrder = -20000, ShadowOrder = -19000, EffectOrder = 20000;

        public static Vector3 World(Vec3 p) => new Vector3(p.X, p.Y, p.Z);
        public static Vector3 World(Vec3 from, Vec3 to, float t) => Vector3.LerpUnclamped(World(from), World(to), t);

        /// <summary>Closer to the camera means drawn later.</summary>
        public static int Order(float depth) => Mathf.RoundToInt(-depth * 1000f);

        /// <summary>Art stands facing the tilted camera, so it is never squashed by the view angle.</summary>
        public static readonly Quaternion Upright = Quaternion.Euler(CameraPitch, 0f, 0f);
        public static readonly Quaternion Flat = Quaternion.Euler(90f, 0f, 0f);
    }
}
