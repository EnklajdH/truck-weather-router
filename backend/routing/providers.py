"""Third-party APIs: Nominatim (geocode), OSRM (routes), Open-Meteo (weather). No keys needed."""
import os
import requests
from django.core.cache import cache

UA = os.environ.get("GEOCODER_UA", "weather-truck-router/1.0 (take-home)")
OSRM = os.environ.get("OSRM_URL", "https://router.project-osrm.org")


class PlanError(Exception):
    pass


def geocode(q):
    q = q.strip()
    try:  # accept "lat,lon" directly
        lat, lon = [float(x) for x in q.split(",")]
        return {"label": q, "lat": lat, "lon": lon}
    except ValueError:
        pass
    if hit := cache.get("geo:" + q.lower()):
        return hit
    r = requests.get("https://nominatim.openstreetmap.org/search", headers={"User-Agent": UA},
                     params={"q": q, "format": "jsonv2", "limit": 1}, timeout=10)
    r.raise_for_status()
    j = r.json()
    if not j:
        raise PlanError(f"Could not find '{q}'")
    out = {"label": j[0]["display_name"], "lat": float(j[0]["lat"]), "lon": float(j[0]["lon"])}
    cache.set("geo:" + q.lower(), out, 86400)
    return out


def _osrm(coords, alternatives=False):
    path = ";".join(f"{lon},{lat}" for lat, lon in coords)
    r = requests.get(f"{OSRM}/route/v1/driving/{path}", timeout=30, params={
        "alternatives": 3 if alternatives else "false", "overview": "full", "geometries": "geojson"})
    j = r.json()
    if j.get("code") != "Ok":
        raise PlanError("No drivable route found")
    return [{"geom": [(y, x) for x, y in rt["geometry"]["coordinates"]],
             "miles": rt["distance"] / 1609.344, "secs": rt["duration"]} for rt in j["routes"]]


def _cells(rt):
    return {(round(la * 20), round(lo * 20)) for la, lo in rt["geom"]}


def _similar(a, b):
    ca, cb = _cells(a), _cells(b)
    return len(ca & cb) / len(ca | cb) > 0.8


def get_routes(o, d):
    """Up to 3 distinct routes: OSRM alternatives, topped up with via-point detours."""
    a, b = (o["lat"], o["lon"]), (d["lat"], d["lon"])
    routes = _osrm([a, b], True)
    base = routes[0]
    mid = base["geom"][len(base["geom"]) // 2]
    dlat, dlon = b[0] - a[0], b[1] - a[1]
    for side in (1, -1):
        if len(routes) >= 3:
            break
        via = (mid[0] - side * dlon * 0.15, mid[1] + side * dlat * 0.15)
        try:
            cand = _osrm([a, via, b])[0]
        except PlanError:
            continue
        if cand["miles"] < base["miles"] * 1.6 and not any(_similar(cand, r) for r in routes):
            routes.append(cand)
    return routes[:3]


def fetch_weather(keys):
    """Hourly forecast per (lat, lon): wind mph, rain in/hr (rain+showers), snow in/hr. Batched + cached."""
    out, todo = {}, []
    for k in keys:
        h = cache.get(f"wx:{k}")
        if h:
            out[k] = h
        else:
            todo.append(k)
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=30, params={
            "latitude": ",".join(str(k[0]) for k in batch), "longitude": ",".join(str(k[1]) for k in batch),
            "hourly": "wind_speed_10m,rain,showers,snowfall,temperature_2m", "wind_speed_unit": "mph",
            "precipitation_unit": "inch", "timezone": "GMT", "timeformat": "unixtime", "forecast_days": 7})
        r.raise_for_status()
        j = r.json()
        for k, loc in zip(batch, j if isinstance(j, list) else [j]):
            h = loc["hourly"]
            val = {"t0": h["time"][0],
                   "wind": [x or 0 for x in h["wind_speed_10m"]],
                   "rain": [(a or 0) + (b or 0) for a, b in zip(h["rain"], h["showers"])],
                   "snow": [x or 0 for x in h["snowfall"]],
                   "temp": [x or 0 for x in h["temperature_2m"]]}
            out[k] = val
            cache.set(f"wx:{k}", val, 1200)
    return out


def at(h, ts):
    i = round((ts - h["t0"]) / 3600)
    if not 0 <= i < len(h["wind"]):
        raise PlanError("Trip falls outside the 7-day forecast window")
    return {k: h[k][i] for k in ("wind", "rain", "snow", "temp")}
