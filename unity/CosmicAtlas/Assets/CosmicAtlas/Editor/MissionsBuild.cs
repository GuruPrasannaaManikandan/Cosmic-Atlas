using System;
using System.IO;
using System.Linq;
using CosmicAtlas.Rendering.Missions;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CosmicAtlas.Rendering.Editor
{
    /// <summary>
    /// "MissionsExplorer" WebGL player: the NASA robotic mission Relive experiences (Parker, Juno, Cassini-Huygens).
    ///   Unity.exe -batchmode -quit -projectPath unity/CosmicAtlas -executeMethod CosmicAtlas.Rendering.Editor.MissionsBuild.Build -outDir &lt;dir&gt; -logFile &lt;log&gt;
    /// Steps: import the decoded NASA 3D Resources models (MissionSources/, from scripts/missions/gltf_decompress.mjs)
    /// into prefabs under Missions/Resources/Missions (loaded only for the mission being played), create the scene,
    /// build. The Mars player (MarsPrototypeBuild) is separate and untouched.
    /// </summary>
    public static class MissionsBuild
    {
        const string Root = "Assets/CosmicAtlas/Missions/";
        const string Gen = Root + "Generated/";
        const string Res = Root + "Resources/Missions/";
        const string ScenePath = "Assets/CosmicAtlas/Scenes/Missions.unity";
        static string Sources => Path.GetFullPath(Path.Combine(Application.dataPath, "..", "MissionSources"));

        static readonly (string name, string dir)[] Models =
        {
            ("Parker", "Parker_Solar_Probe"),
            ("Juno", "Juno_A"),
            ("Cassini", "Cassini-Huygens_A"),
            ("CassiniNoHuygens", "Cassini-Huygens_A_without_Hyugens"),
            ("Huygens", "Cassini-Huygens_A_without_Cassini"),
        };

        public static void Build()
        {
            int code;
            try
            {
                var args = Environment.GetCommandLineArgs();
                int i = Array.IndexOf(args, "-outDir");
                string outDir = i >= 0 && i + 1 < args.Length ? args[i + 1] : Path.GetFullPath("Builds/MissionsExplorer");
                ImportModels();
                CreateScene();
                code = BuildPlayer(outDir) ? 0 : 1;
            }
            catch (Exception e) { Debug.LogException(e); code = 2; }
            EditorApplication.Exit(code);
        }

        public static void ImportBatch()
        {
            int code = 0;
            try { ImportModels(); CreateScene(); } catch (Exception e) { Debug.LogException(e); code = 2; }
            EditorApplication.Exit(code);
        }

        public static void ImportModels()
        {
            Directory.CreateDirectory(Gen); Directory.CreateDirectory(Res);
            AssetDatabase.Refresh();
            foreach (var (name, dir) in Models)
            {
                var src = Path.Combine(Sources, dir);
                if (!File.Exists(Path.Combine(src, "model.gltf"))) throw new FileNotFoundException("decoded model missing (run scripts/missions/gltf_decompress.mjs)", src);
                MissionModelImporter.Import(src, Gen + name, Res + name + ".prefab", name);
            }
        }

        static Material Mat(string name, string shader, Action<Material> init)
        {
            var path = Gen + name + ".mat";
            var sh = Shader.Find(shader);
            if (!sh) throw new InvalidOperationException("shader not found: " + shader);
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!m) { m = new Material(sh); AssetDatabase.CreateAsset(m, path); }
            m.shader = sh;
            init(m);
            EditorUtility.SetDirty(m);
            return m;
        }

        public static void CreateScene()
        {
            Directory.CreateDirectory(Gen);
            AssetDatabase.Refresh();
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var starSurface = Mat("StarSurface", "CosmicAtlas/StarSurface", m => { });
            var starGlow = Mat("StarGlow", "CosmicAtlas/StarGlow", m => { m.SetFloat("_Alpha", 0.05f); m.SetFloat("_Beta", 2.2f); });
            var corona = Mat("Corona", "CosmicAtlas/Corona", m => { m.SetFloat("_Extent", 40f); m.SetFloat("_Stretch", 5.5f); m.SetFloat("_Streamers", 0.25f); });
            var planet = Mat("PlanetSurface", "CosmicAtlas/PlanetSurface", m => { m.SetFloat("_Ambient", 0.004f); });
            var line = Mat("MissionLine", "CosmicAtlas/MissionLine", m => { m.SetColor("_Color", Color.white); m.SetFloat("_ZTest", (float)CompareFunction.LessEqual); });
            var highlight = Mat("MissionHighlight", "CosmicAtlas/MissionLine", m => { m.SetColor("_Color", new Color(0.4f, 0.9f, 1f, 1f)); m.SetFloat("_ZTest", (float)CompareFunction.Always); });
            var marker = Mat("MissionMarker", "CosmicAtlas/ParticleBillboard", m =>
            {
                m.SetFloat("_Intensity", 1.6f); m.SetFloat("_Mode", 0); m.SetFloat("_SrcBlend", (float)BlendMode.One); m.SetFloat("_DstBlend", (float)BlendMode.One);
                m.SetFloat("_Softness", 2.5f); m.SetFloat("_MinPixelSize", 5f);
            });

            var ringsMat = Mat("SaturnRings", "CosmicAtlas/SaturnRings", m => { });
            var starsMat = Mat("MissionStars", "CosmicAtlas/Starfield", m => { m.SetFloat("_Exposure", 0.9f); });
            var atmoMat = Mat("MissionAtmosphere", "CosmicAtlas/Atmosphere", m => { });
            var litMat = Mat("MissionLit", "Universal Render Pipeline/Lit", m => { m.SetColor("_BaseColor", Color.white); });
            var prof = AssetDatabase.LoadAssetAtPath<VolumeProfile>(Gen + "MissionsVolume.asset");
            if (!prof)
            {
                prof = ScriptableObject.CreateInstance<VolumeProfile>();
                AssetDatabase.CreateAsset(prof, Gen + "MissionsVolume.asset");
                var bloom = prof.Add<Bloom>(true); bloom.threshold.Override(1.0f); bloom.intensity.Override(0.35f); bloom.scatter.Override(0.6f);
                var tm = prof.Add<Tonemapping>(true); tm.mode.Override(TonemappingMode.ACES);
                EditorUtility.SetDirty(prof);
            }

            // cameras: far (base, scaled space) + near (overlay, the spacecraft in metres)
            var farGo = new GameObject("FarCamera");
            var far = farGo.AddComponent<Camera>();
            far.clearFlags = CameraClearFlags.SolidColor; far.backgroundColor = Color.black;
            far.cullingMask = 1 << MissionHost.FarLayer; far.nearClipPlane = 0.01f; far.farClipPlane = 1e6f; far.fieldOfView = 50;
            var fd = farGo.AddComponent<UniversalAdditionalCameraData>();
            fd.renderType = CameraRenderType.Base; fd.renderPostProcessing = true; fd.antialiasing = AntialiasingMode.None;
            var nearGo = new GameObject("NearCamera");
            var near = nearGo.AddComponent<Camera>();
            near.clearFlags = CameraClearFlags.Depth; near.cullingMask = 1 << MissionHost.NearLayer; near.nearClipPlane = 0.05f; near.farClipPlane = 500; near.fieldOfView = 50;
            var nd = nearGo.AddComponent<UniversalAdditionalCameraData>();
            nd.renderType = CameraRenderType.Overlay; nd.renderPostProcessing = true;
            fd.cameraStack.Add(near);
            farGo.tag = "MainCamera";

            // sunlight for the spacecraft (direction set every frame from the trajectory)
            var sunGo = new GameObject("Sunlight");
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional; sun.color = Blackbody.LinearColor(5772).gamma; sun.intensity = 2.2f;
            sun.shadows = LightShadows.Soft; sun.shadowStrength = 0.92f; sun.cullingMask = 1 << MissionHost.NearLayer;
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.20f, 0.21f, 0.24f); // fill light so the shaded side stays readable (stated in "How this is built")
            RenderSettings.skybox = null;
            RenderSettings.sun = sun;

            var volGo = new GameObject("Volume");
            var vol = volGo.AddComponent<Volume>(); vol.isGlobal = true; vol.sharedProfile = prof;

            var hostGo = new GameObject("MissionHost");
            var host = hostGo.AddComponent<MissionHost>();
            host.nearCam = near; host.farCam = far; host.sunLight = sun; host.volume = vol;
            host.starSurface = starSurface; host.starGlow = starGlow; host.corona = corona; host.planetSurface = planet;
            host.line = line; host.marker = marker; host.highlight = highlight; host.rings = ringsMat; host.lit = litMat; host.stars = starsMat; host.atmosphere = atmoMat;

            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            Debug.Log("[MissionsBuild] scene saved " + ScenePath);
        }

        static bool BuildPlayer(string outDir)
        {
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.SetGraphicsAPIs(BuildTarget.WebGL, new[] { GraphicsDeviceType.OpenGLES3 });
            PlayerSettings.WebGL.template = "PROJECT:AtlasMinimal";
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Disabled;
            PlayerSettings.WebGL.decompressionFallback = false;
            PlayerSettings.WebGL.exceptionSupport = WebGLExceptionSupport.ExplicitlyThrownExceptionsOnly;
            PlayerSettings.WebGL.memorySize = 512;
            PlayerSettings.runInBackground = true;
            PlayerSettings.SetManagedStrippingLevel(UnityEditor.Build.NamedBuildTarget.WebGL, ManagedStrippingLevel.Minimal);
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { ScenePath }, locationPathName = outDir, target = BuildTarget.WebGL, options = BuildOptions.None,
            });
            var s = report.summary;
            Debug.Log($"[MissionsBuild] result={s.result} size={s.totalSize} bytes time={s.totalTime} errors={s.totalErrors} warnings={s.totalWarnings} out={outDir}");
            foreach (var step in report.steps)
                foreach (var m in step.messages.Where(m => m.type == LogType.Error || m.type == LogType.Exception))
                    Debug.LogError("[MissionsBuild] " + m.content);
            return s.result == BuildResult.Succeeded;
        }
    }
}
