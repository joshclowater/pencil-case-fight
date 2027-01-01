using System;
using System.Collections;
using System.Globalization;
using System.IO;
using System.Text;
using NUnit.Framework;
using PencilCase.Game;
using PencilCase.Game.Config;
using PencilCase.Game.Sound;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.TestTools;

namespace PencilCase.PlayTests
{
    /// <summary>
    /// Films the opening scene out of the running game, one picture after the other, however long each takes. Set PCF_FILM to a folder
    /// to get the pictures and Sounds.csv, which says what is heard when; Tools/Art/intro/film.py makes a video out of them. PCF_FILM_EVERY
    /// keeps only one picture out of so many, for a quick look. Without PCF_FILM it still runs the whole scene and checks that nothing breaks.
    /// </summary>
    public class IntroFilm
    {
        private const int Rate = 30, Begin = Rate * 9 / 2;

        [UnityTest, Timeout(600000)]
        public IEnumerator TheOpeningSceneFromStartToFinish()
        {
            var dir = Environment.GetEnvironmentVariable("PCF_FILM"); var film = !string.IsNullOrEmpty(dir);
            if (film) Directory.CreateDirectory(dir);
            if (!int.TryParse(Environment.GetEnvironmentVariable("PCF_FILM_EVERY"), out var every)) every = 1;
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            InputSystem.settings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            var pads = new[] { InputSystem.AddDevice<Gamepad>(), InputSystem.AddDevice<Gamepad>() };
            GameRunner.SkipIntro = false;
            yield return UnityEngine.SceneManagement.SceneManager.LoadSceneAsync("Game");
            yield return null;
            var runner = UnityEngine.Object.FindFirstObjectByType<GameRunner>(); var belt = UnityEngine.Object.FindFirstObjectByType<BeltView>(); var sound = UnityEngine.Object.FindFirstObjectByType<SoundView>(); var sim = runner.Sim;
            var heard = new StringBuilder("time,cue,volume,pan,pitch\n"); var frame = 0;
            sound.Heard = (clip, volume, pan, pitch) => heard.Append(string.Format(CultureInfo.InvariantCulture, "{0:0.000},{1},{2:0.000},{3:0.00},{4:0.000}\n", frame / (float)Rate, clip.name, volume, pan, pitch));
            Time.captureDeltaTime = 1f / Rate; runner.FilmStep = 1f / Rate;
            try
            {
                // A breath of the title, then two players press start and choose. The last bit is the level itself.
                var end = 1000000; var tune = "";
                for (frame = 0; frame < end; frame++)
                {
                    // Join, look around, choose, and then the first one begins.
                    for (var i = 0; i < 2; i++)
                    {
                        var late = i * 8;
                        if (frame == Rate * 3 / 2 + late || frame == Rate * 3 + late || i == 0 && frame == Begin) InputSystem.QueueStateEvent(pads[i], new GamepadState().WithButton(GamepadButton.South));
                        if (frame == Rate * 3 / 2 + late + 4 || frame == Rate * 3 + late + 4 || i == 0 && frame == Begin + 4) InputSystem.QueueStateEvent(pads[i], new GamepadState());
                    }
                    if (frame == Begin - 1) Assert.IsTrue(sim.CanBegin, "both have chosen");
                    if (frame == Begin + 3) Assert.AreEqual(GamePhase.Intro, sim.Phase);
                    if (sim.Phase == GamePhase.Playing && end > 100000) end = frame + Rate * 2;
                    Assert.Less(frame, Rate * 90, "the scene never ends");
                    yield return null;
                    var now = sound.Music != null ? sound.Music.name : "";
                    if (now != tune) { heard.Append(string.Format(CultureInfo.InvariantCulture, "{0:0.000},MUSIC {1},1,0,1\n", frame / (float)Rate, now)); tune = now; }
                    if (film && frame % every == 0) File.WriteAllBytes(Path.Combine(dir, $"f{frame / every:00000}.jpg"), Pictures.Whole(1280, 720, sim.Phase != GamePhase.Intro || sim.IntroTicks < 60 || belt.Intro.Veil.a > 0f || belt.Intro.BoltStrength > 0f).EncodeToJPG(90));
                }
                if (film) File.WriteAllText(Path.Combine(dir, "Sounds.csv"), heard.ToString());
                Assert.IsTrue(sim.SawIntro);
                for (var i = 0; i < 2; i++) Assert.AreEqual(PartyRules.StartSpots[i], sim.Slots[i].Body.Pos.X, 0.01f);
            }
            finally { Time.captureDeltaTime = 0f; GameRunner.SkipIntro = true; foreach (var p in pads) InputSystem.RemoveDevice(p); }
        }
    }
}
