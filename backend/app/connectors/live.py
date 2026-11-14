"""Live catalogue adapter: NASA/JPL Horizons (planet positions for the Inspector's ephemeris check). Validates and normalizes its response.
Responses are cached in the repository; failures raise ConnectorError (mapped to HTTP 502 – never crash the scene)."""
from __future__ import annotations

import json
import re
import time
from datetime import date, timedelta

import httpx

UA = {"User-Agent": "AbandonedButNotForgotten/0.2 (educational)"}
HORIZONS_URL = "https://ssd.jpl.nasa.gov/api/horizons.api"
HORIZONS_IDS = {"mercury": "199", "venus": "299", "earth": "399", "mars": "499", "jupiter": "599", "saturn": "699", "uranus": "799", "neptune": "899", "moon": "301", "sun": "10"}

DEFAULT_CONNECT_TIMEOUT = 4.0
DEFAULT_READ_TIMEOUT = 7.0
DEFAULT_TIMEOUT = httpx.Timeout(connect=DEFAULT_CONNECT_TIMEOUT, read=DEFAULT_READ_TIMEOUT, write=5.0, pool=5.0)
TAP_TIMEOUT = httpx.Timeout(connect=4.0, read=9.0, write=5.0, pool=5.0)


class ConnectorError(Exception):
    pass


def _get(url: str, params: dict, timeout: httpx.Timeout | float = DEFAULT_TIMEOUT) -> httpx.Response:
    try:
        r = httpx.get(url, params=params, headers=UA, timeout=timeout)
        r.raise_for_status()
        return r
    except httpx.TimeoutException as e:
        raise ConnectorError(f"External astronomy service timed out ({type(e).__name__}). Please check your connection or try again shortly.") from e
    except httpx.HTTPError as e:
        raise ConnectorError(f"{url} unavailable: {type(e).__name__}: {e}") from e


def parse_horizons_vector(payload: dict) -> list[float] | None:
    res = payload.get("result", "")
    m = re.search(r"\$\$SOE\s*(.*?)\s*\$\$EOE", res, re.S)
    if not m:
        raise ConnectorError("Horizons: no ephemeris block in response: " + res[:200].replace("\n", " "))
    cols = [c.strip() for c in m.group(1).splitlines()[0].split(",")]
    try:
        return [float(cols[2]), float(cols[3]), float(cols[4])]
    except (IndexError, ValueError) as e:
        raise ConnectorError("Horizons: could not parse vector row") from e


def horizons_vector(repo, body: str, day: str) -> dict:
    bid = HORIZONS_IDS.get(body.lower())
    if not bid:
        raise ConnectorError(f"unsupported body '{body}'")
    try:
        d0 = date.fromisoformat(day)
    except ValueError as e:
        raise ConnectorError("date must be YYYY-MM-DD") from e
    key = f"horizons:{bid}:{day}"
    hit = repo.cache_get(key, 7 * 86400)
    if hit:
        d = json.loads(hit); d["cached"] = True
        return d
    center = "500@399" if body.lower() == "moon" else "500@10"
    params = {"format": "json", "COMMAND": f"'{bid}'", "OBJ_DATA": "'NO'", "MAKE_EPHEM": "'YES'", "EPHEM_TYPE": "'VECTORS'", "CENTER": f"'{center}'",
              "START_TIME": f"'{d0.isoformat()}'", "STOP_TIME": f"'{(d0 + timedelta(days=1)).isoformat()}'", "STEP_SIZE": "'1d'", "VEC_TABLE": "'1'", "CSV_FORMAT": "'YES'", "REF_PLANE": "'ECLIPTIC'", "OUT_UNITS": "'AU-D'"}
    payload = _get(HORIZONS_URL, params, timeout=TAP_TIMEOUT).json()
    vec = parse_horizons_vector(payload)
    d = {"source": "NASA/JPL Horizons API (ssd.jpl.nasa.gov/api/horizons.api)", "body": body, "date": day, "frame": f"heliocentric ecliptic J2000, centre {center}", "vector_au": vec,
         "raw_excerpt": payload.get("result", "")[:0], "retrieved": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "cached": False}
    repo.cache_put(key, json.dumps(d))
    return d
