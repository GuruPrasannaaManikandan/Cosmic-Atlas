using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using CosmicAtlas.Rendering.Mars;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace CosmicAtlas.Rendering.Editor
{
    /// <summary>
    /// Plain glTF 2.0 (model.gltf + model.bin + PNG/JPG images, as written by scripts/missions/gltf_decompress.mjs from
    /// the NASA 3D Resources GLBs) -> Unity meshes, URP Lit materials and a prefab. Unity has no built-in glTF importer
    /// and the project takes no package for it, so this reads the subset those NASA files use: node hierarchy with TRS
    /// or matrix transforms, triangle primitives with POSITION / NORMAL / TEXCOORD_0 and indices, metallic-roughness
    /// materials with base-colour / normal / emissive textures. Node names are kept (instrument targets use them).
    ///
    /// Handedness: glTF is right-handed (+Y up, +Z forward toward the viewer), Unity left-handed. Mirroring X converts it:
    /// positions and normals (x -> -x), rotations (x, y, z, w) -> (x, -y, -z, w), and the triangle winding is reversed.
    /// UVs: glTF's v runs downward from the image top; Unity's upward: v -> 1 - v.
    /// </summary>
    public static class MissionModelImporter
    {
        public static GameObject Import(string srcDir, string assetDir, string prefabPath, string name)
        {
            srcDir = srcDir.Replace('\\', '/');
            var js = MiniJson.O(MiniJson.Parse(File.ReadAllText(Path.Combine(srcDir, "model.gltf"))));
            var bin = File.ReadAllBytes(Path.Combine(srcDir, (string)MiniJson.O(MiniJson.A(js["buffers"])[0])["uri"]));
            Directory.CreateDirectory(assetDir);

            // ── images: copy into the project and import as textures
            var images = js.TryGetValue("images", out var imo) ? MiniJson.A(imo) : new List<object>();
            var normalImages = new HashSet<int>();
            var linearImages = new HashSet<int>();
            var materials = js.TryGetValue("materials", out var mo) ? MiniJson.A(mo) : new List<object>();
            var texList = js.TryGetValue("textures", out var to) ? MiniJson.A(to) : new List<object>();
            int TexSource(object texInfo) => MiniJson.I(MiniJson.O(texList[MiniJson.I(MiniJson.O(texInfo)["index"])])["source"]);
            foreach (var m in materials.Select(MiniJson.O))
            {
                if (m.TryGetValue("normalTexture", out var nt)) normalImages.Add(TexSource(nt));
                if (m.TryGetValue("pbrMetallicRoughness", out var pbr) && MiniJson.O(pbr).TryGetValue("metallicRoughnessTexture", out var mr)) linearImages.Add(TexSource(mr));
                if (m.TryGetValue("occlusionTexture", out var oc)) linearImages.Add(TexSource(oc));
            }
            var tex = new Texture2D[images.Count];
            for (int i = 0; i < images.Count; i++)
            {
                var uri = (string)MiniJson.O(images[i])["uri"];
                var dst = $"{assetDir}/{name}_{Path.GetFileName(uri)}";
                File.Copy(Path.Combine(srcDir, uri), dst, true);
                AssetDatabase.ImportAsset(dst);
                var ti = (TextureImporter)AssetImporter.GetAtPath(dst);
                ti.textureType = normalImages.Contains(i) ? TextureImporterType.NormalMap : TextureImporterType.Default;
                ti.sRGBTexture = !(normalImages.Contains(i) || linearImages.Contains(i));
                ti.mipmapEnabled = true; ti.maxTextureSize = 2048; ti.anisoLevel = 4;
                ti.textureCompression = TextureImporterCompression.CompressedHQ;
                ti.SaveAndReimport();
                tex[i] = AssetDatabase.LoadAssetAtPath<Texture2D>(dst);
            }

            // ── materials: URP Lit from the metallic-roughness model
            var lit = Shader.Find("Universal Render Pipeline/Lit");
            var mats = new Material[materials.Count];
            for (int i = 0; i < materials.Count; i++)
            {
                var m = MiniJson.O(materials[i]);
                var mname = m.TryGetValue("name", out var nn) ? (string)nn : "material" + i;
                var path = $"{assetDir}/{name}_{Sanitize(mname)}.mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (!mat) { mat = new Material(lit); AssetDatabase.CreateAsset(mat, path); }
                mat.shader = lit;
                Color baseCol = Color.white; float metal = 1, rough = 1;
                if (m.TryGetValue("pbrMetallicRoughness", out var pbo))
                {
                    var p = MiniJson.O(pbo);
                    if (p.TryGetValue("baseColorFactor", out var bc)) { var f = MiniJson.Floats(bc); baseCol = new Color(f[0], f[1], f[2], f[3]); }
                    if (p.TryGetValue("metallicFactor", out var mf)) metal = MiniJson.F(mf);
                    if (p.TryGetValue("roughnessFactor", out var rf)) rough = MiniJson.F(rf);
                    if (p.TryGetValue("baseColorTexture", out var bt)) mat.SetTexture("_BaseMap", tex[TexSource(bt)]);
                    else mat.SetTexture("_BaseMap", null);
                }
                // glTF baseColorFactor is linear; URP's _BaseColor is a gamma-space colour property (converted to linear)
                mat.SetColor("_BaseColor", baseCol.gamma);
                mat.SetFloat("_Metallic", metal);
                mat.SetFloat("_Smoothness", Mathf.Clamp01(1f - rough));
                if (m.TryGetValue("normalTexture", out var ntx))
                {
                    mat.SetTexture("_BumpMap", tex[TexSource(ntx)]);
                    mat.EnableKeyword("_NORMALMAP");
                    mat.SetFloat("_BumpScale", MiniJson.O(ntx).TryGetValue("scale", out var sc) ? MiniJson.F(sc) : 1f);
                }
                else mat.DisableKeyword("_NORMALMAP");
                if (m.TryGetValue("emissiveFactor", out var ef))
                {
                    var e = MiniJson.Floats(ef);
                    if (e[0] + e[1] + e[2] > 0.001f) { mat.EnableKeyword("_EMISSION"); mat.SetColor("_EmissionColor", new Color(e[0], e[1], e[2])); }
                }
                bool blend = m.TryGetValue("alphaMode", out var am) && (string)am == "BLEND";
                mat.SetFloat("_Surface", blend ? 1 : 0);
                mat.SetFloat("_Cull", m.TryGetValue("doubleSided", out var ds) && ds is bool twoSided && twoSided ?(float)CullMode.Off : (float)CullMode.Back);
                mat.renderQueue = blend ? (int)RenderQueue.Transparent : -1;
                EditorUtility.SetDirty(mat);
                mats[i] = mat;
            }

            // ── meshes
            var meshes = MiniJson.A(js["meshes"]);
            var accessors = MiniJson.A(js["accessors"]);
            var views = MiniJson.A(js["bufferViews"]);
            var unityMeshes = new (Mesh mesh, Material[] mats)[meshes.Count];
            var meshAssetPath = $"{assetDir}/{name}_meshes.asset";
            AssetDatabase.DeleteAsset(meshAssetPath);
            var container = ScriptableObject.CreateInstance<MissionMeshContainer>();
            AssetDatabase.CreateAsset(container, meshAssetPath);
            int tris = 0;
            for (int mi = 0; mi < meshes.Count; mi++)
            {
                var md = MiniJson.O(meshes[mi]);
                var prims = MiniJson.A(md["primitives"]);
                var pos = new List<Vector3>(); var nrm = new List<Vector3>(); var uv = new List<Vector2>();
                var subs = new List<int[]>(); var subMats = new List<Material>();
                foreach (var po in prims)
                {
                    var p = MiniJson.O(po);
                    if (p.TryGetValue("mode", out var mode) && MiniJson.I(mode) != 4) continue; // triangles only
                    // a primitive WITHOUT a material is a modelling helper, not hardware (NASA's Parker GLB has a 1 m cube
                    // at its root node; NASA's own preview render does not show it). Skipped, and logged.
                    if (!p.ContainsKey("material")) { Debug.Log($"[MissionModelImporter] {name}: skipped a primitive without a material in mesh '{(md.TryGetValue("name", out var hn) ? hn : mi)}' (modelling helper)"); continue; }
                    var at = MiniJson.O(p["attributes"]);
                    int baseV = pos.Count;
                    var P = ReadVec(bin, accessors, views, MiniJson.I(at["POSITION"]), 3);
                    int n = P.Length / 3;
                    for (int k = 0; k < n; k++) pos.Add(new Vector3(-P[3 * k], P[3 * k + 1], P[3 * k + 2]));
                    if (at.TryGetValue("NORMAL", out var na))
                    {
                        var N = ReadVec(bin, accessors, views, MiniJson.I(na), 3);
                        for (int k = 0; k < n; k++) nrm.Add(new Vector3(-N[3 * k], N[3 * k + 1], N[3 * k + 2]));
                    }
                    else for (int k = 0; k < n; k++) nrm.Add(Vector3.zero);
                    if (at.TryGetValue("TEXCOORD_0", out var ta))
                    {
                        var T = ReadVec(bin, accessors, views, MiniJson.I(ta), 2);
                        for (int k = 0; k < n; k++) uv.Add(new Vector2(T[2 * k], 1f - T[2 * k + 1]));
                    }
                    else for (int k = 0; k < n; k++) uv.Add(Vector2.zero);
                    int[] idx;
                    if (p.TryGetValue("indices", out var ia)) idx = ReadIndices(bin, accessors, views, MiniJson.I(ia));
                    else idx = Enumerable.Range(0, n).ToArray();
                    for (int k = 0; k < idx.Length; k += 3) { int t = idx[k + 1]; idx[k + 1] = idx[k + 2]; idx[k + 2] = t; } // winding
                    for (int k = 0; k < idx.Length; k++) idx[k] += baseV;
                    subs.Add(idx);
                    subMats.Add(p.TryGetValue("material", out var pm) ? mats[MiniJson.I(pm)] : null);
                    tris += idx.Length / 3;
                }
                if (subs.Count == 0) { unityMeshes[mi] = (null, null); continue; }
                var mesh = new Mesh { name = $"{name}_{(md.TryGetValue("name", out var mn) ? (string)mn : "mesh" + mi)}" };
                mesh.indexFormat = pos.Count > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16;
                mesh.SetVertices(pos); mesh.SetNormals(nrm); mesh.SetUVs(0, uv);
                mesh.subMeshCount = subs.Count;
                for (int s = 0; s < subs.Count; s++) mesh.SetTriangles(subs[s], s, false);
                if (nrm.All(v => v == Vector3.zero)) mesh.RecalculateNormals();
                mesh.RecalculateBounds();
                if (subMats.Any(x => x && x.GetTexture("_BumpMap"))) mesh.RecalculateTangents();
                AssetDatabase.AddObjectToAsset(mesh, container);
                unityMeshes[mi] = (mesh, subMats.ToArray());
            }

            // ── node hierarchy
            var nodes = MiniJson.A(js["nodes"]);
            var scene = MiniJson.O(MiniJson.A(js["scenes"])[js.TryGetValue("scene", out var so) ? MiniJson.I(so) : 0]);
            var root = new GameObject(name);
            GameObject Build(int ni, Transform parent)
            {
                var nd = MiniJson.O(nodes[ni]);
                var go = new GameObject(nd.TryGetValue("name", out var nn) ? (string)nn : "node" + ni);
                go.transform.SetParent(parent, false);
                if (nd.TryGetValue("matrix", out var mx))
                {
                    var f = MiniJson.Floats(mx);
                    var M = new Matrix4x4(); for (int k = 0; k < 16; k++) M[k % 4, k / 4] = f[k]; // column-major
                    var S = Matrix4x4.Scale(new Vector3(-1, 1, 1)); M = S * M * S; // mirror X
                    go.transform.localPosition = M.GetColumn(3);
                    go.transform.localRotation = M.rotation;
                    go.transform.localScale = M.lossyScale;
                }
                else
                {
                    if (nd.TryGetValue("translation", out var tr)) { var t = MiniJson.Floats(tr); go.transform.localPosition = new Vector3(-t[0], t[1], t[2]); }
                    if (nd.TryGetValue("rotation", out var ro)) { var q = MiniJson.Floats(ro); go.transform.localRotation = new Quaternion(q[0], -q[1], -q[2], q[3]); }
                    if (nd.TryGetValue("scale", out var sc)) { var s = MiniJson.Floats(sc); go.transform.localScale = new Vector3(s[0], s[1], s[2]); }
                }
                if (nd.TryGetValue("mesh", out var me) && unityMeshes[MiniJson.I(me)].mesh != null)
                {
                    var (mesh, sm) = unityMeshes[MiniJson.I(me)];
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var r = go.AddComponent<MeshRenderer>();
                    r.sharedMaterials = sm;
                    r.shadowCastingMode = ShadowCastingMode.On;
                    r.receiveShadows = true;
                }
                if (nd.TryGetValue("children", out var ch)) foreach (var c in MiniJson.A(ch)) Build(MiniJson.I(c), go.transform);
                return go;
            }
            foreach (var r in MiniJson.A(scene["nodes"])) Build(MiniJson.I(r), root.transform);
            AssetDatabase.SaveAssets();
            var prefab = PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            UnityEngine.Object.DestroyImmediate(root);
            var b = Bounds(prefab);
            Debug.Log($"[MissionModelImporter] {name}: {meshes.Count} meshes, {tris} triangles, {mats.Length} materials, {tex.Length} textures; bounds size {b.size} centre {b.center} -> {prefabPath}");
            return prefab;
        }

        public static Bounds Bounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<MeshFilter>();
            var b = new Bounds();
            bool first = true;
            foreach (var mf in rs)
            {
                if (!mf.sharedMesh) continue;
                var M = mf.transform.localToWorldMatrix;
                foreach (var v in mf.sharedMesh.vertices)
                {
                    var p = M.MultiplyPoint3x4(v);
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; } else b.Encapsulate(p);
                }
            }
            return b;
        }

        static string Sanitize(string s) => new string(s.Select(c => char.IsLetterOrDigit(c) || c == '_' || c == '-' ? c : '_').ToArray());

        static float[] ReadVec(byte[] bin, List<object> accessors, List<object> views, int ai, int comps)
        {
            var a = MiniJson.O(accessors[ai]);
            if (MiniJson.I(a["componentType"]) != 5126) throw new NotSupportedException("only float32 vertex attributes are supported");
            var v = MiniJson.O(views[MiniJson.I(a["bufferView"])]);
            int count = MiniJson.I(a["count"]);
            int off = (v.TryGetValue("byteOffset", out var bo) ? MiniJson.I(bo) : 0) + (a.TryGetValue("byteOffset", out var ao) ? MiniJson.I(ao) : 0);
            int stride = v.TryGetValue("byteStride", out var bs) ? MiniJson.I(bs) : comps * 4;
            var r = new float[count * comps];
            for (int i = 0; i < count; i++)
                for (int c = 0; c < comps; c++) r[i * comps + c] = BitConverter.ToSingle(bin, off + i * stride + c * 4);
            return r;
        }

        static int[] ReadIndices(byte[] bin, List<object> accessors, List<object> views, int ai)
        {
            var a = MiniJson.O(accessors[ai]);
            var v = MiniJson.O(views[MiniJson.I(a["bufferView"])]);
            int count = MiniJson.I(a["count"]), ct = MiniJson.I(a["componentType"]);
            int off = (v.TryGetValue("byteOffset", out var bo) ? MiniJson.I(bo) : 0) + (a.TryGetValue("byteOffset", out var ao) ? MiniJson.I(ao) : 0);
            var r = new int[count];
            for (int i = 0; i < count; i++)
                r[i] = ct == 5125 ? (int)BitConverter.ToUInt32(bin, off + 4 * i) : ct == 5123 ? BitConverter.ToUInt16(bin, off + 2 * i) : bin[off + i];
            return r;
        }
    }
}
