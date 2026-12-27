from __future__ import annotations

import argparse
import json
from typing import Any

import numpy as np
import pandas as pd

from backend.config.settings import PROCESSED_DATA_DIR, ensure_directories
from backend.data_pipeline.aggregation.classification import (
    classify_rainfall_vectorized,
)
from backend.data_pipeline.aggregation.feature_engineering import engineer_district_features
from backend.data_pipeline.database.loader import (
    get_completed_hashes,
    persist_geography_and_crosswalk,
    persist_gridded_observations_fast,
    persist_observations_and_features,
    record_ingestion_log,
    sync_dataset_sources,
    sync_model_registry_metadata,
)
from backend.data_pipeline.database.session import SessionLocal, init_db
from backend.data_pipeline.ingestion.ingest_boundaries import ingest_boundaries
from backend.data_pipeline.ingestion.ingest_chirps import ingest_chirps
from backend.data_pipeline.ingestion.ingest_district_csv import ingest_district_csv
from backend.data_pipeline.ingestion.ingest_era5 import ingest_era5
from backend.data_pipeline.ingestion.ingest_imd_netcdf import ingest_imd_netcdf
from backend.data_pipeline.registry import DatasetRegistry
from backend.data_pipeline.reports.documentation_generator import generate_all_documentation_and_reports


def _enrich_gridded_with_causal_normals(
    gridded_df: pd.DataFrame,
    district_lookup: pd.DataFrame,
    normal_cutoff_year: int = 2023,
) -> pd.DataFrame:
    """
    Prepare area-weighted gridded IMD observations with district/state metadata and
    strictly causal daily climatological normals computed ONLY from years <= normal_cutoff_year
    (preventing validation/test leakage).
    """
    work = gridded_df.copy()
    work["obs_dt"] = pd.to_datetime(work["observation_date"])
    work["year"] = work["obs_dt"].dt.year
    work["month"] = work["obs_dt"].dt.month
    work["day"] = work["obs_dt"].dt.day

    # Compute causal daily normals using training baseline years (<= 2023) when available
    base_years = work[work["year"] <= normal_cutoff_year]
    if base_years.empty:
        base_years = work

    normals = (
        base_years.groupby(["district_code", "month", "day"], as_index=False)["rainfall_mm"]
        .mean()
        .rename(columns={"rainfall_mm": "daily_normal_mm"})
    )
    work = work.merge(normals, on=["district_code", "month", "day"], how="left")
    work = work.merge(
        district_lookup[
            ["district_code", "state_code", "state_norm", "district_name_imd"]
        ].drop_duplicates(subset=["district_code"]),
        on="district_code",
        how="left",
    )

    work["state_raw"] = work["state_norm"]
    work["district_raw"] = work["district_name_imd"]
    work["daily_actual_mm"] = work["rainfall_mm"]
    work["daily_actual_clean_mm"] = work["rainfall_mm"]
    work["is_missing"] = work["daily_actual_clean_mm"].isna()
    work["is_invalid"] = False
    work["is_extreme_valid"] = (~work["is_missing"]) & (work["daily_actual_clean_mm"] >= 204.5)
    work["observation_quality_flag"] = np.select(
        [work["is_missing"], work["daily_actual_clean_mm"] == 0.0, work["is_extreme_valid"]],
        ["missing_nd", "recorded_zero", "extreme_valid"],
        default="valid",
    )
    dep_arr, cat_arr = classify_rainfall_vectorized(
        work["daily_actual_clean_mm"],
        work["daily_normal_mm"],
        work["is_missing"],
    )
    work["daily_departure_pct"] = dep_arr
    work["source_daily_category"] = None
    work["calculated_daily_category"] = cat_arr
    work["data_source_key"] = "imd_gridded_netcdf"
    return work


