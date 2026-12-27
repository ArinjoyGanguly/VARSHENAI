# VARSHAAI Data Processing & Geospatial Methodology

Generated: `2026-12-24T07:50:57.765630+00:00`

## 1. Header & Entity Normalization
- Raw IMD CSV files contain multi-line headers (e.g., `"Weekly \nActual"`) and source misspellings (`"Cumulative Departue Per"`, `"Monthly Acutual"`).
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
