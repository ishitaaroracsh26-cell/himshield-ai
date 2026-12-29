"""Weather intelligence, districts, corridors, risk assessments, alerts, and Copilot APIs."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.api.deps import copilot_rate_limiter, get_client_ip, require_roles
from backend.core.database import get_conn
from backend.ml.ml_baseline import evaluate_ml_readiness
from backend.schemas.api_schemas import CopilotChatRequest, SyncRequest
from backend.services.audit_service import write_audit_log
from backend.services.copilot_service import generate_copilot_response
from backend.services.repository import (
    get_district,
    get_road_segment,
    is_demo_mode_enabled,
    list_data_sources,
    list_districts,
    list_road_segments,
)
from backend.services.risk_service import assess_district, assess_road_segment, compute_all_assessments
from backend.services.sync_service import elevation_adapter, run_sync

router = APIRouter(prefix="/api", tags=["Intelligence & Hazards"])


# --- WEATHER ---
@router.get("/weather/overview")
def weather_overview(district_id: Optional[str] = Query(default=None)):
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    districts = list_districts()
    if district_id:
        districts = [d for d in districts if d["id"] == district_id]

    items = []
    with get_conn() as conn:
        for d in districts:
            # Keep official IMD and supplementary Open-Meteo clearly separated!
            imd_obs = conn.execute(
                "SELECT * FROM weather_observations WHERE district_id = ? AND source_id = 'imd' AND is_demo = 0 ORDER BY observed_at DESC LIMIT 1",
                (d["id"],),
            ).fetchone()
            om_obs = conn.execute(
                "SELECT * FROM weather_observations WHERE district_id = ? AND source_id = 'open_meteo' AND is_demo = 0 ORDER BY observed_at DESC LIMIT 1",
                (d["id"],),
            ).fetchone()
            demo_obs = conn.execute(
                "SELECT * FROM weather_observations WHERE district_id = ? AND is_demo = 1 ORDER BY observed_at DESC LIMIT 1",
                (d["id"],),
            ).fetchone() if include_demo else None
            warns = [dict(r) for r in conn.execute(
                f"SELECT * FROM official_warnings WHERE district_id = ? AND is_active = 1 {demo_clause} ORDER BY is_demo ASC, issued_at DESC",
                (d["id"],),
            ).fetchall()]
            items.append({
                "district_id": d["id"],
                "district_name": d["name"],
                "hq_town": d["hq_town"],
                "official_imd": dict(imd_obs) if imd_obs else None,
                "supplementary_open_meteo": dict(om_obs) if om_obs else None,
                "demo_simulated": dict(demo_obs) if demo_obs else None,
                "warnings": warns,
            })

        sources = {s["id"]: s for s in list_data_sources()}

    return {
        "demo_mode": include_demo,
        "imd_source_status": sources.get("imd"),
        "open_meteo_source_status": sources.get("open_meteo"),
        "districts": items,
        "note": "Official IMD data and supplementary Open-Meteo forecasts are strictly separated. DEMO data is simulated and never represents live IMD warnings.",
    }


@router.get("/weather/rainfall")
def rainfall_series(
    district_id: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=35),
    source_id: Optional[str] = Query(default=None),
):
    include_demo = is_demo_mode_enabled()
    clauses = ["1=1"]
    params: list = []
    if not include_demo:
        clauses.append("is_demo = 0")
    if district_id:
        clauses.append("district_id = ?")
        params.append(district_id)
    if source_id:
        clauses.append("source_id = ?")
        params.append(source_id)
    where = " AND ".join(clauses)

    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT record_date, record_type, source_id, provenance, MAX(is_demo) AS is_demo,
                   ROUND(AVG(rainfall_mm), 1) AS rainfall_mm,
                   ROUND(AVG(antecedent_3d_mm), 1) AS antecedent_3d_mm,
                   ROUND(AVG(antecedent_7d_mm), 1) AS antecedent_7d_mm
            FROM rainfall_records
            WHERE {where}
            GROUP BY record_date, record_type, source_id, provenance
            ORDER BY record_date ASC
            """,
            tuple(params),
        ).fetchall()
    data = [dict(r) for r in rows]
    return {"demo_mode": include_demo, "district_id": district_id, "records": data[-(days + 10):]}


@router.get("/weather/warnings")
def active_warnings(district_id: Optional[str] = Query(default=None)):
    include_demo = is_demo_mode_enabled()
    clauses = ["is_active = 1"]
    params: list = []
    if not include_demo:
        clauses.append("is_demo = 0")
    if district_id:
        clauses.append("district_id = ?")
        params.append(district_id)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM official_warnings WHERE {' AND '.join(clauses)} ORDER BY is_demo ASC, issued_at DESC",
            tuple(params),
        ).fetchall()
    return {
        "demo_mode": include_demo,
        "warnings": [dict(r) for r in rows],
    }


