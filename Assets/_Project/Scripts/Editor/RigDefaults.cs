using System;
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

        public static PuppetRig Enemy(EnemyKind kind, Texture2D body)
        {
            var r = ScriptableObject.CreateInstance<PuppetRig>();
            r.texture = body;
            switch (kind)
            {
                case EnemyKind.Grunt:
                case EnemyKind.Dummy:
                    r.artFacesLeft = false; r.artHeight = 1.4f; r.lift = 0.4f; r.style = MoveStyle.Runner;
                    r.limbs = new[]
                    {
                        Leg(0.24f, 0.62f, 0.3f, 0.62f, 0.09f, 0.24f, 0f, false), Leg(-0.2f, 0.62f, -0.2f, 0.62f, 0.09f, 0.24f, 0.5f, true),
                        Arm(-0.56f, 1.05f, -0.8f, 0.75f, 0.68f, 0.085f, 0.32f, 0.5f, false, LimbEnd.Fist), Arm(0.52f, 1.0f, 0.95f, 0.98f, 0.6f, 0.085f, 0.3f, 0f, true, LimbEnd.Fist)
                    };
                    if (kind == EnemyKind.Dummy)
                    {
                        r.tint = new Color(0.86f, 0.95f, 0.78f);
                        r.limbs = new[] { r.limbs[0], r.limbs[1] };
                    }
                    break;
                case EnemyKind.Brute:
                    r.artFacesLeft = true; r.artHeight = 2.15f; r.lift = 0.45f; r.style = MoveStyle.Hopper;
                    r.limbs = new[] { Leg(0.4f, 0.75f, 0.5f, 0.78f, 0.17f, 0.4f, 0f, false), Leg(-0.4f, 0.75f, -0.35f, 0.78f, 0.17f, 0.4f, 0.5f, true) };
                    break;
                default:
                    r.artFacesLeft = true; r.artHeight = 2.9f; r.lift = 0.6f; r.style = MoveStyle.Brawler;
                    r.limbs = new[]
                    {
                        Leg(0.5f, 0.95f, 0.8f, 1.05f, 0.15f, 0.36f, 0f, false), Leg(-0.5f, 0.95f, -0.75f, 1.05f, 0.15f, 0.36f, 0.5f, true),
                        Arm(1.12f, 1.8f, 1.85f, 1.3f, 1.15f, 0.15f, 0.72f, 0f, true, LimbEnd.Claw), Arm(-1.12f, 1.8f, -1.85f, 1.3f, 1.15f, 0.15f, 0.72f, 0.5f, false, LimbEnd.Claw)
                    };
                    break;
            }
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

        private static Limb Leg(float x, float y, float footX, float length, float width, float foot, float phase, bool far) => new Limb
        { leg = true, far = far, anchor = new Vector2(x, y), rest = new Vector2(footX, foot * 0.94f), length = length, width = width, endSize = foot, phase = phase, end = LimbEnd.Foot };

        private static Limb Arm(float x, float y, float handX, float handY, float length, float width, float hand, float phase, bool far, LimbEnd end) => new Limb
        { far = far, anchor = new Vector2(x, y), rest = new Vector2(handX, handY), length = length, width = width, endSize = hand, phase = phase, end = end };
    }
}
