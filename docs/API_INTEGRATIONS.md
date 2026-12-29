# HIMSHIELD AI — External API Integrations Matrix

This document honestly reports the real-world access model and status of every provider referenced by HimShield AI.

| Provider | Integration Status | Auth / Access Model | Data Provenance Label | Notes |
|---|---|---|---|---|
| **Open-Meteo** (`api.open-meteo.com`) | **Live-Capable Adapter Implemented** | Public, no API key required | `SUPPLEMENTARY` | Fetches real-time weather, 7d past + 5d forecast rainfall for all 12 HP districts. Never labelled as official IMD. |
| **India Meteorological Department** (`api.imd.gov.in`) | **Adapter Ready (Credentials Required)** | Registration + API Key / JWT + **Static IP Whitelisting** | `OFFICIAL` | Gracefully returns `NOT_CONFIGURED` when unset; handles HTTP 401/403/429/timeouts cleanly. Never fabricates official alerts. |
| **Google Gemini API** (`generativelanguage.googleapis.com`) | **Adapter Ready (Backend Key Required)** | `GEMINI_API_KEY` (backend only) | `MODEL_ESTIMATE` / Grounded | Falls back to transparent deterministic context-grounded briefing when key is unset. |
| **Geological Survey of India (Bhusanket / NLSM)** | **Portal Metadata Adapter** | No unrestricted public JSON REST API | `OFFICIAL` (when imported) | Production deployments should ingest official Bhukosh/NLSM GIS files or MoU feeds. |
| **ISRO / NRSC Bhuvan** | **Portal / OGC Metadata Adapter** | Selective OGC WMS/WFS access | `OFFICIAL` (when connected) | Local demo renders clearly labelled illustrative DEMO susceptibility polygons. |
| **HPSDMA (SEOC / DEOC)** | **Official Helpline & Portal Adapter** | No documented public open REST API | `OFFICIAL` | Surfaces verified helplines (`1070`, `1077`, `112`, district DEOC numbers) and portal links. |
| **OpenStreetMap Overpass API** | **Live-Capable Cached Adapter** | Public fair-use rate limits (24h cache) | `SUPPLEMENTARY` | Queries NH geometries politely with User-Agent; falls back to stored corridor geometries. |
| **Open-Elevation API** | **Live-Capable Cached Adapter** | Public best-effort (24h cache) | `SUPPLEMENTARY` | Coarse SRTM context only — NOT a replacement for high-resolution LiDAR/DEM surveys. |
| **NASA Earthdata (IMERG)** | **Adapter Ready (Token Required)** | `NASA_EARTHDATA_TOKEN` | `SUPPLEMENTARY` | Research-grade satellite precipitation integration gated behind Earthdata Login token. |
| **Supabase Auth / PostGIS / Storage / Realtime** | **Schema + RLS + JWT Support Ready** | `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL` | Infrastructure | Local demo uses built-in FastAPI JWT, local SQLite fallback, local validated upload storage & WebSockets. |
| **MapTiler / Carto Dark Matter Tiles** | **Configurable Style URL** | Public CARTO OSM-compatible style by default; optional `VITE_MAP_STYLE_URL` | Basemap | Falls back gracefully to an inline dark background style if offline. |
| **HimShield Demo Simulator** | **Active by Default (`DEMO_MODE=true`)** | Local deterministic seed | `DEMO` | 12 districts, 10 NH segments, 30d simulated rainfall, 24 historical points, sample warnings & incidents. Always labelled `DEMO`. |
