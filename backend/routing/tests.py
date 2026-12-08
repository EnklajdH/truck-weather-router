from unittest import TestCase, mock
from . import planner, risk

T = 1_800_000_000


class Rules(TestCase):
    def test_wind_bands(self):
        got = [risk.classify(w, 0, 0, 0)[0] for w in (24.9, 25, 34.9, 35, 44.9, 45, 54.9, 55)]
        self.assertEqual(got, [0, 1, 1, 2, 2, 3, 3, 4])

    def test_load_rules(self):
        self.assertEqual(risk.classify(40, 0, 0, 40000)[0], 2)
        self.assertEqual(risk.classify(40, 0, 0, 40001)[0], 3)
        self.assertEqual(risk.classify(50, 0, 0, 30000)[0], 3)
        self.assertEqual(risk.classify(50, 0, 0, 30001)[0], 4)
        self.assertEqual(risk.classify(60, 0, 0, 0)[0], 4)

    def test_precip_bands(self):
        self.assertEqual(risk.classify(0, 0.09, 0, 0)[0], 0)
        self.assertEqual(risk.classify(0, 0.25, 0, 0)[0], 1)
        self.assertEqual(risk.classify(0, 1.00, 0, 0)[0], 3)
        self.assertEqual(risk.classify(0, 0, 3.1, 0)[0], 4)


class Pipeline(TestCase):
    def test_windy_fast_route_loses_for_heavy_load(self):
        line = lambda lat: [(lat, -90 + i * 0.05) for i in range(31)]
        routes = [{"geom": line(40.5), "miles": 80, "secs": 4000},   # fastest, windy corridor
                  {"geom": line(40.0), "miles": 90, "secs": 5000},
                  {"geom": line(39.8), "miles": 95, "secs": 5500}]
        series = lambda wind: {"t0": T - 3600, "wind": [wind] * 168, "rain": [0] * 168, "snow": [0] * 168, "temp": [0] * 168}
        wx = lambda keys: {k: series(50 if k[0] > 40.2 else 5) for k in keys}
        with mock.patch.object(planner, "geocode", lambda q: {"label": q, "lat": 0, "lon": 0}), \
             mock.patch.object(planner, "get_routes", lambda o, d: routes), \
             mock.patch.object(planner, "fetch_weather", wx):
            heavy = planner.plan("a", "b", T, 42000, 25, now=T)
            self.assertEqual(heavy["recommended"], 1)
            self.assertGreater(heavy["routes"][0]["summary"]["by_level"][4], 0)
            self.assertEqual(heavy["routes"][1]["summary"]["by_level"][4], 0)
            empty = planner.plan("a", "b", T, 10000, 25, now=T)   # 50 mph is only Severe when unloaded
            self.assertEqual(empty["routes"][0]["summary"]["by_level"][4], 0)
            self.assertEqual(len(heavy["heatmap"]["points"][0][2]), 49)
