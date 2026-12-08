LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]


def _score_by_thresholds(value, low_cutoff, upper_bounds):
    """Map a value to risk levels 0..4 using cutoffs."""
    if value < low_cutoff:
        return 0
    for level, upper in enumerate(upper_bounds, start=1):
        if value <= upper:
            return level
    return 4


def classify(wind, rain, snow, load_lbs):
    """Return (worst_level, breakdown). Heavy loads can bump wind risk up, then max factor wins."""
    wind_level = sum(wind >= threshold for threshold in (25, 35, 45, 55))
    load_rule = False

    if wind >= 45 and load_lbs > 30000 and wind_level < 4:
        wind_level = 4
        load_rule = True
    elif wind >= 35 and load_lbs > 40000 and wind_level < 3:
        wind_level = 3
        load_rule = True

    rain_level = _score_by_thresholds(rain, low_cutoff=0.10, upper_bounds=(0.25, 0.50, 1.00))
    snow_level = _score_by_thresholds(snow, low_cutoff=0.5, upper_bounds=(1.0, 2.0, 3.0))

    overall_level = max(wind_level, rain_level, snow_level)
    drivers = {
        "wind": wind_level,
        "rain": rain_level,
        "snow": snow_level,
        "load_rule": load_rule,
    }
    return overall_level, drivers