from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from backend.ml.configs.ml_config import EXPERIMENTS_DIR, ML_DOCS_DIR, ensure_ml_directories
from backend.ml.training.train_anomaly import train_isolation_forest
from backend.ml.training.train_classification import train_random_forest_classifier
from backend.ml.training.train_clustering import train_kmeans_clustering
from backend.ml.training.train_pca import train_pca_patterns
from backend.ml.training.train_prediction import train_xgboost_prediction


def build_model_comparison_report(results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """
    Build a central model comparison summary respecting metric compatibility
    (never comparing unsupervised silhouette, classification macro-F1, and regression RMSE as equivalent).
    """
    iso = results["isolation_forest"]
    km = results["kmeans"]
    rf = results["random_forest"]
    xgb = results["xgboost"]
    pca = results["pca"]

    comparison = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "models": [
            {
                "model_key": "isolation_forest",
                "algorithm": iso["algorithm"],
                "purpose": "Unsupervised District Rainfall Anomaly Detection",
                "task_family": "Unsupervised Anomaly Detection",
                "status": "ready",
                "model_version": iso["model_version"],
                "dataset_version": iso["dataset_version"],
                "trained_at_utc": iso["trained_at_utc"],
                "sample_counts": {
                    "train": iso["metrics"]["splits"]["train"]["sample_count"],
                    "test": iso["metrics"]["splits"]["test"]["sample_count"],
                },
                "primary_metrics": {
                    "contamination": iso["metrics"]["selected_contamination"],
                    "test_anomaly_rate_pct": iso["metrics"]["splits"]["test"]["anomaly_rate_pct"],
                    "test_heavy_rain_capture_pct": iso["metrics"]["splits"]["test"]["heavy_rain_capture_rate_pct"],
                },
                "artifact_location": iso.get("artifact_location"),
            },
            {
                "model_key": "kmeans",
                "algorithm": km["algorithm"],
                "purpose": "District Rainfall Behaviour Clustering",
                "task_family": "Unsupervised Clustering",
                "status": "ready",
                "model_version": km["model_version"],
                "dataset_version": km["dataset_version"],
                "trained_at_utc": km["trained_at_utc"],
                "sample_counts": {"districts": km["district_count"]},
                "primary_metrics": {
                    "selected_k": km["metrics"]["selected_k"],
                    "silhouette_score": km["metrics"]["silhouette_score"],
                    "inertia": km["metrics"]["inertia"],
                },
                "artifact_location": km.get("artifact_location"),
            },
            {
                "model_key": "random_forest",
                "algorithm": rf["algorithm"],
                "purpose": "Rainfall Departure Category Classification (5 Classes)",
                "task_family": "Supervised Multi-Class Classification",
                "status": "ready",
                "model_version": rf["model_version"],
                "dataset_version": rf["dataset_version"],
                "trained_at_utc": rf["trained_at_utc"],
                "sample_counts": rf["sample_counts"],
                "primary_metrics": {
                    "test_accuracy": rf["metrics"]["test"]["accuracy"],
                    "test_macro_f1": rf["metrics"]["test"]["macro_f1"],
                    "baseline_majority_accuracy": rf["metrics"]["baseline_most_frequent_test"]["accuracy"],
                    "baseline_majority_macro_f1": rf["metrics"]["baseline_most_frequent_test"]["macro_f1"],
                    "geo_holdout_macro_f1": rf["metrics"]["geographic_holdout_unseen_districts"]["macro_f1"],
                },
                "artifact_location": rf.get("artifact_location"),
            },
            {
                "model_key": "xgboost",
                "algorithm": xgb["algorithm"],
                "purpose": "Next-Day & 7-Day District Rainfall Estimation",
                "task_family": "Supervised Time-Series Regression",
                "status": "ready",
                "model_version": xgb["model_version"],
                "dataset_version": xgb["dataset_version"],
                "trained_at_utc": xgb["trained_at_utc"],
                "sample_counts": xgb["sample_counts_1d"],
                "primary_metrics": {
                    "1d_test_mae_mm": xgb["metrics"]["horizon_1d_next_day"]["test"]["mae_mm"],
                    "1d_test_rmse_mm": xgb["metrics"]["horizon_1d_next_day"]["test"]["rmse_mm"],
                    "1d_test_r2": xgb["metrics"]["horizon_1d_next_day"]["test"]["r2_score"],
                    "1d_persistence_rmse_mm": xgb["metrics"]["horizon_1d_next_day"]["baseline_persistence_test"]["rmse_mm"],
                    "1d_climatology_rmse_mm": xgb["metrics"]["horizon_1d_next_day"]["baseline_climatology_test"]["rmse_mm"],
                    "7d_test_rmse_mm": xgb["metrics"]["horizon_7d_cumulative"]["test"]["rmse_mm"],
                    "30d_test_rmse_mm": (
                        xgb["metrics"]["horizon_30d_cumulative"]["test"]["rmse_mm"]
                        if xgb["metrics"].get("horizon_30d_cumulative")
                        else None
                    ),
                    "30d_status": xgb["metrics"]["horizon_30d_status"]["status"],
                },
                "artifact_location": xgb.get("artifact_location"),
            },
            {
                "model_key": "pca",
                "algorithm": pca["algorithm"],
                "purpose": "Regional Rainfall Pattern Discovery & Projection",
                "task_family": "Unsupervised Dimensionality Reduction",
                "status": "ready",
                "model_version": pca["model_version"],
                "dataset_version": pca["dataset_version"],
                "trained_at_utc": pca["trained_at_utc"],
                "sample_counts": {"districts": pca["district_count"]},
                "primary_metrics": {
                    "pc1_explained_variance": pca["metrics"]["pc1_explained_variance"],
                    "pc2_explained_variance": pca["metrics"]["pc2_explained_variance"],
                    "cumulative_variance_2d": pca["metrics"]["cumulative_variance_2d"],
                },
                "artifact_location": pca.get("artifact_location"),
            },
        ],
        "metric_compatibility_note": (
            "Each model solves a distinct task family (anomaly detection, clustering, classification, "
            "regression, dimensionality reduction); metrics are compared strictly against task-appropriate baselines."
        ),
    }
    return comparison


