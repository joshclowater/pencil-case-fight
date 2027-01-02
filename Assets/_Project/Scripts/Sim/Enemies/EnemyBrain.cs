using System;

namespace PencilCase.Sim
{
    public static class EnemyBrain
    {
        /// <summary>How long an enemy looks at an obstacle before hopping over it.</summary>
        private const int HopAfter = 6;
        private const float LittleHop = 5.5f;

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
                case FighterState.Attack: Swing(f, sim); break;
                case FighterState.Hitstun:
                    f.Vel.X *= 0.88f; f.Vel.Z = 0;
                    if (--f.StunTicks <= 0) { f.ComboHits = 0; f.Set(FighterState.Free); }
                    break;
                case FighterState.Knockdown:
                    f.Vel.X *= 0.8f; f.Vel.Z = 0;
                    if (f.StateTicks >= t.EnemyKnockdownTicks)
                    {
                        f.ComboHits = 0; f.JuggleDone = false; f.Invuln = t.EnemyWakeInvuln;
                        // Gets up swinging while it still cannot be hit, or one combo after another would hold it down for ever.
                        // A stubborn one does not need the help.
                        f.Cooldown = f.Def.Stubborn ? Math.Max(f.Cooldown, 30) : Math.Min(f.Cooldown, 6);
                        f.Set(FighterState.Free);
                    }
                    break;
                case FighterState.Tired:
                    f.Vel = new Vec3(0, f.Vel.Y, 0);
                    if (f.StateTicks >= f.TiredFor) { f.Dizzy = false; f.Set(FighterState.Free); }
                    break;
                case FighterState.Roar:
                    f.Vel = new Vec3(0, f.Vel.Y, 0);
                    if (f.StateTicks >= t.BossRoarTicks) f.Set(FighterState.Free);
                    break;
                case FighterState.Dead:
                    if (!f.Airborne) f.Vel.X *= 0.85f;
                    break;
            }
        }

        // ---- Attacks ----

        private static void Swing(Fighter f, GameSim sim)
        {
            var m = f.Move; var from = m.Hits[0].From;
            f.PrevMoveTime = f.MoveTime;
            f.MoveTime += 1f;
            bool Passes(float t) => f.PrevMoveTime < t && f.MoveTime >= t;
            var now = Passes(from);
            if (m.Throws != HazardKind.None)
                for (var i = 0; i < (m.ThrowGap > 0 ? m.ThrowCount : 1); i++)
                {
                    if (!Passes(from + i * m.ThrowGap)) continue;
                    if (m.ThrowOnly) f.Aim = AimAt(f, sim); // Thrown at where the hero is now. The ring on the floor gives time to leave.
                    HazardRules.Throw(f, sim);
                }
            if (m.LeapY > 0f) Leap(f, now, sim);
            else if (f.Flying) Swoop(f, now, sim);
            else
            {
                var lunging = f.MoveTime > m.LungeFrom && f.PrevMoveTime < m.LungeTo;
                if (lunging && f.Bumped && f.PrevMoveTime > m.LungeFrom && f.Def.BonkTicks > 0) { Bonk(f, sim); return; }
                f.Vel = new Vec3(lunging ? f.Facing * m.LungeSpeed : 0f, f.Vel.Y, 0f);
            }
            if (f.MoveTime < m.Duration) return;
            if (f.Def.TiredTicks > 0) Rest(f, f.Def.TiredTicks, false); else f.Set(FighterState.Free);
        }

        /// <summary>Takes off for the marked spot and stays dangerous until it lands there.</summary>
        private static void Leap(Fighter f, bool now, GameSim sim)
        {
            var last = f.Move.Hits[f.Move.Hits.Length - 1];
            if (now)
            {
                var g = sim.Tuning.Gravity; var up = f.Move.LeapY;
                var air = (up + (float)Math.Sqrt(Math.Max(0f, up * up - 2f * g * (f.Aim.Y - f.Pos.Y)))) / g;
                f.Vel = new Vec3(MathS.Clamp((f.Aim.X - f.Pos.X) / air, -8f, 8f), up, MathS.Clamp((f.Aim.Z - f.Pos.Z) / air, -5f, 5f));
            }
            else if (f.MoveTime < f.Move.Hits[0].From) f.Vel = new Vec3(0f, f.Vel.Y, 0f);
            else if (!f.Airborne)
            {
                f.Vel = new Vec3(0f, 0f, 0f);
                f.MoveTime = Math.Max(f.MoveTime, last.To); // The landing itself still hits.
            }
        }

        /// <summary>
        /// Climbs a little as a warning, then dives through the marked spot and is back up on the other side of it. Lowest, and
        /// so easiest to jump over, exactly at the mark.
        /// </summary>
        private static void Swoop(Fighter f, bool now, GameSim sim)
        {
            const float low = 0.15f, wind = 0.5f;
            float from = f.Move.Hits[0].From, to = f.Move.Hits[0].To, h = f.Def.Hover;
            if (now)
            {
                var half = (to - from) * 0.5f * Motor.Dt;
                f.Vel.X = MathS.Clamp((f.Aim.X - f.Pos.X) / half, -11f, 11f); f.Vel.Z = MathS.Clamp((f.Aim.Z - f.Pos.Z) / half, -7f, 7f);
            }
            else if (f.MoveTime < from || f.MoveTime >= to) { f.Vel.X = 0f; f.Vel.Z = 0f; }
            var t = MathS.Clamp((f.MoveTime - from) / (to - from), 0f, 1f) * 2f - 1f;
            var high = f.MoveTime < from ? h + wind * Math.Min(1f, f.MoveTime / (from * 0.6f)) : f.MoveTime >= to ? h : low + (h - low) * t * t + wind * Math.Max(0f, -t) * t * t;
            // Until it gets there it goes by the floor at the mark, or it would dive into the side of whatever the hero stands on.
            var floor = t < 0f ? Math.Max(Below(f, sim), f.Aim.Y) : Below(f, sim);
            f.Vel.Y = MathS.Clamp((floor + high - f.Pos.Y) / Motor.Dt, -14f, 14f);
        }

        /// <summary>Gently rises or sinks towards this height above whatever is below.</summary>
        private static void Hover(Fighter f, float high, GameSim sim) => f.Vel.Y = MathS.Clamp((Below(f, sim) + high - f.Pos.Y) / Motor.Dt * 0.35f, -5f, 5f);

        /// <summary>The floor under something that flies, or right in front of it if that is higher, so that it climbs in time.</summary>
        private static float Below(Fighter f, GameSim sim) =>
            Math.Max(f.Ground, sim.Stage.Terrain.Floor(f.Pos.X + Math.Sign(f.Vel.X) * f.Girth, f.Pos.Z + Math.Sign(f.Vel.Z) * 0.4f));

        private static void Rest(Fighter f, int ticks, bool dizzy)
        {
            f.Set(FighterState.Tired);
            f.TiredFor = ticks; f.Dizzy = dizzy;
        }

        /// <summary>Ran into something solid. The longest opening there is, for whoever lured it there.</summary>
        private static void Bonk(Fighter f, GameSim sim)
        {
            Rest(f, f.Def.BonkTicks, true);
            f.Vel = new Vec3(0f, f.Vel.Y, 0f);
            sim.Emit(SimEventType.Bonked, f, null, 0);
        }

        /// <summary>Knocked silly by something big. Not in the middle of a roar, and it does not start over while it is dizzy already.</summary>
        public static void Stun(Fighter f, int ticks, GameSim sim)
        {
            if (f.State == FighterState.Roar || f.State == FighterState.Tired && f.Dizzy) return;
            Rest(f, ticks, true);
            f.Vel = new Vec3(0f, f.Vel.Y, 0f);
            sim.Emit(SimEventType.Bonked, f, null, 0);
        }

        private static void Begin(Fighter f, MoveDef move, float dx, GameSim sim)
        {
            if (Side(dx) != 0) f.Facing = Side(dx); // Always swings at the hero, even one dancing around it.
            f.Vel = new Vec3(0, f.Vel.Y, 0);
            f.BrainTicks = 0;
            f.Aim = AimAt(f, sim);
            f.StartMove(move);
            f.Cooldown = sim.Random.Range(f.Def.CooldownMin, f.Def.CooldownMax);
        }

        private static Vec3 AimAt(Fighter f, GameSim sim)
        {
            var hero = sim.HeroById(f.TargetId)?.Body;
            var x = hero != null ? hero.Pos.X : f.Pos.X + f.Facing * 3f;
            var z = hero != null ? hero.Pos.Z : f.Pos.Z;
            return new Vec3(x, sim.Stage.Terrain.Floor(x, z), z);
        }

        // ---- Deciding what to do ----

        private static void Think(Fighter f, GameSim sim)
        {
            var t = sim.Tuning;
            if (f.Dropping)
            {
                if (f.Airborne) { f.Vel = new Vec3(0, f.Vel.Y, 0); return; }
                f.Dropping = false;
            }
            if (f.Cooldown > 0) f.Cooldown--;
            f.BrainTicks++;
            var target = Target(f, sim);
            if (target == null || f.Def.Moves.Length == 0)
            {
                f.Vel = new Vec3(0, f.Vel.Y, 0);
                if (f.Flying) Hover(f, f.Def.Hover, sim);
                return;
            }

            var dx = target.Pos.X - f.Pos.X; var dz = target.Pos.Z - f.Pos.Z;
            f.Wish(Side(dx), t.WiggleTicks);
            f.FaceWish(Side(dx));
            var near = Math.Abs(target.Pos.Y - f.Pos.Y) < 1.5f; // Close enough in height to try.
            var level = near && HitResolver.ReachesFloor(f, f.Def.Moves[0].Hits[0], target, t);
            var settled = !f.Entering && !f.Airborne;

            if (f.Armored) { BossThink(f, target, dx, dz, settled, t, sim); return; }
            if (f.Def.Hover > 0f) { SwooperThink(f, target, dx, dz, f.Cooldown <= 0 && Attackers(sim) < Cap(sim), sim); return; }
            if (f.Def.Like == EnemyKind.Tosser) { TosserThink(f, dx, settled, sim); return; }

            var mayAttack = f.Cooldown <= 0 && Attackers(sim) < Cap(sim);
            if (f.BrainTicks % 90 == 1) f.WanderZ = sim.Random.Range(-1.2f, 1.2f);
            switch (f.Def.Like)
            {
                case EnemyKind.Hopper: HopperThink(f, target, dx, dz, mayAttack && settled, sim); return;
                case EnemyKind.Dasher: DasherThink(f, target, dx, dz, mayAttack, settled && near, sim); return;
            }

            // Where the belt gets narrower, the hero may stand further out than this enemy can go.
            var reachZ = OnBelt(f, target.Pos.Z, sim) - f.Pos.Z;
            if (mayAttack && settled && level && Math.Abs(dx) <= f.Def.AttackRange && Math.Abs(reachZ) <= 0.35f)
            {
                Begin(f, f.Def.Moves[0], dx, sim);
                return;
            }

            // Falling off an edge towards a hero below it keeps going. Choosing a new spot in the air would turn it back onto the edge, for ever.
            if (mayAttack && f.Airborne && f.Vel.Y <= 0f && f.Pos.Y - f.Ground > t.StepHeight && f.Pos.Y - target.Ground > t.StepHeight) return;
            if (mayAttack && Math.Abs(target.Ground - f.Ground) > t.SameFloor) { ComeTo(f, target, sim); return; }

            // Only the ones allowed to attack come close. The rest hang back, so a child is never swarmed.
            var gap = mayAttack ? f.Def.AttackRange * 0.75f : 2.4f + (f.Id % 3) * 0.6f;
            Walk(f, target.Pos.X + Behind(dx) * gap, target.Pos.Z + (mayAttack ? 0f : f.WanderZ), 0.15f, mayAttack || f.Entering ? 1f : 0.7f, sim);
        }

        /// <summary>Gets around in little hops, then crouches and leaps at the spot where a hero is standing.</summary>
        private static void HopperThink(Fighter f, Fighter target, float dx, float dz, bool mayAttack, GameSim sim)
        {
            if (f.Airborne) { if (f.Bumped) f.StuckTicks = HopAfter; return; }
            f.Vel = new Vec3(0f, f.Vel.Y, 0f);
            if (mayAttack && Math.Abs(dx) <= f.Def.AttackRange && Math.Abs(dz) <= 2.2f) { Begin(f, f.Def.Moves[0], dx, sim); return; }
            if (--f.HopRest > 0) return;
            f.HopRest = 12;
            var gap = f.Cooldown <= 0 ? 2.4f : 3.6f;
            float toX = OnScreen(f, target.Pos.X + Behind(dx) * gap, sim) - f.Pos.X, toZ = dz + f.WanderZ;
            var far = Math.Max(Math.Abs(toX), Math.Abs(toZ));
            if (far < 0.4f && !f.Entering) return;
            // A bigger hop when the last one ran into something.
            f.Vel = new Vec3(toX / far * f.Def.Speed, f.StuckTicks > 0 ? 10f : LittleHop, toZ / far * f.Def.Speed * 0.8f);
            f.StuckTicks = 0;
        }

        /// <summary>Lines up with a hero from far away, then shoots along that line.</summary>
        private static void DasherThink(Fighter f, Fighter target, float dx, float dz, bool mayAttack, bool ready, GameSim sim)
        {
            var ground = sim.Stage.Terrain; var same = sim.Tuning.SameFloor;
            // It can shoot down off a ledge, but not up onto one, and not past a hero standing beside it.
            var open = target.Ground - f.Ground <= same && Math.Abs(ground.Floor(target.Pos.X, f.Pos.Z) - target.Ground) <= same;
            // There may be no room for a run-up on top of something, so up there it dashes from wherever it is.
            // The same where a step in the floor cuts the run-up short.
            float Around(float x) => ground.Base(MathS.Clamp(target.Pos.X + x, sim.Stage.CameraX - Edge(f, sim), sim.Stage.CameraX + Edge(f, sim)));
            var raised = target.Ground - Math.Min(ground.Base(target.Pos.X), Math.Min(Around(-5f), Around(5f))) > same;
            if (mayAttack && ready && open && Math.Abs(dz) <= 0.25f && (raised || Math.Abs(dx) >= 1.6f) && Math.Abs(dx) <= f.Def.AttackRange) { Begin(f, f.Def.Moves[0], dx, sim); return; }
            if (mayAttack && (!open || raised)) { ComeTo(f, target, sim); return; }
            // With the edge of the screen at its back there is no run-up, so it goes past the hero to the other side.
            var side = Behind(dx);
            if (Edge(f, sim) - side * (target.Pos.X - sim.Stage.CameraX) < 2f) side = -side;
            Walk(f, target.Pos.X + side * 5f, target.Pos.Z + (mayAttack ? 0f : f.WanderZ), 0.15f, 1f, sim);
        }

        /// <summary>Flutters around out of reach, a little to one side, and dives at a hero when it is its turn. Flies over whatever is in the way.</summary>
        private static void SwooperThink(Fighter f, Fighter target, float dx, float dz, bool mayAttack, GameSim sim)
        {
            if (f.Bumped) f.StuckTicks = 24; else if (f.StuckTicks > 0) f.StuckTicks--;
            var high = f.Def.Hover + (f.StuckTicks > 0 ? 1.3f : 0f);
            Hover(f, high, sim);
            if (f.BrainTicks % 90 == 1) f.WanderZ = sim.Random.Range(-1.4f, 1.4f);
            var away = Math.Abs(dx); var up = Math.Abs(f.Vel.Y) < 4f; // Only from its usual height.
            if (mayAttack && up && !f.Entering && away >= 2.1f && away <= f.Def.AttackRange && Math.Abs(dz) <= 1.8f) { Begin(f, f.Def.Moves[0], dx, sim); return; }
            var side = Behind(dx); var gap = mayAttack ? 3f : 3.8f + f.Id % 3 * 0.5f;
            // Not enough room on this side to dive from: over the hero to the other one.
            if (Edge(f, sim) - side * (target.Pos.X - sim.Stage.CameraX) < 2.3f) side = -side;
            Walk(f, target.Pos.X + side * gap, target.Pos.Z + (mayAttack ? 0f : f.WanderZ), 0.2f, mayAttack || f.Entering ? 1f : 0.75f, sim);
        }

        /// <summary>Keeps its distance and stays up high if it started there, so someone has to go and get it.</summary>
        private static void TosserThink(Fighter f, float dx, bool settled, GameSim sim)
        {
            if (settled && f.Cooldown <= 0 && Math.Abs(dx) <= f.Def.AttackRange) { Begin(f, f.Def.Moves[0], dx, sim); return; }
            var away = Math.Abs(dx);
            var x = away < 3.2f || away > 6.5f ? f.Pos.X + dx + Behind(dx) * 5f : f.Pos.X;
            Walk(f, x, f.Pos.Z, 0.3f, away < 3.2f ? 1f : 0.7f, sim);
            var ground = sim.Stage.Terrain;
            if (settled && ground.Floor(f.Pos.X + Math.Sign(f.Vel.X) * 0.5f, f.Pos.Z) < f.Pos.Y - 0.6f) f.Vel.X = 0f;
        }

        private static void BossThink(Fighter f, Fighter target, float dx, float dz, bool settled, Tuning t, GameSim sim)
        {
            if (f.Def.Rank == EnemyRank.Boss && !f.Enraged && f.Hp < f.MaxHp * t.BossRageAt && settled)
            {
                f.Enraged = true; f.Pattern = 0; f.Cooldown = 0;
                f.Vel = new Vec3(0f, f.Vel.Y, 0f);
                f.Set(FighterState.Roar);
                sim.Stage.BossGotAngry();
                sim.Emit(SimEventType.BossEnraged, f, null, 0);
                return;
            }
            var move = NextBossMove(f);
            bool charge = move.LungeSpeed > 0f, far = move.ThrowOnly; // What it only throws gets there by itself.
            var ready = f.Cooldown <= 0 && settled;
            var reaches = charge || far || HitResolver.ReachesFloor(f, move.Hits[0], target, t); // A charge may crash into the books. That is how it is lured.
            var lined = far ? Math.Abs(dx) >= 2f : reaches && Math.Abs(dz) <= (charge ? 0.35f : move.Hits[0].Half.Z * 0.75f) && (charge || Math.Abs(dx) <= f.Def.AttackRange);
            // If a player keeps running, the boss stops chasing after a while and attacks anyway. And it soon stops making room for a throw.
            if (ready && (lined || f.BrainTicks > (far ? 90 : 240))) { f.Pattern++; Begin(f, move, dx, sim); return; }
            if (!reaches) { ComeTo(f, target, sim); return; }
            var gap = charge || far ? 5f : f.Def.AttackRange * 0.7f;
            var side = Behind(dx);
            if (far && Edge(f, sim) - side * (target.Pos.X - sim.Stage.CameraX) < 2f) side = -side; // No room on this side, so past the hero to the other one.
            Walk(f, target.Pos.X + side * gap, target.Pos.Z, 0.2f, 1f, sim);
        }

        /// <summary>Goes through the same few moves in the same order, so its rhythm can be learned.</summary>
        private static MoveDef NextBossMove(Fighter f)
        {
            var rhythm = f.Enraged && f.Def.AngryRhythm.Length > 0 ? f.Def.AngryRhythm : f.Def.Rhythm;
            return f.Def.Move(rhythm[f.Pattern % rhythm.Length]);
        }

        /// <summary>Goes right up to a hero on another floor, until the side of it is in the way and gets hopped onto, or down off the edge.</summary>
        private static void ComeTo(Fighter f, Fighter target, GameSim sim)
        {
            float x = target.Pos.X, z = target.Pos.Z;
            // Aims a little inward from the edge. Right below a hero on the very edge there would be nothing to bump into.
            var climbing = target.Ground - f.Ground > sim.Tuning.SameFloor;
            foreach (var b in sim.Stage.Terrain.Blocks)
                if (climbing && !b.Broken && b.Covers(x, z) && b.Top(x) >= target.Ground - Fighter.Touching)
                {
                    x = Inward(x, b.Def.X0, b.Def.X1); z = Inward(z, b.Def.Z0, b.Def.Z1);
                    break;
                }
            // And past the edge on the way down. Right above a hero who stands against the side, it would think it had arrived.
            var leaving = f.Ground - target.Ground > sim.Tuning.SameFloor;
            foreach (var b in sim.Stage.Terrain.Blocks)
                if (leaving && !b.Broken && b.Covers(f.Pos.X, f.Pos.Z) && b.Top(f.Pos.X) >= f.Ground - Fighter.Touching)
                {
                    x = Outward(x, b.Def.X0, b.Def.X1); z = Outward(z, b.Def.Z0, b.Def.Z1);
                    break;
                }
            Walk(f, x, z, 0.08f, 1f, sim);
        }

        private static float Outward(float at, float from, float to) =>
            at <= from ? Math.Min(at, from - 0.25f) : at >= to ? Math.Max(at, to + 0.25f) : at;

        private static float Inward(float at, float from, float to)
        {
            var edge = Math.Min(0.25f, (to - from) * 0.5f);
            return MathS.Clamp(at, from + edge, to - edge);
        }

        private static int Side(float dx) => Math.Abs(dx) > 0.1f ? Math.Sign(dx) : 0;

        /// <summary>Which side of the target this enemy is on.</summary>
        private static float Behind(float dx) => dx > 0 ? -1f : 1f;

        private static void Walk(Fighter f, float x, float z, float slack, float pace, GameSim sim)
        {
            x = OnScreen(f, x, sim); z = OnBelt(f, z, sim);
            var dx = x - f.Pos.X; var dz = z - f.Pos.Z;
            var s = f.Def.Speed * pace;
            f.Vel.X = Math.Abs(dx) > slack ? Math.Sign(dx) * s : 0f;
            f.Vel.Z = Math.Abs(dz) > slack ? Math.Sign(dz) * s * 0.8f : 0f;
            HopOver(f, sim);
        }

        /// <summary>How far from the middle of the screen a body can get.</summary>
        private static float Edge(Fighter f, GameSim sim) => sim.Tuning.HalfWidth - f.BodyHalf.X - sim.Tuning.EdgeMargin;

        /// <summary>While walking on, everyone heads for a spot inside the screen. Those who keep their distance would wait outside it.</summary>
        private static float OnScreen(Fighter f, float x, GameSim sim)
        {
            var edge = Edge(f, sim) - 0.5f;
            return f.Entering ? MathS.Clamp(x, sim.Stage.CameraX - edge, sim.Stage.CameraX + edge) : x;
        }

        private static float OnBelt(Fighter f, float z, GameSim sim) => MathS.Clamp(z, sim.Stage.Terrain.ZMin(f.Pos.X), sim.Stage.Terrain.ZMax(f.Pos.X));

        /// <summary>Whatever stopped it, it hops high enough to get over. So nothing on the stage can ever trap an enemy.</summary>
        private static void HopOver(Fighter f, GameSim sim)
        {
            if (f.Airborne) return;
            if (!f.Bumped) { f.StuckTicks = 0; return; }
            if (++f.StuckTicks < HopAfter) return;
            f.StuckTicks = 0;
            var ground = sim.Stage.Terrain;
            var ahead = f.Pos.Y;
            for (var i = 1; i <= 2; i++) // Near and far, or something as thin as a paperclip would be missed.
            {
                ahead = Math.Max(ahead, ground.Floor(f.Pos.X + Math.Sign(f.Vel.X) * 0.38f * i, f.Pos.Z));
                ahead = Math.Max(ahead, ground.Floor(f.Pos.X, f.Pos.Z + Math.Sign(f.Vel.Z) * 0.25f * i));
            }
            var reach = f.Girth + 0.15f;
            ahead = Math.Max(ahead, ground.Wall(f.Pos.X, Math.Sign(f.Vel.X) * reach, f.Pos.Z, out _));
            ahead = Math.Max(ahead, ground.Wall(f.Pos.X, reach, f.Pos.Z + Math.Sign(f.Vel.Z) * 0.25f, out _));
            ahead = Math.Max(ahead, ground.Wall(f.Pos.X, -reach, f.Pos.Z + Math.Sign(f.Vel.Z) * 0.25f, out _));
            // Wide, slow bodies need longer in the air to get all the way over.
            var g = sim.Tuning.Gravity; var half = (reach / f.Def.Speed + 0.1f) * 0.5f;
            f.Vel.Y = (float)Math.Sqrt(2f * g * (ahead - f.Pos.Y + Math.Max(0.35f, g * half * half * 0.5f)));
        }

        /// <summary>Counted fresh from who is swinging right now. Nothing is handed out, so nothing can leak.</summary>
        private static int Attackers(GameSim sim)
        {
            var n = 0;
            foreach (var e in sim.Fighters) if (!e.IsHero && e.State == FighterState.Attack && !e.Move.ThrowOnly) n++;
            return n;
        }

        private static int Cap(GameSim sim) => sim.Stage.Arena.ExtraAttackers +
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
