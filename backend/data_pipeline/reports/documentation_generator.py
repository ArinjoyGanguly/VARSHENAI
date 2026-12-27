from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config.settings import DOCS_DIR, REPORTS_DIR, load_thresholds
from backend.data_pipeline.registry import DatasetRegistry


def generate_all_documentation_and_reports(
    registry: DatasetRegistry,
    quality_report: dict[str, Any] | None = None,
    matching_report: dict[str, Any] | None = None,
    boundary_meta: dict[str, Any] | None = None,
) -> dict[str, str]:
    """
    Generate all required transparency artifacts:
    - Dataset registry JSON (backend/config/dataset_registry.json)
    - Data dictionary (backend/docs/data_dictionary.md)
    - Data acquisition guide (backend/docs/data_acquisition_guide.md)
    - Data processing documentation (backend/docs/data_processing_documentation.md)
    - Missing-value report (backend/data/reports/missing_value_report.json & .md)
    - Geographical matching report (backend/data/reports/geographical_matching_report.json & .md)
    - Spatial coverage report (backend/data/reports/spatial_coverage_report.json)
    """
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    registry_path = registry.write_registry_json()
    thresholds = load_thresholds()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Data Dictionary
    data_dict_path = DOCS_DIR / "data_dictionary.md"
    data_dict_path.write_text(
        f"""# VARSHAAI Data Dictionary

Generated: `{now_iso}`

## Core Database Tables

| Table | Purpose | Primary / Key Columns |
|---|---|---|
| `states` | Canonical Indian States & UTs | `id`, `code`, `name`, `raw_aliases_json` |
| `districts` | Canonical District Directory | `id`, `district_code`, `state_id`, `name`, `centroid_lat`, `centroid_lon`, `area_sq_km`, `has_geometry` |
| `district_boundary_versions` | Boundary matching & lineage audit | `district_id`, `boundary_version`, `source_shape_id`, `matching_status`, `matching_confidence` |
| `rainfall_observations` | Daily district rainfall & source rollups | `district_id`, `dataset_source_id`, `observation_date`, `daily_actual_mm`, `daily_normal_mm`, `daily_departure_pct`, `source_daily_category`, `calculated_daily_category`, `observation_quality_flag`, `is_missing`, `is_extreme_valid` |
| `rainfall_normals` | Normalized daily climatology normals | `district_id`, `dataset_source_id`, `month`, `day`, `daily_normal_mm` |
| `rainfall_features` | Strictly causal engineered features | `observation_id`, `season`, `monsoon_period`, `rolling_7d_mm`, `rolling_14d_mm`, `rolling_30d_mm`, `rolling_90d_mm`, `consecutive_dry_days`, `consecutive_wet_days`, `rainfall_variability_cv` |
| `dataset_sources` | Centralized data source provenance | `source_key`, `name`, `provider`, `resolution`, `availability_status`, `license` |
| `dataset_ingestion_logs` | Immutable file hash & ingestion audit | `dataset_source_id`, `file_path`, `file_sha256`, `status`, `rows_read`, `rows_inserted` |
| `data_quality_reports` | Per-run validation metrics | `dataset_source_id`, `total_rows`, `valid_rows`, `missing_observation_count`, `recorded_zero_count`, `extreme_valid_count` |

## IMD Rainfall Classification Codes (`rainfall_thresholds.json`)

- **LE (Large Excess):** Departure >= +60%
- **E (Excess):** +20% to +59%
- **N (Normal):** -19% to +19%
- **D (Deficient):** -20% to -59%
- **LD (Large Deficient):** -60% to -99%
- **NR (No Rain):** 0.0 mm recorded rainfall (-100% departure when normal > 0)
- **ND (No Data):** Missing station/district observation (distinct from 0.0 mm)

## Wet / Dry Day Thresholds

- Rainy / Wet Day threshold: `>= {thresholds['wet_dry_thresholds_mm']['wet_day_mm']} mm`
- Dry Day threshold: `< {thresholds['wet_dry_thresholds_mm']['dry_day_max_mm']} mm` (when `is_missing == False`)
- IMD Extremely Heavy Rainfall flag: `>= {thresholds['wet_dry_thresholds_mm']['extremely_heavy_rainfall_mm']} mm` (preserved, never deleted)
""",
        encoding="utf-8",
    )

    # 2. Data Acquisition Guide
    acq_guide_path = DOCS_DIR / "data_acquisition_guide.md"
    snapshot = registry.inspect_all()
    lines = [
        "# VARSHAAI Data Acquisition & Source Attribution Guide",
        "",
        f"Generated: `{now_iso}`",
        "",
    ]
    for item in snapshot:
        lines.extend(
            [
                f"## {item['name']} (`{item['source_key']}`)",
                f"- **Provider:** {item['provider']}",
                f"- **Resolution:** {item['resolution']}",
                f"- **Temporal Coverage:** {item['temporal_coverage']}",
                f"- **Official URL:** {item['official_url']}",
                f"- **License:** {item['license']}",
                f"- **Current Status:** `{item['effective_status']}`",
                f"- **Detected Local Files:** {len(item['detected_files'])}",
                f"- **Acquisition Instructions:** {item['acquisition_instructions']}",
                "",
            ]
        )
    acq_guide_path.write_text("\n".join(lines), encoding="utf-8")

    # 3. Data Processing Documentation
    proc_doc_path = DOCS_DIR / "data_processing_documentation.md"
    proc_doc_path.write_text(
        f"""# VARSHAAI Data Processing & Geospatial Methodology

Generated: `{now_iso}`

## 1. Header & Entity Normalization
- Raw IMD CSV files contain multi-line headers (e.g., `"Weekly \\nActual"`) and source misspellings (`"Cumulative Departue Per"`, `"Monthly Acutual"`).
- `clean_district_csv.py` collapses header whitespace/newlines and maps them via `CANONICAL_COLUMN_MAP` while auditing every raw-to-canonical column pair.
- State spelling variants (e.g., `CHHATISGARH` vs `CHHATTISGARH`, `TAMILNADU` vs `TAMIL NADU`, `NCT of DELHI`) are normalized to canonical state codes.

## 2. Missing vs Zero vs Extreme Value Distinction
- Rows with `Daily Category == 'ND'` (and null departure percentage) are marked `is_missing=True` and stored with `daily_actual_mm = NULL`, never treated as verified `0.0 mm` dry days.
- Rows with `Daily Category == 'NR'` and `0.0 mm` are marked `recorded_zero` (`daily_actual_mm = 0.0`).
- Valid extreme events (`>= 204.5 mm/day` up to `1200.0 mm/day`) are preserved (`is_extreme_valid=True`), never stripped as outliers.

## 3. Geospatial Processing & Crosswalk
- District polygons are sourced from geoBoundaries India ADM2 (`EPSG:4326`), validated with Shapely `make_valid`, and enriched with enclosing ADM1 states.
- Gridded datasets (IMD `0.25°` NetCDF and CHIRPS `0.05°`) are aggregated via **exact equal-area polygon intersection** (`EPSG:6933`) weighted by cell-polygon overlap area (`spatial_processor.py`), preserving `spatial_coverage_pct`. Nearest-neighbor assignment is never used.
- Districts created after the 2021 boundary snapshot remain explicitly marked `unmatched` in `district_boundary_versions` rather than being silently mapped to unrelated polygons.

## 4. Causal Feature Engineering & Unit Conversions
- Rolling windows (`7d`, `14d`, `30d`, `90d`), seasonal cumulatives, expanding means/std, and CDD/CWD are strictly causal (`<= t`).
- ERA5-Land `tp` (`m` -> `mm * 1000`) handles both `cumulative_from_00utc` (daily max/step-24) and `incremental_hourly` (daily sum) conventions cleanly.
""",
        encoding="utf-8",
    )

    # 4. Missing-Value & Quality Report
    missing_json_path = REPORTS_DIR / "missing_value_report.json"
    missing_md_path = REPORTS_DIR / "missing_value_report.md"
    if quality_report is not None:
        missing_json_path.write_text(json.dumps(quality_report, indent=2), encoding="utf-8")
        bd = quality_report.get("observation_breakdown", {})
        missing_md_path.write_text(
            f"""# Missing-Value & Data Quality Report (`{quality_report.get('source_key')}`)

- **Total Rows:** {quality_report.get('total_rows')}
- **Valid Rows:** {quality_report.get('valid_rows')}
- **Date Range:** {quality_report.get('date_range', {}).get('min')} to {quality_report.get('date_range', {}).get('max')}
- **Missing Observations (`ND`):** {bd.get('missing_observation_count')}
- **Recorded Zero Rainfall (`NR`):** {bd.get('recorded_zero_count')}
- **Extreme Valid Rainfall Preserved (`>= 204.5 mm`):** {bd.get('extreme_valid_preserved_count')}
- **Invalid Measurements:** {bd.get('invalid_measurement_count')}
- **Duplicate Keys `(district_code, observation_date)`:** {quality_report.get('duplicates', {}).get('district_date_key_duplicates')}
""",
            encoding="utf-8",
        )

    # 5. Geographical Matching & Spatial Coverage Reports
    geo_json_path = REPORTS_DIR / "geographical_matching_report.json"
    geo_md_path = REPORTS_DIR / "geographical_matching_report.md"
    cov_json_path = REPORTS_DIR / "spatial_coverage_report.json"

    if matching_report is not None:
        geo_json_path.write_text(json.dumps(matching_report, indent=2), encoding="utf-8")
        geo_md_path.write_text(
            f"""# Geographical District Matching Report

- **Boundary Version:** {(boundary_meta or {}).get('boundary_version', 'geoBoundaries-IND-ADM2-2021')}
- **Total IMD Districts:** {matching_report.get('total_imd_districts')}
- **Matched Districts:** {matching_report.get('matched_districts')} ({matching_report.get('match_rate_pct')}%)
- **Unmatched Districts (e.g., post-2021 newly created districts):** {matching_report.get('unmatched_districts')}
- **Match Breakdown:** `{json.dumps(matching_report.get('status_breakdown', {}))}`
""",
            encoding="utf-8",
        )

        coverage_payload = {
            "generated_at_utc": now_iso,
            "boundary_metadata": boundary_meta or {},
            "matching_summary": {
                k: v for k, v in matching_report.items() if k != "unmatched_records"
            },
            "gridded_datasets_coverage": {
                "imd_gridded_netcdf": "awaiting_local_nc_files"
                if not registry.discover_files("imd_gridded_netcdf")
                else "available",
                "chirps": "awaiting_local_files" if not registry.discover_files("chirps") else "available",
            },
        }
        cov_json_path.write_text(json.dumps(coverage_payload, indent=2), encoding="utf-8")

    return {
        "dataset_registry_json": str(registry_path),
        "data_dictionary_md": str(data_dict_path),
        "data_acquisition_guide_md": str(acq_guide_path),
        "data_processing_documentation_md": str(proc_doc_path),
        "missing_value_report_json": str(missing_json_path),
        "geographical_matching_report_json": str(geo_json_path),
        "spatial_coverage_report_json": str(cov_json_path),
    }
