using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;

namespace CosmicAtlas.Rendering.Mars
{
    /// <summary>
    /// E3 — the THEIA carrier: one CONCEPTUAL transport spacecraft (not a historical or NASA design) that lands at every
    /// Mars destination, opens its rear ramp and lets THEIA (the conceptual expedition rover) drive out. The same code
    /// serves the Victoria scene and the seven landing-site packages; only the terrain and the hardware to stay clear of
    /// differ.
    ///
    /// Landing spot: chosen automatically around the scene's start point — flat ground (measured terrain under the
    /// footpads and along the ramp and exit), clear of every historical object, the ramp facing the main hardware so THEIA
    /// drives out toward it. ILLUSTRATIVE rocks are cleared from the pad; the measured terrain is not changed.
    ///
    /// Carrier frame: +z nose, -z rear (ramp), x right, y up, origin on the ground at the hull centre.
    /// </summary>
    public partial class MarsPrototype
    {
        GameObject _carrier;
        Transform _carrierRamp;
        readonly List<Transform> _plumes = new List<Transform>();
        Vector2 _cPos;
        float _cHeading, _cGround, _rampAlpha, _zEnd;
        string _arrivalPhase = "", _carrierPick = "";

        const float CFloor = 0.85f, CRampLen = 2.3f, CHingeZ = -2.15f, CRadius = 3.0f, CDescentAlt = 300f, CBayZ = 0.2f;
        // touchdown holds an establishing view; 'ready' is the close-up of THEIA before the controls are handed over
        const float TDescent = 12f, TSettle = 4f, TDoor = 3.2f, TDrive = 8f, TReady = 4.5f;
        float CarrierArrivalTotal => TDescent + TSettle + TDoor + TDrive + TReady;

        // ------------------------------------------------------------------ frames

        static Vector2 LocalToSite(Vector2 c, float heading, float x, float z) =>
            c + new Vector2(Mathf.Cos(heading), -Mathf.Sin(heading)) * x + new Vector2(Mathf.Sin(heading), Mathf.Cos(heading)) * z;
        Vector2 CL(float x, float z) => LocalToSite(_cPos, _cHeading, x, z);

        // ------------------------------------------------------------------ landing spot

        /// <summary>
        /// Rings around <paramref name="near"/>: for each candidate, the ramp faces <paramref name="face"/>; the footprint
        /// (6 x 6 m) and the ramp + exit lane (3.2 x 6 m behind the hull) must lie on measured terrain; flatter is better,
        /// closer to the start point is better; <paramref name="clear"/> rejects spots too close to historical hardware.
        /// </summary>
        void PickLanding(Vector2 near, Vector2 face, Func<Vector2, bool> clear)
        {
            float[] rings = { 0, 5, 10, 15, 20, 26, 32, 40, 50, 62, 75 };
            float best = float.MaxValue; Vector2 bp = near; float bh = 0, bRough = 0, bLane = 0; int tested = 0, valid = 0;
            foreach (float r in rings)
            {
                int n = r == 0 ? 1 : Mathf.Max(10, Mathf.RoundToInt(r * 0.9f));
                for (int k = 0; k < n; k++)
                {
                    float a = k * 2 * Mathf.PI / n;
                    var p = near + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * r;
                    tested++;
                    if (!clear(p)) continue;
                    var tf = face - p;
                    float h = tf.sqrMagnitude > 1 ? Mathf.Atan2(-tf.x, -tf.y) : 0; // local +z points AWAY from the face point
                    if (!Flatness(p, h, out float rough, out float lane)) continue;
                    valid++;
                    float score = rough * 4f + lane + 0.015f * r + (rough > 0.55f ? 100f : 0) + (lane > 1.4f ? 60f : 0);
                    if (score < best) { best = score; bp = p; bh = h; bRough = rough; bLane = lane; }
                }
            }
            _cPos = bp; _cHeading = bh;
            _carrierPick = $"{{\"tested\":{tested},\"valid\":{valid},\"distFromStart\":{MiniJson.N((bp - near).magnitude)},\"footprintReliefM\":{MiniJson.N(bRough)},\"laneReliefM\":{MiniJson.N(bLane)}}}";
        }

        bool Flatness(Vector2 p, float h, out float rough, out float lane)
        {
            float lo = float.MaxValue, hi = float.MinValue, lo2 = float.MaxValue, hi2 = float.MinValue;
            rough = lane = 0;
            for (float x = -3f; x <= 3.01f; x += 0.75f)
                for (float z = -3f; z <= 3.01f; z += 0.75f)
                {
                    var q = LocalToSite(p, h, x, z);
                    float g = _terrain.Sample(q.x, q.y);
                    if (float.IsNaN(g)) return false;
                    lo = Mathf.Min(lo, g); hi = Mathf.Max(hi, g);
                }
            for (float x = -1.6f; x <= 1.61f; x += 0.8f)
                for (float z = -14.5f; z <= -3.2f; z += 0.7f)
                {
                    var q = LocalToSite(p, h, x, z);
                    float g = _terrain.Sample(q.x, q.y);
                    if (float.IsNaN(g)) return false;
                    lo2 = Mathf.Min(lo2, g); hi2 = Mathf.Max(hi2, g);
                }
            rough = hi - lo; lane = hi2 - lo2;
            return true;
        }

        // ------------------------------------------------------------------ setup

