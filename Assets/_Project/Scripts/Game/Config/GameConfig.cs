using System;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Config
{
    [Serializable]
    public sealed class EnemyLook
    {
        public EnemyKind kind;
        public PuppetRig rig;
        public FighterView viewPrefab;
    }

    /// <summary>Shared drawings. Filled in by the setup command.</summary>
    [Serializable]
    public sealed class ArtSet
    {
        public Material cutout, puppet;
        [Header("Stage")] public Sprite page, floor, square;
        [Tooltip("One wall per zone, in the order of Content > Stage > Zones.")] public Texture2D[] backs = new Texture2D[0];
        [Tooltip("In the order of GroundKind.")] public Texture2D[] floors = new Texture2D[0], fronts = new Texture2D[0];
        [Tooltip("In the order of BlockKind.")] public Sprite[] blocks = new Sprite[0];
        public Sprite crayonBoxBroken, paperclipLong, springPad, gluePuddle, paintBlue, paintPink;
        public Sprite binsBack, binsFront, bossArch, bookStand, deskFan, deskFanBlades;
        [Header("Flying and rolling things")] public Sprite chalk;
        public Sprite paperPlane, marker, landingRing, inkRing;
        [Header("Limbs")] public Texture2D limb;
        public Sprite foot, fist, claw;
        [Header("Effects")] public Sprite shadow, playerRing, swing, danger, hitStar, sparkle, puff, heart;
        public Sprite[] shield;
        [Header("Title")] public Sprite logoTop, logoBig, pencilCase, buttonA, buttonY;
        [Header("HUD")] public Sprite card, rounded, sketch, pad, barBack, barFill, barFrame, goArrow, notePage, bossFrame, bossFill, bossEmpty;

        /// <summary>A picture from one of the lists, or null when the list is too short.</summary>
        public static T Pick<T>(T[] list, int i) where T : UnityEngine.Object => list != null && i >= 0 && i < list.Length ? list[i] : null;
    }

    /// <summary>Every number, picture and sound the game uses. Editable in the Inspector, including during Play.</summary>
    [CreateAssetMenu(menuName = "Pencil Case/Game Config")]
    public sealed class GameConfig : ScriptableObject
    {
        public CharacterProfile[] heroes;
        public GameContent content;

        [Header("Look")]
        public EnemyLook[] enemies;
        public ArtSet art;
        public Color[] playerColors =
        {
            new Color(0.95f, 0.35f, 0.35f), new Color(0.30f, 0.60f, 0.95f),
            new Color(0.35f, 0.78f, 0.42f), new Color(0.72f, 0.45f, 0.90f)
        };

        [Header("Sound")]
        public SoundSet sound = new SoundSet();

        public EnemyLook Look(EnemyKind kind)
        {
            foreach (var e in enemies) if (e.kind == kind) return e;
            return enemies[0];
        }
    }
}
