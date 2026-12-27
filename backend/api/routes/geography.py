from __future__ import annotations

import json
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.schemas import DistrictOut, StateOut
from backend.config.settings import PROCESSED_DATA_DIR
from backend.data_pipeline.aggregation.classification import classify_rainfall_imd, compute_departure_pct
from backend.data_pipeline.database.models import (
    District,
    DistrictBoundaryVersion,
    DistrictCluster,
    RainfallAnomaly,
    RainfallFeature,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import get_db
from backend.ml.inference.modelvarsha_bridge import get_modelvarsha_district_clusters

router = APIRouter(tags=["Geography"])

CLUSTER_DESCRIPTIONS: dict[int, tuple[str, str]] = {
    0: (
        "Moderate Balanced Regime",
        "Moderate daily precipitation with balanced late-monsoon and post-monsoon activity.",
    ),
    1: (
        "Semi-Arid Dry-Spell Regime",
        "Lower seasonal rainfall totals with extended consecutive dry-day spells.",
    ),
    2: (
        "High-Intensity Monsoon Belt",
        "High monsoon intensity, elevated heavy-rain frequency, and strong orographic/coastal peaks.",
    ),
}


def _risk_level(score: int) -> str:
    if score >= 65:
        return "High"
    if score >= 40:
        return "Elevated"
    if score >= 20:
        return "Moderate"
    return "Low"


def _build_hazard_risk(
    *,
    peak_daily_mm: float | None,
    heavy_rain_days: int,
    rolling_7d_mm: float | None,
    rolling_30d_mm: float | None,
    departure_pct: float | None,
    consec_wet_days: int,
    consec_dry_days: int,
    dry_day_ratio: float | None,
) -> dict:
    # Flood / Excess Runoff likelihood indicator from real observed metrics
    flood_score = 0
    flood_drivers: list[str] = []

    if peak_daily_mm is not None:
        if peak_daily_mm >= 115.6:
            flood_score += 40
            flood_drivers.append(f"Very heavy 1-day peak ({peak_daily_mm:.1f} mm >= 115.6 mm IMD threshold)")
        elif peak_daily_mm >= 64.5:
            flood_score += 25
            flood_drivers.append(f"Heavy 1-day peak ({peak_daily_mm:.1f} mm >= 64.5 mm IMD threshold)")
        elif peak_daily_mm >= 35.5:
            flood_score += 12
            flood_drivers.append(f"Moderate peak rainfall event ({peak_daily_mm:.1f} mm)")

    if heavy_rain_days >= 3:
        flood_score += 20
        flood_drivers.append(f"{heavy_rain_days} heavy-rain days (>= 64.5 mm) in window")
    elif heavy_rain_days >= 1:
        flood_score += 10
        flood_drivers.append(f"{heavy_rain_days} heavy-rain day (>= 64.5 mm) recorded")

    if departure_pct is not None and departure_pct >= 60:
        flood_score += 22
        flood_drivers.append(f"Large excess seasonal departure (+{departure_pct:.1f}%)")
    elif departure_pct is not None and departure_pct >= 20:
        flood_score += 12
        flood_drivers.append(f"Excess departure above normal (+{departure_pct:.1f}%)")

    if consec_wet_days >= 7:
        flood_score += 18
        flood_drivers.append(f"Sustained {consec_wet_days}-day consecutive wet spell")
    elif consec_wet_days >= 4:
        flood_score += 9
        flood_drivers.append(f"{consec_wet_days}-day consecutive wet spell")

    if rolling_7d_mm is not None and rolling_7d_mm >= 150:
        flood_score += 15
        flood_drivers.append(f"High 7-day accumulation ({rolling_7d_mm:.1f} mm)")

    flood_score = min(100, flood_score)
    if not flood_drivers:
        flood_drivers.append("No heavy-rainfall thresholds or excess departure spikes triggered")

    # Drought / Moisture Deficit likelihood indicator from real observed metrics
    drought_score = 0
    drought_drivers: list[str] = []

    if consec_dry_days >= 45:
        drought_score += 42
        drought_drivers.append(f"Prolonged {consec_dry_days}-day consecutive dry spell")
    elif consec_dry_days >= 25:
        drought_score += 26
        drought_drivers.append(f"Extended {consec_dry_days}-day consecutive dry spell")
    elif consec_dry_days >= 14:
        drought_score += 14
        drought_drivers.append(f"{consec_dry_days} consecutive dry days without >= 2.5 mm rain")

    if departure_pct is not None and departure_pct <= -60:
        drought_score += 32
        drought_drivers.append(f"Large deficient rainfall departure ({departure_pct:.1f}%)")
    elif departure_pct is not None and departure_pct <= -20:
        drought_score += 18
        drought_drivers.append(f"Deficient rainfall departure ({departure_pct:.1f}%)")

    if dry_day_ratio is not None and dry_day_ratio >= 0.90:
        drought_score += 14
        drought_drivers.append(f"{round(dry_day_ratio * 100)}% of observed days were dry")
    elif dry_day_ratio is not None and dry_day_ratio >= 0.75:
        drought_score += 8
        drought_drivers.append(f"{round(dry_day_ratio * 100)}% dry-day share in period")

    if rolling_30d_mm is not None and rolling_30d_mm < 10.0:
        drought_score += 12
        drought_drivers.append(f"Low 30-day cumulative moisture ({rolling_30d_mm:.1f} mm)")

    drought_score = min(100, drought_score)
    if not drought_drivers:
        drought_drivers.append("Moisture accumulation and wet-day frequency remain adequate")

    return {
        "flood": {
            "level": _risk_level(flood_score),
            "scorePct": flood_score,
            "drivers": flood_drivers[:3],
        },
        "drought": {
            "level": _risk_level(drought_score),
            "scorePct": drought_score,
            "drivers": drought_drivers[:3],
        },
        "methodologyNote": (
            "Empirical hydro-climatic indicators computed from IMD rainfall departures, "
            "heavy-rain thresholds (>=64.5 mm/day), rolling totals, and dry/wet streaks."
        ),
    }


@router.get("/states", response_model=list[StateOut])
def list_states(db: Session = Depends(get_db)) -> list[StateOut]:
    rows = db.execute(
        select(State, func.count(District.id))
        .outerjoin(District, District.state_id == State.id)
        .group_by(State.id)
        .order_by(State.name)
    ).all()
    return [
        StateOut(id=st.id, code=st.code, name=st.name, district_count=int(cnt))
        for st, cnt in rows
    ]


@router.get("/districts", response_model=list[DistrictOut])
def list_districts(
    q: str | None = Query(default=None, max_length=100),
    state: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=1000, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[DistrictOut]:
    stmt = select(District, State).join(State, State.id == District.state_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(District.name.ilike(pattern) | District.district_code.ilike(pattern))
    if state:
        st_clean = state.strip()
        stmt = stmt.where(
            State.code.ilike(st_clean) | State.name.ilike(f"%{st_clean}%")
        )
    rows = db.execute(stmt.order_by(State.name, District.name).offset(offset).limit(limit)).all()
    return [
        DistrictOut(
            id=d.id,
            district_code=d.district_code,
            name=d.name,
            state_code=st.code,
            state_name=st.name,
            centroid_lat=d.centroid_lat,
            centroid_lon=d.centroid_lon,
            area_sq_km=d.area_sq_km,
            has_geometry=d.has_geometry,
        )
        for d, st in rows
    ]


@router.get("/districts/{district_id}")
def get_district_detail(
    district_id: str,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")

    district_row = None
    if district_id.isdigit():
        district_row = db.execute(
            select(District, State)
            .join(State, State.id == District.state_id)
            .where(District.id == int(district_id))
        ).first()
    if district_row is None:
        district_row = db.execute(
            select(District, State)
            .join(State, State.id == District.state_id)
            .where(District.district_code == district_id.lower())
        ).first()
    if district_row is None:
        district_row = db.execute(
            select(District, State)
            .join(State, State.id == District.state_id)
            .where(District.name.ilike(district_id.replace("-", " ")))
        ).first()

    if district_row is None:
        raise HTTPException(status_code=404, detail=f"District '{district_id}' not found")

    district, state = district_row
    boundary = db.scalar(
        select(DistrictBoundaryVersion)
        .where(DistrictBoundaryVersion.district_id == district.id)
        .limit(1)
    )

    obs_stmt = select(RainfallObservation).where(
        RainfallObservation.district_id == district.id,
        RainfallObservation.is_missing.is_(False),
    )
    if start_date:
        obs_stmt = obs_stmt.where(RainfallObservation.observation_date >= start_date)
    if end_date:
        obs_stmt = obs_stmt.where(RainfallObservation.observation_date <= end_date)
    obs_rows = db.scalars(obs_stmt.order_by(RainfallObservation.observation_date.asc()).limit(600)).all()

    valid_pairs = [
        (o.daily_actual_mm, o.daily_normal_mm)
        for o in obs_rows
        if o.daily_actual_mm is not None
    ]
    valid_obs = [a for a, _ in valid_pairs]
    paired_obs = [a for a, n in valid_pairs if n is not None]
    valid_norm = [n for _, n in valid_pairs if n is not None]

    sum_obs = round(sum(valid_obs), 2) if valid_obs else None
    sum_paired_obs = round(sum(paired_obs), 2) if paired_obs else None
    sum_norm = round(sum(valid_norm), 2) if valid_norm else None
    dep_pct = compute_departure_pct(sum_paired_obs, sum_norm)
    calc_cat = classify_rainfall_imd(sum_paired_obs, sum_norm) if paired_obs else None

    latest_obs = obs_rows[-1] if obs_rows else None
    peak_obs = max(obs_rows, key=lambda o: o.daily_actual_mm or -1.0) if obs_rows else None
    peak_daily_mm = round(float(peak_obs.daily_actual_mm), 2) if peak_obs and peak_obs.daily_actual_mm is not None else None
    peak_daily_date = str(peak_obs.observation_date) if peak_obs and peak_daily_mm is not None else None

    rainy_days = sum(1 for v in valid_obs if v >= 2.5)
    dry_days = sum(1 for v in valid_obs if v < 2.5)
    heavy_rain_days = sum(1 for v in valid_obs if v >= 64.5)
    mean_daily_mm = round(sum(valid_obs) / len(valid_obs), 2) if valid_obs else None
    dry_ratio = (dry_days / len(valid_obs)) if valid_obs else None

    # Latest RainfallFeature inside window if available, else overall latest
    feat_stmt = select(RainfallFeature).where(RainfallFeature.district_id == district.id)
    if end_date:
        feat_stmt = feat_stmt.where(RainfallFeature.observation_date <= end_date)
    latest_feat = db.scalar(feat_stmt.order_by(RainfallFeature.observation_date.desc()).limit(1))

    # Daily / Weekly / Monthly breakdown
    daily_block = None
    weekly_block = None
    monthly_block = None
    if latest_obs is not None:
        d_dep = compute_departure_pct(latest_obs.daily_actual_mm, latest_obs.daily_normal_mm)
        daily_block = {
            "actualMm": round(float(latest_obs.daily_actual_mm), 2) if latest_obs.daily_actual_mm is not None else None,
            "normalMm": round(float(latest_obs.daily_normal_mm), 2) if latest_obs.daily_normal_mm is not None else None,
            "departurePct": round(d_dep, 1) if d_dep is not None else None,
            "category": latest_obs.calculated_daily_category or latest_obs.source_daily_category,
        }

        if latest_obs.weekly_actual_mm is not None:
            w_act = float(latest_obs.weekly_actual_mm)
            w_norm = float(latest_obs.weekly_normal_mm) if latest_obs.weekly_normal_mm is not None else None
            w_dep = compute_departure_pct(w_act, w_norm)
            w_src = "IMD Weekly"
            w_cat = latest_obs.weekly_category or classify_rainfall_imd(w_act, w_norm)
        else:
            last_7 = obs_rows[-7:]
            w_act = sum(float(o.daily_actual_mm or 0.0) for o in last_7)
            w_norm_vals = [float(o.daily_normal_mm) for o in last_7 if o.daily_normal_mm is not None]
            w_norm = sum(w_norm_vals) if w_norm_vals else None
            w_dep = compute_departure_pct(w_act, w_norm)
            w_src = "7-Day Rolling"
            w_cat = classify_rainfall_imd(w_act, w_norm) if w_norm is not None else None

        weekly_block = {
            "actualMm": round(w_act, 2),
            "normalMm": round(w_norm, 2) if w_norm is not None else None,
            "departurePct": round(w_dep, 1) if w_dep is not None else None,
            "category": w_cat,
            "source": w_src,
        }

        if latest_obs.monthly_actual_mm is not None:
            m_act = float(latest_obs.monthly_actual_mm)
            m_norm = float(latest_obs.monthly_normal_mm) if latest_obs.monthly_normal_mm is not None else None
            m_dep = compute_departure_pct(m_act, m_norm)
            m_src = "IMD Monthly"
            m_cat = latest_obs.monthly_category or classify_rainfall_imd(m_act, m_norm)
        else:
            last_30 = obs_rows[-30:]
            m_act = sum(float(o.daily_actual_mm or 0.0) for o in last_30)
            m_norm_vals = [float(o.daily_normal_mm) for o in last_30 if o.daily_normal_mm is not None]
            m_norm = sum(m_norm_vals) if m_norm_vals else None
            m_dep = compute_departure_pct(m_act, m_norm)
            m_src = "30-Day Rolling"
            m_cat = classify_rainfall_imd(m_act, m_norm) if m_norm is not None else None

        monthly_block = {
            "actualMm": round(m_act, 2),
            "normalMm": round(m_norm, 2) if m_norm is not None else None,
            "departurePct": round(m_dep, 1) if m_dep is not None else None,
            "category": m_cat,
            "source": m_src,
        }

    consec_dry = int(latest_feat.consecutive_dry_days or 0) if latest_feat else 0
    consec_wet = int(latest_feat.consecutive_wet_days or 0) if latest_feat else 0
    rolling_7d = round(float(latest_feat.rolling_7d_mm), 2) if latest_feat and latest_feat.rolling_7d_mm is not None else (weekly_block["actualMm"] if weekly_block else None)
    rolling_30d = round(float(latest_feat.rolling_30d_mm), 2) if latest_feat and latest_feat.rolling_30d_mm is not None else (monthly_block["actualMm"] if monthly_block else None)

    hazard_risk = _build_hazard_risk(
        peak_daily_mm=peak_daily_mm,
        heavy_rain_days=heavy_rain_days,
        rolling_7d_mm=rolling_7d,
        rolling_30d_mm=rolling_30d,
        departure_pct=dep_pct,
        consec_wet_days=consec_wet,
        consec_dry_days=consec_dry,
        dry_day_ratio=dry_ratio,
    )

    cluster_row = db.scalar(
        select(DistrictCluster).where(DistrictCluster.district_id == district.id).limit(1)
    )
    mv_cluster = next(
        (
            c
            for c in get_modelvarsha_district_clusters()
            if str(c.get("district", "")).upper() == district.name.upper()
        ),
        None,
    )
    cluster_id = (
        int(mv_cluster["cluster_id"])
        if mv_cluster and mv_cluster.get("cluster_id") is not None
        else (cluster_row.cluster_id if cluster_row else None)
    )
    cluster_profile = None
    if cluster_id is not None:
        cl_label, cl_desc = CLUSTER_DESCRIPTIONS.get(
            cluster_id, (f"Climate Regime {cluster_id}", "Unsupervised rainfall regime group.")
        )
        cluster_profile = {
            "clusterId": cluster_id,
            "label": cl_label,
            "description": cl_desc,
            "wetDayFractionPct": round(float(mv_cluster["wet_day_fraction"]) * 100, 1)
            if mv_cluster and mv_cluster.get("wet_day_fraction") is not None
            else None,
            "p95DailyMm": round(float(mv_cluster["p95_daily_actual"]), 1)
            if mv_cluster and mv_cluster.get("p95_daily_actual") is not None
            else None,
            "historicalMaxDryStreak": int(mv_cluster["max_consec_dry_days"])
            if mv_cluster and mv_cluster.get("max_consec_dry_days") is not None
            else None,
        }

    # Fetch stored anomalies inside window
    anom_stmt = select(RainfallAnomaly).where(RainfallAnomaly.district_id == district.id)
    if start_date:
        anom_stmt = anom_stmt.where(RainfallAnomaly.observation_date >= start_date)
    if end_date:
        anom_stmt = anom_stmt.where(RainfallAnomaly.observation_date <= end_date)
    anom_rows = db.scalars(anom_stmt.order_by(RainfallAnomaly.observation_date.desc()).limit(25)).all()

    agri_summary = None
    if latest_feat is not None:
        stress = "high" if consec_dry >= 35 else ("moderate" if consec_dry >= 18 else "low")
        agri_summary = {
            "districtId": district.district_code,
            "districtName": district.name,
            "season": "Kharif" if latest_feat.month in (6, 7, 8, 9) else "Rabi",
            "soilMoistureIndex": round(min(1.0, float(latest_feat.rolling_30d_mm or 0.0) / 180.0), 3),
            "moistureStressLevel": stress,
            "sowingWindowStatus": "Moisture Deficit" if stress == "high" else ("Watchful" if stress == "moderate" else "Favorable"),
            "advisory": f"Rolling 30-day rainfall {float(latest_feat.rolling_30d_mm or 0.0):.1f} mm, consecutive dry days: {consec_dry}.",
        }

    return {
        "district": {
            "id": district.district_code,
            "numeric_id": district.id,
            "name": district.name,
            "state": state.name,
            "state_code": state.code,
            "centroid": [district.centroid_lat, district.centroid_lon]
            if district.centroid_lat is not None and district.centroid_lon is not None
            else [None, None],
            "area_sq_km": district.area_sq_km,
            "has_geometry": district.has_geometry,
            "observedRainfallMm": sum_obs,
            "normalRainfallMm": sum_norm,
            "departurePct": round(dep_pct, 1) if dep_pct is not None else None,
            "category": calc_cat,
            "anomalyScore": anom_rows[0].anomaly_score if anom_rows else None,
            "clusterId": cluster_id,
            "boundary_matching": {
                "boundary_version": boundary.boundary_version if boundary else None,
                "matching_status": boundary.matching_status if boundary else "unmatched",
                "matching_confidence": boundary.matching_confidence if boundary else 0.0,
                "source_shape_id": boundary.source_shape_id if boundary else None,
            },
        },
        "precipitationSummary": {
            "latestDate": str(latest_obs.observation_date) if latest_obs else None,
            "daily": daily_block,
            "weekly": weekly_block,
            "monthly": monthly_block,
            "cumulative": {
                "actualMm": sum_obs,
                "normalMm": sum_norm,
                "departurePct": round(dep_pct, 1) if dep_pct is not None else None,
                "category": calc_cat,
            },
            "peakDailyMm": peak_daily_mm,
            "peakDailyDate": peak_daily_date,
            "meanDailyMm": mean_daily_mm,
            "rainyDaysCount": rainy_days,
            "dryDaysCount": dry_days,
            "heavyRainDaysCount": heavy_rain_days,
            "observationDaysCount": len(valid_obs),
            "consecutiveDryDays": consec_dry,
            "consecutiveWetDays": consec_wet,
            "rolling14dMm": round(float(latest_feat.rolling_14d_mm), 2)
            if latest_feat and latest_feat.rolling_14d_mm is not None
            else None,
            "rolling90dMm": round(float(latest_feat.rolling_90d_mm), 2)
            if latest_feat and latest_feat.rolling_90d_mm is not None
            else None,
            "variabilityCv": round(float(latest_feat.rainfall_variability_cv), 2)
            if latest_feat and latest_feat.rainfall_variability_cv is not None
            else None,
            "season": latest_feat.season if latest_feat else None,
        },
        "hazardRisk": hazard_risk,
        "clusterProfile": cluster_profile,
        "timeSeries": [
            {
                "date": str(o.observation_date),
                "observedMm": o.daily_actual_mm,
                "normalMm": o.daily_normal_mm,
                "departurePct": o.daily_departure_pct,
                "sourceCategory": o.source_daily_category,
                "calculatedCategory": o.calculated_daily_category,
                "qualityFlag": o.observation_quality_flag,
            }
            for o in obs_rows[-365:]
        ],
        "anomalies": [
            {
                "id": str(a.id),
                "districtId": district.district_code,
                "districtName": district.name,
                "state": state.name,
                "date": str(a.observation_date),
                "severity": a.severity,
                "score": a.anomaly_score,
                "model": a.model_name,
                "summary": a.summary,
            }
            for a in anom_rows
        ],
        "agriculture": agri_summary,
    }


@router.get("/geography/india")
def get_india_geojson(
    state: str | None = Query(default=None, max_length=100),
) -> dict:
    geojson_path = PROCESSED_DATA_DIR / "geojson" / "india_districts.geojson"
    if not geojson_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Processed India district GeoJSON has not been generated yet. Run the pipeline first.",
        )

    with geojson_path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)

    if state:
        target = state.strip().upper()
        features = [
            feat
            for feat in payload.get("features", [])
            if str((feat.get("properties") or {}).get("state_norm", "")).upper() == target
            or str((feat.get("properties") or {}).get("adm1_state_norm", "")).upper() == target
            or str((feat.get("properties") or {}).get("state_code", "")).upper() == target
        ]
        payload["features"] = features

    return payload
