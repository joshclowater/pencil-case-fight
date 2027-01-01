using System;

namespace PencilCase.Sim
{
    /// <summary>Downed, revive, drop-in and shared heals.</summary>
    public static class PartyRules
    {
        /// <summary>Where the first, second, third and fourth player begin a run. The opening scene ends with them right here.</summary>
        public static readonly float[] StartSpots = { -4f, -5.8f, -2.2f, -0.4f };

        public static void Tick(GameSim sim)
        {
            var t = sim.Tuning;
            foreach (var s in sim.Slots)
            {
                if (!s.Occupied) continue;
                if (s.Body.MaxHp != t.MaxHp && s.Body.MaxHp > 0f) { s.Body.Hp *= t.MaxHp / s.Body.MaxHp; s.Body.MaxHp = t.MaxHp; }
                if (s.Vital == Vital.Downed)
                {
                    var helper = NearestHelper(s, sim);
                    s.BeingRevived = helper != null;
                    if (helper != null)
                    {
                        // The countdown waits while someone is helping, and progress is never lost.
                        if (++s.ReviveTicks < t.ReviveTicks) continue;
                        StandUp(s, t.ReviveHp, sim);
                        helper.Stats.Revives++;
                        sim.Emit(SimEventType.Revived, s.Body, helper.Body, 0);
                    }
                    else if (--s.DownedTicks <= 0)
                    {
                        s.Vital = Vital.Out;
                        s.OutTicks = t.OutTicks;
                        sim.Fighters.Remove(s.Body);
                    }
                }
                else if (s.Vital == Vital.Out && --s.OutTicks <= 0) DropIn(s, t.ReviveHp, sim);
            }
        }

        private static PlayerSlot NearestHelper(PlayerSlot down, GameSim sim)
        {
            PlayerSlot best = null; var bestD = sim.Tuning.ReviveRadius * sim.Tuning.ReviveRadius;
            foreach (var s in sim.Slots)
            {
                if (s == down || !s.Standing) continue;
                var dx = s.Body.Pos.X - down.Body.Pos.X; var dz = s.Body.Pos.Z - down.Body.Pos.Z;
                var d = dx * dx + dz * dz;
                if (d <= bestD) { bestD = d; best = s; }
            }
            return best;
        }

        public static void GoDown(PlayerSlot s, GameSim sim)
        {
            s.Vital = Vital.Downed;
            s.DownedTicks = sim.Tuning.DownedTicks;
            s.ReviveTicks = 0;
            s.BeingRevived = false;
            s.Buffer.Clear();
            s.Body.Hp = 0;
            s.Body.Freeze = 0;
            s.Body.Set(FighterState.Downed);
            sim.Emit(SimEventType.Downed, s.Body, null, 0);
        }

        /// <summary>Back on their feet where they lie.</summary>
        public static void StandUp(PlayerSlot s, float hpShare, GameSim sim)
        {
            if (s.Vital == Vital.Out) { DropIn(s, hpShare, sim); return; }
            var f = s.Body;
            ResetBody(f, sim.Tuning);
            f.Hp = f.MaxHp * hpShare;
            f.Invuln = sim.Tuning.DropInInvuln;
            s.Vital = Vital.Standing; s.BeingRevived = false; s.ReviveTicks = 0;
            s.Buffer.Clear();
        }

        /// <summary>Lands next to the group, always inside the current camera view and so inside the arena. Standing means already there.</summary>
        public static void DropIn(PlayerSlot s, float hpShare, GameSim sim, bool standing = false)
        {
            var t = sim.Tuning; var f = s.Body;
            var at = FreeSpot(s, sim);
            ResetBody(f, t);
            f.MaxHp = t.MaxHp;
            f.Hp = t.MaxHp * hpShare;
            f.Stats = sim.Heroes[s.HeroIndex];
            f.Ground = sim.Stage.Terrain.Floor(at.X, at.Z);
            f.Pos = new Vec3(at.X, f.Ground + (standing ? 0f : 3f), at.Z);
            f.Vel = new Vec3(0, 0, 0);
            f.Facing = 1;
            f.Invuln = standing ? 0 : t.DropInInvuln;
            Motor.Clamp(f, sim);
            f.PrevPos = f.Pos;
            s.InputIdleTicks = 0;
            s.Vital = Vital.Standing; s.BeingRevived = false; s.ReviveTicks = 0;
            s.Buffer.Clear();
            if (!sim.Fighters.Contains(f)) sim.Fighters.Add(f);
            if (!standing) sim.Emit(SimEventType.DroppedIn, f, null, 0);
        }

        /// <summary>The closest gap beside a standing teammate, so arrivals never land in a pile.</summary>
        private static Vec3 FreeSpot(PlayerSlot s, GameSim sim)
        {
            var t = sim.Tuning;
            float x = sim.Stage.CameraX - 4f, z = sim.Stage.Terrain.Middle(sim.Stage.CameraX - 4f);
            foreach (var o in sim.Slots) if (o != s && o.Standing) { x = o.Body.Pos.X; z = o.Body.Pos.Z; break; }
            var edge = t.HalfWidth - s.Body.BodyHalf.X - t.EdgeMargin;
            for (var step = 0; step < 12; step++)
            {
                var side = step % 2 == 0 ? 1f : -1f;
                var tryX = x + side * ((step + 1) / 2) * 1.8f;
                if (Math.Abs(tryX - sim.Stage.CameraX) > edge) continue;
                var free = true;
                foreach (var o in sim.Slots) free &= o == s || !o.Standing || Math.Abs(o.Body.Pos.X - tryX) >= 1.6f;
                if (free) return new Vec3(tryX, 0, z);
            }
            return new Vec3(x, 0, z);
        }

        public static void EnterOut(PlayerSlot s, GameSim sim)
        {
            s.Vital = Vital.Out;
            s.OutTicks = sim.Tuning.OutTicks;
            sim.Fighters.Remove(s.Body);
        }

        private static void ResetBody(Fighter f, Tuning t)
        {
            f.Set(FighterState.Free);
            f.Freeze = 0; f.FreezeCooldown = 0; f.Invuln = 0; f.ComboHits = 0; f.JuggleDone = false;
            f.AirJumps = t.AirJumps; f.SinceHitstun = 9999; f.SinceDodgeInvuln = 9999;
            f.ComboNext = MoveId.Jab1; f.ComboMemory = 0; f.SlideZ = 0; f.GlideX = f.GlideZ = 0;
        }

        /// <summary>One pickup heals everyone who is standing, so there is never a reason to race for it.</summary>
        public static bool TryHealTeam(PlayerSlot collector, GameSim sim)
        {
            var t = sim.Tuning;
            var anyoneHurt = false;
            foreach (var s in sim.Slots) anyoneHurt |= CanHeal(s) && s.Body.Hp < s.Body.MaxHp;
            if (!anyoneHurt) return false;
            foreach (var s in sim.Slots)
            {
                if (!CanHeal(s)) continue;
                var gain = Math.Min(t.PickupHeal, s.Body.MaxHp - s.Body.Hp);
                s.Body.Hp += gain;
                if (s != collector) collector.Stats.TeamHeals += gain;
                sim.Emit(SimEventType.Healed, s.Body, collector.Body, gain);
            }
            return true;
        }

        private static bool CanHeal(PlayerSlot s) => s.Occupied && s.Vital == Vital.Standing;
    }
}
