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
        public Sprite sprite;
        public float artHeight = 1.8f;
        public bool artFacesLeft = true;
        public FighterView viewPrefab;
    }

    /// <summary>Every number and picture the game uses. Editable in the Inspector, including during Play.</summary>
    [CreateAssetMenu(menuName = "Pencil Case/Game Config")]
    public sealed class GameConfig : ScriptableObject
    {
        public CharacterProfile[] heroes;
        public GameContent content;

        [Header("Look")]
        public Material cutout;
        public EnemyLook[] enemies;
        public Sprite disc, ring, square, swoosh, heart, paper;
        public Color[] playerColors =
        {
            new Color(0.95f, 0.35f, 0.35f), new Color(0.30f, 0.60f, 0.95f),
            new Color(0.35f, 0.78f, 0.42f), new Color(0.72f, 0.45f, 0.90f)
        };

        public EnemyLook Look(EnemyKind kind)
        {
            foreach (var e in enemies) if (e.kind == kind) return e;
            return enemies[0];
        }
    }
}
