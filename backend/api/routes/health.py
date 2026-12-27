from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.api.schemas import HealthResponse
from backend.config.settings import settings
from backend.data_pipeline.database.models import (
    DatasetIngestionLog,
    DatasetSource,
    ModelRegistry,
    RainfallObservation,
)
from backend.data_pipeline.database.session import get_db

router = APIRouter(tags=["Health"])

_CACHED_OBS_COUNT: int | None = None


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    global _CACHED_OBS_COUNT
    loaded_sources = db.scalars(
        select(DatasetSource.source_key).where(DatasetSource.availability_status == "available")
    ).all()
    ready_models = db.scalars(
        select(ModelRegistry.model_key).where(ModelRegistry.status == "ready")
    ).all()
    last_log = db.scalar(
        select(DatasetIngestionLog.completed_at)
        .where(DatasetIngestionLog.status == "completed")
        .order_by(DatasetIngestionLog.completed_at.desc())
        .limit(1)
    )
    if _CACHED_OBS_COUNT is None or _CACHED_OBS_COUNT == 0:
        _CACHED_OBS_COUNT = int(db.scalar(select(func.count(RainfallObservation.id))) or 0)

    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.api_version,
        timestamp=datetime.now(timezone.utc),
        datasetsLoaded=list(loaded_sources),
        modelsReady=list(ready_models),
        lastDatasetSync=last_log.isoformat() if last_log else None,
        databaseObservations=_CACHED_OBS_COUNT,
    )
