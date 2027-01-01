// Drawings on the pages of the notebook. They darken the photographed paper like real crayon, can appear line by line in the order
// they were drawn, glow along their outline, and leave a gap in the page once whoever was drawn there has climbed out.
Shader "PencilCase/Page"
{
    Properties
    {
        _MainTex ("Drawing", 2D) = "white" {}
        _When ("When each spot is drawn, black first", 2D) = "black" {}
        _Drawn ("How much of it is drawn", Float) = 2
        _Ink ("Strength of the crayon", Range(0,1)) = 1
        _Gap ("Gap in the page instead of a drawing", Range(0,1)) = 0
        _GlowColor ("Glow", Color) = (0,0,0,0)
        _Halo ("Width of the glow, as a share of the picture", Float) = 0.03
        [Toggle] _Solid ("Covers what is behind it, for scribbles in the air", Float) = 0
        [HideInInspector] _Src ("Source", Float) = 2
        [HideInInspector] _Dst ("Destination", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
        Cull Off ZWrite Off ZTest Always

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
        TEXTURE2D(_When); SAMPLER(sampler_When);
        CBUFFER_START(UnityPerMaterial)
            float4 _MainTex_TexelSize;
            half4 _GlowColor;
            float _Drawn, _Ink, _Gap, _Halo, _Solid, _Src, _Dst;
        CBUFFER_END
        struct Attributes { float3 positionOS : POSITION; float2 uv : TEXCOORD0; };
        struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };
        Varyings vert (Attributes v) { Varyings o; o.positionCS = TransformObjectToHClip(v.positionOS); o.uv = v.uv; return o; }

        half4 Drawing (float2 uv)
        {
            float2 in01 = step(0.0, uv) * step(uv, 1.0); // The sheet is larger than the drawing, to make room for the glow.
            half4 c = SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, uv);
            c.a *= in01.x * in01.y;
            return c;
        }
        half Shown (float2 uv) { return _Drawn >= 1.0 ? 1.0 : 1.0 - smoothstep(_Drawn - 0.0008, _Drawn + 0.0008, SAMPLE_TEXTURE2D(_When, sampler_When, uv).r); }

        // The drawing, grown to every side.
        half Around (float2 uv, float2 wide)
        {
            half a = 0;
            for (int i = 0; i < 16; i++)
            {
                float2 way = float2(cos(i * TWO_PI / 16), sin(i * TWO_PI / 16)) * wide;
                a += Drawing(uv + way).a + Drawing(uv + way * 0.5).a * 1.5;
            }
            return saturate(a / 20.0);
        }
        float2 Even (float share) { return share * float2(_MainTex_TexelSize.w * _MainTex_TexelSize.x, 1.0); }
        ENDHLSL

        Pass
        {
            Name "Ink"
            Tags { "LightMode"="SRPDefaultUnlit" }
            Blend [_Src] [_Dst], Zero One
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            half4 frag (Varyings i) : SV_Target
            {
                half4 c = Drawing(i.uv);
                if (_Solid > 0.5) return half4(c.rgb, c.a * Shown(i.uv) * _Ink);
                half3 ink = lerp(half3(1, 1, 1), c.rgb, c.a * Shown(i.uv) * _Ink);
                // The page behind lies a little deeper: it is in the shade, most of all under the upper left edge, and the cut edge catches the light.
                half hole = smoothstep(0.35, 0.65, c.a);
                half shade = 1.0 - smoothstep(0.1, 0.9, Drawing(i.uv + Even(0.028) * float2(-1.0, 0.7)).a);
                half3 gap = lerp(half3(1, 1, 1), lerp(half3(0.62, 0.57, 0.54), half3(0.26, 0.22, 0.24), shade), hole);
                return half4(lerp(ink, gap, _Gap), 1.0);
            }
            ENDHLSL
        }

        Pass
        {
            Name "Glow"
            Tags { "LightMode"="UniversalForward" }
            Blend One One, Zero One
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            half4 frag (Varyings i) : SV_Target
            {
                if (_GlowColor.a <= 0.0) return 0; // Most of the time, and then it costs next to nothing.
                half4 c = Drawing(i.uv);
                half halo = Around(i.uv, Even(_Halo)) * (1.0 - 0.75 * c.a);
                half3 light = _GlowColor.rgb * _GlowColor.a * halo;
                return half4(light * (1.0 - _Gap), 0.0);
            }
            ENDHLSL
        }
    }
}
