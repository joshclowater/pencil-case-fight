using System;

namespace PencilCase.Sim
{
    // Plain serializable data. Unity ScriptableObjects wrap these; the sim only ever reads them.

    /// <summary>Saved by number in GameConfig, so the numbers must not move. 12 was a spin attack.</summary>
    public enum MoveId
    {
        None, Jab1, Jab2, Hook, Finisher, Launcher, Sweep, DashAttack, Air1, Air2, Air3, Dive,
        GruntSwing = 13, BruteSmash, BossSlam, BossCharge
    }

    public enum EnemyKind { Grunt, Brute, Boss, Dummy }

    /// <summary>The only things that differ between heroes. All are multipliers around 1.</summary>
    [Serializable]
    public class HeroStats
    {
        public float MoveSpeed = 1f, AttackPower = 1f, AttackSpeed = 1f, AttackRange = 1f;
        public HeroStats() { }
        public HeroStats(float move, float power, float speed, float range)
        { MoveSpeed = move; AttackPower = power; AttackSpeed = speed; AttackRange = range; }
    }

    [Serializable]
    public class HitDef
    {
        /// <summary>Active while move time is inside [From, To).</summary>
        public float From, To;
        /// <summary>Box centre relative to the feet, facing right.</summary>
        public Vec3 Offset;
        public Vec3 Half;
        public float Damage;
        public float KnockX;
        /// <summary>Above 0 launches. Below 0 spikes an airborne victim. 0 is a normal hit.</summary>
        public float LaunchY;
        public int Hitstop, Hitstun;
        public float Meter;
        /// <summary>Block only reduces heavy hits instead of stopping them.</summary>
        public bool Heavy;
    }

    [Serializable]
    public class MoveDef
    {
        public MoveId Id;
        /// <summary>Lengths are in ticks (60 per second) before AttackSpeed is applied.</summary>
        public float Duration;
        /// <summary>From here another Attack press continues the combo.</summary>
        public float ChainFrom;
        public MoveId Next;
        /// <summary>Air moves end on landing.</summary>
        public bool Air;
        public float LungeSpeed, LungeFrom, LungeTo;
        public HitDef[] Hits;
    }

    [Serializable]
    public class EnemyDef
    {
        public EnemyKind Kind;
        public float MaxHp = 40f, Speed = 2.5f;
        public Vec3 BodyHalf;
        /// <summary>Takes damage but never flinches, is never launched and never freezes in hitstop.</summary>
        public bool Armored;
        public float AttackRange = 1.4f;
        public int CooldownMin = 50, CooldownMax = 110;
        public MoveDef[] Moves;
    }

    [Serializable] public class SpawnGroup { public EnemyKind Kind; public int BaseCount; }
    [Serializable] public class WaveDef { public SpawnGroup[] Groups; }
    [Serializable] public class ArenaDef { public float LockX; public WaveDef[] Waves; }

    [Serializable]
    public class Tuning
    {
        // Shared by every hero on purpose: MaxHp must never differ between them.
        public float MaxHp = 100f;
        public float RunSpeed = 5.5f, DepthSpeed = 6.2f;
        /// <summary>After turning mid-attack, how long before turning again. Stops a wobbling stick from flickering.</summary>
        public int SteerRest = 12;
        /// <summary>
        /// Changing direction again sooner than this is wiggling, not turning: the character keeps facing the way it
        /// did until one direction is held this long. An ordinary turn is still instant.
        /// </summary>
        public int WiggleTicks = 10;
        /// <summary>Share of walking speed kept while attacking on the ground, so mashing never roots a hero.</summary>
        public float AttackMove = 0.35f;
        public float Gravity = 28f, JumpVelocity = 10f;
        public int AirJumps = 1;

        public int DodgeTicks = 22, DodgeInvulnTicks = 14, DodgeInvulnRecharge = 30;
        public float DodgeSpeed = 11f;
        /// <summary>Attack presses earlier than this in a dodge are leftover mashing and are ignored.</summary>
        public int DashAttackFrom = 8;
        public int BlockMinTicks = 8;
        public float BlockHeavyDamage = 0.25f;

        public int GuardBuffer = 16, JumpBuffer = 10, AttackBuffer = 10, SpecialBuffer = 16;
        public int ComboMemory = 30;
        public int FlickTicks = 8;

        public int MaxHeroHitstun = 14, KnockdownTicks = 24, HeroRecoverInvuln = 60, HeroSecondHitWindow = 60;
        public int EnemyKnockdownTicks = 30, EnemyWakeInvuln = 16;
        public int VictimFreezeCooldown = 6;

