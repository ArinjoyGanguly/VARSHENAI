from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.data_pipeline.database.models import (
    DataQualityReport,
    DatasetIngestionLog,
    DatasetSource,
    District,
    DistrictBoundaryVersion,
    ModelRegistry,
    RainfallFeature,
    RainfallNormal,
    RainfallObservation,
    State,
)
from backend.data_pipeline.registry import DatasetRegistry


def sync_dataset_sources(db: Session, registry: DatasetRegistry) -> dict[str, int]:
    """Upsert dataset_sources from the centralized registry and return {source_key: id}."""
    mapping: dict[str, int] = {}
    for entry in registry.entries:
        files = registry.discover_files(entry.source_key)
        effective_status = "available" if files else entry.availability_status
        existing = db.scalar(select(DatasetSource).where(DatasetSource.source_key == entry.source_key))
        meta_json = json.dumps(
            {
                "full_name": entry.full_name,
                "file_format": entry.file_format,
                "acquisition_instructions": entry.acquisition_instructions,
                "detected_file_count": len(files),
            }
        )
        if existing:
            existing.name = entry.name
            existing.provider = entry.provider
            existing.resolution = entry.resolution
            existing.temporal_coverage = entry.temporal_coverage
            existing.availability_status = effective_status
            existing.license = entry.license
            existing.official_url = entry.official_url
            existing.metadata_json = meta_json
            db.flush()
            mapping[entry.source_key] = existing.id
        else:
            src = DatasetSource(
                source_key=entry.source_key,
                name=entry.name,
                provider=entry.provider,
                resolution=entry.resolution,
                temporal_coverage=entry.temporal_coverage,
                availability_status=effective_status,
                license=entry.license,
                official_url=entry.official_url,
                metadata_json=meta_json,
            )
            db.add(src)
            db.flush()
            mapping[entry.source_key] = src.id
    db.commit()
    return mapping


def sync_model_registry_metadata(db: Session) -> None:
    """Seed planned ML model registry metadata without fabricating performance metrics."""
    now = datetime.now(timezone.utc)
    models = [
        ("isolation_forest", "Isolation Forest", "Anomaly Detection", "Unsupervised Tree-Based Isolation"),
        ("kmeans", "K-Means Clustering", "Clustering", "Centroid-Based Unsupervised Partitioning"),
        ("random_forest", "Random Forest", "Regression / Forecasting", "Bagged Ensemble Decision Trees"),
        ("xgboost", "XGBoost", "Regression / Forecasting", "Gradient Boosted Decision Trees"),
        ("pca", "PCA (Principal Component Analysis)", "Dimensionality Reduction", "Orthogonal Linear Projection"),
    ]
    for key, name, cat, algo in models:
        existing = db.scalar(select(ModelRegistry).where(ModelRegistry.model_key == key))
        if existing:
            existing.name = name
            existing.category = cat
            existing.algorithm = algo
            existing.updated_at = now
        else:
            db.add(
                ModelRegistry(
                    model_key=key,
                    name=name,
                    category=cat,
                    algorithm=algo,
                    status="awaiting_training",
                    metrics_json=None,
                    updated_at=now,
                )
            )
    db.commit()


def get_completed_hashes(db: Session, source_id: int) -> set[str]:
    rows = db.scalars(
        select(DatasetIngestionLog.file_sha256).where(
            DatasetIngestionLog.dataset_source_id == source_id,
            DatasetIngestionLog.status == "completed",
            DatasetIngestionLog.file_sha256.is_not(None),
        )
    ).all()
    return set(rows)


