using System;

namespace PencilCase.Sim
{
    public struct ScaledGroup { public int Count; public float HpMultiplier; }

    /// <summary>
    /// Turns "base enemies" and "players" into a head count and an HP multiplier. The head count takes a share
    /// of the curve and HP takes exactly the remainder, so Count * HpMultiplier always equals base * curve.
    /// </summary>
    public static class WaveScaler
    {
        public static float Multiplier(int players, Tuning t) => t.WaveMultiplier[MathS.Clamp(players, 1, t.WaveMultiplier.Length) - 1];

        public static ScaledGroup Scale(int baseCount, int players, Tuning t)
        {
            var m = Multiplier(players, t);
            // The small nudge stops 3.9999 from becoming 3.
            var count = Math.Max(1, (int)Math.Floor(baseCount * Math.Pow(m, t.CountShare) + 0.0001));
            return new ScaledGroup { Count = count, HpMultiplier = baseCount * m / count };
        }
    }
}
