using System;

namespace PencilCase.Sim
{
    /// <summary>Moves fighters over the terrain, applies gravity and landing, and keeps everyone on the belt.</summary>
    public static class Motor
    {
        public const float Dt = 1f / 60f;
        /// <summary>How far ahead of the middle of a body the floor is felt. Upright sides stop the whole width, see Girth.</summary>
        private const float SkinX = 0.3f, SkinZ = 0.15f;
        /// <summary>How fast someone who came down half inside something is moved out beside it, per tick.</summary>
        private const float EaseOut = 0.1f;

        public static void Move(Fighter f, GameSim sim)
        {
            f.PrevPos = f.Pos;
            if (f.Freeze > 0) return;
            f.Bumped = f.BumpedAhead = false;
            var t = sim.Tuning;
            var wasAir = f.Airborne;
            if (wasAir && f.State != FighterState.Ultimate && !f.Flying)
            {
                var g = t.Gravity * (f.IsHero ? 1f : 1f + t.JuggleGravityPerHit * f.ComboHits);
                f.Vel.Y -= g * Dt;
            }
            Footing(f, wasAir, sim, out var x, out var z);
            // The edge of the screen comes in between, so the second step is taken from where the fighter really is.
            Slide(f, x * Dt, 0f, sim);
            Limit(f, sim, true);
            Slide(f, 0f, z * Dt, sim);
            Blow(f, sim); Tug(f, sim);
            f.Pos.Y += f.Vel.Y * Dt;
            StepOut(f, sim);
            Limit(f, sim, false);
            Settle(f, wasAir, sim);
            Bounce(f, sim);
        }

        /// <summary>
        /// Steps sideways, unless something too high to step onto is in the way. The two directions are tried one after
        /// the other, so walking into a wall at an angle slides along it.
        /// </summary>
        public static void Slide(Fighter f, float dx, float dz, GameSim sim)
        {
            if (dx != 0f)
            {
                if (Open(f, f.Pos.X + dx, f.Pos.Z, sim) && Open(f, f.Pos.X + dx + Math.Sign(dx) * SkinX, f.Pos.Z, sim) &&
                    !Hits(f, f.Pos.X + dx, Math.Sign(dx) * f.Girth, f.Pos.Z, sim)) f.Pos.X += dx; else f.Bumped = f.BumpedAhead = true;
            }
            if (dz != 0f)
            {
                // Whoever already overlaps something may still move along it.
                var ahead = f.Pos.Z + dz + Math.Sign(dz) * SkinZ;
                var side = !Beside(f, f.Pos.Z, sim) && Beside(f, ahead, sim);
                if (!side && Open(f, f.Pos.X, f.Pos.Z + dz, sim) && Open(f, f.Pos.X, f.Pos.Z + dz + Math.Sign(dz) * SkinZ, sim)) f.Pos.Z += dz; else f.Bumped = true;
            }
        }

        private static bool Hits(Fighter f, float x, float reach, float z, GameSim sim) => sim.Stage.Terrain.Wall(x, reach, z, out _) > Clears(f, sim);
        private static bool Beside(Fighter f, float z, GameSim sim) => Hits(f, f.Pos.X, f.Girth, z, sim) || Hits(f, f.Pos.X, -f.Girth, z, sim);

        /// <summary>Highest top these feet can still get onto from here.</summary>
        private static float Clears(Fighter f, GameSim sim) => f.Pos.Y + (f.Airborne ? sim.Tuning.LedgeHelp : sim.Tuning.StepHeight);

        /// <summary>Walking off a ledge or jumping short ends right against its side. This eases the body out until it stands next to it.</summary>
        private static void StepOut(Fighter f, GameSim sim)
        {
            var ground = sim.Stage.Terrain; var out1 = 0; var out2 = 0;
            if (ground.Wall(f.Pos.X, f.Girth - EaseOut, f.Pos.Z, out var a) > Clears(f, sim)) out1 = a;
            if (ground.Wall(f.Pos.X, EaseOut - f.Girth, f.Pos.Z, out var b) > Clears(f, sim)) out2 = b;
            var x = f.Pos.X + Math.Sign(out1 + out2) * EaseOut;
            if (x != f.Pos.X && Open(f, x, f.Pos.Z, sim)) f.Pos.X = x;
        }

