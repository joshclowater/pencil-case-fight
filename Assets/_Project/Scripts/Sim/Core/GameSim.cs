using System;
using System.Collections.Generic;

namespace PencilCase.Sim
{
    public enum GamePhase { Title, Select, Intro, Playing, Continue, Results, Map }
    public enum PauseReason { None, Player, NobodyHere, AllControllersLost }
    public enum PauseItem { Resume, Controls, Exit }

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
        /// <summary>Whether starting from the title tells the story first.</summary>
        public readonly bool HasIntro;
        /// <summary>The run that is about to begin starts with the opening scene. Playing again from the results does not.</summary>
        public bool StoryNext { get; private set; }
        /// <summary>How long the opening scene has been running. It stands still while the game is paused.</summary>
        public int IntroTicks { get; private set; }
        /// <summary>True when this run began with the whole opening scene, so nobody has to be told again.</summary>
        public bool SawIntro { get; private set; }
        /// <summary>From 0 to 1 while somebody holds the button that skips the opening scene.</summary>
        public float SkipHeld { get; private set; }
        /// <summary>Somebody pressed something during the opening scene, so for a few seconds it says how to skip it.</summary>
        public bool SkipWanted => _skipShow > 0;
        /// <summary>Who that was, so that the right button can be shown.</summary>
        public int SkipBy { get; private set; }
        /// <summary>Which row of the pause menu is highlighted.</summary>
        public PauseItem PauseSelection { get; private set; }
        /// <summary>True while the Controls page is open inside the pause menu.</summary>
        public bool PauseControls { get; private set; }
        /// <summary>Who opened or last moved the pause menu, so that the right button can be shown.</summary>
        public int PauseBy { get; private set; }
        private const int SkipShown = 180;
        private int _skipShow;

        private readonly List<SimEvent> _betweenTicks = new List<SimEvent>();
        private bool _ticking, _userPaused;
        private int _nextId = 10, _idleTicks, _victoryTicks, _readyTicks;

        public Tuning Tuning => Content.Tuning;
        public GamePhase Phase { get; private set; }
        public int PhaseTicks { get; private set; }
        public List<MvpRow> Results { get; private set; }
        public TeamStats Team;

        /// <summary>Which level is being played, counting from 0. The title shows the first one.</summary>
        public int LevelIndex { get; private set; }
        public LevelDef Level => Content.Levels[Math.Min(LevelIndex, Content.Levels.Length - 1)];
        public bool IsLastLevel => LevelIndex >= Content.Levels.Length - 1;
        private readonly int _firstLevel;

        /// <summary>The furthest level that may be played: everything up to the first one that is not won yet.</summary>
        public int Reached { get; private set; }
        /// <summary>The level everybody is looking at on the map.</summary>
        public int MapLevel { get; private set; }
        /// <summary>The level that has just opened and is being coloured in on the map, or -1.</summary>
        public int MapOpens { get; private set; } = -1;
        /// <summary>The level that has just been won for the first time, and whose treasure comes home now, or -1.</summary>
        public int MapWon { get; private set; } = -1;
        /// <summary>A level has been picked and begins in a moment.</summary>
        public bool MapPicked { get; private set; }
        /// <summary>From 0 to 1 between picking a level and its beginning.</summary>
        public float MapGoing => MapPicked ? Math.Min(1f, _mapTicks / (float)Math.Max(1, Tuning.MapGoTicks)) : 0f;
        /// <summary>Choosing heroes leads back to the map instead of into a new game.</summary>
        public bool MapNext { get; private set; }
        private readonly HashSet<int> _won = new HashSet<int>();
        private int _mapTicks, _mapRest;

        public bool IsWon(int level) => _won.Contains(level);

        /// <summary>FirstLevel is where a new game begins, for trying out a later level. The opening scene belongs to the first one.</summary>
        public GameSim(GameContent content, HeroStats[] heroes, uint seed = 1, bool training = false, bool intro = false, int firstLevel = 0)
        {
            var problem = content.Validate();
            if (problem != null) throw new ArgumentException(problem);
            if (heroes == null || heroes.Length < MaxPlayers) throw new ArgumentException("Every player needs a hero of their own.");
            Content = content; Heroes = heroes; Training = training; HasIntro = intro && !training;
            _firstLevel = MathS.Clamp(firstLevel, 0, content.Levels.Length - 1);
            Reached = _firstLevel;
            Random = new SimRandom(seed);
            for (var i = 0; i < MaxPlayers; i++) Slots[i] = new PlayerSlot(i);
            Stage = new StageDirector(this);
            Stage.Restart(training);
        }

