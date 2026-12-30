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
        public float Reach;         // How much longer the weapon gets: 0.5 is half as long again.
        public float Curl;          // Bends the tip of the tail ahead of the rest.
        public float Round;         // 0-1: carries the tail around in front of the body to the other side.
        public float Head, Kick;    // Head or front half, and the front legs.
        public float Tilt, Roll;    // Leans around the feet, and rolls like a ball.
        public float Push, Hop, Squash;

        public static AttackPose Mix(in AttackPose a, in AttackPose b, float t) => new AttackPose
        {
            Weapon = Mathf.Lerp(a.Weapon, b.Weapon, t), Off = Mathf.Lerp(a.Off, b.Off, t), Reach = Mathf.Lerp(a.Reach, b.Reach, t),
            Curl = Mathf.Lerp(a.Curl, b.Curl, t), Round = Mathf.Lerp(a.Round, b.Round, t), Head = Mathf.Lerp(a.Head, b.Head, t),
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

        /// <summary>Near claw down, far claw up, a big rake, then both claws at once.</summary>
        private static void Claws(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Claws, id)] = a;
            var swipe = Do(Slash.Down,
                new AttackPose { Weapon = -155, Reach = 0.3f, Head = -8, Tilt = -6, Push = -0.1f },
                new AttackPose { Weapon = -98, Reach = 0.9f, Head = -12, Tilt = 2, Push = 0.3f },
                new AttackPose { Weapon = -50, Reach = 0.6f, Head = -4, Tilt = 6, Push = 0.35f });
            var backhand = Do(Slash.Up,
                new AttackPose { Off = 15, Reach = 0.2f, Head = 4, Tilt = 6, Push = 0.05f },
                new AttackPose { Off = -85, Reach = 0.9f, Head = -10, Tilt = -2, Push = 0.35f },
                new AttackPose { Off = -150, Reach = 0.6f, Head = -14, Tilt = -7, Push = 0.3f });
            Add(MoveId.Jab1, swipe);
            Add(MoveId.Jab2, backhand);
            Add(MoveId.Hook, Do(Slash.Down,
                new AttackPose { Weapon = -185, Reach = 0.5f, Head = -14, Tilt = -12, Push = -0.15f, Hop = 0.1f },
                new AttackPose { Weapon = -105, Reach = 1.2f, Head = -12, Tilt = 4, Push = 0.4f },
                new AttackPose { Weapon = -35, Reach = 0.8f, Head = 2, Tilt = 11, Push = 0.45f }));
            Add(MoveId.Finisher, Do(Slash.Cross,
                new AttackPose { Weapon = -180, Off = -160, Reach = 0.6f, Head = -16, Tilt = -13, Push = -0.2f, Hop = 0.35f },
                new AttackPose { Weapon = -112, Off = -92, Reach = 1f, Head = -12, Tilt = 4, Push = 0.35f, Hop = 0.1f },
                new AttackPose { Weapon = -58, Off = -40, Reach = 0.8f, Head = 6, Tilt = 12, Push = 0.35f, Squash = 0.08f }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Weapon = 25, Reach = 0.3f, Head = 14, Tilt = 10, Squash = 0.14f },
                new AttackPose { Weapon = -105, Reach = 1.3f, Head = -10, Tilt = -10, Push = 0.3f, Hop = 0.1f },
                new AttackPose { Weapon = -185, Reach = 1f, Head = -26, Tilt = -22, Push = 0.25f, Hop = 0.3f }));
            Add(MoveId.Sweep, Do(Slash.Up,
                new AttackPose { Weapon = 45, Reach = 0.3f, Head = 8, Tilt = 6, Squash = 0.12f, Push = -0.1f },
                new AttackPose { Weapon = -55, Reach = 1.5f, Head = 6, Tilt = 8, Squash = 0.16f, Push = 0.4f },
                new AttackPose { Weapon = -95, Reach = 1.1f, Head = -4, Tilt = 4, Squash = 0.1f, Push = 0.4f }));
            Add(MoveId.DashAttack, Do(Slash.Cross,
                new AttackPose { Weapon = -130, Off = -110, Reach = 0.7f, Head = -6, Tilt = 8, Hop = 0.12f },
                new AttackPose { Weapon = -95, Off = -75, Reach = 1.4f, Head = -10, Tilt = 14, Push = 0.35f, Hop = 0.12f },
                new AttackPose { Weapon = -60, Off = -40, Reach = 1f, Head = -2, Tilt = 12, Push = 0.35f }));
            Add(MoveId.Air1, swipe);
            Add(MoveId.Air2, backhand);
            Add(MoveId.Air3, Do(Slash.Cross,
                new AttackPose { Weapon = -185, Off = -165, Reach = 0.6f, Head = -16, Tilt = -16 },
                new AttackPose { Weapon = -90, Off = -70, Reach = 1.4f, Head = -4, Tilt = 12, Push = 0.35f },
                new AttackPose { Weapon = -45, Off = -28, Reach = 0.9f, Head = 8, Tilt = 22, Push = 0.35f }));
            Add(MoveId.Dive, Hold(Slash.Down, new AttackPose { Weapon = -70, Off = -50, Reach = 1.1f, Head = -10, Tilt = 34 }));
            Add(MoveId.Spin, Hold(Slash.Down, new AttackPose { Weapon = -90, Off = -75, Reach = 1.1f, Head = -8 }));
        }

        /// <summary>A quick poke, a flick up, a chop down, then a full-body lunge with the horn grown long.</summary>
        private static void Horn(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Horn, id)] = a;
            var poke = Do(Slash.Thrust,
                new AttackPose { Head = 18, Tilt = -5, Push = -0.22f, Kick = 12 },
                new AttackPose { Head = 46, Reach = 0.4f, Tilt = 9, Push = 0.1f, Kick = -18 },
                new AttackPose { Head = 48, Reach = 0.3f, Tilt = 9, Push = 0.1f, Kick = -12 });
            var flick = Do(Slash.Up,
                new AttackPose { Head = 56, Reach = 0.2f, Tilt = 9, Push = 0.05f },
                new AttackPose { Head = 24, Reach = 0.8f, Tilt = 0, Push = 0.35f, Kick = -14 },
                new AttackPose { Head = -18, Reach = 0.5f, Tilt = -8, Push = 0.3f, Kick = -24 });
            Add(MoveId.Jab1, poke);
            Add(MoveId.Jab2, flick);
            Add(MoveId.Hook, Do(Slash.Down,
                new AttackPose { Head = -30, Reach = 0.4f, Tilt = -12, Push = -0.1f, Hop = 0.15f, Kick = -40 },
                new AttackPose { Head = 30, Reach = 0.7f, Tilt = 5, Push = 0.12f, Kick = -10 },
                new AttackPose { Head = 60, Reach = 0.4f, Tilt = 11, Push = 0.12f, Kick = 8 }));
            Add(MoveId.Finisher, Do(Slash.Thrust,
                new AttackPose { Head = 26, Tilt = -10, Push = -0.45f, Squash = 0.1f, Kick = 24 },
                new AttackPose { Head = 46, Reach = 0.9f, Tilt = 11, Push = 0.2f, Squash = -0.04f, Kick = -45 },
                new AttackPose { Head = 47, Reach = 0.75f, Tilt = 10, Push = 0.2f, Kick = -38 }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Head = 60, Reach = 0.2f, Tilt = 11, Squash = 0.12f },
                new AttackPose { Head = 14, Reach = 1.1f, Tilt = -8, Push = 0.35f, Hop = 0.1f, Kick = -30 },
                new AttackPose { Head = -34, Reach = 0.8f, Tilt = -24, Push = 0.25f, Hop = 0.3f, Kick = -50 }));
            Add(MoveId.Sweep, Do(Slash.Thrust,
                new AttackPose { Head = 40, Tilt = 4, Push = -0.25f, Squash = 0.14f },
                new AttackPose { Head = 62, Reach = 0.8f, Tilt = 8, Push = 0.25f, Squash = 0.16f, Kick = -25 },
                new AttackPose { Head = 56, Reach = 0.6f, Tilt = 6, Push = 0.25f, Squash = 0.1f, Kick = -20 }));
            Add(MoveId.DashAttack, Hold(Slash.Thrust, new AttackPose { Head = 44, Reach = 0.7f, Tilt = 12, Push = 0.05f, Hop = 0.1f, Kick = -45 }));
            Add(MoveId.Air1, poke);
            Add(MoveId.Air2, flick);
            Add(MoveId.Air3, Do(Slash.Down,
                new AttackPose { Head = -30, Reach = 0.4f, Tilt = -14, Kick = -40 },
                new AttackPose { Head = 36, Reach = 1.1f, Tilt = 12, Push = 0.35f },
                new AttackPose { Head = 60, Reach = 0.7f, Tilt = 24, Push = 0.35f }));
            Add(MoveId.Dive, Hold(Slash.Thrust, new AttackPose { Head = 48, Reach = 1.1f, Tilt = 40, Kick = 30 }));
            Add(MoveId.Spin, Hold(Slash.Thrust, new AttackPose { Head = 46, Reach = 1f }));
        }

        /// <summary>Over the top, back up from below, round the front, then a full loop that slams down.</summary>
        private static void Tail(Dictionary<(AttackStyle, MoveId), Act> all)
        {
            void Add(MoveId id, Act a) => all[(AttackStyle.Tail, id)] = a;
            var over = Do(Slash.Down,
                new AttackPose { Weapon = -25, Curl = -30, Tilt = -7, Push = -0.1f },
                new AttackPose { Weapon = 78, Reach = 0.3f, Curl = 5, Tilt = 6, Push = 0.15f },
                new AttackPose { Weapon = 98, Reach = 0.25f, Curl = 15, Tilt = 10, Push = 0.15f });
            var under = Do(Slash.Up,
                new AttackPose { Weapon = 100, Reach = 0.3f, Curl = 15, Tilt = 8 },
                new AttackPose { Weapon = 82, Reach = 0.4f, Curl = -5, Tilt = 0, Push = 0.3f },
                new AttackPose { Weapon = 28, Reach = 0.45f, Curl = -30, Tilt = -9, Push = 0.25f, Hop = 0.08f });
            Add(MoveId.Jab1, over);
            Add(MoveId.Jab2, under);
            Add(MoveId.Hook, Do(Slash.Down,
                new AttackPose { Weapon = -30, Reach = 0.1f, Curl = -20, Tilt = -9, Push = -0.1f },
                new AttackPose { Weapon = -52, Reach = 0.25f, Round = 0.8f, Tilt = 5, Push = 0.15f },
                new AttackPose { Weapon = -30, Reach = 0.2f, Curl = 20, Round = 1f, Tilt = 9, Push = 0.15f }));
            Add(MoveId.Finisher, Do(Slash.Cross,
                new AttackPose { Weapon = -38, Reach = 0.4f, Curl = -35, Tilt = -13, Push = -0.15f, Hop = 0.45f },
                new AttackPose { Weapon = 80, Reach = 0.5f, Curl = 5, Tilt = 7, Push = 0.2f, Hop = 0.12f },
                new AttackPose { Weapon = 100, Reach = 0.4f, Curl = 15, Tilt = 12, Push = 0.2f, Squash = 0.12f }));
            Add(MoveId.Launcher, Do(Slash.Up,
                new AttackPose { Weapon = 102, Reach = 0.3f, Curl = 15, Tilt = 10, Squash = 0.14f },
                new AttackPose { Weapon = 78, Reach = 0.55f, Curl = -5, Tilt = -8, Push = 0.3f, Hop = 0.12f },
                new AttackPose { Weapon = 18, Reach = 0.65f, Curl = -30, Tilt = -18, Push = 0.2f, Hop = 0.4f }));
            Add(MoveId.Sweep, Do(Slash.Down,
                new AttackPose { Weapon = -45, Reach = 0.2f, Tilt = -5, Squash = 0.1f },
                new AttackPose { Weapon = -60, Reach = 0.45f, Round = 0.8f, Tilt = 4, Squash = 0.12f, Push = 0.15f },
                new AttackPose { Weapon = -52, Reach = 0.4f, Round = 1f, Tilt = 6, Squash = 0.1f, Push = 0.15f }));
            Add(MoveId.DashAttack, Do(Slash.Down,
                new AttackPose { Weapon = 40, Reach = 0.4f, Tilt = 6, Hop = 0.12f },
                new AttackPose { Weapon = 80, Reach = 0.3f, Tilt = 12, Push = 0.15f, Hop = 0.12f },
                new AttackPose { Weapon = 94, Reach = 0.25f, Curl = 12, Tilt = 12, Push = 0.15f }));
            Add(MoveId.Air1, over);
            Add(MoveId.Air2, under);
            Add(MoveId.Air3, Do(Slash.Cross,
                new AttackPose { Weapon = -45, Reach = 0.3f, Curl = -35, Tilt = -16 },
                new AttackPose { Weapon = 82, Reach = 0.5f, Curl = 5, Tilt = 12, Push = 0.35f },
                new AttackPose { Weapon = 108, Reach = 0.4f, Curl = 15, Tilt = 22, Push = 0.35f }));
            Add(MoveId.Dive, Hold(Slash.Down, new AttackPose { Weapon = 100, Reach = 0.45f, Curl = 10, Tilt = 30 }));
            Add(MoveId.Spin, Hold(Slash.Down, new AttackPose { Weapon = -45, Reach = 0.6f }));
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
            Add(MoveId.Spin, Hold(Slash.Down, new AttackPose { Squash = 0.05f, Kick = -35 }));
        }
    }
}
