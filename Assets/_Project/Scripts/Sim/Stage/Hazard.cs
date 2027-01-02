using System.Collections.Generic;

namespace PencilCase.Sim
{
    /// <summary>Chalk in the air, a paper plane, something rolling by or a ring that spreads over the floor. Read it to draw it.</summary>
    public sealed class Hazard
    {
        public int Id;
        public HazardDef Def;
        public HazardKind Kind => Def.Kind;
        /// <summary>For ink, the middle of the ring.</summary>
        public Vec3 Pos, PrevPos, Vel;
        /// <summary>Chalk only: where it came from and where it will land, which is shown on the floor.</summary>
        public Vec3 From, Target;
        /// <summary>Ink only: how far the ring has spread.</summary>
        public float Radius, PrevRadius;
        public int Age;
        public bool Gone;
        /// <summary>Who threw it, or 0.</summary>
        public int Thrower;
        /// <summary>The hero who hit it back, or null. From then on it only hurts enemies.</summary>
        public Fighter By;
        public bool Returned => By != null;
        /// <summary>Whom it is flying back to, and how fast.</summary>
        public int Goal; public float Speed;
        /// <summary>Hangs in the air for so many ticks more, at the moment it is hit.</summary>
        public int Freeze;
        public readonly List<int> AlreadyHit = new List<int>();
    }
}
