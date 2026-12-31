// The white rim of a paper cut-out. Drawn once for every piece of a character, behind all of them, so that together they
// get one rim around the outside. It also throws the character's shadow, and its depth keeps the character in focus.
Shader "PencilCase/Edge"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Color ("Paper", Color) = (1,1,1,1)
        _FlashColor ("Flash Color", Color) = (1,1,1,1)
        _Flash ("Flash", Range(0,1)) = 0
        _Edge ("Width in pixels of the drawing", Float) = 18
        _FloorY ("Height of the floor below", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Cull Off

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
        CBUFFER_START(UnityPerMaterial)
            float4 _MainTex_TexelSize;
            half4 _Color;
            half4 _FlashColor;
            half _Flash;
            float _Edge, _FloorY;
        CBUFFER_END

        // The picture ends at its border, even where the drawing touches it.
        half Drawn (float2 uv)
        {
            float2 in01 = step(0.0, uv) * step(uv, 1.0);
            return SAMPLE_TEXTURE2D_LOD(_MainTex, sampler_MainTex, uv, 1).a * in01.x * in01.y;
        }

        // The drawing, grown by the width of the rim.
        half Paper (float2 uv)
        {
            const int around = 16;
            half a = Drawn(uv);
            for (int i = 0; i < around; i++)
            {
                float2 way = float2(cos(i * TWO_PI / around), sin(i * TWO_PI / around)) * _Edge * _MainTex_TexelSize.xy;
                a = max(a, max(Drawn(uv + way), Drawn(uv + way * 0.55)));
            }
            return smoothstep(0.25, 0.75, a);
        }
        ENDHLSL

        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
            ZWrite On ZTest Always
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Sunlight.hlsl"
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; };
            Varyings vert (float3 p : POSITION, float2 uv : TEXCOORD0)
            {
                Varyings o; o.positionWS = TransformObjectToWorld(p); o.positionCS = TransformWorldToHClip(o.positionWS); o.uv = uv; return o;
            }
            half4 frag (Varyings i) : SV_Target
            {
                half a = Paper(i.uv);
                clip(a - 0.04);
                half3 c = _Color.rgb * PaperLight(i.positionWS, _FloorY, _MainLightPosition.xyz);
                return half4(lerp(c, _FlashColor.rgb, _Flash), a * _Color.a);
            }
            ENDHLSL
        }

        Pass
        {
            Tags { "LightMode"="ShadowCaster" }
            ColorMask 0 ZWrite On ZTest LEqual
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };
            Varyings vert (float3 p : POSITION, float2 uv : TEXCOORD0)
            {
                Varyings o; o.positionCS = ApplyShadowClamping(TransformWorldToHClip(TransformObjectToWorld(p))); o.uv = uv; return o;
            }
            half4 frag (Varyings i) : SV_Target { clip(Drawn(i.uv) * _Color.a - 0.4); return 0; }
            ENDHLSL
        }
    }
}
