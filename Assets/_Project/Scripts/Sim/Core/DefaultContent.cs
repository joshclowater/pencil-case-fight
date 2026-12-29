namespace PencilCase.Sim
{
    /// <summary>Starting numbers. The setup command copies them into assets; tests use them directly.</summary>
    public static class DefaultContent
    {
        public static readonly string[] HeroNames = { "Sunflower Dragon", "Unicorny", "Potato", "Fire & Ice Kiwi" };

        public static HeroStats[] Heroes() => new[]
        {
            new HeroStats(1.00f, 1.00f, 1.00f, 1.00f),
            new HeroStats(1.12f, 0.92f, 1.12f, 1.00f),
            new HeroStats(0.94f, 1.18f, 0.94f, 1.00f),
            new HeroStats(1.00f, 0.96f, 1.00f, 1.18f)
        };

        public static GameContent Create() => new GameContent
        {
            Tuning = new Tuning(),
            HeroMoves = HeroMoves(),
            Enemies = Enemies(),
            Arenas = new[]
            {
                new ArenaDef { LockX = 12f, Waves = new[] {
                    Wave(EnemyKind.Grunt, 3), Wave(EnemyKind.Grunt, 5) } },
                new ArenaDef { LockX = 30f, Waves = new[] {
                    Wave(EnemyKind.Grunt, 5),
                    new WaveDef { Groups = new[] { Group(EnemyKind.Brute, 1), Group(EnemyKind.Grunt, 4) } } } },
                new ArenaDef { LockX = 48f, Waves = new[] { Wave(EnemyKind.Boss, 1) } }
            }
        };

        private static SpawnGroup Group(EnemyKind k, int n) => new SpawnGroup { Kind = k, BaseCount = n };
        private static WaveDef Wave(EnemyKind k, int n) => new WaveDef { Groups = new[] { Group(k, n) } };

        private static HitDef Hit(float from, float to, float reach, float dmg, float knock, float launch,
            int stop, int stun, float meter, float y = 1f, float halfY = 0.9f) => new HitDef
        {
            From = from, To = to, Offset = new Vec3(reach * 0.5f, y, 0f), Half = new Vec3(reach * 0.5f, halfY, 0.6f),
            Damage = dmg, KnockX = knock, LaunchY = launch, Hitstop = stop, Hitstun = stun, Meter = meter
        };

        private static MoveDef Move(MoveId id, float dur, float chain, MoveId next, HitDef hit,
            float lunge = 0f, float lungeTo = 0f, bool air = false) => new MoveDef
        { Id = id, Duration = dur, ChainFrom = chain, Next = next, Hits = new[] { hit }, LungeSpeed = lunge, LungeTo = lungeTo, Air = air };

        private static HitDef SpinPulse(float from) => new HitDef
        {
            From = from, To = from + 3, Offset = new Vec3(0, 1f, 0), Half = new Vec3(1.6f, 0.9f, 0.9f),
            Damage = 4f, KnockX = 3f, Hitstop = 3, Hitstun = 18
        };

        private static MoveDef[] HeroMoves() => new[]
        {
            Move(MoveId.Jab1, 18, 9, MoveId.Jab2, Hit(4, 7, 1.5f, 5, 1.5f, 0, 3, 20, 4), 3f, 6),
            Move(MoveId.Jab2, 18, 9, MoveId.Hook, Hit(4, 7, 1.5f, 5, 1.5f, 0, 3, 20, 4), 3f, 6),
            Move(MoveId.Hook, 22, 12, MoveId.Finisher, Hit(5, 9, 1.6f, 7, 2f, 0, 4, 24, 5), 4f, 7),
            Move(MoveId.Finisher, 30, 20, MoveId.Jab1, Hit(7, 11, 1.8f, 12, 7f, 7f, 7, 20, 8), 5f, 9),
            Move(MoveId.Launcher, 28, 14, MoveId.Jab1, Hit(5, 10, 1.5f, 9, 0.8f, 11.5f, 6, 20, 6, 1.3f, 1.3f), 2f, 6),
            Move(MoveId.Sweep, 26, 14, MoveId.Jab1, Hit(5, 10, 1.9f, 8, 2.5f, 4.5f, 5, 20, 6, 0.4f, 0.5f), 2f, 6),
            Move(MoveId.DashAttack, 26, 14, MoveId.Jab1, Hit(3, 11, 1.6f, 9, 4f, 6f, 5, 20, 6), 12f, 11),
            Move(MoveId.Air1, 16, 8, MoveId.Air2, Hit(3, 7, 1.5f, 5, 1f, 0, 3, 18, 4, 0.8f, 1.1f), 0, 0, true),
            Move(MoveId.Air2, 16, 8, MoveId.Air3, Hit(3, 7, 1.5f, 5, 1f, 0, 3, 18, 4, 0.8f, 1.1f), 0, 0, true),
            Move(MoveId.Air3, 22, 14, MoveId.Air1, Hit(5, 9, 1.7f, 9, 5f, -12f, 6, 20, 6, 0.8f, 1.1f), 0, 0, true),
            Move(MoveId.Dive, 60, 60, MoveId.Air1, Hit(4, 60, 1.2f, 10, 3f, 5f, 5, 20, 6, 0.4f, 0.8f), 0, 0, true),
            new MoveDef { Id = MoveId.Spin, Duration = 40, ChainFrom = 26, Next = MoveId.Jab1,
                Hits = new[] { SpinPulse(5), SpinPulse(11), SpinPulse(17) } }
        };

        private static HitDef EnemyHit(float from, float to, float reach, float halfZ, float dmg, float knock, bool heavy) => new HitDef
        {
            From = from, To = to, Offset = new Vec3(reach * 0.5f, 0.9f, 0f), Half = new Vec3(reach * 0.5f, 0.9f, halfZ),
            Damage = dmg, KnockX = knock, Hitstop = 4, Hitstun = 14, Heavy = heavy
        };

        /// <summary>Reaches jumping heroes too, so hovering over the boss is not a free win.</summary>
        private static HitDef Tall(HitDef h) { h.Offset.Y = 1.9f; h.Half.Y = 1.9f; return h; }

        private static EnemyDef[] Enemies() => new[]
        {
            new EnemyDef { Kind = EnemyKind.Grunt, MaxHp = 40, Speed = 2.6f, BodyHalf = new Vec3(0.4f, 0.8f, 0.3f), AttackRange = 1.3f,
                Moves = new[] { new MoveDef { Id = MoveId.GruntSwing, Duration = 54,
                    Hits = new[] { EnemyHit(30, 34, 1.5f, 0.35f, 8, 3f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Brute, MaxHp = 100, Speed = 1.9f, BodyHalf = new Vec3(0.6f, 1.1f, 0.4f), AttackRange = 1.7f,
                CooldownMin = 70, CooldownMax = 130,
                Moves = new[] { new MoveDef { Id = MoveId.BruteSmash, Duration = 75,
                    Hits = new[] { EnemyHit(42, 47, 2.0f, 0.45f, 15, 5f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Boss, MaxHp = 650, Speed = 2.6f, BodyHalf = new Vec3(0.9f, 1.5f, 0.5f), Armored = true,
                AttackRange = 2.6f, CooldownMin = 40, CooldownMax = 60,
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.BossSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(54, 60, 3.2f, 1.1f, 20, 6f, true)) } },
                    new MoveDef { Id = MoveId.BossCharge, Duration = 104, LungeSpeed = 13f, LungeFrom = 60, LungeTo = 96,
                        Hits = new[] { EnemyHit(60, 96, 1.3f, 0.5f, 18, 7f, true) } }
                } },
            new EnemyDef { Kind = EnemyKind.Dummy, MaxHp = 200, Speed = 0, BodyHalf = new Vec3(0.4f, 0.8f, 0.3f), Moves = new MoveDef[0] }
        };
    }
}
