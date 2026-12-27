from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from backend.config.settings import PROCESSED_DATA_DIR, RAW_DATA_DIR
from backend.data_pipeline.preprocessing.clean_district_csv import clean_imd_district_dataframe
from backend.data_pipeline.registry import DatasetRegistry, compute_sha256
from backend.data_pipeline.validation.quality_checks import run_quality_checks


def ingest_district_csv(
    csv_path: Path | None = None,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    already_ingested_hashes: set[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """
    Ingest, normalize, clean, and quality-check the IMD district-wise daily CSV.
    Avoids duplicate ingestion via SHA-256 verification unless force=True.
    """
    started_at = datetime.now(timezone.utc)
    registry = DatasetRegistry(raw_dir=raw_dir or RAW_DATA_DIR)
    out_dir = (processed_dir or PROCESSED_DATA_DIR) / "parquet"
    out_dir.mkdir(parents=True, exist_ok=True)

    target_files = [csv_path] if csv_path else registry.discover_files("imd_district_csv")
    if not target_files:
        return {
            "source_key": "imd_district_csv",
            "status": "missing_local_file",
            "message": "No IMD district CSV file found in backend/data/raw/.",
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    file_path = target_files[0]
    if not file_path.exists():
        raise FileNotFoundError(f"IMD district CSV not found: {file_path}")

    file_hash = compute_sha256(file_path)
    file_size = file_path.stat().st_size

    if not force and already_ingested_hashes and file_hash in already_ingested_hashes:
        return {
            "source_key": "imd_district_csv",
            "status": "skipped_duplicate",
            "file_path": str(file_path),
            "file_sha256": file_hash,
            "file_size_bytes": file_size,
            "message": "File hash matches previous completed ingestion; skipped.",
            "started_at": started_at.isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    raw_df = pd.read_csv(file_path, dtype=str)
    clean_df, clean_meta = clean_imd_district_dataframe(raw_df)
    quality_report = run_quality_checks(clean_df, source_key="imd_district_csv", cleaning_metadata=clean_meta)

    parquet_path = out_dir / "imd_district_daily_cleaned.parquet"
    clean_df.to_parquet(parquet_path, index=False)

    completed_at = datetime.now(timezone.utc)
    return {
        "source_key": "imd_district_csv",
        "status": "completed",
        "file_path": str(file_path),
        "file_sha256": file_hash,
        "file_size_bytes": file_size,
        "source_version": f"sha256:{file_hash[:12]}",
        "rows_read": int(len(raw_df)),
        "rows_cleaned": int(len(clean_df)),
        "parquet_path": str(parquet_path),
        "dataframe": clean_df,
        "quality_report": quality_report,
        "started_at": started_at.isoformat(),
        "completed_at": completed_at.isoformat(),
    }
