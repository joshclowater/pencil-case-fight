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
        [Tooltip("Captains and bosses only: the name over their health bar.")] public string title;
        [Tooltip("Bosses only: the big frame, with the name painted on it. Without one the bar is a paper card with the title.")] public Sprite bossFrame;
    }

    /// <summary>Shared drawings. Filled in by the setup command.</summary>
    [Serializable]
    public sealed class ArtSet
    {
        public Material cutout, puppet;
        public DioramaSet diorama = new DioramaSet();
        public Sprite square;
        [Header("Marks on the floor")] public Sprite landingRing, inkRing, whistleRing, magnetArc;
        [Header("Limbs")] public Texture2D limb;
        public Sprite foot, fist, claw;
        [Header("Effects")] public Sprite shadow, playerRing, swing, danger, hitStar, sparkle, puff, heart, chalkDust, crayonStroke;
        public Sprite[] shield;
        [Header("Title")] public Sprite logoTop, logoBig, buttonA, buttonY;
        [Header("HUD")] public Sprite card, rounded, sketch, pad, barBack, barFill, barFrame, goArrow, notePage, bossFill, bossEmpty;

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
