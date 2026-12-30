using System;
using UnityEngine;

namespace PencilCase.Game.Config
{
    public enum BoneRole { Leg, Head, Tail, TailTip, Wing, Arm, Front, Horn }

    /// <summary>A joint inside a single drawing. The area around it bends; the crayon texture is never cut.</summary>
    [Serializable]
    public sealed class Bone
    {
        public string name;
        public BoneRole role;
        [Tooltip("Index of the bone this one hangs from, or -1 for the body.")] public int parent = -1;
        [Tooltip("Joint position in pixels from the top left of the picture.")] public Vector2 pivot;
        [Tooltip("Outline of the part that moves, in the same pixels.")] public Vector2[] area;
        [Tooltip("How gradually the joint bends, in pixels.")] public float soft = 40f;
        [Tooltip("Where in the walk cycle this limb is, 0 to 1.")] public float phase;
        public float gain = 1f;
    }

    public enum LimbEnd { Foot, Fist, Claw }

    /// <summary>An inked arm or leg drawn in code. Positions are in world units: X forward, Y up from the ground.</summary>
    [Serializable]
    public sealed class Limb
    {
        public bool leg, far;
        public Vector2 anchor;
        public Vector2 rest;
        public float length = 0.8f, width = 0.1f, endSize = 0.35f, phase;
        public LimbEnd end;
    }

    /// <summary>What a hero fights with. The moves themselves are in AttackMoves. Simple is a plain lean, for enemies.</summary>
    public enum AttackStyle { Simple, Claws, Horn, Tail, Bump }

    /// <summary>
    /// A piece of the drawing on its own layer, so it can swing all the way round without tearing the picture. Uses the
    /// same canvas and pixel positions as the main picture. Its first bone moves the whole piece.
    /// </summary>
    [Serializable]
    public sealed class Part
    {
        public string name;
        public Texture2D texture;
        [Tooltip("Optional. Shown while this piece is striking, such as a paw with its claws out.")] public Texture2D striking;
        [Tooltip("Drawn behind the body.")] public bool behind;
        [Tooltip("The second weapon, such as the far claw.")] public bool off;
        [Tooltip("How far it slides, in pixels, when it swings round in front of the body.")] public float across;
        [Tooltip("Where its root moves, in pixels right and up, as it comes over the top. Keeps the cut end hidden behind the body.")] public Vector2 tuck;
        public Bone[] bones = new Bone[0];
    }

    public enum MoveStyle { Hero, Runner, Hopper, Brawler }

    /// <summary>How one character is drawn and moves. Pure looks: nothing in here changes the rules.</summary>
    [CreateAssetMenu(menuName = "Pencil Case/Puppet Rig")]
    public sealed class PuppetRig : ScriptableObject
    {
        public Texture2D texture;
        [Tooltip("Optional. Same picture with the eyes closed.")] public Texture2D blink;
        public bool artFacesLeft = true;
        [Tooltip("Height of the picture in world units.")] public float artHeight = 2f;
        [Tooltip("Height of the picture's bottom edge above the ground.")] public float lift;
        public Color tint = Color.white;
        public MoveStyle style;
        public Bone[] bones = new Bone[0];
        public Limb[] limbs = new Limb[0];
        public Part[] parts = new Part[0];

        [Header("Attacks")]
        public AttackStyle attackStyle;
        [Tooltip("Optional. The streak behind this character's swings, pointing right.")] public Sprite swing;
        [Tooltip("Draws the streak over the character, for thin marks that do not hide its face.")] public bool swingInFront;
        [Tooltip("Optional. The streak behind a straight stab.")] public Sprite thrust;
        [Tooltip("Colors of the sparks that fly when it strikes.")] public Color[] sparks = new Color[0];

        [Header("Simple attack swing, in degrees")]
        public float headStrike = 24f;
        public float limbStrike = 45f, tailStrike = 40f, legSwing = 28f;
    }
}
