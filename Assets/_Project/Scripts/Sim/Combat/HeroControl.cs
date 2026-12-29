using System;

namespace PencilCase.Sim
{
    public static class HeroControl
    {
        private const float Dead = 0.35f;

        public static void Tick(PlayerSlot s, in PlayerCommand c, GameSim sim)
        {
            var f = s.Body;
            var t = sim.Tuning;
            s.Buffer.Push(c, t);

            // Read before honouring hitstop, so a panic Block or Dodge comes out even on the frame a hit lands.
            if (TryStartAction(s, c, sim)) f.Freeze = 0;
            if (f.Invuln > 0) f.Invuln--;
            f.SinceDodgeInvuln++;
            if (f.Freeze > 0) { f.Freeze--; return; }

            s.Buffer.Tick();
            if (f.FreezeCooldown > 0) f.FreezeCooldown--;
            f.StateTicks++;
            f.SinceHitstun++;
            Advance(s, c, sim);
        }

        private static bool TryStartAction(PlayerSlot s, in PlayerCommand c, GameSim sim)
        {
            var f = s.Body; var t = sim.Tuning; var b = s.Buffer;

            // Presses right after a dodge starts are leftover mashing, not a request to dash-attack.
            if (f.State == FighterState.Dodge && f.StateTicks < t.DashAttackFrom) b.Drop(Btn.Attack);

            if (b.Peek(Btn.Special, t, out var sp) && s.Meter >= t.MeterMax && sim.UltimateIsUseful() &&
                CancelRules.Allows(f, HeroAction.Ultimate, t))
            {
                b.Consume(sp.Age); StartUltimate(s, sim); return true;
            }

            // A waiting Guard press wins: leftover mashing must not eat a panic Block.
            if (f.State == FighterState.Dodge && !b.Peek(Btn.Guard, t, out _) && b.Peek(Btn.Attack, t, out var da) && CancelRules.Allows(f, HeroAction.DashAttack, t))
            {
                b.Consume(da.Age); StartAttack(s, MoveId.DashAttack, da, sim); return true;
            }

            if (b.Peek(Btn.Guard, t, out var g))
            {
                var dir = Math.Abs(g.X) > Dead || Math.Abs(g.Z) > Dead;
                if (dir && CancelRules.Allows(f, HeroAction.Dodge, t)) { b.Consume(g.Age); StartDodge(f, g.X, g.Z, t); return true; }
                if (!dir && f.State != FighterState.Block && CancelRules.Allows(f, HeroAction.Block, t))
                {
                    b.Consume(g.Age); StartBlock(f); return true;
                }
            }

            // Pushing the stick while blocking rolls out of the block.
            if (f.State == FighterState.Block)
            {
                var mag = Math.Max(Math.Abs(c.MoveX), Math.Abs(c.MoveZ));
                if (mag < Dead) f.StickWasNeutral = true;
                else if (f.StickWasNeutral && mag > 0.5f) { StartDodge(f, c.MoveX, c.MoveZ, t); return true; }
            }

            if (b.Peek(Btn.Jump, t, out var j) && CancelRules.Allows(f, HeroAction.Jump, t))
            {
                b.Consume(j.Age); StartJump(f, t); return true;
            }

            if (b.Peek(Btn.Special, t, out sp) && CancelRules.Allows(f, HeroAction.Special, t))
            {
                b.Consume(sp.Age); StartAttack(s, MoveId.Spin, sp, sim); return true;
            }

            if (b.Peek(Btn.Attack, t, out var a) && CancelRules.Allows(f, HeroAction.Attack, t))
            {
                b.Consume(a.Age); StartAttack(s, NextAttack(f, a, sim.Content), a, sim); return true;
            }
            return false;
        }

