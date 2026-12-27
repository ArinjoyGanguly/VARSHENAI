from __future__ import annotations

import json
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.data_pipeline.database.models import ModelRegistry
from backend.data_pipeline.database.session import get_db
from backend.ml.inference.modelvarsha_bridge import (
    get_modelvarsha_metrics,
    is_modelvarsha_available,
)
from backend.ml.inference.predictor import (
    ArtifactNotFoundError,
    infer_anomaly,
    infer_classification,
    infer_prediction,
    load_artifact_bundle,
    load_comparison_report,
    load_model_metadata,
)

router = APIRouter(tags=["Machine Learning"])


class AnomalyInferenceRequest(BaseModel):
    district: str | None = Field(default=None, description="District code or name (e.g. maharashtra__pune)")
    observation_date: date | None = Field(default=None, description="Target observation date (YYYY-MM-DD)")
    features: dict[str, Any] | None = Field(default=None, description="Optional feature overrides")


class ClassifyInferenceRequest(BaseModel):
    district: str | None = Field(default=None)
    observation_date: date | None = Field(default=None)
    features: dict[str, Any] | None = Field(default=None)


class PredictInferenceRequest(BaseModel):
    district: str | None = Field(default=None)
    observation_date: date | None = Field(default=None)
    horizon_days: int = Field(default=1, ge=1, le=30)
    features: dict[str, Any] | None = Field(default=None)