        /// <summary>Follows Inspector edits made while playing. Without any level there would be nothing to play on.</summary>
        public void UseContent(GameContent content)
        {
            if (content?.Levels == null || content.Levels.Length == 0) return;
            Content = content; var last = content.Levels.Length - 1;
            Reached = Math.Min(Reached, last); MapLevel = Math.Min(MapLevel, last);
            if (MapOpens > last) MapOpens = -1;
            if (MapWon > last) MapWon = -1;
        }

        // ---- Seats ----

        public int OccupiedCount { get { var n = 0; foreach (var s in Slots) if (s.Occupied) n++; return n; } }
        public int StandingCount { get { var n = 0; foreach (var s in Slots) if (s.Standing) n++; return n; } }

        public PauseReason Paused
        {
            get
            {
                if (Phase == GamePhase.Title || Phase == GamePhase.Select || Phase == GamePhase.Results || Phase == GamePhase.Map) return PauseReason.None;
                if (OccupiedCount == 0) return PauseReason.NobodyHere;
                var here = false;
                foreach (var s in Slots) here |= s.Occupied && !s.Away;
                if (!here) return PauseReason.AllControllersLost;
                return _userPaused ? PauseReason.Player : PauseReason.None;
            }
        }

        /// <summary>Takes a seat. A negative hero, or one that is taken, becomes the first one nobody is using.</summary>
        public bool Join(int slot, int hero = -1)
        {
            var s = Slots[slot];
            if (s.Occupied) return false;
            var leftThisWave = Phase == GamePhase.Playing && Stage.Locked && s.LeftDuringWave == Stage.WaveSerial;
            s.Occupied = true; s.Away = false; s.AwayTicks = 0; s.StartHeld = 0; s.Meter = 0; s.Streak = 0;
            if (s.LeftDuringWave != Stage.WaveSerial) s.Stats = default; // A quick rejoin keeps its score; a new player starts fresh.
            s.HeroIndex = hero >= 0 && Holder(hero % Heroes.Length, s) == null ? hero % Heroes.Length : FreeHero(s);
            s.Ready = false; s.Browsing = true; s.MovedOnTicks = 0; s.HeroBefore = -1;
            s.Muted = (Btn)0xFF;
            s.Vital = Vital.Standing;
            s.Buffer.Clear();
            Emit(SimEventType.Joined, s.Body, null, slot);
            switch (Phase)
            {
                case GamePhase.Title: ToSelect(); break;
                case GamePhase.Select: break; // Picks a hero first.
                case GamePhase.Intro: break; // The hero is in the scene already, and simply stays when it ends.
                case GamePhase.Playing:
                    if (leftThisWave && OccupiedCount > 1) PartyRules.EnterOut(s, this); else PartyRules.DropIn(s, 1f, this);
                    break;
                case GamePhase.Continue: ContinueRun(); break;
                case GamePhase.Results: case GamePhase.Map: break; // Seat reserved. The hero appears when the next level begins.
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
            if (OccupiedCount == 0) { _userPaused = false; PauseControls = false; PauseSelection = PauseItem.Resume; }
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

        /// <summary>
        /// Who else has this hero, or null. While choosing, everyone may look at every free hero and only being ready claims one:
        /// otherwise four players would hold all four and nobody could change.
        /// </summary>
        public PlayerSlot Holder(int hero, PlayerSlot asking)
        {
            foreach (var s in Slots)
                if (s != asking && s.Occupied && s.HeroIndex == hero && (Phase != GamePhase.Select || s.Ready)) return s;
            return null;
        }

        /// <summary>The next hero in this direction that nobody else has, or the same one when all are taken.</summary>
        private int NextHero(PlayerSlot s, int step)
        {
            for (var n = 1; n < Heroes.Length; n++)
            {
                var h = ((s.HeroIndex + step * n) % Heroes.Length + Heroes.Length) % Heroes.Length;
                if (Holder(h, s) == null) return h;
            }
            return s.HeroIndex;
        }

        /// <summary>Whether there is another hero this player could change to.</summary>
        public bool CanChangeHero(PlayerSlot s) => NextHero(s, 1) != s.HeroIndex;

        // ---- Tick ----

        public void Tick(PlayerCommand[] commands)
        {
            Events.Clear();
            Events.AddRange(_betweenTicks);
            _betweenTicks.Clear();
            _ticking = true;
            PhaseTicks++;
            Session(commands, out var anyPress, out var pauseToggled);
            switch (Phase)
            {
                case GamePhase.Select: Choose(commands); break;
                case GamePhase.Playing:
                    if (Paused == PauseReason.None) { if (!pauseToggled) World(commands); }
                    else if (Paused == PauseReason.Player && !pauseToggled) PauseMenu(commands);
                    break;
                case GamePhase.Intro:
                    if (Paused == PauseReason.None) { if (!pauseToggled) Intro(commands); }
                    else if (Paused == PauseReason.Player && !pauseToggled) PauseMenu(commands);
                    break;
                case GamePhase.Continue: if (anyPress && PhaseTicks > Tuning.ContinueLockTicks) ContinueRun(); break;
                case GamePhase.Results: if (anyPress && PhaseTicks > Tuning.ResultsLockTicks) ToMap(); break;
                case GamePhase.Map: Map(commands); break;
            }
            _ticking = false;
        }

        /// <summary>Between two levels nothing is paused, but when every controller is lost the seats wait here too, or a flat battery would empty the map.</summary>
        private bool AllLostOnTheWay
        {
            get
            {
                if (Phase != GamePhase.Map && Phase != GamePhase.Results && !(Phase == GamePhase.Select && MapNext)) return false;
                foreach (var s in Slots) if (s.Occupied && !s.Away) return false;
                return true;
            }
        }

        private void Session(PlayerCommand[] commands, out bool anyPress, out bool pauseToggled)
        {
            anyPress = false; pauseToggled = false;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i];
                if (!s.Occupied) { commands[i] = default; continue; }
                if (s.Away)
                {
                    commands[i] = default;
                    if (Paused == PauseReason.None && !AllLostOnTheWay && ++s.AwayTicks >= Tuning.AwayLeaveTicks) Leave(i);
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
                        if (Phase == GamePhase.Playing || Phase == GamePhase.Intro)
                        {
                            if (!pauseToggled) { pauseToggled = true; if (_userPaused) Resume(commands); else OpenPause(i, commands); }
                        }
                        else anyPress = true;
                        if (Phase == GamePhase.Select || Phase == GamePhase.Map) commands[i].Pressed |= Btn.Jump; // Menu works like A there.
                    }
                    s.StartHeld = 0;
                }
                anyPress |= (commands[i].Pressed & (Btn.Attack | Btn.Jump | Btn.Special | Btn.Guard | Btn.CycleHero)) != 0;
            }

