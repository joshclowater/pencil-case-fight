using System;
using UnityEngine;

namespace PencilCase.Game.Config
{
    public enum BoneRole { Leg, Head, Tail, TailTip, Wing, Arm, Front }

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

        [Header("Attack swing, in degrees")]
        public float headStrike = 24f;
        public float limbStrike = 45f, tailStrike = 40f, legSwing = 28f;
        [Tooltip("Swings the tail over the top on every attack.")] public bool fightsWithTail;
    }
}
