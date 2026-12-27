# VARSHA AI — integration notes

## Recommended folder layout in your Antigravity project

```text
data/
  raw/
    imd_district_daily/
    imd_gridded/
    chirps/
    era5_land/
    soilgrids/
  processed/
    district_daily_master.parquet
    district_monthly_features.parquet
    district_climate_features.parquet
  boundaries/
    india_districts.geojson
models/
  rainfall_forecast/
  anomaly_detection/
```

## Suggested canonical district table

Use one row per district per date. Recommended fields:

- `state_name`, `district_name`, `district_code`, `date`
- `imd_actual_rainfall_mm`, `imd_normal_rainfall_mm`, `imd_departure_pct`, `imd_category`
- `chirps_rainfall_mm` (only after pixel-to-district aggregation)
- `era5_precipitation_mm`, `era5_temp_2m_c`, `era5_soil_water` (after aggregation)
- `rain_7d_sum_mm`, `rain_30d_sum_mm`, `rain_90d_sum_mm`
- `dry_days_7d`, `dry_days_30d`, `rainy_days_30d`
- `rainfall_anomaly_zscore`, `season`, `source_quality_flag`

## Model suitability

- Random Forest / XGBoost: district daily or weekly forecasting after assembling multi-year history and lag features.
- Isolation Forest: unusual rainfall/anomaly detection using rainfall, departure, rolling totals and seasonality.
- K-Means: district rainfall-regime clustering using seasonal totals, variability and dry-spell features.
- PCA: optional dimensionality reduction for climate feature exploration.

Do not train a forecasting model on only a few months of data. Split train/test chronologically, not randomly. Keep a district/time holdout for honest evaluation.

## Important processing rules

1. Parse dates consistently as ISO `YYYY-MM-DD`.
2. Standardise district/state names using official LGD district codes where possible; district names change over time.
3. Do not fill missing rainfall with zero. Zero means observed no rain; missing means no observation.
4. Preserve source, units, spatial resolution and time convention for each variable.
5. Convert ERA5 precipitation units carefully (often metres of water equivalent in source products); document conversion.
6. Aggregate raster pixels to district polygons with a documented method (area-weighted mean or sum as scientifically appropriate).
7. Use IMD district observed values as the primary dashboard metric; show CHIRPS/ERA5 as separate estimates or cross-check layers.
