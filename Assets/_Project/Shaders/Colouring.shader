// A picture on the canvas that is coloured in stroke by stroke: up and down in slanting rows, from left to right. MapView moves a crayon along.
Shader "PencilCase/Colouring"
{
    Properties
    {
        [PerRendererData] _MainTex ("Coloured picture", 2D) = "white" {}
        _Done ("How much of it is coloured in", Range(0,1)) = 1
        _Rows ("Strokes", Float) = 12
        _Slant ("How far a stroke leans, as a share of the picture", Float) = 0.3
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" "PreviewType"="Plane" "CanUseSpriteAtlas"="False" }
        Cull Off Lighting Off ZWrite Off ZTest [unity_GUIZTestMode]
        Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            sampler2D _MainTex; float _Done, _Rows, _Slant;
            struct Varyings { float4 pos : SV_POSITION; fixed4 color : COLOR; float2 uv : TEXCOORD0; };
            Varyings vert (appdata_full v) { Varyings o; o.pos = UnityObjectToClipPos(v.vertex); o.color = v.color; o.uv = v.texcoord.xy; return o; }

            fixed4 frag (Varyings i) : SV_Target
            {
                fixed4 c = tex2D(_MainTex, i.uv) * i.color;
                if (_Done >= 1.0) return c;
                // 0 at the left end of the first stroke and 1 at the right end of the last one, with edges that are not quite straight.
                float across = (i.uv.x + _Slant * i.uv.y) / (1.0 + _Slant) * _Rows + 0.13 * sin(i.uv.y * 23.0 + floor(i.uv.x * 9.0)) + 0.07 * sin(i.uv.y * 61.0);
                float row = clamp(floor(across), 0.0, _Rows - 1.0);
                float along = fmod(row, 2.0) < 0.5 ? i.uv.y : 1.0 - i.uv.y;
                float when = (row + along) / _Rows;
                c.a *= 1.0 - smoothstep(_Done - 0.004, _Done + 0.001, when);
                return c;
            }
            ENDCG
        }
    }
}
