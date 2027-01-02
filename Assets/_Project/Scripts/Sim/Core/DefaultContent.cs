namespace PencilCase.Sim
{
    /// <summary>Starting numbers. The setup command copies them into assets; tests use them directly.</summary>
    public static partial class DefaultContent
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
            Hazards = Hazards(),
            Levels = new[]
            {
                new LevelDef { Name = "The Great Desk Escape", Place = "The Classroom", Goal = "Get the pencil case back!", MapX = -590f, MapY = 165f, Won = "PENCIL CASE SAVED!", Stage = DeskStage(), Arenas = DeskArenas() },
                new LevelDef { Name = "Hall Pass Havoc", Place = "The Hallway", Goal = "Get the golden hall pass back!", MapX = -65f, MapY = 178f, Won = "HALL PASS SAVED!", Stage = HallStage(), Arenas = HallArenas() },
                new LevelDef { Name = "Food Fight Frenzy", Place = "The Cafeteria", Goal = "Get the golden spork back!", MapX = 460f, MapY = 165f, Won = "GOLDEN SPORK SAVED!", Dance = true, Stage = CafeteriaStage(), Arenas = CafeteriaArenas() }
            }
        };

        // ---- Level 1: The Great Desk Escape. Level 2 is in DefaultHallway.cs and level 3 in DefaultCafeteria.cs. ----

        /// <summary>
        /// A classroom, from left to right: down off the desk, through the cubby under it, up onto the window sill, down
        /// an easel to the art table and up to the boss. Jumps reach 1.79, so no step or ledge is higher than 1.4.
        /// One unit is five centimetres, and everything has the size it has in real life: a crayon box is 10 cm long.
        /// </summary>
        private static StageDef DeskStage() => new StageDef
        {
            Zones = new[]
            {
                new ZoneDef { Name = "Notebook Desk", FromX = -20f },
                new ZoneDef { Name = "Art Supply Cubby", FromX = 46f },
                new ZoneDef { Name = "Window Sill", FromX = 85f },
                new ZoneDef { Name = "Art Table", FromX = 121f },
                new ZoneDef { Name = "Pencil Case Throne", FromX = 151f }
            },
            Ground = new[]
            {
                At(GroundKind.Desk, -20f, 2.0f), At(GroundKind.Notebook, 18f, 2.0f), At(GroundKind.Textbook, 23f, 3.2f),
                At(GroundKind.Ruler, 39f, 3.2f), At(GroundKind.Rug, 46f, 0f, 0f, 6.2f),
                // Past the lunchboxes the path steps in front of the glue bottle, then squeezes between the craft bins.
                At(GroundKind.Rug, 59.5f, 0f, 0f, 6.2f), At(GroundKind.Rug, 60.5f, 0f, 0f, 5.2f),
                At(GroundKind.Rug, 62f, 0f, 0f, 5.2f), At(GroundKind.Rug, 65f, 0f, 1.2f, 4.8f), At(GroundKind.Rug, 74f, 0f, 1.2f, 4.8f),
                // Two points at one X are a step: up the backpack and a stool to the window sill.
                At(GroundKind.Rug, 77f, 0f), At(GroundKind.Backpack, 77f, 1.3f), At(GroundKind.Backpack, 81f, 1.3f), At(GroundKind.Backpack, 81f, 2.6f),
                At(GroundKind.Backpack, 85f, 2.6f), At(GroundKind.Sill, 85f, 4.0f), At(GroundKind.Easel, 113f, 4.0f),
                At(GroundKind.ArtTable, 121f, 0.8f, 0f, 6.0f), At(GroundKind.ArtTable, 149f, 0.8f, 0f, 6.0f),
                At(GroundKind.BookStair, 149f, 1.1f, 0f, 6.0f), At(GroundKind.BookStair, 151f, 1.1f, 0f, 6.0f),
                // An oak table with a big open sketchbook in the middle of the arena.
                At(GroundKind.Desk, 151f, 1.45f, 0f, 6.0f), At(GroundKind.Desk, 156.5f, 1.45f, 0f, 6.0f),
                At(GroundKind.Sketchbook, 156.5f, 1.8f, 0f, 6.0f), At(GroundKind.Sketchbook, 167.5f, 1.8f, 0f, 6.0f),
                At(GroundKind.Desk, 167.5f, 1.45f, 0f, 6.0f), At(GroundKind.Desk, 185f, 1.45f, 0f, 6.0f)
            },
            Blocks = new[]
            {
                // Desk
                // Flat, as erasers are: lower than StepHeight, so everybody simply walks over them.
                Solid(BlockKind.Eraser, 15.7f, 17.5f, 1.0f, 2.0f, 2.35f),
                Solid(BlockKind.Eraser, 13.2f, 15.0f, 3.5f, 4.5f, 2.35f),
                Crate(35.0f, 37.1f, 0.9f, 2.4f, 3.75f, true),
                // Cubby
                Ramp(BlockKind.RulerRamp, 47.0f, 50.0f, 4.5f, 6.2f, 0f, 1.4f),
                Solid(BlockKind.Lunchbox, 50.0f, 59.5f, 4.5f, 6.2f, 1.4f),
                Solid(BlockKind.ToyBlock, 59.8f, 60.8f, 0.7f, 1.7f, 1.0f),
                // Window sill
                Solid(BlockKind.PlantPot, 89.5f, 90.8f, 1.6f, 2.8f, 5.35f),
                Solid(BlockKind.BookBridge, 98.0f, 106.4f, 3.9f, 5.5f, 5.4f),
                Solid(BlockKind.PlantPot, 97.2f, 98.4f, 0.7f, 1.8f, 5.35f),
                Solid(BlockKind.PlantPot, 103.4f, 104.6f, 1.9f, 3.0f, 5.35f),
                Solid(BlockKind.Paperclip, 99.95f, 101.6f, 0.1f, 1.7f, 4.45f),
                Solid(BlockKind.Paperclip, 108.75f, 110.4f, 2.3f, 4.5f, 4.45f),
                // Art table
                Solid(BlockKind.Palette, 123.8f, 128.6f, 1.2f, 3.6f, 1.1f),
                Ramp(BlockKind.RulerRamp, 131.0f, 133.8f, 4.3f, 6.0f, 0.8f, 2.2f),
                Solid(BlockKind.SketchbookTerrace, 133.8f, 142.2f, 4.3f, 6.0f, 2.2f),
                Ramp(BlockKind.RulerRamp, 142.2f, 145.0f, 4.3f, 6.0f, 2.2f, 0.8f),
                Crate(131.4f, 133.5f, 0.3f, 1.8f, 1.35f, false),
                Crate(142.8f, 144.9f, 2.0f, 3.5f, 1.35f, true),
                // Boss
                Solid(BlockKind.Dictionary, 151.9f, 156.3f, 2.9f, 6.0f, 2.75f),
                Solid(BlockKind.Dictionary, 167.7f, 172.1f, 2.9f, 6.0f, 2.75f)
            },
            Surfaces = new[]
            {
                Puddle(SurfaceKind.Glue, 52.6f, 1.9f, 1.7f, 0.85f), Puddle(SurfaceKind.Glue, 57.0f, 3.3f, 1.2f, 0.7f),
                Puddle(SurfaceKind.Paint, 135.6f, 2.4f, 1.8f, 0.95f), Puddle(SurfaceKind.Paint, 140.6f, 1.3f, 1.8f, 0.95f)
            },
            Pads = new[]
            {
                new PadDef { X = 95.4f, Z = 4.5f },
                new PadDef { X = 159.0f, Z = 0.9f, Late = true }, new PadDef { X = 165.0f, Z = 0.9f, Late = true }
            },
            // In sight during the whole fight with Captain Scribble, and blowing right across it.
            Fans = new[] { new FanDef { X = 107.9f, Z = 6.2f } }
        };

        private static GroundPoint At(GroundKind kind, float x, float y, float zMin = 0f, float zMax = 5.5f) => new GroundPoint(kind, x, y, zMin, zMax);
        private static BlockDef Ramp(BlockKind kind, float x0, float x1, float z0, float z1, float top0, float top1) =>
            new BlockDef { Kind = kind, X0 = x0, X1 = x1, Z0 = z0, Z1 = z1, Top0 = top0, Top1 = top1 };
        private static BlockDef Solid(BlockKind kind, float x0, float x1, float z0, float z1, float top) => Ramp(kind, x0, x1, z0, z1, top, top);
        private static BlockDef Crate(float x0, float x1, float z0, float z1, float top, bool heart)
        { var b = Solid(BlockKind.CrayonBox, x0, x1, z0, z1, top); b.Hits = 3; b.Heart = heart; return b; }
        private static SurfaceDef Puddle(SurfaceKind kind, float x, float z, float halfX, float halfZ) =>
            new SurfaceDef { Kind = kind, X = x, Z = z, HalfX = halfX, HalfZ = halfZ };

        // Enemies on a ledge stand close to its front, where an uppercut from below still gets them.
        private static ArenaDef[] DeskArenas() => new[]
        {
            new ArenaDef { Name = "Desk Warm-Up", LockX = 10f, ExtraAttackers = 1, Waves = new[] {
                Wave(EnemyKind.Grunt, 3), Wave(Group(EnemyKind.Grunt, 2), Group(EnemyKind.Hopper, 2)) } },
            new ArenaDef { Name = "Textbook Terrace", LockX = 31f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Grunt, 3), Group(EnemyKind.Hopper, 2)), Wave(Group(EnemyKind.Hopper, 3), Group(EnemyKind.Grunt, 2)) } },
            new ArenaDef { Name = "Cubby Ambush", LockX = 54f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Grunt, 4), Above(EnemyKind.Tosser, 1, 1.5f, 4.9f)),
                Wave(Group(EnemyKind.Grunt, 3), Above(EnemyKind.Tosser, 2, 0f, 4.9f), Group(EnemyKind.Hopper, 1)) } },
            new ArenaDef { Name = "Bin Choke Point", LockX = 68f, ExtraAttackers = 1, Waves = new[] {
                    Wave(Group(EnemyKind.Brute, 1), Group(EnemyKind.Grunt, 2)),
                    Wave(Group(EnemyKind.Brute, 1), Group(EnemyKind.Grunt, 2), Group(EnemyKind.Tosser, 1)) },
                Cues = new[] { new HazardCue { Kind = HazardKind.Marker, Wave = 0, Delay = 240, Every = 540, Times = 2, Z = 3f },
                               new HazardCue { Kind = HazardKind.Marker, Wave = 1, Delay = 300, Every = 540, Times = 3, Z = 3f } } },
            new ArenaDef { Name = "Captain Scribble", LockX = 100f, ExtraAttackers = 1, Waves = new[] {
                Wave(Group(EnemyKind.Dasher, 2), Above(EnemyKind.Tosser, 1, 2.5f, 4.3f), Group(EnemyKind.Grunt, 1)),
                Wave(Group(EnemyKind.Captain, 1), Above(EnemyKind.Tosser, 1, 2.5f, 4.3f), Group(EnemyKind.Dasher, 1)) } },
            new ArenaDef { Name = "Art Table Siege", LockX = 138f, ExtraAttackers = 1, Waves = new[] {
                    Wave(Group(EnemyKind.Hopper, 2), Group(EnemyKind.Dasher, 2)),
                    Wave(Group(EnemyKind.Brute, 1), Group(EnemyKind.Grunt, 2), Above(EnemyKind.Tosser, 2, 0f, 4.7f)),
                    Wave(Group(EnemyKind.Dasher, 2), Group(EnemyKind.Grunt, 3), Above(EnemyKind.Tosser, 1, 0f, 4.7f)) },
                Cues = new[] { new HazardCue { Kind = HazardKind.PaperPlane, Wave = 0, Delay = 200, Every = 420, Times = 2, Z = 1.7f },
                               new HazardCue { Kind = HazardKind.PaperPlane, Wave = 2, Delay = 200, Every = 360, Times = 4, Z = 1.7f } } },
            new ArenaDef { Name = "Scribble Cat", LockX = 162f, Waves = new[] {
                new WaveDef { Groups = new[] { Group(EnemyKind.Boss, 1) }, Helpers = new[] { Group(EnemyKind.Grunt, 1), Group(EnemyKind.Hopper, 1) }, HelpersEvery = 1080 } } }
        };

        private static SpawnGroup Above(EnemyKind k, int n, float x, float z) => new SpawnGroup { Kind = k, BaseCount = n, Drop = true, X = x, Z = z };
        private static WaveDef Wave(params SpawnGroup[] groups) => new WaveDef { Groups = groups };

        private static SpawnGroup Group(EnemyKind k, int n) => new SpawnGroup { Kind = k, BaseCount = n };
        private static WaveDef Wave(EnemyKind k, int n) => Wave(Group(k, n));

        private static HitDef Hit(float from, float to, float reach, float dmg, float knock, float launch,
            int stop, int stun, float meter, float y = 1f, float halfY = 0.9f) => new HitDef
        {
            From = from, To = to, Offset = new Vec3(reach * 0.5f, y, 0f), Half = new Vec3(reach * 0.5f, halfY, 0.6f),
            Damage = dmg, KnockX = knock, LaunchY = launch, Hitstop = stop, Hitstun = stun, Meter = meter
        };

        private static MoveDef Move(MoveId id, float dur, float chain, MoveId next, HitDef hit,
            float lunge = 0f, float lungeTo = 0f, bool air = false) => new MoveDef
        { Id = id, Duration = dur, ChainFrom = chain, Next = next, Hits = new[] { hit }, LungeSpeed = lunge, LungeTo = lungeTo, Air = air };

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
            Move(MoveId.Dive, 60, 60, MoveId.Air1, Hit(4, 60, 1.2f, 10, 3f, 5f, 5, 20, 6, 0.4f, 0.8f), 0, 0, true)
        };

        private static HitDef EnemyHit(float from, float to, float reach, float halfZ, float dmg, float knock, bool heavy) => new HitDef
        {
            From = from, To = to, Offset = new Vec3(reach * 0.5f, 0.9f, 0f), Half = new Vec3(reach * 0.5f, 0.9f, halfZ),
            Damage = dmg, KnockX = knock, Hitstop = 4, Hitstun = 14, Heavy = heavy
        };

        /// <summary>Reaches jumping heroes too, so hovering over the boss is not a free win.</summary>
        private static HitDef Tall(HitDef h) { h.Offset.Y = 1.9f; h.Half.Y = 1.9f; return h; }

        /// <summary>
        /// Every enemy answers mashing in its own way. Grunts can be stunned, but not once their swing is on its way. Brutes
        /// swing straight through hits and are only open once they are worn out. The rest want a jump, a step aside or a chase.
        /// </summary>
        private static EnemyDef[] Enemies() => new[]
        {
            new EnemyDef { Kind = EnemyKind.Grunt, MaxHp = 40, Speed = 2.8f, BodyHalf = new Vec3(0.4f, 0.8f, 0.3f), AttackRange = 1.3f,
                CooldownMin = 30, CooldownMax = 70,
                Moves = new[] { new MoveDef { Id = MoveId.GruntSwing, Duration = 50, CommitFrom = 8,
                    Hits = new[] { EnemyHit(28, 32, 1.5f, 0.35f, 8, 3f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Brute, MaxHp = 120, Speed = 2.1f, BodyHalf = new Vec3(0.6f, 1.1f, 0.4f), AttackRange = 1.7f,
                Stubborn = true, TiredTicks = 75, CooldownMin = 60, CooldownMax = 100,
                Moves = new[] { new MoveDef { Id = MoveId.BruteSmash, Duration = 62,
                    Hits = new[] { EnemyHit(42, 47, 2.1f, 0.55f, 16, 5f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Boss, MaxHp = 600, Speed = 2.6f, BodyHalf = new Vec3(0.9f, 1.5f, 0.5f), Armored = true,
                AttackRange = 2.6f, CooldownMin = 40, CooldownMax = 60, TiredTicks = 90, BonkTicks = 170, Rank = EnemyRank.Boss,
                Rhythm = new[] { MoveId.BossSlam, MoveId.BossCharge }, AngryRhythm = new[] { MoveId.BossInkSlam, MoveId.BossCharge },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.BossSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(54, 60, 3.2f, 1.1f, 20, 6f, true)) } },
                    new MoveDef { Id = MoveId.BossCharge, Duration = 104, LungeSpeed = 13f, LungeFrom = 60, LungeTo = 96,
                        Hits = new[] { EnemyHit(60, 96, 1.3f, 0.5f, 18, 7f, true) } },
                    // Takes the place of the plain slam once it is angry.
                    new MoveDef { Id = MoveId.BossInkSlam, Duration = 76, Throws = HazardKind.InkWave,
                        Hits = new[] { Tall(EnemyHit(56, 62, 3.2f, 1.1f, 20, 6f, true)) } }
                } },
            new EnemyDef { Kind = EnemyKind.Dummy, MaxHp = 200, Speed = 0, BodyHalf = new Vec3(0.4f, 0.8f, 0.3f), Moves = new MoveDef[0] },
            new EnemyDef { Kind = EnemyKind.Hopper, MaxHp = 35, Speed = 3.4f, BodyHalf = new Vec3(0.42f, 0.6f, 0.32f), AttackRange = 4.2f,
                CooldownMin = 70, CooldownMax = 130,
                Moves = new[] { new MoveDef { Id = MoveId.HopperLeap, Duration = 112, CommitFrom = 12, LeapY = 9.5f,
                    Hits = new[] { Around(28, 90, 0.6f, 0.55f, 0.45f, 8, 3.5f) } } } },
            new EnemyDef { Kind = EnemyKind.Tosser, MaxHp = 45, Speed = 2.4f, BodyHalf = new Vec3(0.4f, 0.95f, 0.3f), AttackRange = 8f,
                CooldownMin = 110, CooldownMax = 170,
                Moves = new[] { new MoveDef { Id = MoveId.TosserThrow, Duration = 66, Throws = HazardKind.Chalk, ThrowOnly = true,
                    Hits = new[] { EnemyHit(38, 40, 0.6f, 0.3f, 8, 2f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Dasher, MaxHp = 55, Speed = 3.6f, BodyHalf = new Vec3(0.42f, 0.85f, 0.3f), AttackRange = 8f,
                TiredTicks = 45, BonkTicks = 120, CooldownMin = 80, CooldownMax = 140,
                Moves = new[] { new MoveDef { Id = MoveId.DasherDash, Duration = 84, LungeSpeed = 13f, LungeFrom = 40, LungeTo = 78, CommitFrom = 40,
                    Hits = new[] { EnemyHit(40, 78, 1.0f, 0.4f, 10, 5f, false) } } } },
            new EnemyDef { Kind = EnemyKind.Captain, MaxHp = 280, Speed = 2.2f, BodyHalf = new Vec3(0.75f, 1.25f, 0.45f), Armored = true,
                AttackRange = 2.3f, CooldownMin = 35, CooldownMax = 60, TiredTicks = 85, Rank = EnemyRank.Captain,
                Rhythm = new[] { MoveId.CaptainSlam, MoveId.CaptainSweep },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.CaptainSlam, Duration = 68, Hits = new[] { Tall(EnemyHit(50, 56, 2.8f, 0.6f, 18, 6f, true)) } },
                    new MoveDef { Id = MoveId.CaptainSweep, Duration = 58, Hits = new[] { EnemyHit(40, 46, 2.7f, 1.2f, 12, 5f, false) } }
                } },

            // ---- From level 2 on ----
            // Out of reach of nobody, but hard to line up with: jump at it, swat it with an uppercut, or step out of its way.
            new EnemyDef { Kind = EnemyKind.Swooper, MaxHp = 35, Speed = 3.6f, BodyHalf = new Vec3(0.5f, 0.45f, 0.35f), Hover = 1.1f, AttackRange = 3.3f,
                CooldownMin = 80, CooldownMax = 140,
                Moves = new[] { new MoveDef { Id = MoveId.SwooperSwoop, Duration = 84, Hits = new[] { Around(34, 70, 0.5f, 0.35f, 0.45f, 8, 3.5f) } } } },
            // Drags heroes close and then butts them. Dodge out of its pull, or block, and hit it while it catches its breath.
            new EnemyDef { Kind = EnemyKind.MagnetImp, MaxHp = 60, Speed = 2.5f, BodyHalf = new Vec3(0.5f, 0.8f, 0.35f), AttackRange = 2.7f,
                TiredTicks = 50, CooldownMin = 60, CooldownMax = 110,
                Moves = new[] { new MoveDef { Id = MoveId.ImpTug, Duration = 70, CommitFrom = 14, PullSpeed = 3.4f, PullFrom = 14, PullTo = 44, PullRange = 3.4f,
                    Hits = new[] { EnemyHit(50, 55, 1.7f, 0.55f, 12, 5f, false) } } } },
            new EnemyDef { Kind = EnemyKind.LockerTroll, MaxHp = 320, Speed = 2.2f, BodyHalf = new Vec3(0.8f, 1.25f, 0.45f), Armored = true,
                AttackRange = 2.4f, CooldownMin = 35, CooldownMax = 60, TiredTicks = 85, Rank = EnemyRank.Captain,
                Rhythm = new[] { MoveId.CaptainSlam, MoveId.CaptainSweep },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.CaptainSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(52, 58, 3.0f, 0.7f, 18, 6f, true)) } },
                    // Low enough to jump over.
                    new MoveDef { Id = MoveId.CaptainSweep, Duration = 60, Hits = new[] { Low(EnemyHit(42, 48, 3.0f, 1.4f, 12, 5f, false)) } }
                } },
            new EnemyDef { Kind = EnemyKind.HallMonitor, MaxHp = 800, Speed = 2.7f, BodyHalf = new Vec3(0.95f, 1.5f, 0.5f), Armored = true,
                AttackRange = 2.6f, CooldownMin = 25, CooldownMax = 45, TiredTicks = 70, BonkTicks = 180, Rank = EnemyRank.Boss,
                Rhythm = new[] { MoveId.BossCharge, MoveId.WhistleSlam }, AngryRhythm = new[] { MoveId.WhistleBlast, MoveId.BossCharge, MoveId.SlipToss },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.BossCharge, Duration = 104, LungeSpeed = 13.5f, LungeFrom = 58, LungeTo = 94,
                        Hits = new[] { EnemyHit(58, 94, 1.3f, 0.5f, 18, 7f, true) } },
                    new MoveDef { Id = MoveId.WhistleSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(54, 60, 3.2f, 1.1f, 18, 6f, true)) } },
                    // Two rings, one jump each.
                    new MoveDef { Id = MoveId.WhistleBlast, Duration = 126, Throws = HazardKind.WhistleWave, ThrowCount = 2, ThrowGap = 50,
                        Hits = new[] { Tall(EnemyHit(50, 56, 2.4f, 0.9f, 14, 6f, true)) } },
                    new MoveDef { Id = MoveId.SlipToss, Duration = 78, Throws = HazardKind.DetentionSlip, ThrowOnly = true, ThrowCount = 2,
                        Hits = new[] { EnemyHit(44, 46, 0.6f, 0.3f, 6, 2f, false) } }
                } },

            // ---- From level 3 on ----
            // A hopper that is quicker on its feet: it winds up for less time and tumbles in a flatter arc.
            new EnemyDef { Kind = EnemyKind.TaterTot, MaxHp = 45, Speed = 3.9f, BodyHalf = new Vec3(0.42f, 0.8f, 0.32f), AttackRange = 4.6f,
                CooldownMin = 60, CooldownMax = 115,
                Moves = new[] { new MoveDef { Id = MoveId.HopperLeap, Duration = 98, CommitFrom = 12, LeapY = 9f,
                    Hits = new[] { Around(24, 80, 0.6f, 0.6f, 0.45f, 9, 4f) } } } },
            // Lobs meatballs, and every one of them can be sent right back.
            new EnemyDef { Kind = EnemyKind.SpaghettiSlinger, MaxHp = 50, Speed = 2.4f, BodyHalf = new Vec3(0.45f, 0.85f, 0.3f), AttackRange = 8f,
                CooldownMin = 110, CooldownMax = 170,
                Moves = new[] { new MoveDef { Id = MoveId.SlingerFling, Duration = 66, Throws = HazardKind.Meatball, ThrowOnly = true,
                    Hits = new[] { EnemyHit(38, 40, 0.6f, 0.3f, 8, 2f, false) } } } },
            new EnemyDef { Kind = EnemyKind.BaronBrainfreeze, MaxHp = 360, Speed = 2.3f, BodyHalf = new Vec3(0.8f, 1.3f, 0.45f), Armored = true,
                AttackRange = 2.5f, CooldownMin = 30, CooldownMax = 50, TiredTicks = 70, Rank = EnemyRank.Captain,
                Rhythm = new[] { MoveId.CaptainSlam, MoveId.CaptainSweep },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.CaptainSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(52, 58, 3.0f, 0.75f, 20, 6f, true)) } },
                    new MoveDef { Id = MoveId.CaptainSweep, Duration = 62, Hits = new[] { Low(EnemyHit(42, 49, 3.3f, 1.5f, 14, 5f, false)) } }
                } },
            new EnemyDef { Kind = EnemyKind.KingMegaMelt, MaxHp = 900, Speed = 2.7f, BodyHalf = new Vec3(1.05f, 1.5f, 0.5f), Armored = true,
                AttackRange = 2.7f, CooldownMin = 20, CooldownMax = 40, TiredTicks = 60, BonkTicks = 180, Rank = EnemyRank.Boss,
                Rhythm = new[] { MoveId.BossSlam, MoveId.BossCharge, MoveId.MeatballToss }, AngryRhythm = new[] { MoveId.BossInkSlam, MoveId.BossCharge, MoveId.MegaToss },
                Moves = new[]
                {
                    new MoveDef { Id = MoveId.BossSlam, Duration = 72, Hits = new[] { Tall(EnemyHit(54, 60, 3.3f, 1.15f, 22, 6f, true)) } },
                    new MoveDef { Id = MoveId.BossCharge, Duration = 104, LungeSpeed = 13.5f, LungeFrom = 58, LungeTo = 94,
                        Hits = new[] { EnemyHit(58, 94, 1.4f, 0.5f, 20, 7f, true) } },
                    // One after the other, so that both can be hit back.
                    new MoveDef { Id = MoveId.MeatballToss, Duration = 92, Throws = HazardKind.Meatball, ThrowOnly = true, ThrowCount = 2, ThrowGap = 32,
                        Hits = new[] { EnemyHit(40, 42, 0.6f, 0.3f, 8, 2f, false) } },
                    // The plain slam with grease in it: a ring of it sizzles over the counter.
                    new MoveDef { Id = MoveId.BossInkSlam, Duration = 76, Throws = HazardKind.SizzleWave,
                        Hits = new[] { Tall(EnemyHit(56, 62, 3.3f, 1.15f, 22, 6f, true)) } },
                    new MoveDef { Id = MoveId.MegaToss, Duration = 96, Throws = HazardKind.MegaMeatball, ThrowOnly = true,
                        Hits = new[] { EnemyHit(56, 58, 0.6f, 0.3f, 16, 4f, false) } }
                } }
        };

        private static HitDef Low(HitDef h) { h.Offset.Y = 0.5f; h.Half.Y = 0.5f; return h; }

        /// <summary>A hit all around the body instead of in front of it.</summary>
        private static HitDef Around(float from, float to, float halfX, float halfY, float halfZ, float dmg, float knock) => new HitDef
        { From = from, To = to, Offset = new Vec3(0f, halfY, 0f), Half = new Vec3(halfX, halfY, halfZ), Damage = dmg, KnockX = knock, Hitstop = 4, Hitstun = 14 };

        private static HazardDef[] Hazards() => new[]
        {
            new HazardDef { Kind = HazardKind.Chalk, Motion = HazardMotion.Lob, Half = new Vec3(0.7f, 0.7f, 0.55f), Life = 52, CanBeBatted = true, Hit = Splash(7, 2.5f) },
            Straight(HazardKind.PaperPlane, 0.45f, 0.2f, 0.35f, 6.5f, 240, 0.8f, 6, 2.5f, true),
            Straight(HazardKind.Marker, 0.35f, 0.35f, 1.5f, 4.5f, 300, 0.35f, 8, 4f),
            new HazardDef { Kind = HazardKind.InkWave, Motion = HazardMotion.Ring, Half = new Vec3(0.4f, 0.8f, 0f), Speed = 6.5f, Life = 95, Hit = Splash(12, 3f) },
            // Shorter than they are drawn, so that a hero who stands still can clear them with one jump and a little luck to spare.
            Straight(HazardKind.FeltEraser, 0.6f, 0.45f, 0.75f, 6f, 300, 0.45f, 8, 4f),
            Straight(HazardKind.TennisBall, 0.55f, 0.45f, 0.55f, 6.5f, 300, 0.45f, 8, 4f),
            Straight(HazardKind.Apple, 0.4f, 0.5f, 0.6f, 5f, 330, 0.5f, 10, 5f),
            new HazardDef { Kind = HazardKind.WhistleWave, Motion = HazardMotion.Ring, Half = new Vec3(0.4f, 0.8f, 0f), Speed = 6.5f, Life = 95, Hit = Splash(12, 3f) },
            Straight(HazardKind.DetentionSlip, 0.45f, 0.2f, 0.35f, 6f, 260, 0.8f, 6, 2.5f, true),
            // In the air for a little longer than chalk, and much easier to hit: as wide as half a hero.
            new HazardDef { Kind = HazardKind.Meatball, Motion = HazardMotion.Lob, Half = new Vec3(0.7f, 0.7f, 0.7f), Life = 62, CanBeBatted = true, Hit = Splash(8, 2.5f),
                Back = Smack(28, 7f, 7f) },
            new HazardDef { Kind = HazardKind.MegaMeatball, Motion = HazardMotion.Lob, Half = new Vec3(1.3f, 1.3f, 1.5f), Life = 84, CanBeBatted = true, Hit = Splash(16, 4f),
                Back = Smack(65, 9f, 9f), BackStun = 180 },
            new HazardDef { Kind = HazardKind.SizzleWave, Motion = HazardMotion.Ring, Half = new Vec3(0.4f, 0.8f, 0f), Speed = 6.5f, Life = 95, Hit = Splash(12, 3f) }
        };

        /// <summary>What something does that was hit back.</summary>
        private static HitDef Smack(float dmg, float knock, float launch) => new HitDef { From = 0, To = 1, Damage = dmg, KnockX = knock, LaunchY = launch, Hitstop = 7, Hitstun = 24 };

        private static HazardDef Straight(HazardKind kind, float halfX, float halfY, float halfZ, float speed, int life, float height, float dmg, float knock, bool paper = false) =>
            new HazardDef { Kind = kind, Motion = HazardMotion.Straight, Half = new Vec3(halfX, halfY, halfZ), Speed = speed, Life = life, Height = height, CanBeBatted = paper, Hit = Splash(dmg, knock) };

        private static HitDef Splash(float dmg, float knock) => new HitDef { From = 0, To = 1, Damage = dmg, KnockX = knock, Hitstop = 4, Hitstun = 14 };
    }
}
