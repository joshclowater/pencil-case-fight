using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// One moment of an attack. Everything at zero is the normal standing pose. Angles are in degrees for art facing
    /// left, like the joints: a negative claw reaches forward, a positive head points down, and a positive tail comes over the top.
    /// </summary>
    public struct AttackPose
    {
        public float Weapon, Off;   // Near claw or tail, and the far claw.
        public float Reach;         // How much longer the arm or tail gets: 0.5 is half as long again. Never thicker. A horn grows as a whole.
        public float Curl;          // Bends an arm or tail along its length, on top of Weapon.
        public float Round;         // 0-1: carries the tail around behind the body to the other side.
        public Vector2 Root;        // Moves the shoulder, or the hidden end of the tail, in pixels right and up. Forward is negative.
        public float Head, Kick;    // Head or front half, and the front legs.
        public float Tilt, Roll;    // Leans around the feet, and rolls like a ball.
        public float Push, Hop, Squash;

        public static AttackPose Mix(in AttackPose a, in AttackPose b, float t) => new AttackPose
        {
            Weapon = Mathf.Lerp(a.Weapon, b.Weapon, t), Off = Mathf.Lerp(a.Off, b.Off, t), Reach = Mathf.Lerp(a.Reach, b.Reach, t),
            Root = Vector2.Lerp(a.Root, b.Root, t), Curl = Mathf.Lerp(a.Curl, b.Curl, t), Round = Mathf.Lerp(a.Round, b.Round, t), Head = Mathf.Lerp(a.Head, b.Head, t),
            Kick = Mathf.Lerp(a.Kick, b.Kick, t), Tilt = Mathf.Lerp(a.Tilt, b.Tilt, t), Roll = Mathf.Lerp(a.Roll, b.Roll, t),
            Push = Mathf.Lerp(a.Push, b.Push, t), Hop = Mathf.Lerp(a.Hop, b.Hop, t), Squash = Mathf.Lerp(a.Squash, b.Squash, t)
        };
    }

    /// <summary>The streak drawn in the air. Cross is both ways at once, Thrust is a straight stab.</summary>
    public enum Slash { Down, Up, Cross, Thrust }

    /// <summary>
    /// Who swings what, for every attack. Each move is four poses: pull back, contact, follow through, and back to standing.
    /// Each hit of a combo starts about where the last one ended, so claws go down, up, down. Pure looks: timing and reach
    /// come from the rules, so changing a pose here can never change how a move plays.
    /// </summary>
    public static class AttackMoves
    {
        public sealed class Act
        {
            public Slash Slash;
            public bool Stomp;  // Kicks up dust on contact.
            public AttackPose Wind, Hit, Through, End;

            /// <summary>Whether this move swings the main weapon, or the second one. Whatever it does not swing joins in as usual.</summary>
            public bool Swings(bool off) => off ? Wind.Off != 0f || Hit.Off != 0f : Wind.Weapon != 0f || Hit.Weapon != 0f;

            /// <summary>Contact is reached just after the hit comes out, so hitstop freezes on the strongest pose.</summary>
            public AttackPose At(MoveDef m, float time)
            {
                float from = m.Hits[0].From, to = m.Hits[m.Hits.Length - 1].To;
                var u = time < from ? time / from : time < to ? 1f + (time - from) / (to - from) : 2f + (time - to) / Mathf.Max(1f, m.Duration - to);
                if (u < 0.4f) return Wind;
                if (u < 1.1f) { var t = (u - 0.4f) / 0.7f; return AttackPose.Mix(Wind, Hit, t * t); }
                if (u < 1.9f) { var t = (u - 1.1f) / 0.8f; return AttackPose.Mix(Hit, Through, t * (2f - t)); }
                return AttackPose.Mix(Through, End, Mathf.SmoothStep(0f, 1f, (u - 2.3f) / 0.7f));
            }
        }

        private static Act Do(Slash slash, AttackPose wind, AttackPose hit, AttackPose through) => new Act { Slash = slash, Wind = wind, Hit = hit, Through = through };
        private static Act Hold(Slash slash, AttackPose pose) => Do(slash, pose, pose, pose);

        /// <summary>Null means the simple lean, which enemies use.</summary>
        public static Act Find(AttackStyle style, MoveId id) => All.TryGetValue((style, id), out var a) ? a : null;

        private static readonly Dictionary<(AttackStyle, MoveId), Act> All = Build();

        private static Dictionary<(AttackStyle, MoveId), Act> Build()
        {
            var all = new Dictionary<(AttackStyle, MoveId), Act>();
            Claws(all); Horn(all); Tail(all); Bump(all);
            return all;
        }

        /// <summary>
        /// Near claw down, far claw up, a rearing rake, then a pounce with both. The paws keep their size: the shoulder comes
        /// forward and the whole dragon leans in, and the claw marks show how far the hit reaches.
        /// </summary>
        private static void Claws(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Claws, id)] = a;
            Vector2 up = new Vector2(-72, -4), hit = new Vector2(-78, 40), low = new Vector2(-62, 14);
            var swipe = Do(Slash.Down,
                new AttackPose { Weapon = -104, Curl = -34, Reach = 0.1f, Root = up, Head = -12, Tilt = -7, Push = -0.1f },
                new AttackPose { Weapon = -88, Curl = -8, Reach = 0.8f, Root = hit, Head = -10, Tilt = 2, Push = 0.35f },
                new AttackPose { Weapon = -46, Curl = 14, Reach = 0.6f, Root = low, Head = -2, Tilt = 6, Push = 0.38f });
            var backhand = Do(Slash.Up,
                new AttackPose { Off = 18, Curl = 12, Reach = 0.1f, Head = 4, Tilt = 6, Push = 0.05f },
                new AttackPose { Off = -78, Curl = -6, Reach = 0.9f, Root = hit, Head = -8, Tilt = -2, Push = 0.38f },
                new AttackPose { Off = -118, Curl = -28, Reach = 0.7f, Root = hit, Head = -13, Tilt = -8, Push = 0.34f });
            Add(MoveId.Jab1, swipe);
            Add(MoveId.Jab2, backhand);
            Add(MoveId.Hook, Do(Slash.Down,
                new AttackPose { Weapon = -112, Curl = -38, Reach = 0.35f, Root = up, Head = -22, Tilt = -12, Push = -0.18f, Hop = 0.12f },
                new AttackPose { Weapon = -84, Curl = -6, Reach = 1f, Root = hit, Head = -6, Tilt = 4, Push = 0.5f },
                new AttackPose { Weapon = -34, Curl = 18, Reach = 0.7f, Root = low, Head = 6, Tilt = 11, Push = 0.52f }));
            Add(MoveId.Finisher, Do(Slash.Cross,
                new AttackPose { Weapon = -108, Off = -122, Curl = -36, Reach = 0.35f, Root = up, Head = -24, Tilt = -13, Push = -0.22f, Hop = 0.4f },
                new AttackPose { Weapon = -90, Off = -80, Curl = -6, Reach = 1f, Root = hit, Head = -8, Tilt = 4, Push = 0.5f, Hop = 0.12f },
                new AttackPose { Weapon = -42, Off = -34, Curl = 16, Reach = 0.6f, Root = low, Head = 8, Tilt = 12, Push = 0.52f, Squash = 0.08f }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Weapon = 24, Curl = 16, Reach = 0.1f, Head = 14, Tilt = 10, Squash = 0.14f },
                new AttackPose { Weapon = -86, Curl = -8, Reach = 1f, Root = hit, Head = -10, Tilt = -10, Push = 0.38f, Hop = 0.12f },
                new AttackPose { Weapon = -106, Curl = -30, Reach = 0.9f, Root = new Vector2(-92, 14), Head = -24, Tilt = -23, Push = 0.3f, Hop = 0.35f }));
            Add(MoveId.Sweep, Do(Slash.Up,
                new AttackPose { Weapon = 34, Curl = 18, Reach = 0.1f, Head = 8, Tilt = 6, Squash = 0.12f, Push = -0.12f },
                new AttackPose { Weapon = -62, Curl = 4, Reach = 1.2f, Root = new Vector2(-80, 4), Head = 6, Tilt = 8, Squash = 0.16f, Push = 0.45f },
                new AttackPose { Weapon = -88, Curl = -10, Reach = 0.9f, Root = new Vector2(-78, 14), Head = -2, Tilt = 4, Squash = 0.1f, Push = 0.45f }));
            Add(MoveId.DashAttack, Do(Slash.Cross,
                new AttackPose { Weapon = -100, Off = -104, Curl = -16, Reach = 0.5f, Root = up, Head = -6, Tilt = 6, Hop = 0.12f },
                new AttackPose { Weapon = -88, Off = -76, Curl = -4, Reach = 1f, Root = hit, Head = -8, Tilt = 12, Push = 0.4f, Hop = 0.12f },
                new AttackPose { Weapon = -56, Off = -44, Curl = 10, Reach = 0.8f, Root = low, Head = -2, Tilt = 11, Push = 0.4f }));
            Add(MoveId.Air1, swipe);
            Add(MoveId.Air2, backhand);
            Add(MoveId.Air3, Do(Slash.Cross,
                new AttackPose { Weapon = -108, Off = -120, Curl = -36, Reach = 0.35f, Root = up, Head = -20, Tilt = -18 },
                new AttackPose { Weapon = -84, Off = -72, Curl = -4, Reach = 1f, Root = hit, Head = -4, Tilt = 12, Push = 0.4f },
                new AttackPose { Weapon = -40, Off = -30, Curl = 14, Reach = 0.7f, Root = low, Head = 8, Tilt = 21, Push = 0.4f }));
            Add(MoveId.Dive, Hold(Slash.Down, new AttackPose { Weapon = -72, Off = -58, Curl = 4, Reach = 0.9f, Root = hit, Head = -10, Tilt = 32 }));
        }

        /// <summary>A quick poke, a flick up, a chop down, then a full-body lunge with the horn out front. The horn grows only a little; the rainbow shows the reach.</summary>
        private static void Horn(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Horn, id)] = a;
            var poke = Do(Slash.Thrust,
                new AttackPose { Head = 18, Tilt = -5, Push = -0.22f, Kick = 12 },
                new AttackPose { Head = 40, Reach = 0.1f, Tilt = 9, Push = 0.1f, Kick = -18 },
                new AttackPose { Head = 41, Reach = 0.07f, Tilt = 9, Push = 0.1f, Kick = -12 });
            var flick = Do(Slash.Up,
                new AttackPose { Head = 48, Reach = 0.05f, Tilt = 9, Push = 0.05f },
                new AttackPose { Head = 24, Reach = 0.2f, Tilt = 0, Push = 0.35f, Kick = -14 },
                new AttackPose { Head = -18, Reach = 0.12f, Tilt = -8, Push = 0.3f, Kick = -24 });
            Add(MoveId.Jab1, poke);
            Add(MoveId.Jab2, flick);
            Add(MoveId.Hook, Do(Slash.Down,
                new AttackPose { Head = -30, Reach = 0.1f, Tilt = -12, Push = -0.1f, Hop = 0.15f, Kick = -40 },
                new AttackPose { Head = 30, Reach = 0.17f, Tilt = 5, Push = 0.12f, Kick = -10 },
                new AttackPose { Head = 52, Reach = 0.1f, Tilt = 11, Push = 0.12f, Kick = 8 }));
            Add(MoveId.Finisher, Do(Slash.Thrust,
                new AttackPose { Head = 26, Tilt = -10, Push = -0.45f, Squash = 0.1f, Kick = 24 },
                new AttackPose { Head = 40, Reach = 0.22f, Tilt = 11, Push = 0.2f, Squash = -0.04f, Kick = -45 },
                new AttackPose { Head = 40, Reach = 0.19f, Tilt = 10, Push = 0.2f, Kick = -38 }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Head = 52, Reach = 0.05f, Tilt = 11, Squash = 0.12f },
                new AttackPose { Head = 14, Reach = 0.22f, Tilt = -8, Push = 0.35f, Hop = 0.1f, Kick = -30 },
                new AttackPose { Head = -34, Reach = 0.2f, Tilt = -24, Push = 0.25f, Hop = 0.3f, Kick = -50 }));
            Add(MoveId.Sweep, Do(Slash.Thrust,
                new AttackPose { Head = 34, Tilt = 4, Push = -0.25f, Squash = 0.14f },
                new AttackPose { Head = 53, Reach = 0.2f, Tilt = 8, Push = 0.25f, Squash = 0.16f, Kick = -25 },
                new AttackPose { Head = 48, Reach = 0.15f, Tilt = 6, Push = 0.25f, Squash = 0.1f, Kick = -20 }));
            Add(MoveId.DashAttack, Hold(Slash.Thrust, new AttackPose { Head = 38, Reach = 0.17f, Tilt = 12, Push = 0.05f, Hop = 0.1f, Kick = -45 }));
            Add(MoveId.Air1, poke);
            Add(MoveId.Air2, flick);
            Add(MoveId.Air3, Do(Slash.Down,
                new AttackPose { Head = -30, Reach = 0.1f, Tilt = -14, Kick = -40 },
                new AttackPose { Head = 36, Reach = 0.22f, Tilt = 12, Push = 0.35f },
                new AttackPose { Head = 52, Reach = 0.17f, Tilt = 24, Push = 0.35f }));
            Add(MoveId.Dive, Hold(Slash.Thrust, new AttackPose { Head = 41, Reach = 0.22f, Tilt = 40, Kick = 30 }));
        }

        /// <summary>
        /// Over the head, back up from below, round behind the body, then a leaping slam. The tail always stays behind the kiwi
        /// and its hidden end moves up between the shoulders, so it arcs out from the body instead of being cut off by it.
        /// </summary>
        private static void Tail(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Tail, id)] = a;
            // Each flame ends where the hit box ends. TheKiwisBlastAndFlameMatchTheHitBox checks it after any change here.
            Vector2 top = new Vector2(-70, 188), front = new Vector2(-60, 120), side = new Vector2(-95, 10);
            var over = Do(Slash.Down,
                new AttackPose { Weapon = -20, Curl = -25, Reach = 0.1f, Tilt = -7, Push = -0.1f },
                new AttackPose { Weapon = 98, Curl = 42, Reach = 0.66f, Root = top, Tilt = 5, Push = 0.15f },
                new AttackPose { Weapon = 106, Curl = 60, Reach = 0.62f, Root = top, Tilt = 8, Push = 0.15f });
            var under = Do(Slash.Up,
                new AttackPose { Weapon = 110, Curl = 66, Reach = 0.5f, Root = front, Tilt = 8 },
                new AttackPose { Weapon = 100, Curl = 34, Reach = 0.5f, Root = front, Tilt = 0, Push = 0.18f },
                new AttackPose { Weapon = 94, Curl = 2, Reach = 0.4f, Root = front, Tilt = -6, Push = 0.2f, Hop = 0.05f });
            Add(MoveId.Jab1, over);
            Add(MoveId.Jab2, under);
            Add(MoveId.Hook, Do(Slash.Up,
                new AttackPose { Weapon = -30, Curl = -25, Reach = 0.1f, Tilt = -9, Push = -0.12f },
                new AttackPose { Weapon = -4, Curl = -58, Reach = 0.22f, Root = side, Round = 1f, Tilt = 4, Push = 0.22f },
                new AttackPose { Weapon = 0, Curl = -40, Reach = 0.22f, Root = side, Round = 1f, Tilt = -3, Push = 0.22f }));
            Add(MoveId.Finisher, Do(Slash.Cross,
                new AttackPose { Weapon = -35, Curl = -35, Reach = 0.4f, Tilt = -13, Push = -0.15f, Hop = 0.45f },
                new AttackPose { Weapon = 98, Curl = 48, Reach = 1.1f, Root = top, Tilt = 6, Push = 0.2f, Hop = 0.14f },
                new AttackPose { Weapon = 106, Curl = 68, Reach = 1.05f, Root = top, Tilt = 10, Push = 0.2f, Squash = 0.12f }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Weapon = 112, Curl = 72, Reach = 0.5f, Root = front, Tilt = 10, Squash = 0.14f },
                new AttackPose { Weapon = 100, Curl = 34, Reach = 0.55f, Root = front, Tilt = -6, Push = 0.2f, Hop = 0.1f },
                new AttackPose { Weapon = 94, Curl = 0, Reach = 0.5f, Root = front, Tilt = -14, Push = 0.24f, Hop = 0.28f }));
            Add(MoveId.Sweep, Do(Slash.Down,
                new AttackPose { Weapon = -40, Curl = -30, Reach = 0.1f, Tilt = -5, Squash = 0.1f },
                new AttackPose { Weapon = -8, Curl = -72, Reach = 0.22f, Root = side, Round = 1f, Tilt = 2, Squash = 0.1f, Push = 0.2f },
                new AttackPose { Weapon = -8, Curl = -64, Reach = 0.12f, Root = side, Round = 1f, Tilt = 4, Squash = 0.1f, Push = 0.2f }));
            Add(MoveId.DashAttack, Do(Slash.Down,
                new AttackPose { Weapon = 70, Curl = 0, Reach = 0.4f, Root = front, Tilt = 6, Hop = 0.12f },
                new AttackPose { Weapon = 102, Curl = 28, Reach = 0.42f, Root = front, Tilt = 10, Push = 0.2f, Hop = 0.12f },
                new AttackPose { Weapon = 106, Curl = 40, Reach = 0.42f, Root = front, Tilt = 10, Push = 0.2f }));
            Add(MoveId.Air1, over);
            Add(MoveId.Air2, under);
            Add(MoveId.Air3, Do(Slash.Cross,
                new AttackPose { Weapon = -35, Curl = -35, Reach = 0.3f, Tilt = -14 },
                new AttackPose { Weapon = 98, Curl = 46, Reach = 0.85f, Root = top, Tilt = 10, Push = 0.22f },
                new AttackPose { Weapon = 106, Curl = 62, Reach = 0.85f, Root = top, Tilt = 16, Push = 0.22f }));
            Add(MoveId.Dive, Hold(Slash.Down, new AttackPose { Weapon = 104, Curl = 66, Reach = 0.42f, Root = new Vector2(-50, 135), Tilt = 24 }));
        }

        /// <summary>No weapon, just potato: headbutt, belly bump, two-foot stomp, belly flop. A dash rolls like a ball.</summary>
        private static void Bump(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Bump, id)] = a;
            var headbutt = Do(Slash.Down,
                new AttackPose { Head = -16, Tilt = -7, Push = -0.22f, Squash = 0.04f },
                new AttackPose { Head = 14, Tilt = 7, Push = 0.45f, Squash = -0.04f },
                new AttackPose { Head = 16, Tilt = 8, Push = 0.4f });
            var bump = Do(Slash.Up,
                new AttackPose { Head = 8, Tilt = 6, Push = -0.1f, Squash = 0.14f },
                new AttackPose { Head = -10, Tilt = -10, Push = 0.5f, Hop = 0.18f, Squash = -0.08f, Kick = -25 },
                new AttackPose { Head = -12, Tilt = -14, Push = 0.45f, Hop = 0.22f, Squash = -0.04f, Kick = -35 });
            Add(MoveId.Jab1, headbutt);
            Add(MoveId.Jab2, bump);
            var stomp = Do(Slash.Down,
                new AttackPose { Head = -14, Tilt = -20, Hop = 0.2f, Kick = -50 },
                new AttackPose { Head = 8, Tilt = 4, Push = 0.35f, Squash = 0.12f, Kick = -8 },
                new AttackPose { Head = 12, Tilt = 9, Push = 0.35f, Squash = 0.1f });
            stomp.Stomp = true;
            Add(MoveId.Hook, stomp);
            var flop = Do(Slash.Down,
                new AttackPose { Head = -12, Tilt = -14, Push = -0.05f, Hop = 0.95f, Squash = -0.1f, Kick = -40 },
                new AttackPose { Head = 8, Tilt = 4, Push = 0.5f, Squash = 0.3f, Kick = -55 },
                new AttackPose { Head = 4, Tilt = 3, Push = 0.5f, Squash = 0.2f, Kick = -45 });
            flop.Stomp = true;
            Add(MoveId.Finisher, flop);
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Head = 16, Tilt = 8, Squash = 0.2f },
                new AttackPose { Head = -14, Tilt = -14, Push = 0.3f, Hop = 0.25f, Squash = -0.1f, Kick = -20 },
                new AttackPose { Head = -16, Tilt = -24, Push = 0.25f, Hop = 0.45f, Squash = -0.06f, Kick = -30 }));
            Add(MoveId.Sweep, Do(Slash.Up,
                new AttackPose { Tilt = 4, Push = -0.2f, Squash = 0.16f, Kick = 20 },
                new AttackPose { Head = -8, Tilt = -8, Push = 0.5f, Squash = 0.18f, Kick = -60 },
                new AttackPose { Head = -8, Tilt = -6, Push = 0.5f, Squash = 0.14f, Kick = -50 }));
            all[(AttackStyle.Bump, MoveId.DashAttack)] = new Act
            {
                Slash = Slash.Down,
                Wind = new AttackPose { Roll = 60, Squash = 0.02f },
                Hit = new AttackPose { Roll = 140, Push = 0.3f, Hop = 0.1f },
                Through = new AttackPose { Roll = 330, Push = 0.3f },
                End = new AttackPose { Roll = 360 }
            };
            Add(MoveId.Air1, headbutt);
            Add(MoveId.Air2, bump);
            Add(MoveId.Air3, Do(Slash.Down,
                new AttackPose { Head = -14, Tilt = -18, Squash = -0.08f, Kick = -45 },
                new AttackPose { Head = 10, Tilt = 10, Push = 0.35f, Squash = 0.16f, Kick = -20 },
                new AttackPose { Head = 14, Tilt = 20, Push = 0.3f, Squash = 0.1f }));
            Add(MoveId.Dive, Hold(Slash.Down, new AttackPose { Head = 10, Tilt = 30, Squash = 0.12f, Kick = -45 }));
        }
    }
}