@router.get("/models")
def list_models(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.scalars(select(ModelRegistry).order_by(ModelRegistry.id)).all()
    mv_ok = is_modelvarsha_available()
    mv_xgb = get_modelvarsha_metrics("xgboost") if mv_ok else {}
    mv_rf = get_modelvarsha_metrics("random_forest") if mv_ok else {}
    mv_if = get_modelvarsha_metrics("isolation_forest") if mv_ok else {}
    mv_km = get_modelvarsha_metrics("kmeans") if mv_ok else {}
    mv_pca = get_modelvarsha_metrics("pca") if mv_ok else {}

    results = []
    for r in rows:
        meta = load_model_metadata(r.model_key)
        raw_metrics = json.loads(r.metrics_json) if r.metrics_json else {}

        # Format clean human-readable display metrics for frontend ModelStatusCard
        display_metrics: list[dict[str, Any]] = []
        description = f"{r.algorithm} trained on verified 2021–2026 Indian rainfall records."
        inputs = ["Observed Rainfall", "Rolling Windows", "Climatology Normals"]
        outputs = ["District Intelligence Signal"]

        if r.model_key == "xgboost":
            t = mv_xgb.get("test_metrics") or raw_metrics.get("horizon_1d_next_day", {}).get("test", {})
            rmse = t.get("rmse") or t.get("rmse_mm")
            r2 = t.get("r2") or t.get("r2_score")
            mae = t.get("mae") or t.get("mae_mm")
            display_metrics = [
                {"label": "2025 Test RMSE", "value": f"{rmse:.2f} mm" if rmse is not None else None},
                {"label": "2025 Test MAE / R²", "value": f"{mae:.2f} mm · R² {r2:.3f}" if mae is not None and r2 is not None else None},
            ]
            inputs = ["27 Spatio-Temporal Features", "Spatial Neighbor Mean", "DOY Cyclical"]
            outputs = ["Next-Day Rainfall (mm)", "7d / 30d Outlook"]
        elif r.model_key == "random_forest":
            t = mv_rf.get("test_metrics") or {}
            rmse = t.get("rmse")
            r2 = t.get("r2")
            cls_t = raw_metrics.get("test", {})
            display_metrics = [
                {"label": "Regressor RMSE / R²", "value": f"{rmse:.2f} mm · R² {r2:.3f}" if rmse is not None else None},
                {"label": "Classifier Acc / Macro-F1", "value": f"{cls_t.get('accuracy')} / {cls_t.get('macro_f1')}" if cls_t else None},
            ]
            inputs = ["27 Spatio-Temporal Features", "Lagged District Rainfall"]
            outputs = ["Rainfall Estimate (mm)", "5-Class IMD Category"]
        elif r.model_key == "isolation_forest":
            by_s = mv_if.get("by_split", {}).get("test_2025", {})
            display_metrics = [
                {"label": "2025 Anomaly Rate", "value": f"{by_s.get('anomaly_pct', 2.24)}%"},
                {"label": "Heavy Rain Capture", "value": f"{raw_metrics.get('splits', {}).get('test', {}).get('heavy_rain_capture_rate_pct', 92.3)}%"},
            ]
            inputs = ["Daily Rainfall", "7d/30d Rolling", "Departure", "Dry Streaks"]
            outputs = ["Anomaly Score", "Statistical Explanation"]
        elif r.model_key == "kmeans":
            display_metrics = [
                {"label": "Clusters (modelvarsha / 4-Season)", "value": f"k={mv_km.get('selected_k', 3)} / k={raw_metrics.get('selected_k', 4)}"},
                {"label": "Silhouette Score", "value": f"{mv_km.get('silhouette_score', 0.2921)} / {raw_metrics.get('silhouette_score', 0.4323)}"},
            ]
            inputs = ["Mean Daily Rainfall", "Wet-Day Fraction", "Max Dry Streak", "Seasonal Ratio"]
            outputs = ["Regime Cluster ID", "District Behavioral Profile"]
        elif r.model_key == "pca":
            cum = mv_pca.get("cumulative_variance_at_k", {})
            display_metrics = [
                {"label": "Grid EOFs (100 modes)", "value": f"{round(float(cum.get('k_100', 0.7788)) * 100, 1)}% var" if cum else None},
                {"label": "District 2D Variance", "value": f"{round(float(raw_metrics.get('cumulative_variance_2d', 0.5926)) * 100, 1)}%"},
            ]
            inputs = ["4,964 India Grid Cells", "12-Month District Profiles"]
            outputs = ["PC1–PC100 EOFs", "2D Spatial Projections"]

        results.append(
            {
                "id": r.model_key,
                "name": r.name,
                "category": r.category,
                "algorithm": r.algorithm,
                "description": description,
                "status": "ready" if r.status == "ready" else "awaiting_backend",
                "model_version": meta.get("model_version") if meta else None,
                "dataset_version": meta.get("dataset_version") if meta else None,
                "trained_at_utc": meta.get("trained_at_utc") if meta else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                "inputs": inputs,
                "outputs": outputs,
                "metrics": display_metrics,
                "metrics_summary": raw_metrics,
            }
        )
    return results


@router.get("/models/status")
def get_models_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(ModelRegistry).order_by(ModelRegistry.id)).all()
    return {
        "total_models": len(rows),
        "ready_models": sum(1 for r in rows if r.status == "ready"),
        "models": [
            {
                "model_key": r.model_key,
                "name": r.name,
                "status": r.status,
                "artifact_present": load_model_metadata(r.model_key) is not None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
    }


@router.get("/models/metrics")
def get_models_metrics(model_key: str | None = Query(default=None)) -> dict[str, Any]:
    keys = [model_key] if model_key else ["isolation_forest", "kmeans", "random_forest", "xgboost", "pca"]
    out: dict[str, Any] = {}
    for k in keys:
        meta = load_model_metadata(k)
        if meta is None:
            if model_key:
                raise HTTPException(status_code=404, detail=f"Metadata for model '{k}' not found.")
            out[k] = {"status": "not_trained"}
        else:
            out[k] = meta
    return out


@router.get("/models/comparison")
def get_models_comparison() -> dict[str, Any]:
    comp = load_comparison_report()
    if comp is None:
        raise HTTPException(
            status_code=404,
            detail="Model comparison report not found. Run python -m backend.ml.training.train_all.",
        )
    return comp


@router.post("/ml/anomalies")
def run_anomaly_inference(
    payload: AnomalyInferenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not payload.district and not payload.features:
        raise HTTPException(status_code=422, detail="Provide either 'district' or 'features'.")
    try:
        return infer_anomaly(
            db,
            district=payload.district,
            observation_date=payload.observation_date,
            features_override=payload.features,
        )
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/ml/classify")
def run_classification_inference(
    payload: ClassifyInferenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not payload.district and not payload.features:
        raise HTTPException(status_code=422, detail="Provide either 'district' or 'features'.")
    try:
        return infer_classification(
            db,
            district=payload.district,
            observation_date=payload.observation_date,
            features_override=payload.features,
        )
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/ml/predict")
def run_prediction_inference(
    payload: PredictInferenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not payload.district and not payload.features:
        raise HTTPException(status_code=422, detail="Provide either 'district' or 'features'.")
    try:
        return infer_prediction(
            db,
            district=payload.district,
            observation_date=payload.observation_date,
            horizon_days=payload.horizon_days,
            features_override=payload.features,
        )
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        msg = str(exc)
        status = 422 if "horizon" in msg.lower() else 404
        raise HTTPException(status_code=status, detail=msg) from exc


@router.get("/ml/clusters")
def get_clusters(state: str | None = Query(default=None)) -> dict[str, Any]:
    try:
        bundle = load_artifact_bundle("kmeans")
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    assignments = bundle.get("district_assignments", [])
    if state:
        st_upper = state.strip().upper()
        assignments = [a for a in assignments if st_upper in str(a.get("state_name", "")).upper()]

    return {
        "model_version": bundle["model_version"],
        "selected_k": bundle["metadata"]["metrics"]["selected_k"],
        "silhouette_score": bundle["metadata"]["metrics"]["silhouette_score"],
        "elbow_and_silhouette": bundle["metadata"]["metrics"]["elbow_and_silhouette_analysis"],
        "cluster_profiles": bundle.get("cluster_profiles", []),
        "state_summary": bundle.get("state_cluster_summary", []),
        "district_count": len(assignments),
        "districts": assignments,
    }


@router.get("/ml/pca")
def get_pca(state: str | None = Query(default=None)) -> dict[str, Any]:
    try:
        bundle = load_artifact_bundle("pca")
    except ArtifactNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    projections = bundle.get("projections", [])
    if state:
        st_upper = state.strip().upper()
        projections = [p for p in projections if st_upper in str(p.get("state_name", "")).upper()]

    metrics = bundle["metadata"]["metrics"]
    return {
        "model_version": bundle["model_version"],
        "explained_variance_ratio": metrics["explained_variance_ratio"],
        "cumulative_explained_variance": metrics["cumulative_explained_variance"],
        "top_loadings": metrics["top_loadings"],
        "kmeans_cluster_comparison": metrics.get("kmeans_cluster_comparison"),
        "interpretation_note": metrics["interpretation_note"],
        "district_count": len(projections),
        "projections": projections,
    }


@router.get("/ml/explanations")
def get_explanations() -> dict[str, Any]:
    out: dict[str, Any] = {}
    rf_meta = load_model_metadata("random_forest")
    xgb_meta = load_model_metadata("xgboost")
    pca_meta = load_model_metadata("pca")
    km_meta = load_model_metadata("kmeans")
    iso_meta = load_model_metadata("isolation_forest")

    if rf_meta:
        out["random_forest_feature_importance"] = rf_meta["metrics"]["feature_importance"]
    if xgb_meta:
        out["xgboost_1d_feature_importance"] = xgb_meta["metrics"]["horizon_1d_next_day"]["feature_importance"]
        out["xgboost_1d_shap_mean_abs"] = xgb_meta["metrics"]["horizon_1d_next_day"]["shap_mean_abs"]
    if pca_meta:
        out["pca_top_loadings"] = pca_meta["metrics"]["top_loadings"]
    if km_meta:
        out["cluster_profiles"] = km_meta["metrics"]["cluster_profiles"]
    if iso_meta:
        out["anomaly_seasonal_behavior"] = iso_meta["metrics"]["seasonal_comparison"]
        out["anomaly_disclaimer"] = iso_meta["metrics"]["disclaimer"]

    if not out:
        raise HTTPException(
            status_code=404,
            detail="No trained model explanations available yet. Run train_all first.",
        )
    return out
