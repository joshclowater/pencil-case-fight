using System;
using System.Linq;
using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.EditorTools
{
    /// <summary>
    /// Starting joints for each drawing, in pixels from its top left. After setup they live in Config/Rigs, where
    /// they can be adjusted in the Inspector.
    /// </summary>
    public static class RigDefaults
    {
        public static PuppetRig Hero(int index, Texture2D art, Texture2D blink, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            var r = ScriptableObject.CreateInstance<PuppetRig>();
            r.texture = art; r.blink = blink; r.artFacesLeft = true; r.style = MoveStyle.Hero;
            switch (index)
            {
                case 0: Dragon(r, picture, sprite); break;
                case 1: Unicorn(r, picture, sprite); break;
                case 2: Potato(r, picture); break;
                default: Kiwi(r, picture, sprite); break;
            }
            return r;
        }

        // The parts are cut out of the drawings by Tools/Art/cut_parts.py. They are listed from back to front.

        private static void Dragon(PuppetRig r, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            Texture2D Pic(string name) => picture("Characters/SunflowerDragon" + name);
            r.texture = Pic("Body");
            r.attackStyle = AttackStyle.Claws; r.swing = sprite("Effects/ClawSwing"); r.swingInFront = true;
            r.sparks = new[] { new Color(1f, 0.85f, 0.25f), new Color(1f, 0.6f, 0.15f) };
            r.parts = new[]
            {
                Behind("Tail", Pic("Tail"), Box("Tail", BoneRole.Tail, 396, 530, 374, 80, 640, 601), Box("Flower", BoneRole.TailTip, 574, 306, 374, 80, 640, 601).On(0))
                    .Along(396, 530, 450, 528, 510, 508, 556, 468, 582, 420, 588, 365, 574, 306),
                Behind("Wing", Pic("Wing"), Box("Wing", BoneRole.Wing, 326, 362, 300, 234, 514, 412).Gain(0.6f)),
                Behind("Far claw", Pic("FarClaw"), Box("Far front leg", BoneRole.Leg, 126, 440, 26, 408, 174, 641).At(0.5f).Gain(0.6f), Box("Far elbow", BoneRole.Leg, 120, 484, 26, 408, 174, 641).On(0).Gain(0f))
                    .Along(126, 440, 120, 484, 112, 520).Weapon(Pic("FarClawOut"), true),
                Front("Back leg", Pic("BackLeg"), Box("Back leg", BoneRole.Leg, 385, 472, 298, 428, 444, 601).At(0.5f).Gain(0.6f)),
                Front("Near claw", Pic("NearClaw"), Box("Near front leg", BoneRole.Leg, 264, 452, 154, 438, 314, 641).Gain(0.6f), Box("Near elbow", BoneRole.Leg, 258, 490, 154, 438, 314, 641).On(0).Gain(0f))
                    .Along(264, 452, 258, 490, 250, 528).Weapon(Pic("NearClawOut"), false)
            };
            r.artHeight = 2.1f; r.headStrike = 17; r.limbStrike = 34; r.tailStrike = 27; r.legSwing = 28;
            r.bones = new[]
            {
                B("Head", BoneRole.Head, 205, 335, 70, 0, 340, 0, 0, 440, 0, 440, 240, 352, 304, 322, 340, 300, 356, 215, 360, 180, 300, 120, 360, 60, 345)
            };
        }

        private static void Unicorn(PuppetRig r, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            Texture2D Pic(string name) => picture("Characters/Unicorny" + name);
            r.texture = Pic("Body");
            r.attackStyle = AttackStyle.Horn; r.swing = sprite("Effects/HornSwing"); r.thrust = sprite("Effects/HornThrust");
            r.sparks = new[] { new Color(0.98f, 0.5f, 0.55f), new Color(1f, 0.85f, 0.35f), new Color(0.45f, 0.7f, 1f) };
            r.parts = new[]
            {
                Behind("Tail", Pic("Tail"), Box("Tail", BoneRole.Tail, 424, 322, 408, 214, 640, 524), Box("Tail tip", BoneRole.TailTip, 572, 436, 408, 214, 640, 524).On(0))
                    .Along(424, 322, 470, 326, 514, 352, 546, 396, 572, 436),
                Behind("Far front leg", Pic("FarFrontLeg"), Box("Far front leg", BoneRole.Leg, 158, 398, 66, 360, 218, 548).At(0.5f)),
                Behind("Far back leg", Pic("FarBackLeg"), Box("Far back leg", BoneRole.Leg, 361, 436, 308, 406, 404, 548)),
                Front("Near back leg", Pic("NearBackLeg"), Box("Near back leg", BoneRole.Leg, 428, 424, 344, 396, 500, 556).At(0.5f)),
                Front("Near front leg", Pic("NearFrontLeg"), Box("Near front leg", BoneRole.Leg, 258, 426, 178, 396, 314, 556))
            };
            r.artHeight = 1.95f; r.headStrike = 21; r.limbStrike = 44; r.tailStrike = 24; r.legSwing = 28;
            r.bones = new[]
            {
                B("Head", BoneRole.Head, 235, 345, 80, 0, 330, 0, 220, 0, 110, 0, 0, 150, 0, 300, 0, 440, 60, 440, 245, 402, 264, 385, 335, 260, 340, 160, 330),
                B("Horn", BoneRole.Horn, 122, 128, 16, 40, 0, 72, 0, 162, 92, 150, 112, 98, 142, 82, 110).On(0)
            };
        }

        private static void Potato(PuppetRig r, Func<string, Texture2D> picture)
        {
            Texture2D Pic(string name) => picture("Characters/Potato" + name);
            r.texture = Pic("Body");
            r.attackStyle = AttackStyle.Bump;
            r.parts = new[]
            {
                Behind("Far front leg", Pic("FarFrontLeg"), Box("Far front leg", BoneRole.Leg, 125, 374, 44, 324, 188, 466).At(0.5f)),
                Behind("Far back leg", Pic("FarBackLeg"), Box("Far back leg", BoneRole.Leg, 422, 392, 360, 348, 480, 466)),
                Front("Near back leg", Pic("NearBackLeg"), Box("Near back leg", BoneRole.Leg, 540, 364, 474, 310, 622, 477).At(0.5f)),
                Front("Near front leg", Pic("NearFrontLeg"), Box("Near front leg", BoneRole.Leg, 264, 374, 172, 348, 326, 477))
            };
            r.artHeight = 1.6f; r.headStrike = 26; r.limbStrike = 50; r.tailStrike = 0; r.legSwing = 30;
            r.bones = new[] { B("Front half", BoneRole.Front, 340, 300, 260, 0, 440, 0, 0, 380, 0, 380, 440) };
        }

        private static void Kiwi(PuppetRig r, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            Texture2D Pic(string name) => picture("Characters/FireIceKiwi" + name);
            r.texture = Pic("Body");
            r.attackStyle = AttackStyle.Tail; r.swing = sprite("Effects/TailSwing"); r.swingAhead = 0.6f;
            r.sparks = new[] { new Color(1f, 0.5f, 0.25f), new Color(0.5f, 0.78f, 1f) };
            r.parts = new[]
            {
                Behind("Tail", Pic("Tail"), Box("Tail", BoneRole.Tail, 350, 444, 330, 0, 640, 502), Box("Flame", BoneRole.TailTip, 508, 290, 330, 0, 640, 502).On(0))
                    .Along(350, 444, 400, 443, 448, 428, 484, 394, 503, 346, 508, 290).Weapon(null, false),
                Behind("Front foot", Pic("FrontFoot"), Box("Front foot", BoneRole.Leg, 152, 474, 84, 430, 218, 549)),
                Behind("Back foot", Pic("BackFoot"), Box("Back foot", BoneRole.Leg, 297, 474, 232, 430, 366, 549).At(0.5f))
            };
            r.artHeight = 1.95f; r.headStrike = 20; r.limbStrike = 40; r.tailStrike = 60; r.legSwing = 32;
            r.bones = new[]
            {
                B("Front arm", BoneRole.Arm, 95, 345, 40, 0, 370, 0, 285, 60, 285, 112, 345, 90, 375).Gain(0.6f),
                B("Back arm", BoneRole.Arm, 365, 355, 40, 352, 372, 355, 340, 420, 296, 470, 320, 460, 372, 385, 400).At(0.5f).Gain(0.6f)
            };
        }

        /// <summary>Whose pictures an enemy uses. The training dummy is a grunt in another colour.</summary>
        private static string EnemyArt(EnemyKind kind) => "Characters/" + (kind == EnemyKind.Dummy ? EnemyKind.Grunt : kind);

        /// <summary>
        /// Cut out of the drawings by Tools/Art/cut_enemies.py. Heights follow the bodies in DefaultContent. They look straight
        /// at the viewer, so which way they "face" is the side they attack on: chalk, meatball and clipboard to the left, ruler, sock and scoop
        /// to the right.
        /// </summary>
        public static PuppetRig Enemy(EnemyKind kind, Func<string, Texture2D> picture)
        {
            var r = ScriptableObject.CreateInstance<PuppetRig>(); var art = EnemyArt(kind);
            r.texture = picture(art + "Body"); r.blink = picture(art + "Blink"); r.artFacesLeft = true; r.legSwing = 30f;
            Texture2D Pic(string part) => picture(art + part);
            Part[] Legs(string a, string b, float ax, float bx, float hip, float top, float x0, float x1, float x2, float x3, float floor) => new[]
            {
                Behind("Leg A", Pic(a), Box("Leg A", BoneRole.Leg, ax, hip, x0, top, x1, floor)),
                Behind("Leg B", Pic(b), Box("Leg B", BoneRole.Leg, bx, hip, x2, top, x3, floor).At(0.5f))
            };
            switch (kind)
            {
                case EnemyKind.Grunt:
                case EnemyKind.Dummy:
                    r.artHeight = 1.72f; r.style = MoveStyle.Runner;
                    r.parts = Legs("LegA", "LegB", 256, 448, 556, 536, 185, 290, 420, 525, 680);
                    if (kind == EnemyKind.Dummy) r.tint = new Color(0.86f, 0.95f, 0.78f);
                    break;
                case EnemyKind.Brute:
                    r.artFacesLeft = false; r.artHeight = 2.53f; r.style = MoveStyle.Hopper; r.legSwing = 26f;
                    r.parts = Legs("LegA", "LegB", 281, 538, 650, 620, 160, 345, 480, 655, 800);
                    break;
                case EnemyKind.Hopper:
                    r.artHeight = 1.48f; r.style = MoveStyle.Runner;
                    r.parts = Legs("LegA", "LegB", 238, 536, 526, 495, 85, 270, 500, 695, 680);
                    break;
                case EnemyKind.Tosser:
                    // The arm comes from behind the body, so its shoulder can slide up when it winds up over the hat.
                    r.artHeight = 2.22f; r.shift = 0.17f; r.style = MoveStyle.Runner; r.legSwing = 22f;
                    var arm = Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 205, 456, 0, 200, 232, 500));
                    arm.striking = Pic("ArmEmpty");
                    r.parts = new[] { arm }.Concat(Legs("LegA", "LegB", 286, 452, 655, 625, 185, 330, 410, 540, 800))
                        .Append(Front("Hat", Pic("Hat"), Box("Hat", BoneRole.Hat, 398, 172, 288, 0, 518, 186))).ToArray();
                    break;
                case EnemyKind.Dasher:
                    // Legs, board and wheels are one piece that turns at the hips, so it stays under the body however far that leans.
                    r.artHeight = 2.03f; r.style = MoveStyle.Skater;
                    r.parts = new[] { Behind("Board", Pic("Board"), Box("Board", BoneRole.Board, 352, 592, 90, 530, 610, 780)) };
                    break;
                case EnemyKind.Captain:
                    r.artFacesLeft = false; r.artHeight = 3.02f; r.shift = 0.13f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    var ruler = Front("Ruler", Pic("Ruler"), Box("Ruler", BoneRole.Held, 858, 520, 690, 180, 984, 710));
                    ruler.hub = new Vector2(640, 520);
                    r.parts = new[]
                        {
                            Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 190, 508, 0, 395, 250, 640)),
                            Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 640, 520, 535, 455, 885, 585))
                        }.Concat(Legs("FootA", "FootB", 310, 600, 690, 655, 180, 400, 510, 740, 840))
                        .Append(Front("Crown", Pic("Crown"), Box("Crown", BoneRole.Hat, 412, 205, 190, 0, 605, 260))).Append(ruler).ToArray();
                    break;
                case EnemyKind.Swooper:
                    // Its paper body is what can be hit. The feet dangle below that. It flies to the left, so they trail behind it.
                    r.artHeight = 1.25f; r.lift = -0.22f; r.style = MoveStyle.Runner;
                    r.parts = new[]
                        {
                            Behind("Wing A", Pic("WingA"), Box("Wing A", BoneRole.Wing, 292, 250, 0, 100, 340, 350)),
                            Behind("Wing B", Pic("WingB"), Box("Wing B", BoneRole.Wing, 688, 232, 630, 50, 998, 320))
                        }.Concat(Legs("FootA", "FootB", 420, 592, 436, 400, 400, 490, 570, 668, 560)).ToArray();
                    break;
                case EnemyKind.MagnetImp:
                    // Its two poles are its legs. They bend as part of the body, because a cut across the silver would show.
                    r.artFacesLeft = false; r.artHeight = 1.74f; r.style = MoveStyle.Brawler; r.legSwing = 17f;
                    r.bones = new[]
                    {
                        B("Leg A", BoneRole.Leg, 232, 440, 150, 84, 352, 372, 352, 372, 700, 84, 700),
                        B("Leg B", BoneRole.Leg, 614, 440, 150, 474, 352, 764, 352, 764, 700, 474, 700).At(0.5f)
                    };
                    r.parts = new[]
                    {
                        Behind("Arm A", Pic("ArmA"), Box("Arm A", BoneRole.Hand, 124, 376, 0, 320, 190, 520)),
                        Behind("Arm B", Pic("ArmB"), Box("Arm B", BoneRole.Reach, 722, 372, 650, 320, 842, 520))
                    };
                    break;
                case EnemyKind.LockerTroll:
                    // Built like the captain. Its sneaker stands in the bag, so the front of the opening lies over it once more.
                    r.artFacesLeft = false; r.artHeight = 3.14f; r.shift = 0.13f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    var sock = Front("Sock", Pic("Sock"), Box("Sock", BoneRole.Held, 828, 390, 640, 40, 926, 560));
                    sock.hub = new Vector2(652, 486);
                    r.parts = new[]
                        {
                            Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 170, 514, 0, 430, 250, 680)),
                            Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 652, 486, 610, 350, 870, 550))
                        }.Concat(Legs("FootA", "FootB", 298, 560, 742, 690, 150, 362, 500, 700, 880))
                        .Concat(new[]
                        {
                            Front("Sneaker", Pic("Sneaker"), Box("Sneaker", BoneRole.Hat, 408, 236, 280, 0, 550, 290)),
                            Front("Rim", Pic("Rim"), Box("Rim", BoneRole.Still, 416, 240, 225, 160, 600, 296)), sock
                        }).ToArray();
                    break;
                case EnemyKind.HallMonitor:
                    // Arms and clipboard are in front of all the scribbles.
                    r.artHeight = 3.54f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    var clipboard = Front("Clipboard", Pic("Clipboard"), Box("Clipboard", BoneRole.Held, 52, 306, 0, 74, 272, 408));
                    clipboard.hub = new Vector2(156, 470);
                    r.parts = Legs("LegA", "LegB", 332, 620, 764, 680, 215, 392, 566, 740, 900).Concat(new[]
                    {
                        Front("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 156, 470, 10, 310, 210, 530)), clipboard,
                        Front("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 798, 500, 755, 445, 930, 700))
                    }).ToArray();
                    break;
                case EnemyKind.TaterTot:
                    r.artHeight = 1.75f; r.style = MoveStyle.Runner;
                    r.parts = new[]
                        {
                            Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 486, 345, 470, 275, 680, 515)),
                            Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 192, 312, 10, 245, 230, 455))
                        }.Concat(Legs("LegA", "LegB", 239, 447, 517, 445, 115, 280, 380, 535, 680)).ToArray();
                    break;
                case EnemyKind.SpaghettiSlinger:
                    // Its arm comes from behind the tangle, like the tosser's. The hat is heavy and sits on one side.
                    r.artHeight = 2.2f; r.shift = 0.11f; r.style = MoveStyle.Runner; r.legSwing = 22f;
                    var fling = Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 270, 472, 0, 90, 400, 520));
                    fling.striking = Pic("ArmEmpty");
                    r.parts = new[] { Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 560, 475, 500, 430, 796, 685)), fling }
                        .Concat(Legs("LegA", "LegB", 350, 520, 612, 555, 220, 395, 475, 650, 808))
                        .Append(Front("Hat", Pic("Hat"), Box("Hat", BoneRole.Hat, 510, 248, 365, 0, 695, 275))).ToArray();
                    break;
                case EnemyKind.BaronBrainfreeze:
                    // Built like the captain, with the crown and the cherry as one hat.
                    r.artFacesLeft = false; r.artHeight = 3.35f; r.shift = 0.09f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    var scoop = Front("Scoop", Pic("Scoop"), Box("Scoop", BoneRole.Held, 733, 444, 600, 100, 845, 570));
                    scoop.hub = new Vector2(606, 540);
                    r.parts = new[]
                        {
                            Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 196, 562, 0, 500, 245, 725)),
                            Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 606, 540, 560, 400, 780, 600))
                        }.Concat(Legs("LegA", "LegB", 287, 512, 765, 720, 180, 340, 460, 620, 900))
                        .Append(Front("Hat", Pic("Hat"), Box("Hat", BoneRole.Hat, 398, 200, 262, 0, 500, 215))).Append(scoop).ToArray();
                    break;
                case EnemyKind.KingMegaMelt:
                    // Both arms come from behind the stack. The olive is his hat, and its stick slides out of the bun when it jumps.
                    r.artFacesLeft = false; r.artHeight = 4.1f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    r.parts = new[]
                        {
                            Behind("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 190, 508, 0, 450, 235, 690)),
                            Behind("Arm", Pic("Arm"), Box("Arm", BoneRole.Reach, 703, 508, 660, 450, 893, 690))
                        }.Concat(Legs("LegA", "LegB", 314, 581, 760, 715, 200, 365, 530, 695, 900))
                        .Append(Front("Olive", Pic("Olive"), Box("Olive", BoneRole.Hat, 450, 198, 395, 0, 538, 212))).ToArray();
                    break;
                default:
                    r.artHeight = 3.54f; r.style = MoveStyle.Brawler; r.legSwing = 24f;
                    r.bones = new[]
                    {
                        B("Left ear", BoneRole.Ear, 218, 168, 70, 134, 200, 134, 90, 146, 30, 170, 0, 205, 0, 262, 44, 304, 82, 272, 128, 222, 190, 168, 226),
                        B("Right ear", BoneRole.Ear, 682, 160, 70, 762, 200, 764, 90, 756, 30, 736, 0, 700, 0, 640, 44, 596, 82, 630, 122, 682, 180, 736, 222)
                    };
                    r.parts = Legs("LegA", "LegB", 310, 597, 729, 688, 178, 390, 528, 738, 900);
                    break;
            }
            return r;
        }

        /// <summary>The Scribble Wizard. Every part of him is a picture of its own, so that he can be coloured in piece by piece later.</summary>
        public static PuppetRig Wizard(Func<string, Texture2D> picture)
        {
            var r = ScriptableObject.CreateInstance<PuppetRig>(); Texture2D Pic(string part) => picture("Characters/Wizard" + part);
            r.texture = Pic("Body"); r.blink = Pic("Blink"); r.artFacesLeft = false; r.artHeight = 2.9f; r.style = MoveStyle.Runner; r.legSwing = 34f;
            r.parts = new[]
            {
                Behind("Leg A", Pic("LegA"), Box("Leg A", BoneRole.Leg, 190, 792, 120, 740, 214, 900)),
                Behind("Leg B", Pic("LegB"), Box("Leg B", BoneRole.Leg, 375, 794, 350, 740, 440, 900).At(0.5f)),
                Front("Brows", Pic("Brows"), Box("Brows", BoneRole.Brow, 281, 370, 140, 320, 420, 410)),
                Front("Hat", Pic("Hat"), Box("Hat", BoneRole.Hat, 285, 300, 0, 0, 560, 372)),
                Front("Hand", Pic("Hand"), Box("Hand", BoneRole.Hand, 168, 566, 20, 516, 204, 716)),
                Front("Staff", Pic("Staff"), Box("Staff", BoneRole.Reach, 398, 566, 360, 368, 641, 744))
            };
            return r;
        }

        /// <summary>The little cat from the notebook.</summary>
        public static PuppetRig Doodle(Func<string, Texture2D> picture)
        {
            var r = ScriptableObject.CreateInstance<PuppetRig>();
            r.texture = picture("Characters/DoodleBody"); r.blink = picture("Characters/DoodleBlink"); r.artFacesLeft = true; r.artHeight = 2.05f; r.lift = -0.09f; r.style = MoveStyle.Hero; r.legSwing = 24f;
            r.bones = new[]
            {
                B("Tail", BoneRole.Tail, 455, 290, 50, 436, 290, 430, 200, 440, 105, 470, 100, 520, 180, 500, 270, 474, 300),
                B("Front leg", BoneRole.Leg, 172, 372, 40, 125, 360, 205, 360, 205, 420, 185, 480, 125, 480),
                B("Middle leg", BoneRole.Leg, 262, 380, 40, 216, 370, 300, 370, 300, 420, 280, 495, 216, 495).At(0.5f),
                B("Back leg", BoneRole.Leg, 370, 395, 34, 330, 385, 400, 385, 400, 420, 385, 480, 330, 480).At(0.25f),
                B("Last leg", BoneRole.Leg, 440, 380, 40, 402, 370, 480, 350, 480, 485, 420, 485, 402, 430).At(0.75f),
                B("Head", BoneRole.Head, 250, 290, 70, 0, 60, 320, 60, 330, 240, 300, 300, 200, 330, 60, 320, 0, 280)
            };
            return r;
        }

        private static Bone B(string name, BoneRole role, float px, float py, float soft, params float[] outline)
        {
            var area = new Vector2[outline.Length / 2];
            for (var i = 0; i < area.Length; i++) area[i] = new Vector2(outline[i * 2], outline[i * 2 + 1]);
            return new Bone { name = name, role = role, pivot = new Vector2(px, py), soft = soft, area = area };
        }

        /// <summary>A joint for a separate part, which only needs a box around its picture.</summary>
        private static Bone Box(string name, BoneRole role, float px, float py, float x0, float y0, float x1, float y1) => B(name, role, px, py, 1, x0, y0, x1, y0, x1, y1, x0, y1);

        private static Part Behind(string name, Texture2D texture, params Bone[] bones) => new Part { name = name, texture = texture, behind = true, bones = bones };
        private static Part Front(string name, Texture2D texture, params Bone[] bones) => new Part { name = name, texture = texture, bones = bones };

        private static Part Along(this Part p, params float[] marks)
        {
            p.line = new Vector2[marks.Length / 2];
            for (var i = 0; i < p.line.Length; i++) p.line[i] = new Vector2(marks[i * 2], marks[i * 2 + 1]);
            return p;
        }

        private static Part Weapon(this Part p, Texture2D striking, bool off) { p.weapon = true; p.striking = striking; p.off = off; return p; }

        private static Bone Gain(this Bone b, float gain) { b.gain = gain; return b; }
        private static Bone On(this Bone b, int parent) { b.parent = parent; return b; }
        private static Bone At(this Bone b, float phase) { b.phase = phase; return b; }
    }
}
