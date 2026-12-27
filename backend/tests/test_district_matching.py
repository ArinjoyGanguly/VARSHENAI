from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from backend.data_pipeline.geospatial.spatial_processor import build_district_crosswalk


def test_state_scoped_district_crosswalk():
    boundaries = gpd.GeoDataFrame(
        {
            "shapeID": ["S1", "S2", "S3"],
            "shapeName": ["Bilaspur", "Bilaspur", "Bengaluru Urban"],
            "adm1_state_raw": ["Chhattisgarh", "Himachal Pradesh", "Karnataka"],
            "adm1_state_norm": ["CHHATTISGARH", "HIMACHAL PRADESH", "KARNATAKA"],
            "adm2_name_clean": ["BILASPUR", "BILASPUR", "BENGALURU URBAN"],
            "centroid_lat": [22.0, 31.3, 12.97],
            "centroid_lon": [82.1, 76.7, 77.59],
            "area_sq_km": [5000.0, 1100.0, 2190.0],
            "geometry_valid": [True, True, True],
            "geometry": [box(81, 21, 83, 23), box(76, 31, 77, 32), box(77, 12, 78, 13)],
        },
        crs="EPSG:4326",
    )

    imd_districts = pd.DataFrame(
        {
            "district_code": [
                "chhattisgarh__bilaspur",
                "himachal_pradesh__bilaspur",
                "karnataka__bangalore",
                "karnataka__nonexistent_new_district",
            ],
            "state_code": ["chhattisgarh", "himachal_pradesh", "karnataka", "karnataka"],
            "state_norm": ["CHHATTISGARH", "HIMACHAL PRADESH", "KARNATAKA", "KARNATAKA"],
            "district_raw": ["BILASPUR", "BILASPUR", "BANGALORE", "NONEXISTENT NEW DISTRICT"],
        }
    )

    cw, report = build_district_crosswalk(imd_districts, boundaries)
    by_code = cw.set_index("district_code")

    assert by_code.loc["chhattisgarh__bilaspur", "source_shape_id"] == "S1"
    assert by_code.loc["himachal_pradesh__bilaspur", "source_shape_id"] == "S2"
    assert by_code.loc["karnataka__bangalore", "source_shape_id"] == "S3"
    assert by_code.loc["karnataka__bangalore", "matching_status"] == "alias"
    assert by_code.loc["karnataka__nonexistent_new_district", "matching_status"] == "unmatched"
    assert report["matched_districts"] == 3
    assert report["unmatched_districts"] == 1
