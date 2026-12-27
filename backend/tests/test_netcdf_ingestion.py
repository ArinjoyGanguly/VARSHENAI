from __future__ import annotations

import numpy as np
import pandas as pd
import xarray as xr

from backend.data_pipeline.ingestion.ingest_imd_netcdf import ingest_imd_netcdf, parse_imd_netcdf_file


def test_netcdf_manual_required_when_absent(tmp_path):
    res = ingest_imd_netcdf(raw_dir=tmp_path / "raw", processed_dir=tmp_path / "proc")
    assert res["status"] == "manual_required"
    assert "imdpune.gov.in" in res["message"]


def test_netcdf_parsing_masks_sentinel_values(tmp_path):
    nc_dir = tmp_path / "raw" / "imd_netcdf"
    nc_dir.mkdir(parents=True)
    nc_path = nc_dir / "RF25_ind2024_rfp25.nc"

    ds = xr.Dataset(
        data_vars={
            "rf": (
                ("time", "lat", "lon"),
                np.array([[[12.5, -999.0], [0.0, 45.2]], [[5.0, -999.0], [2.5, 10.0]]]),
                {"units": "mm/day"},
            )
        },
        coords={
            "time": pd.date_range("2024-07-01", periods=2, freq="D"),
            "lat": [18.5, 18.75],
            "lon": [73.75, 74.0],
        },
        attrs={"title": "Test IMD 0.25 deg rainfall"},
    )
    ds.to_netcdf(nc_path)

    cleaned, meta = parse_imd_netcdf_file(nc_path)
    try:
        assert meta["variable"] == "rf"
        assert meta["time_steps"] == 2
        assert np.isnan(cleaned["rf"].values[0, 0, 1])
        assert cleaned["rf"].values[0, 0, 0] == 12.5
    finally:
        cleaned.close()
