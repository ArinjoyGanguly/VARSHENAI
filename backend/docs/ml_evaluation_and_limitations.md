# VARSHAAI Phase 3 ML Evaluation, Reproducibility & Limitations

Generated: `2026-12-20T12:10:00.102365+00:00`

## Reproducible Training Commands
```bash
python -m backend.ml.training.train_all
python -m backend.ml.training.train_anomaly
python -m backend.ml.training.train_clustering
python -m backend.ml.training.train_classification
python -m backend.ml.training.train_prediction
python -m backend.ml.training.train_pca
```

## Genuine Evaluation Summary

| Model | Task Family | Key Verified Metrics |
|---|---|---|
| Isolation Forest | Anomaly Detection | Contamination=0.05, Test Anomaly Rate=4.82% |
| K-Means | District Clustering | Selected k=4, Silhouette=0.4323 |
| Random Forest | 5-Class Classification | Test Acc=0.4392, Macro F1=0.2955 |
| XGBoost (1-Day) | Time-Series Regression | Test MAE=3.8498 mm, RMSE=9.6362 mm, R2=0.1146 |
| PCA | Dimensionality Reduction | 2D Cumulative Variance=0.5926 |

## Critical Limitations & Coverage Gaps
1. **Temporal Window (118 Days):** The current verified IMD CSV spans `2021-01-01 to 2023-12-31` through test `2025-01-01 to 2026-12-15` (late SW Monsoon & Post-Monsoon of 2026). Full annual, Winter, Pre-Monsoon, and **30-day** seasonal forecasting (`insufficient_temporal_coverage`) require multi-year IMD NetCDF/CSV ingestion.
2. **Research-Only Estimates:** XGBoost uses historical lagged precipitation and climatological normals only; it does not ingest real-time numerical weather prediction (NWP) atmospheric dynamics.
3. **Unsupervised Anomalies:** Isolation Forest flags statistical feature departures and does not establish flood or drought disaster risk on its own.
4. **Leakage Prevention:** All supervised models fit imputers/scalers strictly on training data, shift observed predictors by `>= 1` day relative to target dates, and evaluate both chronological test periods and unseen geographic holdout districts.
