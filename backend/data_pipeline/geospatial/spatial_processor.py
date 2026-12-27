from __future__ import annotations

import difflib
import json
import re
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from scipy.sparse import csr_matrix
from shapely.validation import make_valid

from backend.config.settings import PROCESSED_DATA_DIR, RAW_DATA_DIR
from backend.data_pipeline.preprocessing.clean_district_csv import (
    make_canonical_code,
    normalize_state_name,
)

# Equal-area projection for accurate area-weighted aggregation across India
EQUAL_AREA_CRS = "EPSG:6933"

# Documented historical / orthographic district name aliases (strictly verified equivalences)
DISTRICT_ALIAS_MAP: dict[str, str] = {
    "BANGALORE": "BENGALURU URBAN",
    "BANGALORE URBAN": "BENGALURU URBAN",
    "BANGALORE RURAL": "BENGALURU RURAL",
    "ALLAHABAD": "PRAYAGRAJ",
    "FAIZABAD": "AYODHYA",
    "GURGAON": "GURUGRAM",
    "MEWAT": "NUH",
    "MYSORE": "MYSURU",
    "BELGAUM": "BELAGAVI",
    "BELLARY": "BALLARI",
    "BIJAPUR": "VIJAYAPURA",
    "CHIKMAGALUR": "CHIKKAMAGALURU",
    "GULBARGA": "KALABURAGI",
    "SHIMOGA": "SHIVAMOGGA",
    "TUMKUR": "TUMAKURU",
    "SOUTH CANARA": "DAKSHINA KANNADA",
    "NORTH CANARA": "UTTARA KANNADA",
    "HOSHANGABAD": "NARMADAPURAM",
    "BARODA": "VADODARA",
    "BROACH": "BHARUCH",
    "MEHSANA": "MAHESANA",
    "DOHAD": "DAHOD",
    "PANCHMAHAL": "PANCH MAHALS",
    "SABARKANTHA": "SABAR KANTHA",
    "BANASKANTHA": "BANAS KANTHA",
    "BALASORE": "BALESHWAR",
    "KEONJHAR": "KENDUJHAR",
    "MAYURBHANJ": "MAYURBHANJ",
    "PHULBANI": "KANDHAMAL",
    "SIBSAGAR": "SIVASAGAR",
    "NOWGONG": "NAGAON",
    "NORTH CACHAR HILLS": "DIMA HASAO",
    "N C HILLS": "DIMA HASAO",
    "KAMRUP METRO": "KAMRUP METROPOLITAN",
    "KAMRUP RURAL": "KAMRUP",
    "KARBI ANALOG": "KARBI ANGLONG EAST",
    "KARBI ANGLONG": "KARBI ANGLONG EAST",
    "WEST KARBI ANGLONG": "KARBI ANGLONG WEST",
    "CUDDAPAH": "KADAPA YSR",
    "KADAPA": "KADAPA YSR",
    "YSR KADAPA": "KADAPA YSR",
    "YSR": "KADAPA YSR",
    "YSR DISTRICT": "KADAPA YSR",
    "BHABUA": "KAIMUR BHABUA",
    "DANTEWARA": "DAKSHIN BASTAR DANTEWADA",
    "KABIRDHAM": "KABEERDHAM",
    "KANKER": "UTTAR BASTAR KANKER",
    "KOREA": "KORIYA",
    "CENTRAL DELHI": "CENTRAL",
    "EAST DELHI": "EAST",
    "NORTH DELHI": "NORTH",
    "NORTH EAST DELHI": "NORTH EAST",
    "NORTH WEST DELHI": "NORTH WEST",
    "SOUTH DELHI": "SOUTH",
    "SOUTH EAST DELHI": "SOUTH EAST",
    "SOUTH WEST DELHI": "SOUTH WEST",
    "WEST DELHI": "WEST",
    "AMROHA": "JYOTIBA PHULE NAGAR",
    "BADAUN": "BUDAUN",
    "BHADOHI": "SANT RAVIDAS NAGAR BHADOHI",
    "HATHRAS": "MAHAMAYA NAGAR",
    "KANPUR": "KANPUR NAGAR",
    "KASGANJ": "KANSHIRAM NAGAR",
    "RAIBEARELI": "RAE BARELI",
    "PAURI GARHWAL": "GARHWAL",
    "EASTMEDNIPUR": "PURBA MEDINIPUR",
    "NORTH 24 PRAGANA": "NORTH TWENTY FOUR PARGANAS",
    "UNAKOTI": "UNOKOTI",
    "NELLORE": "SPSR NELLORE",
    "SRI POTTI SRIRAMULU NELLORE": "SPSR NELLORE",
    "ANANTAPUR": "ANANTAPURAMU",
    "HOOGHLY": "HUGLI",
    "HOWRAH": "HAORA",
    "DARJEELING": "DARJILING",
    "COOCH BEHAR": "KOCH BIHAR",
    "MIDNAPORE": "PASCHIM MEDINIPUR",
    "PURULIA": "PURULIYA",
    "MUKTSAR": "SRI MUKTSAR SAHIB",
    "NAWANSHAHR": "SHAHID BHAGAT SINGH NAGAR",
    "ROPAR": "RUPNAGAR",
    "MOHALI": "SAHIBZADA AJIT SINGH NAGAR",
    "SAS NAGAR": "SAHIBZADA AJIT SINGH NAGAR",
    "FATEHGARH SAHIB": "FATEHGARH SAHIB",
    "MUMBAI CITY": "MUMBAI",
    "MUMBAI SUBURBAN": "MUMBAI SUBURBAN",
    "AHMEDNAGAR": "AHMADNAGAR",
    "BEED": "BID",
    "BULDHANA": "BULDANA",
    "GONDIA": "GONDIYA",
    "RAIGAD": "RAIGARH",
    "OSMANABAD": "DHARASHIV",
    "CHAMARAJANAGAR": "CHAMARAJANAGARA",
    "DAVANGERE": "DAVANAGERE",
    "KANYAKUMARI": "KANNIYAKUMARI",
    "TIRUCHIRAPALLI": "TIRUCHIRAPPALLI",
    "TUTICORIN": "THOOTHUKUDI",
    "SIVAGANGA": "SIVAGANGAI",
    "VILLUPURAM": "VILUPPURAM",
    "KANCHEEPURAM": "KANCHIPURAM",
    "TIRUNELVELI": "TIRUNELVELI",
    "RANGAREDDY": "RANGA REDDY",
    "K V RANGAREDDY": "RANGA REDDY",
    "MAHBUBNAGAR": "MAHABUBNAGAR",
    "MEDCHAL MALKAJGIRI": "MEDCHAL-MALKAJGIRI",
    "PONDICHERRY": "PUDUCHERRY",
    "LEH": "LEH LADAKH",
    "BADGAM": "BUDGAM",
    "BARAMULA": "BARAMULLA",
    "BANDIPORA": "BANDIPORE",
    "SHOPIAN": "SHUPIYAN",
    "RAJAURI": "RAJOURI",
    "PANCH MAHALS": "PANCHMAHAL",
    "NORTH 24 PARGANAS": "NORTH TWENTY FOUR PARGANAS",
    "SOUTH 24 PARGANAS": "SOUTH TWENTY FOUR PARGANAS",
    "24 PARGANAS NORTH": "NORTH TWENTY FOUR PARGANAS",
    "24 PARGANAS SOUTH": "SOUTH TWENTY FOUR PARGANAS",
    "PURBA BARDHAMAN": "BARDHAMAN",
    "PASCHIM BARDHAMAN": "BARDHAMAN",
    "JHARGRAM": "JHARGRAM",
    "SPSR NELLORE": "NELLORE",
    "YSR": "KADAPA",
}


