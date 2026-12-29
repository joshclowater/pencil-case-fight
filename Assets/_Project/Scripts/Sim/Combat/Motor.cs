using System;

namespace PencilCase.Sim
{
    /// <summary>Moves fighters, applies gravity and landing, and keeps everyone on the belt.</summary>
    public static class Motor
    {
        public const float Dt = 1f / 60f;

        public static void Move(Fighter f, GameSim sim)
        {
            f.PrevPos = f.Pos;
            if (f.Freeze > 0) return;
            var t = sim.Tuning;
            var wasAir = f.Airborne;
            if (wasAir && f.State != FighterState.Ultimate)
            {
                var g = t.Gravity * (f.IsHero ? 1f : 1f + t.JuggleGravityPerHit * f.ComboHits);
                f.Vel.Y -= g * Dt;
            }
            f.Pos += f.Vel * Dt;
            if (f.Pos.Y <= 0f && f.Vel.Y <= 0f)
            {
                f.Pos.Y = 0f; f.Vel.Y = 0f;
                // Launched counts even without leaving the floor: a spike can cancel a launch before lift-off.
                if (wasAir || f.State == FighterState.Launched) Land(f, t);
            }
            Clamp(f, sim);
        }

        private static void Land(Fighter f, Tuning t)
        {
            f.AirJumps = t.AirJumps;
            if (f.State == FighterState.Launched) f.Set(FighterState.Knockdown);
            else if (f.State == FighterState.Attack && f.Move.Air) f.Set(FighterState.Free);
        }

        public static void Clamp(Fighter f, GameSim sim)
        {
            var t = sim.Tuning;
            f.Pos.Z = MathS.Clamp(f.Pos.Z, 0f, t.Depth);
            var lo = sim.Stage.CameraX - t.HalfWidth + f.BodyHalf.X + t.EdgeMargin;
            var hi = sim.Stage.CameraX + t.HalfWidth - f.BodyHalf.X - t.EdgeMargin;
            if (f.Entering)
            {
                // Walking in from off screen. The timer guarantees nobody can be stranded out there.
                if (f.Pos.X >= lo && f.Pos.X <= hi) f.EnterTicks = 0;
                else if (--f.EnterTicks > 0) return;
            }
            f.Pos.X = MathS.Clamp(f.Pos.X, lo, hi);
        }

        /// <summary>Gently spreads enemies out, so a group never stacks into one silhouette.</summary>
        public static void Separate(GameSim sim)
        {
            var list = sim.Fighters;
            for (var i = 0; i < list.Count; i++)
            for (var j = i + 1; j < list.Count; j++)
            {
                var a = list[i]; var b = list[j];
                if (a.IsHero || b.IsHero || a.State != FighterState.Free || b.State != FighterState.Free || a.Freeze > 0 || b.Freeze > 0) continue;
                var dx = b.Pos.X - a.Pos.X; var dz = b.Pos.Z - a.Pos.Z;
                if (Math.Abs(dx) > 0.8f || Math.Abs(dz) > 0.5f) continue;
                var push = dz >= 0 ? 0.015f : -0.015f;
                a.Pos.Z = MathS.Clamp(a.Pos.Z - push, 0, sim.Tuning.Depth);
                b.Pos.Z = MathS.Clamp(b.Pos.Z + push, 0, sim.Tuning.Depth);
            }
        }
    }
}
