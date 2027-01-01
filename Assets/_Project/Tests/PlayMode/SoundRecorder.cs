using System;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using UnityEngine;

namespace PencilCase.PlayTests
{
    /// <summary>Test runs make no noise, and only the tests of the opening scene have to sit through it.</summary>
    [SetUpFixture]
    public class QuietTests
    {
        [OneTimeSetUp] public void Mute() { AudioListener.volume = 0f; PencilCase.Game.GameRunner.SkipIntro = true; }
        [OneTimeTearDown] public void Unmute() { AudioListener.volume = 1f; PencilCase.Game.GameRunner.SkipIntro = false; }
    }

    /// <summary>
    /// With PCF_SOUND set to a folder, saves what the game really sounded like as a WAV. The speakers stay silent.
    /// </summary>
    public sealed class SoundRecorder : MonoBehaviour
    {
        private readonly List<float> _heard = new List<float>();
        private int _channels = 2;

        public static SoundRecorder Attach()
        {
            if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("PCF_SOUND"))) return null;
            AudioListener.volume = 1f;
            return UnityEngine.Object.FindFirstObjectByType<AudioListener>().gameObject.AddComponent<SoundRecorder>();
        }

        private void OnAudioFilterRead(float[] data, int channels)
        {
            lock (_heard) { _heard.AddRange(data); _channels = channels; }
            Array.Clear(data, 0, data.Length);
        }

        public void Save(string name)
        {
            var dir = Environment.GetEnvironmentVariable("PCF_SOUND");
            Directory.CreateDirectory(dir);
            AudioListener.volume = 0f;
            float[] heard;
            lock (_heard) heard = _heard.ToArray();
            var rate = AudioSettings.outputSampleRate;
            // Floating point, so anything too loud can be seen instead of being cut off.
            using var w = new BinaryWriter(File.Create(Path.Combine(dir, name + ".wav")));
            w.Write("RIFF".ToCharArray()); w.Write(36 + heard.Length * 4); w.Write("WAVEfmt ".ToCharArray());
            w.Write(16); w.Write((short)3); w.Write((short)_channels); w.Write(rate); w.Write(rate * _channels * 4); w.Write((short)(_channels * 4)); w.Write((short)32);
            w.Write("data".ToCharArray()); w.Write(heard.Length * 4);
            var bytes = new byte[heard.Length * 4];
            Buffer.BlockCopy(heard, 0, bytes, 0, bytes.Length);
            w.Write(bytes);
        }
    }
}
