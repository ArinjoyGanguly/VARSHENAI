from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    root_mean_squared_error,
)


def evaluate_regression_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, Any]:
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    residuals = y_t - y_p

    mae = float(mean_absolute_error(y_t, y_p))
    rmse = float(root_mean_squared_error(y_t, y_p))
    r2 = float(r2_score(y_t, y_p)) if len(y_t) > 1 and np.std(y_t) > 0 else None

    # Compute MAPE strictly on observations >= 1.0 mm to avoid division by zero on dry days
    rainy_mask = y_t >= 1.0
    mape_rainy = (
        float(np.mean(np.abs((y_t[rainy_mask] - y_p[rainy_mask]) / y_t[rainy_mask])) * 100.0)
        if np.any(rainy_mask)
        else None
    )

    return {
        "sample_count": int(len(y_t)),
        "mae_mm": round(mae, 4),
        "rmse_mm": round(rmse, 4),
        "r2_score": round(r2, 4) if r2 is not None else None,
        "mape_rainy_days_gte_1mm_pct": round(mape_rainy, 2) if mape_rainy is not None else None,
        "rainy_days_gte_1mm_count": int(np.sum(rainy_mask)),
        "residual_mean_mm": round(float(np.mean(residuals)), 4),
        "residual_std_mm": round(float(np.std(residuals)), 4),
    }


def evaluate_classification_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: list[str],
) -> dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0))
    macro_prec = float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    macro_rec = float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))

    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    per_class = classification_report(
        y_true, y_pred, labels=labels, output_dict=True, zero_division=0
    )
    cleaned_per_class = {
        lbl: {
            "precision": round(float(per_class[lbl]["precision"]), 4),
            "recall": round(float(per_class[lbl]["recall"]), 4),
            "f1_score": round(float(per_class[lbl]["f1-score"]), 4),
            "support": int(per_class[lbl]["support"]),
        }
        for lbl in labels
        if lbl in per_class
    }

    return {
        "sample_count": int(len(y_true)),
        "accuracy": round(acc, 4),
        "macro_precision": round(macro_prec, 4),
        "macro_recall": round(macro_rec, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "labels": labels,
        "confusion_matrix": cm,
        "per_class": cleaned_per_class,
    }


def build_residual_histogram(y_true: np.ndarray, y_pred: np.ndarray, bins: int = 12) -> list[dict[str, Any]]:
    residuals = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    if len(residuals) == 0:
        return []
    lo, hi = np.percentile(residuals, [1, 99])
    if lo == hi:
        return [{"bin_start": float(lo), "bin_end": float(hi), "count": int(len(residuals))}]
    counts, edges = np.histogram(np.clip(residuals, lo, hi), bins=bins)
    return [
        {
            "bin_start": round(float(edges[i]), 2),
            "bin_end": round(float(edges[i + 1]), 2),
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]
