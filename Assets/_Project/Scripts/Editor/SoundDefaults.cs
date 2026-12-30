using PencilCase.Game.Config;

namespace PencilCase.EditorTools
{
    /// <summary>
    /// Starting volumes, set from how loud each clip measures to the ear, so a small number can still be a loud
    /// sound. What happens constantly is quiet, warnings are clear, and big moments are big.
    /// </summary>
    public static class SoundDefaults
    {
        public static SoundCue[] All() => new[]
        {
            // Constantly
            Make(Cue.Swing, 0.15f, 0.08f), Make(Cue.SwingBig, 0.30f, 0.06f), Make(Cue.Spin, 0.35f, 0.04f),
            Make(Cue.HitLight, 0.60f, 0.10f), Make(Cue.HitHeavy, 0.75f, 0.06f), Make(Cue.HeroHurt, 0.40f, 0.06f),
            Make(Cue.Block, 0.70f, 0.05f), Make(Cue.Ko, 0.75f, 0.08f), Make(Cue.Jump, 0.30f, 0.04f),
            Make(Cue.Land, 0.40f, 0.10f), Make(Cue.Thud, 0.40f, 0.10f), Make(Cue.Dodge, 0.20f, 0.06f),
            Make(Cue.Windup, 0.45f, 0.04f),
            // Boss
            Make(Cue.BossWindup, 0.95f), Make(Cue.BossSlam, 1.00f), Make(Cue.BossCharge, 0.75f), Make(Cue.BossAppear, 1.00f),
            // Players
            Make(Cue.Join, 0.60f), Make(Cue.Leave, 0.45f), Make(Cue.DropIn, 0.15f, 0.04f), Make(Cue.Swap, 0.40f, 0.04f),
            Make(Cue.Heal, 0.50f), Make(Cue.Pickup, 0.30f), Make(Cue.MeterReady, 0.50f), Make(Cue.UltimateStart, 0.55f),
            Make(Cue.UltimateFire, 1.00f), Make(Cue.NotReady, 0.90f), Make(Cue.Downed, 0.35f), Make(Cue.Revived, 0.60f),
            // Stage and menus
            Make(Cue.WaveStart, 1.00f), Make(Cue.WaveClear, 0.60f), Make(Cue.Go, 0.35f), Make(Cue.Oops, 0.70f),
            Make(Cue.Pause, 0.55f), Make(Cue.Page, 0.35f), Make(Cue.Stamp, 0.90f)
        };

        private static SoundCue Make(Cue cue, float volume, float wobble = 0f) =>
            new SoundCue { name = cue.ToString(), cue = cue, volume = volume, wobble = wobble };
    }
}