        public int JuggleCap = 12, JuggleCapPerExtraPlayer = 2;
        public float JuggleGravityPerHit = 0.08f, JuggleLaunchDecay = 0.92f, JugglePop = 5f, AirHitFloat = 2.5f;

        public float AssistRangeX = 2.5f, AssistRangeZ = 1.5f, AssistSlideZ = 0.8f;

        /// <summary>Scales all meter earned. At 0.3 a solo player gets about two Ultimates in a run.</summary>
        public float MeterGain = 0.3f;
        public float MeterMax = 100f, UltimateBossDamage = 120f;
        public int UltimateTicks = 70, UltimateFireTick = 40, UltimateAfterInvuln = 30;

        public int DownedTicks = 600, ReviveTicks = 120, OutTicks = 480;
        public float ReviveRadius = 1.5f, ReviveHp = 0.5f;
        public int DropInInvuln = 120, AwayLeaveTicks = 3600, LeaveGraceTicks = 600, IdleResetTicks = 3600;
        public int ContinueLockTicks = 60, ResultsLockTicks = 180, VictoryTicks = 75;
        public int StartHoldLeaveTicks = 120, StartTapTicks = 30;

        public float PickupHeal = 35f, PickupRadius = 0.9f;

        /// <summary>Total enemy strength for 1, 2, 3 and 4 players. Keep it below the player count.</summary>
        public float[] WaveMultiplier = { 1f, 1.45f, 1.9f, 2.35f };
        /// <summary>How much of the multiplier becomes extra bodies. HP takes exactly the rest.</summary>
        public float CountShare = 0.65f;
        public int[] AttackersAtOnce = { 1, 2, 2, 3 };
        public int AliveCapBase = 4, AliveCapPerPlayer = 2;
        public int SpawnInterval = 30, WaveBreakTicks = 60, EnterTicks = 180;

        public float HalfWidth = 8f, Depth = 5.5f, CameraSpeed = 8f;
        /// <summary>Space kept between a fighter's body and the screen edge, so the art is not cut off.</summary>
        public float EdgeMargin = 1.05f;
        public int BossTiredTicks = 90;

        public float MvpPerKo = 10f, MvpPerDamage = 0.1f, MvpPerRevive = 30f, MvpPerHeal = 0.5f;
    }

    [Serializable]
    public class GameContent
    {
        public Tuning Tuning = new Tuning();
        public MoveDef[] HeroMoves;
        public EnemyDef[] Enemies;
        public ArenaDef[] Arenas;

        public MoveDef HeroMove(MoveId id)
        {
            foreach (var m in HeroMoves) if (m.Id == id) return m;
            throw new InvalidOperationException("Missing hero move " + id);
        }

        public EnemyDef Enemy(EnemyKind kind)
        {
            foreach (var e in Enemies) if (e.Kind == kind) return e;
            throw new InvalidOperationException("Missing enemy " + kind);
        }

        /// <summary>Returns a readable problem, or null when the content is playable.</summary>
        public string Validate()
        {
            if (Tuning == null || HeroMoves == null || Enemies == null || Arenas == null) return "GameConfig has empty sections.";
            for (var id = MoveId.Jab1; id <= MoveId.Dive; id++)
            {
                var found = false;
                foreach (var m in HeroMoves)
                {
                    if (m.Id != id) continue;
                    found = true;
                    if (m.Hits == null || m.Hits.Length == 0 || m.Duration <= 0) return id + " has no hits or no duration.";
                }
                if (!found) return "Hero move " + id + " is missing.";
            }
            if (Tuning.WaveMultiplier == null || Tuning.WaveMultiplier.Length < 4) return "WaveMultiplier needs 4 entries.";
            if (Tuning.AttackersAtOnce == null || Tuning.AttackersAtOnce.Length < 4) return "AttackersAtOnce needs 4 entries.";
            if (Tuning.GuardBuffer <= Tuning.MaxHeroHitstun) return "GuardBuffer must be longer than MaxHeroHitstun, or panic blocks get lost.";
            if (Arenas.Length == 0) return "The stage has no arenas.";
            var x = -1f;
            foreach (var a in Arenas)
            {
                if (a.LockX <= x) return "Arena LockX values must increase.";
                x = a.LockX;
                if (a.Waves == null || a.Waves.Length == 0) return "An arena has no waves.";
                foreach (var w in a.Waves)
                {
                    if (w.Groups == null || w.Groups.Length == 0) return "A wave has no spawn groups.";
                    foreach (var g in w.Groups)
                    {
                        if (g.BaseCount < 1) return "A spawn group is empty.";
                        var known = false;
                        foreach (var e in Enemies) known |= e.Kind == g.Kind;
                        if (!known) return "Enemy " + g.Kind + " is not defined.";
                    }
                }
            }
            return null;
        }
    }
}
