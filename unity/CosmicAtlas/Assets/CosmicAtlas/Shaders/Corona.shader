// White-light solar corona seen around the Sun (Parker Solar Probe experience).
//  * brightness: the Baumbach (1937) empirical K-corona profile, relative to the mean disk brightness,
//      I(r) = 1e-6 * (0.0532 r^-2.5 + 1.425 r^-7 + 2.565 r^-17),  r = projected distance from Sun centre in solar radii
//    (a standard line-of-sight-integrated profile, as seen from far away; inside the corona it is an approximation).
//  * display: the corona is ~10^6 times fainter than the disk, so it is shown display-STRETCHED (log), the way
//    coronagraph images (e.g. WISPR, LASCO) are, never as a physical brightness. Labelled in the experience.
//  * streamers: a faint angular modulation (illustrative, labelled) — the real streamer belt changes with the solar cycle.
// Drawn on a camera-facing quad centred on the Sun, behind it (depth tested), additive.
Shader "CosmicAtlas/Corona"
{
    Properties
    {
        _Color ("Colour (linear)", Color) = (1, 0.95, 0.88, 1)
        _Intensity ("Display intensity", Float) = 1
        _Extent ("Quad half-size in solar radii", Float) = 40
        _Stretch ("Log stretch floor (decades)", Float) = 5.5
        _Streamers ("Streamer modulation (illustrative)", Range(0, 1)) = 0.25
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-10" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "AtlasCommon.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Color; float _Intensity; float _Extent; float _Stretch; float _Streamers;
            CBUFFER_END

            struct A { float4 pos : POSITION; float2 uv : TEXCOORD0; };
            struct V { float4 pos : SV_POSITION; float2 q : TEXCOORD0; };

            V vert(A i)
            {
                V o;
                // billboard: object origin = Sun centre; the quad's corners are expanded in view space
                float3 c = TransformObjectToWorld(float3(0, 0, 0));
                float scale = length(TransformObjectToWorldDir(float3(1, 0, 0), false)); // world units per solar radius
                float2 corner = i.uv * 2 - 1;
                float3 right = UNITY_MATRIX_V[0].xyz, up = UNITY_MATRIX_V[1].xyz;
                float3 w = c + (right * corner.x + up * corner.y) * _Extent * scale;
                o.pos = TransformWorldToHClip(w);
                o.q = corner * _Extent;
                return o;
            }

            half4 frag(V i) : SV_Target
            {
                float r = length(i.q);
                if (r < 1.0) return 0; // the disk itself is the StarSurface sphere
                float I = 1e-6 * (0.0532 * pow(r, -2.5) + 1.425 * pow(r, -7.0) + 2.565 * pow(r, -17.0));
                // log display stretch: 1e-6 * (floor decades) -> 0, 1e-6 -> 1
                float d = saturate((log10(I) + 6.0 + _Stretch) / _Stretch);
                float ang = atan2(i.q.y, i.q.x);
                float streak = 0.5 + 0.5 * cos(2.0 * ang) ; // equatorial belt (solar-minimum-like), illustrative
                float fine = Fbm3(float3(ang * 6.0, 0.0, 0.0) + 3.1, 3);
                float mod = lerp(1.0, (0.55 + 0.45 * streak) * (0.8 + 0.4 * fine), _Streamers);
                float edge = saturate((_Extent - r) / (0.15 * _Extent)); // fade at the quad edge
                float v = d * d * mod * edge * _Intensity;
                return half4(_Color.rgb * v * max(_AtlasExposure, 1e-3), 1);
            }
            ENDHLSL
        }
    }
}
