namespace PencilCase.Sim
{
    public static partial class DefaultContent
    {
        // ---- Level 2: Hall Pass Havoc ----

        /// <summary>
        /// Out of the classroom and down the hallway: along the chalk rail, over the bench under the coat hooks, up through a row of
        /// open lockers, down onto the wet floor by the water fountain, and up onto the bench in front of the trophy case.
        /// The same scale as level 1, and no step or ledge is higher than 1.3.
        /// </summary>
        private static StageDef HallStage() => new StageDef
        {
            Zones = new[]
            {
                new ZoneDef { Name = "Chalkboard Tray", FromX = -20f },
                new ZoneDef { Name = "Coat Hooks", FromX = 30f },
                new ZoneDef { Name = "Open Lockers", FromX = 62f },
                new ZoneDef { Name = "Water Fountain", FromX = 104f },
                new ZoneDef { Name = "Trophy Case", FromX = 139f }
            },
            Ground = new[]
            {
                // The rail is narrow, so lanes matter from the very first fight.
                At(GroundKind.ChalkTray, -20f, 3.0f, 1.1f, 4.3f), At(GroundKind.Yardstick, 26f, 3.0f, 1.1f, 4.3f),
                At(GroundKind.CubbyBench, 33f, 1.4f, 0f, 5.6f),
                // Squeezed between big backpacks.
                At(GroundKind.CubbyBench, 50f, 1.4f, 0f, 5.6f), At(GroundKind.CubbyBench, 52f, 1.4f, 1.0f, 4.6f), At(GroundKind.CubbyBench, 57f, 1.4f, 1.0f, 4.6f),
                At(GroundKind.CubbyBench, 58.5f, 1.4f), At(GroundKind.Crate, 58.5f, 2.4f), At(GroundKind.Crate, 62f, 2.4f),
                At(GroundKind.Locker, 62f, 3.4f), At(GroundKind.Binder, 98f, 3.4f),
                At(GroundKind.Linoleum, 107f, 0f, 0f, 6.0f), At(GroundKind.Linoleum, 136f, 0f, 0f, 6.0f),
                At(GroundKind.BenchStep, 136f, 1.0f, 0f, 6.0f), At(GroundKind.BenchStep, 139f, 1.0f, 0f, 6.0f),
                At(GroundKind.TrophyBench, 139f, 2.0f, 0f, 6.0f), At(GroundKind.TrophyBench, 180f, 2.0f, 0f, 6.0f)
            },
            Blocks = new[]
            {
                // Chalkboard tray. Nothing stands where the felt eraser comes through.
                Solid(BlockKind.ChalkStick, 2.9f, 4.5f, 1.5f, 2.1f, 3.6f),
                Solid(BlockKind.ChalkStick, 5.0f, 6.6f, 3.3f, 3.9f, 3.6f),
                Breakable(BlockKind.ChalkBox, 23.6f, 25.7f, 2.7f, 4.2f, 4.35f, true),
                // Coat hooks
                // Real things of the right size, never big things made small: heroes are paper figures ten centimetres tall.
                Breakable(BlockKind.FlashCards, 35.2f, 37.1f, 0.6f, 2.1f, 2.7f, false),
                Ramp(BlockKind.ClipboardRamp, 34.0f, 40.2f, 4.0f, 5.6f, 1.4f, 2.7f),
                Solid(BlockKind.NotebookPile, 40.2f, 49.8f, 4.0f, 5.6f, 2.7f),
                Solid(BlockKind.PinBox, 41.1f, 42.3f, 0.2f, 2.3f, 2.25f),
                Breakable(BlockKind.FlashCards, 44.2f, 46.1f, 0.3f, 1.8f, 2.7f, false),
                Solid(BlockKind.PinBox, 47.5f, 48.7f, 1.4f, 3.3f, 2.25f),
                // Lockers
                Ramp(BlockKind.PlannerRamp, 71.4f, 74.2f, 3.9f, 5.5f, 3.4f, 4.6f),
                Solid(BlockKind.LockerShelf, 74.2f, 92.8f, 3.9f, 5.5f, 4.6f),
                Ramp(BlockKind.PlannerRamp, 92.8f, 95.6f, 3.9f, 5.5f, 4.6f, 3.4f),
                // Water fountain. The paper cups stand upside down and are cover: a dasher that runs into one is dizzy.
                Solid(BlockKind.PaperCup, 112.4f, 113.7f, 1.2f, 2.5f, 1.35f),
                Solid(BlockKind.FountainBasin, 118f, 129f, 4.3f, 6.0f, 1.3f),
                Solid(BlockKind.PaperCup, 121.0f, 122.3f, 0.5f, 1.8f, 1.35f),
                Breakable(BlockKind.MilkCarton, 133.0f, 134.9f, 4.0f, 5.4f, 1.4f, true),
                // Boss
                Solid(BlockKind.Yearbooks, 145.9f, 150.3f, 2.9f, 6.0f, 3.3f),
                Solid(BlockKind.Yearbooks, 161.7f, 166.1f, 2.9f, 6.0f, 3.3f)
            },
            Surfaces = new[] { Puddle(SurfaceKind.Water, 117.4f, 2.5f, 2.6f, 1.25f), Puddle(SurfaceKind.Water, 126.0f, 2.6f, 1.9f, 1.0f) },
            Pads = new[]
            {
                new PadDef { X = 69.9f, Z = 4.6f },
                // In front of the second magnet, which draws whoever bounces here back onto the shelf.
                new PadDef { X = 80.5f, Z = 1.4f },
                new PadDef { X = 115.6f, Z = 5.1f },
                new PadDef { X = 153.0f, Z = 0.9f, Late = true }, new PadDef { X = 159.0f, Z = 0.9f, Late = true }
            },
            Fans = new[] { Magnet(72f, -0.8f, 0), Magnet(80.5f, -0.8f, 0), Magnet(90.6f, 0.9f, 75) }
        };

