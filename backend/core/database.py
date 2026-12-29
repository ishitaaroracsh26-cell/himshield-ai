"""Database layer supporting zero-config SQLite fallback locally and
documented PostgreSQL + PostGIS migrations for production/Supabase deployments.

All 16 required HimShield AI tables (+ alert_rules & app_settings) are created
and indexed consistently so every API route operates end-to-end immediately.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from backend.core.config import get_settings


_lock = threading.RLock()


SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    email           TEXT UNIQUE NOT NULL,
    full_name       TEXT NOT NULL,
    password_hash   TEXT,
    role            TEXT NOT NULL DEFAULT 'citizen'
                    CHECK (role IN ('citizen', 'moderator', 'analyst', 'admin')),
    organization    TEXT,
    phone           TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1,
    is_demo         INTEGER NOT NULL DEFAULT 0,
    last_login_at   TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS districts (
    id                      TEXT PRIMARY KEY,
    name                    TEXT NOT NULL UNIQUE,
    code                    TEXT UNIQUE NOT NULL,
    hq_town                 TEXT NOT NULL,
    division                TEXT NOT NULL,
    area_sq_km              REAL,
    population_2011         INTEGER,
    elevation_min_m         INTEGER,
    elevation_max_m         INTEGER,
    mean_slope_deg          REAL,
    deoc_phone              TEXT NOT NULL,
    deoc_toll_free          TEXT NOT NULL DEFAULT '1077',
    susceptibility_notes    TEXT,
    centroid_lat            REAL NOT NULL,
    centroid_lon            REAL NOT NULL,
    boundary_geojson        TEXT,
    boundary_source         TEXT NOT NULL DEFAULT 'DEMO_APPROXIMATE',
    data_provenance         TEXT NOT NULL DEFAULT 'DEMO',
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS road_segments (
    id                      TEXT PRIMARY KEY,
    highway_code            TEXT NOT NULL,
    legacy_code             TEXT,
    segment_name            TEXT NOT NULL,
    from_town               TEXT NOT NULL,
    to_town                 TEXT NOT NULL,
    district_ids_json       TEXT NOT NULL,
    length_km               REAL NOT NULL,
    elevation_range_m       TEXT,
    key_passes_tunnels      TEXT,
    terrain_susceptibility  TEXT NOT NULL DEFAULT 'UNKNOWN',
    authority               TEXT NOT NULL,
    geom_geojson            TEXT NOT NULL,
    geometry_source         TEXT NOT NULL DEFAULT 'DEMO_CORRIDOR_APPROX',
    is_demo                 INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS data_sources (
    id                      TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    category                TEXT NOT NULL,
    official_status         TEXT NOT NULL,
    base_url                TEXT,
    docs_url                TEXT,
    access_model            TEXT NOT NULL,
    is_enabled              INTEGER NOT NULL DEFAULT 1,
    requires_credentials    INTEGER NOT NULL DEFAULT 0,
    credentials_configured  INTEGER NOT NULL DEFAULT 0,
    health_status           TEXT NOT NULL DEFAULT 'UNKNOWN',
    last_sync_at            TEXT,
    last_success_at         TEXT,
    last_error              TEXT,
    attribution_text        TEXT NOT NULL,
    notes                   TEXT,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weather_observations (
    id                      TEXT PRIMARY KEY,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    station_name            TEXT,
    observed_at             TEXT NOT NULL,
    temperature_c           REAL,
    humidity_pct            REAL,
    wind_speed_kmh          REAL,
    precipitation_mm_1h     REAL,
    precipitation_mm_24h    REAL,
    pressure_hpa            REAL,
    weather_condition       TEXT,
    lat                     REAL,
    lon                     REAL,
    raw_payload_json        TEXT,
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_weather_obs_dist ON weather_observations(district_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS rainfall_records (
    id                      TEXT PRIMARY KEY,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    record_date             TEXT NOT NULL,
    record_type             TEXT NOT NULL CHECK (record_type IN ('observed', 'forecast')),
    rainfall_mm             REAL NOT NULL CHECK (rainfall_mm >= 0),
    normal_rainfall_mm      REAL,
    departure_pct           REAL,
    antecedent_3d_mm        REAL,
    antecedent_7d_mm        REAL,
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    created_at              TEXT NOT NULL,
    UNIQUE(district_id, source_id, record_date, record_type, is_demo)
);
CREATE INDEX IF NOT EXISTS idx_rainfall_dist_date ON rainfall_records(district_id, record_date DESC);

CREATE TABLE IF NOT EXISTS official_warnings (
    id                      TEXT PRIMARY KEY,
    external_ref            TEXT,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    warning_type            TEXT NOT NULL,
    severity_color          TEXT NOT NULL CHECK (severity_color IN ('GREEN', 'YELLOW', 'ORANGE', 'RED')),
    headline                TEXT NOT NULL,
    description             TEXT NOT NULL,
    recommended_action      TEXT,
    valid_from              TEXT NOT NULL,
    valid_until             TEXT NOT NULL,
    issued_at               TEXT NOT NULL,
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    is_active               INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_warnings_dist ON official_warnings(district_id, is_active);

CREATE TABLE IF NOT EXISTS landslide_inventory (
    id                      TEXT PRIMARY KEY,
    catalog_code            TEXT UNIQUE,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    event_date              TEXT,
    year                    INTEGER,
    landslide_type          TEXT NOT NULL,
    trigger_factor          TEXT,
    severity                TEXT NOT NULL,
    location_name           TEXT NOT NULL,
    elevation_m             INTEGER,
    slope_deg               REAL,
    geology_notes           TEXT,
    lat                     REAL NOT NULL,
    lon                     REAL NOT NULL,
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_inventory_dist ON landslide_inventory(district_id);

CREATE TABLE IF NOT EXISTS terrain_layers (
    id                      TEXT PRIMARY KEY,
    layer_key               TEXT NOT NULL,
    name                    TEXT NOT NULL,
    layer_type              TEXT NOT NULL,
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    susceptibility_class    TEXT,
    wms_url                 TEXT,
    geom_geojson            TEXT,
    properties_json         TEXT DEFAULT '{}',
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 1,
    valid_at                TEXT NOT NULL,
    created_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS risk_assessments (
    id                      TEXT PRIMARY KEY,
    target_type             TEXT NOT NULL CHECK (target_type IN ('district', 'road_segment')),
    target_id               TEXT NOT NULL,
    model_version           TEXT NOT NULL,
    risk_category           TEXT NOT NULL CHECK (risk_category IN ('LOW', 'MODERATE', 'HIGH', 'VERY HIGH', 'UNKNOWN')),
    risk_score              REAL,
    is_probability          INTEGER NOT NULL DEFAULT 0,
    threshold_calibrated    INTEGER NOT NULL DEFAULT 0,
    data_completeness_pct   REAL NOT NULL,
    uncertainty_level       TEXT NOT NULL,
    contributing_factors_json TEXT NOT NULL DEFAULT '[]',
    source_provenance_json  TEXT NOT NULL DEFAULT '[]',
    explanation             TEXT NOT NULL,
    includes_demo_data      INTEGER NOT NULL DEFAULT 0,
    assessed_at             TEXT NOT NULL,
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_risk_target ON risk_assessments(target_type, target_id, assessed_at DESC);

CREATE TABLE IF NOT EXISTS incidents (
    id                      TEXT PRIMARY KEY,
    reporter_id             TEXT REFERENCES users(id) ON DELETE SET NULL,
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    category                TEXT NOT NULL,
    severity                TEXT NOT NULL DEFAULT 'MODERATE',
    title                   TEXT NOT NULL,
    description             TEXT NOT NULL,
    location_label          TEXT,
    lat                     REAL NOT NULL,
    lon                     REAL NOT NULL,
    observed_at             TEXT NOT NULL,
    contact_preference      TEXT NOT NULL DEFAULT 'none',
    reporter_contact        TEXT,
    verification_status     TEXT NOT NULL DEFAULT 'pending'
                            CHECK (verification_status IN ('pending', 'verified', 'rejected', 'resolved')),
    source_type             TEXT NOT NULL DEFAULT 'community',
    moderator_id            TEXT REFERENCES users(id) ON DELETE SET NULL,
    moderation_notes        TEXT,
    moderated_at            TEXT,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(verification_status, observed_at DESC);

CREATE TABLE IF NOT EXISTS incident_media (
    id                      TEXT PRIMARY KEY,
    incident_id             TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    storage_key             TEXT NOT NULL,
    file_name               TEXT NOT NULL,
    mime_type               TEXT NOT NULL,
    size_bytes              INTEGER NOT NULL,
    uploaded_by             TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS road_status (
    id                      TEXT PRIMARY KEY,
    road_segment_id         TEXT NOT NULL REFERENCES road_segments(id) ON DELETE CASCADE,
    source_id               TEXT REFERENCES data_sources(id),
    status                  TEXT NOT NULL CHECK (status IN ('OPEN', 'RESTRICTED', 'CLOSED', 'UNKNOWN')),
    summary                 TEXT NOT NULL,
    official_notice_ref     TEXT,
    valid_from              TEXT NOT NULL,
    valid_until             TEXT,
    provenance              TEXT NOT NULL,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    updated_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_road_status_seg ON road_status(road_segment_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS notifications (
    id                      TEXT PRIMARY KEY,
    alert_category          TEXT NOT NULL,
    severity                TEXT NOT NULL,
    title                   TEXT NOT NULL,
    message                 TEXT NOT NULL,
    location_label          TEXT,
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    source_name             TEXT NOT NULL,
    verification_status     TEXT NOT NULL,
    valid_from              TEXT NOT NULL,
    valid_until             TEXT,
    is_official             INTEGER NOT NULL DEFAULT 0,
    is_demo                 INTEGER NOT NULL DEFAULT 0,
    metadata_json           TEXT DEFAULT '{}',
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notif_created ON notifications(created_at DESC);

CREATE TABLE IF NOT EXISTS api_sync_logs (
    id                      TEXT PRIMARY KEY,
    source_id               TEXT NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    status                  TEXT NOT NULL,
    records_ingested        INTEGER NOT NULL DEFAULT 0,
    duration_ms             INTEGER,
    http_status             INTEGER,
    error_message           TEXT,
    triggered_by            TEXT NOT NULL DEFAULT 'system',
    started_at              TEXT NOT NULL,
    finished_at             TEXT
);
CREATE INDEX IF NOT EXISTS idx_sync_source ON api_sync_logs(source_id, started_at DESC);

CREATE TABLE IF NOT EXISTS audit_logs (
    id                      TEXT PRIMARY KEY,
    actor_id                TEXT REFERENCES users(id) ON DELETE SET NULL,
    actor_email             TEXT,
    actor_role              TEXT,
    action                  TEXT NOT NULL,
    entity_type             TEXT NOT NULL,
    entity_id               TEXT,
    details_json            TEXT DEFAULT '{}',
    ip_address              TEXT,
    created_at              TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS alert_rules (
    id                      TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    rule_type               TEXT NOT NULL,
    condition_json          TEXT NOT NULL,
    severity_output         TEXT NOT NULL,
    is_enabled              INTEGER NOT NULL DEFAULT 1,
    email_notify            INTEGER NOT NULL DEFAULT 0,
    updated_by              TEXT REFERENCES users(id) ON DELETE SET NULL,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key                     TEXT PRIMARY KEY,
    value_json              TEXT NOT NULL,
    updated_by              TEXT REFERENCES users(id) ON DELETE SET NULL,
    updated_at              TEXT NOT NULL
);
"""


def get_db_path() -> str:
    settings = get_settings()
    path = Path(settings.sqlite_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def init_db() -> None:
    with _lock:
        conn = sqlite3.connect(get_db_path(), timeout=30.0)
        try:
            conn.executescript(SQLITE_SCHEMA)
            conn.commit()
        finally:
            conn.close()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    with _lock:
        conn = sqlite3.connect(get_db_path(), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def json_loads_safe(raw: str | None, fallback: Any = None) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return fallback
