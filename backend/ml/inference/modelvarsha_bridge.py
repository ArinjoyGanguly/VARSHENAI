from __future__ import annotations

import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config.settings import BASE_DIR
from backend.data_pipeline.database.models import District, RainfallObservation, State

MODELVARSHA_DIR = BASE_DIR / "ml" / "modelvarsha"

MODELVARSHA_SUPERVISED_FEATURES: list[str] = [
    "rain_t",
    "rain_lag1",
    "rain_lag2",
    "rain_lag3",
    "rain_lag7",
    "roll_mean_3d",
    "roll_mean_7d",
    "roll_mean_14d",
    "roll_mean_30d",
    "roll_std_7d",
    "roll_max_7d",
    "wet_days_7d",
    "wet_days_30d",
    "consec_wet_days",
    "consec_dry_days",
    "climatology_doy_mean",
    "rainfall_departure_mm",
    "spatial_neighbor_mean_t",
    "spatial_neighbor_max_t",
    "spatial_neighbor_std_t",
    "lat",
    "lon",
    "doy_sin",
    "doy_cos",
    "month_sin",
    "month_cos",
    "is_monsoon",
]

MODELVARSHA_IF_FEATURES: list[str] = [
    "rain_t",
    "roll_mean_7d",
    "roll_mean_30d",
    "roll_std_7d",
    "consec_dry_days",
    "consec_wet_days",
    "climatology_doy_mean",
    "rainfall_departure_mm",
    "spatial_neighbor_mean_t",
    "doy_sin",
    "doy_cos",
]


def is_modelvarsha_available() -> bool:
    return (MODELVARSHA_DIR / "model_metadata.json").exists()


@lru_cache(maxsize=1)
def load_modelvarsha_metadata() -> dict[str, Any]:
    path = MODELVARSHA_DIR / "model_metadata.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=8)
def _load_joblib(rel_path: str) -> Any:
    full = MODELVARSHA_DIR / rel_path
    if not full.exists():
        raise FileNotFoundError(f"Missing modelvarsha artifact: {full}")
    return joblib.load(full)


def get_modelvarsha_metrics(model_key: str) -> dict[str, Any]:
    path = MODELVARSHA_DIR / "models" / model_key / "metrics.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def get_modelvarsha_feature_importances(model_key: str) -> list[dict[str, Any]]:
    path = MODELVARSHA_DIR / "models" / model_key / "feature_importances.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return [
        {"feature": str(r["feature"]), "importance": round(float(r["importance"]), 5)}
        for r in df.to_dict(orient="records")
    ]


@lru_cache(maxsize=1)
def get_modelvarsha_cluster_profiles() -> list[dict[str, Any]]:
    path = MODELVARSHA_DIR / "predictions" / "district_cluster_profiles.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return df.to_dict(orient="records")


@lru_cache(maxsize=1)
def get_modelvarsha_district_clusters() -> list[dict[str, Any]]:
    path = MODELVARSHA_DIR / "predictions" / "district_clusters.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return df.to_dict(orient="records")


@lru_cache(maxsize=1)
def get_modelvarsha_top_anomalies(limit: int = 200) -> list[dict[str, Any]]:
    path = MODELVARSHA_DIR / "predictions" / "isolation_forest_top_anomalies.csv"
    if not path.exists():
        return []
    df = pd.read_csv(path).head(limit)
    return df.to_dict(orient="records")


@lru_cache(maxsize=2)
def get_modelvarsha_test_series(model_type: str = "xgboost") -> list[dict[str, Any]]:
    fname = "xgb_test_predictions_sample.csv" if model_type == "xgboost" else "rf_test_predictions_sample.csv"
    path = MODELVARSHA_DIR / "predictions" / fname
    if not path.exists():
        return []
    df = pd.read_csv(path)
    daily = (
        df.groupby("date", as_index=False)
        .agg(
            actual_mm=("actual_rain_mm", "mean"),
            predicted_mm=("predicted_rain_mm", "mean"),
        )
        .sort_values("date")
    )
    return [
        {
            "date": str(r["date"]),
            "observedMm": round(float(r["actual_mm"]), 3),
            "predictedMm": round(float(r["predicted_mm"]), 3),
            "normalMm": None,
        }
        for r in daily.to_dict(orient="records")
    ]


