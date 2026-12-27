from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from joblib import parallel_backend
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import LabelEncoder

from backend.ml.configs.ml_config import (
    RF_CLASS_NAMES,
    RF_TARGET_CLASSES,
    SPLIT_CONFIG,
    ensure_ml_directories,
)
from backend.ml.datasets.loader import (
    chronological_split,
    geographic_holdout_split,
    load_verified_feature_dataset,
)
from backend.ml.evaluation.metrics import evaluate_classification_predictions
from backend.ml.features.builders import (
    RF_CLASSIFICATION_FEATURE_COLS,
    build_classification_dataset,
)
from backend.ml.preprocessing.scalers import (
    atomic_save_artifact_bundle,
    prepare_numeric_matrix,
)
from backend.ml.training.common import save_experiment_report, update_db_model_registry


def train_random_forest_classifier() -> dict[str, Any]:
    """
    Train Random Forest 5-class rainfall departure classifier (LD, D, N, E, LE)
    using strictly lagged (<= t-1) predictors and ex-ante climatology/calendar features.
    Zero target leakage: day t's observed rainfall never enters X.
    """
    ensure_ml_directories()
    df, ds_meta = load_verified_feature_dataset()
    cls_df = build_classification_dataset(df)

    train_df, val_df, test_df = chronological_split(cls_df)

    label_order = list(RF_TARGET_CLASSES)
    le = LabelEncoder()
    le.fit(label_order)

    X_train_raw = prepare_numeric_matrix(train_df, RF_CLASSIFICATION_FEATURE_COLS)
    X_val_raw = prepare_numeric_matrix(val_df, RF_CLASSIFICATION_FEATURE_COLS)
    X_test_raw = prepare_numeric_matrix(test_df, RF_CLASSIFICATION_FEATURE_COLS)

    # Fit imputer strictly on training split
    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(X_train_raw)
    X_val = imputer.transform(X_val_raw)
    X_test = imputer.transform(X_test_raw)

    y_train = le.transform(train_df["target_class"])
    y_val = le.transform(val_df["target_class"])
    y_test = le.transform(test_df["target_class"])

    # Baseline: majority class classifier fitted on train
    baseline = DummyClassifier(strategy="most_frequent")
    baseline.fit(X_train, y_train)
    base_test_pred = le.inverse_transform(baseline.predict(X_test))
    baseline_test_metrics = evaluate_classification_predictions(
        test_df["target_class"].to_numpy(), base_test_pred, label_order
    )

    # Hyperparameter search on validation macro_f1 with balanced class weights
    sub_cap = min(65_000, len(X_train))
    param_grid = [
        {"n_estimators": 60, "max_depth": 10, "min_samples_leaf": 15, "max_samples": sub_cap},
        {"n_estimators": 80, "max_depth": 14, "min_samples_leaf": 10, "max_samples": sub_cap},
        {"n_estimators": 100, "max_depth": 16, "min_samples_leaf": 8, "max_samples": sub_cap},
    ]
    tuning_trials: list[dict[str, Any]] = []
    best_model: RandomForestClassifier | None = None
    best_val_f1 = -1.0
    best_params: dict[str, Any] = {}

    with parallel_backend("threading", n_jobs=4):
        for params in param_grid:
            print(f"  [RF] Fitting {params} on {len(X_train)} rows...", flush=True)
            rf = RandomForestClassifier(
                **params,
                class_weight="balanced_subsample",
                random_state=SPLIT_CONFIG.random_state,
                n_jobs=4,
            )
            rf.fit(X_train, y_train)
            val_pred_labels = le.inverse_transform(rf.predict(X_val))
            val_metrics = evaluate_classification_predictions(
                val_df["target_class"].to_numpy(), val_pred_labels, label_order
            )
            tuning_trials.append({**params, "val_macro_f1": val_metrics["macro_f1"], "val_accuracy": val_metrics["accuracy"]})
            if val_metrics["macro_f1"] > best_val_f1:
                best_val_f1 = val_metrics["macro_f1"]
                best_model = rf
                best_params = params

    assert best_model is not None

    val_metrics_final = evaluate_classification_predictions(
        val_df["target_class"].to_numpy(),
        le.inverse_transform(best_model.predict(X_val)),
        label_order,
    )
    test_metrics_final = evaluate_classification_predictions(
        test_df["target_class"].to_numpy(),
        le.inverse_transform(best_model.predict(X_test)),
        label_order,
    )

    # Geographic holdout evaluation (unseen districts)
    geo_in, geo_out = geographic_holdout_split(cls_df)
    geo_imp = SimpleImputer(strategy="median")
    X_geo_in = geo_imp.fit_transform(prepare_numeric_matrix(geo_in, RF_CLASSIFICATION_FEATURE_COLS))
    X_geo_out = geo_imp.transform(prepare_numeric_matrix(geo_out, RF_CLASSIFICATION_FEATURE_COLS))
    geo_params = dict(best_params)
    geo_params["max_samples"] = min(int(geo_params.get("max_samples", 65_000)), len(X_geo_in))
    with parallel_backend("threading", n_jobs=4):
        geo_rf = RandomForestClassifier(
            **geo_params,
            class_weight="balanced_subsample",
            random_state=SPLIT_CONFIG.random_state,
            n_jobs=4,
        )
        geo_rf.fit(X_geo_in, le.transform(geo_in["target_class"]))
    geo_holdout_metrics = evaluate_classification_predictions(
        geo_out["target_class"].to_numpy(),
        le.inverse_transform(geo_rf.predict(X_geo_out)),
        label_order,
    )

    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(RF_CLASSIFICATION_FEATURE_COLS, best_model.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    model_version = f"rf-cls-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    metrics_payload = {
        "target_classes": RF_CLASS_NAMES,
        "best_params": best_params,
        "tuning_trials": tuning_trials,
        "validation": val_metrics_final,
        "test": test_metrics_final,
        "baseline_most_frequent_test": baseline_test_metrics,
        "geographic_holdout_unseen_districts": geo_holdout_metrics,
        "feature_importance": importances,
        "leakage_guard": "All observed rainfall predictors strictly shifted by >= 1 day (<= t-1); day t rainfall excluded.",
    }

    metadata = {
        "model_key": "random_forest",
        "model_version": model_version,
        "algorithm": "RandomForestClassifier",
        "dataset_version": ds_meta["dataset_version"],
        "feature_columns": RF_CLASSIFICATION_FEATURE_COLS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "sample_counts": {
            "train": int(len(train_df)),
            "validation": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "periods": {
            "train": f"{ds_meta['date_min']} to {SPLIT_CONFIG.train_end_date}",
            "validation": f"{SPLIT_CONFIG.train_end_date} (excl) to {SPLIT_CONFIG.val_end_date}",
            "test": f"{SPLIT_CONFIG.val_end_date} (excl) to {ds_meta['date_max']}",
        },
        "model_parameters": best_model.get_params(),
        "metrics": metrics_payload,
    }

    artifact_dir = atomic_save_artifact_bundle(
        "random_forest",
        bundle={
            "model": best_model,
            "imputer": imputer,
            "label_encoder": le,
            "feature_columns": RF_CLASSIFICATION_FEATURE_COLS,
            "class_names": RF_CLASS_NAMES,
            "model_version": model_version,
            "metadata": metadata,
        },
        metadata=metadata,
    )
    metadata["artifact_location"] = str(artifact_dir)
    save_experiment_report("random_forest", metadata)
    update_db_model_registry(
        model_key="random_forest",
        name="Random Forest",
        category="Regression / Forecasting",
        algorithm="Balanced Ensemble Decision Tree Classifier",
        status="ready",
        metrics=metrics_payload,
    )
    return metadata


if __name__ == "__main__":
    print(json.dumps(train_random_forest_classifier(), indent=2, default=str))