            if (OccupiedCount > 0) _idleTicks = 0;
            else if (Phase != GamePhase.Title && ++_idleTicks >= Tuning.IdleResetTicks) ToTitle();
        }

        private void OpenPause(int by, PlayerCommand[] commands)
        {
            _userPaused = true; PauseSelection = PauseItem.Resume; PauseControls = false; PauseBy = by;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i];
                if (!s.Occupied) continue;
                s.Browsing = true;
                s.Muted |= commands[i].Held;
            }
        }

        private void Resume(PlayerCommand[] commands)
        {
            _userPaused = false; PauseControls = false; PauseSelection = PauseItem.Resume;
            for (var i = 0; i < MaxPlayers; i++) if (Slots[i].Occupied) Slots[i].Muted |= commands[i].Held;
        }

        private void PauseMenu(PlayerCommand[] commands)
        {
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i]; var c = commands[i];
                if (!s.Occupied || s.Away) continue;
                if (PauseControls)
                {
                    if ((c.Pressed & Btn.Guard) != 0)
                    {
                        PauseBy = i; PauseControls = false;
                        foreach (var o in Slots) o.Browsing = true;
                        return;
                    }
                    continue;
                }
                var push = Math.Abs(c.MoveZ);
                // One step per push, clamped at the ends so tapping up from Resume never wraps onto Exit.
                if (push > 0.6f && !s.Browsing)
                {
                    s.Browsing = true;
                    var next = (PauseItem)MathS.Clamp((int)PauseSelection - Math.Sign(c.MoveZ), 0, (int)PauseItem.Exit);
                    if (next != PauseSelection) { PauseSelection = next; PauseBy = i; }
                }
                else if (push < 0.35f) s.Browsing = false;

                if ((c.Pressed & Btn.Guard) != 0) { Resume(commands); return; }
                if ((c.Pressed & Btn.Jump) != 0)
                {
                    PauseBy = i;
                    switch (PauseSelection)
                    {
                        case PauseItem.Resume: Resume(commands); return;
                        case PauseItem.Controls: PauseControls = true; return;
                        case PauseItem.Exit: ExitToTitle(); return;
                    }
                }
            }
        }

        private void ExitToTitle()
        {
            foreach (var s in Slots)
            {
                if (!s.Occupied) continue;
                s.Occupied = false; s.Away = false; s.BeingRevived = false; s.StartHeld = 0;
                s.Buffer.Clear();
            }
            _userPaused = false; PauseControls = false; PauseSelection = PauseItem.Resume;
            ToTitle();
        }

        private void World(PlayerCommand[] commands)
        {
            if (Stage.Phase != StagePhase.Cleared) Team.Ticks++;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i];
                if (!s.Occupied || s.Vital == Vital.Out) continue;
                if (s.StreakTicks > 0 && --s.StreakTicks == 0) s.Streak = 0;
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
                Win();
                SetPhase(GamePhase.Results);
                return;
            }
            if (OccupiedCount > 0 && Paused == PauseReason.None && StandingCount == 0) SetPhase(GamePhase.Continue);
        }

        private void Cycle(PlayerSlot s)
        {
            if (s.Vital != Vital.Standing) return; // Works mid-attack too: only the four numbers and the picture change.
            var next = NextHero(s, 1);
            if (next == s.HeroIndex) { Emit(SimEventType.HeroTaken, s.Body, null, next); return; }
            s.HeroIndex = next;
            s.Body.Stats = Heroes[s.HeroIndex];
            Emit(SimEventType.HeroChanged, s.Body, null, s.HeroIndex);
        }

        // ---- Choosing heroes ----

        /// <summary>Everyone who is here has chosen. Players with a lost controller do not hold up the rest.</summary>
        public bool AllReady
        {
            get
            {
                var any = false;
                foreach (var s in Slots)
                {
                    if (!s.Occupied || s.Away) continue;
                    if (!s.Ready) return false;
                    any = true;
                }
                return any;
            }
        }

        /// <summary>The next press of A starts the run.</summary>
        public bool CanBegin => Phase == GamePhase.Select && AllReady && _readyTicks > Tuning.SelectLockTicks;

        private void Choose(PlayerCommand[] commands)
        {
            if (OccupiedCount == 0) { ToTitle(); return; }
            var begin = false;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i]; var c = commands[i];
                if (!s.Occupied || s.Away) continue;
                if (s.MovedOnTicks > 0) s.MovedOnTicks--;
                float x = Math.Abs(c.MoveX), z = Math.Abs(c.MoveZ), push = Math.Max(x, z);
                // One step per push: the stick has to come back before it counts again.
                if (push > 0.6f && !s.Browsing) { s.Browsing = true; Browse(s, x >= z ? Math.Sign(c.MoveX) : -Math.Sign(c.MoveZ)); }
                else if (push < 0.35f) s.Browsing = false;
                if ((c.Pressed & Btn.CycleHero) != 0) Browse(s, 1);

                if ((c.Pressed & Btn.Guard) != 0)
                {
                    if (!s.Ready && MapNext)
                    {
                        if (PhaseTicks <= Tuning.SelectLockTicks) continue; // Somebody else wanted to come here in the same moment.
                        BackToMap(); return;
                    }
                    if (!s.Ready) { Leave(i); continue; }
                    s.Ready = false;
                    Emit(SimEventType.Unreadied, s.Body, null, s.HeroIndex);
                }
                else if ((c.Pressed & Btn.Jump) != 0)
                {
                    if (s.Ready) begin |= CanBegin;
                    else if (s.MovedOnTicks > 0) Emit(SimEventType.HeroTaken, s.Body, null, s.HeroIndex);
                    else Claim(s);
                }
            }
            if (OccupiedCount == 0) { ToTitle(); return; }
            _readyTicks = AllReady ? _readyTicks + 1 : 0;
            if (begin && AllReady) Begin();
        }

        /// <summary>Nobody else can have this hero now, so whoever was looking at it moves on to the next free one.</summary>
        private void Claim(PlayerSlot s)
        {
            s.Ready = true;
            Emit(SimEventType.Readied, s.Body, null, s.HeroIndex);
            foreach (var o in Slots)
            {
                if (o == s || !o.Occupied || o.Ready || o.HeroIndex != s.HeroIndex) continue;
                Browse(o, 1);
                o.MovedOnTicks = Tuning.SelectLockTicks;
            }
        }

        private void Browse(PlayerSlot s, int step)
        {
            if (s.Ready) return;
            var next = NextHero(s, step);
            if (next == s.HeroIndex) return;
            s.HeroIndex = next; s.MovedOnTicks = 0;
            Emit(SimEventType.Browsed, s.Body, null, step);
        }

        /// <summary>Starts the run with whoever is here. Anyone who had not chosen yet gets a hero nobody else has.</summary>
        public void Begin()
        {
            if (Phase != GamePhase.Select) return;
            foreach (var s in Slots)
            {
                if (!s.Occupied || s.Ready) continue;
                foreach (var o in Slots) if (o != s && o.Occupied && o.HeroIndex == s.HeroIndex) { s.HeroIndex = FreeHero(s); break; }
            }
            if (MapNext) ShowMap(MapLevel, false); else if (StoryNext) StartIntro(); else StartRun(LevelIndex);
        }

        // ---- The map between two levels ----

        /// <summary>The level counts as won from the moment the scores appear, and the one after it is open.</summary>
        private void Win()
        {
            MapWon = _won.Add(LevelIndex) ? LevelIndex : -1;
            MapOpens = LevelIndex == Reached && !IsLastLevel ? ++Reached : -1;
        }

        /// <summary>
        /// After the scores. Everybody already looks at what comes next, so one more press simply goes on: to the first level that is not
        /// won yet, and when all of them are, to the one after this. After the last level everybody stays there, in front of what is still to come.
        /// </summary>
        private void ToMap()
        {
            var next = LevelIndex + 1;
            while (next <= Reached && IsWon(next)) next++;
            if (next > Reached) for (next = 0; next <= Reached && IsWon(next);) next++;
            ShowMap(next <= Reached ? next : IsLastLevel ? LevelIndex : LevelIndex + 1, true);
        }

        private void ShowMap(int level, bool news)
        {
            if (!news) MapWon = MapOpens = -1;
            Fighters.Clear(); Hazards.Clear();
            MapLevel = level; MapPicked = MapNext = false; _mapTicks = _mapRest = 0; Results = null;
            foreach (var s in Slots) { s.Ready = false; s.Browsing = true; Quiet(s); } // The press that led here picks nothing.
            SetPhase(GamePhase.Map);
        }

        /// <summary>Whatever is held now does nothing until it is let go, except that holding Menu still leads out of the game. Its tap does not count any more.</summary>
        private void Quiet(PlayerSlot s) { s.Muted = (Btn)0xFF & ~Btn.Start; DropTap(s); }
        private void DropTap(PlayerSlot s) { if (s.StartHeld > 0) s.StartHeld = Math.Max(s.StartHeld, Tuning.StartTapTicks + 1); }

        /// <summary>The news has been told: the treasure is home and the next place is coloured in. Nobody can skip it, or those who hammer on the buttons would never see it.</summary>
        public bool MapReady => Phase == GamePhase.Map && PhaseTicks > (MapWon >= 0 ? Tuning.MapOpenTicks : Tuning.MapLockTicks);
        public bool CanPick => MapReady && !MapPicked && _mapRest == 0;

        /// <summary>One marker for everybody, and everybody may move it, one place for every push.</summary>
        private void Map(PlayerCommand[] commands)
        {
            if (_mapRest > 0) _mapRest--;
            for (var i = 0; i < MaxPlayers; i++)
            {
                var s = Slots[i]; var c = commands[i];
                if (!s.Occupied || s.Away) continue;
                float x = c.MoveX, z = c.MoveZ, push = Math.Max(Math.Abs(x), Math.Abs(z));
                if (push < 0.35f) s.Browsing = false;
                else if (push > 0.6f && (!MapReady || MapPicked)) s.Browsing = true; // It has to come back first before it counts.
                if (MapPicked)
                {
                    // There is no way back out of a level, so for a moment everybody can still call it off.
                    if ((c.Pressed & Btn.Guard) == 0) continue;
                    MapPicked = false; _mapRest = Tuning.MapCallOffTicks; Emit(SimEventType.MapUnpicked, s.Body, null, MapLevel); return;
                }
                if (!CanPick) { Hop(s, c); continue; }
                if (push > 0.6f && !s.Browsing) { s.Browsing = true; Look(s, x, z); if (_mapRest > 0) return; }
                if ((c.Pressed & Btn.Jump) != 0) { MapPicked = true; _mapTicks = 0; Emit(SimEventType.MapPicked, s.Body, null, MapLevel); return; }
                if ((c.Pressed & Btn.Guard) != 0) { ChooseAgain(); return; }
                Hop(s, c);
            }
            if (MapPicked && ++_mapTicks >= Tuning.MapGoTicks) StartRun(MapLevel);
        }

        /// <summary>To the neighbour that lies most in this direction on the map. A push towards a place that is still closed only shakes it.</summary>
        private void Look(PlayerSlot s, float x, float z)
        {
            var best = -1; var most = 0.35f; var here = Content.Levels[MapLevel];
            foreach (var to in new[] { MapLevel + 1, MapLevel - 1 })
            {
                if (to < 0 || to >= Content.Levels.Length) continue;
                float dx = Content.Levels[to].MapX - here.MapX, dy = Content.Levels[to].MapY - here.MapY, far = (float)Math.Sqrt(dx * dx + dy * dy);
                if (far < 1f) { dx = to - MapLevel; dy = 0f; far = 1f; } // Nobody has given it a place yet.
                var along = (dx * x + dy * z) / (far * (float)Math.Sqrt(x * x + z * z));
                if (along > most) { most = along; best = to; }
            }
            if (best < 0 && Math.Abs(x) < Math.Abs(z)) return;
            if (best < 0) best = MapLevel + Math.Sign(x); // Off the end of the path: -1, or one more than there are levels.
            if (best < 0 || best > Reached) { Emit(SimEventType.MapClosed, s.Body, null, best); return; }
            MapLevel = best; _mapRest = Tuning.MapRestTicks;
            Emit(SimEventType.MapMoved, s.Body, null, best);
        }

        /// <summary>No press is ever for nothing: at least its hero jumps.</summary>
        private void Hop(PlayerSlot s, PlayerCommand c)
        {
            if ((c.Pressed & (Btn.Attack | Btn.Jump | Btn.Special | Btn.Guard | Btn.CycleHero)) != 0) Emit(SimEventType.MapHop, s.Body, null, 0);
        }

        /// <summary>Back to choosing heroes, and from there to the map again.</summary>
        private void ChooseAgain()
        {
            MapNext = true; StoryNext = false; _readyTicks = 0;
            foreach (var s in Slots) { s.Ready = false; s.Browsing = true; s.MovedOnTicks = 0; s.HeroBefore = s.Occupied ? s.HeroIndex : -1; Quiet(s); }
            SetPhase(GamePhase.Select);
        }

        /// <summary>Whoever had not chosen a new hero keeps the one from before, unless somebody has taken it. Only looking at heroes changes nothing.</summary>
        private void BackToMap()
        {
            foreach (var s in Slots)
                if (s.Occupied && !s.Ready && s.HeroBefore >= 0 && Holder(s.HeroBefore, s) == null) { s.HeroIndex = s.HeroBefore; s.Ready = true; }
            Begin();
        }

        // ---- Run flow ----

        /// <summary>Before every new game, which always begins with an empty map. Players keep their seat.</summary>
        private void ToSelect()
        {
            StoryNext = HasIntro && _firstLevel == 0; MapNext = false;
            if (_firstLevel != LevelIndex) { LevelIndex = _firstLevel; Fighters.Clear(); Hazards.Clear(); Stage.Restart(Training); } // Otherwise the title already shows a fresh one.
            Results = null; _userPaused = false; PauseControls = false; PauseSelection = PauseItem.Resume; _readyTicks = 0;
            foreach (var s in Slots) { s.Ready = false; s.Browsing = true; s.MovedOnTicks = 0; }
            SetPhase(GamePhase.Select);
        }

        /// <summary>Every level starts with a clean sheet: full health, empty bars and new scores. Seats and heroes are kept.</summary>
        private void StartRun(int level)
        {
            LevelIndex = level;
            Prepare(GamePhase.Playing);
            foreach (var s in Slots) DropTap(s); // A tap on Menu that was meant for the map must not pause the level.
            foreach (var s in Slots) s.Vital = Vital.Out; // Or the first ones would land next to where the others stood at the end of the last level.
            foreach (var s in Slots) if (s.Occupied) PartyRules.DropIn(s, 1f, this);
        }

        private void Prepare(GamePhase next)
        {
            Fighters.Clear(); Hazards.Clear();
            Stage.Restart(Training);
            Results = null; Team = default; _userPaused = false; PauseControls = false; PauseSelection = PauseItem.Resume; _victoryTicks = 0; SawIntro = false; MapPicked = false;
            SetPhase(next);
            foreach (var s in Slots) { s.Stats = default; s.LeftDuringWave = -1; s.Meter = 0; s.Streak = 0; }
        }

        /// <summary>The world waits while the story is told. What happens in it is up to the view; the rules only keep the time.</summary>
        private void StartIntro()
        {
            Prepare(GamePhase.Intro);
            StoryNext = false; IntroTicks = _skipShow = 0; SkipHeld = 0f;
            foreach (var s in Slots) s.Muted = (Btn)0xFF; // The press that ended the choosing is not a wish to skip.
        }

        private void Intro(PlayerCommand[] commands)
        {
            IntroTicks++; if (_skipShow > 0) _skipShow--;
            var holding = false;
            for (var i = 0; i < MaxPlayers; i++)
            {
                if (!Slots[i].Occupied) continue;
                var holds = (commands[i].Held & Btn.Jump) != 0; holding |= holds;
                if (holds || commands[i].Pressed != 0) { _skipShow = SkipShown; SkipBy = i; }
            }
            SkipHeld = holding ? SkipHeld + 1f / Math.Max(1, Tuning.IntroSkipTicks) : 0f;
            if (SkipHeld >= 0.999f || IntroTicks >= Tuning.IntroTicks) EndIntro(IntroTicks >= Tuning.IntroTicks);
        }

        /// <summary>The heroes already stand where the scene left them, on the very spots they would otherwise drop onto.</summary>
        private void EndIntro(bool whole)
        {
            SetPhase(GamePhase.Playing);
            SawIntro = whole; SkipHeld = 0f;
            foreach (var s in Slots) if (s.Occupied) s.Vital = Vital.Out; // Nobody stands anywhere yet, so nobody is in the way.
            foreach (var s in Slots)
            {
                if (!s.Occupied) continue;
                PartyRules.DropIn(s, 1f, this, true);
                s.Muted = (Btn)0xFF; // The button that skipped the scene must not also jump.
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
            _won.Clear(); Reached = _firstLevel; MapWon = MapOpens = -1; MapPicked = MapNext = false; // A new game.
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

        /// <summary>One more for the scores. A streak goes on until its hero is hurt or takes too long to hit again.</summary>
        public void CountHit(Fighter hero)
        {
            var s = Slots[hero.Slot];
            s.Stats.Hits++; s.Streak++; s.StreakTicks = Tuning.StreakTicks;
            s.Stats.BestStreak = Math.Max(s.Stats.BestStreak, s.Streak);
            Team.Hits++; Team.BestStreak = Math.Max(Team.BestStreak, s.Streak);
        }

        public void Hurt(Fighter v, Fighter from, float damage)
        {
            if (v.IsHero) Slots[v.Slot].Streak = 0;
            var dealt = Math.Min(v.Hp, damage);
            v.Hp -= dealt;
            var scorer = from != null && from.IsHero ? Slots[from.Slot] : null;
            if (scorer != null) scorer.Stats.Damage += dealt;
            if (v.Hp > 0.001f) return;
            v.Hp = 0;
            if (v.IsHero) { PartyRules.GoDown(Slots[v.Slot], this); return; }
            v.Set(FighterState.Dead);
            if (scorer != null) { scorer.Stats.KOs++; Team.KOs++; }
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
                CountHit(s.Body);
                if (f.Armored) Emit(SimEventType.Hit, f, s.Body, Tuning.UltimateBossDamage);
                Hurt(f, s.Body, f.Armored ? Tuning.UltimateBossDamage : f.Hp);
                if (!f.Alive) f.Vel = new Vec3(f.Pos.X >= s.Body.Pos.X ? 7f : -7f, 8f, 0);
            }
        }
    }
}