        private static MoveId NextAttack(Fighter f, in Press p, GameContent content)
        {
            if (f.Airborne)
            {
                if (p.Flick < 0) return MoveId.Dive;
                var nextAir = f.State == FighterState.Attack ? f.Move.Next : f.ComboNext;
                return content.HeroMove(nextAir).Air ? nextAir : MoveId.Air1;
            }
            if (p.Flick > 0) return MoveId.Launcher;
            if (p.Flick < 0) return MoveId.Sweep;
            var next = f.State == FighterState.Attack ? f.Move.Next : f.ComboNext;
            return content.HeroMove(next).Air ? MoveId.Jab1 : next;
        }

        private static void StartAttack(PlayerSlot s, MoveId id, in Press p, GameSim sim)
        {
            var f = s.Body; var t = sim.Tuning;
            if (Math.Abs(p.X) > Dead) f.Facing = p.X > 0 ? 1 : -1;
            Assist(f, Math.Abs(p.X) > Dead, sim);
            f.StartMove(sim.Content.HeroMove(id));
            f.ComboNext = f.Move.Next;
            f.ComboMemory = t.ComboMemory;
            if (id == MoveId.Dive) f.Vel = new Vec3(f.Facing * 3f, -16f, 0f);
            else if (!f.Airborne) f.Vel = new Vec3(0, 0, 0);
        }

        /// <summary>Turns toward the closest enemy and lines up depth a little, so near misses still land.</summary>
        private static void Assist(Fighter f, bool facingChosen, GameSim sim)
        {
            var t = sim.Tuning;
            f.SlideZ = 0f;
            Fighter best = null; var bestScore = float.MaxValue;
            foreach (var e in sim.Fighters)
            {
                if (e.IsHero || !e.CanBeHit) continue;
                var dx = e.Pos.X - f.Pos.X; var dz = e.Pos.Z - f.Pos.Z;
                if (Math.Abs(dx) > t.AssistRangeX || Math.Abs(dz) > t.AssistRangeZ) continue;
                if (facingChosen && dx * f.Facing < -0.2f) continue;
                var score = Math.Abs(dx) + Math.Abs(dz) * 1.5f;
                if (score < bestScore) { bestScore = score; best = e; }
            }
            if (best == null) return;
            if (!facingChosen && Math.Abs(best.Pos.X - f.Pos.X) > 0.05f) f.Facing = best.Pos.X > f.Pos.X ? 1 : -1;
            f.SlideZ = MathS.Clamp(best.Pos.Z - f.Pos.Z, -t.AssistSlideZ, t.AssistSlideZ);
        }

        private static void StartDodge(Fighter f, float x, float z, Tuning t)
        {
            var len = (float)Math.Sqrt(x * x + z * z);
            if (len < 0.001f) { x = f.Facing; z = 0; len = 1; }
            if (Math.Abs(x) > Dead) f.Facing = x > 0 ? 1 : -1;
            f.Set(FighterState.Dodge);
            f.Vel = new Vec3(x / len * t.DodgeSpeed, f.Vel.Y, z / len * t.DodgeSpeed * 0.7f);
            f.ComboNext = MoveId.Jab1;
            // Always moves, but invincibility has to recharge, so dodge spam is not a permanent shield.
            if (f.SinceDodgeInvuln >= t.DodgeInvulnRecharge)
            {
                f.SinceDodgeInvuln = 0;
                f.Invuln = Math.Max(f.Invuln, t.DodgeInvulnTicks);
            }
        }

        private static void StartBlock(Fighter f)
        {
            f.Set(FighterState.Block);
            f.StickWasNeutral = false;
            f.ComboNext = MoveId.Jab1;
            f.Vel = new Vec3(0, f.Vel.Y, 0);
        }

        private static void StartJump(Fighter f, Tuning t)
        {
            if (f.Airborne) f.AirJumps--;
            f.Set(FighterState.Free);
            f.Vel.Y = t.JumpVelocity;
            f.ComboNext = MoveId.Air1;
        }

