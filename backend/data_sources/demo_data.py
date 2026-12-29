"""Deterministic, clearly-labelled DEMO dataset for Himachal Pradesh.

SAFETY & PROVENANCE NOTICE:
All weather readings, warnings, road closures, incidents, terrain polygons, and
approximate boundaries seeded from this module are SIMULATED DEMO DATA intended
for hackathon demonstration, UI testing, and offline development.
They are ALWAYS flagged with `is_demo=True` / `provenance='DEMO'` and must NEVER
be represented as live official IMD, GSI, NRSC, NHAI, or HPSDMA advisories.

District HQ coordinates, NH highway names, towns, and DEOC phone numbers reflect
publicly documented reference information.
"""
from __future__ import annotations

import hashlib
import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any


def _stable_id(prefix: str, key: str) -> str:
    return f"{prefix}-{hashlib.sha1(key.encode('utf-8')).hexdigest()[:12]}"


DATA_SOURCES_SEED: list[dict[str, Any]] = [
    {
        "id": "imd",
        "name": "India Meteorological Department (IMD)",
        "category": "weather",
        "official_status": "OFFICIAL_GOV",
        "base_url": "https://api.imd.gov.in/api/v1",
        "docs_url": "https://api.imd.gov.in/public/api_reference.html",
        "access_model": "api_key_jwt_and_ip_whitelist",
        "requires_credentials": 1,
        "attribution_text": "India Meteorological Department (MoES, GoI)",
        "notes": "Requires portal registration, API key/JWT Bearer token, and static public IP whitelisting on api.imd.gov.in.",
    },
    {
        "id": "open_meteo",
        "name": "Open-Meteo Weather API",
        "category": "weather",
        "official_status": "PUBLIC_OPEN",
        "base_url": "https://api.open-meteo.com/v1",
        "docs_url": "https://open-meteo.com/en/docs",
        "access_model": "public_no_key",
        "requires_credentials": 0,
        "attribution_text": "Open-Meteo.com (CC BY 4.0) — Supplementary, NOT official IMD",
        "notes": "Publicly accessible non-commercial weather & forecast feed. Displayed separately from official IMD data.",
    },
    {
        "id": "gsi",
        "name": "Geological Survey of India (Bhusanket / NLSM)",
        "category": "hazard_inventory",
        "official_status": "OFFICIAL_GOV",
        "base_url": "https://bhusanket.gsi.gov.in",
        "docs_url": "https://gsi.gov.in/landslide-hazard/",
        "access_model": "portal_only_no_public_rest",
        "requires_credentials": 0,
        "attribution_text": "Geological Survey of India (NLSM / Bhusanket)",
        "notes": "No unrestricted public JSON REST API. Import official Bhukosh/NLSM layers or MoU feeds in production.",
    },
    {
        "id": "nrsc_bhuvan",
        "name": "ISRO / NRSC Bhuvan Landslide Atlas",
        "category": "hazard_inventory",
        "official_status": "OFFICIAL_GOV",
        "base_url": "https://bhuvan.nrsc.gov.in",
        "docs_url": "https://www.nrsc.gov.in/nrscnew/Apps_DMS.php",
        "access_model": "ogc_wms_wfs_selective",
        "requires_credentials": 0,
        "attribution_text": "ISRO / NRSC Bhuvan Disaster Services",
        "notes": "Select OGC WMS/WFS layers exist depending on access approval. Map currently uses clearly-labelled DEMO polygons.",
    },
    {
        "id": "hpsdma",
        "name": "Himachal Pradesh SDMA (SEOC / DEOC)",
        "category": "disaster_mgmt",
        "official_status": "OFFICIAL_GOV",
        "base_url": "https://sdma.hp.gov.in",
        "docs_url": "https://sdma.hp.gov.in/",
        "access_model": "portal_only_no_public_rest",
        "requires_credentials": 0,
        "attribution_text": "HP State Disaster Management Authority (SEOC 1070 / DEOC 1077)",
        "notes": "No documented public REST API for live road closures. Always verify road status with HPSDMA, HP Police or DEOC.",
    },
    {
        "id": "osm_overpass",
        "name": "OpenStreetMap / Overpass API",
        "category": "geospatial",
        "official_status": "PUBLIC_OPEN",
        "base_url": "https://overpass-api.de/api/interpreter",
        "docs_url": "https://www.openstreetmap.org/",
        "access_model": "public_rate_limited_cached",
        "requires_credentials": 0,
        "attribution_text": "© OpenStreetMap contributors (ODbL)",
        "notes": "Cached polite-rate highway geometry queries; respects Overpass fair-use guidelines.",
    },
    {
        "id": "open_elevation",
        "name": "Open-Elevation API",
        "category": "elevation",
        "official_status": "PUBLIC_OPEN",
        "base_url": "https://api.open-elevation.com/api/v1/lookup",
        "docs_url": "https://open-elevation.com/",
        "access_model": "public_best_effort",
        "requires_credentials": 0,
        "attribution_text": "Open-Elevation (SRTM-derived coarse elevation context)",
        "notes": "Optional point elevation lookup; NOT a replacement for high-resolution LiDAR/DEM geotechnical terrain analysis.",
    },
    {
        "id": "nasa_earthdata",
        "name": "NASA Earthdata (GPM IMERG)",
        "category": "satellite",
        "official_status": "RESEARCH_GATED",
        "base_url": "https://urs.earthdata.nasa.gov",
        "docs_url": "https://www.earthdata.nasa.gov/",
        "access_model": "bearer_token_required",
        "requires_credentials": 1,
        "attribution_text": "NASA Earthdata / GES DISC",
        "notes": "Optional research-grade satellite precipitation/environmental products. Requires Earthdata login token.",
    },
    {
        "id": "gemini",
        "name": "Google Gemini API (HimShield Copilot)",
        "category": "ai",
        "official_status": "INTERNAL_MODEL",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "docs_url": "https://ai.google.dev/gemini-api/docs",
        "access_model": "backend_api_key_only",
        "requires_credentials": 1,
        "attribution_text": "Google Gemini (Conversational Explanation Only)",
        "notes": "Strictly backend-only. Summarizes retrieved facts with citations; NEVER used as an unvalidated predictor.",
    },
    {
        "id": "himshield_risk_engine",
        "name": "HimShield Explainable Risk Engine",
        "category": "internal",
        "official_status": "INTERNAL_MODEL",
        "base_url": None,
        "docs_url": None,
        "access_model": "internal_python_module",
        "requires_credentials": 0,
        "attribution_text": "HimShield AI Transparent Baseline Index (Uncalibrated)",
        "notes": "Outputs relative hazard index (0–100) and factor breakdown — NOT calibrated landslide probabilities.",
    },
    {
        "id": "demo_simulator",
        "name": "HimShield Demo Data Simulator",
        "category": "internal",
        "official_status": "DEMO_SIMULATED",
        "base_url": None,
        "docs_url": None,
        "access_model": "local_seed",
        "requires_credentials": 0,
        "attribution_text": "SIMULATED DEMO DATA — NOT OFFICIAL OR LIVE",
        "notes": "Hackathon demonstration dataset covering 12 districts, 10 highway segments, 30d rainfall, and sample incidents.",
    },
]


