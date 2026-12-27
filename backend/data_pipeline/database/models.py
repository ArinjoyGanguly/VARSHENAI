from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class State(Base):
    __tablename__ = "states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_aliases_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    districts: Mapped[list["District"]] = relationship(back_populates="state")


class District(Base):
    __tablename__ = "districts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    state_id: Mapped[int] = mapped_column(ForeignKey("states.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    centroid_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    centroid_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    area_sq_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_geometry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    state: Mapped["State"] = relationship(back_populates="districts")
    boundary_versions: Mapped[list["DistrictBoundaryVersion"]] = relationship(back_populates="district")


class DistrictBoundaryVersion(Base):
    __tablename__ = "district_boundary_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"), nullable=True, index=True)
    boundary_version: Mapped[str] = mapped_column(String(128), nullable=False)
    source_shape_id: Mapped[str] = mapped_column(String(128), nullable=False)
    original_geographical_name: Mapped[str] = mapped_column(String(128), nullable=False)
    standardized_district_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    state_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    matching_status: Mapped[str] = mapped_column(String(32), nullable=False)
    matching_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    geometry_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    geojson_properties_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    district: Mapped["District | None"] = relationship(back_populates="boundary_versions")


class DatasetSource(Base):
    __tablename__ = "dataset_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    provider: Mapped[str] = mapped_column(String(256), nullable=False)
    resolution: Mapped[str] = mapped_column(String(128), nullable=False)
    temporal_coverage: Mapped[str] = mapped_column(String(128), nullable=False)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False)
    license: Mapped[str] = mapped_column(String(128), nullable=False)
    official_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class DatasetIngestionLog(Base):
    __tablename__ = "dataset_ingestion_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id"), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    rows_read: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)


class DataQualityReport(Base):
    __tablename__ = "data_quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id"), nullable=False, index=True)
    ingestion_log_id: Mapped[int | None] = mapped_column(
        ForeignKey("dataset_ingestion_logs.id"), nullable=True
    )
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    missing_observation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_zero_count: Mapped[int] = mapped_column(Integer, nullable=False)
    invalid_measurement_count: Mapped[int] = mapped_column(Integer, nullable=False)
    extreme_valid_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    date_min: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_max: Mapped[str | None] = mapped_column(String(32), nullable=True)
    report_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RainfallNormal(Base):
    __tablename__ = "rainfall_normals"
    __table_args__ = (
        UniqueConstraint("district_id", "dataset_source_id", "month", "day", name="uq_normal_district_src_md"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    dataset_source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id"), nullable=False, index=True)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    daily_normal_mm: Mapped[float] = mapped_column(Float, nullable=False)


class RainfallObservation(Base):
    __tablename__ = "rainfall_observations"
    __table_args__ = (
        UniqueConstraint("district_id", "dataset_source_id", "observation_date", name="uq_obs_district_src_date"),
        Index("ix_obs_date_district", "observation_date", "district_id"),
        Index(
            "ix_obs_map_cov",
            "district_id",
            "observation_date",
            "is_missing",
            "daily_actual_mm",
            "daily_normal_mm",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    dataset_source_id: Mapped[int] = mapped_column(ForeignKey("dataset_sources.id"), nullable=False, index=True)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    daily_actual_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    daily_normal_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    daily_departure_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    source_daily_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    calculated_daily_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    observation_quality_flag: Mapped[str] = mapped_column(String(32), nullable=False)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_extreme_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Auxiliary source rollups preserved cleanly as reported (not treated as independent daily samples)
    weekly_actual_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weekly_normal_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weekly_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    cumulative_actual_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    cumulative_normal_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    cumulative_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    monthly_actual_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_normal_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_category: Mapped[str | None] = mapped_column(String(16), nullable=True)
    spatial_coverage_pct: Mapped[float | None] = mapped_column(Float, nullable=True)


class RainfallFeature(Base):
    __tablename__ = "rainfall_features"
    __table_args__ = (
        Index("ix_feat_district_date", "district_id", "observation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    observation_id: Mapped[int] = mapped_column(
        ForeignKey("rainfall_observations.id"), unique=True, nullable=False
    )
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    day_of_month: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    season: Mapped[str] = mapped_column(String(32), nullable=False)
    monsoon_period: Mapped[str] = mapped_column(String(32), nullable=False)

    rolling_7d_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rolling_14d_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rolling_30d_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rolling_90d_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    cumulative_season_mm: Mapped[float | None] = mapped_column(Float, nullable=True)

    annual_running_mean_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    annual_running_std_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    historical_seasonal_mean_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    rainfall_variability_cv: Mapped[float | None] = mapped_column(Float, nullable=True)

    departure_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    consecutive_dry_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consecutive_wet_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    monthly_anomaly_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    seasonal_anomaly_mm: Mapped[float | None] = mapped_column(Float, nullable=True)


class RainfallAnomaly(Base):
    __tablename__ = "rainfall_anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class RainfallPrediction(Base):
    __tablename__ = "rainfall_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    target_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_mm: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_bound_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class DistrictCluster(Base):
    __tablename__ = "district_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id"), nullable=False, index=True)
    cluster_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cluster_label: Mapped[str] = mapped_column(String(128), nullable=False)
    pca_1: Mapped[float | None] = mapped_column(Float, nullable=True)
    pca_2: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
