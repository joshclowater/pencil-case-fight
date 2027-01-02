using System;

namespace PencilCase.Sim
{
    // Plain serializable data. Unity ScriptableObjects wrap these; the sim only ever reads them.

    /// <summary>Saved by number in GameConfig, so the numbers must not move. 12 was a spin attack.</summary>
    public enum MoveId
    {
        None, Jab1, Jab2, Hook, Finisher, Launcher, Sweep, DashAttack, Air1, Air2, Air3, Dive,
        GruntSwing = 13, BruteSmash, BossSlam, BossCharge,
        HopperLeap, TosserThrow, DasherDash, CaptainSlam, CaptainSweep, BossInkSlam,
        SwooperSwoop, ImpTug, WhistleSlam, WhistleBlast, SlipToss,
        SlingerFling, MeatballToss, MegaToss
    }

    /// <summary>Saved by number in GameConfig, so add new ones at the end.</summary>
    public enum EnemyKind { Grunt, Brute, Boss, Dummy, Hopper, Tosser, Dasher, Captain, Swooper, MagnetImp, LockerTroll, HallMonitor,
        TaterTot, SpaghettiSlinger, BaronBrainfreeze, KingMegaMelt }

    /// <summary>A captain is the big one halfway through a level. A boss waits at the end of it, and gets angry when it is half beaten.</summary>
    public enum EnemyRank { Minion, Captain, Boss }

    /// <summary>Things that fly, roll or spread across the stage and hurt heroes. Saved by number, so add new ones at the end.</summary>
    public enum HazardKind { None, Chalk, PaperPlane, Marker, InkWave, FeltEraser, TennisBall, Apple, WhistleWave, DetentionSlip,
        Meatball, MegaMeatball, SizzleWave }

    /// <summary>How a hazard gets around: lobbed at a spot on the floor, straight along the path, or spreading as a ring.</summary>
    public enum HazardMotion { Lob, Straight, Ring }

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
        /// <summary>
        /// Enemies only. From here until its last hit is over, light hits hurt but no longer interrupt the move, so mashing
        /// is not a shield. Launchers, sweeps and finishers still knock it out of it. 0 means anything interrupts it.
        /// </summary>
        public float CommitFrom;
        /// <summary>Above 0 this move is a leap at the target: it takes off at Hits[0].From and hits until it lands.</summary>
        public float LeapY;
        /// <summary>Let go at Hits[0].From.</summary>
        public HazardKind Throws;
        /// <summary>Only what it throws can hurt. The hit itself is just for timing.</summary>
        public bool ThrowOnly;
        /// <summary>How many it lets go, and the ticks between them. Things that fly straight go out side by side instead, if ThrowGap is 0.</summary>
        public int ThrowCount = 1, ThrowGap;
        /// <summary>
        /// Above 0 it drags heroes towards itself between PullFrom and PullTo, from as far as PullRange away. Slower than running.
        /// Blocking holds on and dodging slips out, like in the wind.
        /// </summary>
        public float PullSpeed, PullFrom, PullTo, PullRange;
        public HitDef[] Hits;

