from __future__ import annotations

import numpy as np
import pandas as pd

from backend.ml.configs.ml_config import RF_TARGET_CLASSES

SEASON_CODE_MAP: dict[str, int] = {
    "Winter": 1,
    "Pre-Monsoon": 2,
    "SW Monsoon": 3,
    "Post-Monsoon": 4,
}

ANOMALY_FEATURE_COLS: list[str] = [
    "daily_actual_clean_mm",
    "daily_normal_mm",
    "annual_running_mean_mm",
    "annual_running_std_mm",
    "cumulative_season_mm",
    "rolling_7d_mm",
    "rolling_30d_mm",
    "departure_pct",
    "consecutive_dry_days",
    "month",
    "season_code",
]

DISTRICT_CLUSTER_FEATURE_COLS: list[str] = [
    "mean_annual_rainfall_mm",
    "sw_monsoon_mean_daily_mm",
    "winter_mean_daily_mm",
    "pre_monsoon_mean_daily_mm",
    "post_monsoon_mean_daily_mm",
    "sw_monsoon_share",
    "rainfall_cv",
    "dry_day_ratio",
    "within_period_trend_slope",
    "extreme_departure_freq",
]

PCA_FEATURE_COLS: list[str] = [
    "jan_mean_mm",
    "feb_mean_mm",
    "mar_mean_mm",
    "apr_mean_mm",
    "may_mean_mm",
    "jun_mean_mm",
    "jul_mean_mm",
    "aug_mean_mm",
    "sep_mean_mm",
    "oct_mean_mm",
    "nov_mean_mm",
    "dec_mean_mm",
    "sw_monsoon_mean_daily_mm",
    "winter_mean_daily_mm",
    "post_monsoon_mean_daily_mm",
    "mean_annual_rainfall_mm",
    "period_std_mm",
    "rainfall_cv",
    "mean_departure_pct",
    "std_departure_pct",
    "dry_day_ratio",
]

RF_CLASSIFICATION_FEATURE_COLS: list[str] = [
    "prev_1d_actual_mm",
    "prev_2d_actual_mm",
    "prev_7d_rolling_mm",
    "prev_14d_rolling_mm",
    "prev_30d_rolling_mm",
    "prev_departure_pct",
    "prev_cumulative_season_mm",
    "prev_hist_mean_mm",
    "prev_hist_std_mm",
    "prev_consecutive_dry_days",
    "prev_consecutive_wet_days",
    "daily_normal_mm",
    "month",
    "day_of_year",
    "season_code",
    "centroid_lat",
    "centroid_lon",
    "area_sq_km",
]

XGB_PREDICTION_FEATURE_COLS: list[str] = [
    "lag_1d_mm",
    "lag_2d_mm",
    "rolling_7d_mm",
    "rolling_14d_mm",
    "rolling_30d_mm",
    "rolling_90d_mm",
    "hist_monthly_mean_mm",
    "historical_seasonal_mean_mm",
    "rainfall_variability_cv",
    "consecutive_dry_days",
    "consecutive_wet_days",
    "target_daily_normal_mm",
    "target_month",
    "target_day_of_year",
    "centroid_lat",
    "centroid_lon",
    "area_sq_km",
]


