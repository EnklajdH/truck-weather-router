# Weather-aware truck routing (React + Django)

No API keys: Nominatim (geocoding), OSRM (routes), Open-Meteo (hourly wind/rain/snow, 7-day forecast).

## Run
    cd backend && pip install -r requirements.txt && python manage.py runserver   # :8000
    cd frontend && npm install && npm run dev                                      # :5173 (proxies /api)
    cd backend && python manage.py test routing                                    # risk rules + pipeline
Deploy: `docker build .` (Render/Railway/Fly) — Django serves the built React app via WhiteNoise.

## How it works (`backend/routing/`)
- `providers.py` 3 routes (OSRM alternatives, topped up with via-point detours), batched+cached weather.
- `planner.py` checkpoints every 10/25/50 mi; each is weathered at **its own ETA** (hourly forecast). Each checkpoint owns the miles halfway to its neighbours, giving miles per risk level.
- `risk.py` brief's thresholds + load rules. Worst of wind/rain/snow wins.
- Ranking: no-travel miles → severe miles → high miles → avg risk → duration (miles compared to nearest whole mile).
- **Departure advisor (extra):** the hourly forecast already covers 7 days, so the same engine re-scores 25 start times for free and shows when/which route is safest. Click a block to re-plan.
- Heatmap: load-aware risk at every sample point for forecast hours 0–48 (slider).

## Assumptions
- Boundary values go to the lower class where ranges touch (rain 0.25 = Moderate); wind bands are half-open.
- OSRM is a car profile: durations ×1.15 for trucks. Swap in OpenRouteService `driving-hgv` for true truck routing.
- Public OSRM/Nominatim are rate-limited demo services; self-host or add keys for production (`OSRM_URL`).
- ETAs display in the browser's timezone.
