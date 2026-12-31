// Both passes of Cutout.shader.
#include "Packages/com.unity.render-pipelines.universal/Shaders/2D/Include/Core2D.hlsl"
#pragma vertex vert
#pragma fragment frag

struct Attributes
{
    COMMON_2D_INPUTS
    half4 color : COLOR;
    UNITY_SKINNED_VERTEX_INPUTS
};

struct Varyings
{
    COMMON_2D_OUTPUTS
    half4 color : COLOR;
};

#include "Packages/com.unity.render-pipelines.universal/Shaders/2D/Include/2DCommon.hlsl"
#pragma multi_compile_instancing
#pragma multi_compile _ DEBUG_DISPLAY SKINNED_SPRITE

CBUFFER_START(UnityPerMaterial)
    half4 _Color;
    half4 _FlashColor;
    half _Flash;
CBUFFER_END

Varyings vert (Attributes input)
{
    UNITY_SKINNED_VERTEX_COMPUTE(input);
    SetUpSpriteInstanceProperties();
    input.positionOS = UnityFlipSprite(input.positionOS, unity_SpriteProps.xy);
    Varyings o = CommonUnlitVertex(input);
    o.color = input.color * _Color * unity_SpriteColor;
    return o;
}

half4 frag (Varyings input) : SV_Target
{
    half4 c = CommonUnlitFragment(input, input.color);
    c.rgb = lerp(c.rgb, _FlashColor.rgb, _Flash);
#ifdef SOLID_ONLY
    clip(c.a - 0.6);
#endif
    return c;
}
