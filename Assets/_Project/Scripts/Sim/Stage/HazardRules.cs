using System;

namespace PencilCase.Sim
{
    /// <summary>
    /// Everything that flies, rolls or spreads. Each kind can be blocked, and each has one obvious way out: step off the
    /// ring on the floor, or jump.
    /// </summary>
    public static class HazardRules
    {
        /// <summary>How far outside the screen things start, so there is always time to see them coming.</summary>
        private const float Lead = 4f;
        private const float ChalkArc = 2.6f;
        /// <summary>Between two things thrown side by side. Wide enough to stand between them.</summary>
        private const float LaneGap = 2.2f;

        /// <summary>Lets go of whatever the current move throws.</summary>
        public static void Throw(Fighter f, GameSim sim)
        {
            var kind = f.Move.Throws; var def = sim.Content.Hazard(kind); var ground = sim.Stage.Terrain;
            switch (def.Motion)
            {
                case HazardMotion.Ring:
                    // Always along the floor, even from on top of the books, so that one jump clears it.
                    Add(kind, new Vec3(f.Pos.X + f.Facing * 1.2f, ground.Base(f.Pos.X), f.Pos.Z), 0, sim, f);
                    break;
                case HazardMotion.Straight:
                    // One down the lane of whoever it is meant for, and any others beside it, on the side with more room.
                    var x = f.Pos.X + f.Facing * 0.8f; var side = f.Aim.Z < ground.Middle(x) ? 1f : -1f;
                    for (var i = 0; i < (f.Move.ThrowGap > 0 ? 1 : Math.Max(1, f.Move.ThrowCount)); i++)
                        Add(kind, new Vec3(x, ground.Base(x) + def.Height, MathS.Clamp(f.Aim.Z + side * LaneGap * i, ground.ZMin(x), ground.ZMax(x))), f.Facing, sim, f);
                    break;
                default:
                    Add(kind, new Vec3(f.Pos.X + f.Facing * 0.5f, f.Pos.Y + 1.9f, f.Pos.Z), 0, sim, f).Target = f.Aim;
                    break;
            }
        }

        /// <summary>Comes in from the right edge of the screen.</summary>
        public static void Roll(HazardKind kind, float z, GameSim sim)
        {
            var x = sim.Stage.CameraX + sim.Tuning.HalfWidth + Lead;
            Add(kind, new Vec3(x, sim.Stage.Terrain.Base(x) + sim.Content.Hazard(kind).Height, z), -1, sim, null);
        }

        private static Hazard Add(HazardKind kind, Vec3 at, int way, GameSim sim, Fighter from)
        {
            var def = sim.Content.Hazard(kind);
            var h = new Hazard { Id = sim.NextId(), Def = def, Pos = at, PrevPos = at, From = at, Target = at };
            h.Vel = new Vec3(way * def.Speed, 0, 0);
            sim.Hazards.Add(h);
            sim.Emit(SimEventType.HazardSpawned, h.Id, from, (float)kind, at);
            return h;
        }

        public static void Tick(GameSim sim)
        {
            foreach (var h in sim.Hazards)
            {
                h.Age++;
                h.PrevPos = h.Pos;
                switch (h.Def.Motion)
                {
                    case HazardMotion.Lob: Lob(h, sim); break;
                    case HazardMotion.Ring: Spread(h, sim); break;
                    default: Fly(h, sim); break;
                }
                if (!h.Gone && h.Def.CanBeBatted && Batted(h, sim)) h.Gone = true;
                if (h.Age >= h.Def.Life) h.Gone = true;
            }
            sim.Hazards.RemoveAll(h => h.Gone);
        }

