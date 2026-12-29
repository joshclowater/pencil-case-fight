namespace PencilCase.Sim
{
    public enum HeroAction { Block, Dodge, Jump, DashAttack, Attack, Special, Ultimate }

    /// <summary>
    /// The whole "never trapped in an animation" rule, in one place. Any attack gives way to Block, Dodge,
    /// Jump or the Ultimate on every single tick. A test walks every move and every tick to prove it.
    /// </summary>
    public static class CancelRules
    {
        public static bool Allows(Fighter f, HeroAction to, Tuning t)
        {
            if (to == HeroAction.Jump && f.Airborne && f.AirJumps <= 0) return false;
            switch (f.State)
            {
                case FighterState.Free:
                    return to != HeroAction.DashAttack;

                case FighterState.Attack:
                    switch (to)
                    {
                        case HeroAction.Block:
                        case HeroAction.Dodge:
                        case HeroAction.Jump:
                        case HeroAction.Ultimate: return true;
                        case HeroAction.Special: return f.Move.Id != MoveId.Spin || f.MoveTime >= f.Move.ChainFrom;
                        // Attack into Attack waits a little, or mashing would restart the first jab forever.
                        case HeroAction.Attack: return f.MoveTime >= f.Move.ChainFrom;
                        default: return false;
                    }

                case FighterState.Dodge:
                    switch (to)
                    {
                        case HeroAction.DashAttack: return f.StateTicks >= t.DashAttackFrom;
                        case HeroAction.Block:
                        case HeroAction.Jump: return f.StateTicks >= t.DodgeInvulnTicks;
                        case HeroAction.Special:
                        case HeroAction.Ultimate: return true;
                        default: return false;
                    }

                case FighterState.Block:
                    // Attack is left out on purpose: a child holding Block while mashing stays safe.
                    return to == HeroAction.Dodge || to == HeroAction.Jump || to == HeroAction.Special || to == HeroAction.Ultimate;

                default:
                    return false; // Hitstun, Launched, Knockdown, Ultimate, Downed: presses wait in the buffer.
            }
        }
    }
}
