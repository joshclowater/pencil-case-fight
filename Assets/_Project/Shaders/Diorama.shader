// The few things that tumble or roll, so that their light cannot be photographed beforehand: lit by the sun while the game runs.
// It has its own small lighting model instead of URP Lit, so that metal and wet paint have a room to reflect without
// probes, and so that things can fade when they stand in front of somebody.
Shader "PencilCase/Diorama"
{
    Properties
    {
        [MainTexture] _BaseMap ("Colour", 2D) = "white" {}
        [Normal] _BumpMap ("Bumps", 2D) = "bump" {}
        _BumpScale ("Bump strength", Range(0,2)) = 1
        [MainColor] _BaseColor ("Tint and fade", Color) = (1,1,1,1)
        _Smoothness ("Smoothness", Range(0,1)) = 0.2
        _Metallic ("Metal", Range(0,1)) = 0
        _FloorY ("Height of the floor below", Float) = 0
    }
    SubShader
    {
        Tags { "Queue"="Geometry" "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Depth.hlsl"
        TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
        TEXTURE2D(_BumpMap); SAMPLER(sampler_BumpMap);
        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            half4 _BaseColor;
            half _BumpScale, _Smoothness, _Metallic;
            float _FloorY;
        CBUFFER_END
        ENDHLSL

        // Depth first, so a faded prop shows what is behind it and not its own back.
        Pass
        {
            Name "Fill"
            Tags { "LightMode"="SRPDefaultUnlit" }
            ColorMask 0 ZWrite On ZTest LEqual
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            float4 vert (float3 p : POSITION) : SV_POSITION { return BehindPicture(TransformObjectToHClip(p)); }
            half4 frag () : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "Light"
            Tags { "LightMode"="UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
            ZWrite On ZTest LEqual
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Sunlight.hlsl"

            struct Attributes { float3 positionOS : POSITION; float3 normalOS : NORMAL; float4 tangentOS : TANGENT; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 positionWS : TEXCOORD1; half3 normalWS : TEXCOORD2; half4 tangentWS : TEXCOORD3; };

            Varyings vert (Attributes v)
            {
                Varyings o;
                o.positionWS = TransformObjectToWorld(v.positionOS);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.uv = TRANSFORM_TEX(v.uv, _BaseMap);
                o.normalWS = TransformObjectToWorldNormal(v.normalOS);
                o.tangentWS = half4(TransformObjectToWorldDir(v.tangentOS.xyz), v.tangentOS.w * GetOddNegativeScale());
                return o;
            }

            // What a shiny thing sees: a dim floor, a creamy room and a bright window behind the sun.
            half3 Room (float3 way, float3 sun, half smooth)
            {
                half up = smoothstep(-0.5, 0.9, way.y);
                half3 c = lerp(_RoomFloor.rgb * 0.7, _RoomSky.rgb * 1.25, up);
                half tight = lerp(3.0, 60.0, smooth * smooth);
                float3 window = normalize(float3(sun.x, sun.y * 0.8, sun.z));
                return c + half3(1.0, 0.93, 0.78) * pow(saturate(dot(way, window)), tight) * lerp(0.35, 2.6, smooth);
            }

            half4 frag (Varyings i) : SV_Target
            {
                half4 base = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv) * _BaseColor;
                half3 bump = UnpackNormalScale(SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, i.uv), _BumpScale);
                float3 up = normalize(i.normalWS), along = normalize(i.tangentWS.xyz);
                float3 n = normalize(bump.x * along + bump.y * cross(up, along) * i.tangentWS.w + bump.z * up);
                float3 eye = GetWorldSpaceNormalizeViewDir(i.positionWS);

                Light sun = GetMainLight(TransformWorldToShadowCoord(i.positionWS));
                half open = sun.shadowAttenuation * SunInAir(i.positionWS, _FloorY, sun.direction);
                half facing = saturate(dot(n, sun.direction) * 0.88 + 0.12);
                half3 light = sun.color * (facing * open);
                half3 room = lerp(_RoomFloor.rgb, _RoomSky.rgb, n.y * 0.5 + 0.5);
                room += half3(0.10, 0.085, 0.065) * saturate(-n.z); // Bounces back from the player's side of the room.

                half rough = max(0.06, 1.0 - _Smoothness), a2 = rough * rough * rough * rough;
                float3 h = normalize(sun.direction + eye);
                float nh = saturate(dot(n, h)), d = nh * nh * (a2 - 1.0) + 1.0;
                half shine = min(8.0, a2 / (d * d * 3.14159)) * 0.25;
                half3 f0 = lerp(0.04, base.rgb, _Metallic);
                half3 edge = f0 + (max(1.0 - rough, f0) - f0) * pow(1.0 - saturate(dot(n, eye)), 5.0);

                half3 c = base.rgb * (1.0 - 0.7 * _Metallic) * (light + room); // Real metal has no colour of its own, but a paperclip has to be seen.
                c += f0 * shine * light * 3.0;
                c += edge * Room(reflect(-eye, n), sun.direction, _Smoothness) * lerp(0.35, 1.0, _Smoothness) * lerp(0.6, 1.0, open) * (1.0 + 1.3 * _Metallic);
                return half4(Film(c), base.a);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ColorMask 0 ZWrite On ZTest LEqual Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection;
            float4 vert (float3 p : POSITION, float3 n : NORMAL) : SV_POSITION
            {
                return ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(TransformObjectToWorld(p), TransformObjectToWorldNormal(n), _LightDirection)));
            }
            half4 frag () : SV_Target { return 0; }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ColorMask R ZWrite On
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            float4 vert (float3 p : POSITION) : SV_POSITION { return TransformObjectToHClip(p); }
            half frag (float4 p : SV_POSITION) : SV_Target { return p.z; }
            ENDHLSL
        }
    }
}
