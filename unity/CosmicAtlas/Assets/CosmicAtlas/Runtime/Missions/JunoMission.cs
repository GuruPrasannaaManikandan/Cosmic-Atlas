using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>
    /// Juno (docs/missions/juno/research.md).
    ///   * two frames from JPL Horizons -61: CRUISE heliocentric ('spacecraft', with Earth, Mars and Jupiter) until the
    ///     approach, then JUPITER-CENTRED ('spacecraft-jupiter', with the Sun's direction and the Galilean moons);
    ///   * spacecraft: NASA 3D Resources "Juno (A)", unchanged; spin axis = the high-gain antenna axis (model +Y);
    ///   * spin: the documented rates (1 rpm cruise, 2 rpm science, 5 rpm main-engine manoeuvres), shown at their REAL
    ///     speed on the wall clock (the mission clock is compressed; a 2 rpm spin at 10^4x would be a blur);
    ///   * attitude RECONSTRUCTED: the spin axis points toward Earth in cruise (the Earth vector from Horizons) and toward
    ///     the Sun in Jupiter orbit (Earth is within ~11 degrees of the Sun seen from Jupiter; no CK attitude used);
    ///   * Jupiter: NASA/JPL PIA07782 Cassini cylindrical map (Dec 2000 clouds), oblate (polar/equatorial 0.9351), pole
    ///     from the IAU (RA 268.057, Dec 64.495), rotating at System III (870.536 deg/day). The cloud features are the
    ///     2000 map, not those of each date (labelled).
    /// </summary>
    public class JunoMission : IMission
    {
        public string Id => "juno";
        static readonly double ApproachMs = new System.DateTime(2016, 6, 25, 0, 0, 0, System.DateTimeKind.Utc).Subtract(new System.DateTime(1970, 1, 1, 0, 0, 0, System.DateTimeKind.Utc)).TotalMilliseconds;
        const float RJup = 71.492f, RJupPolarRatio = 0.9351f;
        const double EpsDeg = 23.43928;

        MissionHost host;
        Track helio, jov, sunFromJ;
        readonly List<(string name, Track track, Transform body, Transform marker, bool jovian)> bodies = new List<(string, Track, Transform, Transform, bool)>();
        Transform craft, spinner, jupiter, sunT, glowT, helioRoot, jovRoot, jovOrbitLine, fieldRoot;
        Vector3 sunDir = Vector3.forward;
        Mesh pathMesh; double pathAt = double.NaN; float pathWall;
        public static readonly Color PathPast = new Color(1f, 0.78f, 0.4f, 0.85f), PathFuture = new Color(1f, 0.78f, 0.4f, 0.45f), MoonOrbit = new Color(0.5f, 0.85f, 0.72f, 0.3f);
        Quaternion jupiterPole = Quaternion.identity;
        float spinAngle;
        bool jovianMode;
        readonly List<MissionHost.Anchor> anchorList = new List<MissionHost.Anchor>();
        public IReadOnlyList<MissionHost.Anchor> Anchors => anchorList;
        public Vector3 SunDirection => sunDir;
        /// <summary>main-engine manoeuvres (5 rpm): DSM-1, DSM-2, JOI (JPL Horizons event list), +-1 h</summary>
        static readonly double[] Burns =
        {
            Ms(2012, 8, 30, 22, 29), Ms(2012, 9, 3, 22, 29), Ms(2016, 7, 5, 2, 30),
        };

        static double Ms(int y, int mo, int d, int h, int mi) =>
            new System.DateTime(y, mo, d, h, mi, 0, System.DateTimeKind.Utc).Subtract(new System.DateTime(1970, 1, 1, 0, 0, 0, System.DateTimeKind.Utc)).TotalMilliseconds;

        public void Build(MissionHost h)
        {
            host = h;
            helio = h.Data.bodies["spacecraft"];
            jov = h.Data.bodies["spacecraft-jupiter"];
            h.Data.bodies.TryGetValue("sun", out sunFromJ);
            int far = MissionHost.FarLayer;
            helioRoot = new GameObject("HelioOrbits").transform; helioRoot.SetParent(h.FarRoot, false);
            jovRoot = new GameObject("JovianOrbits") { layer = far }.transform;

            // ── the Sun (small at 1-5 AU: surface + glow)
            var surf = new Material(h.starSurface);
            surf.SetColor("_StarColor", Blackbody.LinearColor(5772)); surf.SetFloat("_Intensity", 9f); surf.SetFloat("_LimbU", 0.6f);
            surf.SetFloat("_SpotCoverage", 0f); surf.SetFloat("_Resolved", 0f);
            sunT = h.Sphere("Sun", surf, 695.7f, far).transform;
            var g = new Material(h.starGlow); g.SetColor("_StarColor", Blackbody.LinearColor(5772)); g.SetFloat("_Intensity", 1.4f);
            glowT = h.Billboard("SunGlow", g, 695.7f * 30, far).transform; glowT.localScale = Vector3.one * 695.7f * 30;

            // ── cruise bodies (heliocentric)
            AddBody("earth", 6371f, new Color(0.35f, 0.47f, 0.7f), 0f, false, h.BaseUrl + "missions/textures/earth_bluemarble_2k.jpg");
            AddBody("mars", 3389.5f, new Color(0.72f, 0.45f, 0.30f), 1f, false, null);
            AddBody("jupiter", 69911f, new Color(0.80f, 0.72f, 0.60f), 0f, false, h.BaseUrl + "missions/textures/jupiter_pia07782_2k.jpg");
            foreach (var (name, tr, _, _, jv) in bodies)
            {
                if (jv) continue;
                double period = name == "earth" ? 365.256 : name == "mars" ? 686.98 : 4332.59;
                double t0 = tr.Start, t1 = System.Math.Min(tr.End, t0 + period * 86400e3);
                h.Polyline(name + "-orbit", tr.Polyline(t0, t1, 360), new Color(0.6f, 0.7f, 0.85f, 0.3f), helioRoot);
            }
            h.Polyline("juno-cruise", helio.Polyline(helio.Start, helio.End, 3000), new Color(1f, 0.78f, 0.4f, 0.55f), helioRoot, fadeTail: true);

            // ── Jupiter (jovicentric origin) + the Galilean moons (USGS mosaics of NASA spacecraft data)
            var jm = new Material(h.planetSurface); jm.SetColor("_BaseColor", new Color(0.82f, 0.74f, 0.62f)); jm.SetFloat("_LommelSeeliger", 0f); jm.SetFloat("_BumpStrength", 0f);
            jupiter = h.Sphere("Jupiter", jm, RJup, far).transform;
            jupiter.localScale = new Vector3(RJup, RJup * RJupPolarRatio, RJup) * 1f;
            h.StartCoroutine(LoadTexture(h.BaseUrl + "missions/textures/jupiter_pia07782_2k.jpg", jm));
            var pole = PoleEcliptic(268.057, 64.495);
            jupiterPole = Quaternion.FromToRotation(Vector3.up, pole.ToUnity(1).normalized);
            foreach (var (n, r, c, tex) in new[] { ("io", 1821.6f, new Color(0.85f, 0.78f, 0.45f), "io_2k"), ("europa", 1560.8f, new Color(0.85f, 0.80f, 0.72f), "europa_2k"), ("ganymede", 2634.1f, new Color(0.62f, 0.58f, 0.53f), "ganymede_2k"), ("callisto", 2410.3f, new Color(0.42f, 0.38f, 0.33f), "callisto_2k") })
                AddBody(n, r, c, 1f, true, h.BaseUrl + "assets/astronomy/textures/" + tex + ".jpg");
            foreach (var (name, tr, _, _, jv) in bodies)
            {
                if (!jv) continue;
                double period = name == "io" ? 1.769 : name == "europa" ? 3.551 : name == "ganymede" ? 7.155 : 16.689;
                h.Polyline(name + "-orbit", tr.Polyline(tr.Start, tr.Start + period * 86400e3, 240), MoonOrbit, jovRoot);
            }
            BuildField(h);
            pathMesh = h.PathMesh("juno-orbit-path", jovRoot);

            // ── spacecraft: a spin node under the attitude node, so the spin is about the model's own +Y (HGA) axis
            var prefab = Resources.Load<GameObject>("Missions/Juno");
            if (!prefab) throw new System.InvalidOperationException("Resources/Missions/Juno prefab missing");
            craft = new GameObject("Juno").transform;
            spinner = Object.Instantiate(prefab, craft).transform;
            spinner.name = "JunoSpin";
            h.SetLayerRecursive(craft.gameObject, MissionHost.NearLayer);
            h.Craft = craft;
            BuildAnchors();
        }

        void AddBody(string name, float radiusKm, Color c, float ls, bool jovian, string tex)
        {
            if (!host.Data.bodies.TryGetValue(name, out var tr)) return;
            var m = new Material(host.planetSurface);
            m.SetColor("_BaseColor", c); m.SetFloat("_LommelSeeliger", ls); m.SetFloat("_BumpStrength", 0f);
            var body = host.Sphere(name, m, radiusKm * (float)MissionHost.FarScale, MissionHost.FarLayer).transform;
            var mk = Marker(name + "-marker", c);
            bodies.Add((name, tr, body, mk, jovian));
            if (tex != null) host.StartCoroutine(LoadTexture(tex, m));
        }

        /// <summary>a body's pole (RA, Dec in degrees, ICRF/J2000 equatorial) as an ecliptic J2000 unit vector</summary>
        static Vec3d PoleEcliptic(double raDeg, double decDeg)
        {
            double ra = raDeg * System.Math.PI / 180, dec = decDeg * System.Math.PI / 180, e = EpsDeg * System.Math.PI / 180;
            double x = System.Math.Cos(dec) * System.Math.Cos(ra), y = System.Math.Cos(dec) * System.Math.Sin(ra), z = System.Math.Sin(dec);
            return new Vec3d(x, y * System.Math.Cos(e) + z * System.Math.Sin(e), -y * System.Math.Sin(e) + z * System.Math.Cos(e));
        }

        /// <summary>
        /// Magnetic-field VISUALISATION (overlay bit 4, labelled): field lines of a dipole tilted ~10 degrees from the
        /// rotation axis. Jupiter's real field (Juno's JRM models) is far more complex; this shows only the idea of the
        /// magnetosphere MAG maps. Not visible light, not to scale in brightness.
        /// </summary>
        void BuildField(MissionHost h)
        {
            fieldRoot = new GameObject("FieldVis") { layer = MissionHost.FarLayer }.transform;
            var tilt = Quaternion.AngleAxis(9.6f, Vector3.right);
            for (int k = 0; k < 12; k++)
            {
                float lon = k * 30f;
                foreach (float L in new[] { 4f, 8f, 15f })
                {
                    var pts = new List<Vec3d>();
                    for (int i = 0; i <= 80; i++)
                    {
                        // dipole field line r = L cos^2(lat), in Jupiter radii
                        float lat = Mathf.Lerp(-Mathf.Acos(Mathf.Sqrt(1f / L)), Mathf.Acos(Mathf.Sqrt(1f / L)), i / 80f);
                        float r = L * Mathf.Cos(lat) * Mathf.Cos(lat);
                        var v = tilt * (Quaternion.AngleAxis(lon, Vector3.up) * new Vector3(r * Mathf.Cos(lat), r * Mathf.Sin(lat), 0)) * RJup * 1000f; // km
                        pts.Add(new Vec3d(v.x, v.z, v.y));
                    }
                    h.Polyline("field", pts.ToArray(), new Color(0.45f, 0.75f, 1f, L > 10 ? 0.12f : 0.2f), fieldRoot);
                }
            }
            fieldRoot.gameObject.SetActive(false);
        }

        /// <summary>
        /// Anchors (model space, glTF x mirrored). NASA's model does not name the instruments: positions are matched from
        /// NASA's descriptions where a part fits (MAG at the tip of the array boom, the HGA dish, the main engine) and
        /// otherwise APPROXIMATE (said so in the UI).
        /// </summary>
        void BuildAnchors()
        {
            void A(string id, Vector3 gltf, float frame) => anchorList.Add(new MissionHost.Anchor(id, new Vector3(-gltf.x, gltf.y, gltf.z), frame, spinner));
            A("mwr", new Vector3(2.77f, -0.33f, 0.54f), 5f);
            A("mag", new Vector3(11.255f, -0.08f, -0.147f), 5f);
            A("gravity", new Vector3(0.01f, 1.67f, 0f), 7f);
            A("jedi", new Vector3(0.363f, 0.442f, 0.216f), 4f);
            A("jade", new Vector3(0.259f, 0.455f, -0.347f), 4f);
            A("waves", new Vector3(0f, -0.4f, 0f), 7f);
            A("uvs", new Vector3(-0.194f, 0.48f, -0.381f), 4f);
            A("jiram", new Vector3(0.629f, -0.345f, 1.397f), 4f);
            A("junocam", new Vector3(0.115f, -1.338f, 1.703f), 3f);
            A("arrays", new Vector3(6.0f, 0.04f, 0f), 16f);
            A("vault", new Vector3(-0.12f, -0.40f, 0f), 6f);
            A("engine", new Vector3(0f, -1.55f, 0f), 5f);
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
            if (req.result != UnityEngine.Networking.UnityWebRequest.Result.Success) { Debug.Log($"[Juno] optional texture not loaded: {url} ({req.error})"); yield break; }
            var t = UnityEngine.Networking.DownloadHandlerTexture.GetContent(req);
            t.wrapMode = TextureWrapMode.Repeat; t.anisoLevel = 4;
            m.SetTexture("_MainTex", t); m.SetColor("_BaseColor", Color.white);
        }

        bool Jovian(double ms) => ms >= ApproachMs;

        public float TargetRadiusKm(int target, double ms)
        {
            if (Jovian(ms)) return target == 1 ? 1821.6f : target == 2 ? 1560.8f : target == 3 ? 2634.1f : target == 4 ? 2410.3f : 71492f;
            return target == 1 ? 6371f : target == 2 ? 3389.5f : target == 3 ? 69911f : 695700f;
        }

        public void Labels(List<MissionHost.BodyLabel> into)
        {
            into.Add(new MissionHost.BodyLabel("Sun", sunT.position, 695.7f));
            if (jovianMode) into.Add(new MissionHost.BodyLabel("Jupiter", jupiter.position, RJup));
            foreach (var b in bodies)
                if (b.body.gameObject.activeSelf) into.Add(new MissionHost.BodyLabel(char.ToUpper(b.name[0]) + b.name.Substring(1), b.body.position, b.body.localScale.x));
        }

        public void Spacecraft(double ms, out Vec3d pos, out Vec3d vel)
        {
            if (Jovian(ms)) jov.At(ms, out pos, out vel); else helio.At(ms, out pos, out vel);
        }

        public Vec3d TargetPosition(int target, double ms)
        {
            // cruise: 0 Sun, 1 Earth, 2 Mars, 3 Jupiter; Jupiter years: 0 Jupiter, 1 Io, 2 Europa, 3 Ganymede, 4 Callisto
            bool jv = Jovian(ms);
            string name = jv ? (target == 1 ? "io" : target == 2 ? "europa" : target == 3 ? "ganymede" : target == 4 ? "callisto" : null)
                             : (target == 1 ? "earth" : target == 2 ? "mars" : target == 3 ? "jupiter" : null);
            if (name == null) return new Vec3d(0, 0, 0);
            foreach (var b in bodies) if (b.name == name) return b.track.PositionAt(ms);
            return new Vec3d(0, 0, 0);
        }

        public void Tick(double ms, Vec3d origin, float dt)
        {
            float s = (float)MissionHost.FarScale;
            jovianMode = Jovian(ms);
            Spacecraft(ms, out var p, out var v);
            bool top = MissionBridge.Get(MissionBridge.S.ShotKind) == MissionHost.ShotTop;
            int overlays = (int)MissionBridge.Get(MissionBridge.S.Overlays);

            Vec3d sunPos; // Sun relative to the current frame's centre
            if (jovianMode) sunPos = sunFromJ != null ? sunFromJ.PositionAt(ms) : new Vec3d(-7.4e8, 0, 0);
            else sunPos = new Vec3d(0, 0, 0);
            sunT.position = (sunPos - origin).ToUnity(s); glowT.position = sunT.position;
            sunDir = (sunPos - p).ToUnity(1).normalized;
            AtlasLighting.SetSun(sunT.position, 695.7f, Blackbody.LinearColor(5772), 1f);
            AtlasLighting.SetExposure(1f);

            // frames: the cruise orbit lines live in FarRoot (heliocentric); the Jovian ones are placed at Jupiter
            helioRoot.gameObject.SetActive(!jovianMode && (top || (overlays & 1) != 0));
            jupiter.gameObject.SetActive(jovianMode);
            jupiter.position = (new Vec3d(0, 0, 0) - origin).ToUnity(s);
            jovRoot.position = jupiter.position; fieldRoot.position = jupiter.position;
            jovRoot.gameObject.SetActive(jovianMode && (top || (overlays & 1) != 0));
            // Juno's own polar orbit from the Horizons trajectory: 20 days back, 20 days ahead (refreshed as time moves)
            if (jovianMode && jovRoot.gameObject.activeSelf && (double.IsNaN(pathAt) || System.Math.Abs(ms - pathAt) > 1800e3) && host.WallTime - pathWall > 0.2f)
            {
                host.FillPath(pathMesh, jov, ms - 20 * 86400e3, ms + 20 * 86400e3, ms, PathPast, PathFuture);
                pathAt = ms; pathWall = host.WallTime;
            }
            fieldRoot.gameObject.SetActive(jovianMode && (overlays & 8) != 0);
            // Jupiter: pole from the IAU; System III rotation (870.536 deg/day, W0 284.95 at J2000)
            double d = (ms - 946728000000.0) / 86400000.0;
            float w = (float)((284.95 + 870.536 * d) % 360.0);
            jupiter.rotation = jupiterPole * Quaternion.AngleAxis(-w, Vector3.up);
            fieldRoot.rotation = jupiter.rotation; // the dipole turns with the planet

            foreach (var (name, track, body, marker, jv) in bodies)
            {
                bool on = jv == jovianMode && !(name == "jupiter" && jovianMode);
                body.gameObject.SetActive(on);
                marker.gameObject.SetActive(on && (top || (overlays & 2) != 0));
                if (!on) continue;
                body.position = (track.PositionAt(ms) - origin).ToUnity(s);
                marker.position = body.position;
            }

            // attitude: spin axis (model +Y, the HGA) toward Earth in cruise, toward the Sun at Jupiter (reconstructed)
            Vec3d axisV;
            if (!jovianMode)
            {
                Vec3d earth = new Vec3d(0, 0, 0);
                foreach (var b in bodies) if (b.name == "earth") earth = b.track.PositionAt(ms);
                axisV = earth - p;
            }
            else axisV = sunPos - p;
            var axis = axisV.ToUnity(1).normalized;
            var refDir = Vector3.ProjectOnPlane(Vector3.forward, axis);
            if (refDir.sqrMagnitude < 1e-6f) refDir = Vector3.ProjectOnPlane(Vector3.right, axis);
            craft.SetPositionAndRotation(Vector3.zero, Quaternion.LookRotation(refDir, axis));
            float rpm = 1f;
            foreach (var b in Burns) if (System.Math.Abs(ms - b) < 3600e3) rpm = 5f;
            if (jovianMode && rpm < 5f) rpm = 2f;
            spinAngle = (spinAngle + rpm * 6f * dt) % 360f; // rpm * 360 deg / 60 s, on the wall clock
            spinner.localRotation = Quaternion.AngleAxis(spinAngle, Vector3.up);
            craft.gameObject.SetActive(!top);
            Rpm = rpm;
        }

        public static float Rpm { get; private set; }
    }
}
