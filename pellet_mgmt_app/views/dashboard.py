from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from pellet_mgmt_app.services.dashboard import get_seasonal_consumption_dashboard_data


@require_GET
def dashboard(request: HttpRequest) -> HttpResponse:
    dashboard_data = get_seasonal_consumption_dashboard_data()
    context = {
        "chart_data": {
            "labels": dashboard_data["labels"],
            "datasets": dashboard_data["datasets"],
            "weather_datasets": dashboard_data["weather_datasets"],
        },
        "seasons_summary": dashboard_data["seasons_summary"],
        "has_data": dashboard_data["has_data"],
        "weather_available": dashboard_data["weather_available"],
    }
    return render(request, "dashboard.html", context)
