using PencilCase.Game.Config;
using PencilCase.Game.Hud;
using PencilCase.Game.Input;
using PencilCase.Game.Sound;
using PencilCase.Game.Views;
using PencilCase.Game.Web;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;

namespace PencilCase.Game
{
    /// <summary>
    /// The only gameplay Update. Reads input, runs the rules at a steady 60 ticks per second whatever the
    /// frame rate, then draws. Time.timeScale is never touched: hitstop lives in the rules.
    /// </summary>
    [RequireComponent(typeof(InputHub))]
    public sealed class GameRunner : MonoBehaviour
    {
        private const float TickLength = 1f / 60f;
        private const int MaxTicksPerFrame = 5;

        [SerializeField] private GameConfig config;
        [SerializeField] private Camera gameCamera;
        [Tooltip("Start with punchbags instead of the stage. F2 switches while playing.")]
        [SerializeField] private bool startInTraining;

        private readonly PlayerCommand[] _commands = new PlayerCommand[GameSim.MaxPlayers];
        private HeroStats[] _stats;
        private GameSim _sim;
        private InputHub _input;
        private BeltView _belt;
        private HudView _hud;
        private TitleView _title;
        private SoundView _sound;
        private LateArt _late;
        private float _time;
        private bool _jumped;

        /// <summary>Runs the rules faster than real time, so a test can play the whole stage quickly.</summary>
        public float Speed { get; set; } = 1f;

        /// <summary>For tests that are about the game itself: starting goes straight to level 1. Set it before the scene is loaded.</summary>
        public static bool SkipIntro { get; set; }

        /// <summary>For making films: every frame moves the game on by this much, however long it takes to draw. 0 is real time.</summary>
        public float FilmStep { get; set; }

        /// <summary>The running game. Read it; do not change it.</summary>
        public GameSim Sim => _sim;
        public GameConfig Config => config;

        private void Start()
        {
            // Browsers pace the frames themselves; asking for a rate there makes the game stutter.
            if (Application.platform != RuntimePlatform.WebGLPlayer) Application.targetFrameRate = 120;
            Application.runInBackground = true;
            _input = GetComponent<InputHub>();
            _stats = new HeroStats[config.heroes.Length];
            for (var i = 0; i < _stats.Length; i++) _stats[i] = new HeroStats();
            CopyStats();
            _late = new GameObject("Late Art").AddComponent<LateArt>();
            _late.Init(config);
            _belt = new GameObject("Belt View").AddComponent<BeltView>();
            _belt.Init(config, gameCamera);
            _late.StageCame += _belt.Renew; _late.PartCame += _belt.Add; _late.WallCame += _belt.AddWall;
            _hud = new GameObject("HUD", typeof(RectTransform)).AddComponent<HudView>();
            _hud.Init(config);
            _late.ScoresCame += _hud.RenewResults;
            _title = new GameObject("Title View").AddComponent<TitleView>();
            _title.Init(config);
            _sound = new GameObject("Sound View").AddComponent<SoundView>();
            _sound.Init(config);
            _belt.Intro.Sound = _sound.Play;
            NewSim(startInTraining, 0, !SkipIntro);
        }

        /// <summary>Starts this level from its beginning. Everybody keeps their seat and their hero.</summary>
        public void GoTo(int level) { NewSim(false, level, false); _jumped = true; }

        private void NewSim(bool training, int level, bool intro)
        {
            var old = _sim;
            _sim = new GameSim(config.content, _stats, (uint)Random.Range(1, int.MaxValue), training, intro, level);
            _time = 0;
            if (old == null) return;
            _belt.Clear();
            _sound.Clear();
            foreach (var s in old.Slots) if (s.Occupied) _sim.Join(s.Index, s.HeroIndex);
            if (old.Phase != GamePhase.Select) _sim.Begin(); // They have chosen already.
        }

        private void Update()
        {
            if (_sim == null) return; // Scripts were recompiled while playing. Press Play again.
            DebugKeys();
            // Whoever jumped ahead with F3 still gets the whole game from the title.
            if (_jumped && _sim.Phase == GamePhase.Title) { _jumped = false; NewSim(_sim.Training, 0, !SkipIntro); }
            CopyStats();
            _sim.UseContent(config.content);
            _input.Poll(_sim);

            // Most of the waiting for art happens unseen, on the title, while choosing heroes and during the opening scene.
            var stuck = !_late.CanShow(_sim.Phase, _sim.LevelIndex, _sim.Stage.CameraX);
            var unseen = stuck && _sim.LevelIndex > 0; // Nothing of this level is there yet, so the page covers everything.
            _late.ShowWaiting(stuck, unseen);
            _time = stuck ? 0f : _time + (FilmStep > 0f ? FilmStep : Mathf.Min(Time.unscaledDeltaTime, 0.1f) * Speed);
            for (var n = 0; _time >= TickLength; n++)
            {
                if (n >= MaxTicksPerFrame * Speed) { _time = 0; break; } // A long hitch slows the game instead of skipping ahead.
                _time -= TickLength;
                _input.Fill(_commands);
                _sim.Tick(_commands);
                foreach (var e in _sim.Events) if (e.Type == SimEventType.HeroChanged) _belt.Rebuild(e.Id, config.heroes[(int)e.Value]);
                _belt.OnEvents(_sim);
                _hud.OnEvents(_sim);
                _sound.OnTick(_sim);
            }

            var running = (_sim.Phase == GamePhase.Playing || _sim.Phase == GamePhase.Intro) && _sim.Paused == PauseReason.None && !stuck;
            if (!unseen) _belt.Render(_sim, running ? _time / TickLength : 1f, running);
            var onTitle = _sim.Phase == GamePhase.Title;
            if (!onTitle) _hud.ShowHelp = false; else if (InputHub.HelpPressed()) _hud.ShowHelp = !_hud.ShowHelp;
            _title.Render(onTitle);
            _hud.Bolt(gameCamera, IntroView.BoltAt, IntroView.BoltHigh, _belt.Intro.BoltStrength); _hud.Veil(_belt.Intro.Veil);
            _hud.SkipKey = InputHub.JumpKey(_input.Scheme(_sim.SkipBy));
            _hud.Render(_sim, gameCamera, _input);
            if (!stuck) _sound.Render(_sim, _hud.ShowHelp, _hud.TitleStamped, _hud.Results);
        }

        private void CopyStats()
        {
            for (var i = 0; i < _stats.Length; i++) config.heroes[i].CopyTo(_stats[i]);
        }

        private void DebugKeys()
        {
            var kb = Keyboard.current;
            if (kb == null) return;
            if (kb.f1Key.wasPressedThisFrame) { _belt.ShowBoxes = !_belt.ShowBoxes; _hud.ShowDebug = _belt.ShowBoxes; }
            if (!_late.CanPlay) return;
            if (kb.f2Key.wasPressedThisFrame) NewSim(!_sim.Training, _sim.LevelIndex, !SkipIntro);
            if (kb.f3Key.wasPressedThisFrame && _sim.Phase != GamePhase.Title && _sim.OccupiedCount > 0) GoTo((_sim.LevelIndex + 1) % config.content.Levels.Length);
        }
    }
}
