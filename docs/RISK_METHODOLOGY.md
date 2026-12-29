# HIMSHIELD AI — Risk Assessment Methodology

## Transparent Baseline Relative Hazard Index (v1.0)
HimShield AI computes an explainable, **uncalibrated relative hazard index (`0–100`)** — **NOT** a landslide probability.

| Factor | Weight | Notes |
|---|---|---|
| Recent 24h Rainfall | 0.22 | Continuous relative scaling; locally validated district I-D thresholds are marked **UNAVAILABLE**. |
| Antecedent 7-Day Rainfall | 0.16 | Proxy for cumulative slope wetness; local soil-moisture telemetry unavailable. |
| Terrain Slope & Susceptibility | 0.18 | Regional reference slope / illustrative susceptibility layer (non-LiDAR). |
| Historical Landslide Inventory | 0.12 | Count of nearby catalogued records; absence of records does NOT imply zero hazard. |
| Official Weather Warning Level | 0.12 | IMD color code when connected (DEMO warning otherwise). |
| Forecast Rainfall (Next 48h) | 0.10 | Carries mountain orographic forecast uncertainty. |
| Verified Active Incidents | 0.10 | Only verified reports enter scoring; unverified community reports are excluded. |

### Safeguards
1. **Insufficient Data Guard:** If total available factor weight `< 40%`, the engine returns `risk_category = "UNKNOWN"` and `risk_score = None`.
2. **Categories:** `LOW` (<32), `MODERATE` (32–54.9), `HIGH` (55–74.9), `VERY HIGH` (≥75), `UNKNOWN` (insufficient data).
3. **No False Probabilities:** `is_probability` is hardcoded `False` and `threshold_calibrated` is `False` until multi-season validated local inventories support formal calibration.
4. **ML Gating (`backend/ml/ml_baseline.py`):** Scikit-learn Logistic Regression refuses to activate unless `≥ 200` verified non-demo positive + negative labelled samples exist.
