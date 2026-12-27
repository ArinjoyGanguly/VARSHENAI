from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from backend.config.settings import settings
from backend.data_pipeline.aggregation.classification import classify_rainfall_imd

# Explicit mapping from normalized raw header text (whitespace collapsed, lowercased) to canonical names.
# Handles irregular newlines, whitespace, and source typos without losing original mapping.
CANONICAL_COLUMN_MAP: dict[str, str] = {
    "state": "state_raw",
    "district": "district_raw",
    "date": "date_raw",
    "daily actual": "daily_actual_mm",
    "daily normal": "daily_normal_mm",
    "daily departure per": "daily_departure_pct",
    "daily category": "source_daily_category",
    "week date": "week_date_raw",
    "weekly actual": "weekly_actual_mm",
    "weekly normal": "weekly_normal_mm",
    "weekly departure per": "weekly_departure_pct",
    "weekly category": "weekly_category",
    "cumulative date": "cumulative_date_raw",
    "cumulative actual": "cumulative_actual_mm",
    "cumulative normal": "cumulative_normal_mm",
    "cumulative departue per": "cumulative_departure_pct",  # known source typo
    "cumulative departure per": "cumulative_departure_pct",
    "cumulative category": "cumulative_category",
    "monthly date": "monthly_date_raw",
    "monthly acutual": "monthly_actual_mm",  # known source typo
    "monthly actual": "monthly_actual_mm",
    "monthly normal": "monthly_normal_mm",
    "monthly departure per": "monthly_departure_pct",
    "monthly category": "monthly_category",
}

STATE_CANONICAL_ALIASES: dict[str, str] = {
    "CHHATISGARH": "CHHATTISGARH",
    "CHHATTISGARH": "CHHATTISGARH",
    "TAMILNADU": "TAMIL NADU",
    "TAMIL NADU": "TAMIL NADU",
    "NCT OF DELHI": "DELHI",
    "DELHI": "DELHI",
    "ORISSA": "ODISHA",
    "ODISHA": "ODISHA",
    "PONDICHERRY": "PUDUCHERRY",
    "PUDUCHERRY": "PUDUCHERRY",
    "UTTARANCHAL": "UTTARAKHAND",
    "UTTARAKHAND": "UTTARAKHAND",
    "ANDAMAN & NICOBAR": "ANDAMAN & NICOBAR ISLANDS",
    "ANDAMAN & NICOBAR ISLANDS": "ANDAMAN & NICOBAR ISLANDS",
    "ANDAMAN AND NICOBAR": "ANDAMAN & NICOBAR ISLANDS",
    "JAMMU AND KASHMIR": "JAMMU & KASHMIR",
    "JAMMU & KASHMIR": "JAMMU & KASHMIR",
    "DADRA & NAGAR HAVELI": "DADRA & NAGAR HAVELI",
    "DAMAN & DIU": "DAMAN & DIU",
}


def normalize_header_token(raw_col: str) -> str:
    return re.sub(r"\s+", " ", str(raw_col).replace("\r", " ").replace("\n", " ")).strip().lower()


def normalize_state_name(raw_state: str) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw_state)).strip().upper()
    return STATE_CANONICAL_ALIASES.get(cleaned, cleaned)


def normalize_district_name(raw_district: str) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw_district)).strip().upper()
    return cleaned


def make_canonical_code(state_norm: str, district_norm: str | None = None) -> str:
    def _slug(val: str) -> str:
        s = val.lower().replace("&", "and")
        s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
        return s

    if district_norm is None:
        return _slug(state_norm)
    return f"{_slug(state_norm)}__{_slug(district_norm)}"


def parse_percentage_series(series: pd.Series) -> pd.Series:
    cleaned = (
        series.astype(str)
        .str.strip()
        .str.replace("%", "", regex=False)
        .replace({"nan": np.nan, "None": np.nan, "": np.nan, "NA": np.nan})
    )
    return pd.to_numeric(cleaned, errors="coerce")


