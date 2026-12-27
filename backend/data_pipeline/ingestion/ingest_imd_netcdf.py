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

IMD_NETCDF_INSTRUCTIONS = (
    "IMD 0.25-degree historical NetCDF files are not yet present in backend/data/raw/imd_netcdf/. "
    "Download yearly NetCDF4 files from https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html "
    "and place them in backend/data/raw/imd_netcdf/*.nc."
)


def _detect_netcdf_dims_and_var(ds: xr.Dataset) -> tuple[str, str, str, str]:
    lat_candidates = ["lat", "LATITUDE", "latitude", "y"]
    lon_candidates = ["lon", "LONGITUDE", "longitude", "x"]
    time_candidates = ["time", "TIME", "date"]
    var_candidates = ["rf", "RAINFALL", "rainfall", "precip", "precipitation", "rain"]

    coords_and_dims = set(ds.coords) | set(ds.dims)
    lat_name = next((c for c in lat_candidates if c in coords_and_dims), "")
    lon_name = next((c for c in lon_candidates if c in coords_and_dims), "")
    time_name = next((c for c in time_candidates if c in coords_and_dims), "")
    var_name = next((v for v in var_candidates if v in ds.data_vars), "")
    if not var_name and ds.data_vars:
        var_name = list(ds.data_vars)[0]

    if not (lat_name and lon_name and time_name and var_name):
        raise ValueError(
            f"Unsupported IMD NetCDF schema. Coords={list(ds.coords)}, Vars={list(ds.data_vars)}"
        )
    return var_name, lat_name, lon_name, time_name


def parse_imd_netcdf_file(nc_path: Path) -> tuple[xr.Dataset, dict[str, Any]]:
    """Open an IMD 0.25° NetCDF file, mask sentinel values (-999.0 / negative fill), and extract metadata."""
    ds = xr.open_dataset(nc_path)
    var_name, lat_name, lon_name, time_name = _detect_netcdf_dims_and_var(ds)

    da = ds[var_name].astype(float)
    # IMD gridded NetCDF uses -999.0 or negative fill values for missing ocean/outside-India grid cells
    da = da.where((da >= 0.0) & (da <= 1500.0))
    ds_clean = ds.copy()
    ds_clean[var_name] = da

    meta = {
        "file_name": nc_path.name,
        "variable": var_name,
        "lat_dim": lat_name,
        "lon_dim": lon_name,
        "time_dim": time_name,
        "time_steps": int(ds_clean.sizes[time_name]),
        "lat_count": int(ds_clean.sizes[lat_name]),
        "lon_count": int(ds_clean.sizes[lon_name]),
        "units": str(ds[var_name].attrs.get("units", "mm/day")),
        "global_attrs": {str(k): str(v) for k, v in ds.attrs.items()},
    }
    return ds_clean, meta


def ingest_imd_netcdf(
    districts_gdf: gpd.GeoDataFrame | None = None,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    already_ingested_hashes: set[str] | None = None,
) -> dict[str, Any]:
    """
    Ingest multiple yearly IMD 0.25° NetCDF rainfall files and perform area-weighted
    district aggregation when district polygons are provided.
    """
    started_at = datetime.now(timezone.utc)
    registry = DatasetRegistry(raw_dir=raw_dir or RAW_DATA_DIR)
    files = registry.discover_files("imd_gridded_netcdf")

    if not files:
        return {
            "source_key": "imd_gridded_netcdf",
            "status": "manual_required",
            "message": IMD_NETCDF_INSTRUCTIONS,
            "files_processed": [],
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    out_dir = (processed_dir or PROCESSED_DATA_DIR) / "parquet"
    out_dir.mkdir(parents=True, exist_ok=True)

    frames: list[pd.DataFrame] = []
    file_logs: list[dict[str, Any]] = []

    for nc_path in files:
        file_hash = compute_sha256(nc_path)
        if already_ingested_hashes and file_hash in already_ingested_hashes:
            file_logs.append(
                {
                    "file_path": str(nc_path),
                    "file_sha256": file_hash,
                    "status": "skipped_duplicate",
                }
            )
            continue

        ds_clean, meta = parse_imd_netcdf_file(nc_path)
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
                agg_df["source_file"] = nc_path.name
                frames.append(agg_df)
            else:
                df_grid = ds_clean[meta["variable"]].to_dataframe().reset_index().dropna()
                df_grid["source_file"] = nc_path.name
                frames.append(df_grid)
        finally:
            ds_clean.close()

        file_logs.append(
            {
                "file_path": str(nc_path),
                "file_sha256": file_hash,
                "file_size_bytes": nc_path.stat().st_size,
                "status": "completed",
                "metadata": meta,
            }
        )

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    parquet_path = None
    if not combined.empty:
        parquet_path = out_dir / "imd_gridded_district_rainfall.parquet"
        combined.to_parquet(parquet_path, index=False)

    return {
        "source_key": "imd_gridded_netcdf",
        "status": "completed" if any(f["status"] == "completed" for f in file_logs) else "skipped_duplicate",
        "files_processed": file_logs,
        "rows_output": int(len(combined)),
        "parquet_path": str(parquet_path) if parquet_path else None,
        "dataframe": combined,
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