        private static FanDef Magnet(float x, float force, int late) =>
            new FanDef { Kind = FanKind.Magnet, X = x, Z = 6.2f, Reach = 6.2f, Mouth = 1.2f, Spread = 1.8f, Force = force, Late = late };
        private static BlockDef Breakable(BlockKind kind, float x0, float x1, float z0, float z1, float top, bool heart)
        { var b = Solid(kind, x0, x1, z0, z1, top); b.Hits = 3; b.Heart = heart; return b; }

        private static ArenaDef[] HallArenas() => new[]
        {
            new ArenaDef { Name = "Chalk Rail Run", LockX = 15f, ExtraAttackers = 2, Waves = new[] {
                    Wave(Group(EnemyKind.Grunt, 4), Group(EnemyKind.Hopper, 2)), Wave(Group(EnemyKind.Grunt, 3), Group(EnemyKind.Hopper, 2)) },
                Cues = new[] { Cue(0, HazardKind.FeltEraser, 210, 480, 2, 1.9f), Cue(0, HazardKind.FeltEraser, 450, 480, 2, 3.5f), Cue(1, HazardKind.FeltEraser, 150, 420, 3, 3.5f) } },
            new ArenaDef { Name = "Coat Hook Ambush", LockX = 45f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Grunt, 4), Above(EnemyKind.Tosser, 2, 0f, 4.4f), Group(EnemyKind.Swooper, 2)),
                Wave(Group(EnemyKind.Swooper, 3), Group(EnemyKind.Grunt, 3), Above(EnemyKind.Tosser, 1, 0f, 4.4f)) } },
            new ArenaDef { Name = "Hall Pass Choke", LockX = 55f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Brute, 1), Group(EnemyKind.Grunt, 3), Group(EnemyKind.Swooper, 2), Group(EnemyKind.Dasher, 1)) } },
            new ArenaDef { Name = "Locker Troll", LockX = 86f, ExtraAttackers = 1, Waves = new[] {
                Wave(Group(EnemyKind.MagnetImp, 2), Above(EnemyKind.Tosser, 2, -1.5f, 4.3f)),
                Wave(Group(EnemyKind.LockerTroll, 1), Group(EnemyKind.MagnetImp, 2), Above(EnemyKind.Tosser, 2, -1.5f, 4.3f)) } },
            new ArenaDef { Name = "Fountain Slip-Up", LockX = 118f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Dasher, 2), Group(EnemyKind.MagnetImp, 2), Above(EnemyKind.Tosser, 1, 2.5f, 4.7f)),
                Wave(Group(EnemyKind.MagnetImp, 3), Above(EnemyKind.Tosser, 2, 2.5f, 4.7f), Group(EnemyKind.Dasher, 2)) } },
            new ArenaDef { Name = "Runaway Stampede", LockX = 131f, ExtraAttackers = 1, Waves = new[] {
                    Wave(Group(EnemyKind.Brute, 2), Group(EnemyKind.Swooper, 2), Group(EnemyKind.Dasher, 2)) },
                Cues = new[] { Cue(0, HazardKind.TennisBall, 200, 720, 4, 1.1f), Cue(0, HazardKind.TennisBall, 440, 720, 4, 3.1f), Cue(0, HazardKind.Apple, 680, 720, 3, 2.1f) } },
            new ArenaDef { Name = "The Hall Monitor", LockX = 156f, ExtraAttackers = 1, Waves = new[] {
                new WaveDef { Groups = new[] { Group(EnemyKind.HallMonitor, 1) }, Helpers = new[] { Group(EnemyKind.Swooper, 2), Group(EnemyKind.Grunt, 1) }, HelpersEvery = 840 } } }
        };

        private static HazardCue Cue(int wave, HazardKind kind, int delay, int every, int times, float z) => new HazardCue { Wave = wave, Kind = kind, Delay = delay, Every = every, Times = times, Z = z };
    }
}
