using System;
using System.Collections;
using UnityEngine;

namespace CosmicAtlas.Rendering.Mars
{
    /// <summary>
    /// The terrain AROUND the built-in Victoria crater tile (audit T1). The 1 m HiRISE tile covers only ~1.3 x 1.7 km and,
    /// before this, nothing was drawn outside it or in its no-data notches: the camera saw a void and the tile read as a
    /// floating slab. Site mode already draws a horizon (and at Curiosity a far ring); Victoria now gets the same, built
    /// from USGS controlled CTX DTMs by scripts/mars/build_victoria_surroundings.py and served next to the site packages:
    ///
    ///   /mars-sites/victoria/horizon.json|.bin + horizon_albedo.jpg   24 m posts, +-9 km (fills the tile's notches too)
    ///   /mars-sites/victoria/far.json|.bin     + far_albedo.jpg       200 m posts, +-30 km
    ///
    /// Continuity is in the data: the rings are tied to the tile's datum, the local residual is feathered out, and they run
    /// two cells under the tile edge 0.5 m lower (see the script). Here they are loaded and drawn exactly like site mode's
    /// rings: same LOD terrain mesher, no shadows, the same haze and clip distances. Missing files leave the scene as it was.
    /// </summary>
    public sealed partial class MarsPrototype
    {
        string _surroundingsJson = "null";

        IEnumerator VictoriaSurroundings()
        {
            string dir = _siteBase + "victoria/";
            string hm = null, fm = null; byte[] hb = null, fb = null, ha = null, fa = null;
            yield return Fetch(dir + "horizon.json", r => hm = r.downloadHandler.text);
            yield return Fetch(dir + "horizon.bin", r => hb = r.downloadHandler.data);
            yield return Fetch(dir + "horizon_albedo.jpg", r => ha = r.downloadHandler.data);
            yield return Fetch(dir + "far.json", r => fm = r.downloadHandler.text);
            yield return Fetch(dir + "far.bin", r => fb = r.downloadHandler.data);
            yield return Fetch(dir + "far_albedo.jpg", r => fa = r.downloadHandler.data);
            _siteError = null; // optional layers
            if (hm == null || hb == null)
            {
                Debug.LogWarning("[Mars] Victoria surroundings not found: the tile is drawn alone");
                Report("surroundings", "{\"horizon\":null,\"far\":null}");
                yield break;
            }
            try { _horizon = MarsTerrain.Load(hb, hm); } catch (Exception e) { Debug.LogWarning("[Mars] Victoria horizon: " + e.Message); }
            if (fm != null && fb != null)
                try { _far = MarsTerrain.Load(fb, fm); } catch (Exception e) { Debug.LogWarning("[Mars] Victoria far ring: " + e.Message); }
            hb = fb = null;
            _horizonMat = RingMaterial("Victoria horizon", ha);
            if (_far != null) _farMat = RingMaterial("Victoria far", fa);
            int stride = _profile != null ? Mathf.Max(1, _profile.TerrainStride) : 1;
            _horizon?.Build(_world, _horizonMat, 1, false);
            _far?.Build(_world, _farMat, 1, false, 100);
            // tens of km in view: the same ILLUSTRATIVE haze extent and clip planes as site mode's far ring
            _look.FogStart = 2000f; _look.FogEnd = 110000f;
            cam.nearClipPlane = 0.25f; cam.farClipPlane = 90000f;
            ApplySun();
            _surroundingsJson = "{" +
                $"\"horizon\":{(_horizon != null ? $"{{\"triangles\":{_horizon.Triangles},\"chunks\":{_horizon.Chunks.Count},\"width\":{_horizon.Width},\"height\":{_horizon.Height}}}" : "null")}," +
                $"\"far\":{(_far != null ? $"{{\"triangles\":{_far.Triangles},\"chunks\":{_far.Chunks.Count},\"width\":{_far.Width},\"height\":{_far.Height}}}" : "null")}," +
                $"\"fogEnd\":{MiniJson.N(_look.FogEnd)},\"farClip\":{MiniJson.N(cam.farClipPlane)},\"tileStride\":{stride}}}";
            Debug.Log("[Mars] Victoria surroundings: " + _surroundingsJson);
            Report("surroundings", _surroundingsJson);
        }

        /// <summary>a ring material: the terrain material with the ring's own ground image and NO tile-specific maps</summary>
        Material RingMaterial(string name, byte[] jpg)
        {
            var m = new Material(terrainMaterial) { name = name };
            var t = new Texture2D(2, 2, TextureFormat.RGB24, true) { name = name + " albedo" };
            if (jpg == null || !t.LoadImage(jpg))
            {
                t = new Texture2D(4, 4, TextureFormat.RGB24, false);
                var px = new Color32[16]; for (int k = 0; k < 16; k++) px[k] = new Color32(118, 82, 58, 255); // ILLUSTRATIVE regolith tone
                t.SetPixels32(px);
            }
            t.wrapMode = TextureWrapMode.Clamp; t.anisoLevel = 4; t.filterMode = FilterMode.Trilinear;
            t.Apply(true, true);
            m.SetTexture("_BaseMap", t);
            m.SetTexture("_BumpMap", Texture2D.normalTexture); // ring normals come from its own mesh (the tile's 1 m normal map is not for it)
            // the tile material's detail map is the painted traverse (InitExplorer): neutral here. URP's detail albedo is
            // neutral at a linear 0.5 for both the scaled and the x2 variants, so the shader variant stays the same.
            var g = new Texture2D(4, 4, TextureFormat.RGB24, false, true) { name = name + " neutral detail" };
            var gp = new Color32[16]; for (int k = 0; k < 16; k++) gp[k] = new Color32(128, 128, 128, 255);
            g.SetPixels32(gp); g.Apply(false, true);
            m.SetTexture("_DetailAlbedoMap", g);
            m.SetTexture("_DetailNormalMap", Texture2D.normalTexture);
            return m;
        }

        /// <summary>host query (tests): what the surroundings layers are</summary>
        public void Surroundings(string _) => Report("surroundings", _surroundingsJson);
    }
}
