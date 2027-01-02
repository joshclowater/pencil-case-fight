using PencilCase.Game.Config;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace PencilCase.Game.Views
{
    /// <summary>
    /// The light, the lens and the film. The camera is as close as in the mockups, so that the boards of the desk lean away to
    /// both sides, and always shows the same width in the middle of the path.
    /// </summary>
    public static class Diorama
    {
        /// <summary>From the lens to the middle of the belt.</summary>
        public const float Distance = 18f;
        private const float Near = 6f, Far = 50f;

        public static void Light(Transform parent, DioramaSet art)
        {
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.transform.SetParent(parent, false);
            sun.transform.rotation = Quaternion.LookRotation(art.sunWay);
            sun.type = LightType.Directional; sun.color = art.sunColor; sun.intensity = art.sunStrength;
            sun.shadows = LightShadows.Soft; sun.shadowStrength = 1f; sun.shadowBias = 0.05f; sun.shadowNormalBias = 0.4f;
            Shader.SetGlobalColor("_RoomSky", art.roomSky.linear);
            Shader.SetGlobalColor("_RoomFloor", art.roomFloor.linear);
            Shader.SetGlobalColor("_ShadeTint", art.shade.linear);
            if (art.film == null) return;
            var film = new GameObject("Film").AddComponent<Volume>();
            film.transform.SetParent(parent, false);
            film.isGlobal = true; film.sharedProfile = art.film;
        }

        /// <summary>Where the sun gets in, which is different in every level.</summary>
        public static void Sunshine(LevelArt level)
        {
            var map = level.sunRect;
            if (level.sunMap != null) Shader.SetGlobalTexture("_SunMap", level.sunMap);
            Shader.SetGlobalVector("_SunRect", level.sunMap == null ? Vector4.zero : new Vector4(map.x, map.y, 1f / map.width, 1f / map.height));
        }

        public static void SetUp(Camera cam)
        {
            cam.orthographic = false;
            cam.transform.rotation = ViewMap.Upright;
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.80f, 0.66f, 0.50f);
            cam.nearClipPlane = Near; cam.farClipPlane = Far;
            var more = cam.GetUniversalAdditionalCameraData();
            more.renderPostProcessing = true; more.renderShadows = true;
            if (Application.platform != RuntimePlatform.WebGLPlayer) return;
            // With MSAA a browser measures depth before the characters are drawn, and the lens would blur them with the wall.
            cam.allowMSAA = false;
            more.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing; more.antialiasingQuality = AntialiasingQuality.High;
        }

        /// <summary>Shows exactly this much to the left and right of what the camera looks at, whatever the shape of the screen.</summary>
        public static void Frame(Camera cam, float halfWidth, float aspect) => cam.fieldOfView = 2f * Mathf.Atan(halfWidth / aspect / Distance) * Mathf.Rad2Deg;

        /// <summary>For pictures of characters on their own, without the room: flat, plain and sharp.</summary>
        public static void Flatten(Camera cam, float halfHeight)
        {
            cam.orthographic = true; cam.orthographicSize = halfHeight;
            cam.nearClipPlane = 0.1f; cam.farClipPlane = 200f;
            cam.GetUniversalAdditionalCameraData().renderPostProcessing = false;
        }

        /// <summary>
        /// Half the width of the screen at this depth. The front of the belt is nearer to the lens, so a little less fits in there.
        /// </summary>
        public static float HalfWidthAt(float z, float halfWidth, float middle) => halfWidth * (Distance + (z - middle) * ViewMap.HeightOnScreen) / Distance;
    }
}
