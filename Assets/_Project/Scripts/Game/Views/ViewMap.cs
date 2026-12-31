using PencilCase.Sim;
using UnityEngine;
using Terrain = PencilCase.Sim.Terrain; // Unity has one too.

namespace PencilCase.Game.Views
{
    /// <summary>
    /// The one place that decides where sim space is in the world, and who is drawn in front.
    ///
    /// Nothing is hidden by distance, only sortingOrder counts, and Unity keeps it between -32768 and 32767. From back to front:
    ///   GroundOrder    -30000   walls, then posts between them, floors, front faces, and lines and shade on top of those
    ///   PuddleOrder    -25000   glue and paint, then what is left of broken things
    ///   MarkerOrder    -20000   red danger areas, landing rings, the ring of ink
    ///   ShadowOrder    -19000   shadows, player rings
    ///   Order(depth)    -6900 to 600   everything that stands up: scenery, blocks, fighters, hearts, hazards
    ///   EffectOrder     20000   stars and sparkles, then warnings and the F1 boxes
    /// </summary>
    public static class ViewMap
    {
        public const float CameraPitch = 30f;
        public const int GroundOrder = -30000, PostOrder = GroundOrder + 10, FloorOrder = GroundOrder + 20, FrontOrder = GroundOrder + 30, LineOrder = GroundOrder + 40;
        public const int PuddleOrder = -25000, RemainsOrder = PuddleOrder + 100, MarkerOrder = -20000, ShadowOrder = -19000, EffectOrder = 20000;

        /// <summary>How much of one unit of height, and of depth, is left on screen.</summary>
        public const float HeightOnScreen = 0.8660254f, DepthOnScreen = 0.5f;

        public static Vector3 World(Vec3 p) => new Vector3(p.X, p.Y, p.Z);
        public static Vector3 World(Vec3 from, Vec3 to, float t) => Vector3.LerpUnclamped(World(from), World(to), t);

        /// <summary>How high up the picture a spot is. X is the same on screen as in the world.</summary>
        public static float Screen(float y, float z) => y * HeightOnScreen + z * DepthOnScreen;

        /// <summary>Closer to the camera means drawn later.</summary>
        public static int Order(float depth) => Mathf.RoundToInt(-depth * 1000f);

        /// <summary>
        /// For something solid whose back edge is at this depth. Whoever is in front of it or on top of it is drawn over it, and
        /// whoever is behind it is drawn behind it. The gap leaves room for a fighter's arms and swing.
        /// </summary>
        public static int BlockOrder(float backEdge) => Order(backEdge) - 75;

        /// <summary>For flat things such as shadows. On the floor they use their own layer, on top of a block they have to come after the block.</summary>
        public static int OnFloor(Terrain ground, Vector3 at, int layer)
        {
            foreach (var b in ground.Blocks)
                if (!b.Broken && b.Covers(at.x, at.z) && b.Top(at.x) < at.y + 0.1f) return BlockOrder(b.Def.Z1) + (layer < ShadowOrder ? layer - MarkerOrder + 1 : layer - ShadowOrder + 40);
            return layer;
        }

        /// <summary>Art stands facing the tilted camera, so it is never squashed by the view angle.</summary>
        public static readonly Quaternion Upright = Quaternion.Euler(CameraPitch, 0f, 0f);
        public static readonly Quaternion Flat = Quaternion.Euler(90f, 0f, 0f);
        /// <summary>One unit up the screen, for upright art.</summary>
        public static readonly Vector3 Up = Upright * Vector3.up;
    }
}
