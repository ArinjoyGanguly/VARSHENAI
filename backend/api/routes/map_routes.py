from __future__ import annotations

from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select, text
from sqlalchemy.orm import Session

from backend.data_pipeline.aggregation.classification import classify_rainfall_imd, compute_departure_pct
from backend.data_pipeline.database.models import (
    DatasetSource,
    District,
    RainfallAnomaly,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import get_db

router = APIRouter(tags=["Map"])

# Bounded in-memory cache keyed by (db_url, state, start_date, end_date, data_source, metric)
_MAP_RAINFALL_CACHE: dict[tuple, dict] = {}


@router.get("/map/rainfall")
def get_map_rainfall(
    state: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_source: str | None = Query(default=None),
    metric: Literal["actual", "normal", "departure"] = Query(default="departure"),
    db: Session = Depends(get_db),
) -> dict:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be <= end_date")

    bind = db.get_bind()
    db_url = str(bind.url) if bind is not None else "default"
    cache_key = (
        db_url,
        state.strip().lower() if state else None,
        str(start_date) if start_date else None,
        str(end_date) if end_date else None,
        data_source.strip() if data_source else None,
        metric,
    )
    if ":memory:" not in db_url and cache_key in _MAP_RAINFALL_CACHE:
        return _MAP_RAINFALL_CACHE[cache_key]

    source_id: int | None = None
    if data_source:
        source_id = db.scalar(
            select(DatasetSource.id).where(DatasetSource.source_key == data_source.strip())
        )
        if source_id is None:
            return {"metric": metric, "count": 0, "districts": []}

    has_cov_index = False
    if bind is not None and bind.dialect.name == "sqlite" and source_id is None:
        has_cov_index = (
            db.execute(
                text(
                    "SELECT 1 FROM sqlite_master WHERE type='index' AND name='ix_obs_map_cov' LIMIT 1"
                )
            ).first()
            is not None
        )

    if has_cov_index:
        where_clauses = ["is_missing = 0"]
        sql_params: dict[str, str] = {}
        if start_date:
            where_clauses.append("observation_date >= :start_date")
            sql_params["start_date"] = str(start_date)
        if end_date:
            where_clauses.append("observation_date <= :end_date")
            sql_params["end_date"] = str(end_date)

        agg_sql = text(
            f"""
            SELECT
                district_id,
                SUM(daily_actual_mm) AS sum_actual,
                SUM(daily_normal_mm) AS sum_normal,
                SUM(CASE WHEN daily_normal_mm IS NOT NULL THEN daily_actual_mm ELSE NULL END) AS paired_actual,
                COUNT(*) AS obs_count
            FROM rainfall_observations INDEXED BY ix_obs_map_cov
            WHERE {' AND '.join(where_clauses)}
            GROUP BY district_id
            """
        )
        agg_rows = db.execute(agg_sql, sql_params).all()
        agg_by_did = {int(did): (sa, sn, pa, cnt) for did, sa, sn, pa, cnt in agg_rows}

        d_stmt = select(District, State).join(State, State.id == District.state_id)
        if state:
            st_clean = state.strip()
            d_stmt = d_stmt.where(State.code.ilike(st_clean) | State.name.ilike(f"%{st_clean}%"))
        district_rows = db.execute(d_stmt.order_by(State.name, District.name)).all()

        rows = []
        for d, st in district_rows:
            agg = agg_by_did.get(d.id)
            if not agg:
                continue
            sa, sn, pa, cnt = agg
            rows.append(
                (
                    d.district_code,
                    d.name,
                    st.name,
                    d.centroid_lat,
                    d.centroid_lon,
                    d.has_geometry,
                    sa,
                    sn,
                    pa,
                    cnt,
                )
            )
    else:
        agg_stmt = (
            select(
                RainfallObservation.district_id.label("district_id"),
                func.sum(RainfallObservation.daily_actual_mm).label("sum_actual"),
                func.sum(RainfallObservation.daily_normal_mm).label("sum_normal"),
                func.sum(
                    case(
                        (
                            RainfallObservation.daily_normal_mm.is_not(None),
                            RainfallObservation.daily_actual_mm,
                        ),
                        else_=None,
                    )
                ).label("paired_actual"),
                func.count(RainfallObservation.id).label("obs_count"),
            )
            .where(RainfallObservation.is_missing.is_(False))
        )
        if start_date:
            agg_stmt = agg_stmt.where(RainfallObservation.observation_date >= start_date)
        if end_date:
            agg_stmt = agg_stmt.where(RainfallObservation.observation_date <= end_date)
        if source_id is not None:
            agg_stmt = agg_stmt.where(RainfallObservation.dataset_source_id == source_id)

        agg_subq = agg_stmt.group_by(RainfallObservation.district_id).subquery()

        stmt = (
            select(
                District.district_code,
                District.name,
                State.name,
                District.centroid_lat,
                District.centroid_lon,
                District.has_geometry,
                agg_subq.c.sum_actual,
                agg_subq.c.sum_normal,
                agg_subq.c.paired_actual,
                agg_subq.c.obs_count,
            )
            .join(State, State.id == District.state_id)
            .join(agg_subq, agg_subq.c.district_id == District.id)
        )
        if state:
            st_clean = state.strip()
            stmt = stmt.where(State.code.ilike(st_clean) | State.name.ilike(f"%{st_clean}%"))

        rows = db.execute(stmt.order_by(State.name, District.name)).all()

    items = []
    for d_code, d_name, st_name, lat, lon, has_geom, sum_a, sum_n, paired_a, cnt in rows:
        actual = round(float(sum_a), 2) if sum_a is not None else None
        normal = round(float(sum_n), 2) if sum_n is not None else None
        paired_actual = float(paired_a) if paired_a is not None else None
        dep = compute_departure_pct(paired_actual, normal)
        cat = classify_rainfall_imd(paired_actual, normal)
        value = dep if metric == "departure" else (actual if metric == "actual" else normal)
        items.append(
            {
                "district_code": d_code,
                "district_name": d_name,
                "state_name": st_name,
                "centroid": [lat, lon] if lat is not None and lon is not None else None,
                "has_geometry": bool(has_geom),
                "observed_mm": actual,
                "normal_mm": normal,
                "departure_pct": round(dep, 2) if dep is not None else None,
                "calculated_category": cat,
                "metric_value": round(value, 2) if value is not None else None,
                "observation_count": int(cnt),
            }
        )

    payload = {
        "metric": metric,
        "count": len(items),
        "districts": items,
    }
    if ":memory:" not in db_url and len(items) > 0:
        if len(_MAP_RAINFALL_CACHE) >= 32:
            _MAP_RAINFALL_CACHE.clear()
        _MAP_RAINFALL_CACHE[cache_key] = payload
    return payload


@router.get("/map/anomalies")
def get_map_anomalies(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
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
    if severity:
        stmt = stmt.where(RainfallAnomaly.severity == severity.strip().lower())

    rows = db.execute(stmt.order_by(RainfallAnomaly.observation_date.desc())).all()
    return {
        "count": len(rows),
        "note": "Anomaly records populate when Phase 3 ML anomaly detection models write to rainfall_anomalies."
        if not rows
        else None,
        "anomalies": [
            {
                "id": a.id,
                "district_code": d.district_code,
                "district_name": d.name,
                "state_name": s.name,
                "centroid": [d.centroid_lat, d.centroid_lon],
                "date": str(a.observation_date),
                "model": a.model_name,
                "score": a.anomaly_score,
                "severity": a.severity,
                "summary": a.summary,
            }
            for a, d, s in rows
        ],
    }
