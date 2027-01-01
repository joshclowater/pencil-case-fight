using System.Collections.Generic;
using PencilCase.Game.Config;
using UnityEngine;

namespace PencilCase.Game.Sound
{
    /// <summary>Plays short sounds. Reuses its sources and thins out repeats, so four mashing players stay pleasant.</summary>
    public sealed class CuePlayer
    {
        private sealed class Voice { public AudioSource Source; public Cue Cue; public float Started; }

        /// <summary>The same sound twice within this time is one louder sound, not two.</summary>
        private const float SameCueGap = 0.05f;
        private const int SameCueLimit = 3, MaxVoices = 20;

        private readonly GameObject _owner;
        private readonly SoundSet _set;
        private readonly List<Voice> _voices = new List<Voice>();
        private readonly Dictionary<Cue, float> _last = new Dictionary<Cue, float>();
        private readonly Dictionary<Cue, int> _counts = new Dictionary<Cue, int>();

        public CuePlayer(GameObject owner, SoundSet set) { _owner = owner; _set = set; }

        /// <summary>For films: told about every sound that starts, with its volume, side and pitch.</summary>
        public System.Action<AudioClip, float, float, float> Heard;

        /// <summary>How often a sound has really been started.</summary>
        public int Count(Cue cue) => _counts.TryGetValue(cue, out var n) ? n : 0;

        /// <summary>Pan is -1 (left) to 1 (right).</summary>
        public void Play(Cue cue, float pan = 0f, float pitch = 1f)
        {
            var sound = _set.Find(cue);
            if (sound == null || sound.clips == null || sound.clips.Length == 0) return;
            var now = Time.unscaledTime;
            if (_last.TryGetValue(cue, out var last) && now - last < SameCueGap) return;
            var clip = sound.clips[Random.Range(0, sound.clips.Length)];
            if (clip == null) return;

            var v = Free(cue);
            _last[cue] = now;
            _counts[cue] = Count(cue) + 1;
            v.Cue = cue; v.Started = now;
            v.Source.clip = clip;
            v.Source.volume = sound.volume * _set.soundVolume;
            v.Source.pitch = pitch * (1f + Random.Range(-sound.wobble, sound.wobble));
            v.Source.panStereo = Mathf.Clamp(pan, -1f, 1f);
            v.Source.Play();
            Heard?.Invoke(clip, v.Source.volume, v.Source.panStereo, v.Source.pitch);
        }

        private bool _held;

        /// <summary>Stops everything where it is, or lets it go on. For the opening scene, whose long sounds belong to its pictures.</summary>
        public void Hold(bool on)
        {
            if (on == _held) return;
            _held = on;
            foreach (var v in _voices) if (on) v.Source.Pause(); else v.Source.UnPause();
        }

        public void Hush() { foreach (var v in _voices) v.Source.Stop(); }

        /// <summary>A silent source, or the oldest of the same sound once enough of them are playing.</summary>
        private Voice Free(Cue cue)
        {
            Voice idle = null, oldest = null, oldestSame = null; var same = 0;
            foreach (var v in _voices)
            {
                if (!v.Source.isPlaying) { idle ??= v; continue; }
                if (oldest == null || v.Started < oldest.Started) oldest = v;
                if (v.Cue != cue) continue;
                same++;
                if (oldestSame == null || v.Started < oldestSame.Started) oldestSame = v;
            }
            if (same >= SameCueLimit) return oldestSame;
            if (idle != null) return idle;
            if (_voices.Count >= MaxVoices) return oldest;
            var made = new Voice { Source = _owner.AddComponent<AudioSource>() };
            made.Source.playOnAwake = false; made.Source.spatialBlend = 0f;
            _voices.Add(made);
            return made;
        }
    }
}