# Approximate schematic district polygons for Himachal Pradesh visualization (DEMO_APPROXIMATE)
# Coordinates carefully laid out [lon, lat] across real HP district footprints.
DISTRICTS_SEED: list[dict[str, Any]] = [
    {
        "id": "chamba",
        "name": "Chamba",
        "code": "HP-CHB",
        "hq_town": "Chamba",
        "division": "Kangra",
        "area_sq_km": 6528,
        "population_2011": 519080,
        "elevation_min_m": 600,
        "elevation_max_m": 6400,
        "mean_slope_deg": 34.0,
        "deoc_phone": "01899-226951",
        "centroid_lat": 32.5534,
        "centroid_lon": 76.1258,
        "susceptibility_notes": "Ravi valley and NH-154A Banikhet–Chamba–Bharmour corridor cross fractured phyllites and slates with steep slope cuts and recurring rockfalls.",
        "rain_factor": 1.35,
        "polygon": [[75.78, 32.45], [75.88, 32.92], [76.22, 33.18], [76.62, 32.98], [76.76, 32.56], [76.54, 32.28], [76.16, 32.35], [75.78, 32.45]],
    },
    {
        "id": "kangra",
        "name": "Kangra",
        "code": "HP-KNG",
        "hq_town": "Dharamshala",
        "division": "Kangra",
        "area_sq_km": 5739,
        "population_2011": 1510075,
        "elevation_min_m": 427,
        "elevation_max_m": 5000,
        "mean_slope_deg": 24.5,
        "deoc_phone": "01892-229050",
        "centroid_lat": 32.2190,
        "centroid_lon": 76.3234,
        "susceptibility_notes": "Dhauladhar foothills experience intense orographic rainfall; steep upper slopes above Dharamshala, Palampur, and Baijnath experience flash runoff and debris slides.",
        "rain_factor": 1.85,
        "polygon": [[75.64, 32.02], [75.78, 32.45], [76.16, 32.35], [76.54, 32.28], [76.96, 32.18], [76.84, 31.82], [76.38, 31.84], [75.95, 31.92], [75.64, 32.02]],
    },
    {
        "id": "lahaul-spiti",
        "name": "Lahaul-Spiti",
        "code": "HP-LHS",
        "hq_town": "Keylong",
        "division": "Mandi",
        "area_sq_km": 13841,
        "population_2011": 31564,
        "elevation_min_m": 2400,
        "elevation_max_m": 6600,
        "mean_slope_deg": 31.5,
        "deoc_phone": "01900-202509",
        "centroid_lat": 32.5711,
        "centroid_lon": 77.0320,
        "susceptibility_notes": "High-altitude cold desert & glacial catchments along NH-3 and NH-505. Loose scree, freeze-thaw rockfalls, avalanches, and seasonal nallah crossings.",
        "rain_factor": 0.45,
        "polygon": [[76.62, 32.98], [77.02, 33.22], [77.62, 33.08], [78.18, 32.78], [78.72, 32.42], [78.64, 31.92], [78.08, 31.92], [77.52, 32.18], [77.08, 32.34], [76.76, 32.56], [76.62, 32.98]],
    },
    {
        "id": "kullu",
        "name": "Kullu",
        "code": "HP-KUL",
        "hq_town": "Kullu",
        "division": "Mandi",
        "area_sq_km": 5503,
        "population_2011": 437903,
        "elevation_min_m": 950,
        "elevation_max_m": 6000,
        "mean_slope_deg": 33.1,
        "deoc_phone": "01902-225630",
        "centroid_lat": 31.9579,
        "centroid_lon": 77.1095,
        "susceptibility_notes": "Beas valley gorge along NH-3 (Aut–Kullu–Manali) and NH-305 (Jalori Pass). Vulnerable to debris flows, bank erosion, and cloudburst-triggered slope failures.",
        "rain_factor": 1.30,
        "polygon": [[76.96, 32.18], [77.08, 32.34], [77.52, 32.18], [77.82, 31.82], [77.68, 31.42], [77.32, 31.42], [77.14, 31.68], [76.88, 31.82], [76.96, 32.18]],
    },
    {
        "id": "mandi",
        "name": "Mandi",
        "code": "HP-MND",
        "hq_town": "Mandi",
        "division": "Mandi",
        "area_sq_km": 3950,
        "population_2011": 999777,
        "elevation_min_m": 550,
        "elevation_max_m": 4000,
        "mean_slope_deg": 27.2,
        "deoc_phone": "01905-226201",
        "centroid_lat": 31.5892,
        "centroid_lon": 76.9318,
        "susceptibility_notes": "NH-3 Pandoh–Aut corridor and NH-154 Jogindernagar–Mandi highway host major cut-slope zones with active monsoon debris slides and subsidence.",
        "rain_factor": 1.55,
        "polygon": [[76.64, 31.84], [76.88, 31.82], [77.14, 31.68], [77.32, 31.42], [77.12, 31.26], [76.82, 31.34], [76.62, 31.56], [76.64, 31.84]],
    },
    {
        "id": "kinnaur",
        "name": "Kinnaur",
        "code": "HP-KNR",
        "hq_town": "Reckong Peo",
        "division": "Shimla",
        "area_sq_km": 6401,
        "population_2011": 84121,
        "elevation_min_m": 1400,
        "elevation_max_m": 6816,
        "mean_slope_deg": 36.8,
        "deoc_phone": "01786-223151",
        "centroid_lat": 31.5405,
        "centroid_lon": 78.2712,
        "susceptibility_notes": "Extremely steep Satluj gorge cliffs along NH-5 (Nigulsari–Wangtoo–Tapri–Pooh). High rockfall, shooting-stone, and freeze-thaw hazard exposure.",
        "rain_factor": 0.72,
        "polygon": [[77.82, 31.82], [78.08, 31.92], [78.64, 31.92], [78.96, 31.62], [78.82, 31.22], [78.24, 31.18], [77.88, 31.34], [77.68, 31.42], [77.82, 31.82]],
    },
    {
        "id": "una",
        "name": "Una",
        "code": "HP-UNA",
        "hq_town": "Una",
        "division": "Kangra",
        "area_sq_km": 1540,
        "population_2011": 521173,
        "elevation_min_m": 300,
        "elevation_max_m": 1200,
        "mean_slope_deg": 10.6,
        "deoc_phone": "01975-225045",
        "centroid_lat": 31.4685,
        "centroid_lon": 76.2711,
        "susceptibility_notes": "Swan valley plains and low Siwalik margins. Primary monsoon hazard is flash flooding / seasonal choe overflow rather than deep-seated landslides.",
        "rain_factor": 1.15,
        "polygon": [[75.95, 31.92], [76.38, 31.84], [76.42, 31.46], [76.54, 31.22], [76.14, 31.28], [75.98, 31.58], [75.95, 31.92]],
    },
    {
        "id": "hamirpur",
        "name": "Hamirpur",
        "code": "HP-HMR",
        "hq_town": "Hamirpur",
        "division": "Mandi",
        "area_sq_km": 1118,
        "population_2011": 454768,
        "elevation_min_m": 400,
        "elevation_max_m": 1250,
        "mean_slope_deg": 15.8,
        "deoc_phone": "01972-221277",
        "centroid_lat": 31.6862,
        "centroid_lon": 76.5213,
        "susceptibility_notes": "Lower Siwalik rolling ridges (host district of NIT Hamirpur). Localized road-cut slips and drainage embankment erosion occur during intense rain.",
        "rain_factor": 1.25,
        "polygon": [[76.38, 31.84], [76.64, 31.84], [76.62, 31.56], [76.42, 31.46], [76.38, 31.84]],
    },
    {
        "id": "bilaspur",
        "name": "Bilaspur",
        "code": "HP-BLS",
        "hq_town": "Bilaspur",
        "division": "Mandi",
        "area_sq_km": 1167,
        "population_2011": 381956,
        "elevation_min_m": 320,
        "elevation_max_m": 1980,
        "mean_slope_deg": 18.4,
        "deoc_phone": "01978-224901",
        "centroid_lat": 31.3422,
        "centroid_lon": 76.7623,
        "susceptibility_notes": "Lower hills and Govind Sagar reservoir margins; highway-widening cut slopes and shale bands experience localized slips.",
        "rain_factor": 1.20,
        "polygon": [[76.42, 31.46], [76.62, 31.56], [76.82, 31.34], [76.96, 31.14], [76.68, 31.10], [76.54, 31.22], [76.42, 31.46]],
    },
    {
        "id": "shimla",
        "name": "Shimla",
        "code": "HP-SHM",
        "hq_town": "Shimla",
        "division": "Shimla",
        "area_sq_km": 5131,
        "population_2011": 814010,
        "elevation_min_m": 600,
        "elevation_max_m": 4500,
        "mean_slope_deg": 29.4,
        "deoc_phone": "0177-2800880",
        "centroid_lat": 31.1048,
        "centroid_lon": 77.1734,
        "susceptibility_notes": "Steep built-up slopes around Shimla urban ridges, NH-5 Theog–Rampur Satluj belt, and upper Pabbar valley prone to rain-induced slumps and rockfalls.",
        "rain_factor": 1.42,
        "polygon": [[77.12, 31.26], [77.32, 31.42], [77.68, 31.42], [77.88, 31.34], [78.12, 31.02], [77.78, 30.86], [77.36, 30.92], [77.12, 31.04], [76.96, 31.14], [77.12, 31.26]],
    },
    {
        "id": "solan",
        "name": "Solan",
        "code": "HP-SOL",
        "hq_town": "Solan",
        "division": "Shimla",
        "area_sq_km": 1936,
        "population_2011": 580320,
        "elevation_min_m": 300,
        "elevation_max_m": 2200,
        "mean_slope_deg": 22.9,
        "deoc_phone": "01792-220882",
        "centroid_lat": 30.9045,
        "centroid_lon": 77.0967,
        "susceptibility_notes": "NH-5 Parwanoo–Dharampur–Solan four-lane widening corridor crosses fractured Krol/Subathu rocks with active cut-slope instability during monsoon.",
        "rain_factor": 1.32,
        "polygon": [[76.68, 31.10], [76.96, 31.14], [77.12, 31.04], [77.36, 30.92], [77.26, 30.72], [76.92, 30.78], [76.72, 30.96], [76.68, 31.10]],
    },
    {
        "id": "sirmaur",
        "name": "Sirmaur",
        "code": "HP-SRM",
        "hq_town": "Nahan",
        "division": "Shimla",
        "area_sq_km": 2825,
        "population_2011": 529855,
        "elevation_min_m": 300,
        "elevation_max_m": 3647,
        "mean_slope_deg": 25.1,
        "deoc_phone": "01702-226401",
        "centroid_lat": 30.5596,
        "centroid_lon": 77.2956,
        "susceptibility_notes": "NH-707 Paonta Sahib–Sataun–Shillai corridor traverses steep limestone/shale zones with frequent monsoon rockslides and temporary closures.",
        "rain_factor": 1.48,
        "polygon": [[77.26, 30.72], [77.36, 30.92], [77.78, 30.86], [77.82, 30.58], [77.56, 30.40], [77.18, 30.44], [77.06, 30.62], [77.26, 30.72]],
    },
]


