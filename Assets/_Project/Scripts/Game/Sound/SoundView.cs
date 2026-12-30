using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;

namespace PencilCase.Game.Sound
{
    /// <summary>
    /// Everything you hear. Like the other views it only reads the game: results of the rules come from events,
    /// and swings, jumps and warnings from comparing each fighter with how it was one tick ago.
    /// </summary>
    public sealed class SoundView : MonoBehaviour
    {
        private sealed class Memory
        {
            public FighterState State; public MoveDef Move; public int StateTicks, AirJumps, Seen;
            public float MoveTime; public bool Airborne;
        }

        private GameConfig _config;
        private CuePlayer _cues;
        private MusicPlayer _music;
        private readonly Dictionary<int, Memory> _memory = new Dictionary<int, Memory>();
        private readonly List<int> _gone = new List<int>();
        private readonly float[] _meters = new float[GameSim.MaxPlayers];
        private GamePhase _phase;
        private bool _paused, _help, _stamped;
        private int _tick;

        public Tune Playing => _music.Playing;
        public AudioClip Music => _music.Clip;
        public AudioClip Soloing => _music.Soloing;
        public int Count(Cue cue) => _cues.Count(cue);

        public void Init(GameConfig config)
        {
            _config = config;
            _cues = new CuePlayer(gameObject, config.sound);
            _music = new MusicPlayer(gameObject, config.sound);
        }

        /// <summary>Forget every fighter. Used when a different game starts, because ids begin again.</summary>
        public void Clear() => _memory.Clear();

        // ---- Once per game tick ----

        public void OnTick(GameSim sim)
        {
            foreach (var e in sim.Events) OnEvent(e, sim);

            _tick++;
            foreach (var f in sim.Fighters)
            {
                if (_memory.TryGetValue(f.Id, out var was)) Compare(f, was, sim); else _memory[f.Id] = was = new Memory();
                was.State = f.State; was.Move = f.Move; was.StateTicks = f.StateTicks; was.MoveTime = f.MoveTime;
                was.AirJumps = f.AirJumps; was.Airborne = f.Airborne; was.Seen = _tick;
            }
            _gone.Clear();
            foreach (var m in _memory) if (m.Value.Seen != _tick) _gone.Add(m.Key);
            foreach (var id in _gone) _memory.Remove(id);

            for (var i = 0; i < _meters.Length; i++)
            {
                var s = sim.Slots[i]; var full = sim.Tuning.MeterMax;
                if (s.Occupied && s.Meter >= full && _meters[i] < full) _cues.Play(Cue.MeterReady, Pan(s.Body.Pos, sim));
                _meters[i] = s.Meter;
            }

            var paused = sim.Paused != PauseReason.None;
            if (paused != _paused && sim.Phase == GamePhase.Playing) _cues.Play(Cue.Pause, 0f, paused ? 1f : 1.3f);
            _paused = paused;
            if (sim.Phase == GamePhase.Continue && _phase != GamePhase.Continue) _cues.Play(Cue.Oops);
            _phase = sim.Phase;
        }

        private void OnEvent(in SimEvent e, GameSim sim)
        {
            var pan = Pan(e.Pos, sim);
            switch (e.Type)
            {
                case SimEventType.Hit:
                    if (e.Id <= GameSim.MaxPlayers) // Enemy ids start after the heroes'.
                        _cues.Play(Cue.HeroHurt, pan);
                    else _cues.Play(e.Value >= Effects.BigHit ? Cue.HitHeavy : Cue.HitLight, pan);
                    break;
                case SimEventType.Blocked: _cues.Play(Cue.Block, pan); break;
                case SimEventType.Ko: _cues.Play(Cue.Ko, pan); break;
                case SimEventType.Downed: if (sim.Phase != GamePhase.Continue) _cues.Play(Cue.Downed, pan); break;
                case SimEventType.Revived: _cues.Play(Cue.Revived, pan); break;
                case SimEventType.Healed: _cues.Play(Cue.Heal, pan); break;
                case SimEventType.PickupSpawned: _cues.Play(Cue.Pickup, pan); break;
                case SimEventType.HeroChanged: _cues.Play(Cue.Swap, pan); break;
                case SimEventType.Joined: _cues.Play(Cue.Join); break;
                case SimEventType.Left: _cues.Play(Cue.Leave); break;
                case SimEventType.DroppedIn: _cues.Play(Cue.DropIn, pan); break;
                case SimEventType.UltimateStarted:
                    _cues.Play(Cue.UltimateStart, pan);
                    _music.Solo(_config.heroes[sim.Slots[e.Id - 1].HeroIndex].ultimateMusic);
                    break;
                case SimEventType.UltimateNotReady: _cues.Play(Cue.NotReady, pan); break;
                case SimEventType.UltimateFired: _cues.Play(Cue.UltimateFire); break;
                case SimEventType.BossAppeared: _cues.Play(Cue.BossAppear); break;
                case SimEventType.Go: _cues.Play(Cue.Go); break;
                // The boss, the Go arrow and the victory fanfare bring their own sound.
                case SimEventType.WaveStarted: if (!BossWave(sim)) _cues.Play(Cue.WaveStart); break;
                case SimEventType.WaveCleared: if (sim.Stage.Phase == StagePhase.WaveBreak) _cues.Play(Cue.WaveClear); break;
            }
        }