def build_anomaly_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare valid daily observation rows for Isolation Forest anomaly detection."""
    work = df[(~df["is_missing"]) & df["daily_actual_clean_mm"].notna()].copy()
    work["season_code"] = work["season"].map(SEASON_CODE_MAP).fillna(0).astype(int)
    work = work.sort_values(["district_code", "observation_date"]).reset_index(drop=True)
    return work


def build_district_profile_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate one consistent historical feature vector per district across the verified period
    for K-Means clustering and PCA regional pattern discovery.
    """
    work = df[(~df["is_missing"]) & df["daily_actual_clean_mm"].notna()].copy()
    work = work.sort_values(["district_code", "observation_date"])

    rows: list[dict[str, object]] = []
    for d_code, grp in work.groupby("district_code", sort=True):
        actual = grp["daily_actual_clean_mm"].astype(float)
        dep = grp["departure_pct"].astype(float)
        n_days = len(grp)
        if n_days < 10:
            continue

        sw = grp[grp["season"] == "SW Monsoon"]["daily_actual_clean_mm"].astype(float)
        win = grp[grp["season"] == "Winter"]["daily_actual_clean_mm"].astype(float)
        pre = grp[grp["season"] == "Pre-Monsoon"]["daily_actual_clean_mm"].astype(float)
        pm = grp[grp["season"] == "Post-Monsoon"]["daily_actual_clean_mm"].astype(float)

        period_mean = float(actual.mean())
        period_std = float(actual.std(ddof=1)) if n_days > 1 else 0.0
        total_mm = float(actual.sum())
        sw_total = float(sw.sum()) if len(sw) else 0.0
        annual_totals = grp.groupby("year")["daily_actual_clean_mm"].sum()
        mean_annual_mm = float(annual_totals.mean()) if len(annual_totals) else total_mm

        # Within-period linear trend slope (mm/day per day index)
        x_idx = np.arange(n_days, dtype=float)
        x_centered = x_idx - x_idx.mean()
        denom = float(np.sum(x_centered**2))
        slope = float(np.sum(x_centered * (actual.to_numpy() - period_mean)) / denom) if denom > 0 else 0.0

        month_means = grp.groupby("month")["daily_actual_clean_mm"].mean().to_dict()

        month_names = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
        row_rec: dict[str, object] = {
            "district_code": d_code,
            "district_name": grp["district_raw"].iloc[0],
            "state_name": grp["state_norm"].iloc[0],
            "state_code": grp["state_code"].iloc[0],
            "observation_days": int(n_days),
            "period_mean_daily_mm": round(period_mean, 4),
            "mean_annual_rainfall_mm": round(mean_annual_mm, 2),
            "period_std_mm": round(period_std, 4),
            "sw_monsoon_mean_daily_mm": round(float(sw.mean()) if len(sw) else 0.0, 4),
            "winter_mean_daily_mm": round(float(win.mean()) if len(win) else 0.0, 4),
            "pre_monsoon_mean_daily_mm": round(float(pre.mean()) if len(pre) else 0.0, 4),
            "post_monsoon_mean_daily_mm": round(float(pm.mean()) if len(pm) else 0.0, 4),
            "sw_monsoon_share": round(sw_total / total_mm, 4) if total_mm > 0 else 0.0,
            "rainfall_cv": round(period_std / period_mean, 4) if period_mean > 0 else 0.0,
            "dry_day_ratio": round(float((actual < 2.5).mean()), 4),
            "within_period_trend_slope": round(slope, 6),
            "extreme_departure_freq": round(
                float(((dep >= 60.0) | (dep <= -60.0)).fillna(False).mean()), 4
            ),
            "mean_departure_pct": round(float(dep.dropna().mean()) if dep.notna().any() else 0.0, 4),
            "std_departure_pct": round(float(dep.dropna().std(ddof=1)) if dep.notna().sum() > 1 else 0.0, 4),
        }
        for m_idx, m_key in enumerate(month_names, start=1):
            row_rec[f"{m_key}_mean_mm"] = round(float(month_means[m_idx]), 4) if m_idx in month_means else np.nan
        rows.append(row_rec)

    return pd.DataFrame(rows)