ROAD_SEGMENTS_SEED: list[dict[str, Any]] = [
    {
        "id": "nh3-hamirpur-mandi",
        "highway_code": "NH-3",
        "legacy_code": "old NH-21 / Hamirpur link",
        "segment_name": "Amb – Hamirpur – Awah Devi – Mandi",
        "from_town": "Hamirpur",
        "to_town": "Mandi",
        "district_ids": ["una", "hamirpur", "mandi"],
        "length_km": 108.0,
        "elevation_range_m": "520–1,480 m",
        "key_passes_tunnels": "Awah Devi ridge",
        "terrain_susceptibility": "MODERATE",
        "authority": "MoRTH / HP PWD (NH Wing)",
        "coords": [[76.19, 31.68], [76.34, 31.78], [76.52, 31.69], [76.68, 31.65], [76.81, 31.60], [76.93, 31.59]],
    },
    {
        "id": "nh3-mandi-manali",
        "highway_code": "NH-3",
        "legacy_code": "old NH-21 corridor",
        "segment_name": "Mandi – Pandoh – Aut – Kullu – Manali",
        "from_town": "Mandi",
        "to_town": "Manali",
        "district_ids": ["mandi", "kullu"],
        "length_km": 109.0,
        "elevation_range_m": "760–2,050 m",
        "key_passes_tunnels": "Pandoh–Takoli tunnels, Aut Tunnel",
        "terrain_susceptibility": "VERY HIGH",
        "authority": "NHAI / MoRTH",
        "coords": [[76.93, 31.59], [77.05, 31.67], [77.15, 31.70], [77.21, 31.74], [77.14, 31.88], [77.11, 31.96], [77.18, 32.10], [77.19, 32.24]],
    },
    {
        "id": "nh3-manali-keylong",
        "highway_code": "NH-3",
        "legacy_code": "old NH-21 / Leh highway",
        "segment_name": "Manali – Atal Tunnel – Sissu – Keylong – Jispa",
        "from_town": "Manali",
        "to_town": "Jispa",
        "district_ids": ["kullu", "lahaul-spiti"],
        "length_km": 94.0,
        "elevation_range_m": "2,050–3,200 m",
        "key_passes_tunnels": "Atal Tunnel (Rohtang), Chandra Bridge",
        "terrain_susceptibility": "HIGH",
        "authority": "BRO (Project Deepak)",
        "coords": [[77.19, 32.24], [77.16, 32.33], [77.14, 32.42], [77.12, 32.48], [77.03, 32.57], [77.19, 32.64]],
    },
    {
        "id": "nh5-parwanoo-shimla",
        "highway_code": "NH-5",
        "legacy_code": "old NH-22 (Hindustan–Tibet Rd)",
        "segment_name": "Parwanoo – Dharampur – Solan – Shimla",
        "from_town": "Parwanoo",
        "to_town": "Shimla",
        "district_ids": ["solan", "shimla"],
        "length_km": 88.0,
        "elevation_range_m": "450–2,130 m",
        "key_passes_tunnels": "Chakki Mod, Jabli cut-slopes, Kaithlighat",
        "terrain_susceptibility": "HIGH",
        "authority": "NHAI",
        "coords": [[76.96, 30.84], [76.99, 30.87], [77.02, 30.90], [77.10, 30.91], [77.08, 30.97], [77.11, 31.04], [77.17, 31.10]],
    },
    {
        "id": "nh5-shimla-reckongpeo",
        "highway_code": "NH-5",
        "legacy_code": "old NH-22 (Kinnaur Gorge)",
        "segment_name": "Shimla – Narkanda – Rampur – Nigulsari – Reckong Peo",
        "from_town": "Shimla",
        "to_town": "Reckong Peo",
        "district_ids": ["shimla", "kinnaur"],
        "length_km": 225.0,
        "elevation_range_m": "1,010–2,708 m",
        "key_passes_tunnels": "Narkanda ridge, Nigulsari cliff zone, Wangtoo",
        "terrain_susceptibility": "VERY HIGH",
        "authority": "NHAI / BRO / HP PWD",
        "coords": [[77.17, 31.10], [77.36, 31.12], [77.46, 31.26], [77.63, 31.45], [77.82, 31.51], [77.95, 31.55], [78.10, 31.52], [78.27, 31.54]],
    },
    {
        "id": "nh154-nurpur-mandi",
        "highway_code": "NH-154",
        "legacy_code": "old NH-20 (Pathankot–Mandi)",
        "segment_name": "Nurpur – Palampur – Baijnath – Jogindernagar – Mandi",
        "from_town": "Nurpur",
        "to_town": "Mandi",
        "district_ids": ["kangra", "mandi"],
        "length_km": 176.0,
        "elevation_range_m": "430–1,250 m",
        "key_passes_tunnels": "Chakki bridge, Kotropi zone, Drang valley",
        "terrain_susceptibility": "HIGH",
        "authority": "NHAI / MoRTH",
        "coords": [[75.89, 32.30], [76.12, 32.22], [76.34, 32.16], [76.54, 32.11], [76.65, 32.05], [76.79, 31.99], [76.87, 31.82], [76.93, 31.59]],
    },
    {
        "id": "nh154a-chamba-bharmour",
        "highway_code": "NH-154A",
        "legacy_code": "Chamba spur",
        "segment_name": "Banikhet – Chamba – Bharmour",
        "from_town": "Banikhet",
        "to_town": "Bharmour",
        "district_ids": ["chamba"],
        "length_km": 102.0,
        "elevation_range_m": "920–2,130 m",
        "key_passes_tunnels": "Ravi gorge, Bagga / Gehra cliff sections",
        "terrain_susceptibility": "HIGH",
        "authority": "HP PWD (NH Wing)",
        "coords": [[75.95, 32.54], [76.02, 32.52], [76.13, 32.55], [76.28, 32.52], [76.42, 32.47], [76.53, 32.44]],
    },
    {
        "id": "nh305-aut-sainj",
        "highway_code": "NH-305",
        "legacy_code": "Jalori Pass link",
        "segment_name": "Aut – Banjar – Jalori Pass – Ani – Sainj",
        "from_town": "Aut",
        "to_town": "Sainj",
        "district_ids": ["kullu", "mandi"],
        "length_km": 97.0,
        "elevation_range_m": "960–3,120 m",
        "key_passes_tunnels": "Jalori Pass (3,120 m)",
        "terrain_susceptibility": "HIGH",
        "authority": "HP PWD (NH Wing)",
        "coords": [[77.21, 31.74], [77.29, 31.68], [77.35, 31.64], [77.37, 31.54], [77.42, 31.42], [77.46, 31.34]],
    },
    {
        "id": "nh505-kaza-gramphu",
        "highway_code": "NH-505",
        "legacy_code": "Spiti Valley highway",
        "segment_name": "Khab – Tabo – Kaza – Losar – Kunzum – Gramphu",
        "from_town": "Khab Sangam",
        "to_town": "Gramphu",
        "district_ids": ["kinnaur", "lahaul-spiti"],
        "length_km": 208.0,
        "elevation_range_m": "2,590–4,551 m",
        "key_passes_tunnels": "Malling Nallah, Kunzum Pass (4,551 m)",
        "terrain_susceptibility": "VERY HIGH",
        "authority": "BRO (Project Deepak)",
        "coords": [[78.64, 31.79], [78.61, 31.92], [78.38, 32.09], [78.07, 32.22], [77.82, 32.34], [77.75, 32.43], [77.64, 32.41], [77.24, 32.38]],
    },
    {
        "id": "nh707-paonta-shillai",
        "highway_code": "NH-707",
        "legacy_code": "old NH-72B",
        "segment_name": "Paonta Sahib – Sataun – Shillai – Hatkoti",
        "from_town": "Paonta Sahib",
        "to_town": "Hatkoti",
        "district_ids": ["sirmaur", "shimla"],
        "length_km": 103.0,
        "elevation_range_m": "389–1,950 m",
        "key_passes_tunnels": "Kachchi Dhang, Kamrau, Shillai ridge",
        "terrain_susceptibility": "HIGH",
        "authority": "MoRTH / HP PWD",
        "coords": [[77.60, 30.44], [77.64, 30.55], [77.69, 30.61], [77.71, 30.68], [77.73, 30.80], [77.75, 31.12]],
    },
]