def clean_district_token(name: str) -> str:
    s = str(name).upper().strip()
    s = s.replace("&", " AND ")
    s = re.sub(r"\bDIST\.?\b|\bDISTRICT\b", "", s)
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def repair_geometries(gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, int]:
    """Validate and repair invalid geometries cleanly."""
    repaired_count = 0
    geoms = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            geoms.append(geom)
            continue
        if not geom.is_valid:
            repaired_count += 1
            fixed = make_valid(geom)
            geoms.append(fixed)
        else:
            geoms.append(geom)
    out = gdf.copy()
    out["geometry"] = geoms
    return out, repaired_count


def load_and_enrich_boundaries(
    adm2_path: Path | None = None,
    adm1_path: Path | None = None,
) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """
    Load geoBoundaries ADM2 district polygons, repair invalid geometries, attach enclosing ADM1 state,
    and compute equal-area km2 and WGS84 centroids.
    """
    boundaries_dir = RAW_DATA_DIR / "boundaries"
    adm2_file = adm2_path or (boundaries_dir / "geoBoundaries-IND-ADM2_simplified.geojson")
    adm1_file = adm1_path or (boundaries_dir / "geoBoundaries-IND-ADM1_simplified.geojson")

    adm2 = gpd.read_file(adm2_file)
    if adm2.crs is None:
        adm2 = adm2.set_crs("EPSG:4326")
    else:
        adm2 = adm2.to_crs("EPSG:4326")

    adm2, repaired_adm2 = repair_geometries(adm2)

    # Compute area & centroids in equal-area CRS before projecting centroids back to EPSG:4326
    adm2_ea = adm2.to_crs(EQUAL_AREA_CRS)
    adm2["area_sq_km"] = (adm2_ea.geometry.area / 1_000_000.0).round(3)
    centroids_wgs = adm2_ea.geometry.centroid.to_crs("EPSG:4326")
    adm2["centroid_lon"] = centroids_wgs.x.round(5)
    adm2["centroid_lat"] = centroids_wgs.y.round(5)

    # Attach enclosing state using ADM1 polygons if available
    repaired_adm1 = 0
    if adm1_file.exists():
        adm1 = gpd.read_file(adm1_file).to_crs("EPSG:4326")
        adm1, repaired_adm1 = repair_geometries(adm1)
        adm1_min = adm1[["shapeName", "geometry"]].rename(columns={"shapeName": "adm1_state_raw"})

        # Representative points inside each district polygon provide fast primary state assignment
        rep_pts = adm2.copy()
        rep_pts["geometry"] = adm2.geometry.representative_point()
        joined = gpd.sjoin(rep_pts, adm1_min, how="left", predicate="within")
        joined = joined[~joined.index.duplicated(keep="first")]
        adm2["adm1_state_raw"] = joined["adm1_state_raw"].values

        # Handle Dadra & Nagar Haveli / Daman & Diu and coastal edge cases via nearest ADM1 if null
        null_mask = adm2["adm1_state_raw"].isna()
        if null_mask.any():
            nearest = gpd.sjoin_nearest(
                rep_pts.loc[null_mask].to_crs(EQUAL_AREA_CRS),
                adm1_min.to_crs(EQUAL_AREA_CRS),
                how="left",
            )
            nearest = nearest[~nearest.index.duplicated(keep="first")]
            adm2.loc[null_mask, "adm1_state_raw"] = nearest["adm1_state_raw"].values
    else:
        adm2["adm1_state_raw"] = None

    adm2["adm1_state_norm"] = adm2["adm1_state_raw"].fillna("UNKNOWN").map(normalize_state_name)
    adm2["adm2_name_clean"] = adm2["shapeName"].map(clean_district_token)
    adm2["geometry_valid"] = adm2.geometry.is_valid

    # Detect duplicate shapeIDs or duplicate (state, name) in source geometry
    dup_shape_ids = int(adm2["shapeID"].duplicated().sum()) if "shapeID" in adm2.columns else 0

    meta = {
        "adm2_polygon_count": int(len(adm2)),
        "repaired_adm2_geometries": repaired_adm2,
        "repaired_adm1_geometries": repaired_adm1,
        "duplicate_shape_ids": dup_shape_ids,
        "boundary_version": "geoBoundaries-IND-ADM2-2021",
    }
    return adm2, meta


