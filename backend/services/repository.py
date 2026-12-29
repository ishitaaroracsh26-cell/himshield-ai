"""Data repository and idempotent seed bootstrap for HimShield AI."""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.config import get_settings
from backend.core.database import get_conn, json_loads_safe, row_to_dict
from backend.core.security import hash_password
from backend.data_sources.demo_data import (
    DATA_SOURCES_SEED,
    DISTRICTS_SEED,
    ROAD_SEGMENTS_SEED,
    build_demo_incidents,
    build_demo_landslide_inventory,
    build_demo_road_status,
    build_demo_terrain_polygons,
    build_demo_warnings,
    build_demo_weather_and_rainfall,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def is_demo_mode_enabled() -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT value_json FROM app_settings WHERE key = 'demo_mode'").fetchone()
    if not row:
        return get_settings().demo_mode
    val = json_loads_safe(row["value_json"], {})
    return bool(val.get("enabled", True))


def get_demo_banner() -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value_json FROM app_settings WHERE key = 'demo_mode'").fetchone()
    if not row:
        return "DEMO MODE ACTIVE: Simulated records are clearly labelled and are NOT live government advisories."
    val = json_loads_safe(row["value_json"], {})
    return str(val.get("banner") or "DEMO MODE ACTIVE: Simulated records are clearly labelled.")


def set_demo_mode(enabled: bool, banner: Optional[str] = None, actor_id: Optional[str] = None) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "enabled": bool(enabled),
        "banner": banner
        or (
            "DEMO MODE ACTIVE: Simulated records (warnings, rainfall, incidents, polygons) are clearly labelled DEMO and are NOT official live alerts."
            if enabled
            else "LIVE-ONLY MODE: Simulated demo records hidden. Displaying only connected live feeds and verified submissions."
        ),
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value_json, updated_by, updated_at)
            VALUES ('demo_mode', ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value_json = excluded.value_json,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            (json.dumps(payload), actor_id, now_iso),
        )
    return payload


