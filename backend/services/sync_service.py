"""External data provider synchronization & health monitoring orchestrator."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.database import get_conn
from backend.core.websocket import realtime_manager
from backend.data_sources.external_adapters import (
    GSIAdapter,
    HPSDMAAdapter,
    NASAEarthdataAdapter,
    NRSCBhuvanAdapter,
    OpenElevationAdapter,
    OverpassAdapter,
)
from backend.data_sources.imd_adapter import IMDAdapter
from backend.data_sources.open_meteo_adapter import OpenMeteoAdapter
from backend.services.repository import list_districts


imd_adapter = IMDAdapter()
open_meteo_adapter = OpenMeteoAdapter()
gsi_adapter = GSIAdapter()
nrsc_adapter = NRSCBhuvanAdapter()
hpsdma_adapter = HPSDMAAdapter()
overpass_adapter = OverpassAdapter()
elevation_adapter = OpenElevationAdapter()
nasa_adapter = NASAEarthdataAdapter()


def _log_sync(
    *,
    source_id: str,
    status: str,
    records_ingested: int,
    duration_ms: Optional[int],
    http_status: Optional[int],
    error_message: Optional[str],
    triggered_by: str,
) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    log_id = f"sync-{uuid.uuid4().hex[:12]}"
    health_map = {
        "SUCCESS": "HEALTHY",
        "PARTIAL": "DEGRADED",
        "PORTAL_ONLY": "DEGRADED",
        "NOT_CONFIGURED": "NOT_CONFIGURED",
        "FAILED": "UNAVAILABLE",
        "SKIPPED": "UNKNOWN",
        "DEMO_FALLBACK": "DEMO_ONLY",
    }
    new_health = health_map.get(status, "UNKNOWN")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO api_sync_logs
                (id, source_id, status, records_ingested, duration_ms, http_status,
                 error_message, triggered_by, started_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (log_id, source_id, status, records_ingested, duration_ms, http_status, error_message, triggered_by, now_iso, now_iso),
        )
        if status == "SUCCESS":
            conn.execute(
                """
                UPDATE data_sources
                SET health_status = ?, last_sync_at = ?, last_success_at = ?, last_error = NULL, updated_at = ?
                WHERE id = ?
                """,
                (new_health, now_iso, now_iso, now_iso, source_id),
            )
        else:
            conn.execute(
                """
                UPDATE data_sources
                SET health_status = ?, last_sync_at = ?, last_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_health, now_iso, error_message, now_iso, source_id),
            )
    return {
        "id": log_id,
        "source_id": source_id,
        "status": status,
        "health_status": new_health,
        "records_ingested": records_ingested,
        "duration_ms": duration_ms,
        "http_status": http_status,
        "error_message": error_message,
        "finished_at": now_iso,
    }


async def run_sync(
    source_ids: Optional[list[str]] = None,
    *,
    triggered_by: str = "system",
    include_live_open_meteo: bool = True,
) -> list[dict[str, Any]]:
    targets = set(source_ids) if source_ids else {"imd", "open_meteo", "gsi", "nrsc_bhuvan", "hpsdma", "nasa_earthdata"}
    results: list[dict[str, Any]] = []
    districts = list_districts()

    if "imd" in targets:
        res_w = await imd_adapter.fetch_district_warnings()
        ingested = 0
        if res_w.status == "SUCCESS" and res_w.data:
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_conn() as conn:
                for w in res_w.data:
                    wid = f"imd-{w['district_id']}-{w['valid_from'][:10]}"
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO official_warnings
                            (id, external_ref, district_id, source_id, warning_type, severity_color,
                             headline, description, recommended_action, valid_from, valid_until,
                             issued_at, provenance, is_demo, is_active, created_at)
                        VALUES (?, ?, ?, 'imd', ?, ?, ?, ?, 'Follow official IMD advisory.', ?, ?, ?, 'OFFICIAL', 0, 1, ?)
                        """,
                        (
                            wid, wid, w["district_id"], w["warning_type"], w["severity_color"],
                            w["headline"], w["description"], w["valid_from"], w["valid_until"],
                            w["issued_at"], now_iso,
                        ),
                    )
                    ingested += 1
        results.append(
            _log_sync(
                source_id="imd",
                status=res_w.status,
                records_ingested=ingested,
                duration_ms=res_w.duration_ms,
                http_status=res_w.http_status,
                error_message=res_w.error_message,
                triggered_by=triggered_by,
            )
        )

    if "open_meteo" in targets and include_live_open_meteo:
        res_om = await open_meteo_adapter.fetch_districts_weather(districts)
        ingested = 0
        if res_om.status == "SUCCESS" and res_om.data:
            now_iso = datetime.now(timezone.utc).isoformat()
            with get_conn() as conn:
                for obs in res_om.data.get("observations", []):
                    oid = f"om-{obs['district_id']}-{obs['observed_at'][:13]}"
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO weather_observations
                            (id, district_id, source_id, station_name, observed_at,
                             temperature_c, humidity_pct, wind_speed_kmh, precipitation_mm_1h,
                             precipitation_mm_24h, pressure_hpa, weather_condition, lat, lon,
                             raw_payload_json, provenance, is_demo, created_at)
                        VALUES (?, ?, 'open_meteo', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SUPPLEMENTARY', 0, ?)
                        """,
                        (
                            oid, obs["district_id"], obs["station_name"], obs["observed_at"],
                            obs["temperature_c"], obs["humidity_pct"], obs["wind_speed_kmh"],
                            obs["precipitation_mm_1h"], obs["precipitation_mm_24h"],
                            obs["pressure_hpa"], obs["weather_condition"], obs["lat"], obs["lon"],
                            json.dumps(obs.get("raw_payload") or {}), now_iso,
                        ),
                    )
                    ingested += 1
                for rf in res_om.data.get("rainfall_records", []):
                    rid = f"omrf-{rf['district_id']}-{rf['record_date']}-{rf['record_type']}"
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO rainfall_records
                            (id, district_id, source_id, record_date, record_type, rainfall_mm,
                             normal_rainfall_mm, departure_pct, antecedent_3d_mm, antecedent_7d_mm,
                             provenance, is_demo, created_at)
                        VALUES (?, ?, 'open_meteo', ?, ?, ?, NULL, NULL, ?, ?, 'SUPPLEMENTARY', 0, ?)
                        """,
                        (
                            rid, rf["district_id"], rf["record_date"], rf["record_type"],
                            rf["rainfall_mm"], rf["antecedent_3d_mm"], rf["antecedent_7d_mm"], now_iso,
                        ),
                    )
        results.append(
            _log_sync(
                source_id="open_meteo",
                status=res_om.status,
                records_ingested=ingested,
                duration_ms=res_om.duration_ms,
                http_status=res_om.http_status,
                error_message=res_om.error_message,
                triggered_by=triggered_by,
            )
        )

    for key, adapter in (("gsi", gsi_adapter), ("nrsc_bhuvan", nrsc_adapter), ("hpsdma", hpsdma_adapter), ("nasa_earthdata", nasa_adapter)):
        if key in targets:
            res = await adapter.check_status()
            results.append(
                _log_sync(
                    source_id=key,
                    status=res.status,
                    records_ingested=0,
                    duration_ms=res.duration_ms,
                    http_status=res.http_status,
                    error_message=res.error_message or (res.data or {}).get("integration_note"),
                    triggered_by=triggered_by,
                )
            )

    await realtime_manager.broadcast("sync_completed", {"results": results})
    return results