def run_pipeline(force: bool = False) -> dict[str, Any]:
    """
    Execute ingestion, validation, geospatial matching, area-weighted gridded aggregation,
    feature engineering, database persistence, and transparency report generation
    for all available datasets.
    """
    ensure_directories()
    init_db()
    registry = DatasetRegistry()
    summary: dict[str, Any] = {"datasets": {}}

    with SessionLocal() as db:
        source_ids = sync_dataset_sources(db, registry)
        sync_model_registry_metadata(db)

        # 1. Ingest IMD District CSV (if locally present)
        print("[1/7] Ingesting IMD District CSV...", flush=True)
        csv_source_id = source_ids["imd_district_csv"]
        csv_hashes = set() if force else get_completed_hashes(db, csv_source_id)
        csv_res = ingest_district_csv(already_ingested_hashes=csv_hashes, force=force)
        summary["datasets"]["imd_district_csv"] = {
            k: v for k, v in csv_res.items() if k not in ("dataframe",)
        }

        clean_csv_df = csv_res.get("dataframe")
        quality_report = csv_res.get("quality_report")

        imd_districts_df = None
        raw_state_aliases: dict[str, list[str]] = {}
        if clean_csv_df is not None and not clean_csv_df.empty:
            clean_csv_df["data_source_key"] = "imd_district_csv"
            imd_districts_df = clean_csv_df[
                ["state_code", "state_norm", "district_code", "district_raw"]
            ].drop_duplicates()
            for sc, grp in clean_csv_df[["state_code", "state_raw"]].drop_duplicates().groupby("state_code"):
                raw_state_aliases[str(sc)] = grp["state_raw"].tolist()

        # 2. Ingest India ADM2 & ADM1 Boundaries + District Crosswalk
        print("[2/7] Loading India ADM2/ADM1 boundaries & crosswalk...", flush=True)
        bnd_source_id = source_ids["geoboundaries_ind_adm2"]
        bnd_res = ingest_boundaries(imd_districts_df=imd_districts_df)
        summary["datasets"]["geoboundaries_ind_adm2"] = {
            k: v for k, v in bnd_res.items() if k not in ("crosswalk_df", "boundaries_gdf")
        }

        crosswalk_df = bnd_res.get("crosswalk_df")
        boundaries_gdf = bnd_res.get("boundaries_gdf")
        matching_report = bnd_res.get("matching_report")
        boundary_meta = bnd_res.get("boundary_metadata")

        district_id_map: dict[str, int] = {}
        if crosswalk_df is not None and not crosswalk_df.empty:
            district_id_map = persist_geography_and_crosswalk(
                db,
                crosswalk_df=crosswalk_df,
                raw_state_aliases=raw_state_aliases,
                boundary_version=str((boundary_meta or {}).get("boundary_version", "geoBoundaries-IND-ADM2-2021")),
            )
            record_ingestion_log(
                db,
                source_id=bnd_source_id,
                file_path=bnd_res["file_path"],
                status="completed",
                file_sha256=bnd_res.get("file_sha256"),
                file_size_bytes=bnd_res.get("file_size_bytes"),
                source_version=bnd_res.get("source_version"),
                rows_read=len(crosswalk_df),
                rows_inserted=len(district_id_map),
                message="Loaded India ADM2 polygons and district crosswalk.",
            )

        # 3. Persist IMD District CSV into SQLite
        print("[3/7] Persisting CSV observations & features to SQLite...", flush=True)
        if csv_res["status"] == "completed" and clean_csv_df is not None:
            featured_csv_df = engineer_district_features(clean_csv_df)
            log_entry = record_ingestion_log(
                db,
                source_id=csv_source_id,
                file_path=csv_res["file_path"],
                status="completed",
                file_sha256=csv_res["file_sha256"],
                file_size_bytes=csv_res["file_size_bytes"],
                source_version=csv_res["source_version"],
                rows_read=csv_res["rows_read"],
                rows_inserted=len(featured_csv_df),
                rows_rejected=int(quality_report["observation_breakdown"]["invalid_measurement_count"]),
                message="Cleaned, validated, engineered causal features, and stored in SQLite.",
            )
            obs_count, feat_count = persist_observations_and_features(
                db,
                featured_df=featured_csv_df,
                district_id_map=district_id_map,
                source_id=csv_source_id,
                quality_report=quality_report,
                ingestion_log_id=log_entry.id,
            )
            summary["datasets"]["imd_district_csv"]["db_observations_inserted"] = obs_count
            summary["datasets"]["imd_district_csv"]["db_features_inserted"] = feat_count
        else:
            featured_csv_df = None

        # 4. Ingest IMD Historical 0.25-deg NetCDF (2021-2025) with area-weighted aggregation
        print("[4/7] Aggregating 2021-2025 IMD 0.25-deg NetCDF files...", flush=True)
        nc_source_id = source_ids["imd_gridded_netcdf"]
        nc_res = ingest_imd_netcdf(districts_gdf=boundaries_gdf)
        summary["datasets"]["imd_gridded_netcdf"] = {k: v for k, v in nc_res.items() if k != "dataframe"}

        gridded_enriched_df = None
        if nc_res["status"] == "completed" and nc_res.get("dataframe") is not None and not nc_res["dataframe"].empty:
            print(f"  -> Enriching {len(nc_res['dataframe'])} NetCDF rows with causal normals...", flush=True)
            gridded_enriched_df = _enrich_gridded_with_causal_normals(
                nc_res["dataframe"], crosswalk_df
            )
            print("  -> Persisting NetCDF observations to SQLite...", flush=True)
            nc_obs_inserted = persist_gridded_observations_fast(
                db,
                gridded_df=gridded_enriched_df,
                district_id_map=district_id_map,
                source_id=nc_source_id,
            )
            record_ingestion_log(
                db,
                source_id=nc_source_id,
                file_path=f"{len(nc_res['files_processed'])} NetCDF files (2021-2025)",
                status="completed",
                rows_read=len(gridded_enriched_df),
                rows_inserted=nc_obs_inserted,
                message="Area-weighted 0.25-deg IMD NetCDF rainfall aggregated to districts and stored.",
            )
            summary["datasets"]["imd_gridded_netcdf"]["db_observations_inserted"] = nc_obs_inserted
        elif nc_res["status"] == "manual_required":
            record_ingestion_log(
                db,
                source_id=nc_source_id,
                file_path="NONE_PRESENT",
                status="manual_required",
                message=nc_res.get("message"),
            )

        # 5. Build Unified Causal Multi-Year Feature Parquet (2021-2025 Gridded + 2026 CSV)
        print("[5/7] Building unified 2021-2026 causal features Parquet...", flush=True)
        frames_to_unify: list[pd.DataFrame] = []
        common_cols = [
            "district_code", "district_raw", "state_code", "state_norm", "state_raw",
            "observation_date", "daily_actual_mm", "daily_actual_clean_mm", "daily_normal_mm",
            "daily_departure_pct", "source_daily_category", "calculated_daily_category",
            "is_missing", "is_extreme_valid", "is_invalid", "observation_quality_flag",
            "data_source_key",
        ]
        if gridded_enriched_df is not None and not gridded_enriched_df.empty:
            frames_to_unify.append(gridded_enriched_df[common_cols])
        if clean_csv_df is not None and not clean_csv_df.empty:
            csv_sub = clean_csv_df.copy()
            for c in common_cols:
                if c not in csv_sub.columns:
                    csv_sub[c] = None
            frames_to_unify.append(csv_sub[common_cols])

        if frames_to_unify:
            unified_raw = pd.concat(frames_to_unify, ignore_index=True)
            # Deduplicate preferring direct station/district CSV if a date overlaps
            unified_raw = (
                unified_raw.sort_values(["district_code", "observation_date", "data_source_key"])
                .drop_duplicates(subset=["district_code", "observation_date"], keep="first")
                .reset_index(drop=True)
            )
            unified_featured = engineer_district_features(unified_raw)
            feat_parquet = PROCESSED_DATA_DIR / "parquet" / "imd_district_features.parquet"
            unified_featured.to_parquet(feat_parquet, index=False)
            summary["unified_feature_dataset"] = {
                "path": str(feat_parquet),
                "total_rows": int(len(unified_featured)),
                "date_min": str(pd.to_datetime(unified_featured["observation_date"]).min().date()),
                "date_max": str(pd.to_datetime(unified_featured["observation_date"]).max().date()),
                "districts": int(unified_featured["district_code"].nunique()),
            }

        # 6. CHIRPS & ERA5-Land Ingestion (when local files exist)
        print("[6/7] Ingesting CHIRPS v3.0 & checking ERA5-Land...", flush=True)
        chirps_id = source_ids["chirps"]
        chirps_res = ingest_chirps(districts_gdf=boundaries_gdf)
        summary["datasets"]["chirps"] = {k: v for k, v in chirps_res.items() if k != "dataframe"}
        if chirps_res["status"] == "completed" and chirps_res.get("dataframe") is not None and not chirps_res["dataframe"].empty:
            ch_df = chirps_res["dataframe"].copy()
            ch_df["daily_actual_clean_mm"] = ch_df["rainfall_mm"]
            ch_df["is_missing"] = ch_df["daily_actual_clean_mm"].isna()
            ch_inserted = persist_gridded_observations_fast(
                db, gridded_df=ch_df, district_id_map=district_id_map, source_id=chirps_id
            )
            record_ingestion_log(
                db,
                source_id=chirps_id,
                file_path=f"{len(chirps_res['files_processed'])} CHIRPS files",
                status="completed",
                rows_read=len(ch_df),
                rows_inserted=ch_inserted,
                message="CHIRPS gridded precipitation aggregated to districts and stored.",
            )
            summary["datasets"]["chirps"]["db_observations_inserted"] = ch_inserted
        elif chirps_res["status"] == "manual_required":
            record_ingestion_log(
                db,
                source_id=chirps_id,
                file_path="NONE_PRESENT",
                status="manual_required",
                message=chirps_res.get("message"),
            )

        era5_id = source_ids["era5_land"]
        era5_res = ingest_era5()
        summary["datasets"]["era5_land"] = {k: v for k, v in era5_res.items() if k != "dataframe"}
        if era5_res["status"] == "manual_required":
            record_ingestion_log(
                db,
                source_id=era5_id,
                file_path="NONE_PRESENT",
                status="manual_required",
                message=era5_res.get("message"),
            )

        # 7. Generate Transparency Documentation & Reports
        print("[7/7] Generating transparency reports & documentation...", flush=True)
        docs = generate_all_documentation_and_reports(
            registry=registry,
            quality_report=quality_report,
            matching_report=matching_report,
            boundary_meta=boundary_meta,
        )
        summary["documentation"] = docs

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run VARSHAAI Phase 2 data pipeline.")
    parser.add_argument("--force", action="store_true", help="Re-ingest even if file SHA-256 matches.")
    args = parser.parse_args()
    result = run_pipeline(force=args.force)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
