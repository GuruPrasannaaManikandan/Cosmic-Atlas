// Mission bridge (NASA robotic mission Relive experiences: Parker, Juno, Cassini-Huygens).
//
// The web app owns time, narration, the timeline and audio; Unity owns the 3-D scene.
//
// Unity -> JS: MissionReport(kind, json) stores the parsed report on window.__mission[kind] (read by tests) and, when
// the host registered one, calls window.__missionEvent(kind, data): 'ready', 'frame' (spacecraft screen position),
// 'pick' (instrument tapped), 'error'.
//
// JS -> Unity, every frame: MissionGetState fills a C# double[] from window.__missionState() — an array of numbers
// (see MissionHost.cs StateIndex for the layout). Doubles, because the mission clock is Unix milliseconds (~1.7e12),
// which float32 cannot hold to the second.
//
// JS -> Unity, once: MissionGetConfig returns window.__missionConfig (a JSON string: mission id, data base URL), set by
// the host before it creates the player.
mergeInto(LibraryManager.library, {
  MissionReport: function (kindPtr, jsonPtr) {
    if (typeof window === 'undefined') return;
    var m = window.__mission || (window.__mission = { reports: 0 });
    var kind = UTF8ToString(kindPtr);
    var data;
    try { data = JSON.parse(UTF8ToString(jsonPtr)); } catch (e) { data = { parseError: String(e) }; }
    m[kind] = data;
    m.reports += 1;
    m.updatedAt = performance.now();
    if (typeof window.__missionEvent === 'function') {
      try { window.__missionEvent(kind, data); } catch (e) { console.error('[MissionBridge] host handler failed', e); }
    }
  },

  MissionGetConfig: function () {
    var s = '';
    try { if (typeof window !== 'undefined' && window.__missionConfig) s = String(window.__missionConfig); } catch (e) { s = ''; }
    var n = lengthBytesUTF8(s) + 1;
    var p = _malloc(n);
    stringToUTF8(s, p, n);
    return p;
  },

  MissionGetState: function (bufPtr, n) {
    var a = null;
    if (typeof window !== 'undefined' && typeof window.__missionState === 'function') {
      try { a = window.__missionState(); } catch (e) { a = null; }
    }
    for (var i = 0; i < n; i++) HEAPF64[(bufPtr >> 3) + i] = a && typeof a[i] === 'number' && isFinite(a[i]) ? a[i] : 0;
  }
});
