from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from backend.ml.configs.ml_config import (
    PARQUET_CROSSWALK_PATH,
    PARQUET_FEATURES_PATH,
    SPLIT_CONFIG,
)


def compute_file_version(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            h.update(chunk)
    return f"sha256:{h.hexdigest()[:12]}"


def load_verified_feature_dataset(
    features_path: Path | None = None,
    crosswalk_path: Path | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Load the processed Phase 2 Parquet feature dataset and merge geographic metadata
    (centroids, area) from district_crosswalk.parquet without fabricating missing geometry.
    """
    f_path = features_path or PARQUET_FEATURES_PATH
    c_path = crosswalk_path or PARQUET_CROSSWALK_PATH

    if not f_path.exists():
        raise FileNotFoundError(
            f"Processed feature dataset not found at {f_path}. Run Phase 2 pipeline first."
        )

    df = pd.read_parquet(f_path)
    df["observation_date"] = pd.to_datetime(df["observation_date"])
    df = df.sort_values(["district_code", "observation_date"]).reset_index(drop=True)

    if c_path.exists():
        cw = pd.read_parquet(c_path)[
            ["district_code", "centroid_lat", "centroid_lon", "area_sq_km"]
        ].drop_duplicates(subset=["district_code"])
        df = df.merge(cw, on="district_code", how="left")
    else:
        df["centroid_lat"] = np.nan
        df["centroid_lon"] = np.nan
        df["area_sq_km"] = np.nan

    meta = {
        "dataset_path": str(f_path),
        "dataset_version": compute_file_version(f_path),
        "total_rows": int(len(df)),
        "district_count": int(df["district_code"].nunique()),
        "date_min": str(df["observation_date"].min().date()),
        "date_max": str(df["observation_date"].max().date()),
        "unique_dates": int(df["observation_date"].nunique()),
    }
    return df, meta


def chronological_split(
    df: pd.DataFrame,
    date_col: str = "observation_date",
    train_end_date: str | None = None,
    val_end_date: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Split strictly by time order: train <= train_end < val <= val_end < test.
    Automatically selects multi-year split (<=2023 / 2024 / >=2025) when multi-year
    data is present, or short-window fallback otherwise.
    """
    dates = pd.to_datetime(df[date_col])
    if train_end_date and val_end_date:
        t_end = pd.Timestamp(train_end_date)
        v_end = pd.Timestamp(val_end_date)
    elif len(dates) > 0 and dates.min() <= pd.Timestamp("2023-12-31") and dates.max() >= pd.Timestamp("2025-01-01"):
        t_end = pd.Timestamp(SPLIT_CONFIG.train_end_date)
        v_end = pd.Timestamp(SPLIT_CONFIG.val_end_date)
    else:
        t_end = pd.Timestamp(SPLIT_CONFIG.short_window_train_end_date)
        v_end = pd.Timestamp(SPLIT_CONFIG.short_window_val_end_date)

    train_df = df[dates <= t_end].copy()
    val_df = df[(dates > t_end) & (dates <= v_end)].copy()
    test_df = df[dates > v_end].copy()
    return train_df, val_df, test_df


def geographic_holdout_split(
    df: pd.DataFrame,
    holdout_frac: float = SPLIT_CONFIG.geographic_holdout_frac,
    random_state: int = SPLIT_CONFIG.random_state,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hold out an unseen subset of districts to evaluate spatial generalization."""
    districts = sorted(df["district_code"].unique())
    rng = np.random.default_rng(random_state)
    n_holdout = max(1, int(round(len(districts) * holdout_frac)))
    holdout_set = set(rng.choice(districts, size=n_holdout, replace=False))
    in_sample = df[~df["district_code"].isin(holdout_set)].copy()
    unseen_districts = df[df["district_code"].isin(holdout_set)].copy()
    return in_sample, unseen_districts
