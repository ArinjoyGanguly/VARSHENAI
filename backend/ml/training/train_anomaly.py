from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sqlalchemy import delete, select

from backend.data_pipeline.database.models import District, RainfallAnomaly
from backend.data_pipeline.database.session import SessionLocal, init_db
from backend.ml.configs.ml_config import SPLIT_CONFIG, ensure_ml_directories
from backend.ml.datasets.loader import chronological_split, load_verified_feature_dataset
from backend.ml.explainability.explainer import explain_anomaly_observation
from backend.ml.features.builders import ANOMALY_FEATURE_COLS, build_anomaly_dataset
from backend.ml.preprocessing.scalers import (
    atomic_save_artifact_bundle,
    build_standard_preprocessor,
    prepare_numeric_matrix,
)
from backend.ml.training.common import save_experiment_report, update_db_model_registry


def train_isolation_forest() -> dict[str, Any]:
    """
    Train Isolation Forest for district-level rainfall anomaly detection.
    - Fits preprocessing scaler strictly on chronological training split.
    - Tunes contamination on validation split against documented heavy rainfall (>= 64.5 mm/day)
      vs normal-range days (synthetic-free evaluation).
    - Audits seasonal anomaly rates across SW Monsoon vs Post-Monsoon.
    """
    ensure_ml_directories()
    df, ds_meta = load_verified_feature_dataset()
    anom_df = build_anomaly_dataset(df)

    train_df, val_df, test_df = chronological_split(anom_df)

    X_train_raw = prepare_numeric_matrix(train_df, ANOMALY_FEATURE_COLS)
    X_val_raw = prepare_numeric_matrix(val_df, ANOMALY_FEATURE_COLS)
    X_test_raw = prepare_numeric_matrix(test_df, ANOMALY_FEATURE_COLS)

    preprocessor = build_standard_preprocessor()
    X_train = preprocessor.fit_transform(X_train_raw)
    X_val = preprocessor.transform(X_val_raw)
    X_test = preprocessor.transform(X_test_raw)

    # Tune contamination cleanly on validation split
    candidates = [0.01, 0.02, 0.03, 0.05]
    tuning_results: list[dict[str, Any]] = []
    best_contam = 0.02
    best_score = -1.0
    best_model = None

    val_heavy_mask = (val_df["daily_actual_clean_mm"] >= 64.5).to_numpy()
    val_normal_mask = (val_df["calculated_daily_category"] == "N").to_numpy()

    for contam in candidates:
        clf = IsolationForest(
            n_estimators=150,
            contamination=contam,
            max_samples=min(2048, len(X_train)),
            random_state=SPLIT_CONFIG.random_state,
            n_jobs=1,
        )
        clf.fit(X_train)
        val_pred = clf.predict(X_val) == -1

        heavy_recall = float(val_pred[val_heavy_mask].mean()) if np.any(val_heavy_mask) else 0.0
        normal_false_alarm = float(val_pred[val_normal_mask].mean()) if np.any(val_normal_mask) else 0.0
        val_rate = float(val_pred.mean())
        # Prefer strong heavy-rain separation with low normal-day false alarm and controlled rate
        criterion = heavy_recall - (1.5 * normal_false_alarm) - abs(val_rate - contam)
        tuning_results.append(
            {
                "contamination": contam,
                "val_anomaly_rate": round(val_rate, 4),
                "val_heavy_rain_gte_64_5mm_capture_rate": round(heavy_recall, 4),
                "val_normal_day_flag_rate": round(normal_false_alarm, 4),
                "selection_criterion": round(criterion, 4),
            }
        )
        if criterion > best_score:
            best_score = criterion
            best_contam = contam
            best_model = clf

    assert best_model is not None

    # Evaluate across train / val / test and seasons
    def _eval_split(split_df: pd.DataFrame, X_mat: np.ndarray) -> dict[str, Any]:
        if len(split_df) == 0:
            return {"count": 0}
        preds = best_model.predict(X_mat) == -1
        scores = best_model.decision_function(X_mat)
        heavy = (split_df["daily_actual_clean_mm"] >= 64.5).to_numpy()
        extreme = (split_df["daily_actual_clean_mm"] >= 204.5).to_numpy()
        return {
            "sample_count": int(len(split_df)),
            "flagged_anomalies": int(preds.sum()),
            "anomaly_rate_pct": round(float(preds.mean() * 100.0), 2),
            "mean_decision_score": round(float(scores.mean()), 4),
            "heavy_rain_gte_64_5mm_count": int(heavy.sum()),
            "heavy_rain_capture_rate_pct": round(float(preds[heavy].mean() * 100.0), 2) if np.any(heavy) else None,
            "extreme_rain_gte_204_5mm_count": int(extreme.sum()),
            "extreme_rain_capture_rate_pct": round(float(preds[extreme].mean() * 100.0), 2) if np.any(extreme) else None,
        }

    # Seasonal behavior across full valid dataset (using train-fitted model & scaler)
    X_all = preprocessor.transform(prepare_numeric_matrix(anom_df, ANOMALY_FEATURE_COLS))
    all_preds = best_model.predict(X_all) == -1
    all_scores = best_model.decision_function(X_all)
    anom_df["is_anomaly"] = all_preds
    anom_df["anomaly_score"] = all_scores

    seasonal_audit = {}
    for season_name, grp in anom_df.groupby("season"):
        seasonal_audit[str(season_name)] = {
            "observations": int(len(grp)),
            "flagged_anomalies": int(grp["is_anomaly"].sum()),
            "anomaly_rate_pct": round(float(grp["is_anomaly"].mean() * 100.0), 2),
            "mean_observed_mm_when_flagged": round(
                float(grp[grp["is_anomaly"]]["daily_actual_clean_mm"].mean()), 2
            )
            if grp["is_anomaly"].any()
            else None,
        }

    # Persist top flagged anomalies to SQLite rainfall_anomalies table
    init_db()
    flagged_df = anom_df[anom_df["is_anomaly"]].sort_values("anomaly_score").head(1000)
    with SessionLocal() as db:
        dist_map = {d.district_code: d.id for d in db.scalars(select(District)).all()}
        db.execute(delete(RainfallAnomaly).where(RainfallAnomaly.model_name == "isolation_forest"))
        now = datetime.now(timezone.utc)
        objs = []
        for row in flagged_df.to_dict(orient="records"):
            d_id = dist_map.get(str(row["district_code"]))
            if d_id is None:
                continue
            exp = explain_anomaly_observation(row, float(row["anomaly_score"]), True)
            score_val = float(row["anomaly_score"])
            severity = "extreme" if score_val <= -0.15 else ("high" if score_val <= -0.07 else "moderate")
            objs.append(
                RainfallAnomaly(
                    district_id=d_id,
                    observation_date=pd.Timestamp(row["observation_date"]).date(),
                    model_name="isolation_forest",
                    anomaly_score=round(score_val, 5),
                    severity=severity,
                    summary=exp["explanation"],
                    created_at=now,
                )
            )
        db.bulk_save_objects(objs)
        db.commit()

    trained_at = datetime.now(timezone.utc).isoformat()
    model_version = f"iforest-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    metrics_payload = {
        "selected_contamination": best_contam,
        "tuning_trials": tuning_results,
        "splits": {
            "train": _eval_split(train_df, X_train),
            "validation": _eval_split(val_df, X_val),
            "test": _eval_split(test_df, X_test),
        },
        "seasonal_comparison": seasonal_audit,
        "disclaimer": (
            "Unsupervised anomaly detection identifies statistical feature deviations and does not "
            "automatically establish flood or drought disaster risk."
        ),
    }

    metadata = {
        "model_key": "isolation_forest",
        "model_version": model_version,
        "algorithm": "IsolationForest",
        "dataset_version": ds_meta["dataset_version"],
        "feature_columns": ANOMALY_FEATURE_COLS,
        "trained_at_utc": trained_at,
        "periods": {
            "train": f"{ds_meta['date_min']} to {SPLIT_CONFIG.train_end_date}",
            "validation": f"{SPLIT_CONFIG.train_end_date} (excl) to {SPLIT_CONFIG.val_end_date}",
            "test": f"{SPLIT_CONFIG.val_end_date} (excl) to {ds_meta['date_max']}",
        },
        "model_parameters": best_model.get_params(),
        "metrics": metrics_payload,
    }

    artifact_dir = atomic_save_artifact_bundle(
        "isolation_forest",
        bundle={
            "model": best_model,
            "preprocessor": preprocessor,
            "feature_columns": ANOMALY_FEATURE_COLS,
            "model_version": model_version,
            "metadata": metadata,
        },
        metadata=metadata,
    )
    metadata["artifact_location"] = str(artifact_dir)
    save_experiment_report("isolation_forest", metadata)
    update_db_model_registry(
        model_key="isolation_forest",
        name="Isolation Forest",
        category="Anomaly Detection",
        algorithm="Unsupervised Tree-Based Isolation",
        status="ready",
        metrics=metrics_payload,
    )
    return metadata


if __name__ == "__main__":
    print(json.dumps(train_isolation_forest(), indent=2, default=str))
