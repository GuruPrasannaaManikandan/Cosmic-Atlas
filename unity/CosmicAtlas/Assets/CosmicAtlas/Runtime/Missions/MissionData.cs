using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>Double-precision vector for heliocentric / planetocentric positions (km). Unity floats only near the camera.</summary>
    public struct Vec3d
    {
        public double x, y, z;
        public Vec3d(double x, double y, double z) { this.x = x; this.y = y; this.z = z; }
        public static Vec3d operator +(Vec3d a, Vec3d b) => new Vec3d(a.x + b.x, a.y + b.y, a.z + b.z);
        public static Vec3d operator -(Vec3d a, Vec3d b) => new Vec3d(a.x - b.x, a.y - b.y, a.z - b.z);
        public static Vec3d operator *(Vec3d a, double s) => new Vec3d(a.x * s, a.y * s, a.z * s);
        public double Length => Math.Sqrt(x * x + y * y + z * z);
        public Vec3d Normalized { get { double l = Length; return l > 0 ? this * (1.0 / l) : new Vec3d(0, 0, 1); } }
        public static double Dot(Vec3d a, Vec3d b) => a.x * b.x + a.y * b.y + a.z * b.z;
        public static Vec3d Cross(Vec3d a, Vec3d b) => new Vec3d(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
        /// <summary>
        /// Ecliptic J2000 (x toward the vernal equinox, z to ecliptic north; right-handed) -> Unity (left-handed, y up):
        /// unity = (x, z, y). Mirroring one axis is what converts handedness; ecliptic north becomes Unity up.
        /// </summary>
        public Vector3 ToUnity(double scale) => new Vector3((float)(x * scale), (float)(z * scale), (float)(y * scale));
        public override string ToString() => $"({x:F1}, {y:F1}, {z:F1})";
    }

    /// <summary>A sampled ephemeris (Unix ms UT, km, km/s), interpolated with cubic Hermite on position + velocity.</summary>
    public class Track
    {
        public readonly double[] t;   // ms
        public readonly double[] s;   // x y z vx vy vz per sample
        public int Count => t.Length;
        public double Start => t[0];
        public double End => t[t.Length - 1];

        public Track(double[] times, double[] states) { t = times; s = states; }

        int Segment(double ms)
        {
            if (ms <= t[0]) return 0;
            if (ms >= t[t.Length - 1]) return t.Length - 2;
            int lo = 0, hi = t.Length - 1;
            while (hi - lo > 1) { int m = (lo + hi) >> 1; if (t[m] <= ms) lo = m; else hi = m; }
            return lo;
        }

        /// <summary>position (km) and velocity (km/s) at ms; clamped to the sampled interval</summary>
        public void At(double ms, out Vec3d pos, out Vec3d vel)
        {
            ms = Math.Max(t[0], Math.Min(t[t.Length - 1], ms));
            int i = Segment(ms);
            double h = (t[i + 1] - t[i]) / 1000.0;
            double u = h > 0 ? (ms - t[i]) / 1000.0 / h : 0;
            double u2 = u * u, u3 = u2 * u;
            double h00 = 2 * u3 - 3 * u2 + 1, h10 = u3 - 2 * u2 + u, h01 = -2 * u3 + 3 * u2, h11 = u3 - u2;
            // derivatives (per second)
            double d00 = (6 * u2 - 6 * u) / h, d10 = 3 * u2 - 4 * u + 1, d01 = (-6 * u2 + 6 * u) / h, d11 = 3 * u2 - 2 * u;
            int a = i * 6, b = (i + 1) * 6;
            double P(int k) => h00 * s[a + k] + h10 * h * s[a + 3 + k] + h01 * s[b + k] + h11 * h * s[b + 3 + k];
            double V(int k) => d00 * s[a + k] + d10 * s[a + 3 + k] + d01 * s[b + k] + d11 * s[b + 3 + k];
            pos = new Vec3d(P(0), P(1), P(2));
            vel = new Vec3d(V(0), V(1), V(2));
        }

        public Vec3d PositionAt(double ms) { At(ms, out var p, out _); return p; }

        /// <summary>evenly spaced positions for an orbit line (km), between two times</summary>
        public Vec3d[] Polyline(double from, double to, int n)
        {
            var r = new Vec3d[n];
            for (int k = 0; k < n; k++) r[k] = PositionAt(from + (to - from) * k / (n - 1));
            return r;
        }
    }

    /// <summary>
    /// The trajectory file written by scripts/missions/fetch_horizons.py. Parsed with a small scanner (no boxing): the
    /// body arrays are ~10^5 numbers, which a generic JSON reader turns into ~10^5 heap objects on WebGL.
    /// </summary>
    public class Trajectory
    {
        public readonly Dictionary<string, Track> bodies = new Dictionary<string, Track>();
        public string retrieved = "", source = "", frame = "";

        public static Trajectory Parse(string json)
        {
            var tr = new Trajectory
            {
                retrieved = StringField(json, "retrieved"),
                source = StringField(json, "source"),
                frame = StringField(json, "frame"),
            };
            int i = json.IndexOf("\"bodies\"", StringComparison.Ordinal);
            if (i < 0) throw new FormatException("trajectory: no bodies");
            i = json.IndexOf('{', i) + 1;
            var buf = new List<double>(1 << 16);
            while (true)
            {
                int q0 = json.IndexOf('"', i);
                int close = json.IndexOf('}', i);
                if (q0 < 0 || (close >= 0 && close < q0)) break;
                int q1 = json.IndexOf('"', q0 + 1);
                string name = json.Substring(q0 + 1, q1 - q0 - 1);
                i = json.IndexOf('[', q1) + 1; // outer array
                buf.Clear();
                int depth = 1;
                while (depth > 0)
                {
                    char c = json[i];
                    if (c == '[') { depth++; i++; }
                    else if (c == ']') { depth--; i++; }
                    else if (c == ',' || c == ' ' || c == '\n' || c == '\r' || c == '\t') i++;
                    else
                    {
                        int j = i;
                        while (j < json.Length && "-+.eE0123456789".IndexOf(json[j]) >= 0) j++;
                        buf.Add(double.Parse(json.Substring(i, j - i), NumberStyles.Float, CultureInfo.InvariantCulture));
                        i = j;
                    }
                }
                int n = buf.Count / 7;
                var t = new double[n];
                var s = new double[n * 6];
                for (int k = 0; k < n; k++)
                {
                    t[k] = buf[7 * k];
                    for (int c = 0; c < 6; c++) s[6 * k + c] = buf[7 * k + 1 + c];
                }
                tr.bodies[name] = new Track(t, s);
            }
            return tr;
        }

        static string StringField(string json, string key)
        {
            int i = json.IndexOf("\"" + key + "\"", StringComparison.Ordinal);
            if (i < 0) return "";
            int q0 = json.IndexOf('"', json.IndexOf(':', i) + 1);
            int q1 = json.IndexOf('"', q0 + 1);
            return json.Substring(q0 + 1, q1 - q0 - 1);
        }
    }
}
