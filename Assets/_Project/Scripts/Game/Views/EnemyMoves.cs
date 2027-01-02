using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// One moment of an enemy. Everything at zero is the normal standing pose, and every angle is in degrees whichever way
    /// its drawing faces: positive leans forward, and lifts an arm up and back.
    /// </summary>
    public struct EnemyPose
    {
        /// <summary>The body below is posed here. Otherwise it stands, walks and tumbles like everyone else.</summary>
        public bool Body;
        public float Tilt, Push, Hop, Wide, Tall;  // Wide and Tall are added to a scale of 1.
        public float Step, Trail;                  // The leading foot reaches forward and the other one back. Trail lets both hang back.
        public float Wing;                         // Both wings at once. Positive lifts them.
        public float Ear, Hat, HatUp, Board, Hand; // Ears fold outwards, hats tip and jump, the board tips by itself.
        public float Arm, Raise, Reach;            // The arm that throws or strikes. Raise moves its shoulder up, in pixels.
        public float Brow;                         // Moves the eyebrows up, in pixels.
        public float Wrist, Round;                 // Turns what it holds. Round 0-1 carries it past the front of the body to the other side.
        public bool Loose;                         // Off its feet, so what it rides on tumbles along instead of staying level.
        public bool Empty;                         // It has let go of what it threw.
        public float Roll;                         // Above 0 it turns head over heels, this many degrees so far. Takes the place of the tilt.

        /// <summary>Eases the loose parts, so a cancelled move never snaps. The body has its own easing.</summary>
        public static EnemyPose Ease(in EnemyPose a, EnemyPose b, float t)
        {
            b.Step = Mathf.Lerp(a.Step, b.Step, t); b.Ear = Mathf.Lerp(a.Ear, b.Ear, t); b.Hat = Mathf.Lerp(a.Hat, b.Hat, t); b.HatUp = Mathf.Lerp(a.HatUp, b.HatUp, t);
            b.Board = Mathf.Lerp(a.Board, b.Board, t); b.Hand = Mathf.Lerp(a.Hand, b.Hand, t); b.Arm = Mathf.Lerp(a.Arm, b.Arm, t); b.Raise = Mathf.Lerp(a.Raise, b.Raise, t);
            b.Trail = Mathf.Lerp(a.Trail, b.Trail, t); b.Wing = Mathf.Lerp(a.Wing, b.Wing, t);
            b.Brow = Mathf.Lerp(a.Brow, b.Brow, t);
            b.Reach = Mathf.Lerp(a.Reach, b.Reach, t); b.Wrist = Mathf.Lerp(a.Wrist, b.Wrist, t); b.Round = Mathf.Lerp(a.Round, b.Round, t);
            return b;
        }
    }

    /// <summary>
    /// How enemies act out what they do. Every warning is a big, slow pull-back, and every strike arrives on the tick its hit
    /// comes out. Pure looks: timing and reach come from the rules, so changing a pose here never changes how a move plays.
    /// </summary>
    public static class EnemyMoves
    {
        /// <summary>The body eases into each pose, which costs about this many ticks.</summary>
        private const float Lead = 1.5f;

        /// <summary>Clock is the view's own time, walk its place in the walk cycle, and roar how long a roar lasts in ticks.</summary>
        public static EnemyPose At(Fighter f, float clock, float walk, bool moving, float roar)
        {
            var p = new EnemyPose();
            Idle(ref p, clock, walk, moving);
            switch (f.State)
            {
                case FighterState.Attack when f.Move != null: Attack(f, clock, ref p); break;
                case FighterState.Tired: Rest(f, clock, ref p); break;
                case FighterState.Roar: Roar(f.StateTicks + Lead, roar, clock, ref p); break;
                case FighterState.Free when f.Flying: Flutter(f, clock, ref p); break;
                case FighterState.Free when f.Dropping && f.Airborne: Fall(clock, ref p); break;
                case FighterState.Free when f.Def != null && f.Def.Like == EnemyKind.Hopper: LittleHop(f, clock, ref p); break;
                case FighterState.Hitstun: case FighterState.Launched: case FighterState.Dead:
                    p.Ear = 30f; p.Hat = -14f; p.HatUp = 22f; p.Arm = 26f + Mathf.Sin(clock * 32f) * 16f; p.Raise = 130f; p.Hand = 40f + Mathf.Sin(clock * 29f) * 16f; p.Wrist = 20f; p.Loose = true;
                    p.Wing = 20f + Mathf.Sin(clock * 37f) * 34f; break;
                case FighterState.Knockdown: p.Wing = -24f; p.Ear = 24f; p.Hat = 8f; p.Arm = p.Hand = 24f; p.Loose = true; break;
            }
            Suit(f, ref p);
            return p;
        }

        /// <summary>The poses are made for the captain and his ruler. Others stand and hold their things a little differently.</summary>
        private static void Suit(Fighter f, ref EnemyPose p)
        {
            if (f.Def == null) return;
            switch (f.Def.Kind)
            {
                case EnemyKind.LockerTroll: case EnemyKind.BaronBrainfreeze: // Their arms are bent upwards and what they hold leans back, where his arm is level and the ruler leans forward.
                    var far = f.State == FighterState.Tired ? 1f : f.State != FighterState.Attack || f.Move == null ? 0f
                        : Ramp(f.MoveTime, 0f, f.Move.Hits[0].From * 0.5f) * (1f - Ramp(f.MoveTime, f.Move.Hits[0].To + 2f, f.Move.Duration));
                    var baron = f.Def.Kind == EnemyKind.BaronBrainfreeze;
                    p.Arm -= (baron ? 35f : 29f) * far; p.Wrist -= (baron ? 38f : 31f) * far;
                    break;
                case EnemyKind.KingMegaMelt: // Short arms that hang at his sides. Raised all the way they would leave his shoulders.
                    p.Raise *= 0.25f;
                    if (f.State == FighterState.Tired) { p.Arm = -8f; p.Hand = -8f; }
                    // His olive hops whenever he lands on his belly.
                    else if (f.State == FighterState.Attack && f.Move != null && (f.Move.Id == MoveId.BossSlam || f.Move.Id == MoveId.BossInkSlam)) p.HatUp = 44f * Arc(f.MoveTime, f.Move.Hits[0].From, f.Move.Hits[0].From + 14f);
                    break;
                case EnemyKind.HallMonitor:
                    p.Raise *= 0.2f; // His arms are in front of him, so a shoulder that slides would show.
                    if (f.State == FighterState.Tired) { p.Arm = -112f; p.Wrist = -12f; } // Too tired to hold the clipboard up.
                    break;
            }
        }

        private static void Idle(ref EnemyPose p, float clock, float walk, bool moving)
        {
            var s = moving ? Mathf.Sin(walk * Mathf.PI * 2f) : Mathf.Sin(clock * 2.4f);
            p.Arm = s * (moving ? 9f : 4f); p.Hand = -s * (moving ? 14f : 6f); p.Wrist = s * (moving ? 7f : 3f);
            p.Hat = moving ? Mathf.Sin(walk * Mathf.PI * 4f - 0.8f) * 5f : Mathf.Sin(clock * 2.4f - 0.8f) * 2f;
            p.HatUp = moving ? Mathf.Max(0f, Mathf.Sin(walk * Mathf.PI * 4f - 1.2f)) * 5f : 0f;
            p.Ear = moving ? Mathf.Abs(s) * 6f : Mathf.Max(0f, Mathf.Sin(clock * 1.7f) - 0.9f) * 90f; // Twitches now and then.
        }

        private static float Ramp(float v, float from, float to) => Mathf.SmoothStep(0f, 1f, (v - from) / Mathf.Max(0.01f, to - from));

        /// <summary>One jump from start to end, 0-1-0.</summary>
        private static float Arc(float v, float from, float to) => Mathf.Sin(Mathf.Clamp01((v - from) / (to - from)) * Mathf.PI);

        private static void Attack(Fighter f, float clock, ref EnemyPose p)
        {
            var m = f.MoveTime + Lead; var hits = f.Move.Hits;
            float from = hits[0].From, to = hits[hits.Length - 1].To, end = f.Move.Duration;
            float wind = 0f, hit = 0f, back = 0f;
            void When(float ready, float swing, float strike, float rest) { wind = Ramp(m, 0f, ready); hit = Ramp(m, swing, strike); back = Ramp(m, rest, end); }
            float Go(float pull, float strike) => Mathf.Lerp(Mathf.Lerp(pull * wind, strike, hit), 0f, back);
            float Tremble(float rate) => Mathf.Sin(clock * rate) * wind * (1f - hit);
            p.Body = true;

            switch (f.Move.Id)
            {
                case MoveId.GruntSwing: // Rears back, then butts with its whole body.
                    When(from * 0.6f, from - 4f, from + 1f, to + 3f);
                    p.Tilt = Go(-18f, 20f); p.Push = Go(-0.3f, 0.7f) + Tremble(58f) * 0.015f; p.Hop = 0.2f * Arc(m, from - 7f, from + 4f);
                    p.Tall = Go(-0.12f, -0.03f); p.Wide = Go(0.1f, 0.1f); p.Step = Go(18f, 30f);
                    return;

                case MoveId.BruteSmash:
                    Slam(m, from, to, end, 0f, 1.2f, 0.6f, clock, ref p);
                    return;

                case MoveId.BossSlam:
                    Slam(m, from, to, end, 1f, 1.6f, 1.05f, clock, ref p);
                    return;

                case MoveId.BossInkSlam: // The same slam, but it swells up first and jumps far higher.
                    Slam(m, from, to, end, 1f, 2.5f, 1.05f, clock, ref p);
                    var full = Ramp(m, 0f, from * 0.5f) * (1f - Ramp(m, to, end));
                    p.Tall += 0.16f * full; p.Wide += 0.2f * full;
                    return;

                case MoveId.BossCharge: // Scrapes the floor like a bull, then gallops.
                    When(from * 0.5f, from - 2f, from + 5f, to);
                    p.Tilt = Go(-14f, 21f); p.Push = Go(-0.35f, 0.1f) + Tremble(55f) * 0.04f;
                    p.Hop = Mathf.Abs(Mathf.Sin(clock * 24f)) * 0.16f * hit * (1f - back);
                    p.Tall = Go(-0.1f, -0.06f); p.Wide = Go(0.07f, 0.06f); p.Ear = Go(24f, 38f);
                    p.Step = Mathf.Lerp(Tremble(18f) * 18f, Mathf.Sin(clock * 30f) * 38f, hit) * (1f - back);
                    p.Arm = Go(26f, -34f) + Tremble(50f) * 3f; p.Wrist = Go(10f, 22f); p.Hand = Go(44f, 20f) + Mathf.Sin(clock * 30f) * 24f * hit * (1f - back);
                    return;

                case MoveId.HopperLeap: HopperLeap(f, m, from, to, end, clock, ref p); return;

                case MoveId.TosserThrow: case MoveId.SlingerFling: // The hand is over its hat on the tick the chalk leaves it, then whips down.
                    When(from * 0.55f, from - 2.5f, from + 6f, to + 9f);
                    p.Arm = Go(46f, -62f) + Tremble(46f) * 3f; p.Raise = Go(175f, 60f); p.Reach = Go(0.05f, 0.12f);
                    p.Tilt = Go(-14f, 17f); p.Push = Go(-0.2f, 0.3f); p.Tall = Go(0.06f, -0.09f); p.Wide = Go(-0.03f, 0.07f);
                    p.Step = Go(20f, 22f); p.Hat = Go(-9f, 15f); p.HatUp = 16f * Arc(m, from, from + 14f);
                    p.Empty = f.MoveTime >= from && m < Mathf.Lerp(to, end, 0.7f);
                    return;

                case MoveId.DasherDash: // Revs on the spot with rattling wheels, then streaks off low.
                    When(from * 0.5f, from - 2f, from + 4f, f.Move.LungeTo - 2f);
                    p.Tilt = Go(-18f, 25f); p.Push = Go(-0.28f, 0.1f) + Tremble(72f) * 0.045f; p.Hop = Mathf.Abs(Tremble(47f)) * 0.05f;
                    p.Tall = Go(-0.05f, -0.16f); p.Wide = Go(0.03f, 0.17f); p.Board = Go(-7f, -2f) + Tremble(80f) * 3.5f;
                    return;

                case MoveId.CaptainSlam:
                    When(from * 0.45f, from - 5f, from, to + 3f);
                    p.Arm = Go(66f, -28f) + Tremble(44f) * 2f; p.Wrist = Go(48f, -86f); p.Raise = Go(150f, -10f); p.Reach = Go(0.12f, 0.3f);
                    p.Tilt = Go(-13f, 15f); p.Push = Go(-0.2f, 0.45f); p.Hop = 0.5f * Arc(m, from - 11f, from);
                    p.Tall = Go(0.08f, -0.22f); p.Wide = Go(-0.04f, 0.18f); p.Step = Go(14f, 26f);
                    p.Hand = Go(40f, -30f); p.Hat = Go(-7f, 6f); p.HatUp = 46f * Arc(m, from, from + 13f);
                    return;

                case MoveId.CaptainSweep: // Held flat, all the way round to its other side, then across the whole front.
                    wind = Ramp(m, 0f, from * 0.55f); hit = Mathf.Clamp01((m - (from - 3f)) / (to - from + 2f)); back = Ramp(m, to + 2f, end);
                    p.Round = Go(0.92f, 0f); p.Wrist = Go(-66f, -74f); p.Arm = Go(-6f, -4f); p.Raise = Go(-20f, 0f); p.Reach = Go(0.8f, 0.32f);
                    p.Tilt = Go(-11f, 12f) + Tremble(44f); p.Push = Go(-0.22f, 0.4f); p.Tall = Go(-0.08f, -0.1f); p.Wide = Go(0.04f, 0.1f);
                    p.Step = Go(20f, 24f); p.Hand = Go(30f, 36f); p.Hat = Go(-8f, 12f);
                    p.Raise -= 65f * Mathf.Sin(p.Round * Mathf.PI); // Below the eyes on its way past the face.
                    return;

                case MoveId.SwooperSwoop: Swoop(m, from, to, end, clock, ref p); return;
                case MoveId.ImpTug: Tug(f.Move, m, from, to, end, clock, ref p); return;

                case MoveId.WhistleSlam: // Up on its toes with the clipboard high, then down on the floor with all it has.
                    Slam(m, from, to, end, 1f, 1.9f, 1.05f, clock, ref p);
                    When(from * 0.55f, from - 4f, from + 1f, to + 3f);
                    p.Arm = Go(52f, -104f) + Tremble(44f) * 2f; p.Wrist = Go(26f, 20f); p.Reach = Go(0.1f, 0.15f); p.Hand = Go(96f, 30f) + Tremble(40f) * 4f;
                    return;

                case MoveId.WhistleBlast: Blast(f.Move, m, from, end, clock, ref p); return;

                case MoveId.MeatballToss: Juggle(f.Move, m, from, end, clock, ref p); return;

                case MoveId.MegaToss: // Heaves it up from the floor with his whole body, holds it over his head and throws himself after it.
                    When(from * 0.7f, from - 4f, from + 2f, to + 14f);
                    var lift = Ramp(m, from * 0.15f, from * 0.6f) * (1f - hit); var sag = Ramp(m, 0f, from * 0.2f) * (1f - lift) * (1f - hit);
                    p.Tilt = Go(-20f, 26f) + 8f * sag; p.Push = Go(-0.35f, 0.6f) + Tremble(48f) * 0.03f; p.Hop = 0.55f * Arc(m, from - 9f, from + 4f);
                    p.Tall = 0.14f * lift - 0.2f * sag - 0.18f * hit * (1f - back); p.Wide = -0.06f * lift + 0.16f * sag + 0.16f * hit * (1f - back);
                    p.Arm = Go(92f, 34f) + Tremble(44f) * 3f; p.Raise = Go(330f, 200f); p.Reach = Go(0.3f, 0.2f); p.Hand = Go(104f, 40f) + Tremble(41f) * 3f; p.Step = Go(20f, 32f); p.Hat = Go(-8f, 16f); p.HatUp = 30f * Arc(m, from, from + 14f);
                    return;

                case MoveId.SlipToss: // Winds the clipboard up behind its head and flicks the slips off it.
                    When(from * 0.6f, from - 4f, from + 3f, to + 8f);
                    p.Arm = Go(58f, -52f) + Tremble(46f) * 3f; p.Wrist = Go(38f, -34f); p.Reach = Go(0f, 0.28f); p.Hand = Go(34f, 58f);
                    p.Tilt = Go(-15f, 17f); p.Push = Go(-0.28f, 0.42f); p.Hop = 0.16f * Arc(m, from - 7f, from + 2f);
                    p.Tall = Go(0.05f, -0.08f); p.Wide = Go(-0.02f, 0.08f); p.Step = Go(18f, 28f);
                    return;
            }
            // Anything new gets a plain lean until it has its own pose here.
            When(from * 0.6f, from - 4f, from, to);
            p.Tilt = Go(-9f, 14f); p.Push = Go(-0.12f, 0.35f); p.Tall = Go(-0.1f, -0.05f); p.Wide = Go(0.06f, 0.12f);
        }

        /// <summary>Crouch, leap at the end of the warning, then land flat on the marked floor. Rear 1 stands up tall first.</summary>
        private static void Slam(float m, float from, float to, float end, float rear, float high, float far, float clock, ref EnemyPose p)
        {
            var up = from * 0.62f;
            if (m < up)
            {
                var down = Ramp(m, 0f, from * 0.28f); var tall = rear * Ramp(m, from * 0.3f, from * 0.5f);
                p.Tall = Mathf.Lerp(-0.24f * down, 0.17f, tall); p.Wide = Mathf.Lerp(0.2f * down, -0.05f, tall);
                p.Tilt = Mathf.Lerp(-4f * down, -17f, tall); p.Push = -0.12f * down + Mathf.Sin(clock * 58f) * 0.03f * down;
                p.Ear = 14f * down + 24f * tall; p.Step = 12f * down;
            }
            else if (m < from)
            {
                var a = (m - up) / (from - up);
                p.Hop = Mathf.Sin(Mathf.Pow(a, 0.85f) * Mathf.PI) * high; p.Push = far * a; p.Tilt = Mathf.Lerp(-14f, 12f, a);
                p.Tall = 0.12f; p.Wide = -0.08f; p.Step = 26f; p.Ear = 34f;
            }
            else
            {
                // One bounce of the belly on the way back up.
                var s = 1f - Ramp(m, to, end); var bounce = Mathf.Cos(Mathf.Clamp01((m - from) / (end - from)) * 9f) * 0.25f + 0.75f;
                p.Tall = -(0.32f + 0.08f * rear) * s * bounce; p.Wide = (0.27f + 0.07f * rear) * s * bounce;
                p.Push = far * s; p.Step = 34f * s; p.Ear = 30f * s;
            }
        }

        private static void HopperLeap(Fighter f, float m, float from, float to, float end, float clock, ref EnemyPose p)
        {
            if (f.MoveTime < from)
            {
                float down = Ramp(m, 0f, from * 0.7f), spring = Ramp(m, from - 2.5f, from);
                p.Tall = Mathf.Lerp(-0.46f * down, 0.26f, spring); p.Wide = Mathf.Lerp(0.36f * down, -0.18f, spring);
                p.Push = Mathf.Sin(clock * 62f) * 0.03f * down; p.Tilt = 6f * down; p.Step = 24f * down;
            }
            else if (f.MoveTime < to)
            {
                Fly(f.Vel.Y / 9.5f, 1f, ref p);
                // A tater tot goes over once, and is upright again when it comes down.
                if (f.Def.Kind == EnemyKind.TaterTot) { p.Roll = Mathf.Max(0.01f, 360f * Ramp(1f - f.Vel.Y / f.Move.LeapY, 0.1f, 1.9f)); p.Arm = p.Hand = 70f; }
            }
            else
            {
                // Splats, stays flat for a moment, then wobbles back into shape like jelly.
                var t = Mathf.Max(0f, (m - to) / Mathf.Max(1f, end - to) - 0.2f); var wobble = Mathf.Exp(-4f * t) * Mathf.Cos(t * 10f);
                p.Tall = -0.54f * wobble; p.Wide = 0.46f * wobble; p.Step = 36f * Mathf.Exp(-4f * t);
            }
        }

        /// <summary>Flaps, bobs up and down between the beats and leans into wherever it is going, with its feet hanging behind.</summary>
        private static void Flutter(Fighter f, float clock, ref EnemyPose p)
        {
            p.Body = true;
            var beat = clock * 13f; var ahead = Mathf.Clamp(f.Vel.X * f.Facing / 3.6f, -1f, 1f); var climb = Mathf.Clamp(f.Vel.Y / 4f, -1f, 1f);
            p.Wing = 4f + Mathf.Sin(beat) * (30f + 8f * Mathf.Max(0f, climb));
            p.Hop = Mathf.Cos(beat) * 0.045f + Mathf.Sin(clock * 2.3f) * 0.07f; // Each beat of the wings lifts it a little.
            p.Tall = Mathf.Cos(beat) * 0.022f; p.Wide = -p.Tall;
            p.Tilt = ahead * 15f - climb * 6f + Mathf.Sin(clock * 1.7f) * 3f;
            p.Trail = ahead * 26f + Mathf.Sin(clock * 2.3f - 1.1f) * 9f; p.Step = Mathf.Sin(clock * 3.1f) * 7f;
        }

        /// <summary>Rears up with its wings high, drops with them swept back, then spreads them and sails up again.</summary>
        private static void Swoop(float m, float from, float to, float end, float clock, ref EnemyPose p)
        {
            if (m < from)
            {
                float up = Ramp(m, 0f, from * 0.55f), tip = Ramp(m, from - 6f, from);
                p.Tilt = Mathf.Lerp(-32f * up, 24f, tip); p.Push = Mathf.Lerp(-0.3f * up, 0f, tip) + Mathf.Sin(clock * 52f) * 0.02f * up;
                p.Wing = Mathf.Lerp(Mathf.Lerp(Mathf.Sin(clock * 13f) * 30f, 50f, up) + Mathf.Sin(clock * 40f) * 4f * up, 62f, tip);
                p.Tall = 0.07f * up; p.Wide = -0.04f * up; p.Trail = Mathf.Lerp(-26f * up, 30f, tip); p.Step = 10f * up;
                return;
            }
            float down = (m - from) / (to - from), pull = Ramp(down, 0.38f, 0.72f), rest = Ramp(m, to - 2f, end);
            p.Tilt = Mathf.Lerp(Mathf.Lerp(36f, -25f, pull), 0f, rest); p.Push = Mathf.Lerp(0.12f, 0f, pull);
            p.Tall = Mathf.Lerp(-0.1f, 0.06f, pull) * (1f - rest); p.Wide = Mathf.Lerp(0.14f, 0f, pull);
            // Two hard beats carry it back up.
            var beats = Mathf.Sin((m - (from + (to - from) * 0.5f)) * 0.42f + 1.2f) * 40f;
            p.Wing = Mathf.Lerp(66f, Mathf.Lerp(beats, 4f + Mathf.Sin(clock * 13f) * 30f, rest), pull);
            p.Trail = Mathf.Lerp(Mathf.Lerp(54f, -30f, pull), 0f, rest); p.Step = 8f * (1f - pull);
        }

        /// <summary>
        /// Leans back on one leg until both poles point at the hero, and shakes while it drags. Then it lets itself fall forward
        /// and butts.
        /// </summary>
        private static void Tug(MoveDef move, float m, float from, float to, float end, float clock, ref EnemyPose p)
        {
            float aim = Ramp(m, 0f, move.PullFrom), butt = Ramp(m, move.PullTo, from + 1f), rest = Ramp(m, to + 2f, end);
            var pull = aim * (1f - butt); var heave = Mathf.Sin((m - move.PullFrom) * 0.38f);
            float Go(float a, float b) => Mathf.Lerp(Mathf.Lerp(a * aim, b, butt), 0f, rest);
            p.Tilt = Go(-50f - 4f * heave, 27f); p.Push = Go(-0.12f - 0.05f * heave, 0.72f) + Mathf.Sin(clock * 64f) * 0.035f * pull;
            p.Hop = 0.5f * Mathf.Abs(Mathf.Sin(p.Tilt * Mathf.Deg2Rad)) + 0.3f * Arc(m, move.PullTo - 1f, from + 1f); // Whichever pole is lower stays on the floor.
            p.Tall = Go(0.03f * heave, -0.08f); p.Wide = Go(-0.05f * heave, 0.12f);
            p.Step = Go(-3f - 5f * heave, 20f); // The poles squeeze together with every tug.
            p.Arm = Go(74f + 12f * heave, 34f) + Mathf.Sin(clock * 46f) * 5f * pull; p.Hand = Go(66f - 12f * heave, 62f) + Mathf.Sin(clock * 43f) * 5f * pull;
        }

        /// <summary>Before each blast it fills up like a balloon and leans back, then everything goes out at once.</summary>
        private static void Blast(MoveDef move, float m, float from, float end, float clock, ref EnemyPose p)
        {
            var last = from + (move.ThrowCount - 1) * move.ThrowGap; var full = 0f; var blow = 0f;
            for (var i = 0; i < move.ThrowCount; i++)
            {
                var due = from + i * move.ThrowGap; var start = i == 0 ? 4f : due - move.ThrowGap + 18f;
                full = Mathf.Max(full, Ramp(m, start, due - 8f) * (1f - Ramp(m, due - 2f, due + 2f)));
                blow = Mathf.Max(blow, Ramp(m, due - 2f, due + 2f) * (1f - Ramp(m, due + 8f, i == move.ThrowCount - 1 ? end : due + 20f)));
            }
            var tremble = Mathf.Sin(clock * 60f) * full;
            p.Tilt = -17f * full + 16f * blow; p.Push = -0.26f * full + 0.34f * blow + tremble * 0.025f;
            p.Tall = 0.12f * full - 0.13f * blow + tremble * 0.012f; p.Wide = 0.27f * full - 0.04f * blow - tremble * 0.012f;
            p.Step = 12f * full + 24f * blow; p.Hop = m < last + 4f ? 0.05f * blow : 0f;
            p.Arm = 30f * full - 46f * blow; p.Wrist = 16f * full - 20f * blow; p.Hand = 30f * full + 74f * blow;
        }

        /// <summary>One throw after the other, with a swing of the whole arm for each.</summary>
        private static void Juggle(MoveDef move, float m, float from, float end, float clock, ref EnemyPose p)
        {
            float wind = 0f, fling = 0f;
            for (var i = 0; i < move.ThrowCount; i++)
            {
                var due = from + i * move.ThrowGap; var start = i == 0 ? 0f : due - move.ThrowGap + 12f;
                wind = Mathf.Max(wind, Ramp(m, start, due - 8f) * (1f - Ramp(m, due - 3f, due + 2f)));
                fling = Mathf.Max(fling, Ramp(m, due - 3f, due + 2f) * (1f - Ramp(m, due + 9f, i == move.ThrowCount - 1 ? end : due + 20f)));
            }
            p.Tilt = -14f * wind + 15f * fling; p.Push = -0.24f * wind + 0.36f * fling + Mathf.Sin(clock * 52f) * 0.02f * wind;
            p.Tall = 0.05f * wind - 0.09f * fling; p.Wide = -0.02f * wind + 0.09f * fling; p.Step = 16f * wind + 24f * fling; p.Hop = 0.12f * fling;
            p.Arm = 86f * wind + 46f * fling; p.Raise = 240f * Mathf.Max(wind, fling); p.Reach = 0.2f * wind + 0.1f * fling; p.Hand = 30f * wind + 46f * fling; p.Hat = -6f * wind + 12f * fling; p.HatUp = 12f * fling;
        }

        /// <summary>Stretches along the way it flies: leaning back on the way up and diving on the way down.</summary>
        private static void Fly(float speed, float much, ref EnemyPose p)
        {
            speed = Mathf.Clamp(speed, -1.3f, 1.3f);
            p.Tall = (0.06f + 0.2f * Mathf.Abs(speed)) * much; p.Wide = -0.7f * p.Tall;
            p.Tilt = (4f - 15f * speed) * much; p.Step = Mathf.Lerp(-8f, 30f, (speed + 1f) * 0.5f);
        }

        /// <summary>The hopper's way of walking. It sinks a little just before each hop.</summary>
        private static void LittleHop(Fighter f, float clock, ref EnemyPose p)
        {
            p.Body = true;
            if (f.Airborne) { Fly(f.Vel.Y / 5.5f, 0.7f, ref p); return; }
            var ready = f.HopRest > 0 ? 1f - Mathf.Clamp01((f.HopRest - 1f) / 7f) : 0f;
            p.Tall = -0.16f * ready + Mathf.Sin(clock * 3.2f) * 0.02f; p.Wide = -0.8f * p.Tall; p.Step = 10f * ready;
        }

        /// <summary>Worn out: sagging, puffing and leaning on whatever it holds. Dizzy ones sway right round.</summary>
        private static void Rest(Fighter f, float clock, ref EnemyPose p)
        {
            p.Body = true;
            var puff = Mathf.Sin(clock * (f.Dizzy ? 6f : 8f));
            p.Tall = -0.17f + puff * 0.05f; p.Wide = 0.14f - puff * 0.035f;
            p.Tilt = f.Dizzy ? Mathf.Sin(clock * 4.6f) * 11f : 7f + Mathf.Sin(clock * 2f) * 3f;
            p.Push = f.Dizzy ? Mathf.Cos(clock * 4.6f) * 0.09f : 0f;
            p.Step = 9f; p.Ear = 44f + puff * 4f; p.Hat = 11f + puff * 2f; p.Board = f.Dizzy ? Mathf.Sin(clock * 9f) * 4f : 0f;
            p.Hand = -26f; p.Arm = -16f; p.Wrist = -146f; // Down to the floor, like a walking stick.
        }

        /// <summary>Sucks itself in, then bursts out at full size and shakes the floor.</summary>
        private static void Roar(float t, float length, float clock, ref EnemyPose p)
        {
            p.Body = true;
            float pull = Ramp(t, 0f, length * 0.18f), burst = Ramp(t, length * 0.2f, length * 0.3f), calm = Ramp(t, length * 0.82f, length);
            var shake = burst * (1f - calm);
            p.Tall = Mathf.Lerp(Mathf.Lerp(-0.24f * pull, 0.2f, burst), 0f, calm) + Mathf.Sin(clock * 38f) * 0.035f * shake;
            p.Wide = Mathf.Lerp(Mathf.Lerp(0.12f * pull, 0.24f, burst), 0f, calm) - Mathf.Sin(clock * 38f) * 0.03f * shake;
            p.Push = Mathf.Sin(clock * 74f) * 0.06f * shake; p.Tilt = Mathf.Lerp(Mathf.Lerp(8f * pull, -7f, burst), 0f, calm);
            p.Ear = Mathf.Lerp(20f * pull, 34f + Mathf.Sin(clock * 40f) * 6f, burst) * (1f - calm); p.Step = 16f * shake;
            p.Arm = -12f * pull * (1f - burst) + (30f + Mathf.Sin(clock * 44f) * 6f) * shake; p.Hand = -14f * pull * (1f - burst) + (78f + Mathf.Sin(clock * 41f) * 8f) * shake;
        }

        private static void Fall(float clock, ref EnemyPose p)
        {
            p.Body = p.Loose = true;
            p.Tall = 0.1f; p.Wide = -0.06f; p.Tilt = Mathf.Sin(clock * 12f) * 13f; p.Step = Mathf.Sin(clock * 27f) * 36f;
            p.Arm = 20f + Mathf.Sin(clock * 24f) * 24f; p.Raise = 120f; p.Hand = 30f + Mathf.Sin(clock * 21f) * 26f; p.Ear = 26f; p.HatUp = 34f; p.Hat = Mathf.Sin(clock * 15f) * 8f;
        }
    }
}
