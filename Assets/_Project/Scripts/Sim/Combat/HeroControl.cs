using System;

namespace PencilCase.Sim
{
    public static class HeroControl
    {
        private const float Dead = 0.35f;

        private static int Side(float x) => Math.Abs(x) > Dead ? Math.Sign(x) : 0;

        public static void Tick(PlayerSlot s, in PlayerCommand c, GameSim sim)
        {
            var f = s.Body;
            var t = sim.Tuning;
            s.Buffer.Push(c, t);
            f.Wish(Side(c.MoveX), t.WiggleTicks); // Before anything can turn, whatever the hero is doing.
            if ((c.Pressed & Btn.Special) != 0 && s.Meter < t.MeterMax) RefuseUltimate(s, sim);

            // Read before honouring hitstop, so a panic Block or Dodge comes out even on the frame a hit lands.
            if (TryStartAction(s, c, sim)) f.Freeze = 0;
            if (f.Invuln > 0) f.Invuln--;
            f.SinceDodgeInvuln++;
            if (f.Freeze > 0) { f.Freeze--; return; }

            s.Buffer.Tick();
            if (f.FreezeCooldown > 0) f.FreezeCooldown--;
            f.StateTicks++;
            f.SinceHitstun++;
            f.SinceSteer++;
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
                b.Consume(da.Age); StartAttack(s, MoveId.DashAttack, da, c.MoveX, sim); return true;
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

            if (b.Peek(Btn.Attack, t, out var a) && CancelRules.Allows(f, HeroAction.Attack, t))
            {
                b.Consume(a.Age); StartAttack(s, NextAttack(f, a, sim.Content), a, c.MoveX, sim); return true;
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

        private static void StartAttack(PlayerSlot s, MoveId id, in Press p, float stickX, GameSim sim)
        {
            var f = s.Body; var t = sim.Tuning;
            // Where the stick is now beats where it was when the button went down.
            var side = Side(stickX) != 0 ? Side(stickX) : Side(p.X);
            // Swapping keys too fast to mean either side: keep swinging the way it already faces.
            if (side != 0 && !f.Wiggling) f.Facing = side;
            var move = sim.Content.HeroMove(id);
            Assist(f, move, sim);
            f.StartMove(move);
            f.ComboNext = f.Move.Next;
            f.ComboMemory = t.ComboMemory;
            if (id == MoveId.Dive) f.Vel = new Vec3(0f, -16f, 0f);
            else if (!f.Airborne) f.Vel = new Vec3(0, 0, 0);
        }

        /// <summary>
        /// Lines up depth a little with the closest enemy in front, so near misses still land. Never turns the hero:
        /// attacks always go the way the player is facing.
        /// </summary>
        private static void Assist(Fighter f, MoveDef move, GameSim sim)
        {
            var t = sim.Tuning;
            f.SlideZ = 0f;
            Fighter best = null; var bestScore = float.MaxValue;
            foreach (var e in sim.Fighters)
            {
                if (e.IsHero || !e.CanBeHit) continue;
                var dx = e.Pos.X - f.Pos.X; var dz = e.Pos.Z - f.Pos.Z;
                if (Math.Abs(dx) > t.AssistRangeX || Math.Abs(dz) > t.AssistRangeZ) continue;
                if (dx * f.Facing < -0.2f || !HitResolver.Reaches(f, move.Hits[0], e, t)) continue;
                var score = Math.Abs(dx) + Math.Abs(dz) * 1.5f;
                if (score < bestScore) { bestScore = score; best = e; }
            }
            if (best == null) return;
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

        /// <summary>Too early: the hero carries on as if nothing was pressed, and only the HUD answers.</summary>
        private static void RefuseUltimate(PlayerSlot s, GameSim sim)
        {
            // Forgotten at once, so the Ultimate never goes off by itself a moment after being refused.
            s.Buffer.Drop(Btn.Special);
            // Tapping again during the Ultimate is excitement, not a mistake.
            if (s.Vital == Vital.Standing && s.Body.State != FighterState.Ultimate) sim.Emit(SimEventType.UltimateNotReady, s.Body, null, 0);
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

        /// <summary>
        /// Full speed on both axes when moving diagonally. The camera flattens depth, so without this a diagonal
        /// barely looks like one.
        /// </summary>
        private static void Walk(in PlayerCommand c, out float x, out float z)
        {
            var big = Math.Max(Math.Abs(c.MoveX), Math.Abs(c.MoveZ));
            var k = big < 0.001f ? 0f : Math.Min(1f, (float)Math.Sqrt(c.MoveX * c.MoveX + c.MoveZ * c.MoveZ)) / big;
            x = c.MoveX * k; z = c.MoveZ * k;
        }

        private static bool EnemyAhead(Fighter f, GameSim sim)
        {
            foreach (var e in sim.Fighters)
            {
                if (e.IsHero || !e.Alive || Math.Abs(e.Pos.Z - f.Pos.Z) > 0.9f) continue;
                var ahead = (e.Pos.X - f.Pos.X) * f.Facing;
                if (ahead > -0.3f && ahead < 1.3f + e.BodyHalf.X) return true;
            }
            return false;
        }

        /// <summary>Turns at once in the middle of a swing. Only the few ticks that are actually hitting are fixed.</summary>
        private static void Steer(Fighter f, in PlayerCommand c, Tuning t)
        {
            if (f.Wiggling || Math.Abs(c.MoveX) <= Dead || c.MoveX * f.Facing > 0f) return;
            if (f.Move.Id == MoveId.DashAttack || f.Move.Id == MoveId.Dive || f.SinceSteer < t.SteerRest) return;
            foreach (var h in f.Move.Hits) if (f.IsActive(h)) return;
            f.Facing = -f.Facing;
            f.SinceSteer = 0;
        }

        private static void Advance(PlayerSlot s, in PlayerCommand c, GameSim sim)
        {
            var f = s.Body; var t = sim.Tuning;
            var guardHeld = (c.Held & Btn.Guard) != 0;
            switch (f.State)
            {
                case FighterState.Free:
                    if (f.ComboMemory > 0 && --f.ComboMemory == 0) f.ComboNext = MoveId.Jab1;
                    Walk(c, out var walkX, out var walkZ);
                    f.Vel.X = walkX * t.RunSpeed * f.Stats.MoveSpeed;
                    f.Vel.Z = walkZ * t.DepthSpeed * f.Stats.MoveSpeed;
                    f.FaceWish(Side(c.MoveX));
                    break;

                case FighterState.Attack:
                    Steer(f, c, t);
                    f.PrevMoveTime = f.MoveTime;
                    f.MoveTime += f.Stats.AttackSpeed;
                    // An attack only carries the hero forward while the player is pushing that way.
                    var pushing = c.MoveX * f.Facing > Dead;
                    if (f.Move.Id == MoveId.Dive) f.Vel.X = pushing ? f.Facing * 3f : 0f;
                    else
                    {
                        var lunging = pushing && f.MoveTime > f.Move.LungeFrom && f.PrevMoveTime < f.Move.LungeTo;
                        Walk(c, out var stepX, out var stepZ);
                        var share = f.Move.Id == MoveId.DashAttack ? 0f : t.AttackMove * f.Stats.MoveSpeed;
                        // Never strolls through the enemy it is hitting, or the rest of the combo would miss.
                        if (stepX * f.Facing > 0f && EnemyAhead(f, sim)) stepX = 0f;
                        if (!f.Airborne) f.Vel.X = (lunging ? f.Facing * f.Move.LungeSpeed : 0f) + stepX * t.RunSpeed * share;
                        f.Vel.Z = stepZ * t.DepthSpeed * share;
                        if (f.SlideZ != 0f)
                        {
                            var step = MathS.Clamp(f.SlideZ, -0.12f, 0.12f);
                            Motor.Slide(f, 0f, step, sim); f.SlideZ -= step;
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