        public bool Pulls(float moveTime) => PullSpeed > 0f && moveTime >= PullFrom && moveTime < PullTo;
    }

    [Serializable]
    public class EnemyDef
    {
        public EnemyKind Kind;
        /// <summary>Whose way of fighting it has. The food of the cafeteria gets around like the paper of the classroom.</summary>
        public EnemyKind Like => Kind == EnemyKind.TaterTot ? EnemyKind.Hopper : Kind == EnemyKind.SpaghettiSlinger ? EnemyKind.Tosser : Kind;
        public EnemyRank Rank;
        public float MaxHp = 40f, Speed = 2.5f;
        public Vec3 BodyHalf;
        /// <summary>For bosses. Takes damage but never flinches, is never launched, never freezes in hitstop and survives an Ultimate.</summary>
        public bool Armored;
        /// <summary>
        /// Shrugs hits off and swings straight through them, until it has worn itself out and stands there Tired. Then it
        /// can be stunned, launched and juggled like anyone else. So the answer is to block or dodge first and hit after.
        /// </summary>
        public bool Stubborn;
        /// <summary>How long it stands there catching its breath after an attack. 0 carries straight on.</summary>
        public int TiredTicks;
        /// <summary>The same after charging into something solid.</summary>
        public int BonkTicks;
        public float AttackRange = 1.4f;
        public int CooldownMin = 50, CooldownMax = 110;
        /// <summary>Above 0 it flies this high above whatever is below it. It only comes down to attack, or when it is hit.</summary>
        public float Hover;
        public MoveDef[] Moves;
        /// <summary>For captains and bosses: the moves it goes through over and over, so its rhythm can be learned, and the same once it is angry.</summary>
        public MoveId[] Rhythm = new MoveId[0], AngryRhythm = new MoveId[0];

        public MoveDef Move(MoveId id)
        {
            foreach (var m in Moves) if (m.Id == id) return m;
            return null;
        }
    }

    [Serializable]
    public class HazardDef
    {
        public HazardKind Kind;
        public HazardMotion Motion;
        /// <summary>Half its size. For chalk, how far the splash reaches where it lands. For ink, X is half the width of the ring and Y its height.</summary>
        public Vec3 Half;
        public float Speed;
        /// <summary>How long it lasts at most. For chalk, exactly how long it is in the air.</summary>
        public int Life;
        /// <summary>Height above the floor it travels at.</summary>
        public float Height;
        /// <summary>A hero's attack knocks it out of the air.</summary>
        public bool CanBeBatted;
        public HitDef Hit;
        /// <summary>With any damage in here it is not knocked out of the air but flies back, and this is what it does to the enemy it hits.</summary>
        public HitDef Back = new HitDef();
        /// <summary>How long it leaves a captain or a boss dizzy when it comes back. 0 only hurts.</summary>
        public int BackStun;
        public bool FliesBack => CanBeBatted && Back != null && Back.Damage > 0f;
    }

    [Serializable]
    public class SpawnGroup
    {
        public EnemyKind Kind;
        public int BaseCount;
        /// <summary>Drops in from above at a chosen spot instead of walking on from the side. X counts from the middle of the arena.</summary>
        public bool Drop;
        public float X, Z;
    }

    [Serializable]
    public class WaveDef
    {
        public SpawnGroup[] Groups;
        /// <summary>Extra enemies that keep coming back while anyone from Groups is alive. They give up when Groups is beaten.</summary>
        public SpawnGroup[] Helpers = new SpawnGroup[0];
        public int HelpersEvery = 900;
    }

    /// <summary>A hazard that belongs to the place instead of an enemy, such as a marker rolling by. Always comes from the right.</summary>
    [Serializable] public class HazardCue { public HazardKind Kind; public int Wave, Delay, Every, Times; public float Z; }

    [Serializable]
    public class ArenaDef
    {
        public string Name = "";
        public float LockX;
        /// <summary>Added to AttackersAtOnce, so later fights can press harder than the first.</summary>
        public int ExtraAttackers;
        public WaveDef[] Waves;
        public HazardCue[] Cues = new HazardCue[0];
    }

    // ---- The shape of the stage. The floor is one height everywhere, so there is always something to land on. ----

    /// <summary>
    /// The floor is a line through these points, from left to right. Two points at the same X make a step. ZMin is the
    /// front edge of the belt and ZMax the back, so the path can get wider and narrower.
    /// </summary>
    [Serializable]
    public class GroundPoint
    {
        public float X, Y, ZMin, ZMax;
        /// <summary>What the stretch from here to the next point is made of. Only for looks.</summary>
        public GroundKind Kind;
        public GroundPoint() { }
        public GroundPoint(GroundKind kind, float x, float y, float zMin, float zMax) { Kind = kind; X = x; Y = y; ZMin = zMin; ZMax = zMax; }
    }

    /// <summary>Saved by number, so add new ones at the end.</summary>
    public enum GroundKind { Desk, Notebook, Textbook, Ruler, Rug, Backpack, Sill, Easel, ArtTable, BookStair, Sketchbook, ChalkTray, Yardstick, CubbyBench, Crate, Locker, Binder, Linoleum, BenchStep, TrophyBench,
        LunchBench, CheckeredTray, CafeteriaTable, MilkCrate, SteelCounter, TrayChute, Conveyor, TrayStair, MeatCounter }

    [Serializable] public class ZoneDef { public string Name; public float FromX; }

    /// <summary>What a block looks like. Saved by number, so add new ones at the end.</summary>
    public enum BlockKind { Eraser, Pencil, CrayonBox, Lunchbox, RulerRamp, ToyBlock, PlantPot, Paperclip, BookBridge, Palette, SketchbookTerrace, Dictionary,
        ChalkStick, ChalkBox, PinBox, ClipboardRamp, NotebookPile, FlashCards, PlannerRamp, LockerShelf, FountainBasin, PaperCup, MilkCarton, Yearbooks,
        JuiceBox, FoilSandwich, CrackerPack, NapkinRamp, TrayDeck, Ketchup, Mustard, SneezeGuard, PastelTrays, DishRack, SnackTray, CounterTrays }

    /// <summary>
    /// Something solid standing on the floor: heroes walk around it, jump over it or stand on it. Low ones are simply
    /// stepped onto. Its top may slope from Top0 at X0 to Top1 at X1, which makes a ramp.
    /// </summary>
    [Serializable]
    public class BlockDef
    {
        public BlockKind Kind;
        public float X0, X1, Z0, Z1;
        /// <summary>Height of the top in the world, not above the floor.</summary>
        public float Top0, Top1;
        /// <summary>Above 0 it breaks after this many hits.</summary>
        public int Hits;
        /// <summary>A heart is hidden inside.</summary>
        public bool Heart;
        /// <summary>The boss runs into these, and when it gets angry a heart drops on top of one.</summary>
        public bool IsBossStack => Kind == BlockKind.Dictionary || Kind == BlockKind.Yearbooks || Kind == BlockKind.CounterTrays;
    }

    /// <summary>Glue slows walking down, Paint, Water and Milk are slippery. None of them hurts. Saved by number.</summary>
    public enum SurfaceKind { Glue, Paint, Water, Milk }
    [Serializable] public class SurfaceDef { public SurfaceKind Kind; public float X, Z, HalfX, HalfZ; }

    /// <summary>What a pad looks like. Saved by number.</summary>
    public enum PadKind { Eraser, RedJello, LimeJello }
    /// <summary>A springy eraser or a cube of jello that throws heroes into the air. Late ones only pop up once the boss gets angry.</summary>
    [Serializable] public class PadDef { public PadKind Kind; public float X, Z, Half = 0.75f, Speed = 12.5f; public bool Late; }

    /// <summary>Saved by number. See FanDef.</summary>
    public enum FanKind { DeskFan, Magnet, Steam, Conveyor }

    /// <summary>
    /// Something that stands at X and Z, behind the path, and moves heroes and enemies alike in gusts, but only those in front
    /// of it: its wind is a beam that gets a little wider on the way and ends after Reach. It never hurts. A desk fan blows at an
    /// angle across the path. A magnet looks straight out of the wall, and pushes away or, with a Force below 0, pulls in.
    ///
    /// Two more lie in the path itself. A steam vent puffs in the same rhythm: it lifts heroes who jump into it, and nudges
    /// whoever walks over it aside. Mouth is how wide it is. A conveyor belt begins at X, is as long as Reach and never rests:
    /// it carries everybody who stands on it to the left.
    /// </summary>
    [Serializable]
    public class FanDef
    {
        /// <summary>How far every desk fan is turned to the left from facing the player, in degrees. Its photograph is taken like this, see loose() in level.py.</summary>
        public const float Turn = 52f;
        /// <summary>Whoever jumps higher than this is above the wind.</summary>
        public const float Tall = 2.6f;
        /// <summary>How high above the floor steam still lifts.</summary>
        public const float SteamTall = 4f;

        public FanKind Kind;
        public float X, Z, Reach = 9f;
        /// <summary>Half the width of the wind at the fan and at the far end.</summary>
        public float Mouth = 0.9f, Spread = 1.5f;
        /// <summary>Times Tuning.FanPush. Below 0 it pulls.</summary>
        public float Force = 1f;
        /// <summary>How many ticks later than the others its gusts come, so that two of them can take turns.</summary>
        public int Late;

        /// <summary>Which way it looks.</summary>
        public float WayX => Kind == FanKind.Magnet ? 0f : -(float)Math.Sin(Turn * Math.PI / 180.0);
        public float WayZ => Kind == FanKind.Magnet ? -1f : -(float)Math.Cos(Turn * Math.PI / 180.0);

        public float HalfWidthAt(float along) => Mouth + (Spread - Mouth) * along / Reach;

        /// <summary>It lies in the path instead of standing behind it.</summary>
        public bool Underfoot => Kind == FanKind.Steam || Kind == FanKind.Conveyor;

        public bool Blows(float x, float z)
        {
            if (Kind == FanKind.Conveyor) return x >= X && x <= X + Reach;
            if (Kind == FanKind.Steam) return (x - X) * (x - X) + (z - Z) * (z - Z) <= Mouth * Mouth;
            float wayX = WayX, wayZ = WayZ, dx = x - X, dz = z - Z, along = dx * wayX + dz * wayZ;
            return along >= 0f && along <= Reach && Math.Abs(dx * wayZ - dz * wayX) <= HalfWidthAt(along);
        }
    }

    [Serializable]
    public class StageDef
    {
        /// <summary>Empty means a flat floor as deep as Tuning.Depth, like in the training room.</summary>
        public GroundPoint[] Ground = new GroundPoint[0];
        public ZoneDef[] Zones = new ZoneDef[0];
        public BlockDef[] Blocks = new BlockDef[0];
        public SurfaceDef[] Surfaces = new SurfaceDef[0];
        public PadDef[] Pads = new PadDef[0];
        public FanDef[] Fans = new FanDef[0];
    }

    /// <summary>One whole level: the place, and the fights in it from left to right. The last one is against the boss.</summary>
    [Serializable]
    public class LevelDef
    {
        public string Name = "";
        /// <summary>The place, in a word, and what has to be done there. Both are written on the map.</summary>
        public string Place = "", Goal = "";
        /// <summary>Where it is on the map, counted from the middle of the sheet to the right and up. The sheet is 1920 wide.</summary>
        public float MapX, MapY;
        /// <summary>What the scores say once the boss is beaten and the treasure is back.</summary>
        public string Won = "";
        /// <summary>The heroes dance when it is won.</summary>
        public bool Dance;
        public StageDef Stage = new StageDef();
        public ArenaDef[] Arenas = new ArenaDef[0];
    }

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

        /// <summary>Longest pause between two hits of one streak.</summary>
        public int StreakTicks = 120;
        public int JuggleCap = 12, JuggleCapPerExtraPlayer = 2;
        public float JuggleGravityPerHit = 0.08f, JuggleLaunchDecay = 0.92f, JugglePop = 5f, AirHitFloat = 2.5f;

        public float AssistRangeX = 2.5f, AssistRangeZ = 1.5f, AssistSlideZ = 0.8f;

        /// <summary>Scales all meter earned. At 0.2 a solo player gets about four Ultimates in a run.</summary>
        public float MeterGain = 0.2f;
        public float MeterMax = 100f, UltimateBossDamage = 120f;
        public int UltimateTicks = 70, UltimateFireTick = 40, UltimateAfterInvuln = 30;

        public int DownedTicks = 600, ReviveTicks = 120, OutTicks = 480;
        public float ReviveRadius = 1.5f, ReviveHp = 0.5f;
        public int DropInInvuln = 120, AwayLeaveTicks = 3600, LeaveGraceTicks = 600, IdleResetTicks = 3600;
        public int ContinueLockTicks = 60, ResultsLockTicks = 180, VictoryTicks = 75;
        /// <summary>After everyone is ready, before A starts the run. Keeps a double tap from skipping the friends who still want to join.</summary>
        public int SelectLockTicks = 30;
        /// <summary>How long the map ignores buttons, so that nobody picks a level with a press that was meant for the scores. Longer when a new place is being coloured in.</summary>
        public int MapLockTicks = 40, MapOpenTicks = 190;
        /// <summary>From picking a level until it begins. B calls it off.</summary>
        public int MapGoTicks = 90;
        /// <summary>How long nobody can move or pick after a move, so that two children who pull in different directions take turns, and after a pick was called off.</summary>
        public int MapRestTicks = 14, MapCallOffTicks = 30;
        public int StartHoldLeaveTicks = 120, StartTapTicks = 30;
        /// <summary>How long the opening scene is, and how long a button has to be held to skip it.</summary>
        public int IntroTicks = 3127, IntroSkipTicks = 90;

        public float PickupHeal = 35f, PickupRadius = 0.9f;

        /// <summary>Total enemy strength for 1, 2, 3 and 4 players. Keep it below the player count.</summary>
        public float[] WaveMultiplier = { 1f, 1.45f, 1.9f, 2.35f };
        /// <summary>How much of the multiplier becomes extra bodies. HP takes exactly the rest.</summary>
        public float CountShare = 0.65f;
        public int[] AttackersAtOnce = { 1, 2, 2, 3 };
        public int AliveCapBase = 4, AliveCapPerPlayer = 2;
        public int SpawnInterval = 30, WaveBreakTicks = 60, EnterTicks = 180;

        public float HalfWidth = 8f, Depth = 5.5f, CameraSpeed = 8f;
        /// <summary>How far left of the middle the last player may be before the camera waits for them.</summary>
        public float CameraRearReach = 3f;
        /// <summary>The camera stops waiting for a player who has not touched the controls for this long.</summary>
        public int CameraIdleTicks = 240;
        /// <summary>Space kept between a fighter's body and the screen edge, so the art is not cut off.</summary>
        public float EdgeMargin = 1.05f;
        /// <summary>The highest edge a fighter simply walks up or down. Anything more has to be jumped.</summary>
        public float StepHeight = 0.45f;
        /// <summary>A jump that only just misses a ledge still makes it.</summary>
        public float LedgeHelp = 0.3f;
        /// <summary>Floors closer in height than this count as one for hitting, so an eraser is never a safe place to stand.</summary>
        public float SameFloor = 0.6f;
        /// <summary>Share of walking speed left in glue.</summary>
        public float GlueSpeed = 0.55f;
        /// <summary>How quickly feet get a grip on wet paint, per tick. Lower is more slippery.</summary>
        public float PaintGrip = 0.06f;
        /// <summary>How fast the wind carries someone along. Slower than running, so walking against it still works.</summary>
        public float FanPush = 4f;
        /// <summary>A gust blows for the first half of this.</summary>
        public int FanCycle = 150;
        /// <summary>How fast a conveyor belt runs. Much slower than running, so that it is a moving walkway and not a wall.</summary>
        public float BeltSpeed = 1.6f;
        /// <summary>How hard steam lifts a hero in the air, beyond holding him up, and how fast he rises at most.</summary>
        public float SteamLift = 30f, SteamRise = 7f;
        /// <summary>How fast steam moves those who walk over it away from its middle.</summary>
        public float SteamPush = 2.2f;
        /// <summary>A meatball that is hit flies back this many times as fast as it came, and faster still along a conveyor belt.</summary>
        public float BackSpeed = 1.6f, BackOnBelt = 1.3f;
        /// <summary>What hitting one is worth for the blue bar, and how long both stand still at that moment.</summary>
        public float BackMeter = 6f;
        public int BackFreeze = 4;
        /// <summary>The boss gets angry at this share of its health.</summary>
        public float BossRageAt = 0.5f;
        public int BossRoarTicks = 70;
        /// <summary>Share of the damage a stubborn enemy takes while it shrugs hits off. Waiting for it to tire is worth it.</summary>
        public float StubbornDamage = 0.5f;

        public float MvpPerKo = 10f, MvpPerDamage = 0.1f, MvpPerRevive = 30f, MvpPerHeal = 0.5f;
    }

    [Serializable]
    public class GameContent
    {
        public Tuning Tuning = new Tuning();
        public MoveDef[] HeroMoves;
        public EnemyDef[] Enemies;
        public HazardDef[] Hazards = new HazardDef[0];
        /// <summary>Played one after the other.</summary>
        public LevelDef[] Levels = new LevelDef[0];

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

        public HazardDef Hazard(HazardKind kind)
        {
            foreach (var h in Hazards) if (h.Kind == kind) return h;
            throw new InvalidOperationException("Missing hazard " + kind);
        }

        /// <summary>Returns a readable problem, or null when the content is playable.</summary>
        public string Validate()
        {
            if (Tuning == null || HeroMoves == null || Enemies == null || Levels == null) return "GameConfig has empty sections.";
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
            foreach (var e in Enemies)
            {
                if (e.Moves == null) return e.Kind + " has no moves.";
                if (e.Rank != EnemyRank.Minion && (e.Rhythm == null || e.Rhythm.Length == 0)) return e.Kind + " has no rhythm.";
                if (e.Rhythm != null) foreach (var id in e.Rhythm) if (e.Move(id) == null) return e.Kind + " does not know " + id + ".";
                if (e.AngryRhythm != null) foreach (var id in e.AngryRhythm) if (e.Move(id) == null) return e.Kind + " does not know " + id + ".";
                foreach (var m in e.Moves)
                {
                    if (m.Hits == null || m.Hits.Length == 0 || m.Duration <= 0) return m.Id + " has no hits or no duration.";
                    if (m.Throws != HazardKind.None && !Has(m.Throws)) return "Hazard " + m.Throws + " is not defined.";
                    if (m.ThrowGap > 0 && m.Hits[0].From + (m.ThrowCount - 1) * m.ThrowGap > m.Duration) return m.Id + " is over before it lets go of everything.";
                }
            }
            if (Levels.Length == 0) return "There are no levels.";
            foreach (var l in Levels)
            {
                var problem = l == null ? "It is empty." : Check(l);
                if (problem != null) return Levels.Length == 1 ? problem : (l == null || l.Name == "" ? "Level " + (Array.IndexOf(Levels, l) + 1) : l.Name) + ": " + problem;
            }
            return null;
        }

        private string Check(LevelDef level)
        {
            if (level.Arenas == null || level.Arenas.Length == 0) return "The stage has no arenas.";
            var x = -1f;
            foreach (var a in level.Arenas)
            {
                if (a.LockX <= x) return "Arena LockX values must increase.";
                x = a.LockX;
                if (a.Waves == null || a.Waves.Length == 0) return "An arena has no waves.";
                foreach (var w in a.Waves)
                {
                    if (w.Groups == null || w.Groups.Length == 0) return "A wave has no spawn groups.";
                    var problem = Check(w.Groups) ?? (w.Helpers == null ? "A wave has no list of helpers." : Check(w.Helpers));
                    if (problem != null) return problem;
                    if (w.Helpers.Length > 0 && w.HelpersEvery < 1) return "A wave with helpers needs HelpersEvery.";
                }
                if (a.Cues == null) return "An arena has no list of cues.";
                foreach (var c in a.Cues)
                    if (!Has(c.Kind)) return "Hazard " + c.Kind + " is not defined.";
                    else if (c.Times > 1 && c.Every < 1) return "A cue that repeats needs Every.";
            }
            return level.Stage == null ? null : CheckStage(level.Stage, x);
        }

        private bool Has(HazardKind kind)
        {
            if (Hazards != null) foreach (var h in Hazards) if (h.Kind == kind) return h.Hit != null && h.Life > 0;
            return false;
        }

        private string Check(SpawnGroup[] groups)
        {
            foreach (var g in groups)
            {
                if (g.BaseCount < 1) return "A spawn group is empty.";
                var known = false;
                foreach (var e in Enemies) known |= e.Kind == g.Kind;
                if (!known) return "Enemy " + g.Kind + " is not defined.";
            }
            return null;
        }

        /// <summary>Makes sure nobody can get stuck: the floor has no gaps, and every step can be made with a single jump.</summary>
        private string CheckStage(StageDef stage, float lastLock)
        {
            if (stage.Ground == null || stage.Zones == null || stage.Blocks == null || stage.Surfaces == null || stage.Pads == null || stage.Fans == null) return "The stage has empty sections.";
            var g = stage.Ground;
            if (g.Length == 0) return stage.Blocks.Length + stage.Surfaces.Length + stage.Pads.Length + stage.Fans.Length == 0 ? null : "The stage has things on it but no Ground.";
            var jump = Tuning.JumpVelocity * Tuning.JumpVelocity / (2f * Tuning.Gravity) - 0.2f; // A little less than a perfect jump.
            for (var i = 0; i < g.Length; i++)
            {
                if (g[i].ZMax - g[i].ZMin < 2f) return "Ground point " + i + " leaves no room to walk.";
                if (i == 0) continue;
                float run = g[i].X - g[i - 1].X, rise = Math.Abs(g[i].Y - g[i - 1].Y);
                if (run < 0f) return "Ground points must go from left to right.";
                if (run == 0f && g[i].Y - g[i - 1].Y > jump) return "The step at X " + g[i].X + " is too high to jump.";
                if (run > 0f && rise / run > 0.6f) return "The slope before X " + g[i].X + " is too steep to walk.";
                if (run == 0f && (g[i].ZMin != g[i - 1].ZMin || g[i].ZMax != g[i - 1].ZMax)) return "The belt changes width suddenly at X " + g[i].X + ".";
            }
            if (g[0].X > -Tuning.HalfWidth - 4f || g[g.Length - 1].X < lastLock + Tuning.HalfWidth + 4f) return "The Ground must reach past both ends of the stage.";
            var terrain = new Terrain(stage, Tuning.Depth);
            for (var i = 0; i < stage.Blocks.Length; i++)
            {
                var b = stage.Blocks[i];
                if (b.X1 <= b.X0 || b.Z1 <= b.Z0) return "Block " + i + " (" + b.Kind + ") has no size.";
                if (Math.Min(b.Top0 - terrain.Base(b.X0), b.Top1 - terrain.Base(b.X1)) > jump) return "Block " + i + " (" + b.Kind + ") is too high to jump onto.";
                if (Math.Max(b.Top0 - terrain.Base(b.X0), b.Top1 - terrain.Base(b.X1)) <= 0f) return "Block " + i + " (" + b.Kind + ") is under the floor.";
            }
            foreach (var s in stage.Surfaces) if (s.HalfX <= 0f || s.HalfZ <= 0f) return "A " + s.Kind + " has no size.";
            foreach (var f in stage.Fans)
            {
                if (f.Reach <= 0f || f.Mouth <= 0f || f.Spread <= 0f || f.Force == 0f) return "The fan at X " + f.X + " has no wind.";
                if (!f.Underfoot && f.Z <= terrain.ZMax(f.X)) return "The fan at X " + f.X + " stands in the way. It belongs behind the path.";
                if (f.Kind == FanKind.Steam && (f.Z < terrain.ZMin(f.X) || f.Z > terrain.ZMax(f.X))) return "The steam at X " + f.X + " is not on the path.";
            }
            return null;
        }
    }
}
