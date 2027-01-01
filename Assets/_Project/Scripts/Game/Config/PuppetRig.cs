using System;
using UnityEngine;

namespace PencilCase.Game.Config
{
    /// <summary>
    /// Saved by number, so add new ones at the end. From Ear on they are for enemies: Reach is the arm that throws or strikes,
    /// Held is the thing in its hand, Hand is the other one, Board is what it rides on, and Brow is a pair of eyebrows.
    /// Still never moves by itself, for a piece that is only there to lie in front of another one.
    /// </summary>
    public enum BoneRole { Leg, Head, Tail, TailTip, Wing, Arm, Front, Horn, Ear, Hat, Board, Hand, Reach, Held, Brow, Still }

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
    /// A piece of the drawing on its own layer, so it can swing freely without tearing its neighbours. Uses the same pixel
    /// positions as the main picture, from the top left; its own picture may run on further down. Its first bone moves the
    /// whole piece. Pieces are listed from back to front.
    /// </summary>
    [Serializable]
    public sealed class Part
    {
        public string name;
        public Texture2D texture;
        [Tooltip("Optional. Shown while this piece is striking, such as a paw with its claws out.")] public Texture2D striking;
        [Tooltip("Drawn behind the body.")] public bool behind;
        [Tooltip("This is what the hero fights with, so attack moves pose it.")] public bool weapon;
        [Tooltip("The second weapon, such as the far claw.")] public bool off;
        [Tooltip("Optional, for tails and arms: a line down the middle, from the body to where the tip begins. The piece bends along " +
                 "it and stretches only in length, and everything past the end stays stiff. The first bone turns it, the second curls it.")]
        public Vector2[] line = new Vector2[0];
        [Tooltip("Only for something held: the shoulder of the arm that holds it. It hangs from that arm by its first joint.")] public Vector2 hub;
        public Bone[] bones = new Bone[0];
    }

    /// <summary>Saved by number, so add new ones at the end. A Skater rolls along instead of taking steps.</summary>
    public enum MoveStyle { Hero, Runner, Hopper, Brawler, Skater }

    /// <summary>How one character is drawn and moves. Pure looks: nothing in here changes the rules.</summary>
    [CreateAssetMenu(menuName = "Pencil Case/Puppet Rig")]
    public sealed class PuppetRig : ScriptableObject
    {
        public Texture2D texture;
        [Tooltip("Optional. Same picture with the eyes closed.")] public Texture2D blink;
        public bool artFacesLeft = true;
        [Tooltip("Height of the picture in world units.")] public float artHeight = 2f;
        [Tooltip("Height of the picture's bottom edge above the ground.")] public float lift;
        [Tooltip("Moves the picture forward, for drawings that hold something out to one side.")] public float shift;
        public Color tint = Color.white;
        public MoveStyle style;
        public Bone[] bones = new Bone[0];
        public Limb[] limbs = new Limb[0];
        public Part[] parts = new Part[0];

        [Header("Attacks")]
        public AttackStyle attackStyle;
        [Tooltip("Optional. The streak behind this character's swings, pointing right.")] public Sprite swing;
        [Tooltip("Draws the streak over the character, for thin marks that do not hide its face.")] public bool swingInFront;
        [Tooltip("How far past the end of the hit box the streak may go to stay clear of the body. More looks cleaner, less feels fairer.")] public float swingAhead = 0.25f;
        [Tooltip("Optional. The streak behind a straight stab.")] public Sprite thrust;
        [Tooltip("Colors of the sparks that fly when it strikes.")] public Color[] sparks = new Color[0];

        [Header("Simple attack swing, in degrees")]
        public float headStrike = 24f;
        public float limbStrike = 45f, tailStrike = 40f, legSwing = 28f;
    }
}
