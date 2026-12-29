"""Risk assessment service computing district & corridor assessments from DB data."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.database import get_conn
from backend.ml.risk_engine import compute_risk_assessment
from backend.services.repository import (
    get_district,
    get_road_segment,
    is_demo_mode_enabled,
    list_districts,
    list_road_segments,
)


WARNING_RANK = {"GREEN": 0, "YELLOW": 1, "ORANGE": 2, "RED": 3}


def _latest_observation(conn, district_id: str, include_demo: bool) -> Optional[dict[str, Any]]:
    demo_clause = "" if include_demo else "AND is_demo = 0"
    # Prefer OFFICIAL (IMD) -> SUPPLEMENTARY (Open-Meteo) -> DEMO
    row = conn.execute(
        f"""
        SELECT * FROM weather_observations
        WHERE district_id = ? {demo_clause}
        ORDER BY
            CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'OBSERVED' THEN 2 WHEN 'SUPPLEMENTARY' THEN 3 ELSE 4 END ASC,
            observed_at DESC
        LIMIT 1
        """,
        (district_id,),
    ).fetchone()
    return dict(row) if row else None


def _rainfall_summary(conn, district_id: str, include_demo: bool) -> dict[str, Any]:
    demo_clause = "" if include_demo else "AND is_demo = 0"
    # Pick highest-priority source that has records
    src_row = conn.execute(
        f"""
        SELECT source_id, provenance, is_demo FROM rainfall_records
        WHERE district_id = ? {demo_clause}
        ORDER BY
            CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'OBSERVED' THEN 2 WHEN 'SUPPLEMENTARY' THEN 3 ELSE 4 END ASC,
            record_date DESC
        LIMIT 1
        """,
        (district_id,),
    ).fetchone()
    if not src_row:
        return {"rain_24h": None, "ant_7d": None, "fc_48h": None, "meta": {"source": "Unavailable", "provenance": "UNKNOWN", "is_demo": False}}

    sid = src_row["source_id"]
    prov = src_row["provenance"]
    is_d = bool(src_row["is_demo"])

    obs_rows = conn.execute(
        """
        SELECT rainfall_mm, antecedent_7d_mm, record_date FROM rainfall_records
        WHERE district_id = ? AND source_id = ? AND record_type = 'observed'
        ORDER BY record_date DESC LIMIT 7
        """,
        (district_id, sid),
    ).fetchall()
    fc_rows = conn.execute(
        """
        SELECT rainfall_mm FROM rainfall_records
        WHERE district_id = ? AND source_id = ? AND record_type = 'forecast'
        ORDER BY record_date ASC LIMIT 2
        """,
        (district_id, sid),
    ).fetchall()

    rain_24h = float(obs_rows[0]["rainfall_mm"]) if obs_rows else None
    if obs_rows and obs_rows[0]["antecedent_7d_mm"] is not None:
        ant_7d = float(obs_rows[0]["antecedent_7d_mm"])
    elif obs_rows:
        ant_7d = round(sum(float(r["rainfall_mm"]) for r in obs_rows), 1)
    else:
        ant_7d = None

    fc_48h = round(sum(float(r["rainfall_mm"]) for r in fc_rows), 1) if fc_rows else None
    source_label = {
        "imd": "IMD District Rainfall",
        "open_meteo": "Open-Meteo (Supplementary)",
        "demo_simulator": "Simulated Rainfall (DEMO)",
    }.get(sid, sid)

    return {
        "rain_24h": rain_24h,
        "ant_7d": ant_7d,
        "fc_48h": fc_48h,
        "meta": {"source": source_label, "provenance": prov, "is_demo": is_d},
    }


def _highest_warning(conn, district_ids: list[str], include_demo: bool) -> Optional[dict[str, Any]]:
    if not district_ids:
        return None
    placeholders = ",".join("?" for _ in district_ids)
    demo_clause = "" if include_demo else "AND is_demo = 0"
    rows = conn.execute(
        f"""
        SELECT * FROM official_warnings
        WHERE district_id IN ({placeholders}) AND is_active = 1 {demo_clause}
        ORDER BY CASE provenance WHEN 'OFFICIAL' THEN 0 ELSE 1 END ASC
        """,
        tuple(district_ids),
    ).fetchall()
    if not rows:
        return None
    # Prefer official warnings if any exist; otherwise highest severity demo warning
    official = [dict(r) for r in rows if not r["is_demo"]]
    pool = official if official else [dict(r) for r in rows]
    return max(pool, key=lambda w: WARNING_RANK.get(w["severity_color"], 0))


def assess_district(district_id: str, persist: bool = False) -> Optional[dict[str, Any]]:
    dist = get_district(district_id)
    if not dist:
        return None
    include_demo = is_demo_mode_enabled()

    with get_conn() as conn:
        rf = _rainfall_summary(conn, district_id, include_demo)
        warn = _highest_warning(conn, [district_id], include_demo)
        demo_clause = "" if include_demo else "AND is_demo = 0"

        hist_row = conn.execute(
            f"SELECT COUNT(*) AS c, MAX(is_demo) AS any_demo FROM landslide_inventory WHERE district_id = ? {demo_clause}",
            (district_id,),
        ).fetchone()
        hist_count = int(hist_row["c"]) if hist_row and (include_demo or hist_row["c"] > 0) else (0 if include_demo else None)

        inc_row = conn.execute(
            f"""
            SELECT COUNT(*) AS c, MAX(is_demo) AS any_demo FROM incidents
            WHERE district_id = ? AND verification_status = 'verified' {demo_clause}
            """,
            (district_id,),
        ).fetchone()
        inc_count = int(inc_row["c"]) if inc_row else 0

        # Derive district terrain susceptibility class from mean slope & polygons
        poly_row = conn.execute(
            f"""
            SELECT susceptibility_class, provenance, is_demo FROM terrain_layers
            WHERE district_id = ? AND layer_type = 'susceptibility_polygon' {demo_clause}
            ORDER BY CASE susceptibility_class WHEN 'VERY HIGH' THEN 4 WHEN 'HIGH' THEN 3 WHEN 'MODERATE' THEN 2 WHEN 'LOW' THEN 1 ELSE 0 END DESC
            LIMIT 1
            """,
            (district_id,),
        ).fetchone()

    s_class = poly_row["susceptibility_class"] if poly_row else None
    terrain_meta = {
        "source": "DEMO Susceptibility Layer + Ref Slope" if (poly_row and poly_row["is_demo"]) else "Regional Slope Reference",
        "provenance": poly_row["provenance"] if poly_row else "DEMO",
        "is_demo": bool(poly_row["is_demo"]) if poly_row else True,
    }
    if not include_demo and not poly_row:
        terrain_meta = {"source": "Unavailable", "provenance": "UNKNOWN", "is_demo": False}
        s_class = None

    assessment = compute_risk_assessment(
        target_type="district",
        target_id=district_id,
        rain_24h_mm=rf["rain_24h"],
        rain_24h_meta=rf["meta"],
        antecedent_7d_mm=rf["ant_7d"],
        antecedent_7d_meta=rf["meta"],
        forecast_48h_mm=rf["fc_48h"],
        forecast_48h_meta=rf["meta"],
        mean_slope_deg=dist["mean_slope_deg"] if (include_demo or dist.get("data_provenance") != "DEMO") else None,
        susceptibility_class=s_class,
        terrain_meta=terrain_meta,
        historical_count=hist_count,
        historical_meta={
            "source": "DEMO Landslide Inventory" if include_demo else "Verified Inventory",
            "provenance": "DEMO" if (hist_row and hist_row["any_demo"]) else "OBSERVED",
            "is_demo": bool(hist_row and hist_row["any_demo"]),
        },
        warning_color=warn["severity_color"] if warn else None,
        warning_meta={
            "source": "Official IMD Warning" if (warn and not warn["is_demo"]) else ("DEMO Warning" if warn else "Unavailable"),
            "provenance": warn["provenance"] if warn else "UNKNOWN",
            "is_demo": bool(warn["is_demo"]) if warn else False,
        },
        verified_incident_count=inc_count,
        incident_meta={
            "source": "Verified Incident Log" + (" (incl. DEMO)" if (inc_row and inc_row["any_demo"]) else ""),
            "provenance": "DEMO" if (inc_row and inc_row["any_demo"]) else "OBSERVED",
            "is_demo": bool(inc_row and inc_row["any_demo"]),
        },
    )
    assessment["target_name"] = dist["name"]

    if persist:
        _persist_assessment(assessment)
    return assessment


def assess_road_segment(segment_id: str, persist: bool = False) -> Optional[dict[str, Any]]:
    seg = get_road_segment(segment_id)
    if not seg:
        return None
    include_demo = is_demo_mode_enabled()
    district_ids: list[str] = seg.get("district_ids") or []

    with get_conn() as conn:
        demo_clause = "" if include_demo else "AND is_demo = 0"
        rf_list = [_rainfall_summary(conn, did, include_demo) for did in district_ids]
        valid_r24 = [r["rain_24h"] for r in rf_list if r["rain_24h"] is not None]
        valid_a7 = [r["ant_7d"] for r in rf_list if r["ant_7d"] is not None]
        valid_f48 = [r["fc_48h"] for r in rf_list if r["fc_48h"] is not None]
        rf_meta = next((r["meta"] for r in rf_list if r["rain_24h"] is not None), {"source": "Unavailable", "provenance": "UNKNOWN", "is_demo": False})

        warn = _highest_warning(conn, district_ids, include_demo)
        hist_row = conn.execute(
            f"SELECT COUNT(*) AS c, MAX(is_demo) AS any_demo FROM landslide_inventory WHERE road_segment_id = ? {demo_clause}",
            (segment_id,),
        ).fetchone()
        inc_row = conn.execute(
            f"""
            SELECT COUNT(*) AS c, MAX(is_demo) AS any_demo FROM incidents
            WHERE road_segment_id = ? AND verification_status = 'verified' {demo_clause}
            """,
            (segment_id,),
        ).fetchone()

        # Estimate corridor slope from linked districts
        if district_ids:
            ph = ",".join("?" for _ in district_ids)
            slope_row = conn.execute(f"SELECT AVG(mean_slope_deg) AS s FROM districts WHERE id IN ({ph})", tuple(district_ids)).fetchone()
            avg_slope = float(slope_row["s"]) if slope_row and slope_row["s"] is not None else None
        else:
            avg_slope = None

    hist_count = int(hist_row["c"]) if hist_row and (include_demo or hist_row["c"] > 0) else (0 if include_demo else None)
    inc_count = int(inc_row["c"]) if inc_row else 0

    assessment = compute_risk_assessment(
        target_type="road_segment",
        target_id=segment_id,
        rain_24h_mm=max(valid_r24) if valid_r24 else None,
        rain_24h_meta=rf_meta,
        antecedent_7d_mm=max(valid_a7) if valid_a7 else None,
        antecedent_7d_meta=rf_meta,
        forecast_48h_mm=max(valid_f48) if valid_f48 else None,
        forecast_48h_meta=rf_meta,
        mean_slope_deg=avg_slope if include_demo else None,
        susceptibility_class=seg["terrain_susceptibility"] if include_demo else None,
        terrain_meta={
            "source": "DEMO Corridor Terrain Context" if include_demo else "Unavailable",
            "provenance": "DEMO" if include_demo else "UNKNOWN",
            "is_demo": include_demo,
        },
        historical_count=hist_count,
        historical_meta={
            "source": "DEMO Landslide Inventory" if (hist_row and hist_row["any_demo"]) else "Verified Inventory",
            "provenance": "DEMO" if (hist_row and hist_row["any_demo"]) else "OBSERVED",
            "is_demo": bool(hist_row and hist_row["any_demo"]),
        },
        warning_color=warn["severity_color"] if warn else None,
        warning_meta={
            "source": "Official IMD Warning" if (warn and not warn["is_demo"]) else ("DEMO Warning" if warn else "Unavailable"),
            "provenance": warn["provenance"] if warn else "UNKNOWN",
            "is_demo": bool(warn["is_demo"]) if warn else False,
        },
        verified_incident_count=inc_count,
        incident_meta={
            "source": "Verified Corridor Incidents" + (" (incl. DEMO)" if (inc_row and inc_row["any_demo"]) else ""),
            "provenance": "DEMO" if (inc_row and inc_row["any_demo"]) else "OBSERVED",
            "is_demo": bool(inc_row and inc_row["any_demo"]),
        },
    )
    assessment["target_name"] = f"{seg['highway_code']}: {seg['segment_name']}"

    if persist:
        _persist_assessment(assessment)
    return assessment


def _persist_assessment(a: dict[str, Any]) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO risk_assessments
                (id, target_type, target_id, model_version, risk_category, risk_score,
                 is_probability, threshold_calibrated, data_completeness_pct, uncertainty_level,
                 contributing_factors_json, source_provenance_json, explanation,
                 includes_demo_data, assessed_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                a["target_type"],
                a["target_id"],
                a["model_version"],
                a["risk_category"],
                a["risk_score"],
                0,
                0,
                a["data_completeness_pct"],
                a["uncertainty_level"],
                json.dumps(a["contributing_factors"]),
                json.dumps(a["source_provenance"]),
                a["explanation"],
                1 if a["includes_demo_data"] else 0,
                a["assessed_at"],
                now_iso,
            ),
        )


def compute_all_assessments(persist: bool = True) -> dict[str, Any]:
    districts = [assess_district(d["id"], persist=persist) for d in list_districts()]
    segments = [assess_road_segment(s["id"], persist=persist) for s in list_road_segments()]
    return {
        "districts": [x for x in districts if x],
        "road_segments": [x for x in segments if x],
    }