        /// <summary>pick the spot, build the carrier (once), place it landed with the ramp open and THEIA out on the ground</summary>
        void SetupCarrier(Vector2 near, Vector2 face, Func<Vector2, bool> clear)
        {
            PickLanding(near, face, clear);
            // the hull rests on its lowest footpad (feet touch the ground; the others carry the small remaining relief)
            _cGround = float.MaxValue;
            foreach (var f in new[] { new Vector2(-2.35f, -2.6f), new Vector2(2.35f, -2.6f), new Vector2(-2.35f, 2.1f), new Vector2(2.35f, 2.1f) })
            {
                var q = CL(f.x, f.y); float g = _terrain.Sample(q.x, q.y);
                if (!float.IsNaN(g)) _cGround = Mathf.Min(_cGround, g);
            }
            if (_cGround == float.MaxValue) _cGround = SafeHeight(_cPos.x, _cPos.y);
            // ramp angle: its end meets the measured ground behind the hull
            _rampAlpha = 22f * Mathf.Deg2Rad;
            for (int i = 0; i < 3; i++)
            {
                float ze = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha);
                var q = CL(0, ze); float g = _terrain.Sample(q.x, q.y);
                float rel = float.IsNaN(g) ? 0 : g - _cGround;
                _rampAlpha = Mathf.Asin(Mathf.Clamp((CFloor - rel) / CRampLen, 0.12f, 0.75f));
            }
            // THEIA stops 9 m past the ramp: far enough that the chase camera behind it (7.5 m) is clear of the hull
            _zEnd = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha) - 9f;
            if (_carrier == null) BuildCarrier();
            _rocks?.ClearDisc(CL(0, -5.5f), 11.5f);
            CarrierFinal();
        }

        // ------------------------------------------------------------------ the arrival timeline

        /// <summary>everything in its end state: landed, engines off, ramp open, THEIA at the foot of the ramp</summary>
        void CarrierFinal()
        {
            if (_carrier == null) return;
            PlaceCarrier(0f);
            SetRamp(-_rampAlpha * Mathf.Rad2Deg);
            SetPlumes(0f);
            DeployPose(_zEnd);
            if (Contact(_pos, _heading, out var by, out var bp, out var br)) { _bodyY = by; _pitch = bp; _roll = br; }
            WheelSuspension();
            _camYaw = _heading; _camYawOffset = 0;
            _arrivalPhase = "";
            if (_player) PlacePlayer();
        }

        /// <summary>the hull rests on its lowest footpad on the rendered surface</summary>
        void GroundCarrier()
        {
            _cGround = float.MaxValue;
            foreach (var f in new[] { new Vector2(-2.35f, -2.6f), new Vector2(2.35f, -2.6f), new Vector2(-2.35f, 2.1f), new Vector2(2.35f, 2.1f) })
            {
                var q = CL(f.x, f.y); float g = _terrain.Sample(q.x, q.y);
                if (!float.IsNaN(g)) _cGround = Mathf.Min(_cGround, g);
            }
            if (_cGround == float.MaxValue) _cGround = SafeHeight(_cPos.x, _cPos.y);
        }

        void RegroundCarrier() { GroundCarrier(); PlaceCarrier(0f); }

        /// <summary>site hardware back on the rendered surface (lowest ground under its footprint + its documented lift)</summary>
        void RegroundHardware()
        {
            foreach (var hw in _hw)
            {
                if (!hw.Go) continue;
                var p = hw.Go.transform.localPosition;
                float g0 = SafeHeight(p.x, p.z), r = Mathf.Max(0.3f, hw.Radius * 0.6f);
                foreach (var o in new[] { new Vector2(r, 0), new Vector2(-r, 0), new Vector2(0, r), new Vector2(0, -r) })
                {
                    float gh = _terrain.Sample(p.x + o.x, p.z + o.y);
                    if (!float.IsNaN(gh)) g0 = Mathf.Min(g0, gh);
                }
                p.y = g0 + hw.Lift;
                hw.Go.transform.localPosition = p;
                hw.B = null;
            }
        }

        void PlaceCarrier(float alt, float drift = 0)
        {
            var p = CL(0, drift);
            _carrier.transform.localPosition = new Vector3(p.x, _cGround + alt, p.y);
            _carrier.transform.localRotation = Quaternion.Euler(0, _cHeading * Mathf.Rad2Deg, 0);
        }

        void SetRamp(float deg) => _carrierRamp.localRotation = Quaternion.Euler(deg, 0, 0);

        void SetPlumes(float len)
        {
            foreach (var t in _plumes)
            {
                t.gameObject.SetActive(len > 0.05f);
                t.localScale = new Vector3(0.42f, Mathf.Max(0.01f, len), 0.42f);
            }
        }

        /// <summary>height of what THEIA's wheels stand on at carrier-local z (bay floor, ramp, then the measured ground)</summary>
        float SurfaceAtLocal(float zl)
        {
            if (zl >= CHingeZ) return _cGround + CFloor;
            float ze = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha);
            if (zl >= ze) return _cGround + CFloor - (CHingeZ - zl) * Mathf.Tan(_rampAlpha);
            var q = CL(0, zl); float g = _terrain.Sample(q.x, q.y);
            return float.IsNaN(g) ? _cGround : g;
        }

        /// <summary>THEIA on the carrier's centre line at local z, facing out of the ramp (local -z) or, boarding, the nose (+z)</summary>
        void DeployPose(float zl, bool nose = false)
        {
            _heading = nose ? WrapPi(_cHeading) : WrapPi(_cHeading + Mathf.PI);
            _pos = CL(0, zl);
            float f = nose ? 1f : -1f;
            float hf = SurfaceAtLocal(zl + f), hr = SurfaceAtLocal(zl - f);
            _bodyY = (hf + hr) * 0.5f; _pitch = Mathf.Atan2(hf - hr, 2f); _roll = 0;
            float ze = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha);
            float by = 0, bp = 0, br = 0;
            bool onGround = zl + 1.2f < ze && Contact(_pos, _heading, out by, out bp, out br);
            if (onGround) { _bodyY = by; _pitch = bp; _roll = br; }
            // each wheel on the rendered ground (it was reset to the mean plane: some wheels floated, others sank)
            if (onGround) WheelSuspension(); else for (int i = 0; i < 6; i++) _susp[i] = 0;
        }

        /// <summary>per frame during Arrival (late update): carrier, ramp, plumes, THEIA and the camera</summary>
        void CarrierArrivalLate(float dt)
        {
            float t = _arrivalT;
            float t1 = TDescent, t2 = t1 + TSettle, t3 = t2 + TDoor, t4 = t3 + TDrive;
            Vector3 pivot; float yaw, pitch, dist;
            float camSide = _cHeading + 0.75f; // a three-quarter view of the ramp side
            if (t < t2)
            {
                float u = Mathf.Clamp01(t / TDescent);
                float alt = t < t1 ? CDescentAlt * Mathf.Pow(1 - u, 2.6f) : 0f;
                float drift = t < t1 ? 40f * Mathf.Pow(1 - u, 2f) : 0f;
                PlaceCarrier(alt, drift);
                float throttle = t < t1 ? (0.55f + 0.45f * u) * (1.6f + 3.6f * u) : Mathf.Lerp(2.5f, 0f, (t - t1) / 0.6f);
                SetPlumes(throttle);
                SetRamp(90f);
                _arrivalPhase = t < t1 ? "descent" : "touchdown";
                InsideBay();
                var cp = _carrier.transform.localPosition;
                pivot = cp + Vector3.up * 2.2f;
                if (t < t1)
                {
                    float e = Mathf.SmoothStep(0, 1, u);
                    yaw = camSide; pitch = Mathf.Lerp(0.55f, 0.22f, e); dist = Mathf.Lerp(80f, 19f, e);
                }
                else
                {
                    // touchdown: the camera eases back into an establishing view (the landed carrier on the measured
                    // terrain and its surroundings) and drifts slowly round it, so the landing reads before anything moves
                    float e = Mathf.SmoothStep(0, 1, (t - t1) / TSettle);
                    yaw = camSide + 0.35f * e; pitch = Mathf.Lerp(0.22f, 0.3f, e); dist = Mathf.Lerp(19f, 27f, e);
                }
            }
            else if (t < t3)
            {
                PlaceCarrier(0f); SetPlumes(0f);
                float s = Mathf.SmoothStep(0, 1, (t - t2) / TDoor);
                SetRamp(Mathf.Lerp(90f, -_rampAlpha * Mathf.Rad2Deg, s));
                _arrivalPhase = "door";
                InsideBay();
                var rear = CL(0, CHingeZ - 1.2f);
                pivot = new Vector3(rear.x, _cGround + 1.6f, rear.y);
                yaw = camSide + 0.35f * (1 - s); pitch = Mathf.Lerp(0.3f, 0.24f, s); dist = Mathf.Lerp(27f, 15f, s);
            }
            else if (t < t4)
            {
                PlaceCarrier(0f); SetPlumes(0f); SetRamp(-_rampAlpha * Mathf.Rad2Deg);
                float s = Mathf.Clamp01((t - t3) / TDrive);
                float e = s * s * (3 - 2 * s);
                float z = Mathf.Lerp(CBayZ, _zEnd, e);
                _spin += Mathf.Abs(z - _deployZPrev) / WheelR; _deployZPrev = z;
                DeployPose(z);
                PlacePlayer();
                _arrivalPhase = "deploy";
                // the camera comes round to a front three-quarter view of THEIA rolling down the ramp and onto Mars
                var rp = new Vector3(_pos.x, _bodyY + 0.9f, _pos.y);
                var rear = CL(0, CHingeZ - 1.2f);
                float w = Mathf.SmoothStep(0, 1, Mathf.Clamp01(s * 1.6f));
                pivot = Vector3.Lerp(new Vector3(rear.x, _cGround + 1.6f, rear.y), rp, w);
                float front = _heading + Mathf.PI - 0.85f;
                yaw = camSide + WrapPi(front - camSide) * w; pitch = Mathf.Lerp(0.24f, 0.2f, w); dist = Mathf.Lerp(15f, 9f, w);
            }
            else
            {
                // ready: THEIA parked on the ground; a close look at the whole rover (wheels, mast, deck), then the
                // hand-over to the exploration camera behind it
                PlaceCarrier(0f); SetPlumes(0f); SetRamp(-_rampAlpha * Mathf.Rad2Deg);
                DeployPose(_zEnd);
                PlacePlayer();
                _arrivalPhase = "ready";
                float s = Mathf.Clamp01((t - t4) / TReady);
                var rp = new Vector3(_pos.x, _bodyY + 0.8f, _pos.y);
                float front = _heading + Mathf.PI - 0.85f, side = _heading + Mathf.PI / 2f;
                float a = Mathf.SmoothStep(0, 1, Mathf.Clamp01(s / 0.6f));          // the arc round the rover
                float h = Mathf.SmoothStep(0, 1, Mathf.Clamp01((s - 0.6f) / 0.4f));  // the hand-over
                float yawArc = front + WrapPi(side - front) * a;
                pivot = Vector3.Lerp(rp, new Vector3(_pos.x, _bodyY + 1.3f, _pos.y), h);
                yaw = yawArc + WrapPi(_heading - yawArc) * h;
                pitch = Mathf.Lerp(Mathf.Lerp(0.2f, 0.16f, a), _camPitch, h);
                dist = Mathf.Lerp(Mathf.Lerp(9f, 5.5f, a), _camDist, h);
            }
            _camYaw = yaw;
            SetCamera(Orbit(pivot, yaw, pitch, dist), pivot, 1f);
        }

        /// <summary>THEIA parked in the bay, riding with the carrier (facing the ramp on arrival, the nose after boarding)</summary>
        void InsideBay(bool nose = false)
        {
            var ct = _carrier.transform;
            var t = _player.transform;
            t.localPosition = ct.localPosition + ct.localRotation * new Vector3(0, CFloor, nose ? CBayZIn : CBayZ);
            t.localRotation = ct.localRotation * Quaternion.Euler(0, nose ? 0f : 180f, 0);
            for (int i = 0; i < 6; i++) _wheels[i].localPosition = new Vector3(WheelXZ[i].x, WheelR, WheelXZ[i].y);
            _deployZPrev = CBayZ;
        }
        float _deployZPrev;

        // ------------------------------------------------------------------ E4: departure (return, board, close, lift off)

        // THEIA drives itself back along a planned route (around every historical object and the carrier), lines up behind
        // the ramp, climbs into the bay, the door closes and the carrier lifts off. A long way back plays as a time-lapse
        // (reported) so the return never takes more than ReturnMaxSec of screen time. All timings are ILLUSTRATIVE.
        const float TBoard = 7f, TClose = 3.2f, TIgnite = 1.6f, TLift = 11f, ReturnCruise = 3f, ReturnMaxSec = 16f, CBayZIn = -0.05f;
        readonly List<Vector2> _route = new List<Vector2>();
        int _routeAt;
        float _phaseT, _timeLapse = 1f, _routeLen, _returnT, _boardZ0, _boardDur;
        string _departPhase = "";
        bool _departDone;

        Vector2 SiteToLocal(Vector2 p)
        {
            var d = p - _cPos;
            return new Vector2(Vector2.Dot(d, new Vector2(Mathf.Cos(_cHeading), -Mathf.Sin(_cHeading))), Vector2.Dot(d, new Vector2(Mathf.Sin(_cHeading), Mathf.Cos(_cHeading))));
        }

        /// <summary>discs THEIA's centre must stay out of: the carrier and every historical object (their radius + THEIA's + a margin)</summary>
        List<(Vector2 c, float r)> ReturnObstacles()
        {
            var o = new List<(Vector2 c, float r)> { (_cPos, CRadius + PlayerRadius + 1.0f) };
            if (_siteMode) foreach (var h in _hw) o.Add((h.XZ, h.Radius + PlayerRadius + 1.5f));
            else if (_rover) o.Add((new Vector2(_rover.transform.localPosition.x, _rover.transform.localPosition.z), OppRadius + PlayerRadius + 1.5f));
            return o;
        }

        /// <summary>
        /// The route back: a grid search (A*, 8-connected) from THEIA to a point 5 m out on the ramp axis that avoids every
        /// obstacle disc (and, where it can, terrain without data), pulled tight into straight legs; then straight in to the
        /// foot of the ramp. Clusters of hardware (Pathfinder's lander and Sojourner) are handled like single objects.
        /// </summary>
        void PlanReturn()
        {
            _route.Clear();
            var obs = ReturnObstacles();
            float ze = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha);
            var loc = SiteToLocal(_pos);
            if (Mathf.Abs(loc.x) < 2.2f && loc.y > _zEnd - 5.5f && loc.y < ze - 1.4f)
                _route.Add(CL(0, Mathf.Min(loc.y, ze - 1.4f))); // already in the exit lane: straight onto the axis
            else
            {
                var b = CL(0, _zEnd - 5f);
                var from = EscapeMargins(_pos, obs); // THEIA parked beside hardware: first straight out of its margin
                var path = GridPath(from, b, obs);
                for (int i = 1; i < path.Count; i++) _route.Add(path[i]);
                if (_route.Count == 0 || (_route[_route.Count - 1] - b).sqrMagnitude > 0.01f) _route.Add(b);
                _route.Add(CL(0, _zEnd));
            }
            _routeLen = 0; var q = _pos;
            foreach (var p in _route) { _routeLen += (p - q).magnitude; q = p; }
            float est = _routeLen / ReturnCruise + 4f;
            _timeLapse = Mathf.Max(1f, est / ReturnMaxSec);
            _routeAt = 0; _returnT = 0;
            _hwDiscs.Clear();
            if (_siteMode) foreach (var h in _hw) _hwDiscs.Add((h.XZ, h.Radius));
            else if (_rover) _hwDiscs.Add((new Vector2(_rover.transform.localPosition.x, _rover.transform.localPosition.z), OppRadius));
        }

        readonly List<(Vector2 c, float r)> _hwDiscs = new List<(Vector2 c, float r)>();

        /// <summary>out of every obstacle margin THEIA starts in: radially away from the deepest one (to the side if that is blocked)</summary>
        Vector2 EscapeMargins(Vector2 p, List<(Vector2 c, float r)> obs)
        {
            for (int it = 0; it < 4; it++)
            {
                int deep = -1; float pen = 0;
                for (int i = 0; i < obs.Count; i++) { float e = obs[i].r - (p - obs[i].c).magnitude; if (e > pen) { pen = e; deep = i; } }
                if (deep < 0) break;
                var (c, r) = obs[deep];
                var d = p - c;
                float a0 = d.sqrMagnitude > 1e-6f ? Mathf.Atan2(d.x, d.y) : 0;
                Vector2 q = c + new Vector2(Mathf.Sin(a0), Mathf.Cos(a0)) * (r + 0.3f);
                foreach (int k in new[] { 0, 1, -1, 2, -2, 3, -3, 4, -4 })
                {
                    float a = a0 + k * 0.35f;
                    var cand = c + new Vector2(Mathf.Sin(a), Mathf.Cos(a)) * (r + 0.3f);
                    if (!InDisc(cand, obs) && !float.IsNaN(_terrain.Sample(cand.x, cand.y))) { q = cand; break; }
                }
                _route.Add(q); p = q;
            }
            return p;
        }

        static bool InDisc(Vector2 p, List<(Vector2 c, float r)> obs)
        {
            foreach (var (c, r) in obs) if ((p - c).sqrMagnitude < r * r) return true;
            return false;
        }

        /// <summary>is the straight leg p -> q clear (discs that contain p are ignored: THEIA may start inside a margin)?</summary>
        bool LegClear(Vector2 p, Vector2 q, List<(Vector2 c, float r)> obs, bool needTerrain)
        {
            var d = q - p; float len2 = d.sqrMagnitude;
            foreach (var (c, r) in obs)
            {
                if ((p - c).sqrMagnitude < r * r) continue;
                float t = len2 > 1e-6f ? Mathf.Clamp01(Vector2.Dot(c - p, d) / len2) : 0;
                if ((p + d * t - c).sqrMagnitude < r * r) return false;
            }
            if (needTerrain)
            {
                int n = Mathf.CeilToInt(Mathf.Sqrt(len2) / 2f);
                for (int i = 1; i < n; i++) { var s = p + d * (i / (float)n); if (float.IsNaN(_terrain.Sample(s.x, s.y))) return false; }
            }
            return true;
        }

        List<Vector2> GridPath(Vector2 from, Vector2 to, List<(Vector2 c, float r)> obs)
        {
            var straight = new List<Vector2> { from, to };
            if (LegClear(from, to, obs, true)) return straight;
            // grid over both points plus a margin; at most ~400 x 400 cells
            var lo = Vector2.Min(from, to) - new Vector2(40, 40); var hi = Vector2.Max(from, to) + new Vector2(40, 40);
            float cell = Mathf.Max(1f, Mathf.Max(hi.x - lo.x, hi.y - lo.y) / 400f);
            int w = Mathf.CeilToInt((hi.x - lo.x) / cell) + 1, h = Mathf.CeilToInt((hi.y - lo.y) / cell) + 1;
            var cost = new float[w * h];
            for (int j = 0; j < h; j++)
                for (int i = 0; i < w; i++)
                {
                    var p = lo + new Vector2(i, j) * cell;
                    cost[j * w + i] = InDisc(p, obs) ? 400f : float.IsNaN(_terrain.Sample(p.x, p.y)) ? 30f : 1f;
                }
            int s0 = GridIdx(from, lo, cell, w, h), g0 = GridIdx(to, lo, cell, w, h);
            var gs = new float[w * h]; var par = new int[w * h];
            for (int k = 0; k < gs.Length; k++) { gs[k] = float.MaxValue; par[k] = -1; }
            var heap = new MinHeap();
            gs[s0] = 0; heap.Push(GridDist(s0, g0, w, cell), s0);
            int[] dx = { 1, -1, 0, 0, 1, 1, -1, -1 }, dy = { 0, 0, 1, -1, 1, -1, 1, -1 };
            bool found = false;
            while (heap.Count > 0)
            {
                var (f, k) = heap.Pop();
                if (k == g0) { found = true; break; }
                if (f - GridDist(k, g0, w, cell) > gs[k] + 1e-3f) continue; // stale entry
                int x = k % w, y = k / w;
                for (int n = 0; n < 8; n++)
                {
                    int nx = x + dx[n], ny = y + dy[n];
                    if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
                    int nk = ny * w + nx;
                    float g = gs[k] + (n < 4 ? 1f : 1.41421f) * cell * 0.5f * (cost[k] + cost[nk]);
                    if (g < gs[nk]) { gs[nk] = g; par[nk] = k; heap.Push(g + GridDist(nk, g0, w, cell), nk); }
                }
            }
            if (!found) return straight;
            var cells = new List<Vector2>();
            for (int k = g0; k != -1 && k != s0; k = par[k]) cells.Add(lo + new Vector2(k % w, k / w) * cell);
            cells.Add(from); cells.Reverse();
            cells[cells.Count - 1] = to;
            // pull tight: from each kept point, jump to the farthest later point with a clear straight leg
            var outp = new List<Vector2> { from };
            int at = 0;
            while (at < cells.Count - 1)
            {
                int best = at + 1;
                for (int j = cells.Count - 1; j > at + 1; j--) if (LegClear(cells[at], cells[j], obs, true)) { best = j; break; }
                outp.Add(cells[best]); at = best;
            }
            return outp;
        }

        static int GridIdx(Vector2 p, Vector2 lo, float cell, int w, int h) =>
            Mathf.Clamp(Mathf.RoundToInt((p.y - lo.y) / cell), 0, h - 1) * w + Mathf.Clamp(Mathf.RoundToInt((p.x - lo.x) / cell), 0, w - 1);
        static float GridDist(int a, int b, int w, float cell)
        {
            float ex = a % w - b % w, ey = a / w - b / w;
            return Mathf.Sqrt(ex * ex + ey * ey) * cell;
        }

        /// <summary>binary min-heap of (priority, cell) for the route search</summary>
        sealed class MinHeap
        {
            readonly List<(float f, int k)> _a = new List<(float f, int k)>();
            public int Count => _a.Count;
            public void Push(float f, int k)
            {
                _a.Add((f, k)); int i = _a.Count - 1;
                while (i > 0) { int p = (i - 1) / 2; if (_a[p].f <= _a[i].f) break; (_a[p], _a[i]) = (_a[i], _a[p]); i = p; }
            }
            public (float f, int k) Pop()
            {
                var top = _a[0]; var last = _a[_a.Count - 1]; _a.RemoveAt(_a.Count - 1);
                if (_a.Count > 0)
                {
                    _a[0] = last; int i = 0;
                    while (true)
                    {
                        int l = 2 * i + 1, r = l + 1, m = i;
                        if (l < _a.Count && _a[l].f < _a[m].f) m = l;
                        if (r < _a.Count && _a[r].f < _a[m].f) m = r;
                        if (m == i) break;
                        (_a[m], _a[i]) = (_a[i], _a[m]); i = m;
                    }
                }
                return top;
            }
        }

        /// <summary>JS: "Return to orbit" at a Mars scene. Ends with Report("departed") (the host then flies back to orbit).</summary>
        public void Depart(string json)
        {
            if (_siteMode && !_siteReady) return;
            if (_carrier == null) { Report("departed", "{\"carrier\":false}"); return; }
            if (_mode == ExplorerMode.Departure) return;
            if (!_siteMode && _mode == ExplorerMode.Replay) ReplayEnd();
            if (_mode == ExplorerMode.Arrival || !_arrivalDone) { _arrivalDone = true; CarrierFinal(); }
            _departDone = false; _phaseT = 0; _departPhase = "return";
            PlanReturn();
            SetMode(ExplorerMode.Departure);
            _player.SetActive(true);
            Report("departing", $"{{\"routeM\":{MiniJson.N(_routeLen)},\"waypoints\":{_route.Count},\"timeLapse\":{MiniJson.N(_timeLapse)}}}");
        }

        /// <summary>Esc / Skip: straight to the end state (THEIA aboard, door shut, carrier gone), then "departed"</summary>
        void FinishDeparture()
        {
            _departPhase = "liftoff"; _phaseT = TLift;
            SetRamp(90f); PlaceCarrier(CDescentAlt, 40f); SetPlumes(3f); InsideBay(true);
            if (!_departDone) { _departDone = true; Report("departed", "{\"skipped\":true}"); }
        }

        void GroundPose(float dt)
        {
            if (Contact(_pos, _heading, out var by, out var bp, out var br)) Settle(by, bp, br, Mathf.Min(1f, dt * _timeLapse));
            PlacePlayer();
        }

        void StartBoard()
        {
            _departPhase = "board"; _phaseT = 0; _speed = 0;
            float ze = CHingeZ - CRampLen * Mathf.Cos(_rampAlpha);
            _boardZ0 = Mathf.Min(SiteToLocal(_pos).y, ze - 1.4f);
            _boardDur = Mathf.Max(3.5f, TBoard * (CBayZIn - _boardZ0) / (CBayZIn - _zEnd));
            _deployZPrev = _boardZ0;
        }

        /// <summary>per frame during Departure (late update): THEIA, the carrier, the ramp, the plumes and the camera</summary>
        void CarrierDepartureLate(float dt)
        {
            if (!_departDone) _phaseT += dt;
            Vector3 pivot; float yaw, pitch, dist, blend = 1 - Mathf.Exp(-dt * 4f);
            float camSide = _cHeading + 0.75f;
            var rear = CL(0, CHingeZ - 1.2f);
            var rampView = new Vector3(rear.x, _cGround + 1.6f, rear.y);
            switch (_departPhase)
            {
                case "return":
                {
                    _returnT += dt;
                    StepReturn(dt);
                    // a raised chase view behind THEIA, easing into the three-quarter ramp view over the last ~18 m
                    var a = CL(0, _zEnd);
                    float near = 1 - Mathf.SmoothStep(0, 1, Mathf.InverseLerp(6f, 20f, (_pos - a).magnitude));
                    if (_routeAt < _route.Count - 2) near = 0; // only on the last two legs (out to the axis, then in)
                    var tp = new Vector3(_pos.x, _bodyY + 1.3f, _pos.y);
                    pivot = Vector3.Lerp(tp, Vector3.Lerp(rampView, tp, 0.5f), near);
                    yaw = _heading + WrapPi(camSide - _heading) * near; pitch = Mathf.Lerp(0.3f, 0.24f, near); dist = Mathf.Lerp(11f, 19f, near);
                    _camYaw = _camYaw + WrapPi(yaw - _camYaw) * blend;
                    yaw = _camYaw;
                    break;
                }
                case "board":
                {
                    float s = Mathf.Clamp01(_phaseT / _boardDur), e = Mathf.SmoothStep(0, 1, s);
                    float z = Mathf.Lerp(_boardZ0, CBayZIn, e);
                    _spin += Mathf.Abs(z - _deployZPrev) / WheelR; _deployZPrev = z;
                    DeployPose(z, nose: true);
                    PlacePlayer();
                    if (s >= 1) { _departPhase = "door"; _phaseT = 0; }
                    pivot = Vector3.Lerp(rampView, new Vector3(_pos.x, _bodyY + 1.3f, _pos.y), 0.5f * (1 - e));
                    yaw = camSide; pitch = 0.24f; dist = 19f - 2f * e;
                    break;
                }
                case "door":
                {
                    float s = Mathf.SmoothStep(0, 1, Mathf.Clamp01(_phaseT / TClose));
                    SetRamp(Mathf.Lerp(-_rampAlpha * Mathf.Rad2Deg, 90f, s));
                    InsideBay(true);
                    if (_phaseT >= TClose) { _departPhase = "liftoff"; _phaseT = 0; }
                    pivot = rampView; yaw = camSide; pitch = 0.22f; dist = 17f;
                    break;
                }
                default: // liftoff: engines spool up on the pad, then the climb (the descent's profile in reverse)
                {
                    SetRamp(90f);
                    float u = Mathf.Clamp01((_phaseT - TIgnite) / (TLift - TIgnite));
                    float alt = CDescentAlt * Mathf.Pow(u, 2.2f), drift = 40f * u * u;
                    PlaceCarrier(alt, drift);
                    SetPlumes(_phaseT < TIgnite ? Mathf.Lerp(0.2f, 2.6f, _phaseT / TIgnite) : 2.6f + 2.4f * u);
                    InsideBay(true);
                    if (_phaseT >= TLift && !_departDone) { _departDone = true; Report("departed", "{}"); }
                    var cp = _carrier.transform.localPosition;
                    pivot = cp + Vector3.up * 2.2f;
                    float e = Mathf.SmoothStep(0, 1, u);
                    yaw = camSide; pitch = Mathf.Lerp(0.22f, 0.5f, e); dist = Mathf.Lerp(19f, 75f, e);
                    if (_phaseT >= TIgnite) blend = 1f; // eased from the door view while the engines spool up, then locked on
                    break;
                }
            }
            SetCamera(Orbit(pivot, yaw, pitch, dist), pivot, _departPhase == "return" ? 1 - Mathf.Exp(-dt * 6f) : blend);
        }

        /// <summary>follow the planned route: turn toward the next point (pivoting in place when it is behind), drive, then line up</summary>
        void StepReturn(float dt)
        {
            float v = ReturnCruise * _timeLapse, yawMax = 0.85f * _timeLapse;
            if (_returnT > ReturnMaxSec * 2f + 10f) { _routeAt = _route.Count; _pos = _route.Count > 0 ? _route[_route.Count - 1] : _pos; } // safety net
            if (_routeAt >= _route.Count)
            {
                // on the axis behind the ramp: turn to face the carrier, then board
                float e = WrapPi(_cHeading - _heading);
                _heading = WrapPi(_heading + Mathf.Clamp(e, -yawMax * dt, yawMax * dt));
                _speed = 0;
                GroundPose(dt);
                if (Mathf.Abs(e) < 0.01f) { _heading = WrapPi(_cHeading); StartBoard(); }
                return;
            }
            var tgt = _route[_routeAt];
            var to = tgt - _pos; float dist = to.magnitude;
            bool last = _routeAt == _route.Count - 1;
            if (dist < (last ? 0.2f : 1.0f)) { if (last) _pos = tgt; _routeAt++; GroundPose(dt); return; }
            float err = WrapPi(Mathf.Atan2(to.x, to.y) - _heading);
            _heading = WrapPi(_heading + Mathf.Clamp(err * 2.5f, -yawMax, yawMax) * dt);
            float speed = v * Mathf.Clamp01(1f - Mathf.Abs(err) / 0.6f);
            if (last || dist < 4f) speed = Mathf.Min(speed, Mathf.Max(0.5f * _timeLapse, dist * 1.2f));
            float step = Mathf.Min(speed * dt, dist);
            var np = _pos + new Vector2(Mathf.Sin(_heading), Mathf.Cos(_heading)) * step;
            // guard: within THEIA's clearance of a historical object, never take a step that closes in on it (turn instead)
            foreach (var (c, r) in _hwDiscs)
            {
                float dn = (np - c).magnitude;
                if (dn - r < PlayerRadius + 0.4f && dn < (_pos - c).magnitude) { step = 0; np = _pos; break; }
            }
            _pos = np;
            _spin += step / WheelR; _speed = step > 0 ? speed : 0;
            GroundPose(dt);
        }

        string DepartPoseJson() =>
            $",\"departPhase\":{MiniJson.Q(_mode == ExplorerMode.Departure ? _departPhase : "")},\"departDone\":{(_departDone ? "true" : "false")}" +
            $",\"timeLapse\":{MiniJson.N(_mode == ExplorerMode.Departure ? _timeLapse : 1)},\"routeM\":{MiniJson.N(_mode == ExplorerMode.Departure ? _routeLen : 0)}" +
            $",\"carrierAlt\":{MiniJson.N(_carrier ? _carrier.transform.localPosition.y - _cGround : 0)}";

        // ------------------------------------------------------------------ obstacle and reports

        /// <summary>the landed carrier blocks THEIA like the historical hardware does (only moves that get closer)</summary>
        bool CarrierBlocks(Vector2 p, float r)
        {
            if (_carrier == null || _mode == ExplorerMode.Arrival) return false;
            float d = (p - _cPos).magnitude, d0 = (_pos - _cPos).magnitude;
            return d < CRadius + r && d < d0;
        }

        string CarrierJson()
        {
            if (_carrier == null) return "null";
            var sb = new StringBuilder();
            sb.Append("{\"label\":\"THEIA carrier (CONCEPTUAL spacecraft)\",\"x\":").Append(MiniJson.N(_cPos.x)).Append(",\"z\":").Append(MiniJson.N(_cPos.y))
              .Append(",\"heading\":").Append(MiniJson.N(_cHeading)).Append(",\"radius\":").Append(MiniJson.N(CRadius))
              .Append(",\"rampDeg\":").Append(MiniJson.N(_rampAlpha * Mathf.Rad2Deg)).Append(",\"arrivalSec\":").Append(MiniJson.N(CarrierArrivalTotal))
              .Append(",\"pick\":").Append(string.IsNullOrEmpty(_carrierPick) ? "null" : _carrierPick).Append('}');
            return sb.ToString();
        }

        // ------------------------------------------------------------------ geometry (CONCEPTUAL)

        Material CarrierMat(Color c, float metal, float smooth)
        {
            var m = new Material(roverTemplate) { name = "carrier" };
            m.SetColor("_BaseColor", c); m.SetFloat("_Metallic", metal); m.SetFloat("_Smoothness", smooth);
            if (_siteMode) _siteOwned.Add(m);
            return m;
        }

        /// <summary>
        /// A boxy lander with a drive-through cargo bay sized for THEIA (bay 2.6 m wide, 2.3 m high, 3.8 m deep; THEIA is
        /// about 2.3 x 2.9 x 1.9 m), four splayed legs, four descent engines and a rear ramp that is also the bay door.
        /// Proportions are ILLUSTRATIVE: this vehicle is a concept, not a historical or NASA design.
        /// </summary>
        void BuildCarrier()
        {
            _carrier = new GameObject("THEIA carrier (CONCEPTUAL spacecraft)");
            _carrier.transform.SetParent(_world, false);
            var root = _carrier.transform;
            var hull = CarrierMat(new Color(0.86f, 0.86f, 0.84f), 0.1f, 0.35f);
            var panel = CarrierMat(new Color(0.62f, 0.64f, 0.67f), 0.6f, 0.4f);
            var dark = CarrierMat(new Color(0.16f, 0.17f, 0.19f), 0.5f, 0.35f);
            var foil = CarrierMat(new Color(0.78f, 0.6f, 0.26f), 0.7f, 0.38f);
            var accent = CarrierMat(new Color(0.85f, 0.4f, 0.1f), 0f, 0.4f);
            float top = CFloor + 2.45f;
            // bay floor, walls, roof, nose bulkhead
            Part(PrimitiveType.Cube, root, new Vector3(0, CFloor - 0.07f, -0.25f), new Vector3(3.0f, 0.14f, 3.85f), Vector3.zero, panel);
            Part(PrimitiveType.Cube, root, new Vector3(-1.48f, CFloor + 1.2f, -0.25f), new Vector3(0.18f, 2.4f, 3.85f), Vector3.zero, hull);
            Part(PrimitiveType.Cube, root, new Vector3(1.48f, CFloor + 1.2f, -0.25f), new Vector3(0.18f, 2.4f, 3.85f), Vector3.zero, hull);
            Part(PrimitiveType.Cube, root, new Vector3(0, top, -0.25f), new Vector3(3.2f, 0.16f, 4.0f), Vector3.zero, hull);
            Part(PrimitiveType.Cube, root, new Vector3(0, CFloor + 1.2f, 1.62f), new Vector3(3.14f, 2.4f, 0.16f), Vector3.zero, hull);
            // insulation blankets on the side walls, an accent band along the roof edge
            Part(PrimitiveType.Cube, root, new Vector3(-1.58f, CFloor + 1.1f, -0.25f), new Vector3(0.02f, 1.7f, 3.4f), Vector3.zero, foil);
            Part(PrimitiveType.Cube, root, new Vector3(1.58f, CFloor + 1.1f, -0.25f), new Vector3(0.02f, 1.7f, 3.4f), Vector3.zero, foil);
            Part(PrimitiveType.Cube, root, new Vector3(0, top - 0.12f, -2.27f), new Vector3(3.2f, 0.1f, 0.06f), Vector3.zero, accent);
            // nose: avionics block and a propellant tank pair on the roof; a high-gain dish
            Part(PrimitiveType.Cube, root, new Vector3(0, CFloor + 1.0f, 2.05f), new Vector3(2.4f, 1.6f, 0.7f), Vector3.zero, panel);
            Part(PrimitiveType.Cylinder, root, new Vector3(-0.75f, top + 0.42f, -0.25f), new Vector3(0.7f, 1.6f, 0.7f), new Vector3(90, 0, 0), panel);
            Part(PrimitiveType.Cylinder, root, new Vector3(0.75f, top + 0.42f, -0.25f), new Vector3(0.7f, 1.6f, 0.7f), new Vector3(90, 0, 0), panel);
            Part(PrimitiveType.Cylinder, root, new Vector3(0.9f, top + 0.35f, 1.55f), new Vector3(0.06f, 0.3f, 0.06f), Vector3.zero, dark);
            var dish = new Material(hull); dish.SetFloat("_Cull", 0f); if (_siteMode) _siteOwned.Add(dish);
            MeshPart(DishMesh(0.45f, 0.12f), root, new Vector3(0.9f, top + 0.68f, 1.55f), new Vector3(-30, 0, 0), Vector3.one, dish);
            // legs: main strut from the upper hull corner and a lower brace, both to a round footpad
            foreach (float sx in new[] { -1f, 1f })
                foreach (float sz in new[] { -1f, 1f })
                {
                    var pad = new Vector3(sx * 2.35f, 0.07f, sz * 2.35f - 0.25f);
                    Bar(root, new Vector3(sx * 1.55f, CFloor + 0.9f, sz * 1.7f - 0.25f), pad + Vector3.up * 0.05f, 0.14f, panel);
                    Bar(root, new Vector3(sx * 1.5f, CFloor - 0.05f, sz * 0.9f - 0.25f), pad + Vector3.up * 0.05f, 0.09f, dark);
                    Part(PrimitiveType.Cylinder, root, pad, new Vector3(0.62f, 0.05f, 0.62f), Vector3.zero, panel);
                }
            // descent engines under the floor, with plumes (unlit, ILLUSTRATIVE)
            var plumeMat = new Material(lineMaterial) { name = "plume" }; plumeMat.SetColor("_BaseColor", new Color(1f, 0.62f, 0.28f));
            if (_siteMode) _siteOwned.Add(plumeMat);
            var cone = ConeMesh(14);
            if (_siteMode) _siteOwned.Add(cone);
            _plumes.Clear();
            foreach (float sx in new[] { -0.85f, 0.85f })
                foreach (float sz in new[] { -1.2f, 0.7f })
                {
                    Part(PrimitiveType.Cylinder, root, new Vector3(sx, CFloor - 0.32f, sz), new Vector3(0.36f, 0.18f, 0.36f), Vector3.zero, dark);
                    var pl = MeshPart(cone, root, new Vector3(sx, CFloor - 0.5f, sz), Vector3.zero, new Vector3(0.42f, 1f, 0.42f), plumeMat);
                    pl.GetComponent<MeshRenderer>().shadowCastingMode = ShadowCastingMode.Off;
                    _plumes.Add(pl.transform);
                }
            // the ramp = the bay door, hinged at the rear edge of the floor
            _carrierRamp = new GameObject("ramp (bay door)").transform;
            _carrierRamp.SetParent(root, false);
            _carrierRamp.localPosition = new Vector3(0, CFloor, CHingeZ);
            Part(PrimitiveType.Cube, _carrierRamp, new Vector3(0, 0.04f, -CRampLen / 2), new Vector3(2.75f, 0.1f, CRampLen), Vector3.zero, panel);
            Part(PrimitiveType.Cube, _carrierRamp, new Vector3(-1.32f, 0.12f, -CRampLen / 2), new Vector3(0.1f, 0.14f, CRampLen), Vector3.zero, dark);
            Part(PrimitiveType.Cube, _carrierRamp, new Vector3(1.32f, 0.12f, -CRampLen / 2), new Vector3(0.1f, 0.14f, CRampLen), Vector3.zero, dark);
            for (int i = 1; i <= 5; i++)
                Part(PrimitiveType.Cube, _carrierRamp, new Vector3(0, 0.1f, -i * CRampLen / 6f), new Vector3(2.5f, 0.03f, 0.06f), Vector3.zero, dark);
            Part(PrimitiveType.Cube, _carrierRamp, new Vector3(0, 0.1f, -CRampLen + 0.08f), new Vector3(2.75f, 0.05f, 0.16f), Vector3.zero, accent);
        }

        /// <summary>unit cone: base radius 1 at y = 0, apex at y = -1 (scaled per frame into a plume)</summary>
        static Mesh ConeMesh(int seg)
        {
            var v = new List<Vector3> { new Vector3(0, -1, 0) };
            var tri = new List<int>();
            for (int i = 0; i <= seg; i++) { float a = i * 2 * Mathf.PI / seg; v.Add(new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a))); }
            for (int i = 1; i <= seg; i++) { tri.Add(0); tri.Add(i); tri.Add(i + 1); tri.Add(0); tri.Add(i + 1); tri.Add(i); }
            var m = new Mesh { name = "plume cone" };
            m.SetVertices(v); m.SetTriangles(tri, 0); m.RecalculateNormals(); m.RecalculateBounds();
            return m;
        }
    }
}
