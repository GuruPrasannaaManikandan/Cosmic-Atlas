// Orbit lines, trails, markers and overlays for the mission experiences: unlit vertex colour x tint, alpha blended,
// no depth write (so faint lines never punch holes in the scene). Overlays drawn with it are labelled in the UI
// ("orbit from JPL Horizons" / "visualisation").
Shader "CosmicAtlas/MissionLine"
{
    Properties
    {
        _Color ("Tint", Color) = (1, 1, 1, 1)
        [Enum(UnityEngine.Rendering.CompareFunction)] _ZTest ("Depth test", Float) = 4
    }
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" "RenderType" = "Transparent" "Queue" = "Transparent" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest [_ZTest]
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
                float4 _Color; float _ZTest;
            CBUFFER_END
            struct A { float4 pos : POSITION; float4 col : COLOR; };
            struct V { float4 pos : SV_POSITION; float4 col : COLOR; };
            V vert(A i) { V o; o.pos = TransformObjectToHClip(i.pos.xyz); o.col = i.col * _Color; return o; }
            half4 frag(V i) : SV_Target { return i.col; }
            ENDHLSL
        }
    }
}
