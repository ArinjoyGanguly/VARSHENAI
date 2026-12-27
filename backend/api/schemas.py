from __future__ import annotations

from datetime import date, datetime
from typing import Any
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timestamp: datetime
    datasetsLoaded: list[str]
    modelsReady: list[str]
    lastDatasetSync: str | None
    databaseObservations: int


class DataSourceOut(BaseModel):
    source_key: str
    name: str
    provider: str
    resolution: str
    temporal_coverage: str
    availability_status: str
    license: str
    official_url: str | None


class QualityReportOut(BaseModel):
    source_key: str
    total_rows: int
    valid_rows: int
    missing_observation_count: int
    recorded_zero_count: int
    invalid_measurement_count: int
    extreme_valid_count: int
    duplicate_count: int
    date_min: str | None
    date_max: str | None
    report: dict[str, Any]


class StateOut(BaseModel):
    id: int
    code: str
    name: str
    district_count: int


class DistrictOut(BaseModel):
    id: int
    district_code: str
    name: str
    state_code: str
    state_name: str
    centroid_lat: float | None
    centroid_lon: float | None
    area_sq_km: float | None
    has_geometry: bool


class ObservationOut(BaseModel):
    observation_date: date
    district_code: str
    district_name: str
    state_name: str
    source_key: str
    daily_actual_mm: float | None
    daily_normal_mm: float | None
    daily_departure_pct: float | None
    source_daily_category: str | None
    calculated_daily_category: str | None
    observation_quality_flag: str
    is_missing: bool
    is_extreme_valid: bool


class TimeSeriesPointOut(BaseModel):
    date: str
    observed_mm: float | None
    normal_mm: float | None
    departure_pct: float | None = None
    observation_count: int = Field(default=0)
    source_key: str | None = None
