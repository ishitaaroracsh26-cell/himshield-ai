"""Open-Meteo Weather & Forecast Adapter (Public, No API Key Required).

Docs: https://open-meteo.com/en/docs
IMPORTANT: Always labelled as SUPPLEMENTARY (NOT official IMD warnings/observations).
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from backend.core.config import get_settings
from backend.data_sources.base import AdapterResult, BaseDataAdapter


WMO_WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


class OpenMeteoAdapter(BaseDataAdapter):
    source_id = "open_meteo"
    default_timeout = 10.0
    cache_ttl_seconds = 1200  # 20 minutes

    async def fetch_districts_weather(self, districts: list[dict[str, Any]]) -> AdapterResult:
        """Fetch live current + 7-day forecast + past-7-day precipitation for HP districts."""
        started = time.perf_counter()
        if not districts:
            return AdapterResult(
                source_id=self.source_id,
                status="SKIPPED",
                data={"observations": [], "rainfall_records": []},
                provenance="SUPPLEMENTARY",
            )

        cached = self._get_cached("hp_all_districts")
        if cached is not None:
            return AdapterResult(
                source_id=self.source_id,
                status="SUCCESS",
                data=cached,
                records_count=len(cached["observations"]),
                http_status=200,
                cached=True,
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="SUPPLEMENTARY",
            )

        settings = get_settings()
        base = settings.open_meteo_base_url.rstrip("/")
        url = f"{base}/forecast"

        lats = ",".join(f"{float(d['centroid_lat']):.4f}" for d in districts)
        lons = ",".join(f"{float(d['centroid_lon']):.4f}" for d in districts)

        params = {
            "latitude": lats,
            "longitude": lons,
            "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,surface_pressure,wind_speed_10m",
            "daily": "precipitation_sum",
            "past_days": 7,
            "forecast_days": 5,
            "timezone": "Asia/Kolkata",
        }

        payload, status_code, err = await self.request_json(url, params=params)
        duration_ms = int((time.perf_counter() - started) * 1000)
        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err or "Open-Meteo unavailable.",
                duration_ms=duration_ms,
                provenance="SUPPLEMENTARY",
            )

        items = payload if isinstance(payload, list) else [payload]
        today_str = datetime.now(timezone.utc).date().isoformat()
        observations: list[dict[str, Any]] = []
        rainfall_records: list[dict[str, Any]] = []

        for dist, item in zip(districts, items):
            if not isinstance(item, dict):
                continue
            current = item.get("current") or {}
            daily = item.get("daily") or {}
            dates = daily.get("time") or []
            precips = daily.get("precipitation_sum") or []

            rain_24h = None
            rolling: list[float] = []
            for d_str, p_val in zip(dates, precips):
                mm = float(p_val) if p_val is not None else 0.0
                rec_type = "forecast" if str(d_str) > today_str else "observed"
                rolling.append(mm)
                ant_3 = round(sum(rolling[-3:]), 2)
                ant_7 = round(sum(rolling[-7:]), 2)
                if str(d_str) == today_str:
                    rain_24h = mm
                rainfall_records.append(
                    {
                        "district_id": dist["id"],
                        "source_id": self.source_id,
                        "record_date": str(d_str),
                        "record_type": rec_type,
                        "rainfall_mm": round(max(0.0, mm), 2),
                        "antecedent_3d_mm": ant_3,
                        "antecedent_7d_mm": ant_7,
                        "provenance": "SUPPLEMENTARY",
                        "is_demo": False,
                    }
                )

            wmo_code = current.get("weather_code")
            observations.append(
                {
                    "district_id": dist["id"],
                    "source_id": self.source_id,
                    "station_name": f"Open-Meteo Grid ({dist['hq_town']})",
                    "observed_at": current.get("time") or datetime.now(timezone.utc).isoformat(),
                    "temperature_c": current.get("temperature_2m"),
                    "humidity_pct": current.get("relative_humidity_2m"),
                    "wind_speed_kmh": current.get("wind_speed_10m"),
                    "precipitation_mm_1h": current.get("precipitation"),
                    "precipitation_mm_24h": rain_24h,
                    "pressure_hpa": current.get("surface_pressure"),
                    "weather_condition": WMO_WEATHER_CODES.get(wmo_code, "Unknown"),
                    "lat": dist["centroid_lat"],
                    "lon": dist["centroid_lon"],
                    "raw_payload": {"wmo_code": wmo_code, "elevation": item.get("elevation")},
                    "provenance": "SUPPLEMENTARY",
                    "is_demo": False,
                }
            )

        result_bundle = {"observations": observations, "rainfall_records": rainfall_records}
        self._set_cached("hp_all_districts", result_bundle)
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=result_bundle,
            records_count=len(observations),
            http_status=200,
            duration_ms=duration_ms,
            provenance="SUPPLEMENTARY",
        )
