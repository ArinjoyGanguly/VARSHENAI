from __future__ import annotations

from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.schemas import ObservationOut, TimeSeriesPointOut
from backend.data_pipeline.aggregation.classification import classify_rainfall_imd, compute_departure_pct
from backend.data_pipeline.database.models import (
    DatasetSource,
    District,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import get_db

router = APIRouter(tags=["Rainfall"])


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date cannot be after end_date")


def _apply_filters(
    stmt,
    state: str | None,
    district: str | None,
    start_date: date | None,
    end_date: date | None,
    data_source: str | None,
):
    if state:
        st_clean = state.strip()
        stmt = stmt.where(State.code.ilike(st_clean) | State.name.ilike(f"%{st_clean}%"))
    if district:
        d_clean = district.strip()
        stmt = stmt.where(District.district_code.ilike(d_clean) | District.name.ilike(f"%{d_clean}%"))
    if start_date:
        stmt = stmt.where(RainfallObservation.observation_date >= start_date)
    if end_date:
        stmt = stmt.where(RainfallObservation.observation_date <= end_date)
    if data_source:
        stmt = stmt.where(DatasetSource.source_key == data_source.strip())
    return stmt


@router.get("/rainfall/summary")
def get_rainfall_summary(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_source: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    _validate_date_range(start_date, end_date)

    stmt = (
        select(
            func.count(RainfallObservation.id),
            func.sum(RainfallObservation.daily_actual_mm),
            func.sum(RainfallObservation.daily_normal_mm),
            func.avg(RainfallObservation.daily_actual_mm),
            func.max(RainfallObservation.daily_actual_mm),
            func.min(RainfallObservation.observation_date),
            func.max(RainfallObservation.observation_date),
        )
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    stmt = _apply_filters(stmt, state, district, start_date, end_date, data_source)
    row = db.execute(stmt).first()

    total_obs = int(row[0] or 0)
    sum_actual = float(row[1]) if row[1] is not None else None
    sum_normal = float(row[2]) if row[2] is not None else None
    mean_actual = round(float(row[3]), 3) if row[3] is not None else None
    max_daily = round(float(row[4]), 2) if row[4] is not None else None
    dep_pct = compute_departure_pct(sum_actual, sum_normal)

    return {
        "valid_observations": total_obs,
        "date_min": str(row[5]) if row[5] else None,
        "date_max": str(row[6]) if row[6] else None,
        "total_observed_mm": round(sum_actual, 2) if sum_actual is not None else None,
        "total_normal_mm": round(sum_normal, 2) if sum_normal is not None else None,
        "mean_daily_mm": mean_actual,
        "max_daily_mm": max_daily,
        "departure_pct": round(dep_pct, 2) if dep_pct is not None else None,
        "calculated_category": classify_rainfall_imd(sum_actual, sum_normal) if total_obs else None,
    }


@router.get("/rainfall/timeseries", response_model=list[TimeSeriesPointOut])
def get_rainfall_timeseries(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    aggregation: Literal["daily", "weekly", "monthly", "annual"] = Query(default="daily"),
    data_source: str | None = Query(default=None),
    metric: Literal["actual", "normal", "departure"] = Query(default="actual"),
    db: Session = Depends(get_db),
) -> list[TimeSeriesPointOut]:
    _validate_date_range(start_date, end_date)

    if aggregation == "daily":
        bucket = RainfallObservation.observation_date
    elif aggregation == "monthly":
        bucket = func.strftime("%Y-%m", RainfallObservation.observation_date)
    elif aggregation == "annual":
        bucket = func.strftime("%Y", RainfallObservation.observation_date)
    else:
        bucket = func.strftime("%Y-W%W", RainfallObservation.observation_date)

    stmt = (
        select(
            bucket.label("bucket"),
            func.avg(RainfallObservation.daily_actual_mm),
            func.avg(RainfallObservation.daily_normal_mm),
            func.count(RainfallObservation.id),
        )
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    stmt = _apply_filters(stmt, state, district, start_date, end_date, data_source)
    rows = db.execute(stmt.group_by("bucket").order_by("bucket")).all()

    results: list[TimeSeriesPointOut] = []
    for b_val, avg_act, avg_norm, cnt in rows:
        act = round(float(avg_act), 3) if avg_act is not None else None
        norm = round(float(avg_norm), 3) if avg_norm is not None else None
        dep = compute_departure_pct(act, norm)
        results.append(
            TimeSeriesPointOut(
                date=str(b_val),
                observed_mm=act,
                normal_mm=norm,
                departure_pct=round(dep, 2) if dep is not None else None,
                observation_count=int(cnt),
                source_key=data_source,
            )
        )
    return results


@router.get("/rainfall/daily", response_model=list[ObservationOut])
def get_daily_rainfall(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_source: str | None = Query(default=None),
    limit: int = Query(default=500, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ObservationOut]:
    _validate_date_range(start_date, end_date)
    stmt = (
        select(RainfallObservation, District, State, DatasetSource.source_key)
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
    )
    stmt = _apply_filters(stmt, state, district, start_date, end_date, data_source)
    rows = db.execute(
        stmt.order_by(RainfallObservation.observation_date.desc(), District.name)
        .offset(offset)
        .limit(limit)
    ).all()

    return [
        ObservationOut(
            observation_date=obs.observation_date,
            district_code=dist.district_code,
            district_name=dist.name,
            state_name=st.name,
            source_key=sk,
            daily_actual_mm=obs.daily_actual_mm,
            daily_normal_mm=obs.daily_normal_mm,
            daily_departure_pct=obs.daily_departure_pct,
            source_daily_category=obs.source_daily_category,
            calculated_daily_category=obs.calculated_daily_category,
            observation_quality_flag=obs.observation_quality_flag,
            is_missing=obs.is_missing,
            is_extreme_valid=obs.is_extreme_valid,
        )
        for obs, dist, st, sk in rows
    ]


@router.get("/rainfall/monthly")
def get_monthly_rainfall(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data_source: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    _validate_date_range(start_date, end_date)
    month_col = func.strftime("%Y-%m", RainfallObservation.observation_date)
    stmt = (
        select(
            month_col.label("year_month"),
            func.sum(RainfallObservation.daily_actual_mm),
            func.sum(RainfallObservation.daily_normal_mm),
            func.count(RainfallObservation.id),
        )
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    stmt = _apply_filters(stmt, state, district, start_date, end_date, data_source)
    rows = db.execute(stmt.group_by("year_month").order_by("year_month")).all()

    out = []
    for ym, sum_a, sum_n, cnt in rows:
        a = round(float(sum_a), 2) if sum_a is not None else None
        n = round(float(sum_n), 2) if sum_n is not None else None
        dep = compute_departure_pct(a, n)
        out.append(
            {
                "year_month": ym,
                "total_actual_mm": a,
                "total_normal_mm": n,
                "departure_pct": round(dep, 2) if dep is not None else None,
                "calculated_category": classify_rainfall_imd(a, n),
                "observation_count": int(cnt),
            }
        )
    return out


@router.get("/rainfall/annual")
def get_annual_rainfall(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    data_source: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    year_col = func.strftime("%Y", RainfallObservation.observation_date)
    stmt = (
        select(
            year_col.label("year"),
            func.sum(RainfallObservation.daily_actual_mm),
            func.sum(RainfallObservation.daily_normal_mm),
            func.count(RainfallObservation.id),
        )
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    stmt = _apply_filters(stmt, state, district, None, None, data_source)
    rows = db.execute(stmt.group_by("year").order_by("year")).all()

    return [
        {
            "year": int(y),
            "total_actual_mm": round(float(a), 2) if a is not None else None,
            "total_normal_mm": round(float(n), 2) if n is not None else None,
            "observation_count": int(cnt),
        }
        for y, a, n, cnt in rows
    ]


@router.get("/rainfall/comparison")
def compare_rainfall_sources(
    state: str | None = Query(default=None),
    district: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    _validate_date_range(start_date, end_date)
    stmt = (
        select(
            DatasetSource.source_key,
            DatasetSource.name,
            func.count(RainfallObservation.id),
            func.avg(RainfallObservation.daily_actual_mm),
            func.sum(RainfallObservation.daily_actual_mm),
        )
        .join(DatasetSource, DatasetSource.id == RainfallObservation.dataset_source_id)
        .join(District, District.id == RainfallObservation.district_id)
        .join(State, State.id == District.state_id)
        .where(RainfallObservation.is_missing.is_(False))
    )
    stmt = _apply_filters(stmt, state, district, start_date, end_date, None)
    rows = db.execute(stmt.group_by(DatasetSource.source_key, DatasetSource.name)).all()

    return [
        {
            "source_key": sk,
            "source_name": name,
            "observation_count": int(cnt),
            "mean_daily_mm": round(float(mean_mm), 3) if mean_mm is not None else None,
            "total_mm": round(float(tot_mm), 2) if tot_mm is not None else None,
        }
        for sk, name, cnt, mean_mm, tot_mm in rows
    ]