@router.post("/weather/sync")
async def trigger_public_weather_sync(payload: SyncRequest):
    """Allow refreshing public Open-Meteo and checking provider health safely."""
    safe_sources = [s for s in (payload.source_ids or ["imd", "open_meteo", "gsi", "nrsc_bhuvan", "hpsdma"]) if s in ("imd", "open_meteo", "gsi", "nrsc_bhuvan", "hpsdma", "nasa_earthdata")]
    results = await run_sync(safe_sources, triggered_by="manual_sync", include_live_open_meteo=payload.include_live_open_meteo)
    return {"results": results}


@router.get("/elevation")
async def lookup_elevation(lat: float = Query(ge=30.0, le=33.8), lon: float = Query(ge=75.2, le=79.5)):
    res = await elevation_adapter.lookup_point(lat, lon)
    return {"status": res.status, "data": res.data, "error": res.error_message, "provenance": res.provenance}


# --- DISTRICTS ---
@router.get("/districts")
def get_all_districts():
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    districts = list_districts()
    out = []
    with get_conn() as conn:
        for d in districts:
            a = assess_district(d["id"], persist=False)
            obs = conn.execute(
                f"""
                SELECT * FROM weather_observations WHERE district_id = ? {demo_clause}
                ORDER BY CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'SUPPLEMENTARY' THEN 2 ELSE 3 END, observed_at DESC LIMIT 1
                """,
                (d["id"],),
            ).fetchone()
            warn = conn.execute(
                f"SELECT * FROM official_warnings WHERE district_id = ? AND is_active = 1 {demo_clause} ORDER BY is_demo ASC, issued_at DESC LIMIT 1",
                (d["id"],),
            ).fetchone()
            inc_c = conn.execute(
                f"SELECT COUNT(*) AS c FROM incidents WHERE district_id = ? AND verification_status IN ('verified', 'pending') {demo_clause}",
                (d["id"],),
            ).fetchone()["c"]
            hist_c = conn.execute(
                f"SELECT COUNT(*) AS c FROM landslide_inventory WHERE district_id = ? {demo_clause}",
                (d["id"],),
            ).fetchone()["c"]
            out.append({
                **{k: v for k, v in d.items() if k != "boundary_geojson"},
                "latest_weather": dict(obs) if obs else None,
                "top_warning": dict(warn) if warn else None,
                "risk_assessment": a,
                "active_incidents_count": int(inc_c),
                "historical_landslides_count": int(hist_c),
            })
    return {"demo_mode": include_demo, "districts": out}


@router.get("/districts/{district_id}")
def get_district_detail(district_id: str):
    d = get_district(district_id)
    if not d:
        raise HTTPException(status_code=404, detail=f"District '{district_id}' not found.")
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"

    with get_conn() as conn:
        obs_all = [dict(r) for r in conn.execute(
            f"SELECT * FROM weather_observations WHERE district_id = ? {demo_clause} ORDER BY observed_at DESC LIMIT 5",
            (district_id,),
        ).fetchall()]
        warnings = [dict(r) for r in conn.execute(
            f"SELECT * FROM official_warnings WHERE district_id = ? AND is_active = 1 {demo_clause} ORDER BY is_demo ASC, issued_at DESC",
            (district_id,),
        ).fetchall()]
        rainfall = [dict(r) for r in conn.execute(
            f"SELECT * FROM rainfall_records WHERE district_id = ? {demo_clause} ORDER BY record_date ASC",
            (district_id,),
        ).fetchall()]
        incidents = [dict(r) for r in conn.execute(
            f"SELECT * FROM incidents WHERE district_id = ? AND verification_status != 'rejected' {demo_clause} ORDER BY observed_at DESC",
            (district_id,),
        ).fetchall()]
        inventory = [dict(r) for r in conn.execute(
            f"SELECT * FROM landslide_inventory WHERE district_id = ? {demo_clause} ORDER BY year DESC",
            (district_id,),
        ).fetchall()]

    all_segs = list_road_segments()
    district_roads = [s for s in all_segs if district_id in (s.get("district_ids") or [])]
    assessment = assess_district(district_id, persist=False)

    return {
        "demo_mode": include_demo,
        "district": d,
        "risk_assessment": assessment,
        "weather_observations": obs_all,
        "warnings": warnings,
        "rainfall_trend": rainfall[-35:],
        "incidents": incidents,
        "historical_landslides": inventory,
        "corridors": [
            {
                "id": s["id"],
                "highway_code": s["highway_code"],
                "segment_name": s["segment_name"],
                "terrain_susceptibility": s["terrain_susceptibility"],
                "length_km": s["length_km"],
            }
            for s in district_roads
        ],
    }


