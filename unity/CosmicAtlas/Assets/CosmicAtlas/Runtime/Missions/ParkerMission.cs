using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>
    /// Parker Solar Probe (docs/missions/parker-solar-probe/research.md).
    ///   * trajectory: JPL Horizons -96 (heliocentric, ecliptic J2000), Mercury / Venus / Earth from Horizons too;
    ///   * spacecraft: NASA 3D Resources model as delivered (its own 2.25-2.33 m x 12.6 cm shield);
    ///   * attitude RECONSTRUCTED: the shield (model -Z) faces the Sun; roll keeps the model's +Y toward ecliptic north
    ///     (NASA documents the Sun-pointing, not the roll; no CK attitude kernels for Parker on NAIF);
    ///   * Sun: blackbody 5772 K photosphere with linear limb darkening, no invented sunspots; corona: Baumbach profile,
    ///     display-stretched, streamers illustrative (Corona.shader).
    /// </summary>
    public class ParkerMission : IMission
    {
        public string Id => "parker";
        const float RSun = 695.7f;        // solar radius, far units (1,000 km)
        static readonly (string name, float radiusKm, Color color, float ls)[] Planets =
        {
            ("mercury", 2439.7f, new Color(0.55f, 0.53f, 0.50f), 1f),   // illustrative grey (no map), airless reflectance
            ("venus", 6051.8f, new Color(0.93f, 0.86f, 0.70f), 0f),     // illustrative cloud-deck tone (no map)
            ("earth", 6371.0f, new Color(0.35f, 0.47f, 0.70f), 0f),     // replaced by NASA Blue Marble when it loads
        };

        MissionHost host;
        Track sc;
        readonly List<(string name, Track track, Transform body, Transform marker)> bodies = new List<(string, Track, Transform, Transform)>();
        Transform sun, glow, coronaT, craft, pathRoot, windRoot;
        Material coronaMat;
        Vector3 sunDir = Vector3.forward;
        Mesh wind, pathMesh; double pathAt = double.NaN; float pathWall;
        Vector3[] windPos;
        public IReadOnlyList<MissionHost.Anchor> Anchors => anchorList;
        readonly List<MissionHost.Anchor> anchorList = new List<MissionHost.Anchor>();

        public Vector3 SunDirection => sunDir;

        public void Build(MissionHost h)
        {
            host = h;
            sc = h.Data.bodies["spacecraft"];
            int far = MissionHost.FarLayer;

            // ── the Sun
            var surf = new Material(h.starSurface);
            surf.SetColor("_StarColor", Blackbody.LinearColor(5772));
            surf.SetFloat("_Intensity", 3.2f); // bright, but granulation and limb darkening stay readable
            surf.SetFloat("_LimbU", 0.6f);
            surf.SetFloat("_GranuleScale", 260f);
            surf.SetFloat("_GranuleContrast", 0.07f);
            surf.SetFloat("_SpotCoverage", 0f); // no invented sunspots
            surf.SetFloat("_Resolved", 1f);
            sun = h.Sphere("Sun", surf, RSun, far).transform;
            var g = new Material(h.starGlow);
            g.SetColor("_StarColor", Blackbody.LinearColor(5772));
            g.SetFloat("_Intensity", 0.3f);
            glow = h.Billboard("SunGlow", g, RSun * 6, far).transform;
            glow.localScale = Vector3.one * RSun * 6;
            coronaMat = new Material(h.corona);
            coronaT = h.Billboard("Corona", coronaMat, 40, far).transform;
            coronaT.localScale = Vector3.one * RSun; // shader: world units per solar radius = object scale

            // ── planets (bodies are positioned individually in double precision; markers keep them findable)
            foreach (var p in Planets)
            {
                if (!h.Data.bodies.TryGetValue(p.name, out var tr)) continue;
                var m = new Material(h.planetSurface);
                m.SetColor("_BaseColor", p.color);
                m.SetFloat("_LommelSeeliger", p.ls);
                m.SetFloat("_BumpStrength", 0f);
                var body = h.Sphere(p.name, m, p.radiusKm * (float)MissionHost.FarScale, far).transform;
                var mk = Marker(p.name + "-marker", p.color);
                bodies.Add((p.name, tr, body, mk));
                if (p.name == "earth") h.StartCoroutine(LoadTexture(h.BaseUrl + "missions/textures/earth_bluemarble_2k.jpg", m));
            }

            // ── orbits (heliocentric, in FarRoot): planets over one period; Parker's whole reconstructed path, fading
            pathRoot = new GameObject("Orbits").transform;
            pathRoot.SetParent(h.FarRoot, false);
            foreach (var (name, tr, _, _) in bodies)
            {
                double period = name == "mercury" ? 87.969 : name == "venus" ? 224.701 : 365.256;
                double t0 = tr.Start;
                h.Polyline(name + "-orbit", tr.Polyline(t0, t0 + period * 86400e3, 360), new Color(0.6f, 0.7f, 0.85f, 0.35f), pathRoot);
            }
            // Parker's path: only the CURRENT orbit (about 90 days back and ahead), refreshed as time moves; the whole 8-year
            // spiral drawn at once was an unreadable tangle
            pathMesh = h.PathMesh("parker-path", pathRoot);

            // ── spacecraft (NASA model), near layer at the origin
            var prefab = Resources.Load<GameObject>("Missions/Parker");
            if (!prefab) throw new System.InvalidOperationException("Resources/Missions/Parker prefab missing");
            craft = Object.Instantiate(prefab).transform;
            craft.name = "ParkerSolarProbe";
            h.SetLayerRecursive(craft.gameObject, MissionHost.NearLayer);
            h.Craft = craft;
            BuildAnchors();
            BuildWind(h);
        }

        /// <summary>
        /// Inspection anchors, in model space (Unity: the importer mirrored glTF x). Order = the web script's list.
        /// Positions: connected components of NASA's model matched to NASA's instrument descriptions (research.md §9);
        /// SPAN, WISPR and ISʘIS are approximate and say so in the UI.
        /// </summary>
        void BuildAnchors()
        {
            void A(string id, Vector3 gltf, float frame) => anchorList.Add(new MissionHost.Anchor(id, new Vector3(-gltf.x, gltf.y, gltf.z), frame));
            A("tps", new Vector3(0f, 0f, -1.42f), 7.5f);
            A("fields", new Vector3(1.114f, 0.773f, -1.264f), 4.5f);
            A("wispr", new Vector3(-0.641f, -0.577f, 0.489f), 3.2f);
            A("sweap-spc", new Vector3(0f, -1.296f, -1.369f), 2.6f);
            A("sweap-span", new Vector3(0.126f, -0.708f, 0.872f), 3.0f);
            A("isois", new Vector3(0.417f, 0.595f, 1.433f), 3.0f);
            A("mag", new Vector3(0f, -0.035f, 3.3f), 6.5f);
            A("arrays", new Vector3(1.692f, -0.062f, 0f), 5.5f);
            A("hga", new Vector3(-0.269f, -0.694f, 0.46f), 3.0f);
        }

        Transform Marker(string name, Color c)
        {
            var go = new GameObject(name) { layer = MissionHost.FarLayer };
            var m = new Mesh { name = name };
            m.SetVertices(new[] { Vector3.zero, Vector3.zero, Vector3.zero, Vector3.zero });
            m.SetUVs(0, new[] { new Vector2(-1, -1), new Vector2(1, -1), new Vector2(1, 1), new Vector2(-1, 1) });
            m.SetUVs(1, new[] { new Vector2(1, 1), new Vector2(1, 1), new Vector2(1, 1), new Vector2(1, 1) });
            m.SetColors(new[] { c, c, c, c });
            m.SetTriangles(new[] { 0, 2, 1, 0, 3, 2 }, 0);
            m.bounds = new Bounds(Vector3.zero, Vector3.one * 2);
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = host.marker; r.shadowCastingMode = ShadowCastingMode.Off;
            return go.transform;
        }

        /// <summary>
        /// Solar-wind VISUALISATION (overlay, off by default, labelled in the UI): streaks flowing radially away from the
        /// Sun around the spacecraft. It shows the direction of the flow SWEAP measures; it is not to scale and not
        /// visible light.
        /// </summary>
        void BuildWind(MissionHost h)
        {
            windRoot = new GameObject("SolarWindVis") { layer = MissionHost.NearLayer }.transform;
            const int N = 260;
            windPos = new Vector3[N];
            var rnd = new System.Random(7);
            for (int i = 0; i < N; i++) windPos[i] = new Vector3((float)(rnd.NextDouble() * 2 - 1) * 14f, (float)(rnd.NextDouble() * 2 - 1) * 14f, (float)(rnd.NextDouble() * 2 - 1) * 14f);
            wind = new Mesh { name = "wind" };
            var v = new Vector3[N * 2]; var c = new Color[N * 2]; var idx = new int[N * 2];
            for (int i = 0; i < N * 2; i++) { idx[i] = i; c[i] = new Color(1f, 0.85f, 0.6f, (i & 1) == 0 ? 0f : 0.45f); }
            wind.vertices = v; wind.colors = c; wind.SetIndices(idx, MeshTopology.Lines, 0);
            wind.bounds = new Bounds(Vector3.zero, Vector3.one * 40);
            windRoot.gameObject.AddComponent<MeshFilter>().sharedMesh = wind;
            var r = windRoot.gameObject.AddComponent<MeshRenderer>(); r.sharedMaterial = h.line; r.shadowCastingMode = ShadowCastingMode.Off;
            windRoot.gameObject.SetActive(false);
        }

        System.Collections.IEnumerator LoadTexture(string url, Material m)
        {
            using var req = UnityEngine.Networking.UnityWebRequestTexture.GetTexture(url);
            yield return req.SendWebRequest();
            if (req.result != UnityEngine.Networking.UnityWebRequest.Result.Success) { Debug.Log($"[Parker] optional texture not loaded: {url} ({req.error})"); yield break; }
            var t = UnityEngine.Networking.DownloadHandlerTexture.GetContent(req);
            t.wrapMode = TextureWrapMode.Repeat; t.anisoLevel = 4;
            m.SetTexture("_MainTex", t);
            m.SetColor("_BaseColor", Color.white);
        }

        public void Spacecraft(double ms, out Vec3d pos, out Vec3d vel) => sc.At(ms, out pos, out vel);

        public float TargetRadiusKm(int target, double ms) => target <= 0 ? 695700f : target == 1 ? 2439.7f : target == 2 ? 6051.8f : 6371.0f;

        public void Labels(List<MissionHost.BodyLabel> into)
        {
            into.Add(new MissionHost.BodyLabel("Sun", sun.position, RSun));
            foreach (var b in bodies) into.Add(new MissionHost.BodyLabel(char.ToUpper(b.name[0]) + b.name.Substring(1), b.body.position, b.body.localScale.x));
        }

        public Vec3d TargetPosition(int target, double ms)
        {
            // 0 = Sun, 1 = Mercury, 2 = Venus, 3 = Earth
            if (target <= 0) return new Vec3d(0, 0, 0);
            string name = target == 1 ? "mercury" : target == 2 ? "venus" : "earth";
            foreach (var b in bodies) if (b.name == name) return b.track.PositionAt(ms);
            return new Vec3d(0, 0, 0);
        }

        public void Tick(double ms, Vec3d origin, float dt)
        {
            float s = (float)MissionHost.FarScale;
            sc.At(ms, out var p, out _);
            var sunRel = (new Vec3d(0, 0, 0) - origin);
            sun.position = sunRel.ToUnity(s);
            glow.position = sun.position; coronaT.position = sun.position;
            sunDir = (new Vec3d(0, 0, 0) - p).ToUnity(1).normalized;
            // far bodies (PlanetSurface) are lit by the shared Atlas sun at its scaled position
            AtlasLighting.SetSun(sun.position, RSun, Blackbody.LinearColor(5772), 1f);
            AtlasLighting.SetExposure(1f);

            bool top = MissionBridge.Get(MissionBridge.S.ShotKind) == MissionHost.ShotTop;
            int overlays = (int)MissionBridge.Get(MissionBridge.S.Overlays);
            pathRoot.gameObject.SetActive(top || (overlays & 1) != 0);
            if (pathRoot.gameObject.activeSelf && (double.IsNaN(pathAt) || System.Math.Abs(ms - pathAt) > 6 * 3600e3) && host.WallTime - pathWall > 0.2f)
            {
                host.FillPath(pathMesh, sc, ms - 90 * 86400e3, ms + 90 * 86400e3, ms, JunoMission.PathPast, JunoMission.PathFuture);
                pathAt = ms; pathWall = host.WallTime;
            }
            foreach (var (name, track, body, marker) in bodies)
            {
                var rel = track.PositionAt(ms) - origin;
                body.position = rel.ToUnity(s);
                marker.position = body.position;
                marker.gameObject.SetActive(top || (overlays & 2) != 0);
            }

            // the spacecraft: shield (model -Z) to the Sun; model +Y toward ecliptic north (roll reconstructed)
            var away = -sunDir;
            var up = Vector3.ProjectOnPlane(Vector3.up, away);
            if (up.sqrMagnitude < 1e-6f) up = Vector3.forward;
            craft.SetPositionAndRotation(Vector3.zero, Quaternion.LookRotation(away, up));
            craft.gameObject.SetActive(!top);

            // solar-wind visualisation: streaks drift away from the Sun (direction only)
            bool showWind = (overlays & 4) != 0 && !top;
            windRoot.gameObject.SetActive(showWind);
            if (showWind)
            {
                var v = wind.vertices;
                float speed = 9f; // m per wall second, a display rate — the real wind is ~10^5 times faster
                for (int i = 0; i < windPos.Length; i++)
                {
                    windPos[i] += away * speed * dt;
                    if (Vector3.Dot(windPos[i], away) > 14f) windPos[i] -= away * 28f;
                    v[2 * i] = windPos[i]; v[2 * i + 1] = windPos[i] + away * 1.6f;
                }
                wind.vertices = v;
            }
            // corona display: a little stronger when Parker is inside ~20 solar radii (the record encounters)
            float rSun = (float)(p.Length / 695700.0);
            // corona display: faint enough that close to the Sun it frames the disc instead of filling the view with haze
            coronaMat.SetFloat("_Intensity", Mathf.Lerp(0.22f, 0.55f, Mathf.InverseLerp(10f, 60f, rSun)));
        }
    }
}
