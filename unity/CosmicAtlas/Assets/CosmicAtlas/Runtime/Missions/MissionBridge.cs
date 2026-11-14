using System.Runtime.InteropServices;
using UnityEngine;

namespace CosmicAtlas.Rendering.Missions
{
    /// <summary>
    /// The web <-> Unity contract (Plugins/WebGL/MissionBridge.jslib). In the Editor and in batch captures the host
    /// page does not exist: the state comes from <see cref="EditorState"/> and reports go to the log.
    /// </summary>
    public static class MissionBridge
    {
        /// <summary>layout of window.__missionState() — keep in sync with frontend/src/missions3d/bridge.ts</summary>
        public enum S
        {
            TimeMs = 0, Rate, Playing, ShotKind, ShotDist, ShotElev, ShotAzim, ShotFov, ShotTarget,
            PointerDx, PointerDy, Zoom, Instrument, Overlays, Quality, Mode, Extra, TapX, TapY, TapSeq, ShotSeq, ShotObs,
            Count,
        }

        public static readonly double[] State = new double[(int)S.Count];
        /// <summary>Editor / capture substitute for the host page's state (set by tests and the capture tool)</summary>
        public static double[] EditorState;
        public static string EditorConfig = "";

#if UNITY_WEBGL && !UNITY_EDITOR
        [DllImport("__Internal")] static extern void MissionReport(string kind, string json);
        [DllImport("__Internal")] static extern string MissionGetConfig();
        [DllImport("__Internal")] static extern void MissionGetState(double[] buf, int n);
#endif

        public static void Report(string kind, string json)
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            MissionReport(kind, json);
#else
            if (kind != "frame") Debug.Log($"[MissionBridge] {kind} {json}");
#endif
        }

        public static string Config()
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            return MissionGetConfig();
#else
            return EditorConfig;
#endif
        }

        public static void Poll()
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            MissionGetState(State, State.Length);
#else
            if (EditorState != null) System.Array.Copy(EditorState, State, Mathf.Min(EditorState.Length, State.Length));
#endif
        }

        public static double Get(S i) => State[(int)i];
    }
}