        private static bool Open(Fighter f, float x, float z, GameSim sim)
        {
            return sim.Stage.Terrain.Floor(x, z) <= Clears(f, sim);
        }

        /// <summary>What glue and wet paint make of the speed a fighter is trying to go. Dodging ignores both.</summary>
        private static void Footing(Fighter f, bool air, GameSim sim, out float x, out float z)
        {
            x = f.Vel.X; z = f.Vel.Z;
            var t = sim.Tuning; var slips = false;
            var free = f.Armored || f.State == FighterState.Dodge || f.State == FighterState.Launched || f.State == FighterState.Dead;
            if (!free)
                foreach (var s in sim.Stage.Surfaces)
                {
                    float dx = (f.Pos.X - s.X) / s.HalfX, dz = (f.Pos.Z - s.Z) / s.HalfZ;
                    // Puddles are ovals, and only wet the floor they lie on.
                    if (air || dx * dx + dz * dz > 1f || f.Pos.Y > sim.Stage.Terrain.Base(f.Pos.X) + 0.05f) continue;
                    if (s.Kind == SurfaceKind.Glue) { x *= t.GlueSpeed; z *= t.GlueSpeed; }
                    else slips = true;
                }
            if (slips)
            {
                x = f.GlideX + (x - f.GlideX) * t.PaintGrip;
                z = f.GlideZ + (z - f.GlideZ) * t.PaintGrip;
            }
            f.GlideX = x; f.GlideZ = z;
        }

        /// <summary>
        /// The wind of a fan, or the pull of a magnet, carries along whoever is in front of it, hero or enemy. Blocking holds on,
        /// dodging and charging slip through, and the boss is too heavy.
        /// </summary>
        private static void Blow(Fighter f, GameSim sim)
        {
            if (sim.Stage.Fans.Length == 0) return;
            foreach (var fan in sim.Stage.Fans)
            {
                if (fan.Kind == FanKind.Conveyor) Ride(f, fan, sim);
                else if (fan.Kind == FanKind.Steam) Steam(f, fan, sim);
            }
            if (f.Armored || f.Hurtling || f.State == FighterState.Block || f.State == FighterState.Dodge || f.State == FighterState.Launched || f.State == FighterState.Dead) return;
            foreach (var fan in sim.Stage.Fans)
            {
                if (fan.Underfoot || !sim.Stage.Blowing(fan) || !fan.Blows(f.Pos.X, f.Pos.Z) || f.Pos.Y > sim.Stage.Terrain.Base(f.Pos.X) + FanDef.Tall) continue;
                var push = sim.Tuning.FanPush * fan.Force * Dt;
                Carry(f, fan.WayX * push, fan.WayZ * push, sim);
            }
        }

        /// <summary>
        /// A conveyor belt carries everybody whose feet are on it, whatever they are doing. Not whoever is in the air or on top of
        /// something, and nobody who is still walking on from outside. An enemy that attacks digs its heels in, so that it strikes
        /// where the warning on the floor says.
        /// </summary>
        private static void Ride(Fighter f, FanDef belt, GameSim sim)
        {
            if (!f.IsHero && f.State == FighterState.Attack || f.Entering || !OnFloor(f, sim) || !belt.Blows(f.Pos.X, f.Pos.Z)) return;
            if (f.BumpedAhead && f.Vel.X > 0f) return; // Leans against whatever is in the way. Slipping back from it all the time, an enemy would never hop over.
            Carry(f, -sim.Tuning.BeltSpeed * belt.Force * Dt, 0f, sim);
        }

