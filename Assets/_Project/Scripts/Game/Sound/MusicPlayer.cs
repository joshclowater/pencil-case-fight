using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Sound
{
    public enum Tune { None, Title, Stage, Boss, Victory, Results, Intro }

    /// <summary>One tune at a time, with a short crossfade between them, and hero solos that briefly take over.</summary>
    public sealed class MusicPlayer
    {
        private const float FadeSeconds = 0.6f, DuckSeconds = 0.25f, SoloEndSeconds = 0.6f;

        private readonly SoundSet _set;
        private readonly AudioSource[] _decks = new AudioSource[2];
        private readonly float[] _fades = new float[2];
        private int _deck;
        private readonly AudioSource _solo;
        private float _age, _duck = 1f, _hush = 1f, _soloAge;

        public Tune Playing { get; private set; }
        public AudioClip Clip => _decks[_deck].clip;
        /// <summary>The hero theme that is playing over the music, or null.</summary>
        public AudioClip Soloing { get; private set; }

        public MusicPlayer(GameObject owner, SoundSet set)
        {
            _set = set;
            for (var i = 0; i < _decks.Length; i++) _decks[i] = Source(owner);
            _solo = Source(owner);
        }

        private static AudioSource Source(GameObject owner)
        {
            var s = owner.AddComponent<AudioSource>();
            s.playOnAwake = false; s.spatialBlend = 0f; s.volume = 0f;
            s.priority = 0; // Never dropped to make room for a sound effect.
            return s;
        }

        /// <summary>The music carries on silently underneath, so it comes back in the right place.</summary>
        public void Solo(AudioClip clip)
        {
            if (clip == null) return;
            Soloing = clip; _soloAge = 0f;
            _solo.clip = clip;
            _solo.Play();
        }

        /// <summary>
        /// Call every frame with the tune that fits the moment. Duck is 1 for normal, lower for quieter. At is the place in the opening
        /// scene in seconds, or less than 0 while it is paused: its music stops with it and goes on from the same note.
        /// </summary>
        public void Render(Tune want, float duck, float at = 0f)
        {
            var dt = Time.unscaledDeltaTime;
            _age += dt;
            // The fanfare plays once, then the scores get the gentle title tune.
            if (want == Tune.Victory && (Playing == Tune.Results || Playing == Tune.Victory && _age >= Length(Clip))) want = Tune.Results;
            if (want != Playing) Switch(want);
            // Plugging in a TV or headphones can stop everything that was playing.
            if (_decks[_deck].loop && Clip != null && !_decks[_deck].isPlaying) _decks[_deck].Play();

            if (Playing == Tune.Intro && Clip != null)
            {
                var d = _decks[_deck];
                if (at < 0f) { if (d.isPlaying) d.Pause(); }
                else if (at < Clip.length - 0.1f && (!d.isPlaying || Mathf.Abs(d.time - at) > 0.25f)) { if (!d.isPlaying) d.Play(); d.time = at; }
            }

            _duck = Mathf.MoveTowards(_duck, duck, dt / DuckSeconds);
            _soloAge += dt;
            if (Soloing != null && _soloAge >= Soloing.length - SoloEndSeconds) Soloing = null; // The last note rings under the returning music.
            _solo.volume = _duck * _set.musicVolume;
            _hush = Mathf.MoveTowards(_hush, Soloing != null ? 0f : 1f, dt / DuckSeconds);
            for (var i = 0; i < _decks.Length; i++)
            {
                _fades[i] = Mathf.MoveTowards(_fades[i], i == _deck ? 1f : 0f, dt / FadeSeconds);
                _decks[i].volume = _fades[i] * _duck * _hush * _set.musicVolume;
                if (i != _deck && _fades[i] <= 0f && _decks[i].isPlaying) _decks[i].Stop();
            }
        }

        private void Switch(Tune tune)
        {
            Playing = tune; _age = 0f;
            if (tune != Tune.Stage && tune != Tune.Boss)
            {
                // The fanfare must not wait for a solo to end, nor wake the tune the solo had silenced.
                Soloing = null; _solo.Stop();
                _fades[_deck] *= _hush; _hush = 1f;
            }
            var clip = For(tune);
            if (clip == Clip && _decks[_deck].isPlaying) return; // From the scores back to the title: just keep playing.
            _deck = 1 - _deck;
            var d = _decks[_deck];
            d.Stop();
            d.clip = clip; d.loop = tune != Tune.Victory && tune != Tune.Intro;
            _fades[_deck] = tune == Tune.Victory || tune == Tune.Intro ? 1f : 0f; // A fanfare that fades in is no fanfare.
            if (clip != null) d.Play();
        }

        private static float Length(AudioClip clip) => clip != null ? clip.length : 0f;

        private AudioClip For(Tune tune)
        {
            switch (tune)
            {
                case Tune.Title: case Tune.Results: return _set.titleMusic;
                case Tune.Stage: return _set.stageMusic;
                case Tune.Boss: return _set.bossMusic;
                case Tune.Victory: return _set.victoryMusic;
                case Tune.Intro: return _set.introMusic;
                default: return null;
            }
        }
    }
}
