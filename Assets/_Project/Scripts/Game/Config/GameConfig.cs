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

    /// <summary>The map of the school between two levels. Made by Tools/Art/draw_map.py. Lists are in the order of Content > Levels.</summary>
    [Serializable]
    public sealed class MapSet
    {
        [Tooltip("The desk and the sheet, with everything on it in pencil. One long picture, however many levels there are.")] public Sprite sheet;
        [Tooltip("What is laid over the sheet when a place is coloured in.")] public Sprite[] places;
        [Tooltip("What the boss stole, and the empty spot for it.")] public Sprite[] treasures, missing;
        [Tooltip("The boss once he is beaten, and before that.")] public Sprite[] bosses, mysteries;
        [Tooltip("The first thing one sees of a level. Taken by the MapPhotos play mode test.")] public Sprite[] photos;
        [Tooltip("Stands where the next level will be and blocks the way. Leave it empty once all levels are there.")] public Sprite sign;
        public Sprite scribble, step, stepPencil, spot, crayon, card, frame, heading, headingAll;
        public Material colouring;
    }

    /// <summary>Shared drawings. Filled in by the setup command.</summary>
    [Serializable]
    public sealed class ArtSet
    {
        public Material cutout, puppet;
        public DioramaSet diorama = new DioramaSet();
        public IntroSet intro = new IntroSet();
        public MapSet map = new MapSet();
        public Sprite square;
        [Header("Marks on the floor")] public Sprite landingRing, inkRing, whistleRing, magnetArc, sizzleRing, frost;
        [Header("Limbs")] public Texture2D limb;
        public Sprite foot, fist, claw;
        [Header("Effects")] public Sprite shadow, playerRing, swing, danger, hitStar, sparkle, puff, heart, chalkDust, crayonStroke, steamPuff, flameTrail, megaGlow;
        public Sprite[] shield;
        [Header("Title")] public Sprite logoTop, logoBig, buttonA, buttonB, buttonX, buttonY, startCard;
        [Header("Choosing heroes")] public Sprite pickPanel, pickBase, pickFrame, pickRim, pickSketch, pickArrow;
        public Sprite pickHeading, pickReady, pickReadyRim, pickStart, pickKey, pickKeyWide;
        public Sprite[] pickStars, pickStarsEmpty;
        [Tooltip("The game's own hand-drawn letters. All capitals.")] public Font letters;
        [Tooltip("The ring that fills while somebody holds the button to skip, and the plain key for the keyboard.")] public Sprite skipRing, skipKey;
        [Header("HUD")] public Sprite card, rounded, sketch, pad, barBack, barFill, barFrame, goArrow, notePage, bossFill, bossEmpty;
        public Sprite playerCard, playerCardEdge, playerFace, captainCard, zoneCard, levelCard;
        public Sprite cardPaused, cardHelp, cardOops, cardLost, cardNobody, cardControls, controlsPage, pausePage;
        [Header("Scores")] [Tooltip("LEVEL 1 and so on, in the order of Content > Levels.")] public Sprite[] levelNames;
        public Sprite levelClear, ruler, scoreCard, scoreCardEdge, burst, ribbon;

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
