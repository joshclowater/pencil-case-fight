using System;
using System.Collections;
using System.Collections.Generic;
using PencilCase.Game.Config;
using PencilCase.Game.Views;
using PencilCase.Sim;
using UnityEngine;
#if UNITY_WEBGL
using System.Runtime.InteropServices;
using UnityEngine.Networking;
#endif

namespace PencilCase.Game.Web
{
    /// <summary>
    /// In a browser the title appears first, and everything else is downloaded behind it: first the opening scene, then the rest
    /// of the first zone, then what comes after it, and then every further level. WebBuild.cs takes those pieces out of the game and lists the files in
    /// GameConfig.later. In every other build that list is empty, everything is there from the start and this does nothing.
    /// </summary>
    public sealed class LateArt : MonoBehaviour
    {
        /// <summary>What begins before TitleEnd is behind the title and the choice of heroes. What begins before DeskEnd belongs to the first zone.</summary>
        public const float TitleEnd = 10f, DeskEnd = 46f;
        /// <summary>From here on the camera sees things that are not part of the first zone. Its last fight is at 31.</summary>
        private const float FarFrom = 33f;
        /// <summary>The walls that can be seen from the first zone.</summary>
        public const int DeskWalls = 2;
        /// <summary>Where the levels are in the config. Their lists of parts and of walls follow after the number of the level.</summary>
        public const string Levels = "art/diorama/levels/", Parts = "parts", Walls = "backdrops";

        /// <summary>The files, in the order they are needed. After these comes one for each level from the second on.</summary>
        private const int Scene = 0, Desk = 1, Far = 2;

        private GameConfig _config;
        private int _there, _files;

        /// <summary>A part of the level, or a wall, can be drawn from now on.</summary>
        public event Action<LevelPart> PartCame;
        public event Action<int, int> WallCame;
        /// <summary>A level can be played from its beginning now. For the first one that is when its first zone is there.</summary>
        public event Action<int> StageCame;
        public event Action ScoresCame;

        public bool CanPlay => _there > Desk;

        /// <summary>Whether the art for this moment is there.</summary>
        public bool CanShow(GamePhase phase, int level, float cameraX)
        {
            if (_there >= _files || phase == GamePhase.Title || phase == GamePhase.Select) return true;
            if (phase == GamePhase.Intro) return _there > Scene;
            return level > 0 ? _there > Far + level : _there > Far || CanPlay && cameraX < FarFrom;
        }

        public void Init(GameConfig config)
        {
            _config = config;
            var files = config.later;
            _files = files?.Length ?? 0;
            _there = _files == 0 ? int.MaxValue : 0;
            StandIn.Waiting = _files > 0;
#if UNITY_WEBGL
            if (_files > 0) StartCoroutine(FetchAll(files));
#endif
        }

        private void OnDestroy() => StandIn.Waiting = false;

#if UNITY_WEBGL
        /// <summary>A connection that brings nothing for this long is given up and tried again.</summary>
        private const float Patience = 20f;
        private const int TroubleAfter = 2;

        private float _progress;
        private int _failures;
        private bool _shown;

#if UNITY_EDITOR
        private static void PencilCaseLoading(bool show, float progress, bool trouble, bool cover) { }
#else
        [DllImport("__Internal")] private static extern void PencilCaseLoading(bool show, float progress, bool trouble, bool cover);
#endif

        /// <summary>Call every frame. The page draws the indicator, so it looks the same as the one before the game. Cover hides the game behind paper.</summary>
        public void ShowWaiting(bool waiting, bool cover)
        {
            if (waiting || _shown) PencilCaseLoading(waiting, _progress, _failures >= TroubleAfter, cover);
            _shown = waiting;
        }

        private IEnumerator FetchAll(string[] files)
        {
            for (var i = 0; i < files.Length; i++)
            {
                _progress = 0f;
                AssetBundle pack = null;
                while (pack == null)
                {
                    using (var get = UnityWebRequestAssetBundle.GetAssetBundle(new Uri(new Uri(Application.absoluteURL), files[i])))
                    {
                        get.SendWebRequest();
                        var got = 0ul; var quiet = 0f;
                        while (!get.isDone)
                        {
                            if (get.downloadedBytes != got) { got = get.downloadedBytes; quiet = 0f; } else quiet += Mathf.Min(Time.unscaledDeltaTime, 1f);
                            if (quiet > Patience) get.Abort();
                            _progress = Mathf.Max(_progress, get.downloadProgress * 0.8f);
                            yield return null;
                        }
                        if (get.result == UnityWebRequest.Result.Success) pack = DownloadHandlerAssetBundle.GetContent(get);
                        else Debug.LogWarning("Could not load " + files[i] + ": " + get.error);
                    }
                    if (pack != null) break;
                    _failures++;
                    yield return new WaitForSecondsRealtime(Mathf.Min(15f, 2f * _failures));
                }
                _failures = 0;
                yield return Unpack(pack);
                pack.Unload(false);
                _there = i + 1;
                StandIn.Waiting = _there < _files;
                _progress = 1f;
                if (i == Desk) StageCame?.Invoke(0);
                if (i == Far) ScoresCame?.Invoke();
                if (i > Far) StageCame?.Invoke(i - Far);
            }
        }

        /// <summary>One thing at a time, so that a game that is being played keeps running smoothly. Faster while somebody waits.</summary>
        private IEnumerator Unpack(AssetBundle pack)
        {
            var names = pack.GetAllAssetNames(); var came = new Dictionary<string, UnityEngine.Object>();
            for (var n = 0; n < names.Length; n++)
            {
                var load = pack.LoadAssetAsync(names[n], ArtPath.Kind(_config, names[n]));
                yield return load;
                if (load.asset == null) Debug.LogWarning("There is no " + names[n] + " in " + pack.name);
                came[names[n]] = load.asset;
                var steps = names[n].StartsWith(Levels) ? names[n].Substring(Levels.Length).Split('/') : new string[2]; // Level, list, number.
                if (steps[1] == Parts) Lay(Levels + steps[0] + "/" + Parts + "/" + steps[2], came);
                else if (steps[1] == Walls) { Put(names[n], came); WallCame?.Invoke(int.Parse(steps[0]), int.Parse(steps[2])); }
                _progress = 0.8f + 0.2f * (n + 1) / names.Length;
                if (!_shown) yield return null;
            }
            // The rest belongs together, so nobody ever sees half a scene.
            foreach (var name in new List<string>(came.Keys)) Put(name, came);
        }

        /// <summary>A part of the level is only shown once its model and its photograph are both there.</summary>
        private void Lay(string part, Dictionary<string, UnityEngine.Object> came)
        {
            if (!came.ContainsKey(part + "/model") || !came.ContainsKey(part + "/photo")) return;
            Put(part + "/model", came); Put(part + "/photo", came);
            PartCame?.Invoke((LevelPart)ArtPath.Get(_config, part));
        }

        private void Put(string name, Dictionary<string, UnityEngine.Object> came) { ArtPath.Set(_config, name, came[name]); came.Remove(name); }
#else
        public void ShowWaiting(bool waiting, bool cover) { }
#endif
    }
}
