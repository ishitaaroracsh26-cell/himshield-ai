"""Official India Meteorological Department (IMD) API Adapter.

API Portal: https://api.imd.gov.in/public/api_reference.html
Important real-world access constraints:
- Requires portal registration, API key / JWT Bearer token, and static IP whitelisting.
- Never fabricates official IMD weather readings or warnings when unavailable.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from backend.core.config import get_settings
from backend.data_sources.base import AdapterResult, BaseDataAdapter


# Mapping of HimShield district slugs to official IMD district names (Himachal Pradesh)
HP_IMD_DISTRICT_MAP = {
    "shimla": "SHIMLA",
    "kullu": "KULLU",
    "mandi": "MANDI",
    "kangra": "KANGRA",
    "chamba": "CHAMBA",
    "kinnaur": "KINNAUR",
    "lahaul-spiti": "LAHAUL & SPITI",
    "hamirpur": "HAMIRPUR",
    "bilaspur": "BILASPUR",
    "solan": "SOLAN",
    "sirmaur": "SIRMAUR",
    "una": "UNA",
}


class IMDAdapter(BaseDataAdapter):
    source_id = "imd"
    default_timeout = 8.0
    cache_ttl_seconds = 1800  # IMD recommends client-side caching

    def _headers(self) -> dict[str, str]:
        settings = get_settings()
        headers: dict[str, str] = {}
        if settings.imd_api_key:
            headers["X-API-KEY"] = settings.imd_api_key
            headers["api-key"] = settings.imd_api_key
        if settings.imd_jwt_token:
            headers["Authorization"] = f"Bearer {settings.imd_jwt_token}"
        return headers

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.imd_api_key or settings.imd_jwt_token)

    async def fetch_district_warnings(self) -> AdapterResult:
        started = time.perf_counter()
        if not self.is_configured():
            return AdapterResult(
                source_id=self.source_id,
                status="NOT_CONFIGURED",
                error_message=(
                    "IMD_API_KEY / IMD_JWT_TOKEN not configured. Official IMD API "
                    "(api.imd.gov.in) requires registration, authentication, and static IP whitelisting."
                ),
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="OFFICIAL",
            )

        cached = self._get_cached("district_warnings")
        if cached is not None:
            return AdapterResult(
                source_id=self.source_id,
                status="SUCCESS",
                data=cached,
                records_count=len(cached),
                http_status=200,
                cached=True,
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="OFFICIAL",
            )

        settings = get_settings()
        url = f"{settings.imd_api_base_url.rstrip('/')}/warnings/district"
        payload, status_code, err = await self.request_json(url, headers=self._headers())
        duration_ms = int((time.perf_counter() - started) * 1000)

        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err or "IMD warning endpoint unavailable.",
                duration_ms=duration_ms,
                provenance="OFFICIAL",
            )

        normalized = self._normalize_warnings(payload)
        self._set_cached("district_warnings", normalized)
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=normalized,
            records_count=len(normalized),
            http_status=200,
            duration_ms=duration_ms,
            provenance="OFFICIAL",
        )

    async def fetch_district_rainfall(self) -> AdapterResult:
        started = time.perf_counter()
        if not self.is_configured():
            return AdapterResult(
                source_id=self.source_id,
                status="NOT_CONFIGURED",
                error_message="IMD credentials missing; live district rainfall unavailable.",
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="OFFICIAL",
            )
        settings = get_settings()
        url = f"{settings.imd_api_base_url.rstrip('/')}/rainfall/district"
        payload, status_code, err = await self.request_json(url, headers=self._headers())
        duration_ms = int((time.perf_counter() - started) * 1000)
        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err,
                duration_ms=duration_ms,
                provenance="OFFICIAL",
            )
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=self._normalize_rainfall(payload),
            records_count=len(payload) if isinstance(payload, list) else 0,
            http_status=200,
            duration_ms=duration_ms,
            provenance="OFFICIAL",
        )

    async def fetch_current_weather(self) -> AdapterResult:
        started = time.perf_counter()
        if not self.is_configured():
            return AdapterResult(
                source_id=self.source_id,
                status="NOT_CONFIGURED",
                error_message="IMD credentials missing; official AWS/ARG & current weather unavailable.",
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="OFFICIAL",
            )
        settings = get_settings()
        url = f"{settings.imd_api_base_url.rstrip('/')}/currentweather"
        payload, status_code, err = await self.request_json(url, headers=self._headers())
        duration_ms = int((time.perf_counter() - started) * 1000)
        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err,
                duration_ms=duration_ms,
                provenance="OFFICIAL",
            )
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=payload,
            records_count=len(payload) if isinstance(payload, list) else 1,
            http_status=200,
            duration_ms=duration_ms,
            provenance="OFFICIAL",
        )

    def _normalize_warnings(self, payload: Any) -> list[dict[str, Any]]:
        """Normalize heterogeneous IMD district warning schemas safely."""
        items = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            return []
        reverse_map = {v: k for k, v in HP_IMD_DISTRICT_MAP.items()}
        now_iso = datetime.now(timezone.utc).isoformat()
        results: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            dist_raw = str(item.get("District") or item.get("district") or "").strip().upper()
            district_id = reverse_map.get(dist_raw)
            if not district_id:
                continue
            color_raw = str(item.get("Color") or item.get("color_code") or "GREEN").strip().upper()
            color = color_raw if color_raw in ("GREEN", "YELLOW", "ORANGE", "RED") else "GREEN"
            results.append(
                {
                    "district_id": district_id,
                    "warning_type": str(item.get("Warning") or item.get("warning_type") or "Weather Advisory"),
                    "severity_color": color,
                    "headline": str(item.get("Message") or item.get("headline") or f"IMD {color} Warning"),
                    "description": str(item.get("Description") or item.get("Message") or "Refer to IMD bulletin."),
                    "valid_from": str(item.get("ValidFrom") or item.get("Date") or now_iso),
                    "valid_until": str(item.get("ValidTo") or item.get("ValidUntil") or now_iso),
                    "issued_at": str(item.get("IssuedAt") or now_iso),
                    "provenance": "OFFICIAL",
                    "is_demo": False,
                }
            )
        return results

    def _normalize_rainfall(self, payload: Any) -> list[dict[str, Any]]:
        items = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            return []
        reverse_map = {v: k for k, v in HP_IMD_DISTRICT_MAP.items()}
        out: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            dist_raw = str(item.get("District") or item.get("district") or "").strip().upper()
            district_id = reverse_map.get(dist_raw)
            if not district_id:
                continue
            try:
                rain_mm = float(item.get("Actual") or item.get("rainfall_mm") or 0.0)
            except (TypeError, ValueError):
                continue
            out.append(
                {
                    "district_id": district_id,
                    "rainfall_mm": max(0.0, rain_mm),
                    "normal_rainfall_mm": item.get("Normal"),
                    "departure_pct": item.get("Departure"),
                    "record_date": str(item.get("Date") or datetime.now(timezone.utc).date().isoformat()),
                    "provenance": "OFFICIAL",
                    "is_demo": False,
                }
            )
        return out
