from __future__ import annotations

import numpy as np
import pandas as pd
import xarray as xr

from backend.data_pipeline.aggregation.classification import classify_rainfall_imd, compute_departure_pct
from backend.data_pipeline.ingestion.ingest_era5 import (
    era5_hourly_to_daily_precipitation_mm,
    kelvin_to_celsius,
    meters_to_millimeters,
)


def test_era5_unit_conversions_and_accumulation_modes():
    assert meters_to_millimeters(0.015) == 15.0
    assert round(float(kelvin_to_celsius(300.15)), 2) == 27.0

    # 24 hourly steps from 01:00 UTC Day 1 to 00:00 UTC Day 2
    times = pd.date_range("2024-07-01 01:00:00", periods=24, freq="h")
    # Cumulative mode: accumulates monotonically up to 0.024 m (24 mm) at 00:00 UTC next day
    cum_values = np.linspace(0.001, 0.024, 24)
    da_cum = xr.DataArray(cum_values, coords={"time": times}, dims=["time"])

    daily_cum = era5_hourly_to_daily_precipitation_mm(da_cum, accumulation_mode="cumulative_from_00utc")
    assert len(daily_cum) == 1
    assert np.isclose(float(daily_cum.values[0]), 24.0)

    # Incremental hourly mode (e.g. GEE total_precipitation_hourly):
    # 24 separate 1-hour increments from 00:00 UTC to 23:00 UTC on Day 1 -> sum = 24.0 mm
    inc_times = pd.date_range("2024-07-01 00:00:00", periods=24, freq="h")
    inc_values = np.full(24, 0.001)
    da_inc = xr.DataArray(inc_values, coords={"time": inc_times}, dims=["time"])
    daily_inc = era5_hourly_to_daily_precipitation_mm(da_inc, accumulation_mode="incremental_hourly")
    assert len(daily_inc) == 1
    assert np.isclose(float(daily_inc.values[0]), 24.0)


def test_imd_classification_thresholds():
    assert classify_rainfall_imd(None, 10.0, is_missing=True) == "ND"
    assert classify_rainfall_imd(0.0, 10.0, is_missing=False) == "NR"
    assert classify_rainfall_imd(20.0, 10.0) == "LE"   # +100%
    assert classify_rainfall_imd(13.0, 10.0) == "E"    # +30%
    assert classify_rainfall_imd(10.0, 10.0) == "N"    # 0%
    assert classify_rainfall_imd(6.0, 10.0) == "D"     # -40%
    assert classify_rainfall_imd(2.0, 10.0) == "LD"    # -80%
    assert compute_departure_pct(15.0, 10.0) == 50.0
