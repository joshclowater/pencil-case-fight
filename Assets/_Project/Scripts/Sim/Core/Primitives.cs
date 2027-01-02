using System;

namespace PencilCase.Sim
{
    /// <summary>Sim space: X along the belt, Y is height off the ground, Z is depth across the belt.</summary>
    [Serializable]
    public struct Vec3
    {
        public float X, Y, Z;
        public Vec3(float x, float y, float z) { X = x; Y = y; Z = z; }
        public static Vec3 operator +(Vec3 a, Vec3 b) => new Vec3(a.X + b.X, a.Y + b.Y, a.Z + b.Z);
        public static Vec3 operator *(Vec3 a, float s) => new Vec3(a.X * s, a.Y * s, a.Z * s);
        public override string ToString() => $"({X:0.00}, {Y:0.00}, {Z:0.00})";
    }

    public struct Box
    {
        public Vec3 Center, Half;
        public Box(Vec3 center, Vec3 half) { Center = center; Half = half; }
        public bool Overlaps(in Box o) =>
            Math.Abs(Center.X - o.Center.X) <= Half.X + o.Half.X &&
            Math.Abs(Center.Y - o.Center.Y) <= Half.Y + o.Half.Y &&
            Math.Abs(Center.Z - o.Center.Z) <= Half.Z + o.Half.Z;
    }

    [Flags]
    public enum Btn : byte { None = 0, Attack = 1, Jump = 2, Special = 4, Guard = 8, CycleHero = 16, Start = 32 }

    /// <summary>One player's input for one tick. Pressed holds edges, Held holds levels.</summary>
    public struct PlayerCommand
    {
        public float MoveX, MoveZ;
        public Btn Pressed, Held;
        public PlayerCommand(float x, float z, Btn pressed = Btn.None, Btn held = Btn.None)
        { MoveX = x; MoveZ = z; Pressed = pressed; Held = held | pressed; }

        /// <summary>Nothing pressed and the stick at rest, give or take a little drift.</summary>
        public bool Idle => (Pressed | Held) == Btn.None && Math.Abs(MoveX) <= 0.2f && Math.Abs(MoveZ) <= 0.2f;
    }

    public enum SimEventType
    {
        Joined, Left, HeroChanged, Hit, Blocked, Ko, Downed, Revived, DroppedIn, Healed, PickupSpawned,
        UltimateStarted, UltimateFired, UltimateNotReady, ArenaLocked, WaveStarted, WaveCleared, Go, BossAppeared, Continued, StageCleared,
        /// <summary>A hit that hurt but did not make the enemy flinch. Comes together with Hit.</summary>
        Resisted,
        /// <summary>Charged into something solid.</summary>
        Bonked,
        /// <summary>The boss is half beaten and gets angry.</summary>
        BossEnraged,
        /// <summary>Thrown up by a springy eraser.</summary>
        Bounced,
        /// <summary>Value is the index of the block.</summary>
        BlockHit, BlockBroken,
        /// <summary>Id is the hazard, Value its HazardKind. Landed is chalk hitting the floor.</summary>
        HazardSpawned, HazardLanded, HazardBatted,
        /// <summary>While choosing. Value of Browsed is the direction, 1 or -1.</summary>
        Browsed, Readied, Unreadied,
        /// <summary>Somebody else was quicker on the select screen, or there is no free hero to swap to.</summary>
        HeroTaken,
        /// <summary>A hero hit a meatball and it flies back. Id is the hazard, Value its HazardKind.</summary>
        HazardReturned,
        /// <summary>On the map between two levels. Value is the level that was moved to, is still closed, was picked, or was called off.</summary>
        MapMoved, MapClosed, MapPicked, MapUnpicked,
        /// <summary>A press on the map that does nothing else.</summary>
        MapHop
    }

    public struct SimEvent
    {
        public SimEventType Type;
        /// <summary>The fighter it happened to.</summary>
        public int Id;
        /// <summary>The fighter that caused it, or 0.</summary>
        public int SourceId;
        public Vec3 Pos;
        public float Value;
    }

    /// <summary>Small seeded generator, so a test run can be repeated exactly.</summary>
    public sealed class SimRandom
    {
        private uint _s;
        public SimRandom(uint seed) { _s = seed == 0 ? 0x9E3779B9u : seed; }
        public uint Next() { _s ^= _s << 13; _s ^= _s >> 17; _s ^= _s << 5; return _s; }
        public float Range(float min, float max) => min + (max - min) * (Next() % 100000u) / 100000f;
        public int Range(int minInclusive, int maxExclusive) =>
            minInclusive + (int)(Next() % (uint)Math.Max(1, maxExclusive - minInclusive));
    }

    public static class MathS
    {
        public static float Clamp(float v, float lo, float hi) => v < lo ? lo : v > hi ? hi : v;
        public static int Clamp(int v, int lo, int hi) => v < lo ? lo : v > hi ? hi : v;
        public static float Toward(float v, float target, float step) =>
            Math.Abs(target - v) <= step ? target : v + Math.Sign(target - v) * step;
    }
}
