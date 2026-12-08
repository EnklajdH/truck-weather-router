import bisect, math, time
from . import risk
from .providers import PlanError, at, fetch_weather, geocode, get_routes

TRUCK_FACTOR = 1.15  # OSRM "driving" is a car profile; assumption: trucks are ~15% slower


def hav(a, b):
    p = math.pi / 180
    h = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 7917.6 * math.asin(math.sqrt(h))


def snap(p):
    return (round(p[0], 2), round(p[1], 2))


def prepare(route, interval):
    g = route["geom"]
    cum = [0.0]
    for p, q in zip(g, g[1:]):
        cum.append(cum[-1] + hav(p, q))
    if cum[-1] < 1:
        raise PlanError("Origin and destination are too close together")
    k = route["miles"] / cum[-1]
    cum = [c * k for c in cum]
    total = cum[-1]
    marks = [float(m) for m in range(0, int(total), interval)]
    if total - marks[-1] < 1 and len(marks) > 1:
        marks[-1] = total
    else:
        marks.append(total)
    pts = []
    for m in marks:
        i = min(max(bisect.bisect_left(cum, m), 1), len(cum) - 1)
        f = (m - cum[i - 1]) / ((cum[i] - cum[i - 1]) or 1)
        a, b = g[i - 1], g[i]
        pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return {"total": total, "secs": route["secs"] * TRUCK_FACTOR, "marks": marks, "pts": pts, "geom": g}


def evaluate(p, wx, t0, load):
    """Each checkpoint is weathered at its own ETA and owns the miles halfway to its neighbours."""
    m, n, cps = p["marks"], len(p["marks"]), []
    for i, (mile, (lat, lon)) in enumerate(zip(m, p["pts"])):
        ts = t0 + p["secs"] * mile / p["total"]
        w = at(wx[snap((lat, lon))], ts)
        lvl, drivers = risk.classify(w["wind"], w["rain"], w["snow"], load)
        lo = (m[i - 1] + mile) / 2 if i else 0
        hi = (mile + m[i + 1]) / 2 if i < n - 1 else p["total"]
        cps.append({"mile": round(mile, 1), "lat": lat, "lon": lon, "eta": int(ts), "level": lvl,
                    "miles": hi - lo, "drivers": drivers, **w})
    by = [0.0] * 5
    for c in cps:
        by[c["level"]] += c["miles"]
    avg = sum(c["level"] * c["miles"] for c in cps) / p["total"]
    return cps, {"by_level": [round(x, 1) for x in by], "avg": round(avg, 2),
                 "secs": int(p["secs"]), "eta": int(t0 + p["secs"]), "miles": round(p["total"], 1)}


NAMES = ["no-travel miles", "severe miles", "high miles", "average risk", "travel time"]


def rank_key(s):
    """Brief's order: severe, high, avg risk, time. No-Travel miles come first (strictly worse than severe).
    Miles are compared to the nearest whole mile so 0.3-mile noise can't decide a route."""
    b = s["by_level"]
    return (round(b[4]), round(b[3]), round(b[2]), s["avg"], s["secs"])


def grade(s):
    b = s["by_level"]
    return 4 if b[4] >= .5 else 3 if b[3] >= .5 else 2 if b[2] >= .5 else 1 if s["avg"] >= .5 else 0


def plan(origin, dest, depart_ts, load, interval, now=None):
    now = now or time.time()
    o, d = geocode(origin), geocode(dest)
    preps = [prepare(r, interval) for r in get_routes(o, d)]
    keys = sorted({snap(pt) for P in preps for pt in P["pts"]})
    if len(keys) > 500:
        raise PlanError("Too many sample points; choose a larger sampling interval")
    wx = fetch_weather(keys)

    def run(t0):
        res = [evaluate(P, wx, t0, load) for P in preps]
        return res, min(range(len(res)), key=lambda i: rank_key(res[i][1]))

    res, best = run(depart_ts)
    ks = [rank_key(s) for _, s in res]
    others = [k for i, k in enumerate(ks) if i != best]
    j = next((j for j in range(5) if any(o[j] != ks[best][j] for o in others)), 4)
    reason = f"Best on {NAMES[j]}: {ks[best][j]} vs {', '.join(str(o[j]) for o in others)}"

    # Departure advisor: same hourly data, shifted start times -> "leave later" suggestions.
    windows = []
    for h in range(25):
        try:
            r, b = run(depart_ts + h * 3600)
        except PlanError:
            break
        s = r[b][1]
        windows.append({"offset": h, "ts": int(depart_ts + h * 3600), "best": b, "grade": grade(s),
                        "severe": round(s["by_level"][3] + s["by_level"][4], 1), "high": s["by_level"][2],
                        "avg": s["avg"], "secs": s["secs"]})

    # Heatmap: load-aware level at every sample point for forecast hours 0..48 from the current hour.
    start = int(now // 3600 * 3600)
    heat = []
    for k in keys:
        lv = []
        for h in range(49):
            try:
                w = at(wx[k], start + h * 3600)
                lv.append(risk.classify(w["wind"], w["rain"], w["snow"], load)[0])
            except PlanError:
                lv.append(0)
        heat.append([k[0], k[1], lv])

    fastest = min(range(len(res)), key=lambda i: res[i][1]["secs"])
    routes = []
    for i, (P, (cps, s)) in enumerate(zip(preps, res)):
        g = P["geom"]
        routes.append({"index": i, "label": "ABC"[i], "summary": s, "checkpoints": cps,
                       "geometry": g[::max(1, len(g) // 1500)] + [g[-1]],
                       "tags": (["Recommended"] if i == best else []) + (["Fastest"] if i == fastest else [])})
    return {"origin": o, "destination": d, "interval": interval, "recommended": best, "reason": reason,
            "routes": routes, "windows": windows, "heatmap": {"start": start, "points": heat}}