        /// <summary>A puff of steam lifts a hero who jumps into it, and moves whoever walks over it gently aside. A dive goes straight through.</summary>
        private static void Steam(Fighter f, FanDef vent, GameSim sim)
        {
            if (!sim.Stage.Blowing(vent) || !vent.Blows(f.Pos.X, f.Pos.Z)) return;
            var t = sim.Tuning;
            if (OnFloor(f, sim))
            {
                if (f.Armored || f.Hurtling || f.State == FighterState.Block || f.State == FighterState.Dodge || f.State == FighterState.Dead) return;
                float dx = f.Pos.X - vent.X, dz = f.Pos.Z - vent.Z; var far = (float)Math.Sqrt(dx * dx + dz * dz);
                if (far < 0.05f) { dx = -1f; dz = 0f; far = 1f; }
                Carry(f, dx / far * t.SteamPush * Dt, dz / far * t.SteamPush * Dt, sim);
                return;
            }
            if (!f.IsHero || !f.Airborne || f.Pos.Y > sim.Stage.Terrain.Base(f.Pos.X) + FanDef.SteamTall) return;
            if (f.State != FighterState.Free && (f.State != FighterState.Attack || f.Move.Id == MoveId.Dive)) return;
            if (f.Vel.Y < t.SteamRise) f.Vel.Y = Math.Min(t.SteamRise, f.Vel.Y + (t.Gravity + t.SteamLift) * vent.Force * Dt);
        }

        /// <summary>Feet on the floor itself, and not in the air or on top of something that stands there.</summary>
        private static bool OnFloor(Fighter f, GameSim sim) => !f.Airborne && f.Pos.Y <= sim.Stage.Terrain.Base(f.Pos.X) + 0.05f;

        /// <summary>Moved by something else. Being blown against a wall is not walking into it, or charging enemies would knock themselves out.</summary>
        private static void Carry(Fighter f, float dx, float dz, GameSim sim)
        {
            bool bumped = f.Bumped, ahead = f.BumpedAhead;
            Slide(f, dx, dz, sim);
            f.Bumped = bumped; f.BumpedAhead = ahead;
        }

        /// <summary>
        /// Little magnets drag every hero near them closer, but never right up to themselves. Blocking and dodging resist them like
        /// the wind. Several together pull no harder than one, so walking away always works.
        /// </summary>
        private static void Tug(Fighter f, GameSim sim)
        {
            if (!f.IsHero || !sim.Slots[f.Slot].Standing || !f.CanBeHit || f.State == FighterState.Block || f.State == FighterState.Dodge || f.State == FighterState.Launched) return;
            const float near = 0.9f;
            float x = 0f, z = 0f, most = 0f;
            foreach (var by in sim.Fighters)
            {
                if (by.IsHero || by.State != FighterState.Attack || by.Freeze > 0 || !by.Move.Pulls(by.MoveTime)) continue;
                float dx = by.Pos.X - f.Pos.X, dz = by.Pos.Z - f.Pos.Z; var far = (float)Math.Sqrt(dx * dx + dz * dz);
                if (far <= near || far > by.Move.PullRange || Math.Abs(f.Pos.Y - by.Pos.Y) > 1.5f) continue;
                var step = Math.Min(by.Move.PullSpeed * Dt, far - near);
                x += dx / far * step; z += dz / far * step; most = Math.Max(most, step);
            }
            var all = (float)Math.Sqrt(x * x + z * z);
            if (all <= 0f) return;
            var share = Math.Min(1f, most / all);
            Carry(f, x * share, z * share, sim);
        }

