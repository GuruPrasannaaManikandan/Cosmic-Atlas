// Saturn's main rings for the Cassini experience.
//  * radial structure: a 1-D profile (R = normal optical depth / 3, G = albedo) built by CassiniMission.cs from the
//    NASA NSSDCA Saturnian Rings Fact Sheet (D, C, B, Cassini Division, A with the Encke gap, F). Within a range the
//    sheet gives (e.g. B ring 0.4-2.5) the profile varies inside that range: labelled in the experience.
//  * opacity: Beer-Lambert along the line of sight, 1 - exp(-tau / |cos(view, ring normal)|) — opaque edge-on, thin face-on.
//  * light: sunlit side reflects (albedo x sunlight x phase-free Lambert of the incidence); the unlit side shows only
//    the sunlight diffusing through thin rings (illustrative factor).
//  * Saturn's shadow: a ray from each ring point toward the Sun tested against Saturn's sphere (object origin).
Shader "CosmicAtlas/SaturnRings"
{
    Properties
    {
        _Profile ("Radial profile (R tau/3, G albedo)", 2D) = "black" {}
        _InnerR ("Inner radius (object units)", Float) = 1.1
        _OuterR ("Outer radius (object units)", Float) = 2.32
        _PlanetR ("Planet radius (object units)", Float) = 1
        _Tint ("Ring colour (linear)", Color) = (0.86, 0.78, 0.64, 1)
        _Brightness ("Brightness", Float) = 1.6
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent-5" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "AtlasCommon.hlsl"

            TEXTURE2D(_Profile); SAMPLER(sampler_Profile);
            CBUFFER_START(UnityPerMaterial)
                float _InnerR; float _OuterR; float _PlanetR; float4 _Tint; float _Brightness; float4 _Profile_ST;
            CBUFFER_END

            struct A { float4 pos : POSITION; };
            struct V { float4 pos : SV_POSITION; float3 pOS : TEXCOORD0; float3 pWS : TEXCOORD1; };

            V vert(A i)
            {
                V o;
                o.pOS = i.pos.xyz;
                o.pWS = TransformObjectToWorld(i.pos.xyz);
                o.pos = TransformWorldToHClip(o.pWS);
                return o;
            }

            half4 frag(V i) : SV_Target
            {
                float r = length(i.pOS.xz);
                if (r < _InnerR || r > _OuterR) discard;
                float u = (r - _InnerR) / (_OuterR - _InnerR);
                float4 p = SAMPLE_TEXTURE2D(_Profile, sampler_Profile, float2(u, 0.5));
                float tau = p.r * 3.0;
                float albedo = p.g;
                float3 nWS = normalize(TransformObjectToWorldDir(float3(0, 1, 0)));
                float3 v = normalize(GetCameraPositionWS() - i.pWS);
                float mu = max(abs(dot(nWS, v)), 0.03);
                float alpha = 1.0 - exp(-tau / mu);
                float3 toSun = normalize(_AtlasSunPosRadius.xyz - i.pWS);
                float mu0 = abs(dot(nWS, toSun));
                bool litSide = dot(nWS, toSun) * dot(nWS, v) > 0;
                // Saturn's shadow: does the ray toward the Sun hit the planet sphere (object origin, radius _PlanetR)?
                float3 cWS = TransformObjectToWorld(float3(0, 0, 0));
                float rpWS = _PlanetR * length(TransformObjectToWorldDir(float3(1, 0, 0), false));
                float3 oc = i.pWS - cWS;
                float b = dot(oc, toSun);
                float c = dot(oc, oc) - rpWS * rpWS;
                float shadow = (b < 0 && b * b - c > 0) ? 0.0 : 1.0;
                float light = litSide ? mu0 * albedo : 0.25 * mu0 * albedo * exp(-tau / max(mu0, 0.05)); // unlit side: diffuse transmission (illustrative)
                float3 col = _Tint.rgb * _AtlasSunColor.rgb * light * shadow * _Brightness * max(_AtlasExposure, 1e-3);
                return half4(col, alpha);
            }
            ENDHLSL
        }
    }
}
