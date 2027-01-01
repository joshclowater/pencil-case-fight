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
        public readonly List<int> AlreadyHit = new List<int>();
    }
}
