// Flat, unlit paper cut-out. _Flash blends toward a solid colour for hit flashes.
// Follows the structure of URP's Sprite-Unlit-Default, which sprite batching depends on: per-material values must
// sit in UnityPerMaterial, and the tint comes from unity_SpriteColor. Without that, sprites swap textures.
Shader "PencilCase/Cutout"
{
    Properties
    {
        _MainTex ("Sprite Texture", 2D) = "white" {}
        _FlashColor ("Flash Color", Color) = (1,1,1,1)
        _Flash ("Flash", Range(0,1)) = 0
        [HideInInspector] _Color ("Tint", Color) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
        Cull Off ZWrite Off ZTest Always

        // Where the picture is solid it also leaves its depth, so that depth of field does not blur it together with the wall.
        Pass
        {
            Tags { "LightMode"="SRPDefaultUnlit" }
            ColorMask 0 ZWrite On
            HLSLPROGRAM
            #define SOLID_ONLY
            #include_with_pragmas "Cutout.hlsl"
            ENDHLSL
        }

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            HLSLPROGRAM
            #include_with_pragmas "Cutout.hlsl"
            ENDHLSL
        }
    }
}