def build_district_crosswalk(
    imd_districts: pd.DataFrame,
    boundaries_gdf: gpd.GeoDataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Match IMD (state_norm, district_norm, district_code) records to actual geoBoundaries ADM2 polygons.
    Never maps historical records silently to unrelated districts.
    """
    # Build state-indexed lookup from boundaries
    # Note: Dadra & Nagar Haveli and Daman & Diu are merged in 2021 ADM1 as one UT
    def _state_bucket(st: str) -> str:
        if "DADRA" in st or "DAMAN" in st or "DIU" in st:
            return "DADRA_DAMAN_DIU"
        return st

    bnd_records = []
    for idx, row in boundaries_gdf.iterrows():
        bnd_records.append(
            {
                "bnd_idx": idx,
                "shapeID": row.get("shapeID", str(idx)),
                "shapeName": row["shapeName"],
                "adm1_state_raw": row.get("adm1_state_raw"),
                "adm1_state_norm": row["adm1_state_norm"],
                "state_bucket": _state_bucket(row["adm1_state_norm"]),
                "adm2_clean": row["adm2_name_clean"],
                "centroid_lat": row["centroid_lat"],
                "centroid_lon": row["centroid_lon"],
                "area_sq_km": row["area_sq_km"],
                "geometry_valid": bool(row["geometry_valid"]),
            }
        )
    bnd_df = pd.DataFrame(bnd_records)

    crosswalk_rows: list[dict[str, Any]] = []
    used_shape_ids: set[str] = set()

    for _, d_row in imd_districts.iterrows():
        d_code = d_row["district_code"]
        s_norm = d_row["state_norm"]
        d_raw = d_row["district_raw"]
        d_clean = clean_district_token(d_raw)
        bucket = _state_bucket(s_norm)

        candidates = bnd_df[bnd_df["state_bucket"] == bucket]
        matched_row = None
        match_status = "unmatched"
        confidence = 0.0

        # 1. Exact clean name within state
        exact = candidates[candidates["adm2_clean"] == d_clean]
        if len(exact) == 1:
            matched_row = exact.iloc[0]
            match_status = "exact"
            confidence = 1.0
        elif len(exact) > 1:
            matched_row = exact.iloc[0]
            match_status = "exact_ambiguous"
            confidence = 0.9

        # 2. Alias match within state
        if matched_row is None:
            alias_target = DISTRICT_ALIAS_MAP.get(d_clean)
            if alias_target:
                alias_clean = clean_district_token(alias_target)
                alias_hit = candidates[candidates["adm2_clean"] == alias_clean]
                if len(alias_hit) >= 1:
                    matched_row = alias_hit.iloc[0]
                    match_status = "alias"
                    confidence = 0.95

        # 3. Also check reverse alias on candidate side within same state
        if matched_row is None:
            for _, cand in candidates.iterrows():
                cand_alias = DISTRICT_ALIAS_MAP.get(cand["adm2_clean"])
                if cand_alias and clean_district_token(cand_alias) == d_clean:
                    matched_row = cand
                    match_status = "alias_reverse"
                    confidence = 0.95
                    break

        # 4. High-threshold fuzzy spelling match strictly within SAME state (>= 0.86)
        if matched_row is None and len(candidates) > 0:
            best_score = 0.0
            best_cand = None
            for _, cand in candidates.iterrows():
                score = difflib.SequenceMatcher(None, d_clean, cand["adm2_clean"]).ratio()
                if score > best_score:
                    best_score = score
                    best_cand = cand
            if best_cand is not None and best_score >= 0.86:
                matched_row = best_cand
                match_status = "fuzzy_same_state"
                confidence = round(float(best_score), 3)

        if matched_row is not None:
            shape_id = str(matched_row["shapeID"])
            used_shape_ids.add(shape_id)
            crosswalk_rows.append(
                {
                    "district_code": d_code,
                    "state_code": d_row["state_code"],
                    "state_norm": s_norm,
                    "district_name_imd": d_raw,
                    "district_name_clean": d_clean,
                    "source_shape_id": shape_id,
                    "boundary_district_name": matched_row["shapeName"],
                    "boundary_state_name": matched_row["adm1_state_raw"],
                    "matching_status": match_status,
                    "matching_confidence": confidence,
                    "centroid_lat": float(matched_row["centroid_lat"]),
                    "centroid_lon": float(matched_row["centroid_lon"]),
                    "area_sq_km": float(matched_row["area_sq_km"]),
                    "geometry_valid": bool(matched_row["geometry_valid"]),
                }
            )
        else:
            crosswalk_rows.append(
                {
                    "district_code": d_code,
                    "state_code": d_row["state_code"],
                    "state_norm": s_norm,
                    "district_name_imd": d_raw,
                    "district_name_clean": d_clean,
                    "source_shape_id": None,
                    "boundary_district_name": None,
                    "boundary_state_name": None,
                    "matching_status": "unmatched",
                    "matching_confidence": 0.0,
                    "centroid_lat": None,
                    "centroid_lon": None,
                    "area_sq_km": None,
                    "geometry_valid": False,
                }
            )

    cw_df = pd.DataFrame(crosswalk_rows)
    status_counts = cw_df["matching_status"].value_counts().to_dict()
    unmatched_list = cw_df[cw_df["matching_status"] == "unmatched"][
        ["state_norm", "district_name_imd", "district_code"]
    ].to_dict(orient="records")

    report = {
        "total_imd_districts": int(len(cw_df)),
        "matched_districts": int((cw_df["matching_status"] != "unmatched").sum()),
        "unmatched_districts": int((cw_df["matching_status"] == "unmatched").sum()),
        "match_rate_pct": round(
            float((cw_df["matching_status"] != "unmatched").mean() * 100.0), 2
        ) if len(cw_df) else 0.0,
        "status_breakdown": {str(k): int(v) for k, v in status_counts.items()},
        "unmatched_records": unmatched_list,
    }
    return cw_df, report


def export_geospatial_outputs(
    boundaries_gdf: gpd.GeoDataFrame,
    crosswalk_df: pd.DataFrame,
    output_dir: Path | None = None,
) -> dict[str, str]:
    """Generate district-level GeoJSON (enriched with district_code), district lookup, and state lookup tables."""
    base_out = output_dir or PROCESSED_DATA_DIR
    geojson_dir = base_out / "geojson"
    parquet_dir = base_out / "parquet"
    geojson_dir.mkdir(parents=True, exist_ok=True)
    parquet_dir.mkdir(parents=True, exist_ok=True)

    # Merge matched district_code onto boundaries GeoDataFrame
    cw_matched = crosswalk_df[crosswalk_df["source_shape_id"].notna()].drop_duplicates(
        subset=["source_shape_id"]
    )
    enriched = boundaries_gdf.merge(
        cw_matched[
            [
                "source_shape_id",
                "district_code",
                "state_code",
                "state_norm",
                "district_name_imd",
                "matching_status",
                "matching_confidence",
            ]
        ],
        left_on="shapeID",
        right_on="source_shape_id",
        how="left",
    )

    district_geojson_path = geojson_dir / "india_districts.geojson"
    enriched.to_file(district_geojson_path, driver="GeoJSON")

    district_lookup_path = parquet_dir / "district_crosswalk.parquet"
    crosswalk_df.to_parquet(district_lookup_path, index=False)

    state_lookup = (
        crosswalk_df.groupby(["state_code", "state_norm"], as_index=False)
        .agg(
            district_count=("district_code", "count"),
            matched_boundary_count=("source_shape_id", lambda s: int(s.notna().sum())),
        )
    )
    state_lookup_path = parquet_dir / "state_lookup.parquet"
    state_lookup.to_parquet(state_lookup_path, index=False)

    return {
        "district_geojson": str(district_geojson_path),
        "district_crosswalk_parquet": str(district_lookup_path),
        "state_lookup_parquet": str(state_lookup_path),
        "enriched_gdf": enriched,
    }


def aggregate_gridded_to_districts(
    ds: xr.Dataset,
    var_name: str,
    lat_name: str,
    lon_name: str,
    time_name: str,
    districts_gdf: gpd.GeoDataFrame,
    district_id_col: str = "shapeID",
) -> pd.DataFrame:
    """
    Perform area-weighted intersection aggregation of gridded rainfall (IMD 0.25° or CHIRPS 0.05°)
    against district polygons. Never uses nearest-neighbor assignment.
    Preserves valid spatial coverage percentage per district.
    """
    lats = np.asarray(ds[lat_name].values, dtype=float)
    lons = np.asarray(ds[lon_name].values, dtype=float)

    d_lat = float(np.median(np.abs(np.diff(np.sort(lats))))) if len(lats) > 1 else 0.25
    d_lon = float(np.median(np.abs(np.diff(np.sort(lons))))) if len(lons) > 1 else 0.25

    # Restrict grid cells to India bounding box of districts_gdf for efficiency
    minx, miny, maxx, maxy = districts_gdf.total_bounds
    lat_mask = (lats >= miny - d_lat) & (lats <= maxy + d_lat)
    lon_mask = (lons >= minx - d_lon) & (lons <= maxx + d_lon)

    sub_lats = lats[lat_mask]
    sub_lons = lons[lon_mask]
    n_lats = len(sub_lats)
    n_lons = len(sub_lons)
    n_cells = n_lats * n_lons
    if n_cells == 0:
        return pd.DataFrame()

    # Vectorized C-level grid cell box construction + equal-area reprojection
    lon_grid, lat_grid = np.meshgrid(sub_lons, sub_lats)
    lon_flat = lon_grid.ravel()
    lat_flat = lat_grid.ravel()
    boxes_wgs = shapely.box(
        lon_flat - d_lon / 2.0,
        lat_flat - d_lat / 2.0,
        lon_flat + d_lon / 2.0,
        lat_flat + d_lat / 2.0,
    )
    cells_ea_geoms = gpd.GeoSeries(boxes_wgs, crs="EPSG:4326").to_crs(EQUAL_AREA_CRS).to_numpy()

    dist_ea = districts_gdf[[district_id_col, "geometry"]].to_crs(EQUAL_AREA_CRS).copy()
    dist_geoms = dist_ea.geometry.to_numpy()
    dist_ids_arr = dist_ea[district_id_col].to_numpy()
    dist_areas = shapely.area(dist_geoms)

    # Spatial R-tree query + prepared-geometry fast path for interior cells (exact area without clipping)
    shapely.prepare(dist_geoms)
    tree = shapely.STRtree(cells_ea_geoms)
    d_idx, c_idx = tree.query(dist_geoms, predicate="intersects")
    if len(d_idx) == 0:
        return pd.DataFrame()

    cell_areas = shapely.area(cells_ea_geoms)
    inside_mask = shapely.contains_properly(dist_geoms[d_idx], cells_ea_geoms[c_idx])
    weights = np.empty(len(d_idx), dtype=float)
    weights[inside_mask] = cell_areas[c_idx[inside_mask]]
    boundary_mask = ~inside_mask
    if np.any(boundary_mask):
        inter_geoms = shapely.intersection(
            dist_geoms[d_idx[boundary_mask]],
            cells_ea_geoms[c_idx[boundary_mask]],
        )
        weights[boundary_mask] = shapely.area(inter_geoms)

    pos_mask = weights > 0.0
    d_idx = d_idx[pos_mask]
    c_idx = c_idx[pos_mask]
    weights = weights[pos_mask]

    if len(weights) == 0:
        return pd.DataFrame()

    n_dists = len(dist_ids_arr)
    W = csr_matrix((weights, (d_idx, c_idx)), shape=(n_dists, n_cells))

    da = ds[var_name].sel({lat_name: sub_lats, lon_name: sub_lons})
    times = pd.to_datetime(da[time_name].values).date
    arr = da.transpose(time_name, lat_name, lon_name).values.astype(float)
    n_times = arr.shape[0]
    X_flat = arr.reshape(n_times, n_cells).T  # (n_cells, n_times)
    valid_mask = (~np.isnan(X_flat)).astype(float)
    X_zero = np.nan_to_num(X_flat, nan=0.0)

    numerator = W @ X_zero         # (n_dists, n_times)
    covered_area = W @ valid_mask  # (n_dists, n_times)

    with np.errstate(divide="ignore", invalid="ignore"):
        weighted_mean = np.where(covered_area > 0.0, numerator / covered_area, np.nan)
        coverage_pct = np.where(
            dist_areas[:, None] > 0.0,
            np.minimum(100.0, (covered_area / dist_areas[:, None]) * 100.0),
            0.0,
        )

    repeated_dists = np.repeat(dist_ids_arr.astype(object), n_times)
    tiled_dates = np.tile(np.array(times, dtype=object), n_dists)

    return pd.DataFrame(
        {
            district_id_col: repeated_dists,
            "observation_date": tiled_dates,
            "rainfall_mm": np.round(weighted_mean.ravel(), 4),
            "spatial_coverage_pct": np.round(coverage_pct.ravel(), 2),
        }
    )
