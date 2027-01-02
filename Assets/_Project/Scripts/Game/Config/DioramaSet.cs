using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace PencilCase.Game.Config
{
    /// <summary>One solid thing: its shape, its painted picture and its bumps. The model's material slots say how shiny each part is.</summary>
    [Serializable]
    public sealed class PropArt
    {
        public GameObject model;
        public Texture2D color, bumps;
        public bool Missing => model == null;
    }

    /// <summary>What a part of the level is. The ground lies under everything; blocks and sets stand on it; loose things move or come and go.</summary>
    public enum PartOrder { Ground, Block, Set, Loose }

    /// <summary>A part of the level as Tools/Art/diorama/level.py photographed it: a shape with its light already on it.</summary>
    [Serializable]
    public sealed class LevelPart
    {
        public string name;
        public PartOrder order;
        public GameObject model;
        public Texture2D photo;
        [Tooltip("A single cut-out picture with a clear background.")] public bool clear;
        [Tooltip("Which block of Content > Stage this is, or -1.")] public int block = -1;
        public float x0, x1, z;
        [Tooltip("Where its foot is in the world.")] public Vector3 foot;
        [Tooltip("For blocks: how big the rules had it when it was photographed.")] public Vector3 size;
    }

    /// <summary>The few things that turn and tumble, and so are lit while the game runs. Saved by number, so add new ones at the end.</summary>
    public enum Extra { Chalk, Marker, DeskFanBlades, MagicPencil, TennisBall, Apple, Meatball }

    /// <summary>What one level looks like: its photographed parts, its far walls, where the sun gets in and what the villain stole.</summary>
    [Serializable]
    public sealed class LevelArt
    {
        [Tooltip("Made by Tools/Art/diorama/level.py. Every run of the setup command reads this list again.")] public LevelPart[] parts = new LevelPart[0];
        [Tooltip("Where the sun gets in, over the whole level.")] public Texture2D sunMap;
        [Tooltip("The part of the level that the sun map covers: left, front, width, depth.")] public Rect sunRect = new Rect(-20f, -5.5f, 205f, 12.3f);
        [Tooltip("One far wall per zone, in the order of the Zones of this level.")] public Texture2D[] backdrops = new Texture2D[0];
        [Tooltip("Where the picture of each wall begins, if not where its zone does. Two pictures should meet where something hides it.")] public float[] wallFrom = new float[0];
        [Tooltip("How far each wall really is behind the path, one per zone. The lens does the rest: what is close stays sharp, and what is far away is soft and slides past more slowly. 0 is a wall right behind the path.")] public float[] wallAway = new float[0];
        [Tooltip("How high the floor is that each wall stands on, if it is not the one of its zone. Two walls that are one long room need the same.")] public float[] wallFloor = new float[0];
        [Tooltip("The loose part that the boss stole. It waits on the part called Stand behind the last fight, under the one called Lid if there is one.")] public string treasure = "";
        [Tooltip("How wide and how high the treasure is.")] public Vector2 treasureSize;
        [Tooltip("When the camera gets here, the boss runs off with the treasure once more. Pick a flat stretch before the last fight.")] public float cameoAt;

        public LevelPart Find(string name)
        {
            foreach (var p in parts) if (p.name == name) return p;
            return null;
        }
    }

    /// <summary>The miniature world the paper characters live in: the photographed levels, the materials and the light. Filled in by the setup command.</summary>
    [Serializable]
    public sealed class DioramaSet
    {
        [Tooltip("In the order of Content > Levels.")] public LevelArt[] levels = new LevelArt[0];
        [Tooltip("For the ground, for solid things that stand on it, and for cut-out pictures. Those lean back like the characters, so they have to ignore the depth of what is behind them.")] public Material photoGround, photo, photoCard;
        public Material backdrop;
        [Tooltip("The white paper rim around the characters, and their shadow.")] public Material edge;
        [Tooltip("Depth of field and a little warmth.")] public VolumeProfile film;
        public static readonly string[] FinishNames = { "Matte", "Satin", "Gloss", "Metal" };
        [Tooltip("For things that are lit while the game runs. In the order Matte, Satin, Gloss, Metal, like the slots of the models.")] public Material[] finishes = new Material[0];
        [Tooltip("In the order of Extra.")] public PropArt[] extras = new PropArt[0];

        [Header("Light")]
        public Color sunColor = new Color(1f, 0.93f, 0.81f);
        public float sunStrength = 1.45f;
        [Tooltip("Where the sunlight goes. The same as SUN in light.py, or live shadows would not match the photographed ones.")] public Vector3 sunWay = new Vector3(0.80f, -0.50f, 0.26f);
        [Tooltip("The glow of the room from above and from below.")] public Color roomSky = new Color(0.68f, 0.67f, 0.68f), roomFloor = new Color(0.47f, 0.42f, 0.38f);
        [Tooltip("What is left of a colour in the shadow of a character.")] public Color shade = new Color(0.70f, 0.66f, 0.70f);

        private static readonly PropArt Nothing = new PropArt();
        public PropArt Get(Extra e) => (int)e < extras.Length && extras[(int)e] != null ? extras[(int)e] : Nothing;

        private static readonly LevelArt Empty = new LevelArt();
        public LevelArt Level(int index) => index >= 0 && index < levels.Length && levels[index] != null ? levels[index] : Empty;

        /// <summary>A part of this level, or else the same thing as it was made for the first one.</summary>
        public LevelPart Find(int level, string name) => Level(level).Find(name) ?? Level(0).Find(name);
    }
}
