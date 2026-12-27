from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
from shapely.geometry import box

from backend.data_pipeline.geospatial.spatial_processor import aggregate_gridded_to_districts


def test_area_weighted_gridded_aggregation():
    # Grid cells with 1.0 deg spacing in both lat and lon:
    # Cell (20.0, 75.0) spans lat 19.5..20.5, lon 74.5..75.5 -> 10.0 mm
    # Cell (20.0, 76.0) spans lat 19.5..20.5, lon 75.5..76.5 -> 50.0 mm
    ds = xr.Dataset(
        data_vars={
            "rf": (
                ("time", "lat", "lon"),
                np.array([[[10.0, 50.0], [10.0, 50.0]]]),
            )
        },
        coords={
            "time": pd.to_datetime(["2024-07-01"]),
            "lat": [20.0, 21.0],
            "lon": [75.0, 76.0],
        },
    )

    # District polygon spans lon 75.25..76.25 (0.25 deg in Cell 0, 0.75 deg in Cell 1 -> ~25% / 75% weight)
    districts = gpd.GeoDataFrame(
        {
            "district_code": ["test__district"],
            "geometry": [box(75.25, 19.75, 76.25, 20.25)],
        },
        crs="EPSG:4326",
    )

    agg = aggregate_gridded_to_districts(
        ds,
        var_name="rf",
        lat_name="lat",
        lon_name="lon",
        time_name="time",
        districts_gdf=districts,
        district_id_col="district_code",
    )

    assert len(agg) == 1
    row = agg.iloc[0]
    # Exact area-weighted mean: ~0.25 * 10 + 0.75 * 50 = 40.0 mm (NOT 10 or 50 nearest neighbor!)
    assert 39.5 <= row["rainfall_mm"] <= 40.5
    assert row["spatial_coverage_pct"] >= 99.5
