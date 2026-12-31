using PencilCase.Game.Config;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// The art swap point. Subclass this for sprite sheets or 3D models: everything needed is on Fighter
    /// (state, move, move time, facing). Views only read; they never change the game.
    /// </summary>
    public abstract class FighterView : MonoBehaviour
    {
        /// <summary>The game this fighter is in, for looking at the stage around it. Null on the title screen.</summary>
        public GameSim Sim { get; set; }
        public abstract void Setup(GameConfig config, Fighter fighter, PlayerSlot slot, Effects effects);
        /// <summary>
        /// Called every rendered frame. Alpha is how far we are between the last two game ticks. DeltaTime is 0
        /// while the game is paused.
        /// </summary>
        public abstract void Render(Fighter fighter, PlayerSlot slot, float alpha, float deltaTime);
        public virtual void OnHit() { }
        public virtual void OnBlocked() { }
        /// <summary>The hit hurt but did not stagger it. Comes together with OnHit.</summary>
        public virtual void OnResisted() { }
    }

    public static class Draw
    {
        public static SpriteRenderer Sprite(Transform parent, string name, Sprite sprite, Material material, int order, Color color)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            var r = go.AddComponent<SpriteRenderer>();
            r.sprite = sprite; r.sharedMaterial = material; r.sortingOrder = order; r.color = color;
            return r;
        }

        /// <summary>Scales a sprite so it covers the given size in world units.</summary>
        public static void Size(SpriteRenderer r, float width, float height)
        {
            var s = r.sprite.bounds.size;
            r.transform.localScale = new Vector3(width / s.x, height / s.y, 1f);
        }
    }
}
