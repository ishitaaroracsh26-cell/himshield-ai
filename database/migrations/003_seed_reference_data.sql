-- =============================================================================
-- HIMSHIELD AI — Migration 003: Reference Data Seed (PostGIS)
-- Contains 12 Himachal Pradesh districts & verified provider metadata.
-- Note: Coordinates are approximate district headquarters centroids.
-- =============================================================================

INSERT INTO app_settings (key, value_json)
VALUES
    ('demo_mode', '{"enabled": true, "banner": "Simulated DEMO data is active alongside any live public feeds."}'::jsonb)
ON CONFLICT (key) DO NOTHING;

INSERT INTO data_sources (id, name, category, official_status, base_url, docs_url, access_model, requires_credentials, attribution_text, notes)
VALUES
    ('imd', 'India Meteorological Department (IMD)', 'weather', 'OFFICIAL_GOV', 'https://api.imd.gov.in/api/v1', 'https://api.imd.gov.in/public/api_reference.html', 'api_key_jwt_and_ip_whitelist', TRUE, 'India Meteorological Department (Ministry of Earth Sciences, GoI)', 'Requires registration on IMD API portal, API key / JWT token, and static IP whitelisting.'),
    ('open_meteo', 'Open-Meteo Weather API', 'weather', 'PUBLIC_OPEN', 'https://api.open-meteo.com/v1', 'https://open-meteo.com/en/docs', 'public_no_key', FALSE, 'Open-Meteo.com (CC BY 4.0) — Supplementary, NOT official IMD', 'Free non-commercial forecast/current weather endpoint. Always labelled separately from official IMD data.'),
    ('gsi', 'Geological Survey of India (Bhusanket / Bhukosh)', 'hazard_inventory', 'OFFICIAL_GOV', 'https://bhusanket.gsi.gov.in', 'https://gsi.gov.in/landslide-hazard/', 'portal_only_no_public_rest', FALSE, 'Geological Survey of India (NLSM / Bhusanket)', 'No unrestricted public REST JSON API. Integrate via official downloads, OGC services or MoU.'),
    ('nrsc_bhuvan', 'ISRO / NRSC Bhuvan Landslide Atlas', 'hazard_inventory', 'OFFICIAL_GOV', 'https://bhuvan.nrsc.gov.in', 'https://www.nrsc.gov.in/nrscnew/Apps_DMS.php', 'ogc_wms_wfs_selective', FALSE, 'ISRO / NRSC Bhuvan Disaster Services', 'Offers select WMS/WFS layers and Landslide Atlas reports. Programmatic ingestion depends on layer access.'),
    ('hpsdma', 'Himachal Pradesh SDMA (SEOC)', 'disaster_mgmt', 'OFFICIAL_GOV', 'https://sdma.hp.gov.in', 'https://sdma.hp.gov.in/', 'portal_only_no_public_rest', FALSE, 'Himachal Pradesh State Disaster Management Authority (SEOC 1070 / DEOC 1077)', 'No public documented REST API for live road closures. Official notices should be cross-checked directly.'),
    ('osm_overpass', 'OpenStreetMap / Overpass API', 'geospatial', 'PUBLIC_OPEN', 'https://overpass-api.de/api/interpreter', 'https://www.openstreetmap.org/', 'public_rate_limited_cached', FALSE, '© OpenStreetMap contributors (ODbL)', 'Use polite User-Agent and caching. Respect Overpass fair-use rate limits.'),
    ('open_elevation', 'Open-Elevation API', 'elevation', 'PUBLIC_OPEN', 'https://api.open-elevation.com/api/v1/lookup', 'https://open-elevation.com/', 'public_best_effort', FALSE, 'Open-Elevation (SRTM-derived context)', 'Coarse elevation context only; NOT a substitute for high-resolution LiDAR/DEM geotechnical surveys.'),
    ('nasa_earthdata', 'NASA Earthdata (IMERG / Landslide)', 'satellite', 'RESEARCH_GATED', 'https://urs.earthdata.nasa.gov', 'https://www.earthdata.nasa.gov/', 'bearer_token_required', TRUE, 'NASA Earthdata / GES DISC', 'Optional research-grade satellite precipitation/environmental products. Requires Earthdata login token.'),
    ('gemini', 'Google Gemini API', 'ai', 'INTERNAL_MODEL', 'https://generativelanguage.googleapis.com/v1beta', 'https://ai.google.dev/gemini-api/docs', 'backend_api_key_only', TRUE, 'Google Gemini (Conversational Synthesis Only)', 'Used ONLY to summarize retrieved facts and explain factors — never as a certified hazard predictor.'),
    ('himshield_risk_engine', 'HimShield Explainable Risk Engine', 'internal', 'INTERNAL_MODEL', NULL, NULL, 'internal_python_module', FALSE, 'HimShield AI Transparent Baseline Model (Uncalibrated Index)', 'Outputs relative hazard index (0–100), NOT calibrated landslide probability.'),
    ('demo_simulator', 'HimShield Demo Data Simulator', 'internal', 'DEMO_SIMULATED', NULL, NULL, 'local_seed', FALSE, 'SIMULATED DEMO DATA — NOT OFFICIAL OR LIVE', 'Used exclusively for hackathon demonstration and offline testing.')
ON CONFLICT (id) DO NOTHING;

