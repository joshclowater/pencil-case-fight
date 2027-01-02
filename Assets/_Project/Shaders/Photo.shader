// Shows what Tools/Art/diorama/level.py photographed: the light is already in the picture. Only the shadows of whoever moves
// are added, and only where the sun was shining before.
Shader "PencilCase/Photo"
{
    Properties
    {
        [MainTexture] _BaseMap ("Photograph", 2D) = "white" {}
        [MainColor] _BaseColor ("Tint and fade", Color) = (1,1,1,1)
        [Enum(Floor,0,Solid,1,Card,2,Moving Floor,3)] _Kind ("Kind", Float) = 0
        _FloorY ("Height of the floor it stands on", Float) = 0
        [Enum(UnityEngine.Rendering.CompareFunction)] _Test ("Depth test", Float) = 4
    }
    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        Cull Off

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Depth.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4 _BaseColor;
            float _Kind, _FloorY, _Test;
        CBUFFER_END
        struct Attributes { float3 positionOS : POSITION; float3 normalOS : NORMAL; float2 uv : TEXCOORD0; };
        struct Flat { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };
        Flat flatVert (Attributes v) { Flat o; o.positionCS = TransformObjectToHClip(v.positionOS); o.uv = v.uv; return o; }
        half Alpha (float2 uv) { return _Kind > 1.5 && _Kind < 2.5 ? SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv).a : 1.0; }
        ENDHLSL

        // Depth first, so a faded thing shows what is behind it and not its own back.
        Pass
        {
            Name "Fill"
            Tags { "LightMode"="SRPDefaultUnlit" }
            ColorMask 0 ZWrite On ZTest [_Test]
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            Flat vert (Attributes v) { Flat o = flatVert(v); o.positionCS = BehindPicture(o.positionCS); return o; }
            half4 frag (Flat i) : SV_Target { clip(Alpha(i.uv) - 0.5); return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "Show"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
            ZWrite Off ZTest [_Test]
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Sunlight.hlsl"
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; half3 normalWS : TEXCOORD2; };
            Varyings vert (Attributes v)
            {
                Varyings o; o.positionWS = TransformObjectToWorld(v.positionOS); o.positionCS = TransformWorldToHClip(o.positionWS);
                o.uv = v.uv; o.normalWS = TransformObjectToWorldNormal(v.normalOS); return o;
            }
            half4 frag (Varyings i) : SV_Target
            {
                half4 c = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv);
                if (_Kind < 1.5 || _Kind > 2.5) c.a = 1.0;
                Light sun = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                if (_Kind > 2.5)
                {
                    // It was photographed in full sun and slides through the light of the room, so all the shade on it is added here.
                    c.rgb *= lerp(_ShadeTint.rgb, half3(1, 1, 1), sun.shadowAttenuation * SunOnFloor(i.positionWS.xz).r);
                    return c * _BaseColor;
                }
                half sunny = _Kind < 0.5 ? SunOnFloor(i.positionWS.xz).r : _Kind < 1.5 ? saturate(dot(normalize(i.normalWS), sun.direction) * 3.0) * SunInAir(i.positionWS, _FloorY, sun.direction) : 0.0;
                c.rgb *= lerp(half3(1, 1, 1), _ShadeTint.rgb, (1.0 - sun.shadowAttenuation) * sunny);
                return c * _BaseColor;
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ColorMask 0 ZWrite On ZTest LEqual
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection;
            Flat vert (Attributes v)
            {
                Flat o; o.uv = v.uv;
                o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(TransformObjectToWorld(v.positionOS), TransformObjectToWorldNormal(v.normalOS), _LightDirection)));
                return o;
            }
            half4 frag (Flat i) : SV_Target { clip(Alpha(i.uv) - 0.5); return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ColorMask R ZWrite On
            HLSLPROGRAM
            #pragma vertex flatVert
            #pragma fragment frag
            half frag (Flat i) : SV_Target { clip(Alpha(i.uv) - 0.5); return i.positionCS.z; }
            ENDHLSL
        }
    }
}
