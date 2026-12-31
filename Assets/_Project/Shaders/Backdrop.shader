// The far wall: a finished picture that is shown exactly as it was made. Depth of field softens it.
Shader "PencilCase/Backdrop"
{
    Properties
    {
        _MainTex ("Picture", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "Queue"="Geometry-10" "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
        CBUFFER_START(UnityPerMaterial)
            half4 _Color;
        CBUFFER_END
        struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };
        Varyings vert (float3 p : POSITION, float2 uv : TEXCOORD0) { Varyings o; o.positionCS = TransformObjectToHClip(p); o.uv = uv; return o; }
        half4 frag (Varyings i) : SV_Target { return half4(SAMPLE_TEXTURE2D(_MainTex, sampler_MainTex, i.uv).rgb * _Color.rgb, 1); }
        half depth (Varyings i) : SV_Target { return i.positionCS.z; }
        ENDHLSL
        Pass
        {
            Tags { "LightMode"="UniversalForward" }
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            ENDHLSL
        }
        Pass
        {
            Tags { "LightMode"="DepthOnly" }
            Cull Off ColorMask R
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment depth
            ENDHLSL
        }
    }
}