def write_ml_documentation(comparison: dict[str, Any], results: dict[str, dict[str, Any]]) -> None:
    ML_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    comp_path = EXPERIMENTS_DIR / "model_comparison_report.json"
    comp_path.write_text(json.dumps(comparison, indent=2, default=str), encoding="utf-8")

    md_path = ML_DOCS_DIR / "ml_evaluation_and_limitations.md"
    rf_t = results["random_forest"]["metrics"]["test"]
    xgb_1d = results["xgboost"]["metrics"]["horizon_1d_next_day"]["test"]
    km_m = results["kmeans"]["metrics"]
    pca_m = results["pca"]["metrics"]
    iso_m = results["isolation_forest"]["metrics"]

    md_path.write_text(
        f"""# VARSHAAI Phase 3 ML Evaluation, Reproducibility & Limitations

Generated: `{comparison['generated_at_utc']}`

## Reproducible Training Commands
```bash
python -m backend.ml.training.train_all
python -m backend.ml.training.train_anomaly
python -m backend.ml.training.train_clustering
python -m backend.ml.training.train_classification
python -m backend.ml.training.train_prediction
python -m backend.ml.training.train_pca
```

## Genuine Evaluation Summary

| Model | Task Family | Key Verified Metrics |
|---|---|---|
| Isolation Forest | Anomaly Detection | Contamination={iso_m['selected_contamination']}, Test Anomaly Rate={iso_m['splits']['test']['anomaly_rate_pct']}% |
| K-Means | District Clustering | Selected k={km_m['selected_k']}, Silhouette={km_m['silhouette_score']} |
| Random Forest | 5-Class Classification | Test Acc={rf_t['accuracy']}, Macro F1={rf_t['macro_f1']} |
| XGBoost (1-Day) | Time-Series Regression | Test MAE={xgb_1d['mae_mm']} mm, RMSE={xgb_1d['rmse_mm']} mm, R2={xgb_1d['r2_score']} |
| PCA | Dimensionality Reduction | 2D Cumulative Variance={pca_m['cumulative_variance_2d']} |

## Critical Limitations & Coverage Gaps
1. **Temporal Window (118 Days):** The current verified IMD CSV spans `{results['xgboost']['periods']['train']}` through test `{results['xgboost']['periods']['test']}` (late SW Monsoon & Post-Monsoon of 2026). Full annual, Winter, Pre-Monsoon, and **30-day** seasonal forecasting (`insufficient_temporal_coverage`) require multi-year IMD NetCDF/CSV ingestion.
2. **Research-Only Estimates:** XGBoost uses historical lagged precipitation and climatological normals only; it does not ingest real-time numerical weather prediction (NWP) atmospheric dynamics.
3. **Unsupervised Anomalies:** Isolation Forest flags statistical feature departures and does not establish flood or drought disaster risk on its own.
4. **Leakage Prevention:** All supervised models fit imputers/scalers strictly on training data, shift observed predictors by `>= 1` day relative to target dates, and evaluate both chronological test periods and unseen geographic holdout districts.
""",
        encoding="utf-8",
    )


def train_all() -> dict[str, Any]:
    ensure_ml_directories()
    print("[1/5] Training Isolation Forest...", flush=True)
    iso = train_isolation_forest()
    print("[2/5] Training K-Means Clustering...", flush=True)
    km = train_kmeans_clustering()
    print("[3/5] Training PCA Pattern Discovery...", flush=True)
    pca = train_pca_patterns()
    print("[4/5] Training Random Forest Classifier...", flush=True)
    rf = train_random_forest_classifier()
    print("[5/5] Training XGBoost Prediction (1d, 7d, 30d)...", flush=True)
    xgb = train_xgboost_prediction()
    results = {
        "isolation_forest": iso,
        "kmeans": km,
        "pca": pca,
        "random_forest": rf,
        "xgboost": xgb,
    }
    comparison = build_model_comparison_report(results)
    write_ml_documentation(comparison, results)
    return comparison


if __name__ == "__main__":
    print(json.dumps(train_all(), indent=2, default=str))
