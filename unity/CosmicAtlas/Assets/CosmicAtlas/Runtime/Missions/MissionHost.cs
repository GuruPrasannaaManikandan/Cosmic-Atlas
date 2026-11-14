using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using CosmicAtlas.Rendering.Mars;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>One mission's 3-D content, driven by the host every frame. Plain classes (not MonoBehaviours).</summary>
    public interface IMission
    {
        string Id { get; }
        /// <summary>build bodies, lines and the spacecraft (called once the trajectory is loaded)</summary>
        void Build(MissionHost host);
        /// <summary>heliocentric (or planetocentric) km position the floating origin follows, and the spacecraft velocity</summary>
        void Spacecraft(double ms, out Vec3d pos, out Vec3d vel);
        /// <summary>direction from the spacecraft to the body a 'wide' shot frames (target index from the script)</summary>
        Vec3d TargetPosition(int target, double ms);
        /// <summary>per-frame update: place far bodies relative to origin, set the spacecraft attitude</summary>
        void Tick(double ms, Vec3d origin, float wallDt);
        /// <summary>instrument / part anchors on the spacecraft (local, metres), in the order the web script lists them</summary>
        IReadOnlyList<MissionHost.Anchor> Anchors { get; }
        /// <summary>light direction (unit, from the spacecraft toward the Sun) in Unity space</summary>
        Vector3 SunDirection { get; }
        /// <summary>radius (km) of the body a 'wide' shot frames</summary>
        float TargetRadiusKm(int target, double ms);
        /// <summary>the named bodies in the scene this frame (far-space position relative to the origin, radius in far units)</summary>
        void Labels(List<MissionHost.BodyLabel> into);
    }

    /// <summary>
    /// Host for the NASA robotic mission Relive experiences (one player, one scene; the mission is chosen by the page).
    /// Rendering is split in two cameras so heliocentric distances never touch float precision or the depth buffer:
    ///   far  (base)    layer FarLayer:  bodies, orbits and the corona in SCALED space, 1 unit = 1,000 km, positioned
    ///                                   relative to the floating origin (the spacecraft) in double precision;
    ///   near (overlay) layer NearLayer: the spacecraft at the origin in metres.
    /// Both cameras share the rig's rotation; the far camera sits at the rig's offset scaled by 1e-6 (m -> 1,000 km).
    /// </summary>
    public class MissionHost : MonoBehaviour
    {
        public const int NearLayer = 29, FarLayer = 30;
        public const double FarScale = 1e-3; // world units per km in the far scene

        [Header("Scene (set by MissionsBuild)")]
        public Camera nearCam;
        public Camera farCam;
        public Light sunLight;
        public Volume volume;
        public Material starSurface, starGlow, corona, planetSurface, line, marker, highlight;
        public Material rings, lit; // Saturn's rings (SaturnRings.shader) and a plain URP Lit (Huygens' parachute)
        public Material stars, atmosphere; // atmosphere: Atmosphere.shader (Titan's haze)      // NASA SVS Deep Star Maps 2020 skybox (Starfield.shader); texture loaded at start
        public struct BodyLabel { public string name; public Vector3 far; public float radius; public BodyLabel(string n, Vector3 f, float r) { name = n; far = f; radius = r; } }
        readonly List<BodyLabel> labels = new List<BodyLabel>();
        public TextAsset editorTrajectory; // Editor / capture fallback when there is no host page

        public struct Anchor
        {
            public string id; public Vector3 local; public float frameDist; public Transform parent;
            public Anchor(string id, Vector3 local, float frameDist, Transform parent = null) { this.id = id; this.local = local; this.frameDist = frameDist; this.parent = parent; }
            public Vector3 World(Transform root) => (parent ? parent : root).TransformPoint(local);
        }

        public Trajectory Data { get; private set; }
        public Transform FarRoot { get; private set; }   // heliocentric far objects that tolerate float offsets (orbit lines)
        public Transform Craft { get; set; }             // spacecraft root (near layer, at the origin)
        public string BaseUrl { get; private set; } = "/";
        public string MissionId { get; private set; } = "parker";
        public int Quality { get; private set; } = 1;
        public float WallTime { get; private set; }
        public double Ms { get; private set; }
        public Vec3d Origin { get; private set; }

        IMission mission;
        bool ready;
        // camera rig
        Quaternion rigRot = Quaternion.identity, rigFrom, rigTo;
        float rigDist = 12, distFrom, distTo, blend = 1, fov = 50, fovFrom, fovTo;
        float userAzim, userElev, userZoom = 1;
        double lastShotSeq = -1, lastTapSeq = 0;
        int lastShotKind = -1;
        float reportAt;
        Vector3 focusLocal, focusFrom, focusTo; // the near-space point the camera looks at (spacecraft or an instrument)
        int lastInstrument = -1;

        public static MissionHost Instance { get; private set; }

        void Awake()
        {
            Instance = this;
            Application.targetFrameRate = -1;
#if UNITY_WEBGL && !UNITY_EDITOR
            WebGLInput.captureAllKeyboardInput = false; // the page owns the keyboard
#endif
        }

        IEnumerator Start()
        {
            ParseConfig(MissionBridge.Config());
            mission = MissionId switch
            {
                "parker" => new ParkerMission(),
                "juno" => new JunoMission(),
                "cassini" => new CassiniMission(),
                _ => null,
            };
            if (mission == null) { Fail($"unknown mission '{MissionId}'"); yield break; }

            string json = null;
            var url = BaseUrl + "missions/" + MissionId + "/trajectory.json";
#if UNITY_EDITOR
            if (editorTrajectory) json = editorTrajectory.text;
            else
            {
                // Editor / batch capture: the same file the web app serves
                var local = System.IO.Path.GetFullPath(System.IO.Path.Combine(Application.dataPath, "..", "..", "..", "frontend", "public", "missions", MissionId, "trajectory.json"));
                if (System.IO.File.Exists(local)) json = System.IO.File.ReadAllText(local);
            }
#endif
            if (json == null)
            {
                using var req = UnityWebRequest.Get(url);
                yield return req.SendWebRequest();
                if (req.result != UnityWebRequest.Result.Success) { Fail($"trajectory {url}: {req.error}"); yield break; }
                json = req.downloadHandler.text;
            }
            var t0 = Time.realtimeSinceStartup;
            try { Data = Trajectory.Parse(json); }
            catch (Exception e) { Fail("trajectory parse: " + e.Message); yield break; }
            var parseMs = (Time.realtimeSinceStartup - t0) * 1000f;

            FarRoot = new GameObject("FarRoot").transform;
            FarRoot.gameObject.layer = FarLayer;
            try { mission.Build(this); }
            catch (Exception e) { Fail("build: " + e); yield break; }
            StartCoroutine(LoadStars());
            if (sunLight) sunLight.intensity = 1.35f; // white surfaces (Parker's shield, Cassini's dish) no longer clip to flat white
            RenderSettings.ambientLight = new Color(0.20f, 0.21f, 0.24f); // fill light (stated in "How this is built")
            ApplyQuality();
            // NO Shader.WarmupAllShaders(): on WebGL it compiles every variant of every loaded shader (URP Lit has
            // thousands) on the main thread — measured as a ~90 s page freeze right after opening a mission. Shaders now
            // compile when first drawn (a stall under a second, once).
            var warmMs = 0f;
            ready = true;
            var sb = new StringBuilder("{");
            sb.Append("\"mission\":").Append(MiniJson.Q(MissionId));
            sb.Append(",\"parseMs\":").Append(MiniJson.N(Math.Round(parseMs, 1)));
            sb.Append(",\"warmMs\":").Append(MiniJson.N(Math.Round(warmMs, 1)));
            sb.Append(",\"bodies\":[");
            int k = 0;
            foreach (var kv in Data.bodies) { if (k++ > 0) sb.Append(','); sb.Append("{\"name\":").Append(MiniJson.Q(kv.Key)).Append(",\"samples\":").Append(kv.Value.Count).Append('}'); }
            sb.Append("],\"anchors\":[");
            for (int i = 0; i < mission.Anchors.Count; i++) { if (i > 0) sb.Append(','); sb.Append(MiniJson.Q(mission.Anchors[i].id)); }
            sb.Append("],\"retrieved\":").Append(MiniJson.Q(Data.retrieved)).Append('}');
            MissionBridge.Report("ready", sb.ToString());
        }

        void ParseConfig(string cfg)
        {
            if (string.IsNullOrEmpty(cfg)) return;
            try
            {
                var o = MiniJson.O(MiniJson.Parse(cfg));
                if (o.TryGetValue("mission", out var m)) MissionId = (string)m;
                if (o.TryGetValue("base", out var b)) BaseUrl = (string)b;
                if (!BaseUrl.EndsWith("/")) BaseUrl += "/";
            }
            catch (Exception e) { Debug.LogWarning("[MissionHost] bad config: " + e.Message); }
        }

        void Fail(string msg)
        {
            Debug.LogError("[MissionHost] " + msg);
            MissionBridge.Report("error", "{\"message\":" + MiniJson.Q(msg) + "}");
        }

        void ApplyQuality()
        {
            var asset = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
            if (asset)
            {
                asset.shadowDistance = Quality >= 2 ? 40 : Quality == 1 ? 25 : 0;
                asset.renderScale = Quality == 0 ? 0.8f : 1f;
                asset.msaaSampleCount = Quality >= 2 ? 4 : Quality == 1 ? 2 : 1;
            }
            if (sunLight) sunLight.shadows = Quality == 0 ? LightShadows.None : LightShadows.Soft;
        }

        void Update()
        {
            if (!ready) return;
            MissionBridge.Poll();
            WallTime += Time.unscaledDeltaTime;
            AtlasLighting.SetTime(WallTime);
            int q = (int)MissionBridge.Get(MissionBridge.S.Quality);
            if (q != Quality) { Quality = Mathf.Clamp(q, 0, 2); ApplyQuality(); }

            double ms = MissionBridge.Get(MissionBridge.S.TimeMs);
            if (ms <= 0) ms = Data.bodies["spacecraft"].Start;
            Ms = ms;
            mission.Spacecraft(ms, out var scPos, out var scVel);
            int shotKind = (int)MissionBridge.Get(MissionBridge.S.ShotKind);
            bool overview = shotKind == ShotTop;
            Origin = overview ? new Vec3d(0, 0, 0) : scPos;
            FarRoot.position = (new Vec3d(0, 0, 0) - Origin).ToUnity(FarScale);
            mission.Tick(ms, Origin, Time.unscaledDeltaTime);

            // sunlight for the spacecraft (near scene): parallel light from the Sun's direction
            var toSun = mission.SunDirection;
            if (sunLight) sunLight.transform.rotation = Quaternion.LookRotation(-toSun, Vector3.up);

            UpdateRig(ms, scPos, scVel, shotKind);
            HandleTap();
            if (Time.unscaledTime >= reportAt) { reportAt = Time.unscaledTime + 0.1f; ReportFrame(); }
        }

        // ───────────────────────────────────────────── camera
        public const int ShotChase = 0, ShotSide = 1, ShotWide = 2, ShotOrbit = 3, ShotTop = 4, ShotSun = 5, ShotFree = 6;

        void UpdateRig(double ms, Vec3d scPos, Vec3d scVel, int kind)
        {
            float dt = Time.unscaledDeltaTime;
            double seq = MissionBridge.Get(MissionBridge.S.ShotSeq);
            int inst = (int)MissionBridge.Get(MissionBridge.S.Instrument);
            // pointer: drag orbits, wheel / pinch zooms (consumed every frame by the host's accumulator)
            userAzim += (float)MissionBridge.Get(MissionBridge.S.PointerDx) * 0.25f;
            userElev = Mathf.Clamp(userElev - (float)MissionBridge.Get(MissionBridge.S.PointerDy) * 0.25f, -80, 80);
            userZoom = Mathf.Clamp(userZoom * Mathf.Pow(1.1f, (float)MissionBridge.Get(MissionBridge.S.Zoom)), 0.25f, 6f);

            // metres for the spacecraft shots; AU for the system view (where 0.003 AU is a valid distance)
            float dist = kind == ShotTop ? Mathf.Max(1e-5f, (float)MissionBridge.Get(MissionBridge.S.ShotDist)) : Mathf.Max(0.5f, (float)MissionBridge.Get(MissionBridge.S.ShotDist));
            float elev = (float)MissionBridge.Get(MissionBridge.S.ShotElev);
            float azim = (float)MissionBridge.Get(MissionBridge.S.ShotAzim);
            float f = (float)MissionBridge.Get(MissionBridge.S.ShotFov); if (f < 5) f = 50;
            int target = (int)MissionBridge.Get(MissionBridge.S.ShotTarget);
            float obs = kind == ShotWide ? (float)MissionBridge.Get(MissionBridge.S.ShotObs) : 0f;
            if (kind == ShotOrbit) azim += WallTime * 4f; // slow circle, 4 deg/s

            // the velocity the chase / side shots are framed by, low-passed over ~2 s of real time
            var rawVel = scVel.ToUnity(1).normalized;
            if (velSmooth.sqrMagnitude < 1e-6f || Vector3.Dot(velSmooth, rawVel) < -0.95f) velSmooth = rawVel;
            else velSmooth = Vector3.Slerp(velSmooth, rawVel, 1f - Mathf.Exp(-dt / 2f)).normalized;
            var vel = velSmooth;
            var sunDir = mission.SunDirection;
            bool newSeq = seq != lastShotSeq;

            Vector3 fwd;
            Vector3 obsGoal = Vector3.zero; // observer position (far units) relative to the spacecraft; zero = at the spacecraft
            Quaternion goalRot;
            switch (kind)
            {
                case ShotSide: fwd = Vector3.Cross(Vector3.up, vel).normalized; break;
                case ShotWide:
                    {
                        var tp = mission.TargetPosition(target, ms) - scPos; // spacecraft -> target (km)
                        fwd = tp.ToUnity(1).normalized;
                        if (obs <= 0.01f && MissionBridge.Get(MissionBridge.S.Extra) > 0.5)
                        {
                            // 'lit' without an observer: lean toward the target's sunlit limb
                            var across = sunDir - fwd * Vector3.Dot(sunDir, fwd);
                            if (across.sqrMagnitude > 0.0025f) fwd = (fwd + across.normalized * 0.6f).normalized;
                        }
                        break;
                    }
                case ShotSun: fwd = sunDir; break;
                default: fwd = vel.sqrMagnitude > 0 ? vel : Vector3.forward; break;
            }
            if (fwd.sqrMagnitude < 1e-6f) fwd = Vector3.forward;
            var baseRot = Quaternion.LookRotation(fwd, Mathf.Abs(Vector3.Dot(fwd, Vector3.up)) > 0.98f ? Vector3.forward : Vector3.up);

            // chase / side / orbit: keep the camera on the spacecraft's SUNLIT side (decided once per shot, no popping)
            bool craftShot = kind == ShotChase || kind == ShotSide || kind == ShotOrbit;
            if (newSeq)
            {
                var camDir = -(baseRot * Quaternion.Euler(-elev, azim, 0) * Vector3.forward);
                // (not for Parker: its sunlit side is the white heat shield, a flat white disc from the front)
                litFlip = craftShot && mission.Id != "parker" && Vector3.Dot(camDir, sunDir) < -0.3f;
            }
            float az = azim + (litFlip ? 180f : 0f);
            goalRot = baseRot * Quaternion.Euler(-(elev + userElev), az + userAzim, 0);

            if (obs > 0.01f)
            {
                // OBSERVER view: a viewpoint behind and sunward of the spacecraft, `obs` target radii away, so the body
                // it is meeting is large and sunlit behind it (the spacecraft is drawn enlarged; said in the UI).
                var T = mission.TargetPosition(target, ms) - scPos;     // km
                float R = Mathf.Max(1f, mission.TargetRadiusKm(target, ms));
                var tDir = T.ToUnity(1).normalized; float tLen = (float)T.Length;
                var across = sunDir - tDir * Vector3.Dot(sunDir, tDir);
                bool atSun = across.sqrMagnitude < 0.05f;                // the target IS the Sun: no sunward side
                if (atSun) across = Vector3.Cross(tDir, Vector3.up);
                across = across.sqrMagnitude > 1e-4f ? across.normalized : Vector3.forward;
                var side = Quaternion.AngleAxis(azim, tDir) * across;   // azim turns the viewpoint around the line of sight
                var O = (-tDir + side * (atSun ? 0.55f : 0.45f)).normalized * obs * R; // km: behind the spacecraft, off to the lit side
                var tU = tDir * tLen;
                var P = O - tU; if (P.magnitude < 1.25f * R) O = tU + P.normalized * 1.25f * R; // never inside the body
                var c = (-O).normalized;                               // observer -> spacecraft
                var d = (c + (tU - O).normalized).normalized;          // between the spacecraft and the body: both in frame
                float half = f * 0.5f * 0.62f;
                if (Vector3.Angle(c, d) > half) d = Vector3.RotateTowards(c, d, half * Mathf.Deg2Rad, 0f);
                goalRot = Quaternion.LookRotation(d, Mathf.Abs(Vector3.Dot(d, Vector3.up)) < 0.98f ? Vector3.up : Vector3.forward)
                          * Quaternion.Euler(-userElev, userAzim, 0);
                obsGoal = O * (float)FarScale;
            }
            float goalDist = dist * userZoom;

            // instrument inspection: frame the anchor instead of the whole spacecraft
            Vector3 goalFocus = Vector3.zero;
            if (inst >= 0 && inst < mission.Anchors.Count && Craft)
            {
                var a = mission.Anchors[inst];
                goalFocus = a.World(Craft);
                goalDist = a.frameDist * userZoom;
                obsGoal = Vector3.zero;
            }
            else goalDist = Mathf.Max(goalDist, CraftRadius() * 1.3f); // never inside the model

            bool newShot = newSeq || kind != lastShotKind || inst != lastInstrument;
            if (newShot)
            {
                if (newSeq) { userAzim = 0; userElev = 0; userZoom = 1; }
                rigFrom = rigRot; distFrom = rigDist; fovFrom = fov; focusFrom = focusLocal; obsFrom = obsCur; blend = lastShotSeq < 0 ? 1 : 0;
                lastShotSeq = seq; lastShotKind = kind; lastInstrument = inst;
            }
            blend = Mathf.Min(1, blend + dt / 2.6f);
            float e = blend * blend * (3 - 2 * blend);
            rigTo = goalRot; distTo = goalDist; fovTo = f; focusTo = goalFocus;
            rigRot = Quaternion.Slerp(rigFrom, rigTo, e);
            rigDist = Mathf.Lerp(distFrom, distTo, e);
            fov = Mathf.Lerp(fovFrom, fovTo, e);
            focusLocal = Vector3.Lerp(focusFrom, focusTo, e);
            obsCur = Vector3.Lerp(obsFrom, obsGoal, e);
            if (blend >= 1) { rigFrom = rigTo; distFrom = distTo; fovFrom = fovTo; focusFrom = focusTo; obsFrom = obsGoal; }

            if (kind == ShotTop)
            {
                // system view (the "Orbits" overview): the far camera alone, above the plane, looking at the centre (dist = AU)
                nearCam.enabled = false;
                float au = 149597.8707f; // 1 AU in far units (1,000 km)
                var look = Quaternion.Euler(Mathf.Clamp(elev + userElev, 5, 89.5f), azim + userAzim, 0);
                farCam.transform.rotation = look;
                farCam.transform.position = -(look * Vector3.forward) * dist * userZoom * au;
                farCam.fieldOfView = f;
                farCam.nearClipPlane = Mathf.Max(1f, dist * userZoom * au * 0.01f);
                farCam.farClipPlane = dist * userZoom * au * 4f + 10 * au;
                return;
            }
            nearCam.enabled = true;
            // the spacecraft is seen along observer -> spacecraft (so near and far agree on where it is on screen)
            var view = obsCur.sqrMagnitude > 1e-12f ? (-obsCur).normalized : rigRot * Vector3.forward;
            float maxOff = fov * 0.36f;
            var lookF = rigRot * Vector3.forward;
            if (Vector3.Angle(lookF, view) > maxOff)
            {
                var toward = Vector3.RotateTowards(view, lookF, maxOff * Mathf.Deg2Rad, 0f);
                rigRot = Quaternion.FromToRotation(lookF, toward) * rigRot;
            }
            var camPos = focusLocal - view * rigDist;
            nearCam.transform.SetPositionAndRotation(camPos, rigRot);
            nearCam.fieldOfView = fov;
            nearCam.nearClipPlane = Mathf.Max(0.02f, rigDist * 0.02f);
            nearCam.farClipPlane = Mathf.Max(200f, rigDist * 40f);
            farCam.transform.SetPositionAndRotation(obsCur + camPos * (float)(FarScale * 1e-3), rigRot);
            farCam.fieldOfView = fov;
            // far depth range from what is actually near / far in scaled space
            float nearest = 1e9f, farthest = 1f;
            foreach (var r in farRenderers)
            {
                if (!r || !r.enabled || !r.gameObject.activeInHierarchy) continue;
                var b = r.bounds;
                float dd = Vector3.Distance(b.center, farCam.transform.position);
                nearest = Mathf.Min(nearest, Mathf.Max(0.001f, dd - b.extents.magnitude));
                farthest = Mathf.Max(farthest, dd + b.extents.magnitude);
            }
            farCam.nearClipPlane = Mathf.Clamp(nearest * 0.5f, 0.0005f, 1e5f);
            farCam.farClipPlane = Mathf.Max(farCam.nearClipPlane * 10, farthest * 1.5f);
        }

        bool litFlip;
        Vector3 obsCur, obsFrom;
        Transform radiusOf; float craftRadius = 3f;
        /// <summary>bounding radius of the current spacecraft model (metres), so no shot puts the camera inside it</summary>
        float CraftRadius()
        {
            if (!Craft) return 3f;
            if (radiusOf == Craft) return craftRadius;
            radiusOf = Craft; float r = 0.5f;
            foreach (var mr in Craft.GetComponentsInChildren<Renderer>(true))
            {
                var b = mr.bounds;
                r = Mathf.Max(r, (b.center - Craft.position).magnitude + b.extents.magnitude * 0.8f);
            }
            craftRadius = r;
            return r;
        }

        IEnumerator LoadStars()
        {
            if (!stars) yield break;
            string size = SystemInfo.maxTextureSize >= 8192 && Screen.height >= 1000 ? "8k" : "4k";
            using var req = UnityWebRequestTexture.GetTexture(BaseUrl + "missions/textures/starmap_svs4851_" + size + ".jpg");
            yield return req.SendWebRequest();
            if (req.result != UnityWebRequest.Result.Success) { Debug.Log("[MissionHost] star map not loaded: " + req.error); yield break; }
            var t = DownloadHandlerTexture.GetContent(req);
            t.wrapMode = TextureWrapMode.Repeat; t.anisoLevel = 2;
            stars.SetTexture("_MainTex", t);
            RenderSettings.skybox = stars;
            farCam.clearFlags = CameraClearFlags.Skybox;
        }

        Vector3 velSmooth;

        readonly List<Renderer> farRenderers = new List<Renderer>();

        // ───────────── the spacecraft's own path around a body (Juno at Jupiter, Cassini at Saturn), refreshed as time moves
        public Mesh PathMesh(string name, Transform parent)
        {
            var go = new GameObject(name) { layer = FarLayer };
            go.transform.SetParent(parent, false);
            var m = new Mesh { name = name, indexFormat = IndexFormat.UInt32 };
            m.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = line; r.shadowCastingMode = ShadowCastingMode.Off;
            return m;
        }

        /// <summary>
        /// Fill a path from the trajectory between two times, sampled ADAPTIVELY (step ~2 % of r / v, 1 min to 6 h) so the
        /// fast pass near the planet is a smooth curve, not a corner. Past = solid, future = fading (Horizons, not a drawn spline).
        /// </summary>
        public void FillPath(Mesh m, Track tr, double from, double to, double now, Color past, Color future)
        {
            from = Math.Max(from, tr.Start); to = Math.Min(to, tr.End);
            var v = new List<Vector3>(); var c = new List<Color>();
            double t = from;
            while (t <= to && v.Count < 4000)
            {
                tr.At(t, out var p, out var vel);
                v.Add(p.ToUnity(FarScale));
                double f = t <= now ? 1 : Math.Max(0, 1 - (t - now) / Math.Max(1, to - now));
                var col = t <= now ? past : future; col.a *= (float)(t <= now ? 0.35 + 0.65 * (t - from) / Math.Max(1, now - from) : f);
                c.Add(col);
                double step = 0.02 * p.Length / Math.Max(1e-3, vel.Length) * 1000; // ms
                t += Math.Max(60e3, Math.Min(6 * 3600e3, step));
            }
            var idx = new int[v.Count]; for (int i = 0; i < idx.Length; i++) idx[i] = i;
            m.Clear(); m.SetVertices(v); m.SetColors(c); m.SetIndices(idx, MeshTopology.LineStrip, 0); m.RecalculateBounds();
        }
        /// <summary>far objects that constrain the far camera's depth range (bodies, not lines)</summary>
        public void RegisterFar(Renderer r) { if (r) farRenderers.Add(r); }

        void HandleTap()
        {
            double seq = MissionBridge.Get(MissionBridge.S.TapSeq);
            if (seq == lastTapSeq) return;
            lastTapSeq = seq;
            if (!Craft || !nearCam.enabled) return;
            var tap = new Vector2((float)MissionBridge.Get(MissionBridge.S.TapX) * Screen.width, (1f - (float)MissionBridge.Get(MissionBridge.S.TapY)) * Screen.height);
            int best = -1; float bestD = Mathf.Max(28f, Screen.height * 0.05f);
            for (int i = 0; i < mission.Anchors.Count; i++)
            {
                var sp = nearCam.WorldToScreenPoint(mission.Anchors[i].World(Craft));
                if (sp.z <= 0) continue;
                float d = Vector2.Distance(tap, sp);
                if (d < bestD) { bestD = d; best = i; }
            }
            MissionBridge.Report("pick", "{\"index\":" + best + ",\"id\":" + (best >= 0 ? MiniJson.Q(mission.Anchors[best].id) : "null") + "}");
        }

        void ReportFrame()
        {
            var sb = new StringBuilder("{");
            var cam = nearCam.enabled ? nearCam : farCam;
            Vector3 sp = nearCam.enabled ? nearCam.WorldToViewportPoint(Vector3.zero) : farCam.WorldToViewportPoint((mission.Spacecraft(Ms) - Origin).ToUnity(FarScale));
            sb.Append("\"sx\":").Append(MiniJson.N(Math.Round(sp.x, 4))).Append(",\"sy\":").Append(MiniJson.N(Math.Round(1 - sp.y, 4)));
            sb.Append(",\"visible\":").Append(sp.z > 0 && sp.x > 0 && sp.x < 1 && sp.y > 0 && sp.y < 1 ? "true" : "false");
            // projected radius of the spacecraft (fraction of the viewport height), so cards keep clear of it
            float rad = nearCam.enabled ? Mathf.Clamp01(3.5f / Mathf.Max(0.1f, rigDist) / Mathf.Tan(fov * 0.5f * Mathf.Deg2Rad) * 0.5f) : 0.02f;
            sb.Append(",\"r\":").Append(MiniJson.N(Math.Round(rad, 3)));
            sb.Append(",\"fps\":").Append(MiniJson.N(Math.Round(1.0 / Math.Max(1e-4, Time.smoothDeltaTime), 1)));
            int inst = (int)MissionBridge.Get(MissionBridge.S.Instrument);
            if (Craft && nearCam.enabled)
            {
                sb.Append(",\"anchors\":[");
                for (int i = 0; i < mission.Anchors.Count; i++)
                {
                    var v = nearCam.WorldToViewportPoint(mission.Anchors[i].World(Craft));
                    if (i > 0) sb.Append(',');
                    sb.Append('[').Append(MiniJson.N(Math.Round(v.x, 4))).Append(',').Append(MiniJson.N(Math.Round(1 - v.y, 4))).Append(',').Append(v.z > 0 ? 1 : 0).Append(']');
                }
                sb.Append(']');
            }
            if (mission is JunoMission) sb.Append(",\"rpm\":").Append(MiniJson.N(JunoMission.Rpm));
            if (mission is CassiniMission) sb.Append(",\"frame\":").Append(CassiniMission.Frame);
            // the named bodies (Sun, planets, moons): where they are on screen and how big, for the web's labels
            labels.Clear(); mission.Labels(labels);
            sb.Append(",\"bodies\":[");
            float tanHalf = Mathf.Tan(farCam.fieldOfView * 0.5f * Mathf.Deg2Rad);
            for (int i = 0; i < labels.Count; i++)
            {
                var l = labels[i];
                var v = farCam.WorldToViewportPoint(l.far);
                float dd = Mathf.Max(1e-6f, Vector3.Distance(farCam.transform.position, l.far));
                float rf = Mathf.Clamp(l.radius / dd / tanHalf * 0.5f, 0, 9);
                if (i > 0) sb.Append(',');
                sb.Append('[').Append(MiniJson.Q(l.name)).Append(',').Append(MiniJson.N(Math.Round(v.x, 4))).Append(',').Append(MiniJson.N(Math.Round(1 - v.y, 4)))
                  .Append(',').Append(v.z > 0 ? 1 : 0).Append(',').Append(MiniJson.N(Math.Round(rf, 4))).Append(']');
            }
            sb.Append(']');
            sb.Append(",\"top\":").Append(nearCam.enabled ? "false" : "true");
            sb.Append(",\"inst\":").Append(inst).Append('}');
            MissionBridge.Report("frame", sb.ToString());
        }

        // ───────────────────────────────────────────── helpers for missions
        public GameObject Sphere(string name, Material mat, float radius, int layer)
        {
            var go = new GameObject(name) { layer = layer };
            go.AddComponent<MeshFilter>().sharedMesh = UnitSphere();
            go.transform.localScale = Vector3.one * radius;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
            if (layer == FarLayer) RegisterFar(r);
            return go;
        }

        static Mesh unitSphere;
        /// <summary>radius-1 UV sphere (equirectangular UVs, u = east longitude / 360 from +X); shared by all bodies</summary>
        public static Mesh UnitSphere()
        {
            if (unitSphere) return unitSphere;
            const int lon = 96, lat = 48;
            var v = new List<Vector3>(); var n = new List<Vector3>(); var uv = new List<Vector2>(); var tri = new List<int>();
            for (int j = 0; j <= lat; j++)
            {
                float th = Mathf.PI * j / lat; // from north
                for (int i = 0; i <= lon; i++)
                {
                    float ph = 2 * Mathf.PI * i / lon;
                    var p = new Vector3(Mathf.Sin(th) * Mathf.Cos(ph), Mathf.Cos(th), Mathf.Sin(th) * Mathf.Sin(ph));
                    v.Add(p); n.Add(p); uv.Add(new Vector2((float)i / lon, 1f - (float)j / lat));
                }
            }
            for (int j = 0; j < lat; j++)
                for (int i = 0; i < lon; i++)
                {
                    int a = j * (lon + 1) + i, b = a + lon + 1;
                    tri.AddRange(new[] { a, a + 1, b, a + 1, b + 1, b });
                }
            unitSphere = new Mesh { name = "UnitSphere" };
            unitSphere.SetVertices(v); unitSphere.SetNormals(n); unitSphere.SetUVs(0, uv); unitSphere.SetTriangles(tri, 0);
            unitSphere.RecalculateBounds();
            return unitSphere;
        }

        /// <summary>a camera-facing quad (uv 0..1) for billboard shaders; the shader expands it, so bounds are enlarged</summary>
        public GameObject Billboard(string name, Material mat, float boundsRadius, int layer)
        {
            var go = new GameObject(name) { layer = layer };
            var m = new Mesh { name = name };
            m.SetVertices(new[] { Vector3.zero, Vector3.zero, Vector3.zero, Vector3.zero });
            m.SetUVs(0, new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) });
            m.SetTriangles(new[] { 0, 2, 1, 0, 3, 2 }, 0);
            m.bounds = new Bounds(Vector3.zero, Vector3.one * boundsRadius * 2);
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = mat; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
            return go;
        }

        /// <summary>a polyline (LineStrip) in the far root (heliocentric, scaled), with per-vertex colour</summary>
        public GameObject Polyline(string name, Vec3d[] pts, Color c, Transform parent, bool fadeTail = false)
        {
            var go = new GameObject(name) { layer = FarLayer };
            go.transform.SetParent(parent, false);
            var m = new Mesh { name = name, indexFormat = pts.Length > 65000 ? IndexFormat.UInt32 : IndexFormat.UInt16 };
            var v = new Vector3[pts.Length]; var col = new Color[pts.Length]; var idx = new int[pts.Length];
            for (int i = 0; i < pts.Length; i++)
            {
                v[i] = pts[i].ToUnity(FarScale); idx[i] = i;
                col[i] = fadeTail ? new Color(c.r, c.g, c.b, c.a * (0.15f + 0.85f * i / Mathf.Max(1, pts.Length - 1))) : c;
            }
            m.vertices = v; m.colors = col; m.SetIndices(idx, MeshTopology.LineStrip, 0); m.RecalculateBounds();
            go.AddComponent<MeshFilter>().sharedMesh = m;
            var r = go.AddComponent<MeshRenderer>(); r.sharedMaterial = line; r.shadowCastingMode = ShadowCastingMode.Off;
            return go;
        }

        public void SetLayerRecursive(GameObject go, int layer)
        {
            go.layer = layer;
            foreach (Transform t in go.transform) SetLayerRecursive(t.gameObject, layer);
        }
    }

    public static class IMissionExt
    {
        public static Vec3d Spacecraft(this IMission m, double ms) { m.Spacecraft(ms, out var p, out _); return p; }
    }
}
