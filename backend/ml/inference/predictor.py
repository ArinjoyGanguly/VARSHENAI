from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.data_pipeline.database.models import (
    District,
    RainfallFeature,
    RainfallObservation,
    State,
)
from backend.ml.configs.ml_config import ARTIFACTS_DIR, EXPERIMENTS_DIR
from backend.ml.explainability.explainer import explain_anomaly_observation
from backend.ml.features.builders import SEASON_CODE_MAP
from backend.ml.preprocessing.scalers import prepare_numeric_matrix


class ArtifactNotFoundError(FileNotFoundError):
    """Raised when a requested trained ML artifact is not available on disk."""


_ARTIFACT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def load_artifact_bundle(model_key: str, artifacts_root: Path | None = None) -> dict[str, Any]:
    root = artifacts_root or ARTIFACTS_DIR
    bundle_path = root / model_key / "model_bundle.joblib"
    if not bundle_path.exists():
        raise ArtifactNotFoundError(
            f"Trained artifact for '{model_key}' not found at {bundle_path}. "
            f"Run python -m backend.ml.training.train_all first."
        )
    mtime = bundle_path.stat().st_mtime
    cached = _ARTIFACT_CACHE.get(model_key)
    if cached and cached[0] == mtime:
        return cached[1]
    bundle = joblib.load(bundle_path)
    _ARTIFACT_CACHE[model_key] = (mtime, bundle)
    return bundle


def load_model_metadata(model_key: str, artifacts_root: Path | None = None) -> dict[str, Any] | None:
    root = artifacts_root or ARTIFACTS_DIR
    meta_path = root / model_key / "metadata.json"
    if not meta_path.exists():
        return None
    with meta_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_comparison_report() -> dict[str, Any] | None:
    comp_path = EXPERIMENTS_DIR / "model_comparison_report.json"
    if not comp_path.exists():
        return None
    with comp_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _resolve_district_and_history(
    db: Session,
    district_identifier: str,
    observation_date: date | None = None,
) -> tuple[District, State, list[tuple[RainfallObservation, RainfallFeature | None]]]:
    dist_row = db.execute(
        select(District, State)
        .join(State, State.id == District.state_id)
        .where(
            (District.district_code == district_identifier.lower())
            | (District.name.ilike(district_identifier.replace("-", " ")))
        )
    ).first()
    if dist_row is None:
        raise ValueError(f"District '{district_identifier}' not found in database.")
    district, state = dist_row

    stmt = (
        select(RainfallObservation, RainfallFeature)
        .outerjoin(RainfallFeature, RainfallFeature.observation_id == RainfallObservation.id)
        .where(RainfallObservation.district_id == district.id)
    )
    if observation_date is not None:
        stmt = stmt.where(RainfallObservation.observation_date <= observation_date)
    rows = db.execute(stmt.order_by(RainfallObservation.observation_date.desc()).limit(35)).all()
    rows.reverse()  # chronological ascending
    return district, state, rows


