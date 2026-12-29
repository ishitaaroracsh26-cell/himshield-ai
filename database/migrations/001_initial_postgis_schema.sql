-- =============================================================================
-- HIMSHIELD AI — Migration 001: Initial PostgreSQL + PostGIS Schema
-- Target: PostgreSQL 15+ with PostGIS 3.3+ (also compatible with Supabase)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------------
-- Helper trigger to keep updated_at fresh
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ---------------------------------------------------------------------------
-- 1. users (mirrors Supabase auth.users id when Supabase Auth is enabled)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           TEXT UNIQUE NOT NULL,
    full_name       TEXT NOT NULL,
    password_hash   TEXT,                          -- NULL when delegated to Supabase Auth
    role            TEXT NOT NULL DEFAULT 'citizen'
                    CHECK (role IN ('citizen', 'moderator', 'analyst', 'admin')),
    organization    TEXT,
    phone           TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo         BOOLEAN NOT NULL DEFAULT FALSE,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------
-- 2. districts (12 districts of Himachal Pradesh)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS districts (
    id                      TEXT PRIMARY KEY,       -- slug e.g. 'shimla', 'lahaul-spiti'
    name                    TEXT NOT NULL UNIQUE,
    code                    TEXT UNIQUE NOT NULL,   -- e.g. 'HP-SHM'
    hq_town                 TEXT NOT NULL,
    division                TEXT NOT NULL,
    area_sq_km              NUMERIC(10, 2),
    population_2011         INTEGER,
    elevation_min_m         INTEGER,
    elevation_max_m         INTEGER,
    mean_slope_deg          NUMERIC(5, 2),
    deoc_phone              TEXT NOT NULL,
    deoc_toll_free          TEXT NOT NULL DEFAULT '1077',
    susceptibility_notes    TEXT,
    centroid                GEOGRAPHY(POINT, 4326) NOT NULL,
    boundary                GEOMETRY(MULTIPOLYGON, 4326),
    boundary_source         TEXT NOT NULL DEFAULT 'DEMO_APPROXIMATE',
    data_provenance         TEXT NOT NULL DEFAULT 'DEMO'
                            CHECK (data_provenance IN ('OFFICIAL', 'OBSERVED', 'SUPPLEMENTARY', 'MODEL_ESTIMATE', 'DEMO')),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_districts_centroid_gist ON districts USING GIST (centroid);
CREATE INDEX IF NOT EXISTS idx_districts_boundary_gist ON districts USING GIST (boundary);

CREATE TRIGGER trg_districts_updated_at
    BEFORE UPDATE ON districts FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------
-- 3. road_segments (Major NH corridors in Himachal Pradesh)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS road_segments (
    id                      TEXT PRIMARY KEY,       -- e.g. 'nh3-mandi-manali'
    highway_code            TEXT NOT NULL,          -- e.g. 'NH-3'
    legacy_code             TEXT,                   -- e.g. 'old NH-21'
    segment_name            TEXT NOT NULL,
    from_town               TEXT NOT NULL,
    to_town                 TEXT NOT NULL,
    district_ids            TEXT[] NOT NULL,
    length_km               NUMERIC(8, 2) NOT NULL,
    elevation_range_m       TEXT,
    key_passes_tunnels      TEXT,
    terrain_susceptibility  TEXT NOT NULL DEFAULT 'UNKNOWN'
                            CHECK (terrain_susceptibility IN ('LOW', 'MODERATE', 'HIGH', 'VERY HIGH', 'UNKNOWN')),
    authority               TEXT NOT NULL,          -- e.g. 'NHAI / HP PWD / BRO'
    geom                    GEOMETRY(LINESTRING, 4326) NOT NULL,
    geometry_source         TEXT NOT NULL DEFAULT 'DEMO_CORRIDOR_APPROX',
    is_demo                 BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_road_segments_highway ON road_segments (highway_code);
CREATE INDEX IF NOT EXISTS idx_road_segments_geom_gist ON road_segments USING GIST (geom);

CREATE TRIGGER trg_road_segments_updated_at
    BEFORE UPDATE ON road_segments FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------
-- 4. data_sources (External & internal providers registry)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS data_sources (
    id                      TEXT PRIMARY KEY,       -- 'imd', 'open_meteo', 'gsi', 'nrsc_bhuvan', ...
    name                    TEXT NOT NULL,
    category                TEXT NOT NULL
                            CHECK (category IN ('weather', 'hazard_inventory', 'disaster_mgmt', 'geospatial', 'elevation', 'ai', 'satellite', 'internal')),
    official_status         TEXT NOT NULL
                            CHECK (official_status IN ('OFFICIAL_GOV', 'PUBLIC_OPEN', 'RESEARCH_GATED', 'INTERNAL_MODEL', 'DEMO_SIMULATED')),
    base_url                TEXT,
    docs_url                TEXT,
    access_model            TEXT NOT NULL,          -- e.g. 'api_key_and_ip_whitelist', 'public_no_key', 'portal_only'
    is_enabled              BOOLEAN NOT NULL DEFAULT TRUE,
    requires_credentials    BOOLEAN NOT NULL DEFAULT FALSE,
    credentials_configured  BOOLEAN NOT NULL DEFAULT FALSE,
    health_status           TEXT NOT NULL DEFAULT 'UNKNOWN'
                            CHECK (health_status IN ('HEALTHY', 'DEGRADED', 'UNAVAILABLE', 'NOT_CONFIGURED', 'DEMO_ONLY', 'UNKNOWN')),
    last_sync_at            TIMESTAMPTZ,
    last_success_at         TIMESTAMPTZ,
    last_error              TEXT,
    attribution_text        TEXT NOT NULL,
    notes                   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_data_sources_updated_at
    BEFORE UPDATE ON data_sources FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------
-- 5. weather_observations (Normalized observations from IMD / Open-Meteo / DEMO)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS weather_observations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    station_name            TEXT,
    observed_at             TIMESTAMPTZ NOT NULL,
    temperature_c           NUMERIC(5, 2),
    humidity_pct            NUMERIC(5, 2),
    wind_speed_kmh          NUMERIC(6, 2),
    precipitation_mm_1h     NUMERIC(7, 2),
    precipitation_mm_24h    NUMERIC(7, 2),
    pressure_hpa            NUMERIC(7, 2),
    weather_condition       TEXT,
    location                GEOGRAPHY(POINT, 4326),
    raw_payload             JSONB,
    provenance              TEXT NOT NULL
                            CHECK (provenance IN ('OFFICIAL', 'OBSERVED', 'SUPPLEMENTARY', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_weather_obs_district_time ON weather_observations (district_id, observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_weather_obs_location_gist ON weather_observations USING GIST (location);

-- ---------------------------------------------------------------------------
-- 6. rainfall_records (Daily / forecast rainfall series for trends & antecedent rain)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rainfall_records (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    record_date             DATE NOT NULL,
    record_type             TEXT NOT NULL CHECK (record_type IN ('observed', 'forecast')),
    rainfall_mm             NUMERIC(8, 2) NOT NULL CHECK (rainfall_mm >= 0),
    normal_rainfall_mm      NUMERIC(8, 2),
    departure_pct           NUMERIC(7, 2),
    antecedent_3d_mm        NUMERIC(8, 2),
    antecedent_7d_mm        NUMERIC(8, 2),
    provenance              TEXT NOT NULL
                            CHECK (provenance IN ('OFFICIAL', 'OBSERVED', 'SUPPLEMENTARY', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (district_id, source_id, record_date, record_type, is_demo)
);

CREATE INDEX IF NOT EXISTS idx_rainfall_district_date ON rainfall_records (district_id, record_date DESC);

-- ---------------------------------------------------------------------------
-- 7. official_warnings (District weather warnings from IMD — or clearly labelled DEMO)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS official_warnings (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_ref            TEXT,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    warning_type            TEXT NOT NULL,          -- e.g. 'Heavy Rainfall', 'Thunderstorm', 'Snowfall'
    severity_color          TEXT NOT NULL CHECK (severity_color IN ('GREEN', 'YELLOW', 'ORANGE', 'RED')),
    headline                TEXT NOT NULL,
    description             TEXT NOT NULL,
    recommended_action      TEXT,
    valid_from              TIMESTAMPTZ NOT NULL,
    valid_until             TIMESTAMPTZ NOT NULL,
    issued_at               TIMESTAMPTZ NOT NULL,
    provenance              TEXT NOT NULL CHECK (provenance IN ('OFFICIAL', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_warnings_district_active ON official_warnings (district_id, is_active, valid_until DESC);

-- ---------------------------------------------------------------------------
-- 8. landslide_inventory (Historical landslide locations — GSI/NRSC/DEMO)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS landslide_inventory (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    catalog_code            TEXT UNIQUE,
    district_id             TEXT NOT NULL REFERENCES districts(id) ON DELETE CASCADE,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    event_date              DATE,
    year                    INTEGER,
    landslide_type          TEXT NOT NULL,          -- e.g. 'Debris slide', 'Rockfall', 'Subsidence', 'Slump'
    trigger_factor          TEXT,                   -- e.g. 'Heavy rainfall', 'Slope cutting', 'Freeze-thaw'
    severity                TEXT NOT NULL CHECK (severity IN ('LOW', 'MODERATE', 'HIGH', 'MAJOR', 'UNKNOWN')),
    location_name           TEXT NOT NULL,
    elevation_m             INTEGER,
    slope_deg               NUMERIC(5, 2),
    geology_notes           TEXT,
    location                GEOGRAPHY(POINT, 4326) NOT NULL,
    provenance              TEXT NOT NULL CHECK (provenance IN ('OFFICIAL', 'OBSERVED', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_landslide_inv_district ON landslide_inventory (district_id);
CREATE INDEX IF NOT EXISTS idx_landslide_inv_geom_gist ON landslide_inventory USING GIST (location);

-- ---------------------------------------------------------------------------
-- 9. terrain_layers (Susceptibility & hazard polygons / reference WMS layers)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS terrain_layers (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    layer_key               TEXT NOT NULL,
    name                    TEXT NOT NULL,
    layer_type              TEXT NOT NULL CHECK (layer_type IN ('susceptibility_polygon', 'rainfall_zone', 'wms_reference')),
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    source_id               TEXT NOT NULL REFERENCES data_sources(id),
    susceptibility_class    TEXT CHECK (susceptibility_class IN ('LOW', 'MODERATE', 'HIGH', 'VERY HIGH', 'UNKNOWN')),
    wms_url                 TEXT,
    geom                    GEOMETRY(GEOMETRY, 4326),
    properties              JSONB DEFAULT '{}'::jsonb,
    provenance              TEXT NOT NULL CHECK (provenance IN ('OFFICIAL', 'SUPPLEMENTARY', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT TRUE,
    valid_at                TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_terrain_layers_type ON terrain_layers (layer_type);
CREATE INDEX IF NOT EXISTS idx_terrain_layers_geom_gist ON terrain_layers USING GIST (geom);

-- ---------------------------------------------------------------------------
-- 10. risk_assessments (Explainable baseline model outputs — NOT probabilities)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS risk_assessments (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    target_type             TEXT NOT NULL CHECK (target_type IN ('district', 'road_segment')),
    target_id               TEXT NOT NULL,
    model_version           TEXT NOT NULL,
    risk_category           TEXT NOT NULL CHECK (risk_category IN ('LOW', 'MODERATE', 'HIGH', 'VERY HIGH', 'UNKNOWN')),
    risk_score              NUMERIC(5, 2) CHECK (risk_score IS NULL OR (risk_score >= 0 AND risk_score <= 100)),
    is_probability          BOOLEAN NOT NULL DEFAULT FALSE,  -- Always FALSE unless formally calibrated!
    threshold_calibrated    BOOLEAN NOT NULL DEFAULT FALSE,
    data_completeness_pct   NUMERIC(5, 2) NOT NULL CHECK (data_completeness_pct >= 0 AND data_completeness_pct <= 100),
    uncertainty_level       TEXT NOT NULL CHECK (uncertainty_level IN ('LOW', 'MODERATE', 'HIGH', 'VERY HIGH')),
    contributing_factors    JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_provenance       JSONB NOT NULL DEFAULT '[]'::jsonb,
    explanation             TEXT NOT NULL,
    includes_demo_data      BOOLEAN NOT NULL DEFAULT FALSE,
    assessed_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_risk_target_time ON risk_assessments (target_type, target_id, assessed_at DESC);

-- ---------------------------------------------------------------------------
-- 11. incidents (Community & official reported incidents with moderation workflow)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS incidents (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_id             UUID REFERENCES users(id) ON DELETE SET NULL,
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    category                TEXT NOT NULL CHECK (category IN (
                                'landslide', 'road_blockage', 'rockfall', 'flooding', 'heavy_rainfall', 'road_damage'
                            )),
    severity                TEXT NOT NULL DEFAULT 'MODERATE'
                            CHECK (severity IN ('LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    title                   TEXT NOT NULL,
    description             TEXT NOT NULL,
    location_label          TEXT,
    location                GEOGRAPHY(POINT, 4326) NOT NULL,
    observed_at             TIMESTAMPTZ NOT NULL,
    contact_preference      TEXT NOT NULL DEFAULT 'none'
                            CHECK (contact_preference IN ('none', 'email', 'phone')),
    reporter_contact        TEXT,
    verification_status     TEXT NOT NULL DEFAULT 'pending'
                            CHECK (verification_status IN ('pending', 'verified', 'rejected', 'resolved')),
    source_type             TEXT NOT NULL DEFAULT 'community'
                            CHECK (source_type IN ('community', 'official_authority', 'demo_seed')),
    moderator_id            UUID REFERENCES users(id) ON DELETE SET NULL,
    moderation_notes        TEXT,
    moderated_at            TIMESTAMPTZ,
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_incidents_status_time ON incidents (verification_status, observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_incidents_district ON incidents (district_id);
CREATE INDEX IF NOT EXISTS idx_incidents_geom_gist ON incidents USING GIST (location);

CREATE TRIGGER trg_incidents_updated_at
    BEFORE UPDATE ON incidents FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------------------
-- 12. incident_media (Uploaded images validated for MIME, size, and extension)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS incident_media (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id             UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    storage_key             TEXT NOT NULL,
    file_name               TEXT NOT NULL,
    mime_type               TEXT NOT NULL CHECK (mime_type IN ('image/jpeg', 'image/png', 'image/webp')),
    size_bytes              INTEGER NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 5242880),
    uploaded_by             UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_incident_media_incident ON incident_media (incident_id);

-- ---------------------------------------------------------------------------
-- 13. road_status (Official or demo road closure status per corridor segment)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS road_status (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    road_segment_id         TEXT NOT NULL REFERENCES road_segments(id) ON DELETE CASCADE,
    source_id               TEXT REFERENCES data_sources(id),
    status                  TEXT NOT NULL CHECK (status IN ('OPEN', 'RESTRICTED', 'CLOSED', 'UNKNOWN')),
    summary                 TEXT NOT NULL,
    official_notice_ref     TEXT,
    valid_from              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until             TIMESTAMPTZ,
    provenance              TEXT NOT NULL CHECK (provenance IN ('OFFICIAL', 'OBSERVED', 'DEMO')),
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_road_status_segment_time ON road_status (road_segment_id, updated_at DESC);

-- ---------------------------------------------------------------------------
-- 14. notifications (Alerts & notification center items)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notifications (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    alert_category          TEXT NOT NULL CHECK (alert_category IN (
                                'official_warning', 'verified_road_closure', 'new_incident',
                                'elevated_model_risk', 'data_availability_change'
                            )),
    severity                TEXT NOT NULL CHECK (severity IN ('INFO', 'LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    title                   TEXT NOT NULL,
    message                 TEXT NOT NULL,
    location_label          TEXT,
    district_id             TEXT REFERENCES districts(id) ON DELETE SET NULL,
    road_segment_id         TEXT REFERENCES road_segments(id) ON DELETE SET NULL,
    source_name             TEXT NOT NULL,
    verification_status     TEXT NOT NULL CHECK (verification_status IN ('official', 'verified', 'unverified', 'model_estimate', 'system', 'demo')),
    valid_from              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until             TIMESTAMPTZ,
    is_official             BOOLEAN NOT NULL DEFAULT FALSE,  -- Model alerts MUST always be FALSE
    is_demo                 BOOLEAN NOT NULL DEFAULT FALSE,
    metadata                JSONB DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_notifications_category ON notifications (alert_category, severity);

-- ---------------------------------------------------------------------------
-- 15. api_sync_logs (Observability for every external provider sync attempt)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS api_sync_logs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id               TEXT NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    status                  TEXT NOT NULL CHECK (status IN ('SUCCESS', 'PARTIAL', 'FAILED', 'SKIPPED', 'DEMO_FALLBACK')),
    records_ingested        INTEGER NOT NULL DEFAULT 0,
    duration_ms             INTEGER,
    http_status             INTEGER,
    error_message           TEXT,
    triggered_by            TEXT NOT NULL DEFAULT 'system',
    started_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at             TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_sync_logs_source_time ON api_sync_logs (source_id, started_at DESC);

-- ---------------------------------------------------------------------------
-- 16. audit_logs (Immutable security, admin & moderation trail)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id                UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_email             TEXT,
    actor_role              TEXT,
    action                  TEXT NOT NULL,
    entity_type             TEXT NOT NULL,
    entity_id               TEXT,
    details                 JSONB DEFAULT '{}'::jsonb,
    ip_address              TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor ON audit_logs (actor_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- Supplementary config tables for Admin Panel (alert rules & app settings)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alert_rules (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                    TEXT NOT NULL,
    rule_type               TEXT NOT NULL CHECK (rule_type IN ('official_warning_passthrough', 'model_risk_category', 'stale_data_source', 'incident_verification')),
    condition_json          JSONB NOT NULL,
    severity_output         TEXT NOT NULL CHECK (severity_output IN ('INFO', 'LOW', 'MODERATE', 'HIGH', 'CRITICAL')),
    is_enabled              BOOLEAN NOT NULL DEFAULT TRUE,
    email_notify            BOOLEAN NOT NULL DEFAULT FALSE,
    updated_by              UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS app_settings (
    key                     TEXT PRIMARY KEY,
    value_json              JSONB NOT NULL,
    updated_by              UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
