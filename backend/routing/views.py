import json
from datetime import datetime, timezone
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .planner import plan
from .providers import PlanError


@csrf_exempt
@require_POST
def plan_view(request):
    try:
        b = json.loads(request.body)
        dep = datetime.fromisoformat(b["departure"].replace("Z", "+00:00"))
        if dep.tzinfo is None:
            dep = dep.replace(tzinfo=timezone.utc)
        load, interval = int(b["load_lbs"]), int(b.get("interval", 25))
        origin, dest = str(b["origin"]), str(b["destination"])
        assert 0 <= load <= 100000 and interval in (10, 25, 50) and origin.strip() and dest.strip()
    except (KeyError, ValueError, TypeError, AssertionError):
        return JsonResponse({"error": "Invalid input"}, status=400)
    try:
        return JsonResponse(plan(origin, dest, dep.timestamp(), load, interval))
    except PlanError as e:
        return JsonResponse({"error": str(e)}, status=422)
    except requests.RequestException:
        return JsonResponse({"error": "An upstream routing/weather service failed; retry shortly"}, status=502)
