using System;
using UnityEngine;

namespace PencilCase.Game.Config
{
    /// <summary>Every moment that makes a sound. Saved by number in GameConfig, so add new ones at the end.</summary>
    public enum Cue
    {
        Swing, SwingBig, HitLight, HitHeavy, HeroHurt, Block, Ko, Jump, Land, Thud, Dodge, Windup,
        BossWindup, BossSlam, BossCharge, BossAppear,
        Join, Leave, DropIn, Swap, Heal, Pickup, MeterReady, UltimateStart, UltimateFire, Downed, Revived,
        WaveStart, WaveClear, Go, Oops, Pause, Page, Stamp, NotReady,
        Clank, Bonk, Roar, Boing, Crack, Smash, Throw, Splat, Whoosh, Roll, Ink, Hop, Dash,
        Stroke, Slash, SchoolBell, ClassLeaves, DoorShuts, LightSwitch, ClockTick, Thunder,
        FarThunder, PaperPop, Purr, Mew, Scrawl, Shimmer, Snatch, WizardLaugh, Giggle, Drawing, BigGrowl, Rattle,
        PencilDrop,
        Whistle, Magnet, Flap, Slide, Tumble,
        Bat, Hiss, Jiggle, Sizzle, Cloche, Squish
    }

    [Serializable]
    public sealed class SoundCue
    {
        [HideInInspector] public string name;
        public Cue cue;
        [Tooltip("One is picked at random each time. Leave empty for silence.")] public AudioClip[] clips;
        [Range(0f, 1f)] public float volume = 0.5f;
        [Tooltip("Random pitch change, so repeated sounds do not drone.")] [Range(0f, 0.3f)] public float wobble;
    }

    /// <summary>Sounds and music. Filled in by the setup command; swap any clip for your own.</summary>
    [Serializable]
    public sealed class SoundSet
    {
        [Range(0f, 1f)] public float soundVolume = 0.5f, musicVolume = 0.8f;
        [Header("Music")] public AudioClip titleMusic;
        public AudioClip stageMusic, bossMusic, victoryMusic;
        [Tooltip("Runs along with the opening scene, so every moment of it has its place.")] public AudioClip introMusic;
        [Header("Sounds")] public SoundCue[] cues = new SoundCue[0];

        public SoundCue Find(Cue cue)
        {
            foreach (var c in cues) if (c.cue == cue) return c;
            return null;
        }
    }
}
