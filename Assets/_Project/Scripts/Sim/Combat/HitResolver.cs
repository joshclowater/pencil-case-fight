using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    /// <summary>Finds every hit first and applies them after, so trades are fair and slot order never matters.</summary>
    public static class HitResolver
    {
        private struct Pending { public Fighter From, To; public HitDef Hit; public MoveId Move; }

        // Reused between ticks to avoid garbage. Always empty outside Resolve.
        [ThreadStatic] private static List<Pending> _pending;

        public static void Resolve(GameSim sim)
        {
            var pending = _pending ??= new List<Pending>();
            pending.Clear();
            var list = sim.Fighters;
            for (var i = 0; i < list.Count; i++)
            {
                var a = list[i];
                if (a.State != FighterState.Attack || a.Freeze > 0) continue;
                for (var h = 0; h < a.Move.Hits.Length; h++)
                {
                    var hit = a.Move.Hits[h];
                    if (!a.IsActive(hit)) continue;
                    var box = a.HitBox(hit);
                    if (a.IsHero) Smash(a, h, box, sim);
                    if (a.Move.ThrowOnly) continue;
                    for (var k = 0; k < list.Count; k++)
                    {
                        var v = list[k];
                        if (v.IsHero == a.IsHero || !v.CanBeHit || sim.IsAway(v)) continue;
                        var key = v.Id * 8 + h;
                        if (a.AlreadyHit.Contains(key) || !box.Overlaps(v.Hurtbox) || !Reaches(a, hit, v, sim.Tuning)) continue;
                        a.AlreadyHit.Add(key);
                        pending.Add(new Pending { From = a, To = v, Hit = hit, Move = a.Move.Id });
                    }
                }
            }
            foreach (var p in pending) if (p.To.Alive) Apply(p, sim);
            pending.Clear();
        }

        /// <summary>
        /// Between two floors a hit has to get as far as the middle of the body, so nobody is punched in the shins through
        /// the side of a ledge. Uppercuts reach that high, and jumping always gets around it.
        /// </summary>
        public static bool Reaches(Fighter a, HitDef hit, Fighter v, Tuning t) => a.Airborne || v.Airborne || ReachesFloor(a, hit, v, t);

        /// <summary>The same with both of them standing on the floor below them, for deciding whether to climb.</summary>
        public static bool ReachesFloor(Fighter a, HitDef hit, Fighter v, Tuning t)
        {
            var up = v.Ground - a.Ground;
            return Math.Abs(up) <= t.SameFloor || Math.Abs(up + v.BodyHalf.Y - hit.Offset.Y) <= hit.Half.Y;
        }

        /// <summary>Crayon boxes break after a few hits, whoever they come from.</summary>
        private static void Smash(Fighter a, int hit, in Box box, GameSim sim)
        {
            foreach (var b in sim.Stage.Terrain.Blocks)
            {
                if (b.Def.Hits <= 0 || b.Broken) continue;
                var key = -(b.Index + 1) * 8 - hit;
                if (a.AlreadyHit.Contains(key) || !box.Overlaps(sim.Stage.Terrain.BoxOf(b))) continue;
                a.AlreadyHit.Add(key);
                a.Freeze = Math.Max(a.Freeze, 3);
                sim.Stage.HitBlock(b, a);
            }
        }

        /// <summary>Chalk, planes, markers and ink. Blocking stops them like any normal hit.</summary>
        public static void ByHazard(Hazard z, Fighter v, int away, GameSim sim)
        {
            var h = z.Def.Hit; var t = sim.Tuning;
            if (v.State == FighterState.Block)
            {
                v.Vel.X = away * h.KnockX * 0.6f;
                sim.Emit(SimEventType.Blocked, v, null, 0);
                return;
            }
            sim.Emit(SimEventType.Hit, v, null, h.Damage);
            sim.Hurt(v, null, h.Damage);
            if (v.State == FighterState.Downed) return;
            if (v.Freeze == 0 && v.FreezeCooldown == 0) { v.Freeze = h.Hitstop; v.FreezeCooldown = t.VictimFreezeCooldown; }
            v.Facing = -away;
            HitHero(v, h, away, t);
        }

        /// <summary>
        /// A meatball that came back. It is as big as anything a hero can do: no swing and no stubbornness holds against it, and the
        /// biggest one even leaves a boss dizzy.
        /// </summary>
        public static void ByReturned(Hazard z, Fighter v, int away, GameSim sim)
        {
            var h = z.Def.Back; var t = sim.Tuning; var by = sim.Slots[z.By.Slot].Occupied ? z.By : null;
            if (by != null) sim.CountHit(by);
            sim.Emit(SimEventType.Hit, v, by, h.Damage);
            sim.Hurt(v, by, h.Damage);
            if (v.Armored)
            {
                if (v.Alive && z.Def.BackStun > 0) EnemyBrain.Stun(v, z.Def.BackStun, sim);
                return;
            }
            if (v.Freeze == 0 && v.FreezeCooldown == 0) { v.Freeze = h.Hitstop; v.FreezeCooldown = t.VictimFreezeCooldown; }
            v.Facing = -away;
            if (v.State == FighterState.Dead) { v.Vel = new Vec3(away * Math.Max(5f, h.KnockX), 6f, 0); return; }
            HitEnemy(v, h, away, 1f, sim);
        }

        private static void Apply(in Pending p, GameSim sim)
        {
            Fighter a = p.From, v = p.To; var h = p.Hit; var t = sim.Tuning;
            // In a trade the attacker may already have been knocked out of its own move this tick.
            var stillAttacking = a.State == FighterState.Attack;
            if (stillAttacking) a.Freeze = Math.Max(a.Freeze, h.Hitstop);
            var away = Math.Abs(v.Pos.X - a.Pos.X) < 0.05f || h.Offset.X != 0f ? a.Facing : Math.Sign(v.Pos.X - a.Pos.X);

            if (v.State == FighterState.Block)
            {
                v.Vel.X = away * h.KnockX * 0.6f;
                if (!h.Heavy) { sim.Emit(SimEventType.Blocked, v, a, 0); return; }
                sim.Emit(SimEventType.Blocked, v, a, h.Damage * t.BlockHeavyDamage);
                sim.Hurt(v, a, h.Damage * t.BlockHeavyDamage);
                return;
            }

            if (a.IsHero && a.Airborne && stillAttacking)
            {
                a.AirJumps = Math.Max(a.AirJumps, 1);
                if (p.Move != MoveId.Dive) a.Vel.Y = Math.Max(a.Vel.Y, t.AirHitFloat);
            }
            if (a.IsHero) { sim.AddMeter(a, h.Meter); sim.CountHit(a); }

            var shrugs = v.ShrugsOff(h); // Asked first, because being hurt can change its state.
            var damage = h.Damage * a.Stats.AttackPower * (shrugs && !v.Armored && v.Def.Stubborn ? t.StubbornDamage : 1f);
            sim.Emit(SimEventType.Hit, v, a, damage);
            sim.Hurt(v, a, damage);
            if (v.State == FighterState.Downed) return;
            if (shrugs && !v.Armored && v.State != FighterState.Dead) sim.Emit(SimEventType.Resisted, v, a, h.Damage);
            if (v.Armored) return; // No flinch and no freeze: four mashing players must not be able to pause the boss.

            // It keeps swinging. Not even hitstop slows it, or mashing would still hold it off.
            if (shrugs && v.State != FighterState.Dead) return;

            // A victim's hitstop cannot be extended or restarted at once, so a crowd cannot freeze it in place.
            if (v.Freeze == 0 && v.FreezeCooldown == 0) { v.Freeze = h.Hitstop; v.FreezeCooldown = t.VictimFreezeCooldown; }
            v.Facing = -away;

            if (v.State == FighterState.Dead) { v.Vel = new Vec3(away * Math.Max(5f, h.KnockX), 6f, 0); return; }
            if (v.IsHero) HitHero(v, h, away, t); else HitEnemy(v, h, away, a.Stats.AttackPower, sim);
        }

        private static void HitHero(Fighter v, HitDef h, int away, Tuning t)
        {
            var again = v.State == FighterState.Hitstun || v.SinceHitstun < t.HeroSecondHitWindow;
            if (again || v.Airborne || h.Heavy)
            {
                // A second quick hit knocks a hero down with full protection, so nobody gets stun-locked.
                v.Set(FighterState.Launched);
                v.Vel = new Vec3(away * Math.Max(4f, h.KnockX), 5f, 0);
                v.Invuln = Math.Max(v.Invuln, 2);
                return;
            }
            v.Set(FighterState.Hitstun);
            v.StunTicks = Math.Min(h.Hitstun, t.MaxHeroHitstun);
            v.SinceHitstun = 0;
            v.Vel = new Vec3(away * h.KnockX, 0, 0);
        }

        private static void HitEnemy(Fighter v, HitDef h, int away, float power, GameSim sim)
        {
            var t = sim.Tuning;
            v.ComboHits++; v.Dizzy = false; v.Dropping = false;
            var knock = away * h.KnockX * power;
            var cap = t.JuggleCap + t.JuggleCapPerExtraPlayer * (Math.Max(1, sim.OccupiedCount) - 1);
            if (v.ComboHits >= cap)
            {
                v.JuggleDone = true;
                v.Set(FighterState.Launched);
                v.Vel = new Vec3(away * 6f, Math.Max(4f, v.Vel.Y), 0);
                return;
            }
            if (v.Airborne || h.LaunchY != 0f)
            {
                var decay = (float)Math.Pow(t.JuggleLaunchDecay, v.ComboHits - 1);
                float vy;
                if (h.LaunchY < 0f) vy = v.Airborne ? h.LaunchY : 3f;
                else vy = (h.LaunchY > 0f ? h.LaunchY * (1f + (power - 1f) * 0.5f) : t.JugglePop) * decay;
                v.Set(FighterState.Launched);
                v.Vel = new Vec3(knock, vy, 0);
                return;
            }
            v.Set(FighterState.Hitstun);
            v.StunTicks = h.Hitstun;
            v.Vel = new Vec3(knock, 0, 0);
        }
    }
}