@lru_cache(maxsize=1)
def get_modelvarsha_pca_summary() -> dict[str, Any]:
    exp_path = MODELVARSHA_DIR / "models" / "pca" / "explained_variance.csv"
    comp_path = MODELVARSHA_DIR / "netcdf_pca_components.parquet"
    metrics = get_modelvarsha_metrics("pca")
    explained = []
    if exp_path.exists():
        df_e = pd.read_csv(exp_path)
        explained = [
            {
                "component": str(r["component"]),
                "explained_variance_ratio": round(float(r["explained_variance_ratio"]), 5),
                "cumulative_variance_ratio": round(float(r["cumulative_variance_ratio"]), 5),
            }
            for r in df_e.head(20).to_dict(orient="records")
        ]
    projections = []
    if comp_path.exists():
        df_p = pd.read_parquet(comp_path)
        # Sample evenly or return last 365 days PC1/PC2/PC3 for interactive scatter
        sub = df_p.tail(365)
        date_col = "date" if "date" in sub.columns else ("time" if "time" in sub.columns else None)
        for idx, r in sub.iterrows():
            projections.append(
                {
                    "date": str(r[date_col])[:10] if date_col else str(idx),
                    "pc1": round(float(r["PC1"]), 4) if "PC1" in sub.columns else 0.0,
                    "pc2": round(float(r["PC2"]), 4) if "PC2" in sub.columns else 0.0,
                    "pc3": round(float(r["PC3"]), 4) if "PC3" in sub.columns else 0.0,
                }
            )
    return {
        "metrics": metrics,
        "explained_variance": explained,
        "temporal_projections": projections,
    }


def _build_district_spatiotemporal_vector(
    db: Session,
    district_identifier: str,
    observation_date: date | None = None,
) -> tuple[District, State, dict[str, float], str]:
    dist_row = db.execute(
        select(District, State)
        .join(State, State.id == District.state_id)
        .where(
            (District.district_code == district_identifier.lower())
            | (District.name.ilike(district_identifier.replace("-", " ")))
        )
    ).first()
    if dist_row is None:
        raise ValueError(f"District '{district_identifier}' not found.")
    dist, state = dist_row

    stmt = (
        select(RainfallObservation)
        .where(
            RainfallObservation.district_id == dist.id,
            RainfallObservation.is_missing.is_(False),
            RainfallObservation.daily_actual_mm.is_not(None),
        )
    )
    if observation_date is not None:
        stmt = stmt.where(RainfallObservation.observation_date <= observation_date)
    obs_rows = db.scalars(stmt.order_by(RainfallObservation.observation_date.desc()).limit(35)).all()
    if not obs_rows:
        raise ValueError(f"No valid rainfall observations available for '{district_identifier}'.")
    obs_rows.reverse()

    vals = np.array([float(o.daily_actual_mm or 0.0) for o in obs_rows], dtype=float)
    latest = obs_rows[-1]
    latest_date = latest.observation_date
    doy = latest_date.timetuple().tm_yday
    month = latest_date.month

    rain_t = vals[-1]
    rain_lag1 = vals[-2] if len(vals) >= 2 else rain_t
    rain_lag2 = vals[-3] if len(vals) >= 3 else rain_lag1
    rain_lag3 = vals[-4] if len(vals) >= 4 else rain_lag2
    rain_lag7 = vals[-8] if len(vals) >= 8 else vals[0]

    w3 = vals[-3:]
    w7 = vals[-7:]
    w14 = vals[-14:]
    w30 = vals[-30:]

    consec_wet = 0
    for v in reversed(vals):
        if v >= 2.5:
            consec_wet += 1
        else:
            break
    consec_dry = 0
    for v in reversed(vals):
        if v < 2.5:
            consec_dry += 1
        else:
            break

    clim = float(latest.daily_normal_mm or 0.0)
    dep_mm = rain_t - clim

    # Estimate spatial neighbor stats from same-state districts on the same date
    same_day_state = db.scalars(
        select(RainfallObservation.daily_actual_mm)
        .join(District, District.id == RainfallObservation.district_id)
        .where(
            District.state_id == state.id,
            RainfallObservation.observation_date == latest_date,
            RainfallObservation.is_missing.is_(False),
            RainfallObservation.daily_actual_mm.is_not(None),
        )
    ).all()
    nbr_vals = np.array([float(x) for x in same_day_state], dtype=float) if same_day_state else np.array([rain_t])

    vec = {
        "rain_t": float(rain_t),
        "rain_lag1": float(rain_lag1),
        "rain_lag2": float(rain_lag2),
        "rain_lag3": float(rain_lag3),
        "rain_lag7": float(rain_lag7),
        "roll_mean_3d": float(np.mean(w3)),
        "roll_mean_7d": float(np.mean(w7)),
        "roll_mean_14d": float(np.mean(w14)),
        "roll_mean_30d": float(np.mean(w30)),
        "roll_std_7d": float(np.std(w7, ddof=0)),
        "roll_max_7d": float(np.max(w7)),
        "wet_days_7d": float(np.sum(w7 >= 2.5)),
        "wet_days_30d": float(np.sum(w30 >= 2.5)),
        "consec_wet_days": float(consec_wet),
        "consec_dry_days": float(consec_dry),
        "climatology_doy_mean": clim,
        "rainfall_departure_mm": float(dep_mm),
        "spatial_neighbor_mean_t": float(np.mean(nbr_vals)),
        "spatial_neighbor_max_t": float(np.max(nbr_vals)),
        "spatial_neighbor_std_t": float(np.std(nbr_vals, ddof=0)),
        "lat": float(dist.centroid_lat or 21.0),
        "lon": float(dist.centroid_lon or 78.0),
        "doy_sin": float(math.sin(2.0 * math.pi * doy / 365.25)),
        "doy_cos": float(math.cos(2.0 * math.pi * doy / 365.25)),
        "month_sin": float(math.sin(2.0 * math.pi * month / 12.0)),
        "month_cos": float(math.cos(2.0 * math.pi * month / 12.0)),
        "is_monsoon": 1.0 if month in (6, 7, 8, 9) else 0.0,
    }
    return dist, state, vec, str(latest_date)