def clean_imd_district_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Normalize headers, parse types, distinguish missing vs recorded zero vs extreme valid values,
    and preserve original source values alongside cleaned representations.
    """
    original_columns = list(raw_df.columns)
    column_mapping_audit: list[dict[str, str]] = []
    rename_map: dict[str, str] = {}

    for col in original_columns:
        token = normalize_header_token(col)
        target = CANONICAL_COLUMN_MAP.get(token, token.replace(" ", "_"))
        rename_map[col] = target
        column_mapping_audit.append({"raw_column": col, "normalized_token": token, "canonical_column": target})

    df = raw_df.rename(columns=rename_map).copy()

    # Trim embedded \r / \n from string fields
    for str_col in ("state_raw", "district_raw", "date_raw", "source_daily_category",
                    "weekly_category", "cumulative_category", "monthly_category",
                    "week_date_raw", "cumulative_date_raw", "monthly_date_raw"):
        if str_col in df.columns:
            df[str_col] = (
                df[str_col]
                .astype(str)
                .str.replace("\r", "", regex=False)
                .str.replace("\n", " ", regex=False)
                .str.strip()
            )

    df["state_norm"] = df["state_raw"].map(normalize_state_name)
    df["state_code"] = df["state_norm"].map(lambda s: make_canonical_code(s))
    df["district_norm"] = df["district_raw"].map(normalize_district_name)
    df["district_code"] = [
        make_canonical_code(s, d) for s, d in zip(df["state_norm"], df["district_norm"])
    ]

    df["observation_date"] = pd.to_datetime(df["date_raw"], format="%Y-%m-%d", errors="coerce").dt.date

    # Preserve original numeric raw strings and convert cleanly
    numeric_cols = [
        "daily_actual_mm",
        "daily_normal_mm",
        "weekly_actual_mm",
        "weekly_normal_mm",
        "cumulative_actual_mm",
        "cumulative_normal_mm",
        "monthly_actual_mm",
        "monthly_normal_mm",
    ]
    numeric_failures: dict[str, int] = {}
    for col in numeric_cols:
        if col in df.columns:
            df[f"{col}_raw"] = df[col]
            converted = pd.to_numeric(df[col], errors="coerce")
            numeric_failures[col] = int(converted.isna().sum() - df[col].isna().sum())
            df[col] = converted

    for pct_col in (
        "daily_departure_pct",
        "weekly_departure_pct",
        "cumulative_departure_pct",
        "monthly_departure_pct",
    ):
        if pct_col in df.columns:
            df[pct_col] = parse_percentage_series(df[pct_col])

    # Clean source categories
    for cat_col in ("source_daily_category", "weekly_category", "cumulative_category", "monthly_category"):
        if cat_col in df.columns:
            df[cat_col] = df[cat_col].str.upper()

    # Distinguish: missing observations (ND) vs recorded zero (NR / 0.0) vs invalid vs valid extreme
    raw_actual = df["daily_actual_mm"]
    source_cat = df["source_daily_category"]

    is_invalid_neg = raw_actual < 0.0
    is_invalid_high = raw_actual > settings.physically_plausible_daily_max_mm
    is_invalid_nan = raw_actual.isna() & (source_cat != "ND")
    is_invalid = is_invalid_neg | is_invalid_high | is_invalid_nan

    # In IMD district CSV, category 'ND' (No Data) records 0.0 in Daily Actual with NaN Daily Departure Per
    is_missing_nd = (source_cat == "ND") | raw_actual.isna()
    is_recorded_zero = (~is_missing_nd) & (~is_invalid) & (raw_actual == 0.0)
    is_extreme_valid = (~is_missing_nd) & (~is_invalid) & (raw_actual >= 204.5)

    df["is_missing"] = is_missing_nd
    df["is_extreme_valid"] = is_extreme_valid
    df["is_invalid"] = is_invalid

    df["observation_quality_flag"] = np.select(
        [is_invalid, is_missing_nd, is_recorded_zero, is_extreme_valid],
        ["invalid", "missing_nd", "recorded_zero", "extreme_valid"],
        default="valid",
    )

    # Separate cleaned daily_actual_mm (Null for missing ND or invalid; preserved for 0.0 and valid extremes!)
    df["daily_actual_clean_mm"] = np.where(is_missing_nd | is_invalid, np.nan, raw_actual)

    # Independently calculate daily category without overwriting source_daily_category
    df["calculated_daily_category"] = [
        classify_rainfall_imd(
            None if pd.isna(act) else float(act),
            None if pd.isna(norm) else float(norm),
            is_missing=bool(miss or inv),
        )
        for act, norm, miss, inv in zip(
            df["daily_actual_clean_mm"],
            df["daily_normal_mm"],
            df["is_missing"],
            df["is_invalid"],
        )
    ]

    # Sort chronologically per district
    df = df.sort_values(["state_code", "district_code", "observation_date"]).reset_index(drop=True)

    metadata = {
        "column_mapping_audit": column_mapping_audit,
        "numeric_conversion_failures": numeric_failures,
        "raw_state_count": int(df["state_raw"].nunique()),
        "canonical_state_count": int(df["state_code"].nunique()),
        "district_count": int(df["district_code"].nunique()),
    }
    return df, metadata
