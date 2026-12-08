import json
from datetime import datetime, timezone
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .planner import plan
from .providers import PlanError


def _parse_departure(raw_departure):
    """Parse an ISO timestamp and assume UTC if no timezone is included."""
    parsed = datetime.fromisoformat(raw_departure.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


@csrf_exempt
@require_POST
def plan_view(request):
    try:
        payload = json.loads(request.body)
        departure = _parse_departure(payload["departure"])
        load_lbs = int(payload["load_lbs"])
        interval = int(payload.get("interval", 25))
        origin = str(payload["origin"]).strip()
        destination = str(payload["destination"]).strip()

        if not (0 <= load_lbs <= 100000):
            raise ValueError("load_lbs out of range")
        if interval not in (10, 25, 50):
            raise ValueError("interval must be 10, 25, or 50")
        if not origin or not destination:
            raise ValueError("origin and destination are required")
    except (KeyError, ValueError, TypeError):
        return JsonResponse({"error": "Invalid input"}, status=400)

    try:
        result = plan(origin, destination, departure.timestamp(), load_lbs, interval)
        return JsonResponse(result)
    except PlanError as exc:
        return JsonResponse({"error": str(exc)}, status=422)
    except requests.RequestException:
        return JsonResponse(
            {"error": "An upstream routing/weather service failed; retry shortly"},
            status=502,
        )