        private void Compare(Fighter f, Memory was, GameSim sim)
        {
            var pan = Pan(f.Pos, sim);
            // A state that starts over counts too, such as one spin straight after another.
            var began = f.State != was.State || f.Move != was.Move || f.StateTicks < was.StateTicks;
            var attacking = f.State == FighterState.Attack;
            if (f.IsHero)
            {
                if (attacking && began) Swing(f.Move.Id, pan);
                else if (f.State == FighterState.Dodge && began) _cues.Play(Cue.Dodge, pan);
                else if (f.State == FighterState.Free && f.Vel.Y > 0f)
                {
                    if (f.AirJumps < was.AirJumps) _cues.Play(Cue.Jump, pan, 1.25f);
                    else if (!was.Airborne) _cues.Play(Cue.Jump, pan);
                }
            }
            else if (attacking)
            {
                var boss = f.Def.Kind == EnemyKind.Boss;
                var strike = f.Move.Hits[0].From;
                if (began) _cues.Play(boss ? Cue.BossWindup : Cue.Windup, pan, f.Def.Kind == EnemyKind.Brute ? 0.75f : 1f);
                else if (was.MoveTime < strike && f.MoveTime >= strike)
                    _cues.Play(f.Move.Id == MoveId.BossCharge ? Cue.BossCharge : boss ? Cue.BossSlam : Cue.SwingBig, pan);
            }

            if (!was.Airborne || f.Airborne) return;
            var flopped = f.State == FighterState.Knockdown || f.State == FighterState.Dead || f.State == FighterState.Downed;
            _cues.Play(flopped ? Cue.Thud : Cue.Land, pan);
        }

        private void Swing(MoveId move, float pan)
        {
            switch (move)
            {
                case MoveId.Spin: _cues.Play(Cue.Spin, pan); break;
                case MoveId.Finisher: case MoveId.Launcher: case MoveId.Sweep: case MoveId.DashAttack: case MoveId.Air3: case MoveId.Dive:
                    _cues.Play(Cue.SwingBig, pan); break;
                default: _cues.Play(Cue.Swing, pan); break;
            }
        }

        private static bool BossWave(GameSim sim)
        {
            foreach (var g in sim.Stage.Arena.Waves[sim.Stage.WaveIndex].Groups) if (g.Kind == EnemyKind.Boss) return true;
            return false;
        }

        /// <summary>Only a hint of left and right: a couch is not a pair of headphones.</summary>
        private static float Pan(Vec3 at, GameSim sim) => Mathf.Clamp((at.X - sim.Stage.CameraX) / sim.Tuning.HalfWidth, -1f, 1f) * 0.45f;

        // ---- Once per frame ----

        /// <summary>TitleStamped is true from the moment "Fight!" lands on the title screen.</summary>
        public void Render(GameSim sim, bool help, bool titleStamped)
        {
            if (help != _help && sim.Phase == GamePhase.Title) _cues.Play(Cue.Page);
            _help = help;
            if (titleStamped && !_stamped) _cues.Play(Cue.Stamp);
            _stamped = titleStamped;
            _music.Render(Want(sim), Duck(sim));
        }

        private static Tune Want(GameSim sim)
        {
            if (sim.Phase == GamePhase.Title) return Tune.Title;
            if (sim.Phase == GamePhase.Results || sim.Stage.Phase == StagePhase.Cleared) return Tune.Victory;
            foreach (var f in sim.Fighters) if (!f.IsHero && f.Alive && f.Def.Kind == EnemyKind.Boss) return Tune.Boss;
            return Tune.Stage;
        }

        private static float Duck(GameSim sim)
        {
            if (sim.Paused != PauseReason.None) return 0.3f;
            if (sim.Phase == GamePhase.Continue) return 0.45f;
            return 1f; // Never during play: a dip in the middle of a fight sounds like the music breaking.
        }
    }
}