def seed_database_if_needed() -> None:
    """Idempotently populate reference data, demo accounts, and labelled DEMO dataset."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    with get_conn() as conn:
        # App setting default
        conn.execute(
            """
            INSERT OR IGNORE INTO app_settings (key, value_json, updated_at)
            VALUES ('demo_mode', ?, ?)
            """,
            (
                json.dumps(
                    {
                        "enabled": settings.demo_mode,
                        "banner": "DEMO MODE ACTIVE: Simulated records are clearly labelled DEMO and are NOT official government warnings or live road closures.",
                    }
                ),
                now_iso,
            ),
        )

        # Data sources registry
        for src in DATA_SOURCES_SEED:
            configured = 0
            health = "DEMO_ONLY" if src["id"] == "demo_simulator" else "UNKNOWN"
            if src["id"] == "imd":
                configured = 1 if (settings.imd_api_key or settings.imd_jwt_token) else 0
                health = "UNKNOWN" if configured else "NOT_CONFIGURED"
            elif src["id"] == "open_meteo":
                configured = 1
                health = "UNKNOWN"
            elif src["id"] in ("gsi", "nrsc_bhuvan", "hpsdma"):
                health = "DEGRADED"  # Portal-only; no open REST API
            elif src["id"] == "nasa_earthdata":
                configured = 1 if settings.nasa_earthdata_token else 0
                health = "UNKNOWN" if configured else "NOT_CONFIGURED"
            elif src["id"] == "gemini":
                configured = 1 if settings.gemini_api_key else 0
                health = "HEALTHY" if configured else "NOT_CONFIGURED"
            elif src["id"] == "himshield_risk_engine":
                configured = 1
                health = "HEALTHY"
            elif src["id"] in ("osm_overpass", "open_elevation"):
                configured = 1
                health = "UNKNOWN"

            conn.execute(
                """
                INSERT OR IGNORE INTO data_sources
                    (id, name, category, official_status, base_url, docs_url, access_model,
                     is_enabled, requires_credentials, credentials_configured, health_status,
                     attribution_text, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    src["id"],
                    src["name"],
                    src["category"],
                    src["official_status"],
                    src["base_url"],
                    src["docs_url"],
                    src["access_model"],
                    src["requires_credentials"],
                    configured,
                    health,
                    src["attribution_text"],
                    src["notes"],
                    now_iso,
                    now_iso,
                ),
            )
            # Keep credentials_configured accurate with current .env on startup
            if src["id"] in ("imd", "nasa_earthdata", "gemini"):
                conn.execute(
                    "UPDATE data_sources SET credentials_configured = ?, updated_at = ? WHERE id = ?",
                    (configured, now_iso, src["id"]),
                )

        # Districts (12 HP districts)
        for d in DISTRICTS_SEED:
            boundary = {"type": "Polygon", "coordinates": [d["polygon"]]}
            conn.execute(
                """
                INSERT OR IGNORE INTO districts
                    (id, name, code, hq_town, division, area_sq_km, population_2011,
                     elevation_min_m, elevation_max_m, mean_slope_deg, deoc_phone,
                     deoc_toll_free, susceptibility_notes, centroid_lat, centroid_lon,
                     boundary_geojson, boundary_source, data_provenance, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '1077', ?, ?, ?, ?, 'DEMO_APPROXIMATE', 'DEMO', ?, ?)
                """,
                (
                    d["id"], d["name"], d["code"], d["hq_town"], d["division"],
                    d["area_sq_km"], d["population_2011"], d["elevation_min_m"],
                    d["elevation_max_m"], d["mean_slope_deg"], d["deoc_phone"],
                    d["susceptibility_notes"], d["centroid_lat"], d["centroid_lon"],
                    json.dumps(boundary), now_iso, now_iso,
                ),
            )

        # Road segments (10 NH corridor segments)
        for s in ROAD_SEGMENTS_SEED:
            geom = {"type": "LineString", "coordinates": s["coords"]}
            conn.execute(
                """
                INSERT OR IGNORE INTO road_segments
                    (id, highway_code, legacy_code, segment_name, from_town, to_town,
                     district_ids_json, length_km, elevation_range_m, key_passes_tunnels,
                     terrain_susceptibility, authority, geom_geojson, geometry_source,
                     is_demo, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DEMO_CORRIDOR_APPROX', 1, ?, ?)
                """,
                (
                    s["id"], s["highway_code"], s["legacy_code"], s["segment_name"],
                    s["from_town"], s["to_town"], json.dumps(s["district_ids"]),
                    s["length_km"], s["elevation_range_m"], s["key_passes_tunnels"],
                    s["terrain_susceptibility"], s["authority"], json.dumps(geom),
                    now_iso, now_iso,
                ),
            )

        # Demo user accounts (clearly labelled demo credentials documented in README & Auth UI)
        demo_users = [
            ("user-demo-admin", "admin@himshield.demo", "Dr. Aarav Sharma (Demo Admin)", "admin", "HimShield Command (Demo)", "HimShield@2026"),
            ("user-demo-mod", "moderator@himshield.demo", "Meera Thakur (Demo Moderator)", "moderator", "District Review Desk (Demo)", "Moderate@2026"),
            ("user-demo-analyst", "analyst@himshield.demo", "Rohan Verma (Demo Analyst)", "analyst", "Geospatial Lab (Demo)", "Analyst@2026"),
            ("user-demo-citizen", "citizen@himshield.demo", "Ananya Katoch (Demo Citizen)", "citizen", "Traveller / NIT Hamirpur", "Citizen@2026"),
        ]
        existing_users = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        if existing_users == 0:
            for uid, email, name, role, org, pw in demo_users:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO users
                        (id, email, full_name, password_hash, role, organization, is_active, is_demo, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (uid, email, name, hash_password(pw), role, org, now_iso, now_iso),
                )

        # Terrain polygons (DEMO)
        for tl in build_demo_terrain_polygons(now_iso):
            conn.execute(
                """
                INSERT OR IGNORE INTO terrain_layers
                    (id, layer_key, name, layer_type, district_id, source_id,
                     susceptibility_class, wms_url, geom_geojson, properties_json,
                     provenance, is_demo, valid_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tl["id"], tl["layer_key"], tl["name"], tl["layer_type"],
                    tl["district_id"], tl["source_id"], tl["susceptibility_class"],
                    tl["wms_url"], json.dumps(tl["geom_geojson"]),
                    json.dumps(tl["properties"]), tl["provenance"], tl["is_demo"],
                    tl["valid_at"], now_iso,
                ),
            )

        # Historical landslide inventory (DEMO reference points)
        for item in build_demo_landslide_inventory():
            conn.execute(
                """
                INSERT OR IGNORE INTO landslide_inventory
                    (id, catalog_code, district_id, road_segment_id, source_id,
                     event_date, year, landslide_type, trigger_factor, severity,
                     location_name, elevation_m, slope_deg, geology_notes, lat, lon,
                     provenance, is_demo, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"], item["catalog_code"], item["district_id"], item["road_segment_id"],
                    item["source_id"], item["event_date"], item["year"], item["landslide_type"],
                    item["trigger_factor"], item["severity"], item["location_name"],
                    item["elevation_m"], item["slope_deg"], item["geology_notes"],
                    item["lat"], item["lon"], item["provenance"], item["is_demo"], now_iso,
                ),
            )

        # Weather & 30d rainfall (DEMO)
        obs_count = conn.execute("SELECT COUNT(*) AS c FROM weather_observations WHERE is_demo = 1").fetchone()["c"]
        if obs_count == 0:
            observations, rainfall_records = build_demo_weather_and_rainfall(now)
            for obs in observations:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO weather_observations
                        (id, district_id, source_id, station_name, observed_at,
                         temperature_c, humidity_pct, wind_speed_kmh, precipitation_mm_1h,
                         precipitation_mm_24h, pressure_hpa, weather_condition, lat, lon,
                         raw_payload_json, provenance, is_demo, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        obs["id"], obs["district_id"], obs["source_id"], obs["station_name"],
                        obs["observed_at"], obs["temperature_c"], obs["humidity_pct"],
                        obs["wind_speed_kmh"], obs["precipitation_mm_1h"], obs["precipitation_mm_24h"],
                        obs["pressure_hpa"], obs["weather_condition"], obs["lat"], obs["lon"],
                        obs["raw_payload_json"], obs["provenance"], obs["is_demo"], obs["created_at"],
                    ),
                )
            for rf in rainfall_records:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO rainfall_records
                        (id, district_id, source_id, record_date, record_type, rainfall_mm,
                         normal_rainfall_mm, departure_pct, antecedent_3d_mm, antecedent_7d_mm,
                         provenance, is_demo, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rf["id"], rf["district_id"], rf["source_id"], rf["record_date"],
                        rf["record_type"], rf["rainfall_mm"], rf["normal_rainfall_mm"],
                        rf["departure_pct"], rf["antecedent_3d_mm"], rf["antecedent_7d_mm"],
                        rf["provenance"], rf["is_demo"], rf["created_at"],
                    ),
                )

        # Warnings (DEMO)
        for w in build_demo_warnings(now):
            conn.execute(
                """
                INSERT OR IGNORE INTO official_warnings
                    (id, external_ref, district_id, source_id, warning_type, severity_color,
                     headline, description, recommended_action, valid_from, valid_until,
                     issued_at, provenance, is_demo, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    w["id"], w["external_ref"], w["district_id"], w["source_id"],
                    w["warning_type"], w["severity_color"], w["headline"], w["description"],
                    w["recommended_action"], w["valid_from"], w["valid_until"],
                    w["issued_at"], w["provenance"], w["is_demo"], w["is_active"], w["created_at"],
                ),
            )

        # Road statuses (DEMO)
        for rs in build_demo_road_status(now):
            conn.execute(
                """
                INSERT OR IGNORE INTO road_status
                    (id, road_segment_id, source_id, status, summary, official_notice_ref,
                     valid_from, valid_until, provenance, is_demo, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rs["id"], rs["road_segment_id"], rs["source_id"], rs["status"],
                    rs["summary"], rs["official_notice_ref"], rs["valid_from"],
                    rs["valid_until"], rs["provenance"], rs["is_demo"], rs["updated_at"],
                ),
            )

        # Sample community incidents (DEMO)
        for inc in build_demo_incidents(now):
            conn.execute(
                """
                INSERT OR IGNORE INTO incidents
                    (id, reporter_id, district_id, road_segment_id, category, severity,
                     title, description, location_label, lat, lon, observed_at,
                     contact_preference, reporter_contact, verification_status, source_type,
                     moderator_id, moderation_notes, moderated_at, is_demo, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inc["id"], inc["reporter_id"], inc["district_id"], inc["road_segment_id"],
                    inc["category"], inc["severity"], inc["title"], inc["description"],
                    inc["location_label"], inc["lat"], inc["lon"], inc["observed_at"],
                    inc["contact_preference"], inc["reporter_contact"], inc["verification_status"],
                    inc["source_type"], inc["moderator_id"], inc["moderation_notes"],
                    inc["moderated_at"], inc["is_demo"], inc["created_at"], inc["updated_at"],
                ),
            )

        # Alert rules
        if conn.execute("SELECT COUNT(*) AS c FROM alert_rules").fetchone()["c"] == 0:
            rules = [
                ("rule-imd-relay", "Official IMD Red/Orange Warning Relay", "official_warning_passthrough",
                 {"severity_color": ["RED", "ORANGE"]}, "CRITICAL", 1, 1),
                ("rule-model-advisory", "Model Index VERY HIGH Advisory (Non-Official)", "model_risk_category",
                 {"risk_category": ["VERY HIGH"], "label_official": False}, "HIGH", 1, 0),
                ("rule-stale-source", "Data Provider Stale/Unavailable Alert", "stale_data_source",
                 {"max_age_minutes": 180}, "INFO", 1, 0),
                ("rule-inc-verified", "Newly Verified Incident Broadcast", "incident_verification",
                 {"verification_status": ["verified"]}, "MODERATE", 1, 0),
            ]
            for rid, name, rtype, cond, sev, enabled, email_n in rules:
                conn.execute(
                    """
                    INSERT INTO alert_rules
                        (id, name, rule_type, condition_json, severity_output, is_enabled, email_notify, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (rid, name, rtype, json.dumps(cond), sev, enabled, email_n, now_iso, now_iso),
                )

        # Notifications seed (clearly distinguishing DEMO vs model estimate vs system!)
        if conn.execute("SELECT COUNT(*) AS c FROM notifications").fetchone()["c"] == 0:
            seed_notifs = [
                ("notif-demo-1", "official_warning", "HIGH",
                 "[DEMO] Simulated Orange Rainfall Warning — Mandi & Kullu",
                 "DEMO RECORD: Illustrates how official IMD warnings appear when api.imd.gov.in access is connected. Not a live government alert.",
                 "Mandi, Kullu", "mandi", "nh3-mandi-manali", "HimShield Demo Simulator", "demo", 0, 1),
                ("notif-demo-2", "verified_road_closure", "HIGH",
                 "[DEMO] Simulated Closure — NH-305 Jalori Pass",
                 "DEMO RECORD: Sample road closure notification demonstrating corridor status tracking.",
                 "NH-305, Kullu", "kullu", "nh305-aut-sainj", "HimShield Demo Simulator", "demo", 0, 1),
                ("notif-demo-3", "elevated_model_risk", "HIGH",
                 "Model Index Notice: Elevated Terrain + Rainfall Score — Kinnaur",
                 "NON-OFFICIAL MODEL ESTIMATE: Relative baseline hazard index is elevated (NOT a calibrated probability or government warning).",
                 "Kinnaur / NH-5", "kinnaur", "nh5-shimla-reckongpeo", "HimShield Baseline Index", "model_estimate", 0, 1),
                ("notif-sys-1", "data_availability_change", "INFO",
                 "Official IMD API Not Configured — Running Graceful Fallback",
                 "IMD_API_KEY/JWT & static IP whitelist not configured on api.imd.gov.in. Public Open-Meteo supplementary feed & clearly labelled DEMO records remain available.",
                 "Statewide", None, None, "HimShield Sync Monitor", "system", 0, 0),
                ("notif-demo-4", "new_incident", "MODERATE",
                 "[DEMO] Unverified Community Report Pending Review — Solan",
                 "Citizen report near Chakki Mod NH-5 is marked UNVERIFIED pending moderator review.",
                 "NH-5, Solan", "solan", "nh5-parwanoo-shimla", "Community Submission (DEMO)", "unverified", 0, 1),
            ]
            for nid, cat, sev, title, msg, loc, did, seg, src_name, vstat, is_off, is_demo in seed_notifs:
                conn.execute(
                    """
                    INSERT INTO notifications
                        (id, alert_category, severity, title, message, location_label,
                         district_id, road_segment_id, source_name, verification_status,
                         valid_from, is_official, is_demo, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (nid, cat, sev, title, msg, loc, did, seg, src_name, vstat, now_iso, is_off, is_demo, now_iso),
                )


def list_districts() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM districts ORDER BY name ASC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["boundary_geojson"] = json_loads_safe(d.get("boundary_geojson"))
        out.append(d)
    return out


def get_district(district_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM districts WHERE id = ?", (district_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["boundary_geojson"] = json_loads_safe(d.get("boundary_geojson"))
    return d


def list_road_segments() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM road_segments ORDER BY highway_code ASC, segment_name ASC").fetchall()
    out = []
    for r in rows:
        s = dict(r)
        s["district_ids"] = json_loads_safe(s.pop("district_ids_json"), [])
        s["geom_geojson"] = json_loads_safe(s.get("geom_geojson"))
        out.append(s)
    return out


def get_road_segment(segment_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM road_segments WHERE id = ?", (segment_id,)).fetchone()
    if not row:
        return None
    s = dict(row)
    s["district_ids"] = json_loads_safe(s.pop("district_ids_json"), [])
    s["geom_geojson"] = json_loads_safe(s.get("geom_geojson"))
    return s


def infer_nearest_district(lat: float, lon: float) -> Optional[str]:
    districts = list_districts()
    if not districts:
        return None
    best = min(districts, key=lambda d: haversine_km(lat, lon, d["centroid_lat"], d["centroid_lon"]))
    return best["id"]


def list_data_sources() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM data_sources ORDER BY official_status ASC, name ASC").fetchall()
    return [dict(r) for r in rows]


def new_id(prefix: str = "id") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"
