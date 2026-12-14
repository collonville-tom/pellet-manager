from pellet_mgmt_app.services.calendar import (
    CALENDAR_LABELS,
    CALENDAR_SLOTS,
    format_season_label,
    get_heating_season,
    resolve_season_slot_date,
)
from pellet_mgmt_app.services.dashboard import (
    build_seasonal_consumption_data,
    fetch_daily_normal_consumption_counts,
    get_seasonal_consumption_dashboard_data,
)
from pellet_mgmt_app.services.historique import get_paginated_consommations
from pellet_mgmt_app.services.stock import StockView, get_stock_summaries
from pellet_mgmt_app.services.weather import (
    WeatherFetchError,
    fetch_douai_daily_mean_temperatures,
)

__all__ = [
    "CALENDAR_LABELS",
    "CALENDAR_SLOTS",
    "StockView",
    "WeatherFetchError",
    "build_seasonal_consumption_data",
    "fetch_daily_normal_consumption_counts",
    "fetch_douai_daily_mean_temperatures",
    "format_season_label",
    "get_heating_season",
    "get_paginated_consommations",
    "get_seasonal_consumption_dashboard_data",
    "get_stock_summaries",
    "resolve_season_slot_date",
]
