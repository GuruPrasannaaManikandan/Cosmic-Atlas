using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>
    /// Cassini-Huygens (docs/missions/cassini-huygens/research.md).
    ///   * frames from JPL Horizons: CRUISE heliocentric ('spacecraft' -82), the SATURN years Saturn-centred
    ///     ('spacecraft-saturn'), and the HUYGENS descent Titan-centred ('huygens' -150: Horizons' PREDICTED descent);
    ///   * spacecraft: NASA 3D Resources "Cassini-Huygens (A)" with the probe until its release (Dec. 25, 2004 02:00 UT,
    ///     NASA), the "(without Hyugens)" variant after; the probe alone ("without Cassini") for the descent;
    ///   * attitude RECONSTRUCTED: Cassini was 3-axis stabilised; its high-gain antenna (model +Y) is held toward the
    ///     Sun-Earth direction (Earth stays within ~6 degrees of the Sun seen from Saturn); no CK kernels used;
    ///   * Saturn: banded colours sampled from NASA's PIA06193 portrait (illustrative map), oblate (0.902), IAU pole;
    ///     rings from the NASA NSSDCA ring fact sheet (SaturnRings.shader);
    ///   * Titan: a featureless orange haze ball (as in visible light); Enceladus: USGS mosaic of NASA Cassini data,
    ///     plume jets from the south pole = VISUALISATION;
    ///   * the end: atmospheric entry at 10:31 UTC (spacecraft time), loss of signal at 10:32 (JPL Horizons header);
    ///     the spacecraft simply stops being drawn: no explosion is shown.
    /// </summary>
    public class CassiniMission : IMission
    {
        public string Id => "cassini";
        static double U(int y, int mo, int d, int h = 0, int mi = 0, int s = 0) =>
            new System.DateTime(y, mo, d, h, mi, s, System.DateTimeKind.Utc).Subtract(new System.DateTime(1970, 1, 1, 0, 0, 0, System.DateTimeKind.Utc)).TotalMilliseconds;
        static readonly double ApproachMs = U(2004, 6, 25);
        static readonly double ReleaseMs = U(2004, 12, 25, 2, 0);
        static readonly double DescentFrom = U(2005, 1, 14, 9, 5, 56), DescentTo = U(2005, 1, 14, 11, 38, 11);
        static readonly double ChuteMs = U(2005, 1, 14, 9, 10, 0); // "within four minutes" of entry (NASA): placed at entry + ~4 min
        static readonly double LosMs = U(2017, 9, 15, 10, 32, 0);
        const float RSat = 60.268f, SatPolar = 0.9020f, RTitan = 2.5747f, REnc = 0.2521f;
        const double EpsDeg = 23.43928;

        MissionHost host;
        Track helio, sat, hu, sunFromS, titan, enceladus;
        readonly List<(string name, Track track, Transform body, Transform marker, int frame)> bodies = new List<(string, Track, Transform, Transform, int)>();
        Transform craft, cassiniWith, cassiniWithout, probe, chute, saturn, rings, sunT, glowT, helioRoot, satRoot, titanT, encT, plume;
        Quaternion satPole;
        Vector3 sunDir = Vector3.forward;
        Mesh pathMesh; double pathAt = double.NaN; float pathWall;
        Vector3 downSmooth;
        readonly List<MissionHost.Anchor> anchorList = new List<MissionHost.Anchor>();
        public IReadOnlyList<MissionHost.Anchor> Anchors => anchorList;
        public Vector3 SunDirection => sunDir;
        public static int Frame { get; private set; } // 0 cruise, 1 Saturn, 2 Huygens descent

        public void Build(MissionHost h)
        {
            host = h;
            helio = h.Data.bodies["spacecraft"];
            sat = h.Data.bodies["spacecraft-saturn"];
            h.Data.bodies.TryGetValue("huygens", out hu);
            h.Data.bodies.TryGetValue("sun", out sunFromS);
            titan = h.Data.bodies["titan"];
            enceladus = h.Data.bodies["enceladus"];
            int far = MissionHost.FarLayer;
            helioRoot = new GameObject("HelioOrbits").transform; helioRoot.SetParent(h.FarRoot, false);
            satRoot = new GameObject("SaturnOrbits") { layer = far }.transform;

            var surf = new Material(h.starSurface);
            surf.SetColor("_StarColor", Blackbody.LinearColor(5772)); surf.SetFloat("_Intensity", 9f); surf.SetFloat("_SpotCoverage", 0f); surf.SetFloat("_Resolved", 0f);
            sunT = h.Sphere("Sun", surf, 695.7f, far).transform;
            var g = new Material(h.starGlow); g.SetColor("_StarColor", Blackbody.LinearColor(5772)); g.SetFloat("_Intensity", 1.4f);
            glowT = h.Billboard("SunGlow", g, 695.7f * 30, far).transform; glowT.localScale = Vector3.one * 695.7f * 30;

            // cruise bodies
            AddBody("venus", 6051.8f, new Color(0.93f, 0.86f, 0.70f), 0f, 0, null);
            AddBody("earth", 6371f, new Color(0.35f, 0.47f, 0.7f), 0f, 0, h.BaseUrl + "missions/textures/earth_bluemarble_2k.jpg");
            AddBody("jupiter", 69911f, new Color(0.8f, 0.72f, 0.6f), 0f, 0, h.BaseUrl + "missions/textures/jupiter_pia07782_2k.jpg");
            AddBody("saturn", 58232f, new Color(0.85f, 0.78f, 0.62f), 0f, 0, h.BaseUrl + "missions/textures/saturn_bands_pia06193_2k.jpg");
            foreach (var (name, tr, _, _, f) in bodies)
            {
                double period = name == "venus" ? 224.7 : name == "earth" ? 365.256 : name == "jupiter" ? 4332.59 : 10759.2;
                h.Polyline(name + "-orbit", tr.Polyline(tr.Start, System.Math.Min(tr.End, tr.Start + period * 86400e3), 360), new Color(0.6f, 0.7f, 0.85f, 0.3f), helioRoot);
            }
            h.Polyline("cassini-cruise", helio.Polyline(helio.Start, helio.End, 4000), new Color(1f, 0.78f, 0.4f, 0.55f), helioRoot, fadeTail: true);

            // Saturn (Saturn-centred) with its rings
            var sm = new Material(h.planetSurface); sm.SetColor("_BaseColor", new Color(0.85f, 0.78f, 0.62f)); sm.SetFloat("_LommelSeeliger", 0f); sm.SetFloat("_BumpStrength", 0f);
            saturn = h.Sphere("Saturn", sm, RSat, far).transform;
            saturn.localScale = new Vector3(RSat, RSat * SatPolar, RSat);
            h.StartCoroutine(LoadTexture(h.BaseUrl + "missions/textures/saturn_bands_pia06193_2k.jpg", sm));
            satPole = Quaternion.FromToRotation(Vector3.up, PoleEcliptic(40.589, 83.537).ToUnity(1).normalized);
            rings = BuildRings(h).transform;

            // Titan and Enceladus (Saturn-centred)
            var tm = new Material(h.planetSurface); tm.SetColor("_BaseColor", new Color(0.86f, 0.62f, 0.30f)); tm.SetFloat("_LommelSeeliger", 0f); tm.SetFloat("_BumpStrength", 0f);
            titanT = h.Sphere("Titan", tm, RTitan, far).transform;
            bodies.Add(("titan", titan, titanT, Marker("titan-marker", new Color(0.9f, 0.65f, 0.3f)), 1));
            if (h.atmosphere)
            {
                // Titan's haze (Atmosphere.shader; absorbing, forward-scattering aerosols to ~600 km, ILLUSTRATIVE
                // coefficients): the orange globe with a glowing limb instead of a flat disc
                const float topKm = 600f; float wpk = (float)MissionHost.FarScale; // far units per km
                var am = new Material(h.atmosphere);
                am.SetFloat("_PlanetRadius", RTitan); am.SetFloat("_AtmoRadius", RTitan + topKm * wpk);
                am.SetVector("_BetaR", new Vector4(2e-5f, 5e-5f, 1.2e-4f, 0) / wpk); am.SetFloat("_BetaM", 6e-3f / wpk);
                am.SetFloat("_MieAbsorb", 2.5f); am.SetFloat("_ScaleHeightR", 40f * wpk); am.SetFloat("_ScaleHeightM", 60f * wpk);
                am.SetFloat("_MieG", 0.6f); am.SetColor("_HazeTint", new Color(1.0f, 0.62f, 0.25f)); am.SetFloat("_Steps", 12); am.SetFloat("_Intensity", 1f);
                var shell = new GameObject("TitanHaze") { layer = far };
                shell.transform.SetParent(titanT, false);
                shell.transform.localScale = Vector3.one * (RTitan + topKm * wpk) / RTitan;
                shell.AddComponent<MeshFilter>().sharedMesh = MissionHost.UnitSphere();
                var sr = shell.AddComponent<MeshRenderer>(); sr.sharedMaterial = am; sr.shadowCastingMode = ShadowCastingMode.Off;
            }
            var em = new Material(h.planetSurface); em.SetColor("_BaseColor", new Color(0.95f, 0.95f, 0.95f)); em.SetFloat("_LommelSeeliger", 1f); em.SetFloat("_BumpStrength", 0.4f);
            encT = h.Sphere("Enceladus", em, REnc, far).transform;
            h.StartCoroutine(LoadTexture(h.BaseUrl + "assets/astronomy/textures/enceladus_2k.jpg", em));
            bodies.Add(("enceladus", enceladus, encT, Marker("enceladus-marker", Color.white), 1));
            h.Polyline("titan-orbit", titan.Polyline(titan.Start, titan.Start + 15.945 * 86400e3, 240), JunoMission.MoonOrbit, satRoot);
            h.Polyline("enceladus-orbit", enceladus.Polyline(enceladus.Start, enceladus.Start + 1.370 * 86400e3, 180), JunoMission.MoonOrbit, satRoot);
            pathMesh = h.PathMesh("cassini-orbit-path", satRoot);
            plume = BuildPlume(h).transform;

            // spacecraft and probe (near layer)
            var withP = Resources.Load<GameObject>("Missions/Cassini");
            var withoutP = Resources.Load<GameObject>("Missions/CassiniNoHuygens");
            var probeP = Resources.Load<GameObject>("Missions/Huygens");
            if (!withP || !withoutP || !probeP) throw new System.InvalidOperationException("Cassini prefabs missing");
            craft = new GameObject("Cassini").transform;
            cassiniWith = Object.Instantiate(withP, craft).transform;
            cassiniWithout = Object.Instantiate(withoutP, craft).transform;
            probe = new GameObject("HuygensProbe").transform;
            Object.Instantiate(probeP, probe);
            chute = BuildChute(h).transform; chute.SetParent(probe, false);
            h.SetLayerRecursive(craft.gameObject, MissionHost.NearLayer);
            h.SetLayerRecursive(probe.gameObject, MissionHost.NearLayer);
            h.Craft = craft;
            BuildAnchors();
        }

        void AddBody(string name, float radiusKm, Color c, float ls, int frame, string tex)
        {
            if (!host.Data.bodies.TryGetValue(name, out var tr)) return;
            var m = new Material(host.planetSurface);
            m.SetColor("_BaseColor", c); m.SetFloat("_LommelSeeliger", ls); m.SetFloat("_BumpStrength", 0f);
            var body = host.Sphere(name, m, radiusKm * (float)MissionHost.FarScale, MissionHost.FarLayer).transform;
            bodies.Add((name, tr, body, Marker(name + "-marker", c), frame));
            if (tex != null) host.StartCoroutine(LoadTexture(tex, m));
        }

        static Vec3d PoleEcliptic(double raDeg, double decDeg)
        {
            double ra = raDeg * System.Math.PI / 180, dec = decDeg * System.Math.PI / 180, e = EpsDeg * System.Math.PI / 180;
            double x = System.Math.Cos(dec) * System.Math.Cos(ra), y = System.Math.Cos(dec) * System.Math.Sin(ra), z = System.Math.Sin(dec);
            return new Vec3d(x, y * System.Math.Cos(e) + z * System.Math.Sin(e), -y * System.Math.Sin(e) + z * System.Math.Cos(e));
        }

        /// <summary>
        /// NASA NSSDCA Saturnian Rings Fact Sheet: radii (km from Saturn's centre), normal optical depth, albedo.
        /// D 66,900-74,510 (1e-5); C 74,658-91,975 (0.05-0.35, albedo 0.12-0.30); B 91,975-117,507 (0.4-2.5, 0.4-0.6);
        /// Cassini Division 117,507-122,340 (0-0.1, 0.2-0.4); A 122,340-136,780 (0.4-1.0, 0.4-0.6) with the Encke gap at
        /// 133,410 (width not in the sheet: ~320 km drawn) and the Keeler gap at 136,487; F ring at 139,826 (0.1, 0.6).
        /// Inside a listed range the value varies smoothly (illustrative, labelled).
        /// </summary>
        GameObject BuildRings(MissionHost h)
        {
            const float inner = 66900f, outer = 140100f;
            const int N = 2048;
            var tex = new Texture2D(N, 1, TextureFormat.RGBA32, false, true) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            var px = new Color[N];
            for (int i = 0; i < N; i++)
            {
                float r = Mathf.Lerp(inner, outer, (i + 0.5f) / N);
                float tau = 0, alb = 0;
                if (r < 74510f) { tau = 1e-5f; alb = 0.2f; }
                else if (r >= 74658f && r < 91975f) { float u = (r - 74658f) / (91975f - 74658f); tau = Mathf.Lerp(0.05f, 0.35f, u * u); alb = Mathf.Lerp(0.15f, 0.2f, u); }
                else if (r >= 91975f && r < 117507f) { float u = (r - 91975f) / (117507f - 91975f); tau = Mathf.Lerp(0.4f, 2.5f, Mathf.Sin(u * Mathf.PI * 0.85f)); alb = Mathf.Lerp(0.45f, 0.58f, u); }
                else if (r >= 117507f && r < 122340f) { tau = 0.08f; alb = 0.3f; }
                else if (r >= 122340f && r < 136780f) { float u = (r - 122340f) / (136780f - 122340f); tau = Mathf.Lerp(0.9f, 0.45f, u); alb = 0.5f; if (Mathf.Abs(r - 133570f) < 160f || Mathf.Abs(r - 136508f) < 20f) tau = 0.01f; }
                else if (Mathf.Abs(r - 139826f) < 25f) { tau = 0.1f; alb = 0.6f; }
                px[i] = new Color(Mathf.Clamp01(tau / 3f), alb, 0, 1);
            }
            tex.SetPixels(px); tex.Apply(false, true);
            var mat = new Material(h.rings);
            mat.SetTexture("_Profile", tex);
            mat.SetFloat("_InnerR", inner / 60268f); mat.SetFloat("_OuterR", outer / 60268f); mat.SetFloat("_PlanetR", 1f);
            // annulus mesh in the object's XZ plane, unit = Saturn radii (object scale = 60.268 far units)
            var go = new GameObject("Rings") { layer = MissionHost.FarLayer };
            var m = new Mesh { name = "Rings" };
            const int seg = 256;
            var v = new List<Vector3>(); var t = new List<int>();
            for (int i = 0; i <= seg; i++)
            {
                float a = 2 * Mathf.PI * i / seg;
                var d = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                v.Add(d * (inner / 60268f)); v.Add(d * (outer / 60268f));
                if (i < seg) { int k = i * 2; t.AddRange(new[] { k, k + 1, k + 2, k + 1, k + 3, k + 2 }); }
            }
            m.SetVertices(v); m.SetTriangles(t, 0); m.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r2 = go.AddComponent<MeshRenderer>(); r2.sharedMaterial = mat; r2.shadowCastingMode = ShadowCastingMode.Off;
            h.RegisterFar(r2);
            go.transform.localScale = Vector3.one * RSat;
            return go;
        }

        /// <summary>Enceladus' south-polar jets: a VISUALISATION (streaks along the south pole axis), labelled.</summary>
        GameObject BuildPlume(MissionHost h)
        {
            var go = new GameObject("EnceladusPlumeVis") { layer = MissionHost.FarLayer };
            var m = new Mesh { name = "plume" };
            var v = new List<Vector3>(); var c = new List<Color>(); var idx = new List<int>();
            var rnd = new System.Random(3);
            for (int i = 0; i < 160; i++)
            {
                // jets leave the south-polar region (the four "tiger stripes"), spreading ~20 degrees, up to ~2 radii
                float ang = (float)rnd.NextDouble() * 2 * Mathf.PI, spread = (float)rnd.NextDouble() * 0.35f;
                var dir = new Vector3(Mathf.Cos(ang) * spread, -1f, Mathf.Sin(ang) * spread).normalized;
                var basePt = new Vector3(Mathf.Cos(ang) * 0.25f, -0.97f, Mathf.Sin(ang) * 0.25f);
                float len = 0.8f + (float)rnd.NextDouble() * 1.4f;
                v.Add(basePt); v.Add(basePt + dir * len);
                c.Add(new Color(0.85f, 0.92f, 1f, 0.35f)); c.Add(new Color(0.85f, 0.92f, 1f, 0f));
                idx.Add(2 * i); idx.Add(2 * i + 1);
            }
            m.SetVertices(v); m.SetColors(c); m.SetIndices(idx, MeshTopology.Lines, 0); m.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = h.line; r.shadowCastingMode = ShadowCastingMode.Off;
            go.transform.localScale = Vector3.one * REnc;
            return go;
        }

        /// <summary>Huygens' main parachute: NASA gives an 8.5 m diameter; the canopy shape is a reconstruction.</summary>
        GameObject BuildChute(MissionHost h)
        {
            var go = new GameObject("MainParachute");
            var m = new Mesh { name = "chute" };
            var v = new List<Vector3>(); var t = new List<int>(); var lines = new List<Vector3>();
            const int seg = 24; const float R = 4.25f, H = 9f;
            v.Add(new Vector3(0, H + 1.6f, 0));
            for (int i = 0; i < seg; i++) { float a = 2 * Mathf.PI * i / seg; v.Add(new Vector3(Mathf.Cos(a) * R, H, Mathf.Sin(a) * R)); }
            for (int i = 0; i < seg; i++) t.AddRange(new[] { 0, 1 + (i + 1) % seg, 1 + i });
            m.SetVertices(v); m.SetTriangles(t, 0); m.RecalculateNormals(); m.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var mat = new Material(h.lit);
            mat.SetColor("_BaseColor", new Color(0.92f, 0.55f, 0.25f)); mat.SetFloat("_Cull", 0f); mat.SetFloat("_Smoothness", 0.2f);
            go.AddComponent<MeshRenderer>().sharedMaterial = mat;
            // suspension lines
            var lg = new GameObject("lines"); lg.transform.SetParent(go.transform, false);
            var lm = new Mesh(); var lv = new List<Vector3>(); var li = new List<int>();
            for (int i = 0; i < seg; i += 3) { lv.Add(v[1 + i]); lv.Add(new Vector3(0, 0.6f, 0)); li.Add(lv.Count - 2); li.Add(lv.Count - 1); }
            lm.SetVertices(lv); lm.SetIndices(li, MeshTopology.Lines, 0);
            lg.AddComponent<MeshFilter>().sharedMesh = lm; lg.AddComponent<MeshRenderer>().sharedMaterial = h.line;
            return go;
        }

        void BuildAnchors()
        {
            void A(string id, Vector3 gltf, float frame) => anchorList.Add(new MissionHost.Anchor(id, new Vector3(-gltf.x, gltf.y, gltf.z), frame, cassiniWith));
            var pallet1 = new Vector3(-0.03f, -1.39f, 1.28f);   // remote-sensing pallet (approximate)
            var pallet2 = new Vector3(-0.04f, -1.40f, -1.12f);  // fields-and-particles pallet (approximate)
            A("iss", pallet1, 4f); A("vims", pallet1 + new Vector3(0.3f, 0.2f, 0), 4f); A("cirs", pallet1 + new Vector3(-0.3f, 0.2f, 0), 4f); A("uvis", pallet1 + new Vector3(0, -0.3f, 0), 4f);
            A("radar", new Vector3(0f, 1.89f, 0f), 9f); A("rss", new Vector3(0f, 1.95f, 0f), 9f);
            A("caps", pallet2, 4f); A("cda", pallet2 + new Vector3(0.3f, 0.2f, 0), 4f); A("inms", pallet2 + new Vector3(-0.3f, 0.2f, 0), 4f);
            A("mag", new Vector3(0.06f, -8.27f, -7.47f), 6f); A("mimi", pallet2 + new Vector3(0, -0.3f, 0), 4f); A("rpws", new Vector3(4.7f, 1.9f, -3.6f), 9f);
            A("huygens", new Vector3(1.405f, -1.115f, 0f), 5f); A("hga", new Vector3(0f, 1.89f, 0f), 9f); A("rtg", new Vector3(-1.24f, -2.30f, -0.72f), 4.5f); A("engine", new Vector3(0f, -2.75f, 0f), 5f);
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
            var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = host.marker; r.shadowCastingMode = ShadowCastingMode.Off;
            return go.transform;
        }

        System.Collections.IEnumerator LoadTexture(string url, Material m)
        {
            using var req = UnityEngine.Networking.UnityWebRequestTexture.GetTexture(url);
            yield return req.SendWebRequest();
            if (req.result != UnityEngine.Networking.UnityWebRequest.Result.Success) { Debug.Log($"[Cassini] optional texture not loaded: {url} ({req.error})"); yield break; }
            var t = UnityEngine.Networking.DownloadHandlerTexture.GetContent(req);
            t.wrapMode = TextureWrapMode.Repeat; t.anisoLevel = 4;
            m.SetTexture("_MainTex", t); m.SetColor("_BaseColor", Color.white);
        }

        public float TargetRadiusKm(int target, double ms)
        {
            if (FrameAt(ms) >= 1) return target == 1 ? 2574.7f : target == 2 ? 252.1f : 60268f;
            return target == 1 ? 6051.8f : target == 2 ? 6371f : target == 3 ? 69911f : target == 4 ? 58232f : 695700f;
        }

        public void Labels(List<MissionHost.BodyLabel> into)
        {
            into.Add(new MissionHost.BodyLabel("Sun", sunT.position, 695.7f));
            if (saturn.gameObject.activeSelf) into.Add(new MissionHost.BodyLabel("Saturn", saturn.position, RSat));
            foreach (var b in bodies)
                if (b.body.gameObject.activeSelf) into.Add(new MissionHost.BodyLabel(char.ToUpper(b.name[0]) + b.name.Substring(1), b.body.position, b.body.localScale.x));
        }

        int FrameAt(double ms) => hu != null && ms >= DescentFrom - 300e3 && ms <= DescentTo + 600e3 && ms <= hu.End ? 2 : ms >= ApproachMs ? 1 : 0;

        public void Spacecraft(double ms, out Vec3d pos, out Vec3d vel)
        {
            int f = FrameAt(ms);
            if (f == 2)
            {
                // the probe, Saturn-centred: Titan (Saturn-centred) + Huygens (Titan-centred), same ecliptic axes
                titan.At(ms, out var tp, out var tv); hu.At(System.Math.Min(ms, hu.End), out var hp, out var hv);
                pos = tp + hp; vel = hv; // velocity relative to TITAN: the camera frames the descent, not Titan's orbit
            }
            else if (f == 1) sat.At(ms, out pos, out vel);
            else helio.At(ms, out pos, out vel);
        }

        public Vec3d TargetPosition(int target, double ms)
        {
            // cruise: 1 Venus, 2 Earth, 3 Jupiter, 4 Saturn; Saturn years: 0 Saturn, 1 Titan, 2 Enceladus
            int f = FrameAt(ms);
            if (f >= 1)
            {
                if (target == 1) return titan.PositionAt(ms);
                if (target == 2) return enceladus.PositionAt(ms);
                return new Vec3d(0, 0, 0);
            }
            string n = target == 1 ? "venus" : target == 2 ? "earth" : target == 3 ? "jupiter" : target == 4 ? "saturn" : null;
            if (n == null) return new Vec3d(0, 0, 0);
            foreach (var b in bodies) if (b.name == n) return b.track.PositionAt(ms);
            return new Vec3d(0, 0, 0);
        }

        public void Tick(double ms, Vec3d origin, float dt)
        {
            float s = (float)MissionHost.FarScale;
            int f = FrameAt(ms); Frame = f;
            Spacecraft(ms, out var p, out var v);
            bool top = MissionBridge.Get(MissionBridge.S.ShotKind) == MissionHost.ShotTop;
            int overlays = (int)MissionBridge.Get(MissionBridge.S.Overlays);

            Vec3d sunPos = f >= 1 ? (sunFromS != null ? sunFromS.PositionAt(ms) : new Vec3d(-1.4e9, 0, 0)) : new Vec3d(0, 0, 0);
            sunT.position = (sunPos - origin).ToUnity(s); glowT.position = sunT.position;
            sunDir = (sunPos - p).ToUnity(1).normalized;
            AtlasLighting.SetSun(sunT.position, 695.7f, Blackbody.LinearColor(5772), 1f);
            AtlasLighting.SetExposure(1f);

            helioRoot.gameObject.SetActive(f == 0 && (top || (overlays & 1) != 0));
            satRoot.gameObject.SetActive(f >= 1 && (top || (overlays & 1) != 0));
            // Cassini's own orbit around Saturn from the Horizons trajectory: 20 days back, 20 days ahead
            if (f >= 1 && satRoot.gameObject.activeSelf && (double.IsNaN(pathAt) || System.Math.Abs(ms - pathAt) > 1800e3) && host.WallTime - pathWall > 0.2f)
            {
                host.FillPath(pathMesh, sat, ms - 20 * 86400e3, System.Math.Min(ms + 20 * 86400e3, sat.End), ms, JunoMission.PathPast, JunoMission.PathFuture);
                pathAt = ms; pathWall = host.WallTime;
            }
            bool satVisible = f >= 1;
            saturn.gameObject.SetActive(satVisible); rings.gameObject.SetActive(satVisible);
            saturn.position = (new Vec3d(0, 0, 0) - origin).ToUnity(s);
            rings.position = saturn.position; satRoot.position = saturn.position;
            double d = (ms - 946728000000.0) / 86400000.0;
            float w = (float)((38.90 + 810.7939024 * d) % 360.0);
            saturn.rotation = satPole * Quaternion.AngleAxis(-w, Vector3.up);
            rings.rotation = satPole;

            foreach (var (name, track, body, marker, fr) in bodies)
            {
                bool on = fr == 0 ? f == 0 : f >= 1;
                body.gameObject.SetActive(on);
                marker.gameObject.SetActive(on && (top || (overlays & 2) != 0));
                if (!on) continue;
                body.position = (track.PositionAt(ms) - origin).ToUnity(s);
                marker.position = body.position;
            }
            encT.rotation = satPole;
            plume.gameObject.SetActive(f >= 1);
            plume.position = encT.position; plume.rotation = satPole;

            // spacecraft: HGA (+Y) toward the Sun-Earth direction (reconstructed); the probe until its release
            var axis = f == 0 ? EarthDir(ms, p) : sunDir;
            var refDir = Vector3.ProjectOnPlane(Vector3.forward, axis);
            if (refDir.sqrMagnitude < 1e-6f) refDir = Vector3.ProjectOnPlane(Vector3.right, axis);
            craft.SetPositionAndRotation(Vector3.zero, Quaternion.LookRotation(refDir, axis));
            bool lost = ms >= LosMs;
            cassiniWith.gameObject.SetActive(ms < ReleaseMs);
            cassiniWithout.gameObject.SetActive(ms >= ReleaseMs);
            craft.gameObject.SetActive(f != 2 && !top && !lost);
            probe.gameObject.SetActive(f == 2 && !top);
            if (f == 2)
            {
                // the probe falls along its velocity relative to Titan; the shield (model -X) faces down the path
                hu.At(System.Math.Min(ms, hu.End), out _, out var hv);
                // the descent direction, low-passed over ~1.5 s: the raw 1-minute predicted velocity made the probe (and the
                // camera framed on it) shake
                var down = hv.ToUnity(1).normalized;
                if (downSmooth.sqrMagnitude < 1e-6f) downSmooth = down.sqrMagnitude > 0 ? down : Vector3.down;
                else if (down.sqrMagnitude > 0) downSmooth = Vector3.Slerp(downSmooth, down, 1f - Mathf.Exp(-dt / 1.5f)).normalized;
                probe.SetPositionAndRotation(Vector3.zero, Quaternion.FromToRotation(Vector3.left, downSmooth));
                chute.gameObject.SetActive(ms >= ChuteMs && ms < DescentTo);
                chute.localRotation = Quaternion.FromToRotation(Vector3.up, Vector3.right); // canopy above the probe, along +X (away from the shield)
                host.Craft = probe;
            }
            else host.Craft = craft;
        }

        Vector3 EarthDir(double ms, Vec3d p)
        {
            foreach (var b in bodies) if (b.name == "earth") return (b.track.PositionAt(ms) - p).ToUnity(1).normalized;
            return sunDir;
        }
    }
}
