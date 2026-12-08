from unittest import TestCase, mock
from . import planner, risk

BASE_TS = 1_800_000_000


def make_line(lat, points=31):
    """Build a straight east-west coordinate line at a given latitude."""
    return [(lat, -90 + i * 0.05) for i in range(points)]


def make_weather_series(wind_mph):
    """Create a 168-hour flat weather series with constant wind speed."""
    return {
        "t0": BASE_TS - 3600,
        "wind": [wind_mph] * 168,
        "rain": [0] * 168,
        "snow": [0] * 168,
        "temp": [0] * 168,
    }


class TestRiskRules(TestCase):
    def test_wind_thresholds(self):
        speeds = [24.9, 25, 34.9, 35, 44.9, 45, 54.9, 55]
        levels = [risk.classify(wind, 0, 0, 0)[0] for wind in speeds]
        self.assertEqual(levels, [0, 1, 1, 2, 2, 3, 3, 4])

    def test_heavy_load_wind_bumps(self):
        # 40 mph is level 2 normally, but bumps to level 3 above 40,000 lbs
        self.assertEqual(risk.classify(40, 0, 0, 40000)[0], 2)
        self.assertEqual(risk.classify(40, 0, 0, 40001)[0], 3)

        # 50 mph is level 3 normally, but bumps to level 4 above 30,000 lbs
        self.assertEqual(risk.classify(50, 0, 0, 30000)[0], 3)
        self.assertEqual(risk.classify(50, 0, 0, 30001)[0], 4)

        # 60 mph reaches level 4 regardless of load
        self.assertEqual(risk.classify(60, 0, 0, 0)[0], 4)

    def test_rain_and_snow_thresholds(self):
        self.assertEqual(risk.classify(0, 0.09, 0, 0)[0], 0)
        self.assertEqual(risk.classify(0, 0.25, 0, 0)[0], 1)
        self.assertEqual(risk.classify(0, 1.00, 0, 0)[0], 3)
        self.assertEqual(risk.classify(0, 0, 3.1, 0)[0], 4)


class TestPlannerPipeline(TestCase):
    def test_windy_fast_route_loses_for_heavy_load(self):
        candidate_routes = [
            {"geom": make_line(40.5), "miles": 80, "secs": 4000},  # fastest, windy north corridor
            {"geom": make_line(40.0), "miles": 90, "secs": 5000},
            {"geom": make_line(39.8), "miles": 95, "secs": 5500},
        ]

        def fake_fetch_weather(grid_keys):
            return {
                key: make_weather_series(50 if key[0] > 40.2 else 5)
                for key in grid_keys
            }

        with (
            mock.patch.object(planner, "geocode", lambda q: {"label": q, "lat": 0, "lon": 0}),
            mock.patch.object(planner, "get_routes", lambda o, d: candidate_routes),
            mock.patch.object(planner, "fetch_weather", fake_fetch_weather),
        ):
            heavy_plan = planner.plan("a", "b", BASE_TS, load=42000, interval=25, now=BASE_TS)
            self.assertEqual(heavy_plan["recommended"], 1)
            self.assertGreater(heavy_plan["routes"][0]["summary"]["by_level"][4], 0)
            self.assertEqual(heavy_plan["routes"][1]["summary"]["by_level"][4], 0)
            self.assertEqual(len(heavy_plan["heatmap"]["points"][0][2]), 49)

            # 50 mph stays below No Travel (level 4) for a lighter load
            light_plan = planner.plan("a", "b", BASE_TS, load=10000, interval=25, now=BASE_TS)
            self.assertEqual(light_plan["routes"][0]["summary"]["by_level"][4], 0)