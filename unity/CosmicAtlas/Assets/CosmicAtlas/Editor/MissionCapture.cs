using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CosmicAtlas.Rendering.Editor
{
    /// <summary>
    /// Renders a mission prefab in the Editor (graphics device required: no -nographics) from several sides, to check
    /// the import (materials, normals, orientation) independently of the WebGL player.
    ///   Unity.exe -batchmode -quit -projectPath unity/CosmicAtlas -executeMethod CosmicAtlas.Rendering.Editor.MissionCapture.Prefabs -outDir &lt;dir&gt;
    /// </summary>
    public static class MissionCapture
    {
        public static void Prefabs()
        {
            int code = 0;
            try
            {
                var args = Environment.GetCommandLineArgs();
                int i = Array.IndexOf(args, "-outDir");
                string outDir = i >= 0 && i + 1 < args.Length ? args[i + 1] : Path.GetFullPath("Captures");
                Directory.CreateDirectory(outDir);
                foreach (var name in new[] { "Parker" })
                {
                    var prefab = AssetDatabase.LoadAssetAtPath<GameObject>($"Assets/CosmicAtlas/Missions/Resources/Missions/{name}.prefab");
                    if (!prefab) { Debug.LogError("[MissionCapture] missing " + name); code = 1; continue; }
                    Capture(prefab, outDir, name);
                }
            }
            catch (Exception e) { Debug.LogException(e); code = 2; }
            EditorApplication.Exit(code);
        }

        static void Capture(GameObject prefab, string outDir, string name)
        {
            var go = UnityEngine.Object.Instantiate(prefab);
            var b = MissionModelImporter.Bounds(go);
            var lightGo = new GameObject("light");
            var light = lightGo.AddComponent<Light>(); light.type = LightType.Directional; light.intensity = 2.2f;
            RenderSettings.ambientMode = AmbientMode.Flat; RenderSettings.ambientLight = new Color(0.12f, 0.12f, 0.14f);
            var camGo = new GameObject("cam");
            var cam = camGo.AddComponent<Camera>();
            camGo.AddComponent<UniversalAdditionalCameraData>();
            cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(0.02f, 0.02f, 0.03f); cam.fieldOfView = 40;
            var rt = new RenderTexture(1024, 768, 24, RenderTextureFormat.ARGB32);
            cam.targetTexture = rt;
            var views = new (string n, Vector3 dir)[] { ("front", new Vector3(0.6f, 0.35f, -1f)), ("back", new Vector3(-0.5f, 0.3f, 1f)), ("side", new Vector3(1f, 0.2f, 0.1f)) };
            foreach (var (vn, dir) in views)
            {
                var d = dir.normalized;
                cam.transform.position = b.center + d * b.extents.magnitude * 2.6f;
                cam.transform.LookAt(b.center);
                lightGo.transform.rotation = Quaternion.LookRotation(-d + new Vector3(0.3f, -0.4f, 0.2f));
                cam.Render();
                RenderTexture.active = rt;
                var tex = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
                tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0); tex.Apply();
                File.WriteAllBytes(Path.Combine(outDir, $"{name}_{vn}.png"), tex.EncodeToPNG());
                RenderTexture.active = null;
            }
            Debug.Log($"[MissionCapture] {name}: bounds {b.size}");
        }
    }
}
