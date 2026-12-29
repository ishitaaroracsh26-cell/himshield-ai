"""Optional Scikit-learn ML baseline pipeline.

SAFETY & SCIENTIFIC HONESTY RULE:
Only trains and reports a supervised ML model when sufficient *labelled,
non-demo* historical landslide + non-landslide training rows exist.
Otherwise explicitly reports `status = "NOT_TRAINED_INSUFFICIENT_LABELLED_DATA"`
so the platform never pretends an unvalidated ML classifier is live.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

MIN_LABELLED_SAMPLES = 200


def evaluate_ml_readiness(labelled_non_demo_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Check whether real labelled training data justifies enabling an ML model."""
    count = len(labelled_non_demo_records)
    if count < MIN_LABELLED_SAMPLES:
        return {
            "ml_enabled": False,
            "active_model": "himshield-baseline-index-v1.0-uncalibrated",
            "status": "NOT_TRAINED_INSUFFICIENT_LABELLED_DATA",
            "labelled_non_demo_samples": count,
            "minimum_required_samples": MIN_LABELLED_SAMPLES,
            "is_probability_calibrated": False,
            "threshold_calibration_status": "UNAVAILABLE (requires validated district I-D curves)",
            "explanation": (
                f"Only {count} verified non-demo labelled training samples are present "
                f"(minimum {MIN_LABELLED_SAMPLES} positive+negative samples required for basic "
                "cross-validation). HimShield AI intentionally runs the transparent explainable "
                "baseline index instead of an overfitted ML classifier."
            ),
        }

    df = pd.DataFrame(labelled_non_demo_records)
    required = ["rain_24h", "antecedent_7d", "slope_deg", "hist_density", "label"]
    if any(col not in df.columns for col in required):
        return {
            "ml_enabled": False,
            "status": "MISSING_REQUIRED_FEATURES",
            "labelled_non_demo_samples": count,
            "is_probability_calibrated": False,
        }

    X = df[["rain_24h", "antecedent_7d", "slope_deg", "hist_density"]].fillna(0.0).to_numpy()
    y = df["label"].astype(int).to_numpy()
    if len(np.unique(y)) < 2:
        return {
            "ml_enabled": False,
            "status": "SINGLE_CLASS_DATA",
            "labelled_non_demo_samples": count,
            "is_probability_calibrated": False,
        }

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    clf = LogisticRegression(max_iter=500, class_weight="balanced")
    clf.fit(X_train_s, y_train)
    probs = clf.predict_proba(X_test_s)[:, 1]
    auc = float(roc_auc_score(y_test, probs))

    return {
        "ml_enabled": True,
        "active_model": "sklearn-logistic-baseline-experimental",
        "status": "TRAINED_NEEDS_FIELD_CALIBRATION",
        "labelled_non_demo_samples": count,
        "holdout_roc_auc": round(auc, 3),
        "is_probability_calibrated": False,
        "explanation": (
            "Experimental LogisticRegression trained on provided labelled data. "
            "Requires Platt/isotonic calibration and external multi-season Himalayan validation "
            "before interpreting outputs as probabilities."
        ),
    }
