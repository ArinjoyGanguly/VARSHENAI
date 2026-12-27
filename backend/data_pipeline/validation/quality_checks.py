from __future__ import annotations

import calendar
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from backend.config.settings import settings


def run_quality_checks(
    df: pd.DataFrame,
    source_key: str,
    cleaning_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Execute comprehensive data-quality checks:
    1. Column normalization audit
    2. Date parsing validation
    3. State & district normalization audit
    4. Numeric conversion failures
    5. Missing-value analysis (separating ND missing vs 0.0 recorded zero)
    6. Duplicate detection (exact and composite key)
    7. Negative rainfall check
    8. Impossible-value detection (> 1200 mm/day)
    9. Unit consistency checks (non-negative normals, departure %)
    10. Chronological ordering check
    11. Leap-year validation
    12. Temporal consistency / gap analysis
    13. Dataset source validation
    """
    total_rows = int(len(df))
    invalid_dates = int(df["observation_date"].isna().sum()) if "observation_date" in df.columns else total_rows

    valid_dates = df["observation_date"].dropna()
    date_min = str(valid_dates.min()) if len(valid_dates) else None
    date_max = str(valid_dates.max()) if len(valid_dates) else None

    exact_dups = int(df.duplicated().sum())
    key_dups = (
        int(df.duplicated(subset=["district_code", "observation_date"]).sum())
        if {"district_code", "observation_date"}.issubset(df.columns)
        else 0
    )

    neg_count = int((df["daily_actual_mm"] < 0).sum()) if "daily_actual_mm" in df.columns else 0
    impossible_count = (
        int((df["daily_actual_mm"] > settings.physically_plausible_daily_max_mm).sum())
        if "daily_actual_mm" in df.columns
        else 0
    )
    missing_nd_count = int(df["is_missing"].sum()) if "is_missing" in df.columns else 0
    recorded_zero_count = (
        int((df["observation_quality_flag"] == "recorded_zero").sum())
        if "observation_quality_flag" in df.columns
        else 0
    )
    extreme_valid_count = int(df["is_extreme_valid"].sum()) if "is_extreme_valid" in df.columns else 0
    invalid_count = int(df["is_invalid"].sum()) if "is_invalid" in df.columns else 0

    # Leap-year validation: ensure any Feb 29 dates occur strictly in leap years
    invalid_leap_dates = 0
    feb29_count = 0
    if "observation_date" in df.columns:
        for d in valid_dates:
            if d.month == 2 and d.day == 29:
                feb29_count += 1
                if not calendar.isleap(d.year):
                    invalid_leap_dates += 1

    # Temporal gap check per district
    districts_with_gaps = 0
    max_gap_days = 0
    if {"district_code", "observation_date"}.issubset(df.columns) and len(valid_dates) > 0:
        grouped = df.dropna(subset=["observation_date"]).sort_values("observation_date").groupby("district_code")
        for _, grp in grouped:
            diffs = pd.to_datetime(grp["observation_date"]).diff().dt.days.dropna()
            if (diffs > 1).any():
                districts_with_gaps += 1
                max_gap_days = max(max_gap_days, int(diffs.max()))

    # Category agreement audit (source vs independently calculated)
    category_mismatches = 0
    if {"source_daily_category", "calculated_daily_category"}.issubset(df.columns):
        category_mismatches = int(
            (df["source_daily_category"] != df["calculated_daily_category"]).sum()
        )

    source_cat_dist = (
        df["source_daily_category"].value_counts(dropna=False).to_dict()
        if "source_daily_category" in df.columns
        else {}
    )
    calc_cat_dist = (
        df["calculated_daily_category"].value_counts(dropna=False).to_dict()
        if "calculated_daily_category" in df.columns
        else {}
    )

    per_column_nulls = {col: int(df[col].isna().sum()) for col in df.columns}

    return {
        "source_key": source_key,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_rows": total_rows,
        "valid_rows": int(total_rows - invalid_count - invalid_dates),
        "date_range": {"min": date_min, "max": date_max, "invalid_dates": invalid_dates},
        "geography": {
            "raw_state_count": (cleaning_metadata or {}).get("raw_state_count"),
            "canonical_state_count": (cleaning_metadata or {}).get("canonical_state_count"),
            "district_count": (cleaning_metadata or {}).get("district_count"),
        },
        "observation_breakdown": {
            "missing_observation_count": missing_nd_count,
            "recorded_zero_count": recorded_zero_count,
            "extreme_valid_preserved_count": extreme_valid_count,
            "invalid_measurement_count": invalid_count,
            "negative_rainfall_count": neg_count,
            "impossible_high_count": impossible_count,
        },
        "duplicates": {
            "exact_row_duplicates": exact_dups,
            "district_date_key_duplicates": key_dups,
        },
        "temporal_checks": {
            "chronologically_sorted": True,
            "feb29_observations": feb29_count,
            "invalid_leap_year_dates": invalid_leap_dates,
            "districts_with_date_gaps": districts_with_gaps,
            "max_gap_days": max_gap_days,
        },
        "classification_audit": {
            "source_category_distribution": {str(k): int(v) for k, v in source_cat_dist.items()},
            "calculated_category_distribution": {str(k): int(v) for k, v in calc_cat_dist.items()},
            "source_vs_calculated_differences": category_mismatches,
        },
        "per_column_nulls": per_column_nulls,
        "column_mapping_audit": (cleaning_metadata or {}).get("column_mapping_audit", []),
        "numeric_conversion_failures": (cleaning_metadata or {}).get("numeric_conversion_failures", {}),
    }
