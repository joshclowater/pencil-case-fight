using System;

namespace PencilCase.Sim
{
    public static class EnemyBrain
    {
        public static void Tick(Fighter f, GameSim sim)
        {
            var t = sim.Tuning;
            if (f.Invuln > 0) f.Invuln--;
            if (f.Freeze > 0) { f.Freeze--; return; }
            if (f.FreezeCooldown > 0) f.FreezeCooldown--;
            f.StateTicks++;
            switch (f.State)
            {
                case FighterState.Free: Think(f, sim); break;
                case FighterState.Attack: Swing(f, t); break;
                case FighterState.Hitstun:
                    f.Vel.X *= 0.88f; f.Vel.Z = 0;
                    if (--f.StunTicks <= 0) { f.ComboHits = 0; f.Set(FighterState.Free); }
                    break;
                case FighterState.Knockdown:
                    f.Vel.X *= 0.8f; f.Vel.Z = 0;
                    if (f.StateTicks >= t.EnemyKnockdownTicks)
                    {
                        f.ComboHits = 0; f.JuggleDone = false; f.Invuln = t.EnemyWakeInvuln;
                        f.Cooldown = Math.Max(f.Cooldown, 30);
                        f.Set(FighterState.Free);
                    }
                    break;
                case FighterState.Tired:
                    f.Vel = new Vec3(0, f.Vel.Y, 0);
                    if (f.StateTicks >= t.BossTiredTicks) f.Set(FighterState.Free);
                    break;
                case FighterState.Dead:
                    if (!f.Airborne) f.Vel.X *= 0.85f;
                    break;
            }
        }

        private static void Swing(Fighter f, Tuning t)
        {
            f.PrevMoveTime = f.MoveTime;
            f.MoveTime += 1f;
            var lunging = f.MoveTime > f.Move.LungeFrom && f.PrevMoveTime < f.Move.LungeTo;
            f.Vel = new Vec3(lunging ? f.Facing * f.Move.LungeSpeed : 0f, f.Vel.Y, 0f);
            if (f.MoveTime >= f.Move.Duration) f.Set(f.Def.Kind == EnemyKind.Boss ? FighterState.Tired : FighterState.Free);
        }

        private static void Think(Fighter f, GameSim sim)
        {
            var t = sim.Tuning;
            if (f.Cooldown > 0) f.Cooldown--;
            f.BrainTicks++;
            var target = Target(f, sim);
            if (target == null || f.Def.Moves.Length == 0) { f.Vel = new Vec3(0, f.Vel.Y, 0); return; }

            var dx = target.Pos.X - f.Pos.X; var dz = target.Pos.Z - f.Pos.Z;
            f.Wish(Side(dx), t.WiggleTicks);
            f.FaceWish(Side(dx));

            if (f.Def.Kind == EnemyKind.Boss) { BossThink(f, dx, dz, t, sim); return; }

            var mayAttack = f.Cooldown <= 0 && Attackers(sim) < Cap(sim);
            if (mayAttack && !f.Entering && Math.Abs(dx) <= f.Def.AttackRange && Math.Abs(dz) <= 0.35f)
            {
                Begin(f, f.Def.Moves[0], dx, sim);
                return;
            }

            // Only the ones allowed to attack come close. The rest hang back, so a child is never swarmed.
            var gap = mayAttack ? f.Def.AttackRange * 0.75f : 3f + (f.Id % 3) * 0.6f;
            if (f.BrainTicks % 90 == 1) f.WanderZ = sim.Random.Range(-1.2f, 1.2f);
            var side = dx > 0 ? -1f : 1f;
            var goalX = target.Pos.X + side * gap;
            var goalZ = MathS.Clamp(target.Pos.Z + (mayAttack ? 0f : f.WanderZ), 0f, t.Depth);
            Walk(f, goalX, goalZ, 0.15f, mayAttack || f.Entering ? 1f : 0.7f);
        }

        private static void BossThink(Fighter f, float dx, float dz, Tuning t, GameSim sim)
        {
            var charge = f.Pattern % 2 == 1;
            var move = f.Def.Moves[charge ? 1 : 0];
            var ready = f.Cooldown <= 0 && !f.Entering;
            var lined = Math.Abs(dz) <= (charge ? 0.35f : 0.8f) && (charge || Math.Abs(dx) <= f.Def.AttackRange);
            // If a player keeps running, the boss stops chasing after a while and attacks anyway.
            if (ready && (lined || f.BrainTicks > 240)) { f.Pattern++; Begin(f, move, dx, sim); return; }
            var gap = charge ? 5f : f.Def.AttackRange * 0.7f;
            var side = dx > 0 ? -1f : 1f;
            Walk(f, f.Pos.X + dx + side * gap, f.Pos.Z + dz, 0.2f, 1f);
        }

        private static int Side(float dx) => Math.Abs(dx) > 0.1f ? Math.Sign(dx) : 0;

        private static void Begin(Fighter f, MoveDef move, float dx, GameSim sim)
        {
            if (Side(dx) != 0) f.Facing = Side(dx); // Always swings at the hero, even one dancing around it.
            f.Vel = new Vec3(0, f.Vel.Y, 0);
            f.BrainTicks = 0;
            f.StartMove(move);
            f.Cooldown = sim.Random.Range(f.Def.CooldownMin, f.Def.CooldownMax);
        }

        private static void Walk(Fighter f, float x, float z, float slack, float pace)
        {
            var dx = x - f.Pos.X; var dz = z - f.Pos.Z;
            var s = f.Def.Speed * pace;
            f.Vel.X = Math.Abs(dx) > slack ? Math.Sign(dx) * s : 0f;
            f.Vel.Z = Math.Abs(dz) > slack ? Math.Sign(dz) * s * 0.8f : 0f;
        }

        /// <summary>Counted fresh from who is swinging right now. Nothing is handed out, so nothing can leak.</summary>
        private static int Attackers(GameSim sim)
        {
            var n = 0;
            foreach (var e in sim.Fighters) if (!e.IsHero && e.State == FighterState.Attack) n++;
            return n;
        }

        private static int Cap(GameSim sim) =>
            sim.Tuning.AttackersAtOnce[MathS.Clamp(sim.StandingCount, 1, sim.Tuning.AttackersAtOnce.Length) - 1];

        private static Fighter Target(Fighter f, GameSim sim)
        {
            var current = sim.HeroById(f.TargetId);
            if (current != null && --f.Retarget > 0) return current.Body;
            f.Retarget = 60;
            PlayerSlot best = null; var bestScore = float.MaxValue;
            foreach (var s in sim.Slots)
            {
                if (!s.Standing) continue;
                var crowd = 0;
                foreach (var e in sim.Fighters) if (!e.IsHero && e != f && e.Alive && e.TargetId == s.Body.Id) crowd++;
                var score = Math.Abs(s.Body.Pos.X - f.Pos.X) + Math.Abs(s.Body.Pos.Z - f.Pos.Z) + crowd * 1.5f;
                if (score < bestScore) { bestScore = score; best = s; }
            }
            f.TargetId = best?.Body.Id ?? 0;
            return best?.Body;
        }
    }
}