def build_demo_terrain_polygons(now_iso: str) -> list[dict[str, Any]]:
    """Illustrative DEMO susceptibility zones (NOT official GSI/NRSC NLSM shapefiles)."""
    zones = [
        ("kinnaur-nigulsari", "DEMO: Kinnaur Satluj Cliff Susceptibility Zone", "kinnaur", "VERY HIGH",
         [[77.82, 31.46], [78.04, 31.59], [78.29, 31.59], [78.34, 31.47], [78.02, 31.42], [77.82, 31.46]]),
        ("mandi-pandoh-aut", "DEMO: Pandoh–Aut Beas Gorge Slope Zone", "mandi", "VERY HIGH",
         [[76.98, 31.63], [77.12, 31.76], [77.26, 31.78], [77.28, 31.65], [77.10, 31.58], [76.98, 31.63]]),
        ("kangra-dhauladhar", "DEMO: Dhauladhar Foothills Orographic Zone", "kangra", "HIGH",
         [[76.18, 32.16], [76.42, 32.28], [76.68, 32.22], [76.72, 32.04], [76.38, 32.06], [76.18, 32.16]]),
        ("chamba-ravi-gorge", "DEMO: Chamba Ravi Valley Cut-Slope Zone", "chamba", "HIGH",
         [[75.94, 32.49], [76.18, 32.62], [76.50, 32.54], [76.48, 32.39], [76.16, 32.43], [75.94, 32.49]]),
        ("solan-parwanoo-krol", "DEMO: Parwanoo–Solan Krol Belt Cut-Slope Zone", "solan", "HIGH",
         [[76.92, 30.82], [77.14, 30.97], [77.22, 30.88], [77.04, 30.78], [76.92, 30.82]]),
        ("sirmaur-shillai", "DEMO: Sirmaur Shillai Shale/Limestone Zone", "sirmaur", "HIGH",
         [[77.52, 30.52], [77.74, 30.74], [77.80, 30.62], [77.66, 30.46], [77.52, 30.52]]),
        ("spiti-malling", "DEMO: Malling Nallah & Kunzum High-Altitude Scree Zone", "lahaul-spiti", "VERY HIGH",
         [[77.60, 32.36], [77.88, 32.46], [78.66, 31.98], [78.58, 31.80], [77.82, 32.24], [77.60, 32.36]]),
        ("hamirpur-siwalik", "DEMO: Hamirpur Lower Siwalik Moderate Zone", "hamirpur", "MODERATE",
         [[76.44, 31.76], [76.60, 31.76], [76.58, 31.56], [76.44, 31.58], [76.44, 31.76]]),
    ]
    out = []
    for key, name, dist_id, s_class, coords in zones:
        out.append({
            "id": _stable_id("tl", key),
            "layer_key": key,
            "name": name,
            "layer_type": "susceptibility_polygon",
            "district_id": dist_id,
            "source_id": "demo_simulator",
            "susceptibility_class": s_class,
            "wms_url": None,
            "geom_geojson": {"type": "Polygon", "coordinates": [coords]},
            "properties": {
                "label": name,
                "susceptibility_class": s_class,
                "disclaimer": "ILLUSTRATIVE DEMO POLYGON — NOT OFFICIAL GSI NLSM / NRSC BHUVAN DATA",
            },
            "provenance": "DEMO",
            "is_demo": 1,
            "valid_at": now_iso,
        })
    return out


