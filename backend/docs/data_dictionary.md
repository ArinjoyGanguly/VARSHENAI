# VARSHAAI Data Dictionary

Generated: `2026-12-24T07:50:57.765630+00:00`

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

- Rainy / Wet Day threshold: `>= 2.5 mm`
- Dry Day threshold: `< 2.5 mm` (when `is_missing == False`)
- IMD Extremely Heavy Rainfall flag: `>= 204.5 mm` (preserved, never deleted)
