using System;
using UnityEngine;

namespace CosmicAtlas.Rendering.Mars
{
    /// <summary>
    /// SIMULATED weather (the host's Mars weather state, frontend/src/mars/marsAudio.ts). There is no weather model or
    /// historical weather for these scenes; when the user starts a simulated dust storm the host ramps `dust` 0..1 and
    /// sends it here every quarter second, and the SAME value drives the sound — so picture and sound change together:
    ///   airborne dust   more and larger particles, carried downwind (the existing ILLUSTRATIVE dust system)
    ///   sky and light   the optical depth rises (tau + 2.5 × dust): the existing Mars24 / Beer-Lambert sky model dims
    ///                   and reddens the direct sunlight and brightens the diffuse light
    ///   visibility      the haze closes in (fog end to ~1.2 km at full storm)
    /// All values are ILLUSTRATIVE (a storm's real optical depth and visibility vary widely).
    /// </summary>
    public sealed partial class MarsPrototype
    {
        float _wDust, _wWind;
        double TauNow => _tau + 2.5 * _wDust;

        /// <summary>host → player: {"dust":0..1,"windMs":m/s}</summary>
        public void SetWeather(string json)
        {
            float dust = 0, wind = 0;
            try
            {
                var o = MiniJson.O(MiniJson.Parse(json));
                if (o.TryGetValue("dust", out var d)) dust = Mathf.Clamp01(MiniJson.F(d));
                if (o.TryGetValue("windMs", out var w)) wind = Mathf.Max(0, MiniJson.F(w));
            }
            catch (Exception e) { Debug.LogWarning("[Mars] SetWeather: " + e.Message); return; }
            if (Mathf.Abs(dust - _wDust) < 0.002f && Mathf.Abs(wind - _wWind) < 0.05f) return;
            _wDust = dust; _wWind = wind;
            if (_dust)
            {
                var main = _dust.main;
                float frac = _profile != null ? _profile.DustFraction : 1f;
                main.maxParticles = Mathf.RoundToInt(3000 * frac * (1 + 5 * dust));
                main.startSize = new ParticleSystem.MinMaxCurve(0.02f + 0.05f * dust, 0.06f + 0.18f * dust);
                main.startColor = new Color(0.86f, 0.7f, 0.55f, 0.18f + 0.42f * dust);
                var em = _dust.emission; em.rateOverTime = main.maxParticles / 8f;
                var sh = _dust.shape; sh.radius = 12 + 18 * dust;
                var vel = _dust.velocityOverLifetime; vel.enabled = dust > 0.02f;
                vel.space = ParticleSystemSimulationSpace.World;
                vel.x = new ParticleSystem.MinMaxCurve(wind * 0.6f); vel.y = new ParticleSystem.MinMaxCurve(0f); vel.z = new ParticleSystem.MinMaxCurve(wind * 0.15f);
            }
            ApplySun();
            Report("weather", $"{{\"dust\":{MiniJson.N(_wDust)},\"windMs\":{MiniJson.N(_wWind)},\"tau\":{MiniJson.N(TauNow)},\"fogEnd\":{MiniJson.N(RenderSettings.fogEndDistance)}}}");
        }

        void ApplyWeatherFog()
        {
            if (_wDust <= 0.001f) return;
            RenderSettings.fogStartDistance = Mathf.Lerp(_look.FogStart, 0f, _wDust);
            RenderSettings.fogEndDistance = Mathf.Lerp(_look.FogEnd, 1200f, Mathf.Pow(_wDust, 0.7f));
        }
    }
}