def build_demo_landslide_inventory() -> list[dict[str, Any]]:
    """24 illustrative historical landslide reference points (labelled DEMO)."""
    pts = [
        ("Kotropi Slope Zone (DEMO Ref)", "mandi", "nh154-nurpur-mandi", 2017, "Debris slide", "Heavy monsoon rainfall", "MAJOR", 31.918, 76.890, 1280, 38.0),
        ("Pandoh–6 Mile Gorge (DEMO Ref)", "mandi", "nh3-mandi-manali", 2023, "Debris slide", "Intense rainfall & slope cutting", "HIGH", 31.671, 77.058, 920, 41.2),
        ("Aut Tunnel South Portal (DEMO Ref)", "mandi", "nh3-mandi-manali", 2023, "Rockfall", "Sustained rainfall", "HIGH", 31.737, 77.211, 1020, 42.5),
        ("Hanogi Mata Cliff (DEMO Ref)", "mandi", "nh3-mandi-manali", 2022, "Rockfall", "Fractured rock & monsoon runoff", "HIGH", 31.701, 77.152, 980, 44.0),
        ("Nigulsari Cliff (DEMO Ref)", "kinnaur", "nh5-shimla-reckongpeo", 2021, "Rockfall", "Jointed rock & saturation", "MAJOR", 31.563, 77.893, 1890, 48.0),
        ("Nathpa Jhakri Gorge (DEMO Ref)", "kinnaur", "nh5-shimla-reckongpeo", 2023, "Debris flow", "Cloudburst / runoff", "HIGH", 31.561, 77.977, 1720, 43.0),
        ("Wangtoo–Tapri Stretch (DEMO Ref)", "kinnaur", "nh5-shimla-reckongpeo", 2022, "Rockfall", "Freeze-thaw & slope widening", "HIGH", 31.546, 78.020, 1680, 45.0),
        ("Malling Nallah (DEMO Ref)", "kinnaur", "nh505-kaza-gramphu", 2023, "Debris flow", "Glacial melt & seepage", "HIGH", 31.883, 78.622, 3120, 39.5),
        ("Chakki Mod NH-5 (DEMO Ref)", "solan", "nh5-parwanoo-shimla", 2023, "Slump / subsidence", "Cut-slope saturation", "HIGH", 30.869, 76.989, 780, 34.0),
        ("Jabli–Dharampur Stretch (DEMO Ref)", "solan", "nh5-parwanoo-shimla", 2022, "Debris slide", "Highway widening & rain", "MODERATE", 30.892, 77.015, 1180, 31.0),
        ("Summer Hill / Shimla West (DEMO Ref)", "shimla", "nh5-parwanoo-shimla", 2023, "Debris flow", "Extreme rainfall & drainage surge", "MAJOR", 31.111, 77.141, 2060, 36.5),
        ("Dhalli–Sanjauli Bypass (DEMO Ref)", "shimla", "nh5-shimla-reckongpeo", 2022, "Slump", "Saturated colluvium", "HIGH", 31.106, 77.204, 2110, 33.2),
        ("Rampur Satluj Margin (DEMO Ref)", "shimla", "nh5-shimla-reckongpeo", 2021, "Rockfall", "Rainfall & toe erosion", "MODERATE", 31.448, 77.628, 1020, 37.0),
        ("Bhuntar–Kullu Left Bank (DEMO Ref)", "kullu", "nh3-mandi-manali", 2023, "Bank erosion & slip", "Beas river peak discharge", "HIGH", 31.878, 77.148, 1110, 30.5),
        ("Manali–Patlikuhal (DEMO Ref)", "kullu", "nh3-mandi-manali", 2023, "Debris slide", "Extreme precipitation", "HIGH", 32.118, 77.175, 1520, 35.0),
        ("Jalori Pass North Face (DEMO Ref)", "kullu", "nh305-aut-sainj", 2022, "Debris slide", "Snowmelt + rain", "MODERATE", 31.539, 77.372, 2980, 38.0),
        ("McLeodganj–Dharamshala Upper (DEMO Ref)", "kangra", "nh154-nurpur-mandi", 2021, "Debris flow", "Orographic cloudburst", "HIGH", 32.238, 76.322, 1680, 35.5),
        ("Baijnath–Bir Foothill (DEMO Ref)", "kangra", "nh154-nurpur-mandi", 2022, "Debris slide", "Intense monsoon rain", "MODERATE", 32.062, 76.648, 1060, 29.0),
        ("Banikhet–Chamba Curve (DEMO Ref)", "chamba", "nh154a-chamba-bharmour", 2023, "Rockfall", "Fractured phyllite & rain", "HIGH", 32.536, 76.002, 1620, 40.2),
        ("Bagga–Bharmour Gorge (DEMO Ref)", "chamba", "nh154a-chamba-bharmour", 2022, "Rockfall", "Seepage & steep cliff", "HIGH", 32.495, 76.311, 1340, 43.8),
        ("Kunzum Approach Scree (DEMO Ref)", "lahaul-spiti", "nh505-kaza-gramphu", 2022, "Debris / scree flow", "Thaw & slope runoff", "MODERATE", 32.404, 77.638, 4320, 37.5),
        ("Sissu–Tandi North Slope (DEMO Ref)", "lahaul-spiti", "nh3-manali-keylong", 2023, "Snow/debris slide", "Rapid melt & precip", "HIGH", 32.482, 77.121, 3100, 39.0),
        ("Kachchi Dhang NH-707 (DEMO Ref)", "sirmaur", "nh707-paonta-shillai", 2021, "Debris slide", "Monsoon rainfall & loose shale", "HIGH", 30.588, 77.665, 1140, 36.0),
        ("Awah Devi Ridge Cut (DEMO Ref)", "hamirpur", "nh3-hamirpur-mandi", 2022, "Road-cut slump", "Monsoon infiltration", "LOW", 31.651, 76.682, 960, 24.5),
    ]
    out = []
    for idx, (loc, dist, seg, yr, ltype, trig, sev, lat, lon, elev, slope) in enumerate(pts, start=1):
        out.append({
            "id": _stable_id("lsi", f"{idx}-{loc}"),
            "catalog_code": f"DEMO-HP-{yr}-{idx:03d}",
            "district_id": dist,
            "road_segment_id": seg,
            "source_id": "demo_simulator",
            "event_date": f"{yr}-08-{min(28, 3 + idx):02d}",
            "year": yr,
            "landslide_type": ltype,
            "trigger_factor": trig,
            "severity": sev,
            "location_name": loc,
            "elevation_m": elev,
            "slope_deg": slope,
            "geology_notes": "Illustrative demo record summarizing published regional hazard context. Verify against GSI Bhusanket / NRSC Bhuvan.",
            "lat": lat,
            "lon": lon,
            "provenance": "DEMO",
            "is_demo": 1,
        })
    return out


