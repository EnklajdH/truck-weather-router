"""Pure risk rules (no I/O). Levels: 0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel.

Edge handling where the brief's ranges touch (e.g. rain 0.25): the value goes to the
LOWER class, matching "<0.10" / ">1.00" wording. Wind uses half-open [lo, hi) bands.
"""
LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]


def _by(v, low_lt, uppers):
    if v < low_lt:
        return 0
    for i, u in enumerate(uppers, 1):
        if v <= u:
            return i
    return 4


def classify(wind, rain, snow, load_lbs):
    """-> (level, drivers). Load rules act on the wind level, then worst factor wins."""
    w = sum(wind >= b for b in (25, 35, 45, 55))
    load_rule = False
    if wind >= 45 and load_lbs > 30000 and w < 4:
        w, load_rule = 4, True
    elif wind >= 35 and load_lbs > 40000 and w < 3:
        w, load_rule = 3, True
    r = _by(rain, 0.10, (0.25, 0.50, 1.00))
    s = _by(snow, 0.5, (1.0, 2.0, 3.0))
    return max(w, r, s), {"wind": w, "rain": r, "snow": s, "load_rule": load_rule}
