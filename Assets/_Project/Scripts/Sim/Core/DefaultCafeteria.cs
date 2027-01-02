namespace PencilCase.Sim
{
    public static partial class DefaultContent
    {
        // ---- Level 3: Food Fight Frenzy ----

        /// <summary>
        /// Through the cafeteria at lunchtime: along a bench full of lunchboxes, over a table with spilled milk, up two milk crates onto
        /// the serving line, down a steel chute onto the conveyor belt for dirty trays, and up to the mystery meat counter.
        /// The same scale as the other levels, so all obstacles are real food and dishes of the size that is needed: a ketchup bottle
        /// lies on its side, because it is four units tall. No step or ledge is higher than 1.3.
        /// </summary>
        private static StageDef CafeteriaStage() => new StageDef
        {
            Zones = new[]
            {
                new ZoneDef { Name = "Lunchbox Row", FromX = -20f },
                new ZoneDef { Name = "Cafeteria Table", FromX = 30f },
                new ZoneDef { Name = "Serving Line", FromX = 68f },
                new ZoneDef { Name = "Dish Return", FromX = 108f },
                new ZoneDef { Name = "Mystery Meat Counter", FromX = 144f }
            },
            Ground = new[]
            {
                At(GroundKind.LunchBench, -20f, 1.2f), At(GroundKind.CheckeredTray, 25f, 1.2f),
                At(GroundKind.CafeteriaTable, 32f, 2.2f), At(GroundKind.CafeteriaTable, 61.6f, 2.2f),
                // The crates are real ones, 33 cm wide: one sees the top of a stack that stands beside the table.
                At(GroundKind.MilkCrate, 61.6f, 2.8f), At(GroundKind.MilkCrate, 68.2f, 2.8f),
                At(GroundKind.SteelCounter, 68.2f, 3.4f), At(GroundKind.TrayChute, 102f, 3.4f),
                At(GroundKind.Conveyor, 110f, 0.8f, 0f, 6.0f), At(GroundKind.Conveyor, 139f, 0.8f, 0f, 6.0f),
                At(GroundKind.TrayStair, 139f, 1.45f, 0f, 6.0f), At(GroundKind.TrayStair, 142f, 1.45f, 0f, 6.0f), // Higher than SameFloor above the belt, so that dashers come up instead of running into it.
                At(GroundKind.TrayStair, 142f, 2.0f, 0f, 6.0f), At(GroundKind.MeatCounter, 145f, 2.0f, 0f, 6.0f), At(GroundKind.MeatCounter, 184f, 2.0f, 0f, 6.0f)
            },
            Blocks = new[]
            {
                // Lunchbox row. Juice boxes lie on their side: standing up they are taller than a jump.
                Solid(BlockKind.JuiceBox, 6.2f, 8.3f, 3.4f, 4.45f, 2.0f),
                Solid(BlockKind.FoilSandwich, 9.4f, 11.8f, 1.0f, 3.1f, 1.85f),
                Solid(BlockKind.JuiceBox, 12.8f, 14.9f, 3.9f, 4.95f, 2.0f),
                Solid(BlockKind.FoilSandwich, 16.6f, 19.0f, 2.9f, 5.0f, 1.85f),
                Solid(BlockKind.JuiceBox, 18.6f, 20.7f, 0.6f, 1.65f, 2.0f),
                Breakable(BlockKind.CrackerPack, 22.3f, 24.8f, 3.4f, 4.8f, 2.55f, true),
                // Cafeteria table. The napkin and the jello both lead up onto the paper trays.
                Ramp(BlockKind.NapkinRamp, 41.8f, 45.0f, 3.9f, 5.5f, 2.2f, 3.4f),
                Solid(BlockKind.TrayDeck, 45.0f, 58.0f, 3.9f, 5.5f, 3.4f),
                Solid(BlockKind.Ketchup, 46.4f, 50.1f, 1.5f, 2.7f, 3.4f),
                Solid(BlockKind.Mustard, 55.6f, 59.3f, 0.6f, 1.8f, 3.4f),
                // Serving line: a pane of glass over a row of steel pans, which are 6.5 cm deep everywhere in the world.
                Solid(BlockKind.SneezeGuard, 76.0f, 98.0f, 3.9f, 5.5f, 4.7f),
                // Dish return. Only the front of these trays is on the belt.
                Solid(BlockKind.PastelTrays, 112.4f, 117.4f, 3.7f, 6.0f, 1.9f),
                Solid(BlockKind.DishRack, 122.5f, 133.5f, 4.3f, 6.0f, 2.0f),
                Breakable(BlockKind.SnackTray, 135.2f, 137.8f, 3.4f, 5.4f, 1.6f, true),
                // Boss
                Solid(BlockKind.CounterTrays, 148.6f, 154.3f, 2.9f, 6.0f, 3.3f),
                Solid(BlockKind.CounterTrays, 165.7f, 171.4f, 2.9f, 6.0f, 3.3f)
            },
            Surfaces = new[] { Puddle(SurfaceKind.Milk, 37.6f, 2.0f, 2.6f, 1.25f), Puddle(SurfaceKind.Milk, 53.0f, 1.9f, 1.8f, 0.95f) },
            Pads = new[]
            {
                new PadDef { Kind = PadKind.RedJello, X = 42.5f, Z = 2.5f },
                new PadDef { Kind = PadKind.LimeJello, X = 73.5f, Z = 4.6f },
                // Right against the rack, or the belt would carry whoever stands there onto it, over and over.
                new PadDef { Kind = PadKind.LimeJello, X = 121.6f, Z = 5.1f },
                new PadDef { Kind = PadKind.RedJello, X = 157.0f, Z = 0.9f, Late = true }, new PadDef { Kind = PadKind.LimeJello, X = 163.0f, Z = 0.9f, Late = true }
            },
            Fans = new[]
            {
                // In the fight with the baron two of them take turns.
                Vent(79.0f, 2.2f, 0), Vent(85.0f, 1.7f, 0), Vent(94.0f, 2.4f, 75),
                new FanDef { Kind = FanKind.Conveyor, X = 110f, Reach = 29f }
            }
        };

        private static FanDef Vent(float x, float z, int late) => new FanDef { Kind = FanKind.Steam, X = x, Z = z, Mouth = 1.1f, Spread = 1.1f, Reach = 1f, Late = late };

        // The first wave of each fight is the one from the design. Like in the hallway most have a second one, or it would be easier than that.
        // Slingers stand close to the front of their ledge, where an uppercut from below still gets them.
        private static ArenaDef[] CafeteriaArenas() => new[]
        {
            new ArenaDef { Name = "Lunchbox Lineup", LockX = 15f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Grunt, 4), Group(EnemyKind.TaterTot, 2)), Wave(Group(EnemyKind.TaterTot, 3), Group(EnemyKind.Grunt, 3)) } },
            new ArenaDef { Name = "Spilled Milk Brawl", LockX = 42f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Grunt, 3), Above(EnemyKind.SpaghettiSlinger, 2, 5.5f, 4.3f), Group(EnemyKind.TaterTot, 2)),
                Wave(Group(EnemyKind.TaterTot, 3), Group(EnemyKind.Grunt, 3), Above(EnemyKind.SpaghettiSlinger, 1, 5.5f, 4.3f)) } },
            new ArenaDef { Name = "Checkered Tray Siege", LockX = 55f, ExtraAttackers = 2, Waves = new[] {
                Wave(Group(EnemyKind.Brute, 1), Above(EnemyKind.SpaghettiSlinger, 2, 0f, 4.3f), Group(EnemyKind.Dasher, 2)),
                Wave(Above(EnemyKind.SpaghettiSlinger, 2, 0f, 4.3f), Group(EnemyKind.Grunt, 3), Group(EnemyKind.TaterTot, 2)) } },
            new ArenaDef { Name = "Baron Brainfreeze", LockX = 90f, ExtraAttackers = 2, Waves = new[] {
                Wave(Above(EnemyKind.SpaghettiSlinger, 2, 1.5f, 4.3f), Group(EnemyKind.TaterTot, 2)),
                Wave(Group(EnemyKind.BaronBrainfreeze, 1), Above(EnemyKind.SpaghettiSlinger, 2, 1.5f, 4.3f), Group(EnemyKind.Grunt, 2)) } },
            new ArenaDef { Name = "Conveyor Rush", LockX = 120f, ExtraAttackers = 2, Waves = new[] {
                    Wave(Group(EnemyKind.Dasher, 2), Above(EnemyKind.SpaghettiSlinger, 2, 5.2f, 4.7f), Group(EnemyKind.TaterTot, 2)),
                    Wave(Group(EnemyKind.TaterTot, 3), Above(EnemyKind.SpaghettiSlinger, 2, 5.2f, 4.7f), Group(EnemyKind.Dasher, 2), Group(EnemyKind.Grunt, 2)) },
                Cues = new[] { Cue(0, HazardKind.Apple, 300, 600, 3, 2.2f), Cue(1, HazardKind.Apple, 200, 540, 4, 2.2f) } },
            new ArenaDef { Name = "Tray Return Chaos", LockX = 134f, ExtraAttackers = 2, Waves = new[] {
                    Wave(Group(EnemyKind.Brute, 2), Above(EnemyKind.SpaghettiSlinger, 2, -3.5f, 4.7f), Group(EnemyKind.Dasher, 2)),
                    Wave(Group(EnemyKind.TaterTot, 3), Above(EnemyKind.SpaghettiSlinger, 2, -3.5f, 4.7f), Group(EnemyKind.Grunt, 3)) },
                Cues = new[] { Cue(0, HazardKind.Apple, 200, 660, 4, 1.2f), Cue(0, HazardKind.Apple, 480, 660, 4, 2.9f), Cue(1, HazardKind.Apple, 240, 540, 4, 1.2f) } },
            new ArenaDef { Name = "King Mega-Melt", LockX = 160f, ExtraAttackers = 2, Waves = new[] {
                new WaveDef { Groups = new[] { Group(EnemyKind.KingMegaMelt, 1) }, Helpers = new[] { Group(EnemyKind.TaterTot, 2), Group(EnemyKind.Grunt, 1) }, HelpersEvery = 600 } } }
        };
    }
}
