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
        public float Step;                         // The leading foot reaches forward and the other one back.
        public float Ear, Hat, HatUp, Board, Hand; // Ears fold outwards, hats tip and jump, the board tips by itself.
        public float Arm, Raise, Reach;            // The arm that throws or strikes. Raise moves its shoulder up, in pixels.
        public float Brow;                         // Moves the eyebrows up, in pixels.
        public float Wrist, Round;                 // Turns what it holds. Round 0-1 carries it past the front of the body to the other side.
        public bool Loose;                         // Off its feet, so what it rides on tumbles along instead of staying level.
        public bool Empty;                         // It has let go of what it threw.

        /// <summary>Eases the loose parts, so a cancelled move never snaps. The body has its own easing.</summary>
        public static EnemyPose Ease(in EnemyPose a, EnemyPose b, float t)
        {
            b.Step = Mathf.Lerp(a.Step, b.Step, t); b.Ear = Mathf.Lerp(a.Ear, b.Ear, t); b.Hat = Mathf.Lerp(a.Hat, b.Hat, t); b.HatUp = Mathf.Lerp(a.HatUp, b.HatUp, t);
            b.Board = Mathf.Lerp(a.Board, b.Board, t); b.Hand = Mathf.Lerp(a.Hand, b.Hand, t); b.Arm = Mathf.Lerp(a.Arm, b.Arm, t); b.Raise = Mathf.Lerp(a.Raise, b.Raise, t);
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
                case FighterState.Free when f.Dropping && f.Airborne: Fall(clock, ref p); break;
                case FighterState.Free when f.Def != null && f.Def.Kind == EnemyKind.Hopper: LittleHop(f, clock, ref p); break;
                case FighterState.Hitstun: case FighterState.Launched: case FighterState.Dead:
                    p.Ear = 30f; p.Hat = -14f; p.HatUp = 22f; p.Arm = 26f + Mathf.Sin(clock * 32f) * 16f; p.Raise = 130f; p.Hand = 40f + Mathf.Sin(clock * 29f) * 16f; p.Wrist = 20f; p.Loose = true; break;
                case FighterState.Knockdown: p.Ear = 24f; p.Hat = 8f; p.Arm = p.Hand = 24f; p.Loose = true; break;
            }
            return p;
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
                    return;

                case MoveId.HopperLeap: HopperLeap(f, m, from, to, end, clock, ref p); return;

                case MoveId.TosserThrow: // The hand is over its hat on the tick the chalk leaves it, then whips down.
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
            else if (f.MoveTime < to) Fly(f.Vel.Y / 9.5f, 1f, ref p);
            else
            {
                // Splats, stays flat for a moment, then wobbles back into shape like jelly.
                var t = Mathf.Max(0f, (m - to) / Mathf.Max(1f, end - to) - 0.2f); var wobble = Mathf.Exp(-4f * t) * Mathf.Cos(t * 10f);
                p.Tall = -0.54f * wobble; p.Wide = 0.46f * wobble; p.Step = 36f * Mathf.Exp(-4f * t);
            }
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
        }

        private static void Fall(float clock, ref EnemyPose p)
        {
            p.Body = p.Loose = true;
            p.Tall = 0.1f; p.Wide = -0.06f; p.Tilt = Mathf.Sin(clock * 12f) * 13f; p.Step = Mathf.Sin(clock * 27f) * 36f;
            p.Arm = 20f + Mathf.Sin(clock * 24f) * 24f; p.Raise = 120f; p.Hand = 30f + Mathf.Sin(clock * 21f) * 26f; p.Ear = 26f; p.HatUp = 34f; p.Hat = Mathf.Sin(clock * 15f) * 8f;
        }
    }
}
