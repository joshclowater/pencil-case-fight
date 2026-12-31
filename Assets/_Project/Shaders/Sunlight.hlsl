// The light every shader of the classroom shares. Where the sun gets in was worked out beforehand by Tools/Art/diorama/level.py.
#ifndef PENCILCASE_SUNLIGHT
#define PENCILCASE_SUNLIGHT

half4 _RoomSky, _RoomFloor;       // Set by Diorama.cs.
half4 _ShadeTint;                 // What is left of a colour where the sun does not reach.
float4 _SunRect;                  // Left, front, 1 / width and 1 / depth of the map, in the world. No width: sun everywhere.
TEXTURE2D(_SunMap); SAMPLER(sampler_SunMap); // Red: sun on the floor. Green: the same with only the windows in the way.

half2 SunOnFloor(float2 at)
{
    float2 uv = (at - _SunRect.xy) * _SunRect.zw;
    return _SunRect.z > 0.0 ? SAMPLE_TEXTURE2D_LOD(_SunMap, sampler_SunMap, uv, 0).rg : half2(1, 1);
}

// The same for something in the air: the ray that passes here is followed down to the floor.
half SunInAir(float3 at, float floorY, float3 sun)
{
    return SunOnFloor(at.xz - sun.xz * (max(0.0, at.y - floorY) / max(0.2, sun.y))).g;
}

// Paper figures walk through sun and shade. They only dim a little, because players have to see them.
half3 PaperLight(float3 at, float floorY, float3 sun)
{
    return lerp(half3(0.77, 0.75, 0.81), half3(1.0, 1.0, 1.0), SunInAir(at, floorY, sun));
}

// A film curve for things that are lit while the game runs.
half3 Film(float3 x)
{
    x *= 0.80;
    float3 bright = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14);
    return saturate(lerp(x / (1.0 + 0.25 * x), bright, 0.55));
}
#endif
