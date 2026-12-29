"""Transparent Explainable Landslide Hazard Index (Baseline Model v1.0).

STRICT SCIENTIFIC & SAFETY PRINCIPLES:
1. Outputs a RELATIVE HAZARD INDEX (0–100), NOT a calibrated probability.
   `is_probability` is ALWAYS False unless a formally validated & calibrated
   statistical/ML model trained on verified local inventories is deployed.
2. Does NOT invent universal rainfall thresholds. Because officially validated
   district-specific rainfall-intensity/duration (I-D) thresholds for every HP
   district are not loaded here, `threshold_calibrated` is ALWAYS False and the
   continuous scaling below is documented solely as a transparent comparative heuristic.
3. If critical inputs are insufficient (< 40% total weight available), the engine
   MUST return `risk_category = "UNKNOWN"` and `risk_score = None`.
4. Every contributing factor reports its provenance, raw value, weight, score,
   and whether real data or DEMO data supplied it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


MODEL_VERSION = "himshield-baseline-index-v1.0-uncalibrated"

# Explicit transparent factor weights summing to 1.0
FACTOR_WEIGHTS = {
    "recent_rainfall_24h": 0.22,
    "antecedent_rainfall_7d": 0.16,
    "forecast_rainfall_48h": 0.10,
    "terrain_slope_susceptibility": 0.18,
    "historical_landslide_density": 0.12,
    "official_warning_level": 0.12,
    "verified_active_incidents": 0.10,
}

SUSCEPTIBILITY_SCORES = {
    "LOW": 20.0,
    "MODERATE": 45.0,
    "HIGH": 74.0,
    "VERY HIGH": 92.0,
    "UNKNOWN": None,
}

WARNING_SCORES = {
    "GREEN": 15.0,
    "YELLOW": 45.0,
    "ORANGE": 75.0,
    "RED": 95.0,
}


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


def _category_from_index(score: Optional[float], completeness_pct: float) -> str:
    if score is None or completeness_pct < 40.0:
        return "UNKNOWN"
    if score >= 75.0:
        return "VERY HIGH"
    if score >= 55.0:
        return "HIGH"
    if score >= 32.0:
        return "MODERATE"
    return "LOW"


def _uncertainty_level(completeness_pct: float, includes_demo: bool, has_official_warning: bool) -> str:
    if completeness_pct < 40.0:
        return "VERY HIGH"
    if includes_demo or not has_official_warning or completeness_pct < 70.0:
        return "HIGH"
    if completeness_pct < 90.0:
        return "MODERATE"
    return "LOW"


def compute_risk_assessment(
    *,
    target_type: str,
    target_id: str,
    rain_24h_mm: Optional[float],
    rain_24h_meta: dict[str, Any],
    antecedent_7d_mm: Optional[float],
    antecedent_7d_meta: dict[str, Any],
    forecast_48h_mm: Optional[float],
    forecast_48h_meta: dict[str, Any],
    mean_slope_deg: Optional[float],
    susceptibility_class: Optional[str],
    terrain_meta: dict[str, Any],
    historical_count: Optional[int],
    historical_meta: dict[str, Any],
    warning_color: Optional[str],
    warning_meta: dict[str, Any],
    verified_incident_count: int,
    incident_meta: dict[str, Any],
) -> dict[str, Any]:
    """Compute an explainable relative hazard index with complete provenance."""
    factors: list[dict[str, Any]] = []
    provenance_sources: list[str] = []
    includes_demo = False
    has_official_warning = False

    def _register(meta: dict[str, Any]) -> str:
        nonlocal includes_demo
        prov = str(meta.get("provenance") or "UNKNOWN")
        src = str(meta.get("source") or "Unavailable")
        if prov == "DEMO" or meta.get("is_demo"):
            includes_demo = True
        if src != "Unavailable" and f"{src} [{prov}]" not in provenance_sources:
            provenance_sources.append(f"{src} [{prov}]")
        return prov

    # 1. Recent 24h rainfall (heuristic relative scale — NOT a local threshold!)
    if rain_24h_mm is not None:
        prov = _register(rain_24h_meta)
        # Smooth saturation scale: 0mm->0, 30mm->50, 80mm+->95 (uncalibrated comparative index)
        norm = _clamp((rain_24h_mm / 65.0) * 85.0, 0.0, 100.0)
        factors.append({
            "factor": "Recent 24h Rainfall",
            "raw_value": f"{rain_24h_mm:.1f} mm",
            "normalized_score": round(norm, 1),
            "weight": FACTOR_WEIGHTS["recent_rainfall_24h"],
            "weighted_contribution": round(norm * FACTOR_WEIGHTS["recent_rainfall_24h"], 2),
            "data_available": True,
            "provenance": prov,
            "source": rain_24h_meta.get("source", "Unknown"),
            "note": "Relative scaling only; locally validated rainfall I-D threshold calibration is UNAVAILABLE.",
        })
    else:
        factors.append({
            "factor": "Recent 24h Rainfall",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["recent_rainfall_24h"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "Missing rainfall observation reduces confidence.",
        })

    # 2. Antecedent 7-day rainfall (soil saturation proxy)
    if antecedent_7d_mm is not None:
        prov = _register(antecedent_7d_meta)
        norm = _clamp((antecedent_7d_mm / 180.0) * 88.0, 0.0, 100.0)
        factors.append({
            "factor": "Antecedent 7-Day Rainfall",
            "raw_value": f"{antecedent_7d_mm:.1f} mm",
            "normalized_score": round(norm, 1),
            "weight": FACTOR_WEIGHTS["antecedent_rainfall_7d"],
            "weighted_contribution": round(norm * FACTOR_WEIGHTS["antecedent_rainfall_7d"], 2),
            "data_available": True,
            "provenance": prov,
            "source": antecedent_7d_meta.get("source", "Unknown"),
            "note": "Cumulative wetness proxy; local soil moisture sensors and calibration unavailable.",
        })
    else:
        factors.append({
            "factor": "Antecedent 7-Day Rainfall",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["antecedent_rainfall_7d"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "No 7-day antecedent rainfall history available.",
        })

    # 3. 48-hour forecast rainfall
    if forecast_48h_mm is not None:
        prov = _register(forecast_48h_meta)
        norm = _clamp((forecast_48h_mm / 80.0) * 88.0, 0.0, 100.0)
        factors.append({
            "factor": "Forecast Rainfall (Next 48h)",
            "raw_value": f"{forecast_48h_mm:.1f} mm",
            "normalized_score": round(norm, 1),
            "weight": FACTOR_WEIGHTS["forecast_rainfall_48h"],
            "weighted_contribution": round(norm * FACTOR_WEIGHTS["forecast_rainfall_48h"], 2),
            "data_available": True,
            "provenance": prov,
            "source": forecast_48h_meta.get("source", "Unknown"),
            "note": "Numerical/provider forecast carries mountain orographic uncertainty.",
        })
    else:
        factors.append({
            "factor": "Forecast Rainfall (Next 48h)",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["forecast_rainfall_48h"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "Forecast feed unavailable.",
        })

    # 4. Terrain slope & susceptibility context
    terrain_score: Optional[float] = None
    terrain_parts: list[str] = []
    if susceptibility_class and susceptibility_class in SUSCEPTIBILITY_SCORES and SUSCEPTIBILITY_SCORES[susceptibility_class] is not None:
        terrain_score = SUSCEPTIBILITY_SCORES[susceptibility_class]
        terrain_parts.append(f"Class: {susceptibility_class}")
    if mean_slope_deg is not None:
        slope_score = _clamp(((mean_slope_deg - 8.0) / 32.0) * 95.0, 5.0, 100.0)
        terrain_score = slope_score if terrain_score is None else (0.55 * terrain_score + 0.45 * slope_score)
        terrain_parts.append(f"Mean slope ~{mean_slope_deg:.1f}°")
    if terrain_score is not None:
        prov = _register(terrain_meta)
        factors.append({
            "factor": "Terrain Slope & Susceptibility",
            "raw_value": " · ".join(terrain_parts),
            "normalized_score": round(terrain_score, 1),
            "weight": FACTOR_WEIGHTS["terrain_slope_susceptibility"],
            "weighted_contribution": round(terrain_score * FACTOR_WEIGHTS["terrain_slope_susceptibility"], 2),
            "data_available": True,
            "provenance": prov,
            "source": terrain_meta.get("source", "Reference DEM"),
            "note": "Regional context only — NOT a site-specific geotechnical or LiDAR survey.",
        })
    else:
        factors.append({
            "factor": "Terrain Slope & Susceptibility",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["terrain_slope_susceptibility"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "No validated terrain susceptibility layer loaded.",
        })

    # 5. Historical landslide occurrence
    if historical_count is not None:
        prov = _register(historical_meta)
        norm = _clamp(historical_count * 22.0, 10.0 if historical_count > 0 else 5.0, 95.0)
        factors.append({
            "factor": "Historical Landslide Inventory",
            "raw_value": f"{historical_count} catalogued point(s)",
            "normalized_score": round(norm, 1),
            "weight": FACTOR_WEIGHTS["historical_landslide_density"],
            "weighted_contribution": round(norm * FACTOR_WEIGHTS["historical_landslide_density"], 2),
            "data_available": True,
            "provenance": prov,
            "source": historical_meta.get("source", "Inventory"),
            "note": "Reflects nearby records in loaded inventory; absence of records does NOT imply zero hazard.",
        })
    else:
        factors.append({
            "factor": "Historical Landslide Inventory",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["historical_landslide_density"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "Historical inventory feed not available.",
        })

    # 6. Official warning level
    if warning_color and warning_color.upper() in WARNING_SCORES:
        prov = _register(warning_meta)
        if prov == "OFFICIAL":
            has_official_warning = True
        norm = WARNING_SCORES[warning_color.upper()]
        factors.append({
            "factor": "Weather Warning Status",
            "raw_value": f"{warning_color.upper()} ({'OFFICIAL' if prov == 'OFFICIAL' else prov})",
            "normalized_score": round(norm, 1),
            "weight": FACTOR_WEIGHTS["official_warning_level"],
            "weighted_contribution": round(norm * FACTOR_WEIGHTS["official_warning_level"], 2),
            "data_available": True,
            "provenance": prov,
            "source": warning_meta.get("source", "Warning feed"),
            "note": "Official warnings supersede model indices. Demo warnings are simulated only.",
        })
    else:
        factors.append({
            "factor": "Weather Warning Status",
            "raw_value": "Unavailable",
            "normalized_score": None,
            "weight": FACTOR_WEIGHTS["official_warning_level"],
            "weighted_contribution": None,
            "data_available": False,
            "provenance": "UNKNOWN",
            "source": "Unavailable",
            "note": "Official IMD warning feed not connected or no active bulletin available.",
        })

    # 7. Verified active incident reports
    inc_prov = _register(incident_meta)
    inc_norm = _clamp(verified_incident_count * 38.0, 0.0, 100.0)
    factors.append({
        "factor": "Verified Active Incidents",
        "raw_value": f"{verified_incident_count} verified report(s)",
        "normalized_score": round(inc_norm, 1),
        "weight": FACTOR_WEIGHTS["verified_active_incidents"],
        "weighted_contribution": round(inc_norm * FACTOR_WEIGHTS["verified_active_incidents"], 2),
        "data_available": True,
        "provenance": inc_prov,
        "source": incident_meta.get("source", "HimShield Incident Log"),
        "note": "Only verified/demo-verified incidents enter scoring; unverified community reports are excluded.",
    })

    available_weight = sum(f["weight"] for f in factors if f["data_available"] and f["normalized_score"] is not None)
    completeness_pct = round(available_weight * 100.0, 1)

    if available_weight < 0.40:
        risk_score: Optional[float] = None
        risk_category = "UNKNOWN"
    else:
        weighted_sum = sum(
            float(f["normalized_score"]) * float(f["weight"])
            for f in factors
            if f["data_available"] and f["normalized_score"] is not None
        )
        risk_score = round(_clamp(weighted_sum / available_weight, 0.0, 100.0), 1)
        risk_category = _category_from_index(risk_score, completeness_pct)

    uncertainty = _uncertainty_level(completeness_pct, includes_demo, has_official_warning)

    top_drivers = sorted(
        [f for f in factors if f["data_available"] and f["weighted_contribution"] is not None],
        key=lambda x: float(x["weighted_contribution"] or 0),
        reverse=True,
    )[:3]

    if risk_category == "UNKNOWN":
        explanation = (
            f"Insufficient input data ({completeness_pct:.0f}% weight coverage) to compute a reliable relative "
            "hazard index. Do NOT assume this area or corridor is safe. Consult IMD Shimla, HPSDMA (1070/1077), "
            "and local district authorities."
        )
    else:
        driver_text = ", ".join(f"{d['factor']} ({d['raw_value']})" for d in top_drivers)
        demo_clause = " Inputs include SIMULATED DEMO data." if includes_demo else ""
        explanation = (
            f"Uncalibrated relative hazard index is {risk_score:.1f}/100 ({risk_category}), NOT a probability. "
            f"Primary drivers: {driver_text}. Local rainfall threshold calibration is UNAVAILABLE; "
            f"data completeness is {completeness_pct:.0f}% (uncertainty: {uncertainty}).{demo_clause} "
            "Always verify road safety with official authorities before travel."
        )

    return {
        "target_type": target_type,
        "target_id": target_id,
        "model_version": MODEL_VERSION,
        "risk_category": risk_category,
        "risk_score": risk_score,
        "is_probability": False,
        "threshold_calibrated": False,
        "data_completeness_pct": completeness_pct,
        "uncertainty_level": uncertainty,
        "contributing_factors": factors,
        "source_provenance": provenance_sources,
        "explanation": explanation,
        "includes_demo_data": includes_demo,
        "assessed_at": datetime.now(timezone.utc).isoformat(),
    }
