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
            Make(Cue.Swing, 0.15f, 0.08f), Make(Cue.SwingBig, 0.30f, 0.06f),
            Make(Cue.HitLight, 0.60f, 0.10f), Make(Cue.HitHeavy, 0.75f, 0.06f), Make(Cue.HeroHurt, 0.40f, 0.06f),
            Make(Cue.Block, 0.70f, 0.05f), Make(Cue.Ko, 0.75f, 0.08f), Make(Cue.Jump, 0.30f, 0.04f),
            Make(Cue.Land, 0.40f, 0.10f), Make(Cue.Thud, 0.40f, 0.10f), Make(Cue.Dodge, 0.20f, 0.06f),
            Make(Cue.Windup, 0.45f, 0.04f), Make(Cue.Clank, 0.72f, 0.06f), Make(Cue.Hop, 0.24f, 0.10f),
            // Enemies that do more than swing, and what they throw
            Make(Cue.Dash, 0.45f, 0.05f), Make(Cue.Bonk, 0.78f, 0.03f), Make(Cue.Throw, 0.34f, 0.06f), Make(Cue.Splat, 0.62f, 0.08f),
            Make(Cue.Flap, 0.42f, 0.06f),
            // Boss
            Make(Cue.BossWindup, 0.95f), Make(Cue.BossSlam, 1.00f), Make(Cue.BossCharge, 0.75f), Make(Cue.BossAppear, 1.00f),
            Make(Cue.Roar, 0.95f), Make(Cue.Ink, 0.40f, 0.04f), Make(Cue.Whistle, 0.38f, 0.01f),
            // Players
            Make(Cue.Join, 0.60f), Make(Cue.Leave, 0.45f), Make(Cue.DropIn, 0.15f, 0.04f), Make(Cue.Swap, 0.40f, 0.04f),
            Make(Cue.Heal, 0.50f), Make(Cue.Pickup, 0.30f), Make(Cue.MeterReady, 0.50f), Make(Cue.UltimateStart, 0.55f),
            Make(Cue.UltimateFire, 1.00f), Make(Cue.NotReady, 0.90f), Make(Cue.Downed, 0.35f), Make(Cue.Revived, 0.60f),
            // Stage and menus
            Make(Cue.WaveStart, 1.00f), Make(Cue.WaveClear, 0.60f), Make(Cue.Go, 0.35f), Make(Cue.Oops, 0.70f),
            Make(Cue.Pause, 0.55f), Make(Cue.Page, 0.35f), Make(Cue.Stamp, 0.90f),
            // Things that belong to the place
            Make(Cue.Boing, 0.48f, 0.04f), Make(Cue.Crack, 0.65f, 0.08f), Make(Cue.Smash, 0.68f, 0.04f),
            Make(Cue.Whoosh, 0.34f, 0.05f), Make(Cue.Roll, 0.60f, 0.04f),
            Make(Cue.Slide, 0.36f, 0.04f), Make(Cue.Tumble, 0.55f, 0.05f),
            // Over and over for as long as a magnet is in sight, so no louder than a swing of the big kind.
            Make(Cue.Magnet, 0.43f, 0.03f),
            // The cafeteria. The bat is its star, as loud as the biggest hits. Steam comes every few seconds, so it stays under a magnet.
            Make(Cue.Bat, 0.78f, 0.04f), Make(Cue.Squish, 0.52f, 0.10f), Make(Cue.Jiggle, 0.34f, 0.05f), Make(Cue.Hiss, 0.22f, 0.08f),
            Make(Cue.Sizzle, 0.62f, 0.02f), Make(Cue.Cloche, 0.55f, 0.02f),
            // The opening scene
            Make(Cue.Stroke, 0.40f, 0.08f), Make(Cue.Slash, 1.00f, 0.03f), Make(Cue.SchoolBell, 0.80f), Make(Cue.ClassLeaves, 1.00f), Make(Cue.DoorShuts, 0.95f),
            Make(Cue.LightSwitch, 0.80f), Make(Cue.ClockTick, 0.62f), Make(Cue.Thunder, 1.00f), Make(Cue.FarThunder, 0.85f), Make(Cue.PaperPop, 0.85f, 0.02f),
            Make(Cue.Purr, 1.00f), Make(Cue.Mew, 0.55f, 0.03f), Make(Cue.Scrawl, 1.00f), Make(Cue.Shimmer, 0.55f, 0.03f), Make(Cue.Snatch, 1.00f),
            Make(Cue.WizardLaugh, 1.00f), Make(Cue.Giggle, 1.00f), Make(Cue.Drawing, 0.30f), Make(Cue.PencilDrop, 0.80f), Make(Cue.BigGrowl, 0.80f), Make(Cue.Rattle, 0.70f, 0.05f)
        };

        private static SoundCue Make(Cue cue, float volume, float wobble = 0f) =>
            new SoundCue { name = cue.ToString(), cue = cue, volume = volume, wobble = wobble };
    }
}
