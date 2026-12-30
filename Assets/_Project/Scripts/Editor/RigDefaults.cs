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
                case 1: Unicorn(r, sprite); break;
                case 2: Potato(r); break;
                default: Kiwi(r, picture, sprite); break;
            }
            return r;
        }

        private static void Dragon(PuppetRig r, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            r.texture = picture("Characters/SunflowerDragonBody"); // The front legs are separate, so they can swipe.
            r.attackStyle = AttackStyle.Claws; r.swing = sprite("Effects/ClawSwing"); r.swingInFront = true;
            r.sparks = new[] { new Color(1f, 0.85f, 0.25f), new Color(1f, 0.6f, 0.15f) };
            r.parts = new[]
            {
                P("Far claw", picture("Characters/SunflowerDragonFarClaw"), true, 0f, B("Far front leg", BoneRole.Leg, 128, 462, 1, 30, 420, 170, 420, 170, 601, 30, 601).At(0.5f).Gain(0.6f)),
                P("Near claw", picture("Characters/SunflowerDragonNearClaw"), false, 0f, B("Near front leg", BoneRole.Leg, 262, 472, 1, 160, 440, 312, 440, 312, 601, 160, 601).Gain(0.6f))
            };
            r.parts[0].off = true;
            r.parts[0].striking = picture("Characters/SunflowerDragonFarClawOut"); r.parts[1].striking = picture("Characters/SunflowerDragonNearClawOut");
            r.artHeight = 2.1f; r.headStrike = 17; r.limbStrike = 34; r.tailStrike = 27; r.legSwing = 28;
            r.bones = new[]
            {
                B("Wing", BoneRole.Wing, 322, 352, 45, 318, 372, 340, 270, 380, 248, 440, 280, 500, 392, 400, 392).Gain(0.45f),
                B("Tail", BoneRole.Tail, 440, 525, 80, 432, 580, 428, 470, 400, 430, 400, 395, 500, 395, 500, 330, 440, 330, 420, 100, 640, 100, 640, 580),
                B("Flower", BoneRole.TailTip, 575, 320, 60, 420, 330, 420, 100, 640, 100, 640, 330).On(1),
                B("Back leg", BoneRole.Leg, 375, 470, 60, 305, 601, 318, 470, 350, 430, 420, 460, 436, 601).At(0.5f).Gain(0.6f),
                B("Head", BoneRole.Head, 205, 335, 70, 0, 340, 0, 120, 130, 0, 340, 0, 385, 150, 335, 250, 330, 355, 215, 355, 180, 300, 120, 360, 60, 345)
            };
        }

        private static void Unicorn(PuppetRig r, Func<string, Sprite> sprite)
        {
            r.attackStyle = AttackStyle.Horn; r.swing = sprite("Effects/HornSwing"); r.thrust = sprite("Effects/HornThrust");
            r.sparks = new[] { new Color(0.98f, 0.5f, 0.55f), new Color(1f, 0.85f, 0.35f), new Color(0.45f, 0.7f, 1f) };
            r.artHeight = 1.95f; r.headStrike = 21; r.limbStrike = 44; r.tailStrike = 24; r.legSwing = 28;
            r.bones = new[]
            {
                B("Tail", BoneRole.Tail, 448, 318, 60, 440, 330, 455, 235, 640, 235, 640, 500, 520, 500, 470, 400),
                B("Far front leg", BoneRole.Leg, 145, 405, 40, 75, 530, 80, 470, 130, 395, 190, 430, 170, 530).At(0.5f),
                B("Far back leg", BoneRole.Leg, 360, 440, 34, 322, 530, 325, 455, 345, 430, 388, 450, 392, 530),
                B("Near front leg", BoneRole.Leg, 255, 425, 44, 192, 556, 205, 410, 298, 410, 292, 556),
                B("Near back leg", BoneRole.Leg, 430, 420, 46, 392, 556, 372, 440, 365, 405, 455, 405, 490, 556).At(0.5f),
                B("Head", BoneRole.Head, 235, 345, 80, 0, 330, 0, 220, 0, 110, 0, 0, 150, 0, 300, 0, 434, 60, 434, 245, 402, 264, 385, 335, 260, 340, 160, 330),
                B("Horn", BoneRole.Horn, 122, 128, 16, 40, 0, 72, 0, 162, 92, 150, 112, 98, 142, 82, 110).On(5)
            };
        }

        private static void Potato(PuppetRig r)
        {
            r.attackStyle = AttackStyle.Bump;
            r.artHeight = 1.6f; r.headStrike = 26; r.limbStrike = 50; r.tailStrike = 0; r.legSwing = 30;
            r.bones = new[]
            {
                B("Far front leg", BoneRole.Leg, 125, 372, 34, 55, 455, 65, 385, 105, 355, 170, 385, 165, 455).At(0.5f),
                B("Far back leg", BoneRole.Leg, 425, 398, 26, 372, 455, 378, 402, 472, 396, 470, 455),
                B("Near front leg", BoneRole.Leg, 262, 380, 44, 188, 477, 212, 365, 312, 365, 305, 477),
                B("Near back leg", BoneRole.Leg, 540, 372, 44, 486, 477, 482, 365, 585, 355, 600, 477).At(0.5f),
                B("Front half", BoneRole.Front, 340, 300, 260, 0, 380, 0, 0, 380, 0, 380, 372)
            };
        }

        private static void Kiwi(PuppetRig r, Func<string, Texture2D> picture, Func<string, Sprite> sprite)
        {
            r.texture = picture("Characters/FireIceKiwiBody"); // The tail is separate, so it can swing right round.
            r.attackStyle = AttackStyle.Tail; r.swing = sprite("Effects/TailSwing");
            r.sparks = new[] { new Color(1f, 0.5f, 0.25f), new Color(0.5f, 0.78f, 1f) };
            r.parts = new[]
            {
                P("Tail", picture("Characters/FireIceKiwiTail"), true, -150f,
                    B("Tail", BoneRole.Tail, 358, 444, 1, 318, 0, 640, 0, 640, 490, 318, 490),
                    B("Bend", BoneRole.TailTip, 455, 420, 90, 455, 500, 400, 360, 380, 0, 640, 0, 640, 440).On(0).Gain(0.5f),
                    B("Flame", BoneRole.TailTip, 503, 292, 50, 400, 292, 400, 0, 640, 0, 640, 292).On(1).Gain(0.7f))
            };
            r.parts[0].tuck = new Vector2(-110f, 70f);
            r.artHeight = 1.95f; r.headStrike = 20; r.limbStrike = 40; r.tailStrike = 60; r.legSwing = 32;
            r.bones = new[]
            {
                B("Front arm", BoneRole.Arm, 95, 345, 40, 0, 370, 0, 285, 60, 285, 112, 345, 90, 375).Gain(0.6f),
                B("Back arm", BoneRole.Arm, 365, 355, 40, 352, 372, 355, 340, 420, 300, 458, 320, 440, 368, 385, 395).At(0.5f).Gain(0.6f),
                B("Front foot", BoneRole.Leg, 160, 480, 30, 92, 549, 105, 478, 200, 474, 214, 549),
                B("Back foot", BoneRole.Leg, 292, 480, 30, 238, 549, 250, 474, 345, 478, 356, 549).At(0.5f)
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

        private static Part P(string name, Texture2D texture, bool behind, float across, params Bone[] bones) => new Part
        { name = name, texture = texture, behind = behind, across = across, bones = bones };

        private static Bone Gain(this Bone b, float gain) { b.gain = gain; return b; }
        private static Bone On(this Bone b, int parent) { b.parent = parent; return b; }
        private static Bone At(this Bone b, float phase) { b.phase = phase; return b; }

        private static Limb Leg(float x, float y, float footX, float length, float width, float foot, float phase, bool far) => new Limb
        { leg = true, far = far, anchor = new Vector2(x, y), rest = new Vector2(footX, foot * 0.94f), length = length, width = width, endSize = foot, phase = phase, end = LimbEnd.Foot };

        private static Limb Arm(float x, float y, float handX, float handY, float length, float width, float hand, float phase, bool far, LimbEnd end) => new Limb
        { far = far, anchor = new Vector2(x, y), rest = new Vector2(handX, handY), length = length, width = width, endSize = hand, phase = phase, end = end };
    }
}
