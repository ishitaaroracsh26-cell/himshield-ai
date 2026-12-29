"""SQL table documentation & model constants matching PostgreSQL/PostGIS schema.

The production PostgreSQL/PostGIS DDL lives in database/migrations/.
Local zero-config execution mirrors every table via backend/core/database.py.
"""
ALL_TABLES = (
    "users",
    "districts",
    "road_segments",
    "weather_observations",
    "rainfall_records",
    "official_warnings",
    "landslide_inventory",
    "terrain_layers",
    "risk_assessments",
    "incidents",
    "incident_media",
    "road_status",
    "notifications",
    "data_sources",
    "api_sync_logs",
    "audit_logs",
    "alert_rules",
    "app_settings",
)
