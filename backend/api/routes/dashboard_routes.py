from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.data_pipeline.aggregation.classification import compute_departure_pct
from backend.data_pipeline.database.models import (
    DatasetIngestionLog,
    DatasetSource,
    District,
    RainfallAnomaly,
    RainfallFeature,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import get_db
from backend.ml.inference.modelvarsha_bridge import (
    get_modelvarsha_cluster_profiles,
    get_modelvarsha_district_clusters,
    get_modelvarsha_feature_importances,
    get_modelvarsha_metrics,
    get_modelvarsha_pca_summary,
    get_modelvarsha_test_series,
    get_modelvarsha_top_anomalies,
    is_modelvarsha_available,
    load_modelvarsha_metadata,
    predict_next_day_with_modelvarsha,
    score_anomaly_with_modelvarsha,
)
from backend.ml.inference.predictor import infer_prediction

router = APIRouter(tags=["Frontend Dashboard Integration"])


@router.get("/dashboard/overview")
def get_dashboard_overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")

    district_count = db.scalar(select(func.count(District.id))) or 0
    state_count = db.scalar(select(func.count(State.id))) or 0
    latest_date = db.scalar(select(func.max(RainfallObservation.observation_date)))
    anom_count = db.scalar(select(func.count(RainfallAnomaly.id))) or 0
    last_sync = db.scalar(
        select(DatasetIngestionLog.completed_at)
        .where(DatasetIngestionLog.status == "completed")
        .order_by(DatasetIngestionLog.completed_at.desc())
        .limit(1)
    )

    # Regional daily average time series in window (preferring imd_district_csv / imd_gridded_netcdf)
    ts_stmt = (
        select(
            RainfallObservation.observation_date,
            func.avg(RainfallObservation.daily_actual_mm),
            func.avg(RainfallObservation.daily_normal_mm),
        )
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(
            RainfallObservation.is_missing.is_(False),
            DatasetSource.source_key.in_(["imd_district_csv", "imd_gridded_netcdf"]),
        )
    )
    if start_date:
        ts_stmt = ts_stmt.where(RainfallObservation.observation_date >= start_date)
    if end_date:
        ts_stmt = ts_stmt.where(RainfallObservation.observation_date <= end_date)
    ts_rows = db.execute(
        ts_stmt.group_by(RainfallObservation.observation_date)
        .order_by(RainfallObservation.observation_date)
        .limit(400)
    ).all()

    regional_summary = [
        {
            "date": str(obs_d),
            "observedMm": round(float(avg_a), 2) if avg_a is not None else None,
            "normalMm": round(float(avg_n), 2) if avg_n is not None else None,
        }
        for obs_d, avg_a, avg_n in ts_rows
    ]

    top_anom_rows = db.execute(
        select(RainfallAnomaly, District, State)
        .join(District, District.id == RainfallAnomaly.district_id)
        .join(State, State.id == District.state_id)
        .order_by(RainfallAnomaly.anomaly_score.asc())
        .limit(6)
    ).all()

    top_anomalies = [
        {
            "id": str(a.id),
            "districtId": d.district_code,
            "districtName": d.name,
            "state": s.name,
            "date": str(a.observation_date),
            "severity": a.severity,
            "score": round(float(a.anomaly_score), 4),
            "model": a.model_name,
            "summary": a.summary,
        }
        for a, d, s in top_anom_rows
    ]

    return {
        "activeDistrictsCount": int(district_count),
        "monitoredStatesCount": int(state_count),
        "latestObservationDate": str(latest_date) if latest_date else None,
        "activeAnomaliesCount": int(anom_count),
        "datasetFreshness": last_sync.isoformat() if last_sync else None,
        "regionalSummary": regional_summary,
        "topAnomalies": top_anomalies,
    }


@router.get("/analytics/rainfall")
def get_analytics_rainfall(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    state: str | None = Query(default=None),
    aggregation: str = Query(default="daily"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")

    if aggregation == "monthly":
        bucket = func.strftime("%Y-%m", RainfallObservation.observation_date)
    elif aggregation == "annual":
        bucket = func.strftime("%Y", RainfallObservation.observation_date)
    else:
        bucket = RainfallObservation.observation_date

    stmt = (
        select(
            bucket.label("bucket"),
            func.avg(RainfallObservation.daily_actual_mm),
            func.avg(RainfallObservation.daily_normal_mm),
        )
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(
            RainfallObservation.is_missing.is_(False),
            DatasetSource.source_key.in_(["imd_district_csv", "imd_gridded_netcdf"]),
        )
    )
    if state:
        st_clean = state.strip()
        stmt = stmt.where(State.code.ilike(st_clean) | State.name.ilike(f"%{st_clean}%"))
    if start_date:
        stmt = stmt.where(RainfallObservation.observation_date >= start_date)
    if end_date:
        stmt = stmt.where(RainfallObservation.observation_date <= end_date)

    rows = db.execute(stmt.group_by("bucket").order_by("bucket").limit(500)).all()

    series = [
        {
            "date": str(b),
            "observedMm": round(float(a), 2) if a is not None else None,
            "normalMm": round(float(n), 2) if n is not None else None,
        }
        for b, a, n in rows
    ]

    valid_obs = [r["observedMm"] for r in series if r["observedMm"] is not None]
    valid_norm = [r["normalMm"] for r in series if r["normalMm"] is not None]
    tot_obs = round(sum(valid_obs), 2) if valid_obs else None
    tot_norm = round(sum(valid_norm), 2) if valid_norm else None
    dep = compute_departure_pct(tot_obs, tot_norm)

    return {
        "series": series,
        "climatologyNormalMm": tot_norm,
        "periodTotalMm": tot_obs,
        "departurePct": round(dep, 2) if dep is not None else None,
    }


@router.get("/anomalies")
def get_anomalies_feed(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    severity: str | None = Query(default=None),
    source: str = Query(default="all"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")

    stmt = (
        select(RainfallAnomaly, District, State)
        .join(District, District.id == RainfallAnomaly.district_id)
        .join(State, State.id == District.state_id)
    )
    if start_date:
        stmt = stmt.where(RainfallAnomaly.observation_date >= start_date)
    if end_date:
        stmt = stmt.where(RainfallAnomaly.observation_date <= end_date)
    if severity and severity != "all":
        stmt = stmt.where(RainfallAnomaly.severity == severity.strip().lower())

    rows = db.execute(stmt.order_by(RainfallAnomaly.anomaly_score.asc()).limit(limit)).all()
    results = [
        {
            "id": str(a.id),
            "districtId": d.district_code,
            "districtName": d.name,
            "state": s.name,
            "date": str(a.observation_date),
            "severity": a.severity,
            "score": round(float(a.anomaly_score), 4),
            "model": a.model_name,
            "summary": a.summary,
        }
        for a, d, s in rows
    ]

    # If date window had no SQLite anomalies (e.g. 2021-2025 grid anomalies from modelvarsha), include top grid anomalies
    if (not results or source == "modelvarsha") and is_modelvarsha_available():
        for idx, rec in enumerate(get_modelvarsha_top_anomalies(limit=min(limit, 50))):
            if severity and severity != "all" and severity != "extreme":
                continue
            results.append(
                {
                    "id": f"mv-{idx}",
                    "districtId": f"grid_{rec.get('cell_id')}",
                    "districtName": f"Grid Cell {rec.get('cell_id')} ({rec.get('lat')}°N, {rec.get('lon')}°E)",
                    "state": rec.get("anomaly_category", "Grid Anomaly"),
                    "date": str(rec.get("date")),
                    "severity": "extreme" if float(rec.get("rain_t", 0)) >= 204.5 else "high",
                    "score": round(float(rec.get("anomaly_score", 0.0)), 4),
                    "model": "IsolationForest (modelvarsha)",
                    "summary": (
                        f"{rec.get('anomaly_category')}: {float(rec.get('rain_t', 0)):.1f} mm/day "
                        f"(climatology {float(rec.get('climatology_doy_mean', 0)):.1f} mm, "
                        f"7d avg {float(rec.get('roll_mean_7d', 0)):.1f} mm)."
                    ),
                }
            )
    return results[:limit]


@router.get("/predictions")
def get_predictions_overview(
    horizon_days: int = Query(default=1, ge=1, le=30),
    district_id: str | None = Query(default=None),
    model_type: str = Query(default="xgboost"),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    target_district = district_id.strip() if district_id else "maharashtra__pune"
    series = get_modelvarsha_test_series(model_type) if is_modelvarsha_available() else []

    if is_modelvarsha_available():
        try:
            live_pred = predict_next_day_with_modelvarsha(
                db, district=target_district, model_type=model_type
            )
            scale = 1.0 if horizon_days == 1 else float(horizon_days)
            pred_val = round(float(live_pred["predicted_rainfall_mm"]) * scale, 2)
            low_val = round(float(live_pred["uncertainty_lower_mm"]) * (scale ** 0.5), 2)
            high_val = round(float(live_pred["uncertainty_upper_mm"]) * (scale ** 0.7), 2)
            note = (
                f"Live next-day estimate from trained {live_pred['model_name']}: "
                f"{live_pred['predicted_rainfall_mm']} mm "
                f"(RMSE {live_pred['test_rmse_mm']} mm, R² {live_pred['test_r2']})."
                if horizon_days == 1
                else f"{horizon_days}-day cumulative outlook projected from trained {live_pred['model_name']} "
                f"next-day rate ({live_pred['predicted_rainfall_mm']} mm/day, RMSE {live_pred['test_rmse_mm']} mm)."
            )
            return [
                {
                    "districtId": live_pred["district_code"],
                    "districtName": live_pred["district"],
                    "horizonDays": horizon_days,
                    "model": live_pred["model_name"],
                    "predictedRainfallMm": pred_val,
                    "uncertaintyLowerMm": low_val,
                    "uncertaintyUpperMm": max(pred_val, high_val),
                    "baseObservationDate": live_pred["base_observation_date"],
                    "testRmseMm": live_pred["test_rmse_mm"],
                    "testR2": live_pred["test_r2"],
                    "series": series,
                    "confidenceNote": f"{note} Chart shows 2025 out-of-sample actual vs predicted daily mean across India.",
                }
            ]
        except Exception:
            pass

    try:
        res = infer_prediction(db, district=target_district, horizon_days=horizon_days)
        return [
            {
                "districtId": target_district,
                "districtName": res["district"],
                "horizonDays": horizon_days,
                "model": f"XGBRegressor ({res['model_version']})",
                "predictedRainfallMm": res["predicted_rainfall_mm"],
                "uncertaintyLowerMm": res["uncertainty_lower_mm"],
                "uncertaintyUpperMm": res["uncertainty_upper_mm"],
                "baseObservationDate": res["base_observation_date"],
                "testRmseMm": res["test_rmse_mm"],
                "series": series,
                "confidenceNote": res["disclaimer"],
            }
        ]
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/clusters")
def get_clusters_overview() -> list[dict[str, Any]]:
    if is_modelvarsha_available():
        profiles = get_modelvarsha_cluster_profiles()
        out = []
        for p in profiles:
            cid = int(p["cluster_id"])
            wet_frac = float(p.get("wet_day_fraction", 0))
            mean_d = float(p.get("mean_daily_actual", 0))
            dry_days = float(p.get("max_consec_dry_days", 0))
            label = (
                "High Monsoon & Extreme Events"
                if mean_d >= 5.0
                else ("Semi-Arid / Extended Dry Spells" if dry_days >= 50 else "Moderate Rainfall Regime")
            )
            out.append(
                {
                    "clusterId": cid,
                    "label": label,
                    "description": (
                        f"Mean {mean_d:.2f} mm/day, late-monsoon {float(p.get('late_monsoon_mean_mm', 0)):.2f} mm/day, "
                        f"post-monsoon {float(p.get('post_monsoon_mean_mm', 0)):.2f} mm/day, "
                        f"wet-day fraction {wet_frac*100:.1f}%, max dry streak {dry_days:.0f} days."
                    ),
                    "districtCount": int(p["num_districts"]),
                    "meanAnnualRainfallMm": round(mean_d * 365.0, 1),
                    "monsoonSharePct": round(
                        (float(p.get("late_monsoon_mean_mm", 0)) / max(0.01, float(p.get("late_monsoon_mean_mm", 0)) + float(p.get("post_monsoon_mean_mm", 0)))) * 100.0,
                        1,
                    ),
                    "pcaVarianceExplained": None,
                }
            )
        return out
    return []


@router.get("/agriculture")
def get_agriculture_insights(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    district_id: str | None = Query(default=None),
    limit: int = Query(default=24, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Derive district agro-climatic moisture stress directly from verified SQLite observations."""
    stmt = (
        select(
            District.district_code,
            District.name,
            State.name,
            func.sum(RainfallObservation.daily_actual_mm),
            func.sum(RainfallObservation.daily_normal_mm),
            func.max(RainfallFeature.consecutive_dry_days),
            func.avg(RainfallFeature.rolling_30d_mm),
        )
        .join(State, State.id == District.state_id)
        .join(RainfallObservation, RainfallObservation.district_id == District.id)
        .join(RainfallFeature, RainfallFeature.observation_id == RainfallObservation.id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    if district_id:
        stmt = stmt.where(District.district_code == district_id.lower())
    if start_date:
        stmt = stmt.where(RainfallObservation.observation_date >= start_date)
    if end_date:
        stmt = stmt.where(RainfallObservation.observation_date <= end_date)

    rows = db.execute(
        stmt.group_by(District.district_code, District.name, State.name)
        .order_by(func.max(RainfallFeature.consecutive_dry_days).desc())
        .limit(limit)
    ).all()

    out = []
    for d_code, d_name, st_name, sum_a, sum_n, max_cdd, avg_r30 in rows:
        act = float(sum_a or 0.0)
        norm = float(sum_n or 0.0)
        dep = compute_departure_pct(act, norm)
        cdd = int(max_cdd or 0)
        r30 = float(avg_r30 or 0.0)

        if cdd >= 35 or (dep is not None and dep <= -45):
            stress = "high"
            sowing = "Moisture Deficit — Supplemental Irrigation Advised"
        elif cdd >= 18 or (dep is not None and dep <= -20):
            stress = "moderate"
            sowing = "Watchful — Moderate Dry-Spell Exposure"
        else:
            stress = "low"
            sowing = "Favorable — Adequate Soil Recharge Proxy"

        season = "Kharif" if (start_date and start_date.month in (6, 7, 8, 9)) else "Rabi"
        out.append(
            {
                "districtId": d_code,
                "districtName": f"{d_name} ({st_name})",
                "season": season,
                "soilMoistureIndex": round(min(1.0, r30 / 180.0), 3),
                "moistureStressLevel": stress,
                "sowingWindowStatus": sowing,
                "advisory": (
                    f"Period total {act:.1f} mm vs normal {norm:.1f} mm "
                    f"({dep:+.1f}% departure), peak consecutive dry spell {cdd} days, "
                    f"30-day rolling mean {r30:.1f} mm."
                    if dep is not None
                    else f"Period total {act:.1f} mm, peak dry spell {cdd} days."
                ),
            }
        )
    return out


@router.get("/models/modelvarsha")
def get_modelvarsha_bundle_details() -> dict[str, Any]:
    if not is_modelvarsha_available():
        raise HTTPException(status_code=404, detail="modelvarsha bundle not found.")
    return {
        "available": True,
        "metadata": load_modelvarsha_metadata(),
        "xgboost_metrics": get_modelvarsha_metrics("xgboost"),
        "xgboost_feature_importances": get_modelvarsha_feature_importances("xgboost"),
        "random_forest_metrics": get_modelvarsha_metrics("random_forest"),
        "random_forest_feature_importances": get_modelvarsha_feature_importances("random_forest"),
        "isolation_forest_metrics": get_modelvarsha_metrics("isolation_forest"),
        "kmeans_metrics": get_modelvarsha_metrics("kmeans"),
        "kmeans_district_clusters_sample": get_modelvarsha_district_clusters()[:50],
        "pca": get_modelvarsha_pca_summary(),
    }


@router.post("/ml/modelvarsha/score-anomaly")
def score_modelvarsha_anomaly(
    district: str = Query(...),
    observation_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return score_anomaly_with_modelvarsha(db, district=district, observation_date=observation_date)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
