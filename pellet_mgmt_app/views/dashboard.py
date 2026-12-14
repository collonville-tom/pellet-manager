from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from pellet_mgmt_app.forms import (
    DASHBOARD_ROLLING_WINDOW_MAX,
    DASHBOARD_ROLLING_WINDOW_MIN,
    DashboardFilterForm,
)
from pellet_mgmt_app.services.dashboard import get_seasonal_consumption_dashboard_data


@require_GET
def dashboard(request: HttpRequest) -> HttpResponse:
    filter_form = DashboardFilterForm(request.GET)
    window_days = filter_form.get_window_days()
    dashboard_data = get_seasonal_consumption_dashboard_data(window_days=window_days)
    context = {
        "chart_data": {
            "labels": dashboard_data["labels"],
            "datasets": dashboard_data["datasets"],
            "weather_datasets": dashboard_data["weather_datasets"],
            "window_days": window_days,
            "window_min": DASHBOARD_ROLLING_WINDOW_MIN,
            "window_max": DASHBOARD_ROLLING_WINDOW_MAX,
        },
        "seasons_summary": dashboard_data["seasons_summary"],
        "has_data": dashboard_data["has_data"],
        "weather_available": dashboard_data["weather_available"],
        "window_days": window_days,
        "window_min": DASHBOARD_ROLLING_WINDOW_MIN,
        "window_max": DASHBOARD_ROLLING_WINDOW_MAX,
    }
    return render(request, "dashboard.html", context)