def build_classification_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build leakage-free dataset for Random Forest 5-class departure classification
    (LD, D, N, E, LE). Vectorized across districts.
    All observed rainfall features are strictly lagged (<= t-1) so day t's actual rainfall
    never leaks into the predictors.
    """
    work = df.sort_values(["district_code", "observation_date"]).reset_index(drop=True).copy()
    work["obs_dt"] = pd.to_datetime(work["observation_date"])
    work["day_of_year"] = work["obs_dt"].dt.dayofyear
    work["season_code"] = work["season"].map(SEASON_CODE_MAP).fillna(0).astype(int)

    g = work.groupby("district_code", sort=False)
    work["prev_1d_actual_mm"] = g["daily_actual_clean_mm"].shift(1)
    work["prev_2d_actual_mm"] = g["daily_actual_clean_mm"].shift(2)
    work["prev_7d_rolling_mm"] = g["rolling_7d_mm"].shift(1)
    work["prev_14d_rolling_mm"] = g["rolling_14d_mm"].shift(1)
    work["prev_30d_rolling_mm"] = g["rolling_30d_mm"].shift(1)
    work["prev_departure_pct"] = g["departure_pct"].shift(1)
    work["prev_cumulative_season_mm"] = g["cumulative_season_mm"].shift(1)
    work["prev_hist_mean_mm"] = g["annual_running_mean_mm"].shift(1)
    work["prev_hist_std_mm"] = g["annual_running_std_mm"].shift(1)
    work["prev_consecutive_dry_days"] = g["consecutive_dry_days"].shift(1)
    work["prev_consecutive_wet_days"] = g["consecutive_wet_days"].shift(1)

    valid_mask = (
        (~work["is_missing"])
        & work["calculated_daily_category"].isin(RF_TARGET_CLASSES)
        & work["prev_1d_actual_mm"].notna()
    )
    out = work[valid_mask].copy()
    out["target_class"] = out["calculated_daily_category"]
    return out.reset_index(drop=True)


def build_prediction_dataset(df: pd.DataFrame, horizon_days: int = 1) -> pd.DataFrame:
    """
    Build strictly causal time-series forecasting dataset predicting rainfall at (t + horizon_days).
    Vectorized across all districts.
    - horizon_days == 1: next-day district rainfall (daily_actual_clean_mm at t+1)
    - horizon_days == 7: 7-day cumulative district rainfall over [t+1 .. t+7]
    - horizon_days == 30: 30-day cumulative district rainfall over [t+1 .. t+30]
    Verifies contiguous calendar dates so gaps never misalign target horizons!
    """
    if horizon_days not in (1, 7, 30):
        raise ValueError("Supported prediction horizons are 1 day, 7 days, and 30 days.")

    work = df.sort_values(["district_code", "observation_date"]).reset_index(drop=True).copy()
    work["obs_dt"] = pd.to_datetime(work["observation_date"])

    # Vectorized causal monthly running mean up to observation date t
    act_zero = work["daily_actual_clean_mm"].fillna(0.0)
    act_valid = work["daily_actual_clean_mm"].notna().astype(float)
    dm_keys = [work["district_code"], work["year"], work["month"]]
    cnt_m = act_valid.groupby(dm_keys, sort=False).cumsum()
    sum_m = act_zero.groupby(dm_keys, sort=False).cumsum()
    work["hist_monthly_mean_mm"] = np.where(cnt_m >= 1.0, sum_m / cnt_m, np.nan)

    g = work.groupby("district_code", sort=False)
    work["lag_1d_mm"] = work["daily_actual_clean_mm"]
    work["lag_2d_mm"] = g["daily_actual_clean_mm"].shift(1)

    if horizon_days == 1:
        work["target_date"] = g["obs_dt"].shift(-1)
        work["date_diff_ok"] = (work["target_date"] - work["obs_dt"]).dt.days == 1
        work["target_rainfall_mm"] = g["daily_actual_clean_mm"].shift(-1)
        work["target_daily_normal_mm"] = g["daily_normal_mm"].shift(-1)
        work["baseline_persistence_mm"] = work["lag_1d_mm"]
        work["target_season"] = g["season"].shift(-1)
    else:
        work["target_date"] = g["obs_dt"].shift(-horizon_days)
        work["date_diff_ok"] = (work["target_date"] - work["obs_dt"]).dt.days == horizon_days
        # Vectorized forward H-day sum: reverse series per district, rolling sum(H), reverse back & shift(-1)
        rev_act = work["daily_actual_clean_mm"].iloc[::-1]
        fwd_sum = (
            rev_act.groupby(work["district_code"].iloc[::-1], sort=False)
            .rolling(window=horizon_days, min_periods=horizon_days)
            .sum()
            .reset_index(level=0, drop=True)
            .iloc[::-1]
        )
        work["target_rainfall_mm"] = fwd_sum.groupby(work["district_code"], sort=False).shift(-1)

        rev_norm = work["daily_normal_mm"].fillna(0.0).iloc[::-1]
        fwd_norm = (
            rev_norm.groupby(work["district_code"].iloc[::-1], sort=False)
            .rolling(window=horizon_days, min_periods=1)
            .sum()
            .reset_index(level=0, drop=True)
            .iloc[::-1]
        )
        work["target_daily_normal_mm"] = fwd_norm.groupby(work["district_code"], sort=False).shift(-1)
        work["baseline_persistence_mm"] = (
            work["rolling_7d_mm"] if horizon_days == 7 else work["rolling_30d_mm"]
        )
        work["target_season"] = g["season"].shift(-horizon_days)

    work["target_month"] = work["target_date"].dt.month
    work["target_day_of_year"] = work["target_date"].dt.dayofyear
    work["baseline_climatology_mm"] = work["target_daily_normal_mm"]

    valid = (
        work["date_diff_ok"]
        & work["target_rainfall_mm"].notna()
        & work["lag_1d_mm"].notna()
    )
    out = work[valid].sort_values(["target_date", "district_code"]).reset_index(drop=True)
    return out
