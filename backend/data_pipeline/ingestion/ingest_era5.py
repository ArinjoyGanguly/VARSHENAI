from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr

from backend.config.settings import PROCESSED_DATA_DIR, RAW_DATA_DIR
from backend.data_pipeline.registry import DatasetRegistry, compute_sha256

ERA5_MANUAL_INSTRUCTIONS = (
    "ERA5-Land NetCDF files are not present in backend/data/raw/era5_land/. "
    "Download via Copernicus CDS API (requires account/API key) or Google Earth Engine "
    "(ECMWF/ERA5_LAND/HOURLY: total_precipitation_hourly, temperature_2m, volumetric_soil_water_layer_1) "
    "and place .nc files in backend/data/raw/era5_land/."
)


def meters_to_millimeters(values_m: xr.DataArray | np.ndarray | float) -> xr.DataArray | np.ndarray | float:
    """Convert ERA5-Land precipitation from meters (m) to millimeters (mm)."""
    return values_m * 1000.0


def kelvin_to_celsius(values_k: xr.DataArray | np.ndarray | float) -> xr.DataArray | np.ndarray | float:
    """Convert ERA5-Land 2m temperature from Kelvin (K) to Celsius (°C)."""
    return values_k - 273.15


def era5_hourly_to_daily_precipitation_mm(
    tp_hourly: xr.DataArray,
    time_dim: str = "time",
    accumulation_mode: str = "cumulative_from_00utc",
) -> xr.DataArray:
    """
    Convert ERA5-Land hourly precipitation (in meters) to daily total precipitation (in mm).

    Crucial distinction of ERA5-Land accumulation conventions:
    - 'cumulative_from_00utc': In raw ECMWF ERA5-Land hourly GRIB/NetCDF, `tp` at step H (01..24 UTC)
      stores cumulative precipitation since 00:00 UTC of that forecast day.
      The daily total for day D is the value at 00:00 UTC of day D+1 (step 24), OR if 24h steps
      are grouped by forecast day `(time - 1h)`, the maximum/last accumulated value of that day—NOT
      the naive sum of all 24 hourly cumulative readings (which would overcount by ~12x!).
    - 'incremental_hourly': In Google Earth Engine `ECMWF/ERA5_LAND/HOURLY`,
      `total_precipitation_hourly` is already differenced into individual 1-hour increments (m/hr).
      The daily total is the exact sum of the 24 hourly increments, converted to mm (* 1000).
    """
    if accumulation_mode == "incremental_hourly":
        daily_m = tp_hourly.resample({time_dim: "1D"}).sum(skipna=False)
        return meters_to_millimeters(daily_m)

    if accumulation_mode == "cumulative_from_00utc":
        # Shift timestamps by -1 hour so 00:00 UTC of D+1 (the 24-hour accumulation of day D)
        # belongs to day D, and take the end-of-day (max/last) accumulation rather than summing!
        shifted_times = pd.to_datetime(tp_hourly[time_dim].values) - pd.Timedelta(hours=1)
        da_shifted = tp_hourly.assign_coords({time_dim: shifted_times})
        daily_m = da_shifted.resample({time_dim: "1D"}).max(skipna=False)
        return meters_to_millimeters(daily_m)

    raise ValueError(f"Unsupported ERA5 accumulation_mode: {accumulation_mode}")


def process_era5_dataset(
    nc_path: Path,
    accumulation_mode: str = "cumulative_from_00utc",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    ds = xr.open_dataset(nc_path)
    try:
        time_dim = "valid_time" if "valid_time" in ds.coords else "time"
        out_vars: dict[str, xr.DataArray] = {}

        if "tp" in ds.data_vars:
            out_vars["precipitation_mm"] = era5_hourly_to_daily_precipitation_mm(
                ds["tp"], time_dim=time_dim, accumulation_mode=accumulation_mode
            )
        elif "total_precipitation_hourly" in ds.data_vars:
            out_vars["precipitation_mm"] = era5_hourly_to_daily_precipitation_mm(
                ds["total_precipitation_hourly"], time_dim=time_dim, accumulation_mode="incremental_hourly"
            )

        if "t2m" in ds.data_vars:
            out_vars["temperature_c"] = kelvin_to_celsius(
                ds["t2m"].resample({time_dim: "1D"}).mean()
            )
        if "swvl1" in ds.data_vars:
            out_vars["soil_moisture_l1_m3m3"] = ds["swvl1"].resample({time_dim: "1D"}).mean()

        if not out_vars:
            raise ValueError(f"No supported ERA5-Land variables found in {nc_path.name}: {list(ds.data_vars)}")

        daily_ds = xr.Dataset(out_vars)
        df = daily_ds.to_dataframe().reset_index().dropna(how="all")
        meta = {
            "file_name": nc_path.name,
            "accumulation_mode": accumulation_mode,
            "variables_processed": list(out_vars.keys()),
            "rows": int(len(df)),
        }
        return df, meta
    finally:
        ds.close()


def ingest_era5(
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    accumulation_mode: str = "cumulative_from_00utc",
) -> dict[str, Any]:
    started_at = datetime.now(timezone.utc)
    registry = DatasetRegistry(raw_dir=raw_dir or RAW_DATA_DIR)
    files = registry.discover_files("era5_land")

    if not files:
        return {
            "source_key": "era5_land",
            "status": "manual_required",
            "message": ERA5_MANUAL_INSTRUCTIONS,
            "files_processed": [],
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    out_dir = (processed_dir or PROCESSED_DATA_DIR) / "parquet"
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    logs = []
    for f in files:
        file_hash = compute_sha256(f)
        df, meta = process_era5_dataset(f, accumulation_mode=accumulation_mode)
        frames.append(df)
        logs.append({"file_path": str(f), "file_sha256": file_hash, "status": "completed", "metadata": meta})

    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    parquet_path = None
    if not combined.empty:
        parquet_path = out_dir / "era5_land_daily.parquet"
        combined.to_parquet(parquet_path, index=False)

    return {
        "source_key": "era5_land",
        "status": "completed",
        "files_processed": logs,
        "rows_output": int(len(combined)),
        "parquet_path": str(parquet_path) if parquet_path else None,
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