        private static void Lob(Hazard h, GameSim sim)
        {
            var t = Math.Min(1f, h.Age / (float)h.Def.Life);
            h.Pos = new Vec3(h.From.X + (h.Target.X - h.From.X) * t, h.From.Y + (h.Target.Y - h.From.Y) * t + ChalkArc * 4f * t * (1f - t),
                h.From.Z + (h.Target.Z - h.From.Z) * t);
            if (t < 1f) return;
            h.Gone = true;
            sim.Emit(SimEventType.HazardLanded, h.Id, null, (float)h.Kind, h.Pos);
            var half = h.Def.Half;
            foreach (var s in sim.Slots)
            {
                var v = s.Body;
                if (!CanHurt(s, sim) || Math.Abs(v.Pos.X - h.Pos.X) > half.X || Math.Abs(v.Pos.Z - h.Pos.Z) > half.Z || Math.Abs(v.Pos.Y - h.Pos.Y) > half.Y) continue;
                HitResolver.ByHazard(h, v, v.Pos.X >= h.Pos.X ? 1 : -1, sim);
            }
        }

        private static void Fly(Hazard h, GameSim sim)
        {
            h.Pos.X += h.Vel.X * Motor.Dt;
            // Up at once, but down a step only as fast as things fall.
            var floor = sim.Stage.Terrain.Base(h.Pos.X) + h.Def.Height;
            h.Vel.Y -= sim.Tuning.Gravity * Motor.Dt; h.Pos.Y += h.Vel.Y * Motor.Dt;
            if (h.Pos.Y <= floor) { h.Pos.Y = floor; h.Vel.Y = 0f; }
            var way = Math.Sign(h.Vel.X);
            if ((h.Pos.X - sim.Stage.CameraX) * way > sim.Tuning.HalfWidth + 1.5f) { h.Gone = true; return; }
            var box = new Box(h.Pos, h.Def.Half);
            foreach (var s in sim.Slots)
            {
                if (h.Gone || !CanHurt(s, sim) || h.AlreadyHit.Contains(s.Body.Id) || !box.Overlaps(s.Body.Hurtbox)) continue;
                h.AlreadyHit.Add(s.Body.Id);
                HitResolver.ByHazard(h, s.Body, way, sim);
                h.Gone = h.Def.CanBeBatted; // Paper crumples. A marker rolls on.
            }
        }

        private static void Spread(Hazard h, GameSim sim)
        {
            h.PrevRadius = h.Radius;
            h.Radius += h.Def.Speed * Motor.Dt;
            foreach (var s in sim.Slots)
            {
                var v = s.Body;
                if (!CanHurt(s, sim) || h.AlreadyHit.Contains(v.Id)) continue;
                float dx = v.Pos.X - h.Pos.X, dz = v.Pos.Z - h.Pos.Z; var d = (float)Math.Sqrt(dx * dx + dz * dz);
                if (d < h.PrevRadius - h.Def.Half.X || d > h.Radius + h.Def.Half.X) continue;
                if (v.Pos.Y > h.Pos.Y + h.Def.Half.Y) continue; // Jumped over it, or standing on something.
                h.AlreadyHit.Add(v.Id);
                HitResolver.ByHazard(h, v, dx >= 0f ? 1 : -1, sim);
            }
        }

        private static bool CanHurt(PlayerSlot s, GameSim sim) => s.Standing && s.Body.CanBeHit;

        private static bool Batted(Hazard h, GameSim sim)
        {
            var half = h.Def.Motion == HazardMotion.Lob ? new Vec3(0.3f, 0.3f, 0.3f) : h.Def.Half; // Its own half is the splash.
            var box = new Box(h.Pos, half);
            foreach (var s in sim.Slots)
            {
                var a = s.Body;
                if (!s.Standing || a.State != FighterState.Attack) continue;
                foreach (var hit in a.Move.Hits)
                {
                    if (!a.IsActive(hit) || !box.Overlaps(a.HitBox(hit))) continue;
                    sim.Emit(SimEventType.HazardBatted, h.Id, a, (float)h.Kind, h.Pos);
                    return true;
                }
            }
            return false;
        }
    }
}