        private static void StartUltimate(PlayerSlot s, GameSim sim)
        {
            var f = s.Body;
            s.Meter = 0;
            f.Set(FighterState.Ultimate);
            f.Vel = new Vec3(0, 0, 0);
            f.UltimateFired = false;
            foreach (var e in sim.Fighters) if (!e.IsHero && e.Alive) e.Freeze = Math.Max(e.Freeze, sim.Tuning.UltimateFireTick);
            sim.Emit(SimEventType.UltimateStarted, f, f, 0);
        }

        private static void Advance(PlayerSlot s, in PlayerCommand c, GameSim sim)
        {
            var f = s.Body; var t = sim.Tuning;
            var guardHeld = (c.Held & Btn.Guard) != 0;
            switch (f.State)
            {
                case FighterState.Free:
                    if (f.ComboMemory > 0 && --f.ComboMemory == 0) f.ComboNext = MoveId.Jab1;
                    f.Vel.X = c.MoveX * t.RunSpeed * f.Stats.MoveSpeed;
                    f.Vel.Z = c.MoveZ * t.DepthSpeed * f.Stats.MoveSpeed;
                    if (Math.Abs(c.MoveX) > Dead) f.Facing = c.MoveX > 0 ? 1 : -1;
                    break;

                case FighterState.Attack:
                    f.PrevMoveTime = f.MoveTime;
                    f.MoveTime += f.Stats.AttackSpeed;
                    if (f.Move.Id != MoveId.Dive)
                    {
                        var lunging = f.MoveTime > f.Move.LungeFrom && f.PrevMoveTime < f.Move.LungeTo;
                        if (!f.Airborne) f.Vel.X = lunging ? f.Facing * f.Move.LungeSpeed : 0f;
                        f.Vel.Z = 0f;
                        if (f.SlideZ != 0f)
                        {
                            var step = MathS.Clamp(f.SlideZ, -0.12f, 0.12f);
                            f.Pos.Z += step; f.SlideZ -= step;
                        }
                    }
                    if (f.MoveTime >= f.Move.Duration) f.Set(FighterState.Free);
                    break;

                case FighterState.Dodge:
                    f.Vel.X *= 0.94f; f.Vel.Z *= 0.94f;
                    if (f.StateTicks >= t.DodgeTicks) { if (guardHeld) StartBlock(f); else f.Set(FighterState.Free); }
                    break;

                case FighterState.Block:
                    f.Vel.X *= 0.85f; f.Vel.Z = 0;
                    if (!guardHeld && f.StateTicks >= t.BlockMinTicks) f.Set(FighterState.Free);
                    break;

                case FighterState.Hitstun:
                    f.Vel.X *= 0.88f; f.Vel.Z = 0;
                    f.SinceHitstun = 0;
                    if (--f.StunTicks <= 0) f.Set(FighterState.Free);
                    break;

                case FighterState.Launched:
                    f.Invuln = Math.Max(f.Invuln, 2);
                    break;

                case FighterState.Knockdown:
                    f.Vel.X *= 0.8f; f.Vel.Z = 0;
                    if (f.StateTicks >= t.KnockdownTicks)
                    {
                        f.Invuln = Math.Max(f.Invuln, t.HeroRecoverInvuln);
                        f.SinceHitstun = 9999;
                        if (guardHeld) StartBlock(f); else f.Set(FighterState.Free);
                    }
                    break;

                case FighterState.Ultimate:
                    if (!f.UltimateFired && f.StateTicks >= t.UltimateFireTick) { f.UltimateFired = true; sim.FireUltimate(s); }
                    if (f.StateTicks >= t.UltimateTicks) { f.Invuln = Math.Max(f.Invuln, t.UltimateAfterInvuln); f.Set(FighterState.Free); }
                    break;

                case FighterState.Downed:
                    f.Vel.X *= 0.8f; f.Vel.Z = 0;
                    break;
            }
        }
    }
}