INSERT INTO districts (id, name, code, hq_town, division, area_sq_km, population_2011, elevation_min_m, elevation_max_m, mean_slope_deg, deoc_phone, centroid, susceptibility_notes, data_provenance)
VALUES
    ('shimla', 'Shimla', 'HP-SHM', 'Shimla', 'Shimla', 5131, 814010, 600, 4500, 29.4, '0177-2800880', ST_SetSRID(ST_MakePoint(77.1734, 31.1048), 4326)::geography, 'Steep road-cut slopes along NH-5, Shimla town urban drainage slopes, and Rampur–Satluj valley corridors.', 'DEMO'),
    ('kullu', 'Kullu', 'HP-KUL', 'Kullu', 'Mandi', 5503, 437903, 950, 6000, 33.1, '01902-225630', ST_SetSRID(ST_MakePoint(77.1095, 31.9579), 4326)::geography, 'Beas gorge hillslopes, NH-3 Pandoh–Manali corridor, and Jalori Pass approaches prone to monsoon debris slides.', 'DEMO'),
    ('mandi', 'Mandi', 'HP-MND', 'Mandi', 'Mandi', 3950, 999777, 550, 4000, 27.2, '01905-226201', ST_SetSRID(ST_MakePoint(76.9318, 31.5892), 4326)::geography, 'NH-3 Mandi–Aut gorge and NH-154 Jogindernagar valley cuts frequently affected during intense rainfall spells.', 'DEMO'),
    ('kangra', 'Kangra', 'HP-KNG', 'Dharamshala', 'Kangra', 5739, 1510075, 427, 5000, 24.5, '01892-229050', ST_SetSRID(ST_MakePoint(76.3234, 32.2190), 4326)::geography, 'Dhauladhar foothills experience high orographic rainfall; steep upper catchments above Dharamshala, Palampur, and Baijnath.', 'DEMO'),
    ('chamba', 'Chamba', 'HP-CHB', 'Chamba', 'Kangra', 6528, 519080, 600, 6400, 34.0, '01899-226951', ST_SetSRID(ST_MakePoint(76.1258, 32.5534), 4326)::geography, 'Ravi valley and NH-154A Banikhet–Chamba–Bharmour corridor feature fractured phyllites and high rockfall exposure.', 'DEMO'),
    ('kinnaur', 'Kinnaur', 'HP-KNR', 'Reckong Peo', 'Shimla', 6401, 84121, 1400, 6816, 36.8, '01786-223151', ST_SetSRID(ST_MakePoint(78.2712, 31.5405), 4326)::geography, 'Satluj valley NH-5 steep rocky cliffs (Nigulsari, Wangtoo, Tapri) with active rockfall, freeze-thaw, and slope instability.', 'DEMO'),
    ('lahaul-spiti', 'Lahaul-Spiti', 'HP-LHS', 'Keylong', 'Mandi', 13841, 31564, 2400, 6600, 31.5, '01900-202509', ST_SetSRID(ST_MakePoint(77.0320, 32.5711), 4326)::geography, 'High-altitude cold desert and glacial terrain along NH-3/NH-505; avalanches, loose scree, and Kunzum/Gramphu nallah hazards.', 'DEMO'),
    ('hamirpur', 'Hamirpur', 'HP-HMR', 'Hamirpur', 'Mandi', 1118, 454768, 400, 1250, 15.8, '01972-221277', ST_SetSRID(ST_MakePoint(76.5213, 31.6862), 4326)::geography, 'Lower Siwalik rolling hills; generally lower relief than Greater Himalaya but localized road-cut slips and flash runoff occur.', 'DEMO'),
    ('bilaspur', 'Bilaspur', 'HP-BLS', 'Bilaspur', 'Mandi', 1167, 381956, 320, 1980, 18.4, '01978-224901', ST_SetSRID(ST_MakePoint(76.7623, 31.3422), 4326)::geography, 'Lower hills and reservoir margins around Govind Sagar with localized embankment/road-widening slope failures.', 'DEMO'),
    ('solan', 'Solan', 'HP-SOL', 'Solan', 'Shimla', 1936, 580320, 300, 2200, 22.9, '01792-220882', ST_SetSRID(ST_MakePoint(77.0967, 30.9045), 4326)::geography, 'NH-5 Parwanoo–Solan corridor traverses fractured Krol/Subathu rocks with engineered and natural cut-slope hazards.', 'DEMO'),
    ('sirmaur', 'Sirmaur', 'HP-SRM', 'Nahan', 'Shimla', 2825, 529855, 300, 3647, 25.1, '01702-226401', ST_SetSRID(ST_MakePoint(77.2956, 30.5596), 4326)::geography, 'NH-707 Paonta Sahib–Shillai corridor crosses steep limestone/shale zones with recurring monsoon slips.', 'DEMO'),
    ('una', 'Una', 'HP-UNA', 'Una', 'Kangra', 1540, 521173, 300, 1200, 10.6, '01975-225045', ST_SetSRID(ST_MakePoint(76.2711, 31.4685), 4326)::geography, 'Swan valley plains and low Siwalik fringe; primary hazards are localized flooding/choe surges rather than deep landslides.', 'DEMO')
ON CONFLICT (id) DO NOTHING;

INSERT INTO alert_rules (name, rule_type, condition_json, severity_output, is_enabled, email_notify)
VALUES
    ('Official IMD Red/Orange Warning Relay', 'official_warning_passthrough', '{"severity_color": ["RED", "ORANGE"]}'::jsonb, 'CRITICAL', TRUE, TRUE),
    ('Model Index VERY HIGH Advisory (Non-Official)', 'model_risk_category', '{"risk_category": ["VERY HIGH"], "label_official": false}'::jsonb, 'HIGH', TRUE, FALSE),
    ('Data Provider Stale/Unavailable Alert', 'stale_data_source', '{"max_age_minutes": 180}'::jsonb, 'INFO', TRUE, FALSE),
    ('Newly Verified Incident Broadcast', 'incident_verification', '{"verification_status": ["verified"]}'::jsonb, 'MODERATE', TRUE, FALSE);
