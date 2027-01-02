using System;

namespace PencilCase.Sim
{
    public enum Vital { Standing, Downed, Out }

    [Serializable]
    public struct PlayerStats
    {
        public int KOs;
        /// <summary>Hits landed, and the most of them in one streak.</summary>
        public int Hits, BestStreak;
        public float Damage;
        public int Revives;
        /// <summary>Health actually given back to other players.</summary>
        public float TeamHeals;
    }

    /// <summary>What the whole team did in this run. Keeps the share of anyone who left halfway.</summary>
    public struct TeamStats
    {
        /// <summary>Time spent playing. Pauses and the Oops screen do not count.</summary>
        public int Ticks;
        public int KOs, Hits, BestStreak;
    }

    public sealed class PlayerSlot
    {
        public readonly int Index;
        public readonly Fighter Body;
        public readonly InputBuffer Buffer = new InputBuffer();

        public bool Occupied;
        /// <summary>Controller lost. The seat is kept, the hero cannot be hurt and cannot revive anyone.</summary>
        public bool Away;
        public int AwayTicks;
        /// <summary>How long the controls have been left alone. The camera does not wait for idle players.</summary>
        public int InputIdleTicks;
        public Vital Vital;
        public int HeroIndex;
        /// <summary>The hero from before the map led to choosing again, or -1. Going back without choosing returns it.</summary>
        public int HeroBefore = -1;
        /// <summary>Has chosen on the select screen, which claims the hero.</summary>
        public bool Ready;
        /// <summary>The stick is still pushed from the last step on the select screen.</summary>
        public bool Browsing;
        /// <summary>Somebody else just took the hero this player was looking at. For a moment A does not select the next one by accident.</summary>
        public int MovedOnTicks;
        public float Meter;
        public int DownedTicks, ReviveTicks, OutTicks;
        public bool BeingRevived;
        public PlayerStats Stats;
        /// <summary>Hits in a row right now, and how long the next one may take. Getting hurt ends it too.</summary>
        public int Streak, StreakTicks;

        public int StartHeld;
        /// <summary>Buttons already down on joining are ignored until released, so the join press does not also jump.</summary>
        public Btn Muted;
        /// <summary>The wave this seat was last emptied in. Stops leave-and-rejoin from being a free heal.</summary>
        public int LeftDuringWave = -1;

        public bool Standing => Occupied && !Away && Vital == Vital.Standing;

        public PlayerSlot(int index)
        {
            Index = index;
            Body = new Fighter { Id = index + 1, Slot = index };
        }
    }
}