def build_demo_weather_and_rainfall(now: datetime) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate 30 days of simulated observed rainfall + 5 days simulated forecast per district."""
    rng = random.Random(20260815)  # Deterministic monsoon-like illustrative pattern
    observations: list[dict[str, Any]] = []
    rainfall_records: list[dict[str, Any]] = []
    now_iso = now.isoformat()
    today = now.date()

    for dist in DISTRICTS_SEED:
        did = dist["id"]
        rf = float(dist["rain_factor"])
        daily_vals: list[tuple[str, str, float]] = []

        # 30 days simulated historical observed
        for offset in range(-29, 1):
            d = today + timedelta(days=offset)
            wave = max(0.0, math.sin((offset + 30) * 0.42) * 14.0 + 10.0)
            storm = 28.0 if (offset in (-2, -1, 0) and did in ("mandi", "kullu", "kangra", "shimla", "kinnaur", "sirmaur")) else 0.0
            mm = max(0.0, round((wave + storm * 0.65 + rng.uniform(0, 14.0)) * rf * (0.45 if did == "lahaul-spiti" else 1.0), 1))
            daily_vals.append((d.isoformat(), "observed", mm))

        # 5 days simulated forecast
        for offset in range(1, 6):
            d = today + timedelta(days=offset)
            decay = max(0.25, 1.0 - offset * 0.16)
            base_fc = (22.0 if did in ("mandi", "kullu", "kangra", "shimla", "sirmaur") else 9.0) * decay
            mm = max(0.0, round((base_fc + rng.uniform(0, 10.0)) * rf, 1))
            daily_vals.append((d.isoformat(), "forecast", mm))

        running: list[float] = []
        for d_iso, r_type, mm in daily_vals:
            running.append(mm)
            ant_3 = round(sum(running[-3:]), 1)
            ant_7 = round(sum(running[-7:]), 1)
            normal_mm = round(14.0 * rf, 1)
            departure = round(((mm - normal_mm) / max(normal_mm, 1.0)) * 100.0, 1)
            rainfall_records.append({
                "id": _stable_id("rf-demo", f"{did}-{d_iso}-{r_type}"),
                "district_id": did,
                "source_id": "demo_simulator",
                "record_date": d_iso,
                "record_type": r_type,
                "rainfall_mm": mm,
                "normal_rainfall_mm": normal_mm,
                "departure_pct": departure,
                "antecedent_3d_mm": ant_3,
                "antecedent_7d_mm": ant_7,
                "provenance": "DEMO",
                "is_demo": 1,
                "created_at": now_iso,
            })

        today_mm = daily_vals[29][2]
        elev_mid = (dist["elevation_min_m"] + dist["elevation_max_m"]) / 2.0
        temp_c = round(max(4.0, 29.0 - (elev_mid / 230.0) + rng.uniform(-1.5, 1.5)), 1)
        humidity = min(98.0, round(62.0 + min(30.0, today_mm * 0.7) + rng.uniform(-4, 4), 1))
        condition = "Heavy Rain (DEMO)" if today_mm >= 35 else ("Moderate Rain (DEMO)" if today_mm >= 12 else ("Light Rain (DEMO)" if today_mm >= 2.5 else "Partly Cloudy (DEMO)"))

        observations.append({
            "id": _stable_id("wo-demo", did),
            "district_id": did,
            "source_id": "demo_simulator",
            "station_name": f"SIMULATED Station ({dist['hq_town']})",
            "observed_at": now_iso,
            "temperature_c": temp_c,
            "humidity_pct": humidity,
            "wind_speed_kmh": round(rng.uniform(6.0, 24.0), 1),
            "precipitation_mm_1h": round(today_mm / 8.0, 1),
            "precipitation_mm_24h": today_mm,
            "pressure_hpa": round(1012.0 - (elev_mid / 12.0), 1),
            "weather_condition": condition,
            "lat": dist["centroid_lat"],
            "lon": dist["centroid_lon"],
            "raw_payload_json": '{"simulated": true}',
            "provenance": "DEMO",
            "is_demo": 1,
            "created_at": now_iso,
        })

    return observations, rainfall_records


def build_demo_warnings(now: datetime) -> list[dict[str, Any]]:
    now_iso = now.isoformat()
    valid_48h = (now + timedelta(hours=48)).isoformat()
    valid_24h = (now + timedelta(hours=24)).isoformat()
    entries = [
        ("mandi", "ORANGE", "Heavy to Very Heavy Rainfall (DEMO)", "DEMO WARNING: Simulated orange-level rainfall advisory for Mandi valley catchments and NH-3 gorge. Real IMD alerts require api.imd.gov.in access.", valid_48h),
        ("kullu", "ORANGE", "Heavy Rainfall & Debris Runoff Watch (DEMO)", "DEMO WARNING: Simulated advisory illustrating active monsoon monitoring in Beas basin. Verify official IMD Shimla bulletins before travel.", valid_48h),
        ("kangra", "YELLOW", "Heavy Rain at Isolated Places (DEMO)", "DEMO WARNING: Simulated yellow advisory for Dhauladhar foothill belt including Dharamshala and Palampur.", valid_24h),
        ("shimla", "YELLOW", "Thunderstorm & Heavy Rain (DEMO)", "DEMO WARNING: Simulated yellow advisory for Shimla urban slopes and upper Satluj belt.", valid_24h),
        ("kinnaur", "ORANGE", "Rockfall-Triggering Rain / Steep Gorge Watch (DEMO)", "DEMO WARNING: Simulated orange-level advisory for NH-5 Kinnaur steep cliff corridor.", valid_48h),
        ("sirmaur", "YELLOW", "Localized Heavy Rain (DEMO)", "DEMO WARNING: Simulated yellow advisory covering NH-707 Paonta–Shillai corridor.", valid_24h),
        ("hamirpur", "GREEN", "No Active Severe Warning (DEMO)", "DEMO STATUS: Simulated green advisory indicating normal awareness level. Conditions can change rapidly.", valid_24h),
    ]
    return [
        {
            "id": _stable_id("warn-demo", did),
            "external_ref": f"DEMO-IMD-{did.upper()}",
            "district_id": did,
            "source_id": "demo_simulator",
            "warning_type": wtype,
            "severity_color": color,
            "headline": f"[DEMO] {wtype}",
            "description": desc,
            "recommended_action": "Simulated guidance: Check official IMD Shimla (mausam.imd.gov.in) and HPSDMA (1070 / 1077) before mountain travel.",
            "valid_from": now_iso,
            "valid_until": v_until,
            "issued_at": now_iso,
            "provenance": "DEMO",
            "is_demo": 1,
            "is_active": 1,
            "created_at": now_iso,
        }
        for did, color, wtype, desc, v_until in entries
    ]


def build_demo_road_status(now: datetime) -> list[dict[str, Any]]:
    now_iso = now.isoformat()
    statuses = [
        ("nh3-mandi-manali", "RESTRICTED", "[DEMO] Simulated single-lane alternating movement near Pandoh–6 Mile due to illustrative debris clearance. Verify live status with Mandi DEOC (1077) or HP Police."),
        ("nh5-shimla-reckongpeo", "RESTRICTED", "[DEMO] Simulated intermittent rockfall halt simulated near Nigulsari cliff stretch. Do not rely on demo status for travel."),
        ("nh5-parwanoo-shimla", "OPEN", "[DEMO] Simulated open status with caution near Chakki Mod cut-slopes. Always verify officially."),
        ("nh3-manali-keylong", "OPEN", "[DEMO] Simulated open via Atal Tunnel. High-altitude weather shifts rapidly."),
        ("nh3-hamirpur-mandi", "OPEN", "[DEMO] Simulated normal flow; illustrative sample status only."),
        ("nh154-nurpur-mandi", "RESTRICTED", "[DEMO] Simulated caution advisory near Jogindernagar–Kotropi sector."),
        ("nh154a-chamba-bharmour", "RESTRICTED", "[DEMO] Simulated single-lane restriction near Bagga rockfall section."),
        ("nh305-aut-sainj", "CLOSED", "[DEMO] Simulated temporary closure near Jalori Pass due to illustrative mudslide. Check official Kullu DEOC."),
        ("nh505-kaza-gramphu", "UNKNOWN", "[DEMO] Insufficient live official telemetry to assess current closure status on NH-505."),
        ("nh707-paonta-shillai", "RESTRICTED", "[DEMO] Simulated caution near Kachchi Dhang for illustrative purposes."),
    ]
    return [
        {
            "id": _stable_id("rs-demo", seg_id),
            "road_segment_id": seg_id,
            "source_id": "demo_simulator",
            "status": status,
            "summary": summary,
            "official_notice_ref": None,
            "valid_from": now_iso,
            "valid_until": None,
            "provenance": "DEMO",
            "is_demo": 1,
            "updated_at": now_iso,
        }
        for seg_id, status, summary in statuses
    ]


def build_demo_incidents(now: datetime) -> list[dict[str, Any]]:
    rows = [
        ("inc-1", "mandi", "nh3-mandi-manali", "landslide", "HIGH", "[DEMO] Debris slip near 6-Mile (Pandoh)", "Illustrative verified report depicting mud and boulders across one carriageway following simulated overnight rain.", "NH-3, Pandoh–Mandi", 31.674, 77.053, -3, "verified", "demo_seed"),
        ("inc-2", "kinnaur", "nh5-shimla-reckongpeo", "rockfall", "CRITICAL", "[DEMO] Shooting stones near Nigulsari cliff", "Illustrative verified report of recurring rockfall activity. Official road confirmation must come from Kinnaur DEOC.", "NH-5, Nigulsari", 31.564, 77.895, -5, "verified", "demo_seed"),
        ("inc-3", "kullu", "nh305-aut-sainj", "road_blockage", "HIGH", "[DEMO] Mudslide blocking Jalori approach", "Illustrative verified blockage report demonstrating CLOSED corridor visualization.", "NH-305, near Jalori Pass", 31.542, 77.376, -8, "verified", "demo_seed"),
        ("inc-4", "solan", "nh5-parwanoo-shimla", "rockfall", "MODERATE", "[DEMO] Loose scree at Chakki Mod edge", "Sample unverified citizen submission awaiting moderator verification.", "NH-5, Chakki Mod", 30.870, 76.990, -2, "pending", "demo_seed"),
        ("inc-5", "shimla", "nh5-parwanoo-shimla", "road_damage", "MODERATE", "[DEMO] Retaining wall crack near Dhalli", "Sample community report pending field verification by moderator.", "Dhalli bypass, Shimla", 31.107, 77.202, -4, "pending", "demo_seed"),
        ("inc-6", "kangra", "nh154-nurpur-mandi", "heavy_rainfall", "MODERATE", "[DEMO] Intense downpour & surface runoff", "Illustrative verified heavy rainfall observation above Dharamshala road.", "Dharamshala–McLeodganj", 32.226, 76.321, -6, "verified", "demo_seed"),
        ("inc-7", "sirmaur", "nh707-paonta-shillai", "landslide", "HIGH", "[DEMO] Slump affecting NH-707 shoulder", "Illustrative verified incident near Kachchi Dhang curve.", "NH-707, Sataun–Shillai", 30.591, 77.669, -11, "verified", "demo_seed"),
        ("inc-8", "chamba", "nh154a-chamba-bharmour", "rockfall", "HIGH", "[DEMO] Boulders cleared near Banikhet", "Example resolved incident illustrating full moderation lifecycle.", "NH-154A, Banikhet", 32.539, 76.008, -26, "resolved", "demo_seed"),
        ("inc-9", "hamirpur", "nh3-hamirpur-mandi", "flooding", "LOW", "[DEMO] Waterlogging near culvert", "Example unverified community report submitted near Hamirpur.", "NH-3, near Hamirpur", 31.688, 76.526, -1, "pending", "demo_seed"),
        ("inc-10", "bilaspur", "nh3-hamirpur-mandi", "road_damage", "LOW", "[DEMO] Duplicate pothole/drain report", "Example rejected submission demonstrating moderation auditability.", "Bilaspur bypass", 31.344, 76.765, -36, "rejected", "demo_seed"),
    ]
    out = []
    for key, dist, seg, cat, sev, title, desc, label, lat, lon, hrs_ago, vstat, stype in rows:
        obs = (now + timedelta(hours=hrs_ago)).isoformat()
        out.append({
            "id": _stable_id("inc-demo", key),
            "reporter_id": None,
            "district_id": dist,
            "road_segment_id": seg,
            "category": cat,
            "severity": sev,
            "title": title,
            "description": desc,
            "location_label": label,
            "lat": lat,
            "lon": lon,
            "observed_at": obs,
            "contact_preference": "none",
            "reporter_contact": None,
            "verification_status": vstat,
            "source_type": stype,
            "moderator_id": None,
            "moderation_notes": "Demo seed record — clearly marked SIMULATED." if vstat != "pending" else None,
            "moderated_at": obs if vstat != "pending" else None,
            "is_demo": 1,
            "created_at": obs,
            "updated_at": obs,
        })
    return out
