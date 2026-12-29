"""Unit tests for the explainable baseline landslide risk assessment engine."""
from __future__ import annotations

from backend.ml.ml_baseline import evaluate_ml_readiness
from backend.ml.risk_engine import compute_risk_assessment


def test_risk_engine_outputs_uncalibrated_relative_index():
    res = compute_risk_assessment(
        target_type="district",
        target_id="mandi",
        rain_24h_mm=52.0,
        rain_24h_meta={"source": "Open-Meteo", "provenance": "SUPPLEMENTARY", "is_demo": False},
        antecedent_7d_mm=130.0,
        antecedent_7d_meta={"source": "Open-Meteo", "provenance": "SUPPLEMENTARY", "is_demo": False},
        forecast_48h_mm=40.0,
        forecast_48h_meta={"source": "Open-Meteo", "provenance": "SUPPLEMENTARY", "is_demo": False},
        mean_slope_deg=32.0,
        susceptibility_class="VERY HIGH",
        terrain_meta={"source": "DEMO Layer", "provenance": "DEMO", "is_demo": True},
        historical_count=4,
        historical_meta={"source": "DEMO Inventory", "provenance": "DEMO", "is_demo": True},
        warning_color="ORANGE",
        warning_meta={"source": "DEMO Warning", "provenance": "DEMO", "is_demo": True},
        verified_incident_count=2,
        incident_meta={"source": "Verified Incidents", "provenance": "OBSERVED", "is_demo": False},
    )
    assert res["risk_category"] in ("HIGH", "VERY HIGH")
    assert res["risk_score"] is not None and 0 <= res["risk_score"] <= 100
    assert res["is_probability"] is False
    assert res["threshold_calibrated"] is False
    assert res["includes_demo_data"] is True
    assert res["data_completeness_pct"] == 100.0
    assert "NOT a probability" in res["explanation"]


def test_risk_engine_returns_unknown_when_data_insufficient():
    res = compute_risk_assessment(
        target_type="road_segment",
        target_id="nh505-kaza-gramphu",
        rain_24h_mm=None,
        rain_24h_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        antecedent_7d_mm=None,
        antecedent_7d_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        forecast_48h_mm=None,
        forecast_48h_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        mean_slope_deg=None,
        susceptibility_class=None,
        terrain_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        historical_count=None,
        historical_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        warning_color=None,
        warning_meta={"source": "Unavailable", "provenance": "UNKNOWN"},
        verified_incident_count=0,
        incident_meta={"source": "Incident Log", "provenance": "OBSERVED"},
    )
    assert res["risk_category"] == "UNKNOWN"
    assert res["risk_score"] is None
    assert res["uncertainty_level"] == "VERY HIGH"
    assert "Do NOT assume" in res["explanation"]


def test_ml_readiness_refuses_training_without_sufficient_labelled_data():
    status = evaluate_ml_readiness([{"rain_24h": 10, "label": 1}] * 5)
    assert status["ml_enabled"] is False
    assert status["status"] == "NOT_TRAINED_INSUFFICIENT_LABELLED_DATA"
    assert status["is_probability_calibrated"] is False
