using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    public enum GamePhase { Title, Playing, Continue, Results }
    public enum PauseReason { None, Player, NobodyHere, AllControllersLost }

    /// <summary>
    /// The whole game. Feed it one command per player every 1/60 s and read its state to draw it. Joining,
    /// leaving and unpausing are always processed, even while the world itself stands still.
    /// </summary>
    public sealed class GameSim
    {
        public const int MaxPlayers = 4;

        public GameContent Content { get; private set; }
        public readonly HeroStats[] Heroes;
        public readonly PlayerSlot[] Slots = new PlayerSlot[MaxPlayers];
        /// <summary>Heroes on the field plus every enemy. Players who are Out are not in here.</summary>
        public readonly List<Fighter> Fighters = new List<Fighter>();
        /// <summary>Chalk, paper planes, markers and ink on their way right now.</summary>
        public readonly List<Hazard> Hazards = new List<Hazard>();
        /// <summary>What happened during the latest tick. Read it before ticking again.</summary>
        public readonly List<SimEvent> Events = new List<SimEvent>();
        public readonly StageDirector Stage;
        public readonly SimRandom Random;
        public readonly bool Training;

        private readonly List<SimEvent> _betweenTicks = new List<SimEvent>();
        private bool _ticking, _userPaused;
        private int _nextId = 10, _idleTicks, _victoryTicks;

        public Tuning Tuning => Content.Tuning;
        public GamePhase Phase { get; private set; }
        public int PhaseTicks { get; private set; }
        public List<MvpRow> Results { get; private set; }

        /// <summary>Which level is being played, counting from 0. The title shows the first one.</summary>
        public int LevelIndex { get; private set; }
        public LevelDef Level => Content.Levels[Math.Min(LevelIndex, Content.Levels.Length - 1)];
        public bool IsLastLevel => LevelIndex >= Content.Levels.Length - 1;
        private readonly int _firstLevel;

        /// <summary>FirstLevel is where a new game begins, for trying out a later level.</summary>
        public GameSim(GameContent content, HeroStats[] heroes, uint seed = 1, bool training = false, int firstLevel = 0)
        {
            var problem = content.Validate();
            if (problem != null) throw new ArgumentException(problem);
            if (heroes == null || heroes.Length == 0) throw new ArgumentException("No heroes.");
            Content = content; Heroes = heroes; Training = training;
            _firstLevel = MathS.Clamp(firstLevel, 0, content.Levels.Length - 1);
            Random = new SimRandom(seed);
            for (var i = 0; i < MaxPlayers; i++) Slots[i] = new PlayerSlot(i);
            Stage = new StageDirector(this);
            Stage.Restart(training);
        }

        /// <summary>Follows Inspector edits made while playing. Without any level there would be nothing to play on.</summary>
        public void UseContent(GameContent content) { if (content?.Levels != null && content.Levels.Length > 0) Content = content; }

        // ---- Seats ----

        public int OccupiedCount { get { var n = 0; foreach (var s in Slots) if (s.Occupied) n++; return n; } }
        public int StandingCount { get { var n = 0; foreach (var s in Slots) if (s.Standing) n++; return n; } }

        public PauseReason Paused
        {
            get
            {
                if (Phase == GamePhase.Title || Phase == GamePhase.Results) return PauseReason.None;
                if (OccupiedCount == 0) return PauseReason.NobodyHere;
                var here = false;
                foreach (var s in Slots) here |= s.Occupied && !s.Away;
                if (!here) return PauseReason.AllControllersLost;
                return _userPaused ? PauseReason.Player : PauseReason.None;
            }
        }

        /// <summary>Takes a seat. A negative hero picks the first one nobody is using.</summary>
        public bool Join(int slot, int hero = -1)
        {
            var s = Slots[slot];
            if (s.Occupied) return false;
            var leftThisWave = Phase == GamePhase.Playing && Stage.Locked && s.LeftDuringWave == Stage.WaveSerial;
            s.Occupied = true; s.Away = false; s.AwayTicks = 0; s.StartHeld = 0; s.Meter = 0;
            if (s.LeftDuringWave != Stage.WaveSerial) s.Stats = default; // A quick rejoin keeps its score; a new player starts fresh.
            s.HeroIndex = hero >= 0 ? hero % Heroes.Length : FreeHero(s);
            s.Muted = (Btn)0xFF;
            s.Vital = Vital.Standing;
            s.Buffer.Clear();
            Emit(SimEventType.Joined, s.Body, null, slot);
            switch (Phase)
            {
                case GamePhase.Title: StartRun(_firstLevel); break;
                case GamePhase.Playing:
                    if (leftThisWave && OccupiedCount > 1) PartyRules.EnterOut(s, this); else PartyRules.DropIn(s, 1f, this);
                    break;
                case GamePhase.Continue: ContinueRun(); break;
                case GamePhase.Results: break; // Seat reserved. The hero appears on replay.
            }
            return true;
        }

        public void Leave(int slot)
        {
            var s = Slots[slot];
            if (!s.Occupied) return;
            Emit(SimEventType.Left, s.Body, null, slot);
            s.Occupied = false; s.Away = false; s.BeingRevived = false; s.StartHeld = 0;
            s.LeftDuringWave = Stage.WaveSerial;
            s.Buffer.Clear();
            Fighters.Remove(s.Body);
            if (OccupiedCount == 0) _userPaused = false;
        }

        /// <summary>Controller lost (true) or back again (false). The seat, hero and score are kept.</summary>
        public void SetAway(int slot, bool away)
        {
            var s = Slots[slot];
            if (!s.Occupied || s.Away == away) return;
            s.Away = away; s.AwayTicks = 0; s.StartHeld = 0;
            s.Muted = (Btn)0xFF;
            s.Buffer.Clear();
        }

        public bool IsAway(Fighter f) => f.IsHero && Slots[f.Slot].Away;

        public PlayerSlot HeroById(int id)
        {
            if (id < 1 || id > MaxPlayers) return null;
            var s = Slots[id - 1];
            return s.Standing ? s : null;
        }

        private int FreeHero(PlayerSlot joining)
        {
            for (var h = 0; h < Heroes.Length; h++)
            {
                var used = false;
                foreach (var s in Slots) used |= s != joining && s.Occupied && s.HeroIndex == h;
                if (!used) return h;
            }
            return 0;
        }

        // ---- Tick ----

        public void Tick(PlayerCommand[] commands)
        {
            Events.Clear();
            Events.AddRange(_betweenTicks);
            _betweenTicks.Clear();
            _ticking = true;
            PhaseTicks++;
            Session(commands, out var anyPress);
            switch (Phase)
            {
                case GamePhase.Playing: if (Paused == PauseReason.None) World(commands); break;
                case GamePhase.Continue: if (anyPress && PhaseTicks > Tuning.ContinueLockTicks) ContinueRun(); break;
                case GamePhase.Results: if (anyPress && PhaseTicks > Tuning.ResultsLockTicks) StartRun(IsLastLevel ? 0 : LevelIndex + 1); break;
            }
            _ticking = false;
        }

        private void Session(PlayerCommand[] commands, out bool anyPress)
        {
            anyPress = false;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i];
                if (!s.Occupied) { commands[i] = default; continue; }
                if (s.Away)
                {
                    commands[i] = default;
                    if (Paused == PauseReason.None && ++s.AwayTicks >= Tuning.AwayLeaveTicks) Leave(i);
                    continue;
                }
                s.Muted &= commands[i].Held; // Released buttons work again.
                commands[i].Held &= ~s.Muted;
                commands[i].Pressed &= ~s.Muted;

                // Start: tap to pause, hold to leave.
                if ((commands[i].Held & Btn.Start) != 0)
                {
                    if (++s.StartHeld >= Tuning.StartHoldLeaveTicks)
                    {
                        Leave(i); commands[i] = default;
                        if (OccupiedCount == 0) { ToTitle(); return; } // The last player chose to go, so there is nothing to wait for.
                        continue;
                    }
                }
                else
                {
                    if (s.StartHeld > 0 && s.StartHeld <= Tuning.StartTapTicks)
                    {
                        if (Phase == GamePhase.Playing) _userPaused = !_userPaused; else anyPress = true;
                    }
                    s.StartHeld = 0;
                }
                anyPress |= (commands[i].Pressed & (Btn.Attack | Btn.Jump | Btn.Special | Btn.Guard | Btn.CycleHero)) != 0;
            }

            if (OccupiedCount > 0) _idleTicks = 0;
            else if (Phase != GamePhase.Title && ++_idleTicks >= Tuning.IdleResetTicks) ToTitle();
        }

        private void World(PlayerCommand[] commands)
        {
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i];
                if (!s.Occupied || s.Vital == Vital.Out) continue;
                s.InputIdleTicks = commands[i].Idle ? s.InputIdleTicks + 1 : 0;
                if ((commands[i].Pressed & Btn.CycleHero) != 0) Cycle(s);
                HeroControl.Tick(s, commands[i], this);
            }
            for (var i = 0; i < Fighters.Count; i++) if (!Fighters[i].IsHero) EnemyBrain.Tick(Fighters[i], this);
            for (var i = 0; i < Fighters.Count; i++) Motor.Move(Fighters[i], this);
            Motor.Separate(this);
            HitResolver.Resolve(this);
            HazardRules.Tick(this);
            Fighters.RemoveAll(f => !f.IsHero && f.State == FighterState.Dead && f.StateTicks > 45);
            PartyRules.Tick(this);

            // The stage goes before the all-down check: if the last enemy and the last hero fall together, heroes win.
            Stage.Tick();
            foreach (var s in Slots) if (s.Occupied && s.Vital != Vital.Out) Motor.Clamp(s.Body, this);
            if (Stage.Phase == StagePhase.Cleared)
            {
                // A moment to watch the boss tumble away before the scores.
                if (++_victoryTicks < Tuning.VictoryTicks) return;
                Results = Mvp.Build(Slots, Tuning);
                SetPhase(GamePhase.Results);
                return;
            }
            if (OccupiedCount > 0 && Paused == PauseReason.None && StandingCount == 0) SetPhase(GamePhase.Continue);
        }

        private void Cycle(PlayerSlot s)
        {
            if (s.Vital != Vital.Standing) return; // Works mid-attack too: only the four numbers and the picture change.
            s.HeroIndex = (s.HeroIndex + 1) % Heroes.Length;
            s.Body.Stats = Heroes[s.HeroIndex];
            Emit(SimEventType.HeroChanged, s.Body, null, s.HeroIndex);
        }

        // ---- Run flow ----

        /// <summary>Every level starts with a clean sheet: full health, empty bars and new scores. Seats and heroes are kept.</summary>
        private void StartRun(int level)
        {
            LevelIndex = level;
            Fighters.Clear(); Hazards.Clear();
            Stage.Restart(Training);
            Results = null; _userPaused = false; _victoryTicks = 0;
            SetPhase(GamePhase.Playing);
            foreach (var s in Slots) s.Vital = Vital.Out; // Or the first ones would land next to where the others stood at the end of the last level.
            foreach (var s in Slots)
            {
                s.Stats = default; s.LeftDuringWave = -1; s.Meter = 0;
                if (s.Occupied) PartyRules.DropIn(s, 1f, this);
            }
        }

        /// <summary>Unlimited. Everyone is back at full health and the enemies keep the damage already done.</summary>
        private void ContinueRun()
        {
            SetPhase(GamePhase.Playing);
            Hazards.Clear();
            foreach (var s in Slots)
                if (s.Occupied) { s.Vital = Vital.Out; PartyRules.DropIn(s, 1f, this); }
            foreach (var f in Fighters)
            {
                if (f.IsHero || !f.Alive || f.Armored) continue;
                f.Set(FighterState.Launched);
                f.Vel = new Vec3(f.Pos.X >= Stage.CameraX ? 6f : -6f, 5f, 0);
            }
            Emit(SimEventType.Continued, null, null, 0);
        }

        private void ToTitle()
        {
            Fighters.Clear(); Hazards.Clear(); LevelIndex = 0; Stage.Restart(Training); Results = null; _idleTicks = 0;
            foreach (var s in Slots) s.Stats = default;
            SetPhase(GamePhase.Title);
        }

        private void SetPhase(GamePhase p) { Phase = p; PhaseTicks = 0; }

        // ---- Used by the rules ----

        public int NextId() => _nextId++;

        public void Emit(SimEventType type, Fighter to, Fighter from, float value, Vec3? at = null)
        {
            var e = new SimEvent { Type = type, Id = to?.Id ?? 0, SourceId = from?.Id ?? 0, Pos = at ?? to?.Pos ?? default, Value = value };
            if (_ticking) Events.Add(e); else _betweenTicks.Add(e);
        }

        /// <summary>For things that are not fighters.</summary>
        public void Emit(SimEventType type, int id, Fighter from, float value, Vec3 at)
        {
            var e = new SimEvent { Type = type, Id = id, SourceId = from?.Id ?? 0, Pos = at, Value = value };
            if (_ticking) Events.Add(e); else _betweenTicks.Add(e);
        }

        public void AddMeter(Fighter hero, float amount)
        {
            var s = Slots[hero.Slot];
            s.Meter = Math.Min(Tuning.MeterMax, s.Meter + amount * Tuning.MeterGain);
        }

        public void Hurt(Fighter v, Fighter from, float damage)
        {
            var dealt = Math.Min(v.Hp, damage);
            v.Hp -= dealt;
            var scorer = from != null && from.IsHero ? Slots[from.Slot] : null;
            if (scorer != null) scorer.Stats.Damage += dealt;
            if (v.Hp > 0.001f) return;
            v.Hp = 0;
            if (v.IsHero) { PartyRules.GoDown(Slots[v.Slot], this); return; }
            v.Set(FighterState.Dead);
            if (scorer != null) scorer.Stats.KOs++;
            Emit(SimEventType.Ko, v, from, 0);
        }

        /// <summary>False with nothing to hit, or while a teammate's Ultimate is about to clear the same enemies.</summary>
        public bool UltimateIsUseful()
        {
            var teammateFiring = false;
            foreach (var s in Slots) teammateFiring |= s.Occupied && s.Body.State == FighterState.Ultimate && !s.Body.UltimateFired;
            foreach (var f in Fighters)
                if (!f.IsHero && f.Alive && (f.Armored || !teammateFiring) && Math.Abs(f.Pos.X - Stage.CameraX) <= Tuning.HalfWidth) return true;
            return false;
        }

        public void FireUltimate(PlayerSlot s)
        {
            Emit(SimEventType.UltimateFired, s.Body, s.Body, 0);
            Hazards.Clear();
            foreach (var f in Fighters)
            {
                if (f.IsHero || !f.Alive) continue;
                f.Freeze = 0;
                if (f.Armored) Emit(SimEventType.Hit, f, s.Body, Tuning.UltimateBossDamage);
                Hurt(f, s.Body, f.Armored ? Tuning.UltimateBossDamage : f.Hp);
                if (!f.Alive) f.Vel = new Vec3(f.Pos.X >= s.Body.Pos.X ? 7f : -7f, 8f, 0);
            }
        }
    }
}
