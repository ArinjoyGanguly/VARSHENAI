from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.schemas import DataSourceOut, QualityReportOut
from backend.data_pipeline.database.models import (
    DataQualityReport,
    DatasetIngestionLog,
    DatasetSource,
    District,
    DistrictBoundaryVersion,
    RainfallFeature,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import get_db

router = APIRouter(tags=["Data & Transparency"])


@router.get("/data/status")
def get_data_status(db: Session = Depends(get_db)) -> dict:
    obs_count = db.scalar(select(func.count(RainfallObservation.id))) or 0
    feat_count = db.scalar(select(func.count(RainfallFeature.id))) or 0
    state_count = db.scalar(select(func.count(State.id))) or 0
    district_count = db.scalar(select(func.count(District.id))) or 0
    date_bounds = db.execute(
        select(
            func.min(RainfallObservation.observation_date),
            func.max(RainfallObservation.observation_date),
        )
    ).first()

    recent_logs = db.execute(
        select(DatasetIngestionLog, DatasetSource.source_key)
        .join(DatasetSource, DatasetSource.id == DatasetIngestionLog.dataset_source_id)
        .order_by(DatasetIngestionLog.id.desc())
        .limit(15)
    ).all()

    return {
        "counts": {
            "states": int(state_count),
            "districts": int(district_count),
            "rainfall_observations": int(obs_count),
            "rainfall_features": int(feat_count),
        },
        "observation_date_range": {
            "min": str(date_bounds[0]) if date_bounds and date_bounds[0] else None,
            "max": str(date_bounds[1]) if date_bounds and date_bounds[1] else None,
        },
        "recent_ingestion_logs": [
            {
                "source_key": sk,
                "status": log.status,
                "file_path": log.file_path,
                "rows_read": log.rows_read,
                "rows_inserted": log.rows_inserted,
                "rows_rejected": log.rows_rejected,
                "completed_at": log.completed_at.isoformat() if log.completed_at else None,
                "message": log.message,
            }
            for log, sk in recent_logs
        ],
    }


@router.get("/data/sources", response_model=list[DataSourceOut])
def get_data_sources(db: Session = Depends(get_db)) -> list[DataSourceOut]:
    rows = db.scalars(select(DatasetSource).order_by(DatasetSource.id)).all()
    return [
        DataSourceOut(
            source_key=r.source_key,
            name=r.name,
            provider=r.provider,
            resolution=r.resolution,
            temporal_coverage=r.temporal_coverage,
            availability_status=r.availability_status,
            license=r.license,
            official_url=r.official_url,
        )
        for r in rows
    ]


@router.get("/datasets", include_in_schema=False)
def get_frontend_datasets(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(DatasetSource).order_by(DatasetSource.id)).all()
    latest_logs = {
        row[0]: row[1]
        for row in db.execute(
            select(DatasetIngestionLog.dataset_source_id, func.max(DatasetIngestionLog.completed_at))
            .where(DatasetIngestionLog.status == "completed")
            .group_by(DatasetIngestionLog.dataset_source_id)
        ).all()
    }
    out = []
    for r in rows:
        meta = json.loads(r.metadata_json) if r.metadata_json else {}
        sync_dt = latest_logs.get(r.id)
        out.append(
            {
                "id": r.source_key,
                "name": r.name,
                "fullName": meta.get("full_name", r.name),
                "provider": r.provider,
                "resolution": r.resolution,
                "temporalCoverage": r.temporal_coverage,
                "status": "available" if r.availability_status == "available" else "planned",
                "integrationNote": meta.get("acquisition_instructions", r.official_url or ""),
                "lastSyncedAt": sync_dt.strftime("%Y-%m-%d %H:%M UTC") if sync_dt else None,
                "license": r.license,
            }
        )
    return out


@router.get("/data/quality", response_model=list[QualityReportOut])
def get_data_quality(db: Session = Depends(get_db)) -> list[QualityReportOut]:
    rows = db.execute(
        select(DataQualityReport, DatasetSource.source_key)
        .join(DatasetSource, DatasetSource.id == DataQualityReport.dataset_source_id)
        .order_by(DataQualityReport.id.desc())
    ).all()
    return [
        QualityReportOut(
            source_key=sk,
            total_rows=rep.total_rows,
            valid_rows=rep.valid_rows,
            missing_observation_count=rep.missing_observation_count,
            recorded_zero_count=rep.recorded_zero_count,
            invalid_measurement_count=rep.invalid_measurement_count,
            extreme_valid_count=rep.extreme_valid_count,
            duplicate_count=rep.duplicate_count,
            date_min=rep.date_min,
            date_max=rep.date_max,
            report=json.loads(rep.report_json),
        )
        for rep, sk in rows
    ]


@router.get("/data/coverage")
def get_data_coverage(db: Session = Depends(get_db)) -> dict:
    total_districts = db.scalar(select(func.count(District.id))) or 0
    with_geom = db.scalar(select(func.count(District.id)).where(District.has_geometry.is_(True))) or 0

    status_rows = db.execute(
        select(
            DistrictBoundaryVersion.matching_status,
            func.count(DistrictBoundaryVersion.id),
        ).group_by(DistrictBoundaryVersion.matching_status)
    ).all()

    return {
        "total_districts": int(total_districts),
        "districts_with_geometry": int(with_geom),
        "districts_without_geometry": int(total_districts - with_geom),
        "geometry_match_rate_pct": round((with_geom / total_districts) * 100.0, 2)
        if total_districts
        else 0.0,
        "boundary_matching_breakdown": {str(st): int(cnt) for st, cnt in status_rows},
    }
