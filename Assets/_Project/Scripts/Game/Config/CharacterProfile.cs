using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Config
{
    /// <summary>
    /// One hero. The four stats are the only gameplay difference between heroes. Max health is deliberately
    /// not here: it is shared, in GameConfig, so no child can end up with a fragile character.
    /// </summary>
    [CreateAssetMenu(menuName = "Pencil Case/Character Profile")]
    public sealed class CharacterProfile : ScriptableObject
    {
        public string displayName = "Hero";
        [TextArea] public string feel;

        [Header("Feel. 1 is the baseline; keep the differences subtle.")]
        [Range(0.7f, 1.4f)] public float moveSpeed = 1f;
        [Range(0.7f, 1.4f)] public float attackPower = 1f;
        [Range(0.7f, 1.4f)] public float attackSpeed = 1f;
        [Range(0.7f, 1.4f)] public float attackRange = 1f;

        [Header("Look")]
        public Sprite sprite;
        public bool artFacesLeft = true;
        [Tooltip("Height of the drawing in world units.")] public float artHeight = 2f;
        [Tooltip("Optional. Replaces the cut-out with your own view, such as an animated 3D model.")]
        public FighterView viewPrefab;

        /// <summary>Writes into the object the game already holds, so slider changes apply while playing.</summary>
        public void CopyTo(HeroStats s)
        {
            s.MoveSpeed = moveSpeed; s.AttackPower = attackPower; s.AttackSpeed = attackSpeed; s.AttackRange = attackRange;
        }
    }
}
