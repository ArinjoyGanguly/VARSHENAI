from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from backend.config.settings import PROCESSED_DATA_DIR, RAW_DATA_DIR
from backend.data_pipeline.geospatial.spatial_processor import (
    build_district_crosswalk,
    export_geospatial_outputs,
    load_and_enrich_boundaries,
)
from backend.data_pipeline.registry import DatasetRegistry, compute_sha256


def ingest_boundaries(
    imd_districts_df: pd.DataFrame | None = None,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Load geoBoundaries India ADM2 & ADM1 polygons, repair invalid geometries,
    construct district crosswalk against IMD districts, and export GeoJSON + Parquet lookups.
    """
    started_at = datetime.now(timezone.utc)
    base_raw = raw_dir or RAW_DATA_DIR
    registry = DatasetRegistry(raw_dir=base_raw)
    files = registry.discover_files("geoboundaries_ind_adm2")

    if not files:
        return {
            "source_key": "geoboundaries_ind_adm2",
            "status": "manual_required",
            "message": (
                "No India ADM2 boundary GeoJSON found in backend/data/raw/boundaries/. "
                "Acquire from https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/."
            ),
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    adm2_file = files[0]
    adm1_file = adm2_file.parent / "geoBoundaries-IND-ADM1_simplified.geojson"
    meta_file = adm2_file.parent / "geoboundaries_ind_adm2_meta.json"

    file_hash = compute_sha256(adm2_file)
    file_size = adm2_file.stat().st_size
    source_meta: dict[str, Any] = {}
    if meta_file.exists():
        with meta_file.open("r", encoding="utf-8") as fh:
            source_meta = json.load(fh)

    adm2_gdf, geom_meta = load_and_enrich_boundaries(
        adm2_path=adm2_file,
        adm1_path=adm1_file if adm1_file.exists() else None,
    )

    if imd_districts_df is None or imd_districts_df.empty:
        # Derive standalone district lookup directly from geoBoundaries if CSV isn't passed
        imd_districts_df = pd.DataFrame(
            {
                "state_code": adm2_gdf["adm1_state_norm"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True),
                "state_norm": adm2_gdf["adm1_state_norm"],
                "district_code": (
                    adm2_gdf["adm1_state_norm"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True)
                    + "__"
                    + adm2_gdf["adm2_name_clean"].str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True)
                ),
                "district_raw": adm2_gdf["shapeName"],
            }
        ).drop_duplicates(subset=["district_code"])

    crosswalk_df, matching_report = build_district_crosswalk(imd_districts_df, adm2_gdf)
    outputs = export_geospatial_outputs(
        adm2_gdf,
        crosswalk_df,
        output_dir=processed_dir or PROCESSED_DATA_DIR,
    )
    enriched_gdf = outputs.pop("enriched_gdf", adm2_gdf)

    return {
        "source_key": "geoboundaries_ind_adm2",
        "status": "completed",
        "file_path": str(adm2_file),
        "file_sha256": file_hash,
        "file_size_bytes": file_size,
        "source_version": source_meta.get("boundaryID", geom_meta["boundary_version"]),
        "boundary_metadata": {**source_meta, **geom_meta},
        "matching_report": matching_report,
        "crosswalk_df": crosswalk_df,
        "boundaries_gdf": enriched_gdf,
        "outputs": outputs,
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
