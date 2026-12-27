from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.impute import SimpleImputer
from sklearn.model_selection import TimeSeriesSplit
from xgboost import XGBRegressor

from backend.ml.configs.ml_config import SPLIT_CONFIG, ensure_ml_directories
from backend.ml.datasets.loader import (
    chronological_split,
    geographic_holdout_split,
    load_verified_feature_dataset,
)
from backend.ml.evaluation.metrics import (
    build_residual_histogram,
    evaluate_regression_predictions,
)
from backend.ml.features.builders import (
    XGB_PREDICTION_FEATURE_COLS,
    build_prediction_dataset,
)
from backend.ml.preprocessing.scalers import (
    atomic_save_artifact_bundle,
    prepare_numeric_matrix,
)
from backend.ml.training.common import save_experiment_report, update_db_model_registry


def _train_single_horizon(df: pd.DataFrame, horizon_days: int) -> dict[str, Any]:
    pred_df = build_prediction_dataset(df, horizon_days=horizon_days)
    train_df, val_df, test_df = chronological_split(pred_df, date_col="target_date")

    X_train_raw = prepare_numeric_matrix(train_df, XGB_PREDICTION_FEATURE_COLS)
    X_val_raw = prepare_numeric_matrix(val_df, XGB_PREDICTION_FEATURE_COLS)
    X_test_raw = prepare_numeric_matrix(test_df, XGB_PREDICTION_FEATURE_COLS)

    imputer = SimpleImputer(strategy="median")
    X_train = imputer.fit_transform(X_train_raw)
    X_val = imputer.transform(X_val_raw)
    X_test = imputer.transform(X_test_raw)

    y_train = train_df["target_rainfall_mm"].to_numpy(dtype=float)
    y_val = val_df["target_rainfall_mm"].to_numpy(dtype=float)
    y_test = test_df["target_rainfall_mm"].to_numpy(dtype=float)

    # Rolling-origin CV on pre-test (train + val) sorted chronologically
    pretest_df = pd.concat([train_df, val_df], ignore_index=True).sort_values("target_date")
    unique_dates = sorted(pretest_df["target_date"].unique())
    tscv = TimeSeriesSplit(n_splits=3)
    rolling_cv_folds: list[dict[str, Any]] = []
    for fold_idx, (tr_d_idx, va_d_idx) in enumerate(tscv.split(unique_dates), start=1):
        tr_dates = set(np.array(unique_dates)[tr_d_idx])
        va_dates = set(np.array(unique_dates)[va_d_idx])
        f_tr = pretest_df[pretest_df["target_date"].isin(tr_dates)]
        f_va = pretest_df[pretest_df["target_date"].isin(va_dates)]
        f_imp = SimpleImputer(strategy="median")
        X_f_tr = f_imp.fit_transform(prepare_numeric_matrix(f_tr, XGB_PREDICTION_FEATURE_COLS))
        X_f_va = f_imp.transform(prepare_numeric_matrix(f_va, XGB_PREDICTION_FEATURE_COLS))
        f_model = XGBRegressor(
            n_estimators=180,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.85,
            colsample_bytree=0.85,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=SPLIT_CONFIG.random_state,
            n_jobs=4,
        )
        f_model.fit(X_f_tr, f_tr["target_rainfall_mm"].to_numpy(dtype=float))
        f_pred = np.clip(f_model.predict(X_f_va), 0.0, None)
        fold_m = evaluate_regression_predictions(f_va["target_rainfall_mm"].to_numpy(dtype=float), f_pred)
        rolling_cv_folds.append({"fold": fold_idx, **fold_m})

    # Tune hyperparameters on validation RMSE (including Tweedie for zero-inflated rainfall)
    param_grid = [
        {"objective": "reg:squarederror", "n_estimators": 220, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.85, "colsample_bytree": 0.85},
        {"objective": "reg:squarederror", "n_estimators": 280, "max_depth": 6, "learning_rate": 0.04, "subsample": 0.85, "colsample_bytree": 0.85},
        {"objective": "reg:tweedie", "tweedie_variance_power": 1.45, "n_estimators": 260, "max_depth": 5, "learning_rate": 0.04, "subsample": 0.85, "colsample_bytree": 0.85},
        {"objective": "reg:tweedie", "tweedie_variance_power": 1.55, "n_estimators": 300, "max_depth": 6, "learning_rate": 0.04, "subsample": 0.9, "colsample_bytree": 0.9},
    ]
    tuning_trials: list[dict[str, Any]] = []
    best_model: XGBRegressor | None = None
    best_val_rmse = float("inf")
    best_params: dict[str, Any] = {}

    for params in param_grid:
        print(f"  [XGB {horizon_days}d] Tuning {params} on {len(X_train)} rows...", flush=True)
        model = XGBRegressor(
            **params,
            tree_method="hist",
            random_state=SPLIT_CONFIG.random_state,
            n_jobs=4,
        )
        model.fit(X_train, y_train)
        val_pred = np.clip(model.predict(X_val), 0.0, None)
        vm = evaluate_regression_predictions(y_val, val_pred)
        tuning_trials.append({**params, "val_rmse_mm": vm["rmse_mm"], "val_mae_mm": vm["mae_mm"]})
        if vm["rmse_mm"] < best_val_rmse:
            best_val_rmse = vm["rmse_mm"]
            best_model = model
            best_params = params

    assert best_model is not None

    y_val_pred = np.clip(best_model.predict(X_val), 0.0, None)
    y_test_pred = np.clip(best_model.predict(X_test), 0.0, None)

    val_metrics = evaluate_regression_predictions(y_val, y_val_pred)
    test_metrics = evaluate_regression_predictions(y_test, y_test_pred)

    # Baselines on untouched test set
    persist_pred = np.clip(test_df["baseline_persistence_mm"].fillna(0.0).to_numpy(dtype=float), 0.0, None)
    clim_pred = np.clip(test_df["baseline_climatology_mm"].fillna(0.0).to_numpy(dtype=float), 0.0, None)
    baseline_persistence = evaluate_regression_predictions(y_test, persist_pred)
    baseline_climatology = evaluate_regression_predictions(y_test, clim_pred)

    # Error breakdown by season (on val+test combined so both SW Monsoon/Post-Monsoon if present are captured)
    eval_df = pd.concat(
        [
            val_df.assign(y_true=y_val, y_pred=y_val_pred, split="validation"),
            test_df.assign(y_true=y_test, y_pred=y_test_pred, split="test"),
        ],
        ignore_index=True,
    )
    error_by_season = {}
    for s_name, grp in eval_df.groupby("target_season"):
        error_by_season[str(s_name)] = evaluate_regression_predictions(
            grp["y_true"].to_numpy(), grp["y_pred"].to_numpy()
        )

    # Error by rainfall intensity bucket on test set
    test_eval = test_df.assign(y_true=y_test, y_pred=y_test_pred).copy()
    test_eval["intensity_bucket"] = np.select(
        [
            test_eval["y_true"] == 0.0,
            (test_eval["y_true"] > 0.0) & (test_eval["y_true"] < 15.6),
            (test_eval["y_true"] >= 15.6) & (test_eval["y_true"] < 64.5),
            test_eval["y_true"] >= 64.5,
        ],
        ["Dry (0 mm)", "Light (0.1-15.5 mm)", "Moderate (15.6-64.4 mm)", "Heavy (>=64.5 mm)"],
        default="Other",
    )
    error_by_intensity = {
        str(b): evaluate_regression_predictions(grp["y_true"].to_numpy(), grp["y_pred"].to_numpy())
        for b, grp in test_eval.groupby("intensity_bucket")
    }

    # District-level performance summary on test set
    district_perf = []
    for d_code, grp in test_eval.groupby("district_code"):
        ae = np.abs(grp["y_true"] - grp["y_pred"])
        district_perf.append(
            {
                "district_code": str(d_code),
                "district_name": str(grp["district_raw"].iloc[0]),
                "state_name": str(grp["state_norm"].iloc[0]),
                "test_days": int(len(grp)),
                "mae_mm": round(float(ae.mean()), 3),
                "mean_actual_mm": round(float(grp["y_true"].mean()), 3),
            }
        )
    district_perf.sort(key=lambda x: x["mae_mm"])

    # Geographic holdout evaluation (unseen districts)
    geo_in, geo_out = geographic_holdout_split(pred_df)
    geo_imp = SimpleImputer(strategy="median")
    X_geo_in = geo_imp.fit_transform(prepare_numeric_matrix(geo_in, XGB_PREDICTION_FEATURE_COLS))
    X_geo_out = geo_imp.transform(prepare_numeric_matrix(geo_out, XGB_PREDICTION_FEATURE_COLS))
    geo_model = XGBRegressor(
        **best_params,
        tree_method="hist",
        random_state=SPLIT_CONFIG.random_state,
        n_jobs=4,
    )
    geo_model.fit(X_geo_in, geo_in["target_rainfall_mm"].to_numpy(dtype=float))
    geo_pred = np.clip(geo_model.predict(X_geo_out), 0.0, None)
    geo_holdout_metrics = evaluate_regression_predictions(
        geo_out["target_rainfall_mm"].to_numpy(dtype=float), geo_pred
    )

    # Feature importance & SHAP explainability on representative test slice
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(XGB_PREDICTION_FEATURE_COLS, best_model.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    shap_summary: list[dict[str, Any]] = []
    if len(X_test) > 0:
        sample_n = min(350, len(X_test))
        explainer = shap.TreeExplainer(best_model)
        shap_vals = explainer.shap_values(X_test[:sample_n])
        mean_abs_shap = np.mean(np.abs(shap_vals), axis=0)
        shap_summary = sorted(
            [
                {"feature": col, "mean_abs_shap": round(float(val), 4)}
                for col, val in zip(XGB_PREDICTION_FEATURE_COLS, mean_abs_shap)
            ],
            key=lambda x: x["mean_abs_shap"],
            reverse=True,
        )

    # Sample actual vs predicted pairs for chart rendering
    chart_sample = (
        test_eval.groupby("target_date", as_index=False)
        .agg(mean_actual_mm=("y_true", "mean"), mean_predicted_mm=("y_pred", "mean"))
        .sort_values("target_date")
    )
    actual_vs_predicted_daily_avg = [
        {
            "date": str(pd.Timestamp(r["target_date"]).date()),
            "actual_mm": round(float(r["mean_actual_mm"]), 3),
            "predicted_mm": round(float(r["mean_predicted_mm"]), 3),
        }
        for r in chart_sample.to_dict(orient="records")
    ]

    return {
        "horizon_days": horizon_days,
        "model": best_model,
        "imputer": imputer,
        "best_params": best_params,
        "sample_counts": {
            "train": int(len(train_df)),
            "validation": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "metrics": {
            "tuning_trials": tuning_trials,
            "rolling_origin_cv": rolling_cv_folds,
            "validation": val_metrics,
            "test": test_metrics,
            "baseline_persistence_test": baseline_persistence,
            "baseline_climatology_test": baseline_climatology,
            "geographic_holdout_unseen_districts": geo_holdout_metrics,
            "error_by_season": error_by_season,
            "error_by_intensity": error_by_intensity,
            "residual_histogram": build_residual_histogram(y_test, y_test_pred),
            "actual_vs_predicted_daily_avg": actual_vs_predicted_daily_avg,
            "district_performance_best_5": district_perf[:5],
            "district_performance_worst_5": district_perf[-5:],
            "feature_importance": importances,
            "shap_mean_abs": shap_summary,
        },
    }


def train_xgboost_prediction() -> dict[str, Any]:
    ensure_ml_directories()
    df, ds_meta = load_verified_feature_dataset()

    res_1d = _train_single_horizon(df, horizon_days=1)
    res_7d = _train_single_horizon(df, horizon_days=7)

    supports_30d = ds_meta["unique_dates"] >= 365
    res_30d = _train_single_horizon(df, horizon_days=30) if supports_30d else None

    model_version = f"xgb-pred-v2-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    combined_metrics: dict[str, Any] = {
        "horizon_1d_next_day": res_1d["metrics"],
        "horizon_7d_cumulative": res_7d["metrics"],
        "horizon_30d_cumulative": res_30d["metrics"] if res_30d else None,
        "horizon_30d_status": (
            {"status": "ready", "unique_dates": ds_meta["unique_dates"]}
            if res_30d
            else {
                "status": "insufficient_temporal_coverage",
                "reason": (
                    f"Available dataset spans {ds_meta['unique_dates']} days ({ds_meta['date_min']} to {ds_meta['date_max']}). "
                    "Reliable 30-day seasonal forecasting requires multi-year historical coverage."
                ),
            }
        ),
        "research_disclaimer": (
            "Research-based historical statistical estimates only. Does not incorporate real-time "
            "numerical weather prediction (NWP) atmospheric dynamics and is not an operational forecast."
        ),
    }

    split_dates = chronological_split(df[["observation_date"]])
    tr_min = str(pd.to_datetime(split_dates[0]["observation_date"]).min().date()) if len(split_dates[0]) else ds_meta["date_min"]
    tr_max = str(pd.to_datetime(split_dates[0]["observation_date"]).max().date()) if len(split_dates[0]) else SPLIT_CONFIG.train_end_date
    va_min = str(pd.to_datetime(split_dates[1]["observation_date"]).min().date()) if len(split_dates[1]) else ""
    va_max = str(pd.to_datetime(split_dates[1]["observation_date"]).max().date()) if len(split_dates[1]) else ""
    te_min = str(pd.to_datetime(split_dates[2]["observation_date"]).min().date()) if len(split_dates[2]) else ""
    te_max = str(pd.to_datetime(split_dates[2]["observation_date"]).max().date()) if len(split_dates[2]) else ds_meta["date_max"]

    metadata = {
        "model_key": "xgboost",
        "model_version": model_version,
        "algorithm": "XGBRegressor",
        "dataset_version": ds_meta["dataset_version"],
        "feature_columns": XGB_PREDICTION_FEATURE_COLS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "sample_counts_1d": res_1d["sample_counts"],
        "sample_counts_7d": res_7d["sample_counts"],
        "sample_counts_30d": res_30d["sample_counts"] if res_30d else None,
        "periods": {
            "train": f"{tr_min} to {tr_max}",
            "validation": f"{va_min} to {va_max}",
            "test": f"{te_min} to {te_max}",
        },
        "model_parameters_1d": res_1d["model"].get_params(),
        "model_parameters_7d": res_7d["model"].get_params(),
        "model_parameters_30d": res_30d["model"].get_params() if res_30d else None,
        "metrics": combined_metrics,
    }

    bundle_payload: dict[str, Any] = {
        "model": res_1d["model"],
        "imputer": res_1d["imputer"],
        "model_7d": res_7d["model"],
        "imputer_7d": res_7d["imputer"],
        "feature_columns": XGB_PREDICTION_FEATURE_COLS,
        "model_version": model_version,
        "metadata": metadata,
    }
    if res_30d:
        bundle_payload["model_30d"] = res_30d["model"]
        bundle_payload["imputer_30d"] = res_30d["imputer"]

    artifact_dir = atomic_save_artifact_bundle(
        "xgboost",
        bundle=bundle_payload,
        metadata=metadata,
    )
    metadata["artifact_location"] = str(artifact_dir)
    save_experiment_report("xgboost", metadata)
    update_db_model_registry(
        model_key="xgboost",
        name="XGBoost",
        category="Regression / Forecasting",
        algorithm="Gradient Boosted Decision Tree Regressor",
        status="ready",
        metrics=combined_metrics,
    )
    return metadata


if __name__ == "__main__":
    print(json.dumps(train_xgboost_prediction(), indent=2, default=str))