def infer_anomaly(
    db: Session | None,
    district: str | None = None,
    observation_date: date | None = None,
    features_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bundle = load_artifact_bundle("isolation_forest")
    model = bundle["model"]
    preprocessor = bundle["preprocessor"]
    feature_cols: list[str] = bundle["feature_columns"]

    row_dict: dict[str, Any] = {}
    dist_label = district or "custom_input"
    obs_date_str = str(observation_date) if observation_date else None

    if db is not None and district:
        dist_obj, st_obj, hist = _resolve_district_and_history(db, district, observation_date)
        dist_label = f"{dist_obj.name}, {st_obj.name}"
        if not hist and not features_override:
            raise ValueError(f"No rainfall observations found for district '{district}'.")
        if hist:
            obs, feat = hist[-1]
            obs_date_str = str(obs.observation_date)
            row_dict = {
                "daily_actual_clean_mm": obs.daily_actual_mm,
                "daily_normal_mm": obs.daily_normal_mm,
                "annual_running_mean_mm": feat.annual_running_mean_mm if feat else None,
                "annual_running_std_mm": feat.annual_running_std_mm if feat else None,
                "cumulative_season_mm": feat.cumulative_season_mm if feat else None,
                "rolling_7d_mm": feat.rolling_7d_mm if feat else None,
                "rolling_30d_mm": feat.rolling_30d_mm if feat else None,
                "departure_pct": obs.daily_departure_pct,
                "consecutive_dry_days": feat.consecutive_dry_days if feat else 0,
                "month": obs.observation_date.month,
                "season_code": SEASON_CODE_MAP.get(feat.season, 0) if feat else 0,
            }

    if features_override:
        row_dict.update(features_override)

    df_in = pd.DataFrame([row_dict])
    X_in = preprocessor.transform(prepare_numeric_matrix(df_in, feature_cols))
    is_anomaly = bool(model.predict(X_in)[0] == -1)
    score = float(model.decision_function(X_in)[0])
    exp = explain_anomaly_observation(row_dict, score, is_anomaly)

    return {
        "model_version": bundle["model_version"],
        "district": dist_label,
        "observation_date": obs_date_str,
        "observed_rainfall_mm": row_dict.get("daily_actual_clean_mm"),
        "daily_normal_mm": row_dict.get("daily_normal_mm"),
        "historical_mean_mm": row_dict.get("annual_running_mean_mm"),
        "anomaly_score": round(score, 5),
        "is_anomaly": is_anomaly,
        "anomaly_category": exp["anomaly_category"],
        "explanation": exp["explanation"],
        "caveat": exp["caveat"],
    }


def infer_classification(
    db: Session | None,
    district: str | None = None,
    observation_date: date | None = None,
    features_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bundle = load_artifact_bundle("random_forest")
    model = bundle["model"]
    imputer = bundle["imputer"]
    le = bundle["label_encoder"]
    feature_cols: list[str] = bundle["feature_columns"]
    class_names: dict[str, str] = bundle["class_names"]

    row_dict: dict[str, Any] = {}
    dist_label = district or "custom_input"
    obs_date_str = str(observation_date) if observation_date else None

    if db is not None and district:
        dist_obj, st_obj, hist = _resolve_district_and_history(db, district, observation_date)
        dist_label = f"{dist_obj.name}, {st_obj.name}"
        if len(hist) < 2 and not features_override:
            raise ValueError(
                f"Need at least 2 observations for lagged classification in district '{district}'."
            )
        if hist:
            target_obs, target_feat = hist[-1]
            prev_obs, prev_feat = hist[-2] if len(hist) >= 2 else hist[-1]
            prev2_obs, _ = hist[-3] if len(hist) >= 3 else (prev_obs, prev_feat)
            obs_date_str = str(target_obs.observation_date)
            row_dict = {
                "prev_1d_actual_mm": prev_obs.daily_actual_mm,
                "prev_2d_actual_mm": prev2_obs.daily_actual_mm,
                "prev_7d_rolling_mm": prev_feat.rolling_7d_mm if prev_feat else None,
                "prev_14d_rolling_mm": prev_feat.rolling_14d_mm if prev_feat else None,
                "prev_30d_rolling_mm": prev_feat.rolling_30d_mm if prev_feat else None,
                "prev_departure_pct": prev_obs.daily_departure_pct,
                "prev_cumulative_season_mm": prev_feat.cumulative_season_mm if prev_feat else None,
                "prev_hist_mean_mm": prev_feat.annual_running_mean_mm if prev_feat else None,
                "prev_hist_std_mm": prev_feat.annual_running_std_mm if prev_feat else None,
                "prev_consecutive_dry_days": prev_feat.consecutive_dry_days if prev_feat else 0,
                "prev_consecutive_wet_days": prev_feat.consecutive_wet_days if prev_feat else 0,
                "daily_normal_mm": target_obs.daily_normal_mm,
                "month": target_obs.observation_date.month,
                "day_of_year": target_obs.observation_date.timetuple().tm_yday,
                "season_code": SEASON_CODE_MAP.get(target_feat.season, 0) if target_feat else 0,
                "centroid_lat": dist_obj.centroid_lat,
                "centroid_lon": dist_obj.centroid_lon,
                "area_sq_km": dist_obj.area_sq_km,
            }

    if features_override:
        row_dict.update(features_override)

    X_in = imputer.transform(prepare_numeric_matrix(pd.DataFrame([row_dict]), feature_cols))
    probs = model.predict_proba(X_in)[0]
    pred_idx = int(np.argmax(probs))
    pred_code = str(le.inverse_transform([pred_idx])[0])

    return {
        "model_version": bundle["model_version"],
        "district": dist_label,
        "observation_date": obs_date_str,
        "predicted_category_code": pred_code,
        "predicted_category_name": class_names.get(pred_code, pred_code),
        "class_probabilities": {
            str(le.inverse_transform([i])[0]): round(float(p), 4) for i, p in enumerate(probs)
        },
        "note": "Model-predicted category based solely on prior-day lagged conditions and climatology (separate from source IMD category).",
    }


def infer_prediction(
    db: Session | None,
    district: str | None = None,
    observation_date: date | None = None,
    horizon_days: int = 1,
    features_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if horizon_days not in (1, 7, 30):
        raise ValueError("Supported prediction horizons are 1, 7, and 30 days.")

    bundle = load_artifact_bundle("xgboost")
    if horizon_days == 30 and "model_30d" not in bundle:
        raise ValueError(
            "30-day horizon artifact is not available yet; multi-year training is required."
        )

    if horizon_days == 1:
        model = bundle["model"]
        imputer = bundle["imputer"]
        horizon_key = "horizon_1d_next_day"
    elif horizon_days == 7:
        model = bundle["model_7d"]
        imputer = bundle["imputer_7d"]
        horizon_key = "horizon_7d_cumulative"
    else:
        model = bundle["model_30d"]
        imputer = bundle["imputer_30d"]
        horizon_key = "horizon_30d_cumulative"
    feature_cols: list[str] = bundle["feature_columns"]

    row_dict: dict[str, Any] = {}
    dist_label = district or "custom_input"
    base_date_str = str(observation_date) if observation_date else None

    if db is not None and district:
        dist_obj, st_obj, hist = _resolve_district_and_history(db, district, observation_date)
        dist_label = f"{dist_obj.name}, {st_obj.name}"
        if not hist and not features_override:
            raise ValueError(f"No rainfall observations found for district '{district}'.")
        if hist:
            obs, feat = hist[-1]
            prev_obs, _ = hist[-2] if len(hist) >= 2 else (obs, feat)
            base_date_str = str(obs.observation_date)
            target_dt = pd.Timestamp(obs.observation_date) + pd.Timedelta(days=horizon_days)
            row_dict = {
                "lag_1d_mm": obs.daily_actual_mm,
                "lag_2d_mm": prev_obs.daily_actual_mm,
                "rolling_7d_mm": feat.rolling_7d_mm if feat else None,
                "rolling_14d_mm": feat.rolling_14d_mm if feat else None,
                "rolling_30d_mm": feat.rolling_30d_mm if feat else None,
                "rolling_90d_mm": feat.rolling_90d_mm if feat else None,
                "hist_monthly_mean_mm": feat.annual_running_mean_mm if feat else None,
                "historical_seasonal_mean_mm": feat.historical_seasonal_mean_mm if feat else None,
                "rainfall_variability_cv": feat.rainfall_variability_cv if feat else None,
                "consecutive_dry_days": feat.consecutive_dry_days if feat else 0,
                "consecutive_wet_days": feat.consecutive_wet_days if feat else 0,
                "target_daily_normal_mm": (obs.daily_normal_mm * horizon_days) if obs.daily_normal_mm is not None else None,
                "target_month": int(target_dt.month),
                "target_day_of_year": int(target_dt.dayofyear),
                "centroid_lat": dist_obj.centroid_lat,
                "centroid_lon": dist_obj.centroid_lon,
                "area_sq_km": dist_obj.area_sq_km,
            }

    if features_override:
        row_dict.update(features_override)

    X_in = imputer.transform(prepare_numeric_matrix(pd.DataFrame([row_dict]), feature_cols))
    pred_mm = max(0.0, float(model.predict(X_in)[0]))

    # Uncertainty estimate derived from actual validation/test residual std
    res_std = float(
        bundle["metadata"]["metrics"][horizon_key]["test"].get("residual_std_mm") or 0.0
    )

    return {
        "model_version": bundle["model_version"],
        "district": dist_label,
        "base_observation_date": base_date_str,
        "horizon_days": horizon_days,
        "predicted_rainfall_mm": round(pred_mm, 3),
        "uncertainty_lower_mm": round(max(0.0, pred_mm - res_std), 3),
        "uncertainty_upper_mm": round(pred_mm + res_std, 3),
        "test_rmse_mm": bundle["metadata"]["metrics"][horizon_key]["test"]["rmse_mm"],
        "disclaimer": (
            "Research-based historical model estimate with empirical residual uncertainty; "
            "not an operational numerical weather forecast."
        ),
    }