def record_ingestion_log(
    db: Session,
    source_id: int,
    file_path: str,
    status: str,
    file_sha256: str | None = None,
    file_size_bytes: int | None = None,
    source_version: str | None = None,
    rows_read: int = 0,
    rows_inserted: int = 0,
    rows_rejected: int = 0,
    message: str | None = None,
) -> DatasetIngestionLog:
    now = datetime.now(timezone.utc)
    log = DatasetIngestionLog(
        dataset_source_id=source_id,
        file_path=file_path,
        file_sha256=file_sha256,
        file_size_bytes=file_size_bytes,
        source_version=source_version,
        status=status,
        rows_read=rows_read,
        rows_inserted=rows_inserted,
        rows_rejected=rows_rejected,
        started_at=now,
        completed_at=now,
        message=message,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def persist_geography_and_crosswalk(
    db: Session,
    crosswalk_df: pd.DataFrame,
    raw_state_aliases: dict[str, list[str]] | None = None,
    boundary_version: str = "geoBoundaries-IND-ADM2-2021",
) -> dict[str, int]:
    """Upsert states, districts, and boundary matching versions; return {district_code: district_id}."""
    state_id_map: dict[str, int] = {}
    unique_states = crosswalk_df[["state_code", "state_norm"]].drop_duplicates()

    for _, row in unique_states.iterrows():
        s_code = str(row["state_code"])
        s_name = str(row["state_norm"])
        aliases = (raw_state_aliases or {}).get(s_code, [])
        existing = db.scalar(select(State).where(State.code == s_code))
        if existing:
            existing.name = s_name
            if aliases:
                existing.raw_aliases_json = json.dumps(sorted(set(aliases)))
            db.flush()
            state_id_map[s_code] = existing.id
        else:
            st = State(
                code=s_code,
                name=s_name,
                raw_aliases_json=json.dumps(sorted(set(aliases))) if aliases else None,
            )
            db.add(st)
            db.flush()
            state_id_map[s_code] = st.id

    district_id_map: dict[str, int] = {}
    for _, row in crosswalk_df.iterrows():
        d_code = str(row["district_code"])
        s_code = str(row["state_code"])
        has_geom = pd.notna(row["source_shape_id"])
        lat = None if pd.isna(row["centroid_lat"]) else float(row["centroid_lat"])
        lon = None if pd.isna(row["centroid_lon"]) else float(row["centroid_lon"])
        area = None if pd.isna(row["area_sq_km"]) else float(row["area_sq_km"])

        existing_d = db.scalar(select(District).where(District.district_code == d_code))
        if existing_d:
            existing_d.state_id = state_id_map[s_code]
            existing_d.name = str(row["district_name_imd"])
            existing_d.centroid_lat = lat
            existing_d.centroid_lon = lon
            existing_d.area_sq_km = area
            existing_d.has_geometry = bool(has_geom)
            db.flush()
            district_id_map[d_code] = existing_d.id
        else:
            d_obj = District(
                district_code=d_code,
                state_id=state_id_map[s_code],
                name=str(row["district_name_imd"]),
                centroid_lat=lat,
                centroid_lon=lon,
                area_sq_km=area,
                has_geometry=bool(has_geom),
            )
            db.add(d_obj)
            db.flush()
            district_id_map[d_code] = d_obj.id

        # Refresh boundary version record cleanly
        db.execute(
            delete(DistrictBoundaryVersion).where(
                DistrictBoundaryVersion.standardized_district_id == d_code,
                DistrictBoundaryVersion.boundary_version == boundary_version,
            )
        )
        db.add(
            DistrictBoundaryVersion(
                district_id=district_id_map[d_code],
                boundary_version=boundary_version,
                source_shape_id=str(row["source_shape_id"]) if has_geom else "UNMATCHED",
                original_geographical_name=(
                    str(row["boundary_district_name"]) if has_geom else str(row["district_name_imd"])
                ),
                standardized_district_id=d_code,
                state_identifier=str(row["boundary_state_name"]) if pd.notna(row["boundary_state_name"]) else str(row["state_norm"]),
                matching_status=str(row["matching_status"]),
                matching_confidence=float(row["matching_confidence"]),
                geometry_valid=bool(row["geometry_valid"]),
                geojson_properties_json=None,
            )
        )

    db.commit()
    return district_id_map


def persist_observations_and_features(
    db: Session,
    featured_df: pd.DataFrame,
    district_id_map: dict[str, int],
    source_id: int,
    quality_report: dict[str, Any],
    ingestion_log_id: int,
) -> tuple[int, int]:
    """
    Idempotently load observations, normals, and engineered features for a dataset source.
    """
    # Clear existing observations/features/normals for this source if re-ingesting with force
    existing_obs_ids = db.scalars(
        select(RainfallObservation.id).where(RainfallObservation.dataset_source_id == source_id)
    ).all()
    if existing_obs_ids:
        # Delete in chunks to stay well under SQLite variable limit
        for i in range(0, len(existing_obs_ids), 500):
            chunk = existing_obs_ids[i : i + 500]
            db.execute(delete(RainfallFeature).where(RainfallFeature.observation_id.in_(chunk)))
        db.execute(delete(RainfallObservation).where(RainfallObservation.dataset_source_id == source_id))
        db.execute(delete(RainfallNormal).where(RainfallNormal.dataset_source_id == source_id))
        db.commit()

    # Persist deduplicated daily normals per (district_id, month, day)
    normals_df = (
        featured_df[["district_code", "month", "day_of_month", "daily_normal_mm"]]
        .dropna(subset=["daily_normal_mm"])
        .drop_duplicates(subset=["district_code", "month", "day_of_month"])
    )
    normal_objs = [
        RainfallNormal(
            district_id=district_id_map[str(r.district_code)],
            dataset_source_id=source_id,
            month=int(r.month),
            day=int(r.day_of_month),
            daily_normal_mm=float(r.daily_normal_mm),
        )
        for r in normals_df.itertuples(index=False)
        if str(r.district_code) in district_id_map
    ]
    db.bulk_save_objects(normal_objs)
    db.commit()

    # Bulk insert observations and features cleanly in batches
    obs_inserted = 0
    feat_inserted = 0
    batch_size = 2000

    valid_df = featured_df[featured_df["observation_date"].notna()].copy()
    records = valid_df.to_dict(orient="records")

    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        obs_objs: list[RainfallObservation] = []
        paired_features: list[dict[str, Any]] = []

        for rec in batch:
            d_code = str(rec["district_code"])
            d_id = district_id_map.get(d_code)
            if d_id is None:
                continue

            def _num(key: str) -> float | None:
                v = rec.get(key)
                return None if v is None or pd.isna(v) else float(v)

            obs = RainfallObservation(
                district_id=d_id,
                dataset_source_id=source_id,
                observation_date=rec["observation_date"],
                daily_actual_mm=_num("daily_actual_clean_mm"),
                daily_normal_mm=_num("daily_normal_mm"),
                daily_departure_pct=_num("daily_departure_pct"),
                source_daily_category=rec.get("source_daily_category"),
                calculated_daily_category=rec.get("calculated_daily_category"),
                observation_quality_flag=str(rec.get("observation_quality_flag", "valid")),
                is_missing=bool(rec.get("is_missing", False)),
                is_extreme_valid=bool(rec.get("is_extreme_valid", False)),
                weekly_actual_mm=_num("weekly_actual_mm"),
                weekly_normal_mm=_num("weekly_normal_mm"),
                weekly_category=rec.get("weekly_category"),
                cumulative_actual_mm=_num("cumulative_actual_mm"),
                cumulative_normal_mm=_num("cumulative_normal_mm"),
                cumulative_category=rec.get("cumulative_category"),
                monthly_actual_mm=_num("monthly_actual_mm"),
                monthly_normal_mm=_num("monthly_normal_mm"),
                monthly_category=rec.get("monthly_category"),
                spatial_coverage_pct=_num("spatial_coverage_pct"),
            )
            obs_objs.append(obs)
            paired_features.append(rec)

        db.add_all(obs_objs)
        db.flush()  # Populate obs.id for 1-to-1 RainfallFeature FK
        obs_inserted += len(obs_objs)

        feat_objs: list[RainfallFeature] = []
        for obs, rec in zip(obs_objs, paired_features):
            def _fnum(key: str) -> float | None:
                v = rec.get(key)
                return None if v is None or pd.isna(v) else float(v)

            feat_objs.append(
                RainfallFeature(
                    observation_id=obs.id,
                    district_id=obs.district_id,
                    observation_date=obs.observation_date,
                    day_of_month=int(rec["day_of_month"]),
                    month=int(rec["month"]),
                    year=int(rec["year"]),
                    season=str(rec["season"]),
                    monsoon_period=str(rec["monsoon_period"]),
                    rolling_7d_mm=_fnum("rolling_7d_mm"),
                    rolling_14d_mm=_fnum("rolling_14d_mm"),
                    rolling_30d_mm=_fnum("rolling_30d_mm"),
                    rolling_90d_mm=_fnum("rolling_90d_mm"),
                    cumulative_season_mm=_fnum("cumulative_season_mm"),
                    annual_running_mean_mm=_fnum("annual_running_mean_mm"),
                    annual_running_std_mm=_fnum("annual_running_std_mm"),
                    historical_seasonal_mean_mm=_fnum("historical_seasonal_mean_mm"),
                    rainfall_variability_cv=_fnum("rainfall_variability_cv"),
                    departure_pct=_fnum("departure_pct"),
                    consecutive_dry_days=int(rec.get("consecutive_dry_days", 0)),
                    consecutive_wet_days=int(rec.get("consecutive_wet_days", 0)),
                    monthly_anomaly_mm=_fnum("monthly_anomaly_mm"),
                    seasonal_anomaly_mm=_fnum("seasonal_anomaly_mm"),
                )
            )
        db.bulk_save_objects(feat_objs)
        db.commit()
        feat_inserted += len(feat_objs)

    # Record quality report in DB
    obs_bd = quality_report.get("observation_breakdown", {})
    dups = quality_report.get("duplicates", {})
    dr = quality_report.get("date_range", {})
    db.add(
        DataQualityReport(
            dataset_source_id=source_id,
            ingestion_log_id=ingestion_log_id,
            total_rows=int(quality_report.get("total_rows", 0)),
            valid_rows=int(quality_report.get("valid_rows", 0)),
            missing_observation_count=int(obs_bd.get("missing_observation_count", 0)),
            recorded_zero_count=int(obs_bd.get("recorded_zero_count", 0)),
            invalid_measurement_count=int(obs_bd.get("invalid_measurement_count", 0)),
            extreme_valid_count=int(obs_bd.get("extreme_valid_preserved_count", 0)),
            duplicate_count=int(dups.get("district_date_key_duplicates", 0)),
            date_min=dr.get("min"),
            date_max=dr.get("max"),
            report_json=json.dumps(quality_report),
            created_at=datetime.now(timezone.utc),
        )
    )
    db.commit()

    return obs_inserted, feat_inserted


def persist_gridded_observations_fast(
    db: Session,
    gridded_df: pd.DataFrame,
    district_id_map: dict[str, int],
    source_id: int,
) -> int:
    """
    High-speed DBAPI parameterized executemany insert of area-weighted gridded observations
    into rainfall_observations, avoiding SQLAlchemy dict-binding overhead on 1.2M+ rows.
    """
    db.execute(delete(RainfallObservation).where(RainfallObservation.dataset_source_id == source_id))
    db.commit()

    valid = gridded_df[gridded_df["district_code"].isin(district_id_map)].copy()
    if valid.empty:
        return 0

    d_ids = valid["district_code"].map(district_id_map).to_numpy(dtype=int)
    dates = pd.to_datetime(valid["observation_date"]).dt.strftime("%Y-%m-%d").to_numpy()
    acts = [None if pd.isna(v) else float(v) for v in valid["daily_actual_clean_mm"].to_numpy()]
    norms = (
        [None if pd.isna(v) else float(v) for v in valid["daily_normal_mm"].to_numpy()]
        if "daily_normal_mm" in valid.columns
        else [None] * len(valid)
    )
    deps = (
        [None if pd.isna(v) else float(v) for v in valid["daily_departure_pct"].to_numpy()]
        if "daily_departure_pct" in valid.columns
        else [None] * len(valid)
    )
    covs = (
        [None if pd.isna(v) else float(v) for v in valid["spatial_coverage_pct"].to_numpy()]
        if "spatial_coverage_pct" in valid.columns
        else [None] * len(valid)
    )
    is_misses = (
        [int(bool(v)) for v in valid["is_missing"].to_numpy()]
        if "is_missing" in valid.columns
        else [1 if a is None else 0 for a in acts]
    )
    is_exts = (
        [int(bool(v)) for v in valid["is_extreme_valid"].to_numpy()]
        if "is_extreme_valid" in valid.columns
        else [1 if (a is not None and a >= 204.5) else 0 for a in acts]
    )
    q_flags = (
        valid["observation_quality_flag"].astype(str).tolist()
        if "observation_quality_flag" in valid.columns
        else ["missing_nd" if m else ("recorded_zero" if a == 0.0 else "valid") for a, m in zip(acts, is_misses)]
    )
    calc_cats = (
        [None if pd.isna(v) else str(v) for v in valid["calculated_daily_category"].to_numpy()]
        if "calculated_daily_category" in valid.columns
        else [None] * len(valid)
    )

    tuples = [
        (
            int(d_ids[i]),
            int(source_id),
            dates[i],
            acts[i],
            norms[i],
            deps[i],
            None,
            calc_cats[i],
            q_flags[i],
            is_misses[i],
            is_exts[i],
            covs[i],
        )
        for i in range(len(valid))
    ]

    sql = (
        "INSERT INTO rainfall_observations ("
        "district_id, dataset_source_id, observation_date, "
        "daily_actual_mm, daily_normal_mm, daily_departure_pct, "
        "source_daily_category, calculated_daily_category, "
        "observation_quality_flag, is_missing, is_extreme_valid, spatial_coverage_pct"
        ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )

    raw_conn = db.connection().connection
    cursor = raw_conn.cursor()
    batch_size = 50_000
    for i in range(0, len(tuples), batch_size):
        cursor.executemany(sql, tuples[i : i + batch_size])
    cursor.close()
    db.commit()
    return len(tuples)