def predict_next_day_with_modelvarsha(
    db: Session,
    district: str,
    observation_date: date | None = None,
    model_type: str = "xgboost",
) -> dict[str, Any]:
    dist, state, vec, base_date = _build_district_spatiotemporal_vector(db, district, observation_date)
    X = np.array([[vec[col] for col in MODELVARSHA_SUPERVISED_FEATURES]], dtype=np.float32)

    if model_type == "random_forest":
        model = _load_joblib("models/random_forest/random_forest_regressor.joblib")
        metrics = get_modelvarsha_metrics("random_forest")
        model_label = "RandomForestRegressor (modelvarsha)"
    else:
        model = _load_joblib("models/xgboost/xgboost_regressor.joblib")
        metrics = get_modelvarsha_metrics("xgboost")
        model_label = "XGBRegressor (modelvarsha)"

    pred_mm = max(0.0, float(model.predict(X)[0]))
    test_rmse = float(metrics.get("test_metrics", {}).get("rmse", 9.96))

    return {
        "model_source": "modelvarsha/VARSHAAI_ML",
        "model_name": model_label,
        "district_code": dist.district_code,
        "district": f"{dist.name}, {state.name}",
        "base_observation_date": base_date,
        "horizon_days": 1,
        "predicted_rainfall_mm": round(pred_mm, 3),
        "uncertainty_lower_mm": round(max(0.0, pred_mm - test_rmse), 3),
        "uncertainty_upper_mm": round(pred_mm + test_rmse, 3),
        "observed_today_mm": round(vec["rain_t"], 2),
        "climatology_normal_mm": round(vec["climatology_doy_mean"], 2),
        "test_rmse_mm": round(test_rmse, 4),
        "test_r2": metrics.get("test_metrics", {}).get("r2"),
    }


def score_anomaly_with_modelvarsha(
    db: Session,
    district: str,
    observation_date: date | None = None,
) -> dict[str, Any]:
    dist, state, vec, obs_date = _build_district_spatiotemporal_vector(db, district, observation_date)
    scaler = _load_joblib("models/isolation_forest/isolation_forest_scaler.joblib")
    iso = _load_joblib("models/isolation_forest/isolation_forest_model.joblib")

    X = scaler.transform(np.array([[vec[col] for col in MODELVARSHA_IF_FEATURES]], dtype=np.float32))
    is_anom = bool(iso.predict(X)[0] == -1)
    score = float(iso.decision_function(X)[0])

    if not is_anom:
        cat = "Normal Pattern"
    elif vec["rain_t"] >= 35.0 or vec["rainfall_departure_mm"] >= 25.0:
        cat = "Unusually Heavy Rainfall"
    elif vec["consec_dry_days"] >= 30 and vec["rain_t"] < 2.5:
        cat = "Unusually Dry Period"
    else:
        cat = "Abnormal Pattern"

    return {
        "model_source": "modelvarsha/VARSHAAI_ML",
        "district": f"{dist.name}, {state.name}",
        "observation_date": obs_date,
        "observed_rainfall_mm": round(vec["rain_t"], 2),
        "climatology_normal_mm": round(vec["climatology_doy_mean"], 2),
        "roll_mean_7d_mm": round(vec["roll_mean_7d"], 2),
        "consec_dry_days": int(vec["consec_dry_days"]),
        "is_anomaly": is_anom,
        "anomaly_score": round(score, 5),
        "anomaly_category": cat,
    }