        private static void Settle(Fighter f, bool wasAir, GameSim sim)
        {
            var t = sim.Tuning;
            var floor = f.Ground = sim.Stage.Terrain.Floor(f.Pos.X, f.Pos.Z);
            // Launched counts even without leaving the floor: a spike can cancel a launch before lift-off.
            if (!wasAir && f.State != FighterState.Launched)
            {
                // Follows ramps and small steps. A bigger drop simply means falling, onto whatever is below.
                if (f.Pos.Y - floor <= t.StepHeight) { f.Pos.Y = floor; f.Vel.Y = 0f; }
                return;
            }
            if (f.Pos.Y > floor + Fighter.Touching) return;
            f.Pos.Y = floor; // Also lifts out anyone who was pushed into something.
            if (f.Vel.Y > 0f) return;
            f.Vel.Y = 0f;
            Land(f, t);
        }

        private static void Land(Fighter f, Tuning t)
        {
            f.AirJumps = t.AirJumps;
            if (f.State == FighterState.Launched) f.Set(FighterState.Knockdown);
            else if (f.State == FighterState.Attack && f.Move.Air) f.Set(FighterState.Free);
        }

        private static void Bounce(Fighter f, GameSim sim)
        {
            if (!f.IsHero || f.Airborne || !f.Alive) return;
            if (f.State != FighterState.Free && f.State != FighterState.Attack && f.State != FighterState.Dodge) return;
            foreach (var p in sim.Stage.Pads)
            {
                if (!sim.Stage.PadIsUp(p) || Math.Abs(f.Pos.X - p.X) > p.Half || Math.Abs(f.Pos.Z - p.Z) > p.Half) continue;
                if (f.Ground > sim.Stage.Terrain.Base(f.Pos.X) + 0.05f) continue;
                f.Set(FighterState.Free);
                f.Vel.Y = p.Speed; f.AirJumps = sim.Tuning.AirJumps; f.ComboNext = MoveId.Air1;
                sim.Emit(SimEventType.Bounced, f, null, 0);
                return;
            }
        }

        /// <summary>Keeps a fighter on screen and on the belt. Whoever the edge of the screen pushes against something ends up on top of it.</summary>
        public static void Clamp(Fighter f, GameSim sim)
        {
            var wasAir = f.Airborne;
            Limit(f, sim, false);
            Settle(f, wasAir, sim);
        }

        private static void Limit(Fighter f, GameSim sim, bool step)
        {
            var t = sim.Tuning; var ground = sim.Stage.Terrain;
            var lo = sim.Stage.CameraX - t.HalfWidth + f.BodyHalf.X + t.EdgeMargin;
            var hi = sim.Stage.CameraX + t.HalfWidth - f.BodyHalf.X - t.EdgeMargin;
            var outside = false;
            if (f.Entering)
            {
                // Walking in from off screen. Whoever takes too long is drawn in, so nobody can be stranded out there.
                outside = f.Pos.X < lo || f.Pos.X > hi;
                if (!outside) f.EnterTicks = 0;
                else if (step && f.EnterTicks > 1) f.EnterTicks--;
                else if (step) f.Pos.X = MathS.Toward(f.Pos.X, MathS.Clamp(f.Pos.X, lo, hi), 0.2f);
            }
            if (!outside) f.Pos.X = MathS.Clamp(f.Pos.X, lo, hi);
            f.Pos.Z = MathS.Clamp(f.Pos.Z, ground.ZMin(f.Pos.X), ground.ZMax(f.Pos.X));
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
                if (a.Flying != b.Flying || !a.Flying && (a.Airborne || b.Airborne)) continue;
                var dx = b.Pos.X - a.Pos.X; var dz = b.Pos.Z - a.Pos.Z;
                if (Math.Abs(dx) > 0.8f || Math.Abs(dz) > 0.5f) continue;
                var push = dz >= 0 ? 0.015f : -0.015f;
                Nudge(a, -push, sim); Nudge(b, push, sim);
            }
        }

        private static void Nudge(Fighter f, float dz, GameSim sim)
        {
            var bumped = f.Bumped;
            Slide(f, 0f, dz, sim);
            f.Bumped = bumped; // Being jostled is not walking into something.
            Clamp(f, sim);
        }
    }
}
