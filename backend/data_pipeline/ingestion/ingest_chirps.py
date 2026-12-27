from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

from backend.config.settings import PROCESSED_DATA_DIR, RAW_DATA_DIR
from backend.data_pipeline.geospatial.spatial_processor import aggregate_gridded_to_districts
from backend.data_pipeline.registry import DatasetRegistry, compute_sha256

CHIRPS_MANUAL_INSTRUCTIONS = (
    "CHIRPS v3 / v2.0 files are not present in backend/data/raw/chirps/. "
    "Download CHIRPS daily/monthly NetCDF or GeoTIFF files from https://www.chc.ucsb.edu/data "
    "and place them in backend/data/raw/chirps/ for independent cross-validation against IMD."
)


def parse_chirps_netcdf(nc_path: Path) -> tuple[xr.Dataset, dict[str, Any]]:
    """Open CHIRPS NetCDF file, mask -9999.0 ocean/NoData sentinels, preserve 0.05° metadata."""
    ds = xr.open_dataset(nc_path)
    var_name = next((v for v in ("precip", "precipitation", "rain") if v in ds.data_vars), list(ds.data_vars)[0])
    lat_name = next((c for c in ("latitude", "lat", "y") if c in ds.coords), "latitude")
    lon_name = next((c for c in ("longitude", "lon", "x") if c in ds.coords), "longitude")
    time_name = next((c for c in ("time", "date") if c in ds.coords), "time")

    da = ds[var_name].astype(float)
    da = da.where((da >= 0.0) & (da <= 1500.0))
    ds_clean = ds.copy()
    ds_clean[var_name] = da

    meta = {
        "file_name": nc_path.name,
        "dataset": "CHIRPS",
        "native_resolution": "0.05 deg (~5.5 km)",
        "methodology": "Infrared Cold Cloud Duration + Gauge Blending",
        "variable": var_name,
        "lat_dim": lat_name,
        "lon_dim": lon_name,
        "time_dim": time_name,
        "units": str(ds[var_name].attrs.get("units", "mm")),
    }
    return ds_clean, meta


def ingest_chirps(
    districts_gdf: gpd.GeoDataFrame | None = None,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    already_ingested_hashes: set[str] | None = None,
) -> dict[str, Any]:
    """Ingest available CHIRPS NetCDF files with area-weighted aggregation, or report manual instructions."""
    started_at = datetime.now(timezone.utc)
    registry = DatasetRegistry(raw_dir=raw_dir or RAW_DATA_DIR)
    files = registry.discover_files("chirps")

    if not files:
        return {
            "source_key": "chirps",
            "status": "manual_required",
            "message": CHIRPS_MANUAL_INSTRUCTIONS,
            "files_processed": [],
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    out_dir = (processed_dir or PROCESSED_DATA_DIR) / "parquet"
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []
    file_logs: list[dict[str, Any]] = []

    for path in files:
        if path.suffix.lower() != ".nc":
            continue
        file_hash = compute_sha256(path)
        if already_ingested_hashes and file_hash in already_ingested_hashes:
            file_logs.append({"file_path": str(path), "file_sha256": file_hash, "status": "skipped_duplicate"})
            continue

        ds_clean, meta = parse_chirps_netcdf(path)
        try:
            if districts_gdf is not None and not districts_gdf.empty:
                target_gdf = (
                    districts_gdf[districts_gdf["district_code"].notna()].copy()
                    if "district_code" in districts_gdf.columns
                    else districts_gdf
                )
                id_col = "district_code" if "district_code" in target_gdf.columns else "shapeID"
                agg_df = aggregate_gridded_to_districts(
                    ds_clean,
                    var_name=meta["variable"],
                    lat_name=meta["lat_dim"],
                    lon_name=meta["lon_dim"],
                    time_name=meta["time_dim"],
                    districts_gdf=target_gdf,
                    district_id_col=id_col,
                )
                agg_df["source_file"] = path.name
                frames.append(agg_df)
        finally:
            ds_clean.close()

        file_logs.append(
            {
                "file_path": str(path),
                "file_sha256": file_hash,
                "file_size_bytes": path.stat().st_size,
                "status": "completed",
                "metadata": meta,
            }
        )

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    parquet_path = None
    if not combined.empty:
        parquet_path = out_dir / "chirps_district_rainfall.parquet"
        combined.to_parquet(parquet_path, index=False)

    return {
        "source_key": "chirps",
        "status": "completed" if file_logs else "manual_required",
        "files_processed": file_logs,
        "rows_output": int(len(combined)),
        "parquet_path": str(parquet_path) if parquet_path else None,
        "dataframe": combined,
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
