"""Command Center dashboard summary, GIS GeoJSON layers, and weather APIs."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query

from backend.core.config import get_settings
from backend.core.database import get_conn, json_loads_safe
from backend.core.websocket import realtime_manager
from backend.services.repository import (
    get_demo_banner,
    is_demo_mode_enabled,
    list_data_sources,
    list_districts,
    list_road_segments,
)
from backend.services.risk_service import assess_district, assess_road_segment

router = APIRouter(prefix="/api", tags=["Dashboard & GIS"])


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "demo_mode": is_demo_mode_enabled(),
        "realtime_clients": realtime_manager.active_count,
        **settings.safe_public_status(),
    }


@router.get("/dashboard/overview")
def dashboard_overview(
    district_id: Optional[str] = Query(default=None),
    road_segment_id: Optional[str] = Query(default=None),
    days: int = Query(default=14, ge=1, le=30),
    hazard_category: Optional[str] = Query(default=None),
):
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    districts = list_districts()
    sources = list_data_sources()

    with get_conn() as conn:
        # Active warnings
        w_sql = f"SELECT * FROM official_warnings WHERE is_active = 1 {demo_clause}"
        w_params: list = []
        if district_id:
            w_sql += " AND district_id = ?"
            w_params.append(district_id)
        warnings = [dict(r) for r in conn.execute(w_sql + " ORDER BY is_demo ASC, issued_at DESC", tuple(w_params)).fetchall()]

        # Incidents filtered
        i_sql = f"SELECT * FROM incidents WHERE 1=1 {demo_clause}"
        i_params: list = []
        if district_id:
            i_sql += " AND district_id = ?"
            i_params.append(district_id)
        if road_segment_id:
            i_sql += " AND road_segment_id = ?"
            i_params.append(road_segment_id)
        if hazard_category:
            i_sql += " AND category = ?"
            i_params.append(hazard_category)
        incidents = [dict(r) for r in conn.execute(i_sql + " ORDER BY observed_at DESC", tuple(i_params)).fetchall()]

        # Road statuses
        road_statuses = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM road_status WHERE 1=1 {demo_clause} ORDER BY updated_at DESC"
            ).fetchall()
        ]
        latest_rs_map = {}
        for rs in road_statuses:
            latest_rs_map.setdefault(rs["road_segment_id"], rs)

        # Latest sync
        last_sync = conn.execute(
            "SELECT MAX(finished_at) AS ts FROM api_sync_logs WHERE status = 'SUCCESS'"
        ).fetchone()["ts"]

        # Rainfall trend aggregated across filtered districts or statewide
        if district_id:
            rf_rows = conn.execute(
                f"""
                SELECT record_date, record_type, ROUND(AVG(rainfall_mm), 1) AS avg_rainfall_mm,
                       MAX(is_demo) AS is_demo, provenance
                FROM rainfall_records
                WHERE district_id = ? {demo_clause}
                GROUP BY record_date, record_type, provenance
                ORDER BY record_date DESC LIMIT ?
                """,
                (district_id, days + 5),
            ).fetchall()
        else:
            rf_rows = conn.execute(
                f"""
                SELECT record_date, record_type, ROUND(AVG(rainfall_mm), 1) AS avg_rainfall_mm,
                       MAX(is_demo) AS is_demo,
                       CASE WHEN MIN(is_demo) = 0 THEN 'SUPPLEMENTARY' ELSE 'DEMO' END AS provenance
                FROM rainfall_records
                WHERE 1=1 {demo_clause}
                GROUP BY record_date, record_type
                ORDER BY record_date DESC LIMIT ?
                """,
                (days + 5,),
            ).fetchall()
        rainfall_trend = [dict(r) for r in reversed(rf_rows)]

        # Latest weather snapshot per district
        weather_list = []
        for d in districts:
            if district_id and d["id"] != district_id:
                continue
            obs = conn.execute(
                f"""
                SELECT * FROM weather_observations WHERE district_id = ? {demo_clause}
                ORDER BY CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'SUPPLEMENTARY' THEN 2 ELSE 3 END, observed_at DESC
                LIMIT 1
                """,
                (d["id"],),
            ).fetchone()
            assessment = assess_district(d["id"], persist=False)
            w_dist = [w for w in warnings if w["district_id"] == d["id"]]
            active_inc = [i for i in incidents if i["district_id"] == d["id"] and i["verification_status"] in ("verified", "pending")]
            weather_list.append({
                "district_id": d["id"],
                "district_name": d["name"],
                "hq_town": d["hq_town"],
                "deoc_phone": d["deoc_phone"],
                "weather": dict(obs) if obs else None,
                "risk_assessment": {
                    "risk_category": assessment["risk_category"],
                    "risk_score": assessment["risk_score"],
                    "data_completeness_pct": assessment["data_completeness_pct"],
                    "uncertainty_level": assessment["uncertainty_level"],
                    "is_probability": False,
                    "includes_demo_data": assessment["includes_demo_data"],
                } if assessment else None,
                "top_warning": w_dist[0] if w_dist else None,
                "active_incidents_count": len(active_inc),
            })

    verified_landslides = [i for i in incidents if i["verification_status"] == "verified" and i["category"] in ("landslide", "rockfall")]
    blocked_roads = [s for s in latest_rs_map.values() if s["status"] in ("CLOSED", "RESTRICTED")]
    assessed_known = [x for x in weather_list if x["risk_assessment"] and x["risk_assessment"]["risk_category"] != "UNKNOWN"]
    coverage_pct = round((len(assessed_known) / max(len(weather_list), 1)) * 100.0, 1)

    avg_temp_vals = [x["weather"]["temperature_c"] for x in weather_list if x["weather"] and x["weather"]["temperature_c"] is not None]
    avg_hum_vals = [x["weather"]["humidity_pct"] for x in weather_list if x["weather"] and x["weather"]["humidity_pct"] is not None]
    rain_24_vals = [x["weather"]["precipitation_mm_24h"] for x in weather_list if x["weather"] and x["weather"]["precipitation_mm_24h"] is not None]

    return {
        "demo_mode": include_demo,
        "demo_banner": get_demo_banner(),
        "last_successful_sync_at": last_sync,
        "kpis": {
            "active_warnings_count": len(warnings),
            "official_warnings_count": sum(1 for w in warnings if not w["is_demo"]),
            "demo_warnings_count": sum(1 for w in warnings if w["is_demo"]),
            "active_landslide_incidents": len(verified_landslides),
            "pending_unverified_reports": sum(1 for i in incidents if i["verification_status"] == "pending"),
            "affected_road_corridors": len(blocked_roads),
            "closed_road_corridors": sum(1 for s in latest_rs_map.values() if s["status"] == "CLOSED"),
            "risk_assessment_coverage_pct": coverage_pct,
            "districts_assessed": len(assessed_known),
            "total_districts": len(weather_list),
            "avg_temperature_c": round(sum(avg_temp_vals) / len(avg_temp_vals), 1) if avg_temp_vals else None,
            "avg_humidity_pct": round(sum(avg_hum_vals) / len(avg_hum_vals), 1) if avg_hum_vals else None,
            "peak_24h_rainfall_mm": round(max(rain_24_vals), 1) if rain_24_vals else None,
        },
        "district_overview": weather_list,
        "rainfall_trend": rainfall_trend,
        "warnings": warnings[:10],
        "recent_incidents": incidents[:8],
        "data_sources_summary": [
            {
                "id": s["id"],
                "name": s["name"],
                "health_status": s["health_status"],
                "official_status": s["official_status"],
                "last_success_at": s["last_success_at"],
                "credentials_configured": bool(s["credentials_configured"]),
            }
            for s in sources
        ],
        "emergency_contacts": {
            "national_emergency": "112",
            "hpsdma_seoc_toll_free": "1070",
            "district_deoc_toll_free": "1077",
            "police": "100 / 112",
            "ambulance": "108 / 102",
            "official_links": [
                {"label": "IMD Weather & Warnings", "url": "https://mausam.imd.gov.in/"},
                {"label": "IMD API Reference", "url": "https://api.imd.gov.in/public/api_reference.html"},
                {"label": "HPSDMA Official Portal", "url": "https://sdma.hp.gov.in/"},
                {"label": "GSI Bhusanket / Landslides", "url": "https://bhusanket.gsi.gov.in/"},
                {"label": "ISRO / NRSC Bhuvan", "url": "https://bhuvan.nrsc.gov.in/"},
            ],
        },
        "disclaimer": (
            "HimShield AI is a decision-support awareness platform — NOT a certified landslide prediction "
            "or emergency dispatch system. Never treat any score as a guarantee of road safety."
        ),
    }


@router.get("/map/layers")
def map_geojson_layers(
    district_id: Optional[str] = Query(default=None),
    road_segment_id: Optional[str] = Query(default=None),
    hazard_category: Optional[str] = Query(default=None),
):
    """Return GeoJSON FeatureCollections for every MapLibre GL JS layer with source metadata."""
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    districts = list_districts()
    segments = list_road_segments()

    with get_conn() as conn:
        # District boundary polygons + latest assessment & warning
        dist_features = []
        warning_features = []
        rainfall_features = []
        for d in districts:
            a = assess_district(d["id"], persist=False)
            w = conn.execute(
                f"SELECT * FROM official_warnings WHERE district_id = ? AND is_active = 1 {demo_clause} ORDER BY is_demo ASC, issued_at DESC LIMIT 1",
                (d["id"],),
            ).fetchone()
            obs = conn.execute(
                f"""
                SELECT * FROM weather_observations WHERE district_id = ? {demo_clause}
                ORDER BY CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'SUPPLEMENTARY' THEN 2 ELSE 3 END, observed_at DESC LIMIT 1
                """,
                (d["id"],),
            ).fetchone()
            if d.get("boundary_geojson"):
                dist_features.append({
                    "type": "Feature",
                    "id": d["id"],
                    "geometry": d["boundary_geojson"],
                    "properties": {
                        "id": d["id"],
                        "name": d["name"],
                        "code": d["code"],
                        "hq_town": d["hq_town"],
                        "mean_slope_deg": d["mean_slope_deg"],
                        "deoc_phone": d["deoc_phone"],
                        "risk_category": a["risk_category"] if a else "UNKNOWN",
                        "risk_score": a["risk_score"] if a else None,
                        "uncertainty_level": a["uncertainty_level"] if a else "VERY HIGH",
                        "warning_color": w["severity_color"] if w else "NONE",
                        "rain_24h_mm": obs["precipitation_mm_24h"] if obs else None,
                        "temperature_c": obs["temperature_c"] if obs else None,
                        "source": d["boundary_source"],
                        "is_demo": True,
                    },
                })
            if w:
                warning_features.append({
                    "type": "Feature",
                    "id": w["id"],
                    "geometry": {"type": "Point", "coordinates": [d["centroid_lon"], d["centroid_lat"]]},
                    "properties": {
                        "id": w["id"],
                        "district_id": d["id"],
                        "district_name": d["name"],
                        "severity_color": w["severity_color"],
                        "headline": w["headline"],
                        "warning_type": w["warning_type"],
                        "description": w["description"],
                        "valid_until": w["valid_until"],
                        "issued_at": w["issued_at"],
                        "provenance": w["provenance"],
                        "is_demo": bool(w["is_demo"]),
                    },
                })
            if obs and obs["precipitation_mm_24h"] is not None:
                rainfall_features.append({
                    "type": "Feature",
                    "id": f"rain-{d['id']}",
                    "geometry": {"type": "Point", "coordinates": [d["centroid_lon"], d["centroid_lat"]]},
                    "properties": {
                        "district_id": d["id"],
                        "district_name": d["name"],
                        "rainfall_24h_mm": float(obs["precipitation_mm_24h"]),
                        "provenance": obs["provenance"],
                        "source_id": obs["source_id"],
                        "observed_at": obs["observed_at"],
                        "is_demo": bool(obs["is_demo"]),
                    },
                })

        # Road segments + status
        road_features = []
        for s in segments:
            rs = conn.execute(
                f"SELECT * FROM road_status WHERE road_segment_id = ? {demo_clause} ORDER BY updated_at DESC LIMIT 1",
                (s["id"],),
            ).fetchone()
            a = assess_road_segment(s["id"], persist=False)
            road_features.append({
                "type": "Feature",
                "id": s["id"],
                "geometry": s["geom_geojson"],
                "properties": {
                    "id": s["id"],
                    "highway_code": s["highway_code"],
                    "legacy_code": s["legacy_code"],
                    "segment_name": s["segment_name"],
                    "length_km": s["length_km"],
                    "authority": s["authority"],
                    "terrain_susceptibility": s["terrain_susceptibility"],
                    "road_status": rs["status"] if rs else "UNKNOWN",
                    "status_summary": rs["summary"] if rs else "No official status data loaded.",
                    "status_provenance": rs["provenance"] if rs else "UNKNOWN",
                    "status_updated_at": rs["updated_at"] if rs else None,
                    "risk_category": a["risk_category"] if a else "UNKNOWN",
                    "risk_score": a["risk_score"] if a else None,
                    "source": s["geometry_source"],
                    "is_demo": bool(s["is_demo"]),
                },
            })

        # Incidents (verified, pending, resolved — exclude rejected on public map)
        i_sql = f"SELECT * FROM incidents WHERE verification_status != 'rejected' {demo_clause}"
        i_params: list = []
        if district_id:
            i_sql += " AND district_id = ?"
            i_params.append(district_id)
        if road_segment_id:
            i_sql += " AND road_segment_id = ?"
            i_params.append(road_segment_id)
        if hazard_category:
            i_sql += " AND category = ?"
            i_params.append(hazard_category)
        inc_rows = conn.execute(i_sql, tuple(i_params)).fetchall()
        incident_features = [
            {
                "type": "Feature",
                "id": r["id"],
                "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                "properties": {
                    "id": r["id"],
                    "title": r["title"],
                    "category": r["category"],
                    "severity": r["severity"],
                    "description": r["description"],
                    "location_label": r["location_label"],
                    "district_id": r["district_id"],
                    "road_segment_id": r["road_segment_id"],
                    "verification_status": r["verification_status"],
                    "source_type": r["source_type"],
                    "observed_at": r["observed_at"],
                    "is_demo": bool(r["is_demo"]),
                },
            }
            for r in inc_rows
        ]

        # Historical landslide inventory
        hist_sql = f"SELECT * FROM landslide_inventory WHERE 1=1 {demo_clause}"
        hist_params: list = []
        if district_id:
            hist_sql += " AND district_id = ?"
            hist_params.append(district_id)
        hist_rows = conn.execute(hist_sql, tuple(hist_params)).fetchall()
        hist_features = [
            {
                "type": "Feature",
                "id": r["id"],
                "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                "properties": {
                    "id": r["id"],
                    "catalog_code": r["catalog_code"],
                    "location_name": r["location_name"],
                    "district_id": r["district_id"],
                    "road_segment_id": r["road_segment_id"],
                    "year": r["year"],
                    "landslide_type": r["landslide_type"],
                    "trigger_factor": r["trigger_factor"],
                    "severity": r["severity"],
                    "elevation_m": r["elevation_m"],
                    "slope_deg": r["slope_deg"],
                    "provenance": r["provenance"],
                    "is_demo": bool(r["is_demo"]),
                },
            }
            for r in hist_rows
        ]

        # Terrain susceptibility polygons
        tl_rows = conn.execute(f"SELECT * FROM terrain_layers WHERE layer_type = 'susceptibility_polygon' {demo_clause}").fetchall()
        terrain_features = [
            {
                "type": "Feature",
                "id": r["id"],
                "geometry": json_loads_safe(r["geom_geojson"]),
                "properties": {
                    "id": r["id"],
                    "name": r["name"],
                    "district_id": r["district_id"],
                    "susceptibility_class": r["susceptibility_class"],
                    "provenance": r["provenance"],
                    "valid_at": r["valid_at"],
                    "is_demo": bool(r["is_demo"]),
                    **(json_loads_safe(r["properties_json"], {}) or {}),
                },
            }
            for r in tl_rows
            if r["geom_geojson"]
        ]

    return {
        "demo_mode": include_demo,
        "layer_metadata": {
            "districts": {"label": "District Boundaries (Approximate)", "source": "HimShield DEMO_APPROXIMATE", "is_demo": True},
            "roads": {"label": "National Highway Corridors", "source": "Approximate NH geometry (DEMO)", "is_demo": True},
            "incidents": {"label": "Reported Incidents & Blockages", "source": "Community + Demo seed", "is_demo": include_demo},
            "historical": {"label": "Historical Landslide Inventory", "source": "DEMO Reference Inventory (verify vs GSI/NRSC)", "is_demo": include_demo},
            "terrain": {"label": "Terrain Susceptibility Zones", "source": "Illustrative DEMO Polygons (NOT official GSI NLSM)", "is_demo": include_demo},
            "warnings": {"label": "Weather Warning Markers", "source": "IMD when connected; DEMO otherwise", "is_demo": include_demo},
            "rainfall": {"label": "24h Rainfall Observations", "source": "Open-Meteo Supplementary / DEMO", "is_demo": include_demo},
        },
        "districts": {"type": "FeatureCollection", "features": dist_features},
        "roads": {"type": "FeatureCollection", "features": road_features},
        "incidents": {"type": "FeatureCollection", "features": incident_features},
        "historical_landslides": {"type": "FeatureCollection", "features": hist_features},
        "terrain_susceptibility": {"type": "FeatureCollection", "features": terrain_features},
        "warnings": {"type": "FeatureCollection", "features": warning_features},
        "rainfall": {"type": "FeatureCollection", "features": rainfall_features},
    }
