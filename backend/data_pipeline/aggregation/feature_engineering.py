from __future__ import annotations

import numpy as np
import pandas as pd

from backend.config.settings import settings
from backend.data_pipeline.aggregation.classification import compute_departure_pct


def map_imd_season(month: int) -> str:
    """Official IMD meteorological seasons."""
    if month in (1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Pre-Monsoon"
    if month in (6, 7, 8, 9):
        return "SW Monsoon"
    return "Post-Monsoon"


def map_monsoon_period(month: int) -> str:
    if month in (6, 7, 8, 9):
        return "JJAS"
    if month in (10, 11, 12):
        return "OND"
    return "Non-Monsoon"


def engineer_district_features(
    df: pd.DataFrame,
    wet_day_threshold_mm: float | None = None,
    dry_day_threshold_mm: float | None = None,
) -> pd.DataFrame:
    """
    Compute strictly causal rainfall features per district sorted chronologically.
    Uses ONLY observations up to and including the observation date `t` (no future leakage).
    Vectorized across all districts for high throughput on multi-year datasets.
    """
    wet_thresh = wet_day_threshold_mm if wet_day_threshold_mm is not None else settings.wet_day_threshold_mm
    dry_thresh = dry_day_threshold_mm if dry_day_threshold_mm is not None else settings.dry_day_threshold_mm

    work = df.sort_values(["district_code", "observation_date"]).reset_index(drop=True).copy()
    dt = pd.to_datetime(work["observation_date"])
    work["day_of_month"] = dt.dt.day
    work["month"] = dt.dt.month
    work["year"] = dt.dt.year
    work["season"] = work["month"].map(map_imd_season)
    work["monsoon_period"] = work["month"].map(map_monsoon_period)

    actual = work["daily_actual_clean_mm"].astype(float)
    normal = work["daily_normal_mm"].astype(float)

    # Vectorized causal rolling sums per district
    d_grp = actual.groupby(work["district_code"], sort=False)
    work["rolling_7d_mm"] = d_grp.rolling(window=7, min_periods=1).sum().reset_index(level=0, drop=True).round(3)
    work["rolling_14d_mm"] = d_grp.rolling(window=14, min_periods=1).sum().reset_index(level=0, drop=True).round(3)
    work["rolling_30d_mm"] = d_grp.rolling(window=30, min_periods=1).sum().reset_index(level=0, drop=True).round(3)
    work["rolling_90d_mm"] = d_grp.rolling(window=90, min_periods=1).sum().reset_index(level=0, drop=True).round(3)

    # Vectorized causal seasonal cumulative rainfall within (district, year, season)
    actual_zero = actual.fillna(0.0)
    work["cumulative_season_mm"] = (
        actual_zero.groupby([work["district_code"], work["year"], work["season"]], sort=False)
        .cumsum()
        .round(3)
    )

    # Vectorized causal expanding mean & std using cumsum / cumcount (100x faster than expanding().apply)
    valid_flag = actual.notna().astype(float)
    dy_grp_keys = [work["district_code"], work["year"]]
    dys_grp_keys = [work["district_code"], work["year"], work["season"]]

    cnt_yr = valid_flag.groupby(dy_grp_keys, sort=False).cumsum()
    sum_yr = actual_zero.groupby(dy_grp_keys, sort=False).cumsum()
    sumsq_yr = (actual_zero ** 2).groupby(dy_grp_keys, sort=False).cumsum()

    mean_yr = np.where(cnt_yr >= 1.0, sum_yr / cnt_yr, np.nan)
    var_yr = np.where(
        cnt_yr >= 2.0,
        np.maximum(0.0, (sumsq_yr - (sum_yr ** 2) / np.where(cnt_yr > 0, cnt_yr, 1.0)) / np.where(cnt_yr > 1, cnt_yr - 1.0, 1.0)),
        np.nan,
    )
    work["annual_running_mean_mm"] = np.round(mean_yr, 4)
    work["annual_running_std_mm"] = np.round(np.sqrt(var_yr), 4)

    cnt_ys = valid_flag.groupby(dys_grp_keys, sort=False).cumsum()
    sum_ys = actual_zero.groupby(dys_grp_keys, sort=False).cumsum()
    work["historical_seasonal_mean_mm"] = np.round(np.where(cnt_ys >= 1.0, sum_ys / cnt_ys, np.nan), 4)

    work["rainfall_variability_cv"] = np.where(
        (work["annual_running_mean_mm"] > 0.0) & work["annual_running_std_mm"].notna(),
        (work["annual_running_std_mm"] / work["annual_running_mean_mm"]).round(4),
        np.nan,
    )

    work["departure_pct"] = [
        compute_departure_pct(None if np.isnan(a) else float(a), None if np.isnan(n) else float(n))
        for a, n in zip(actual.to_numpy(), normal.to_numpy())
    ]

    # Single-pass O(N) causal consecutive dry/wet days across district boundaries
    d_codes = work["district_code"].to_numpy()
    act_arr = actual.to_numpy()
    miss_arr = work["is_missing"].to_numpy(dtype=bool)
    n_rows = len(work)
    cdd_out = np.zeros(n_rows, dtype=np.int32)
    cwd_out = np.zeros(n_rows, dtype=np.int32)

    cur_cdd = 0
    cur_cwd = 0
    prev_d = None
    for i in range(n_rows):
        d = d_codes[i]
        if d != prev_d:
            cur_cdd = 0
            cur_cwd = 0
            prev_d = d
        val = act_arr[i]
        if miss_arr[i] or np.isnan(val):
            cur_cdd = 0
            cur_cwd = 0
        elif val >= wet_thresh:
            cur_cwd += 1
            cur_cdd = 0
        elif val < dry_thresh:
            cur_cdd += 1
            cur_cwd = 0
        else:
            cur_cdd = 0
            cur_cwd = 0
        cdd_out[i] = cur_cdd
        cwd_out[i] = cur_cwd

    work["consecutive_dry_days"] = cdd_out
    work["consecutive_wet_days"] = cwd_out

    # Monthly & seasonal anomalies (causal to observation date t)
    if "monthly_actual_mm" in work.columns and "monthly_normal_mm" in work.columns and work["monthly_actual_mm"].notna().any():
        work["monthly_anomaly_mm"] = (work["monthly_actual_mm"] - work["monthly_normal_mm"]).round(3)
    else:
        m_act = actual_zero.groupby([work["district_code"], work["year"], work["month"]], sort=False).cumsum()
        m_norm = normal.fillna(0.0).groupby([work["district_code"], work["year"], work["month"]], sort=False).cumsum()
        work["monthly_anomaly_mm"] = (m_act - m_norm).round(3)

    if "cumulative_actual_mm" in work.columns and "cumulative_normal_mm" in work.columns and work["cumulative_actual_mm"].notna().any():
        work["seasonal_anomaly_mm"] = (work["cumulative_actual_mm"] - work["cumulative_normal_mm"]).round(3)
    else:
        s_norm = normal.fillna(0.0).groupby(dys_grp_keys, sort=False).cumsum()
        work["seasonal_anomaly_mm"] = (work["cumulative_season_mm"] - s_norm).round(3)

    return work
