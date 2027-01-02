using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Game.Hud;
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

        /// <summary>The Captain borrows the boss's sounds, a size smaller.</summary>
        private const float CaptainPitch = 1.25f;
        /// <summary>Ticks between two little hops, however many hoppers there are, so a crowd does not chatter.</summary>
        private const int HopGap = 24;

        private GameConfig _config;
        private CuePlayer _cues;
        private MusicPlayer _music;
        private readonly Dictionary<int, Memory> _memory = new Dictionary<int, Memory>();
        private readonly List<int> _gone = new List<int>();
        private readonly float[] _meters = new float[GameSim.MaxPlayers];
        private GamePhase _phase;
        private PauseReason _pauseReason;
        private PauseItem _pauseItem;
        private bool _paused, _pauseControls, _help, _stamped;
        private int _stamps, _papers;
        private int _tick, _lastHop = -HopGap;
        private FanDef[] _fans;
        private bool[] _gusts;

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

        private bool _told;

        public System.Action<AudioClip, float, float, float> Heard { set => _cues.Heard = value; }

        /// <summary>For the opening scene, which has sounds but no events.</summary>
        public void Play(Cue cue, float pan, float pitch) => _cues.Play(cue, pan, pitch);

        // ---- Once per game tick ----

        public void OnTick(GameSim sim)
        {
            foreach (var e in sim.Events) OnEvent(e, sim);

            _tick++;
            foreach (var f in sim.Fighters)
            {
                if (_memory.TryGetValue(f.Id, out var was)) Compare(f, was, sim);
                else
                {
                    _memory[f.Id] = was = new Memory();
                    if (!f.IsHero && f.Def.Rank == EnemyRank.Captain) _cues.Play(Cue.BossAppear, 0f, CaptainPitch);
                }
                was.State = f.State; was.Move = f.Move; was.StateTicks = f.StateTicks; was.MoveTime = f.MoveTime;
                was.AirJumps = f.AirJumps; was.Airborne = f.Airborne; was.Seen = _tick;
            }
            _gone.Clear();
            foreach (var m in _memory) if (m.Value.Seen != _tick) _gone.Add(m.Key);
            foreach (var id in _gone) _memory.Remove(id);

            Magnets(sim);
            for (var i = 0; i < _meters.Length; i++)
            {
                var s = sim.Slots[i]; var full = sim.Tuning.MeterMax;
                if (s.Occupied && s.Meter >= full && _meters[i] < full) _cues.Play(Cue.MeterReady, Pan(s.Body.Pos, sim));
                _meters[i] = s.Meter;
            }

            var paused = sim.Paused != PauseReason.None;
            if (paused != _paused && (sim.Phase == GamePhase.Playing || sim.Phase == GamePhase.Intro)) _cues.Play(Cue.Pause, 0f, paused ? 1f : 1.3f);
            if (sim.Paused == PauseReason.Player && _pauseReason == PauseReason.Player)
            {
                if (sim.PauseSelection != _pauseItem) _cues.Play(Cue.Swap);
                if (sim.PauseControls != _pauseControls) _cues.Play(Cue.Page);
            }
            else if (_pauseReason == PauseReason.Player && sim.Phase == GamePhase.Title) _cues.Play(Cue.Page);
            _paused = paused; _pauseReason = sim.Paused; _pauseItem = sim.PauseSelection; _pauseControls = sim.PauseControls;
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
                    else if (!Happened(SimEventType.Resisted, e.Id, sim, e.SourceId)) // Then the clank is all you hear.
                        _cues.Play(e.Value >= Effects.BigHit ? Cue.HitHeavy : Cue.HitLight, pan);
                    break;
                case SimEventType.Resisted: _cues.Play(Cue.Clank, pan, e.Value >= Effects.BigHit ? 0.8f : 1f); break;
                case SimEventType.Bonked: _cues.Play(Cue.Bonk, pan); break;
                case SimEventType.BossEnraged: _cues.Play(Cue.Roar, pan, VoiceOf(e.Id, sim)); break;
                case SimEventType.Bounced: _cues.Play(OnJello(e.Pos, sim) ? Cue.Jiggle : Cue.Boing, pan); break;
                case SimEventType.BlockHit: _cues.Play(Cue.Crack, pan); break;
                case SimEventType.BlockBroken:
                    // A carton is soft, and there is milk in it.
                    var milk = sim.Level.Stage.Blocks[(int)e.Value].Kind == BlockKind.MilkCarton;
                    _cues.Play(Cue.Smash, pan, milk ? 0.78f : sim.Level.Stage.Blocks[(int)e.Value].Kind == BlockKind.CrackerPack ? 1.2f : 1f);
                    if (milk) _cues.Play(Cue.Splat, pan, 0.75f);
                    break;
                case SimEventType.HazardSpawned: Appear((HazardKind)(int)e.Value, pan); break;
                case SimEventType.HazardLanded: if (Meat((HazardKind)(int)e.Value, out var heavy)) _cues.Play(Cue.Squish, pan, heavy ? 0.7f : 1f); else _cues.Play(Cue.Splat, pan); break;
                case SimEventType.HazardReturned: Meat((HazardKind)(int)e.Value, out var mega); _cues.Play(Cue.Bat, pan, mega ? 0.82f : 1f); break;
                case SimEventType.StageCleared: if (_config.art.diorama.Level(sim.LevelIndex).Find("Lid") != null) _cues.Play(Cue.Cloche); break;
                // Chalk bursts, paper crumples.
                case SimEventType.HazardBatted: _cues.Play(Paper((HazardKind)(int)e.Value) ? Cue.Page : Cue.Splat, pan, 1.3f); break;
                case SimEventType.Blocked: _cues.Play(Cue.Block, pan); break;
                case SimEventType.Ko: _cues.Play(Cue.Ko, pan); break;
                case SimEventType.Downed: if (sim.Phase != GamePhase.Continue) _cues.Play(Cue.Downed, pan); break;
                case SimEventType.Revived: _cues.Play(Cue.Revived, pan); break;
                case SimEventType.Healed: _cues.Play(Cue.Heal, pan); break;
                case SimEventType.PickupSpawned: _cues.Play(Cue.Pickup, pan); break;
                case SimEventType.HeroChanged: _cues.Play(Cue.Swap, pan); break;
                case SimEventType.Browsed: _cues.Play(Cue.Swap, Seat(e.Id)); break;
                case SimEventType.Readied: _cues.Play(Cue.Stamp, Seat(e.Id)); break;
                case SimEventType.Unreadied: _cues.Play(Cue.Page, Seat(e.Id)); break;
                case SimEventType.HeroTaken: _cues.Play(Cue.NotReady, sim.Phase == GamePhase.Select ? Seat(e.Id) : pan); break;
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
                // A boss, the Go arrow and the victory fanfare bring their own sound.
                case SimEventType.WaveStarted: if (!BossWave(sim)) _cues.Play(Cue.WaveStart); break;
                case SimEventType.WaveCleared: if (sim.Stage.Phase == StagePhase.WaveBreak) _cues.Play(Cue.WaveClear); break;
            }
        }

        private void Appear(HazardKind kind, float pan)
        {
            switch (kind)
            {
                case HazardKind.Chalk: _cues.Play(Cue.Throw, pan); break;
                case HazardKind.Meatball: _cues.Play(Cue.Throw, pan, 0.85f); break;
                case HazardKind.MegaMeatball: _cues.Play(Cue.Throw, pan, 0.6f); break;
                case HazardKind.SizzleWave: _cues.Play(Cue.Sizzle, pan); break;
                case HazardKind.PaperPlane: case HazardKind.DetentionSlip: _cues.Play(Cue.Whoosh, pan); break;
                case HazardKind.Marker: _cues.Play(Cue.Roll, pan); break;
                case HazardKind.InkWave: _cues.Play(Cue.Ink, pan); break;
                case HazardKind.WhistleWave: _cues.Play(Cue.Whistle, pan); break; // Once for every ring, so once for every jump.
                case HazardKind.FeltEraser: _cues.Play(Cue.Slide, pan); break;
                case HazardKind.TennisBall: _cues.Play(Cue.Tumble, pan); break;
                case HazardKind.Apple: _cues.Play(Cue.Tumble, pan, 0.62f); break; // Heavier and not hollow, so lower and duller than the ball.
            }
        }

        private static bool Paper(HazardKind kind) => kind == HazardKind.PaperPlane || kind == HazardKind.DetentionSlip;

        private static bool Meat(HazardKind kind, out bool mega) { mega = kind == HazardKind.MegaMeatball; return mega || kind == HazardKind.Meatball; }

        private static bool OnJello(Vec3 at, GameSim sim)
        {
            foreach (var p in sim.Stage.Pads) if (Mathf.Abs(p.X - at.X) < p.Half + 0.6f && Mathf.Abs(p.Z - at.Z) < p.Half + 0.6f) return p.Kind != PadKind.Eraser;
            return false;
        }

        /// <summary>
        /// The locker magnets and the steam vents on the screen, at the start of each gust. Those that start together make one sound
        /// from between them. One that comes into sight halfway through a gust waits for its next one.
        /// </summary>
        private void Magnets(GameSim sim)
        {
            var fans = sim.Stage.Fans; var fresh = fans != _fans;
            if (fresh) { _fans = fans; _gusts = new bool[fans.Length]; }
            int starting = 0, vents = 0; float pan = 0f, force = 0f, steam = 0f;
            for (var i = 0; i < fans.Length; i++)
            {
                var gust = sim.Stage.Blowing(fans[i]); var began = gust && !_gusts[i] && !fresh;
                _gusts[i] = gust;
                if (!began || Mathf.Abs(fans[i].X - sim.Stage.CameraX) > sim.Tuning.HalfWidth) continue;
                if (fans[i].Kind == FanKind.Steam) { vents++; steam += Pan(new Vec3(fans[i].X, 0f, fans[i].Z), sim); }
                if (fans[i].Kind != FanKind.Magnet) continue;
                starting++; force += fans[i].Force;
                pan += Pan(new Vec3(fans[i].X, 0f, fans[i].Z), sim);
            }
            // A push sounds a little higher than a pull, so that the two can be told apart.
            if (starting > 0) _cues.Play(Cue.Magnet, pan / starting, force > 0f ? 1.12f : 0.95f);
            if (vents > 0) _cues.Play(Cue.Hiss, steam / vents);
        }

        /// <summary>Whether something else happened to the same fighter in this tick.</summary>
        private static bool Happened(SimEventType type, int id, GameSim sim, int source = 0)
        {
            foreach (var e in sim.Events) if (e.Type == type && e.Id == id && e.SourceId == source) return true;
            return false;
        }

        private void Compare(Fighter f, Memory was, GameSim sim)
        {
            var pan = Pan(f.Pos, sim);
            // A state that starts over counts too, such as the same move twice in a row.
            var began = f.State != was.State || f.Move != was.Move || f.StateTicks < was.StateTicks;
            var attacking = f.State == FighterState.Attack;
            if (f.IsHero)
            {
                if (attacking && began) Swing(f.Move.Id, pan);
                else if (f.State == FighterState.Dodge && began) _cues.Play(Cue.Dodge, pan);
                else if (f.State == FighterState.Free && f.Vel.Y > 0f)
                {
                    if (f.AirJumps < was.AirJumps) _cues.Play(Cue.Jump, pan, 1.25f);
                    else if (!was.Airborne && !Happened(SimEventType.Bounced, f.Id, sim)) _cues.Play(Cue.Jump, pan);
                }
            }
            else if (attacking)
            {
                var strike = f.Move.Hits[0].From; var pull = f.Move.PullFrom;
                // The Hall Monitor blows the whistle instead of growling, a little lower than for a ring, which needs a jump.
                if (began) _cues.Play(f.Move.Id == MoveId.WhistleSlam ? Cue.Whistle : f.Armored ? Cue.BossWindup : Cue.Windup, pan, Voice(f.Def.Kind));
                else if (f.Move.PullSpeed > 0f && was.MoveTime < pull && f.MoveTime >= pull) _cues.Play(Cue.Magnet, pan, 1.3f); // Much smaller than the ones in the lockers.
                else if (was.MoveTime < strike && f.MoveTime >= strike) Strike(f, pan);
            }
            // Little hops only. A real leap is an attack and sounds like one.
            else if (Hopping(f) && !was.Airborne && f.Vel.Y > 0f && _tick - _lastHop >= HopGap) { _lastHop = _tick; _cues.Play(Cue.Hop, pan); }

            // Something with wings only comes down to the floor for good when it is knocked there, and it weighs next to nothing.
            if (!was.Airborne || f.Airborne || Hopping(f) || f.Flying) return;
            var winged = !f.IsHero && f.Def.Hover > 0f;
            var flopped = winged || f.State == FighterState.Knockdown || f.State == FighterState.Dead || f.State == FighterState.Downed;
            _cues.Play(flopped ? Cue.Thud : Cue.Land, pan, winged ? 1.3f : 1f);
        }

        private static bool Hopping(Fighter f) => !f.IsHero && f.Def.Like == EnemyKind.Hopper && f.State == FighterState.Free;

        /// <summary>How high an enemy's warning sounds: big ones low, small ones high.</summary>
        private static float Voice(EnemyKind kind)
        {
            switch (kind)
            {
                case EnemyKind.Brute: return 0.75f;
                case EnemyKind.Hopper: return 1.3f;
                case EnemyKind.Tosser: return 1.12f;
                case EnemyKind.Captain: return CaptainPitch;
                case EnemyKind.Swooper: return 1.4f;
                case EnemyKind.MagnetImp: return 1.2f;
                case EnemyKind.LockerTroll: return 1.12f;
                case EnemyKind.HallMonitor: return 0.9f;
                case EnemyKind.TaterTot: return 1.22f;
                case EnemyKind.SpaghettiSlinger: return 1.05f;
                case EnemyKind.BaronBrainfreeze: return 1.18f;
                case EnemyKind.KingMegaMelt: return 0.84f;
                default: return 1f;
            }
        }

        private static float VoiceOf(int id, GameSim sim)
        {
            foreach (var f in sim.Fighters) if (f.Id == id && !f.IsHero) return Voice(f.Def.Kind);
            return 1f;
        }

        /// <summary>The moment an enemy's attack lets go.</summary>
        private void Strike(Fighter f, float pan)
        {
            if (f.Move.ThrowOnly) return; // What it threw makes the sound.
            var voice = Voice(f.Def.Kind);
            switch (f.Move.Id)
            {
                case MoveId.BossSlam: case MoveId.BossInkSlam: case MoveId.CaptainSlam: case MoveId.WhistleSlam: _cues.Play(Cue.BossSlam, pan, voice); break;
                case MoveId.BossCharge: _cues.Play(Cue.BossCharge, pan, voice); break;
                case MoveId.CaptainSweep: _cues.Play(Cue.BossCharge, pan, voice * 1.15f); break; // Short and scratchy.
                case MoveId.WhistleBlast: break; // The ring it lets go in the same moment whistles.
                case MoveId.DasherDash: _cues.Play(Cue.Dash, pan); break;
                case MoveId.HopperLeap: _cues.Play(Cue.SwingBig, pan, 1.2f); break;
                case MoveId.SwooperSwoop: _cues.Play(Cue.Flap, pan); break;
                case MoveId.ImpTug: _cues.Play(Cue.SwingBig, pan, 1.1f); break;
                default: _cues.Play(Cue.SwingBig, pan); break;
            }
        }

        private void Swing(MoveId move, float pan)
        {
            switch (move)
            {
                case MoveId.Finisher: case MoveId.Launcher: case MoveId.Sweep: case MoveId.DashAttack: case MoveId.Air3: case MoveId.Dive:
                    _cues.Play(Cue.SwingBig, pan); break;
                default: _cues.Play(Cue.Swing, pan); break;
            }
        }

        private static bool BossWave(GameSim sim)
        {
            foreach (var g in sim.Stage.Arena.Waves[sim.Stage.WaveIndex].Groups) if (sim.Content.Enemy(g.Kind).Rank != EnemyRank.Minion) return true;
            return false;
        }

        /// <summary>Only a hint of left and right: a couch is not a pair of headphones.</summary>
        private static float Pan(Vec3 at, GameSim sim) => Mathf.Clamp((at.X - sim.Stage.CameraX) / sim.Tuning.HalfWidth, -1f, 1f) * 0.45f;

        /// <summary>On the select screen sounds come from a player's panel.</summary>
        private static float Seat(int id) => (id - 2.5f) * 0.2f;

        // ---- Once per frame ----

        /// <summary>TitleStamped is true from the moment "Fight!" lands on the title screen.</summary>
        public void Render(GameSim sim, bool help, bool titleStamped, ResultsView scores)
        {
            if (help != _help && sim.Phase == GamePhase.Title) _cues.Play(Cue.Page);
            _help = help;
            if (titleStamped && !_stamped) _cues.Play(Cue.Stamp);
            _stamped = titleStamped;
            if (scores.Stamps > _stamps) _cues.Play(Cue.Stamp);
            if (scores.Papers > _papers) _cues.Play(Cue.Page);
            _stamps = scores.Stamps; _papers = scores.Papers;
            var telling = sim.Phase == GamePhase.Intro; var waits = telling && sim.Paused != PauseReason.None;
            _music.Render(Want(sim), telling ? 1f : Duck(sim), waits ? -1f : sim.IntroTicks / 60f);
            _cues.Hold(waits);
            if (_told && !telling && !sim.SawIntro) _cues.Hush(); // Skipped, so nothing of it may ring on.
            _told = telling;
        }

        private static Tune Want(GameSim sim)
        {
            if (sim.Phase == GamePhase.Title || sim.Phase == GamePhase.Select || sim.Phase == GamePhase.Map) return Tune.Title;
            if (sim.Phase == GamePhase.Intro) return Tune.Intro;
            if (sim.Phase == GamePhase.Results || sim.Stage.Phase == StagePhase.Cleared) return Tune.Victory;
            foreach (var f in sim.Fighters) if (!f.IsHero && f.Alive && f.Def.Rank == EnemyRank.Boss) return Tune.Boss;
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
