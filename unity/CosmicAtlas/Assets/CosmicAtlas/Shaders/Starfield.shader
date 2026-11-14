// The star background of the mission views: NASA SVS "Deep Star Maps 2020" (svs.gsfc.nasa.gov/4851), equirectangular in
// J2000 equatorial coordinates, RA 0h at the centre increasing to the LEFT, Dec +90 at the top.
// The scene is ecliptic J2000 mapped to Unity as (x, z, y); this skybox turns the view direction back into equatorial
// RA / Dec (obliquity 23.4393 deg) so the stars sit where they are in the sky.
Shader "CosmicAtlas/Starfield"
{
    Properties
    {
        _MainTex ("Star map (equirectangular, equatorial)", 2D) = "black" {}
        _Exposure ("Exposure", Float) = 0.9
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "Queue" = "Background" "RenderType" = "Background" "PreviewType" = "Skybox" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            TEXTURE2D(_MainTex); SAMPLER(sampler_MainTex);
            CBUFFER_START(UnityPerMaterial)
                float4 _MainTex_ST; float _Exposure;
            CBUFFER_END
            struct A { float4 pos : POSITION; };
            struct V { float4 pos : SV_POSITION; float3 dir : TEXCOORD0; };
            V vert(A i) { V o; o.pos = TransformObjectToHClip(i.pos.xyz); o.dir = i.pos.xyz; return o; }
            half4 frag(V i) : SV_Target
            {
                float3 u = normalize(i.dir);
                float3 ecl = float3(u.x, u.z, u.y);           // Unity (x, y, z) -> ecliptic (x, y, z)
                const float ce = 0.917482, se = 0.397777;     // cos / sin 23.4393 deg
                float3 eq = float3(ecl.x, ecl.y * ce - ecl.z * se, ecl.y * se + ecl.z * ce);
                float ra = atan2(eq.y, eq.x);                  // -pi..pi
                float dec = asin(clamp(eq.z, -1, 1));
                float2 uv = float2(0.5 - ra / (2 * PI), 0.5 + dec / PI);
                // explicit LOD from the screen-space derivative of a seam-free coordinate (no seam line at RA 12h)
                float2 uvAlt = float2(frac(uv.x + 0.5), uv.y);
                float2 dx = ddx(uv), dy = ddy(uv), dxA = ddx(uvAlt), dyA = ddy(uvAlt);
                if (dot(dxA, dxA) + dot(dyA, dyA) < dot(dx, dx) + dot(dy, dy)) { dx = dxA; dy = dyA; }
                half3 c = SAMPLE_TEXTURE2D_GRAD(_MainTex, sampler_MainTex, uv, dx, dy).rgb;
                return half4(c * _Exposure, 1);
            }
            ENDHLSL
        }
    }
}