# --- CORRIDORS (Mountain Highway Risk Navigator) ---
@router.get("/corridors")
def get_corridors(highway_code: Optional[str] = Query(default=None)):
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    segments = list_road_segments()
    if highway_code:
        segments = [s for s in segments if s["highway_code"].lower() == highway_code.lower()]

    out = []
    with get_conn() as conn:
        for s in segments:
            rs = conn.execute(
                f"SELECT * FROM road_status WHERE road_segment_id = ? {demo_clause} ORDER BY updated_at DESC LIMIT 1",
                (s["id"],),
            ).fetchone()
            verified_inc = [dict(r) for r in conn.execute(
                f"SELECT * FROM incidents WHERE road_segment_id = ? AND verification_status = 'verified' {demo_clause} ORDER BY observed_at DESC",
                (s["id"],),
            ).fetchall()]
            pending_inc_count = conn.execute(
                f"SELECT COUNT(*) AS c FROM incidents WHERE road_segment_id = ? AND verification_status = 'pending' {demo_clause}",
                (s["id"],),
            ).fetchone()["c"]
            hist_pts = [dict(r) for r in conn.execute(
                f"SELECT * FROM landslide_inventory WHERE road_segment_id = ? {demo_clause} ORDER BY year DESC",
                (s["id"],),
            ).fetchall()]
            d_ids = s.get("district_ids") or []
            ph = ",".join("?" for _ in d_ids)
            warns = [dict(r) for r in conn.execute(
                f"SELECT * FROM official_warnings WHERE district_id IN ({ph}) AND is_active = 1 {demo_clause} ORDER BY is_demo ASC",
                tuple(d_ids),
            ).fetchall()] if d_ids else []
            assessment = assess_road_segment(s["id"], persist=False)
            out.append({
                **s,
                "road_status": dict(rs) if rs else {"status": "UNKNOWN", "summary": "Insufficient live official data to determine current closure status.", "provenance": "UNKNOWN", "is_demo": False, "updated_at": None},
                "verified_incidents": verified_inc,
                "pending_reports_count": int(pending_inc_count),
                "historical_landslides": hist_pts,
                "nearby_warnings": warns,
                "risk_assessment": assessment,
            })

    return {
        "demo_mode": include_demo,
        "corridors": out,
        "safety_notice": (
            "HimShield AI does NOT certify any highway as safe or invent alternate routes. "
            "Always confirm active road closures with HPSDMA (1070 / 1077), HP Police, PWD, or BRO."
        ),
    }


@router.get("/corridors/compare")
def compare_corridors(ids: str = Query(..., description="Comma-separated road_segment_ids")):
    wanted = [x.strip() for x in ids.split(",") if x.strip()][:4]
    if not wanted:
        raise HTTPException(status_code=400, detail="Provide at least one road segment ID.")
    all_data = get_corridors(highway_code=None)["corridors"]
    selected = [c for c in all_data if c["id"] in wanted]
    if not selected:
        raise HTTPException(status_code=404, detail="No matching road corridors found.")
    return {
        "compared": selected,
        "note": "Comparison shows available hazard & closure records only — it does NOT automatically recommend a route as safe.",
    }


# --- RISK ENGINE ---
@router.get("/risk/assessments")
def list_risk_assessments(target_type: Optional[str] = Query(default=None)):
    result = compute_all_assessments(persist=False)
    if target_type == "district":
        return {"assessments": result["districts"]}
    if target_type == "road_segment":
        return {"assessments": result["road_segments"]}
    return result


@router.get("/risk/model-status")
def risk_model_status():
    with get_conn() as conn:
        non_demo_hist = conn.execute("SELECT COUNT(*) AS c FROM landslide_inventory WHERE is_demo = 0").fetchone()["c"]
        non_demo_inc = conn.execute("SELECT COUNT(*) AS c FROM incidents WHERE is_demo = 0 AND verification_status = 'verified'").fetchone()["c"]
    ml_info = evaluate_ml_readiness([])
    ml_info["verified_non_demo_inventory"] = int(non_demo_hist)
    ml_info["verified_non_demo_incidents"] = int(non_demo_inc)
    return ml_info


# --- ALERTS / NOTIFICATIONS ---
@router.get("/alerts")
def list_alerts(
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    include_official_only: bool = Query(default=False),
):
    include_demo = is_demo_mode_enabled()
    clauses = ["1=1"]
    params: list = []
    if not include_demo:
        clauses.append("is_demo = 0")
    if category:
        clauses.append("alert_category = ?")
        params.append(category)
    if severity:
        clauses.append("severity = ?")
        params.append(severity)
    if include_official_only:
        clauses.append("is_official = 1")

    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM notifications WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT 100",
            tuple(params),
        ).fetchall()
    return {"demo_mode": include_demo, "alerts": [dict(r) for r in rows]}


# --- DATA SOURCES ---
@router.get("/data-sources")
def public_data_sources():
    sources = list_data_sources()
    with get_conn() as conn:
        logs = [dict(r) for r in conn.execute("SELECT * FROM api_sync_logs ORDER BY started_at DESC LIMIT 25").fetchall()]
    return {"sources": sources, "recent_sync_logs": logs}


# --- COPILOT (Google Gemini Backend Proxy) ---
@router.post("/copilot/chat")
async def copilot_chat(payload: CopilotChatRequest, request: Request):
    ip = get_client_ip(request)
    allowed, retry = copilot_rate_limiter.check(f"copilot:{ip}")
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Copilot rate limit exceeded. Retry in {retry}s.")

    reply = await generate_copilot_response(
        message=payload.message,
        district_id=payload.district_id,
        road_segment_id=payload.road_segment_id,
        history=[h.model_dump() for h in payload.history],
    )
    return reply
