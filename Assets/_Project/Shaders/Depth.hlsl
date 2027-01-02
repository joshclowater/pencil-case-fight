// For things that are drawn twice: first only their depth, then their picture.
#ifndef PENCILCASE_DEPTH
#define PENCILCASE_DEPTH

// Browsers may round the two positions differently, and then the picture loses against its own depth and gets holes.
// There the depth goes a hair further back. Everywhere else nothing changes.
float4 BehindPicture(float4 positionCS)
{
#if defined(SHADER_API_GLES3)
    positionCS.z += 0.0002 * positionCS.w;
#endif
    return positionCS;
}
#endif
