using System.Collections.Generic;

namespace PencilCase.Sim
{
    public enum FighterState { Free, Attack, Block, Dodge, Hitstun, Launched, Knockdown, Ultimate, Tired, Downed, Dead }

    /// <summary>Heroes, enemies and the boss. Who drives it is decided by HeroControl or EnemyBrain.</summary>
    public sealed class Fighter
    {
        public int Id;
        /// <summary>0-3 for heroes, -1 for enemies.</summary>
        public int Slot = -1;
        public bool IsHero => Slot >= 0;
        public EnemyDef Def;
        public HeroStats Stats = new HeroStats();

        public Vec3 Pos, PrevPos, Vel;
        public Vec3 BodyHalf = new Vec3(0.4f, 0.85f, 0.3f);
        public int Facing = 1;
        public float Hp, MaxHp;

        public FighterState State;
        public int StateTicks;
        public MoveDef Move;
        public float MoveTime, PrevMoveTime;
        /// <summary>Hitstop left on this fighter only. The rest of the world keeps moving.</summary>
        public int Freeze;
        public int FreezeCooldown;
        public int Invuln;
        public int StunTicks;
        /// <summary>Hits taken since this fighter last had control, from every attacker combined.</summary>
        public int ComboHits;
        /// <summary>Set when the juggle cap is reached: nothing but an Ultimate can hit it until it stands.</summary>
        public bool JuggleDone;
        public readonly List<int> AlreadyHit = new List<int>();

        // Hero only
        public int SinceSteer = 9999;
        public int AirJumps, SinceHitstun = 9999, SinceDodgeInvuln = 9999, ComboMemory;
        public MoveId ComboNext = MoveId.Jab1;
        public float SlideZ;
        public bool StickWasNeutral, UltimateFired;

        // Enemy only
        public int TargetId, Retarget, Cooldown, EnterTicks, BrainTicks, Pattern, GroupIndex;
        public float WanderZ;

        public bool Airborne => Pos.Y > 0f || Vel.Y > 0f;
        public bool Alive => Hp > 0f && State != FighterState.Dead;
        public bool Entering => EnterTicks > 0;
        public bool Armored => Def != null && Def.Armored;
        public bool CanBeHit => Alive && State != FighterState.Downed && Invuln <= 0 && !JuggleDone &&
                                State != FighterState.Knockdown && State != FighterState.Ultimate;

        public Box Hurtbox => new Box(new Vec3(Pos.X, Pos.Y + BodyHalf.Y, Pos.Z), BodyHalf);

        /// <summary>True while an enemy is winding up, so the view can warn the player.</summary>
        public bool Telegraphing => !IsHero && State == FighterState.Attack && Move != null && MoveTime < Move.Hits[0].From;

        public void Set(FighterState s)
        {
            State = s; StateTicks = 0;
            if (s != FighterState.Attack) Move = null;
        }

        public void StartMove(MoveDef m)
        {
            State = FighterState.Attack; StateTicks = 0;
            Move = m; MoveTime = 0f; PrevMoveTime = 0f; AlreadyHit.Clear();
        }

        /// <summary>Tested as an interval, so a fast hero can never step over a short active window.</summary>
        public bool IsActive(HitDef h) => State == FighterState.Attack && PrevMoveTime < h.To && MoveTime > h.From;

        public Box HitBox(HitDef h)
        {
            var back = h.Offset.X - h.Half.X;
            var front = (h.Offset.X + h.Half.X) * Stats.AttackRange;
            if (back < 0f) back *= Stats.AttackRange;
            var cx = (back + front) * 0.5f;
            return new Box(new Vec3(Pos.X + cx * Facing, Pos.Y + h.Offset.Y, Pos.Z + h.Offset.Z),
                new Vec3((front - back) * 0.5f, h.Half.Y, h.Half.Z));
        }
    }
}
