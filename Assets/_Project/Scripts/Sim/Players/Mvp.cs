using System.Collections.Generic;

namespace PencilCase.Sim
{
    public sealed class MvpRow
    {
        public int Slot, HeroIndex;
        public PlayerStats Stats;
        public float Score;
        public bool IsMvp;
        public string Title;
    }

    public static class Mvp
    {
        public static List<MvpRow> Build(PlayerSlot[] slots, Tuning t)
        {
            var rows = new List<MvpRow>();
            float ko = 0, dmg = 0, rev = 0, heal = 0, best = 0;
            foreach (var s in slots)
            {
                if (!s.Occupied) continue;
                var p = s.Stats;
                var score = p.KOs * t.MvpPerKo + p.Damage * t.MvpPerDamage + p.Revives * t.MvpPerRevive + p.TeamHeals * t.MvpPerHeal;
                rows.Add(new MvpRow { Slot = s.Index, HeroIndex = s.HeroIndex, Stats = p, Score = score });
                ko += p.KOs; dmg += p.Damage; rev += p.Revives; heal += p.TeamHeals;
                if (score > best) best = score;
            }
            foreach (var r in rows)
            {
                r.IsMvp = r.Score >= best - 0.01f; // Ties share it.
                r.Title = Title(r.Stats, ko, dmg, rev, heal);
            }
            return rows;
        }

        /// <summary>Everyone gets named for whatever they did the biggest share of.</summary>
        private static string Title(PlayerStats p, float ko, float dmg, float rev, float heal)
        {
            var title = "Good Sport"; var top = 0f;
            Consider(p.Revives, rev, "Best Buddy", ref title, ref top);
            Consider(p.TeamHeals, heal, "Snack Sharer", ref title, ref top);
            Consider(p.KOs, ko, "Top Bopper", ref title, ref top);
            Consider(p.Damage, dmg, "Scribble Smasher", ref title, ref top);
            return title;
        }

        private static void Consider(float mine, float total, string name, ref string title, ref float top)
        {
            var share = total > 0 ? mine / total : 0f;
            if (share > top + 0.001f) { top = share; title = name; }
        }
    }
}
