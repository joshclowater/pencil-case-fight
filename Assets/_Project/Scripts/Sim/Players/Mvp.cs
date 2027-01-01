using System.Collections.Generic;

namespace PencilCase.Sim
{
    /// <summary>What a player can be praised for. When two are equally true, the first in this list is used.</summary>
    public enum Feat { None, Revives, TeamHeals, KOs, Streak, Damage, Hits }

    public sealed class MvpRow
    {
        public int Slot, HeroIndex;
        public PlayerStats Stats;
        public float Score;
        public bool IsMvp;
        public Feat Feat;
        public string Title => Mvp.Titles[(int)Feat];
    }

    public static class Mvp
    {
        /// <summary>One for each Feat. None of them says "best", because the second best may get it too.</summary>
        public static readonly string[] Titles = { "Good Sport", "Best Buddy", "Snack Sharer", "Big Bopper", "Combo Star", "Scribble Smasher", "Scribble Tickler" };

        public static List<MvpRow> Build(PlayerSlot[] slots, Tuning t)
        {
            var rows = new List<MvpRow>(); var best = 0f;
            foreach (var s in slots)
            {
                if (!s.Occupied) continue;
                var p = s.Stats;
                var score = p.KOs * t.MvpPerKo + p.Damage * t.MvpPerDamage + p.Revives * t.MvpPerRevive + p.TeamHeals * t.MvpPerHeal;
                rows.Add(new MvpRow { Slot = s.Index, HeroIndex = s.HeroIndex, Stats = p, Score = score });
                if (score > best) best = score;
            }
            foreach (var r in rows) r.IsMvp = r.Score >= best - 0.01f; // Ties share it.
            Praise(rows);
            return rows;
        }

        /// <summary>
        /// Everyone gets named for whatever they did a big share of, and no two for the same thing. The biggest share of all
        /// goes first. Whoever did nothing yet is a good sport.
        /// </summary>
        private static void Praise(List<MvpRow> rows)
        {
            var taken = new bool[Titles.Length];
            for (var n = 0; n < rows.Count; n++)
            {
                MvpRow who = null; var what = Feat.None; var top = 0f;
                for (var f = Feat.Revives; f <= Feat.Hits; f++)
                {
                    if (taken[(int)f]) continue;
                    var total = 0f;
                    foreach (var r in rows) total += Amount(r.Stats, f);
                    if (total <= 0f) continue;
                    foreach (var r in rows)
                    {
                        var share = Amount(r.Stats, f) / total;
                        if (r.Feat == Feat.None && share > top + 0.001f) { top = share; who = r; what = f; }
                    }
                }
                if (who == null) return;
                who.Feat = what; taken[(int)what] = true;
            }
        }

        public static float Amount(in PlayerStats p, Feat f)
        {
            switch (f)
            {
                case Feat.Revives: return p.Revives;
                case Feat.TeamHeals: return p.TeamHeals;
                case Feat.KOs: return p.KOs;
                case Feat.Streak: return p.BestStreak;
                case Feat.Damage: return p.Damage;
                case Feat.Hits: return p.Hits;
                default: return 0f;
            }
        }
    }
}
