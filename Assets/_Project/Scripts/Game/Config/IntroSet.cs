using System;
using UnityEngine;

namespace PencilCase.Game.Config
{
    /// <summary>What only the opening scene needs. Filled in by the setup command; most of it is made by Tools/Art/intro.</summary>
    [Serializable]
    public sealed class IntroSet
    {
        [Tooltip("The Scribble Wizard, and the little cat before he gets hold of it.")] public PuppetRig wizard, doodle;
        [Tooltip("The same two as they look on the page.")] public Texture2D wizardPage, doodlePage;
        [Tooltip("When each spot is drawn: black first, white last.")] public Texture2D wizardWhen, scribbleWhen;
        [Tooltip("What the wizard scribbles over things.")] public Texture2D scribble;
        [Tooltip("The way the pencil takes for each of them.")] public TextAsset strokes;
        [Tooltip("The child's hand with the pencil, and once it has let go.")] public Texture2D hand, handEmpty;
        [Tooltip("What the hand throws onto the page.")] public Texture2D handShadow;
        [Tooltip("The shapes that are missing from the page once these two are out of it.")] public Texture2D wizardGap, doodleGap;
        [Tooltip("The wizard laughing.")] public Texture2D wizardLaughs;
        [Tooltip("The colours of the pencil while the wizard has it.")] public Texture2D pencilTaken;
        [Tooltip("Shadows of children on their way out.")] public Texture2D[] children = new Texture2D[0];
        [Tooltip("A soft round light, and the lightning.")] public Texture2D glow, bolt;
        public Material page;
    }

    [Serializable] public sealed class Strokes { public Stroke wizard, scribble; }

    /// <summary>One drawing being made. X and Y are shares of the picture from its bottom left.</summary>
    [Serializable]
    public sealed class Stroke
    {
        [Serializable] public struct Point { public float t, x, y; public int down; }
        public float seconds = 1f;
        public Point[] way = new Point[0];

        /// <summary>Where the point of the pencil is after this many seconds, and whether it touches the paper.</summary>
        public Vector2 At(float t, out bool down)
        {
            down = false;
            if (way.Length == 0) return new Vector2(0.5f, 0.5f);
            for (var i = 1; i < way.Length; i++)
            {
                if (way[i].t < t) continue;
                var a = way[i - 1]; var b = way[i]; down = b.down == 1 && t > 0f;
                return Vector2.Lerp(new Vector2(a.x, a.y), new Vector2(b.x, b.y), Mathf.Clamp01((t - a.t) / Mathf.Max(0.0001f, b.t - a.t)));
            }
            var end = way[way.Length - 1];
            return new Vector2(end.x, end.y);
        }
    }
}
