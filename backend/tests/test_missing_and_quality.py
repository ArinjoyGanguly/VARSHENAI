from __future__ import annotations

import pandas as pd

from backend.data_pipeline.aggregation.feature_engineering import engineer_district_features
from backend.data_pipeline.preprocessing.clean_district_csv import clean_imd_district_dataframe
from backend.data_pipeline.validation.quality_checks import run_quality_checks


def test_causal_features_and_missing_value_isolation():
    raw = pd.DataFrame(
        {
            "State": ["MAHARASHTRA"] * 5,
            "District": ["PUNE"] * 5,
            "Date": ["2026-08-01", "2026-08-02", "2026-08-03", "2026-08-04", "2026-08-05"],
            "Daily Actual": ["10.0", "0.0", "0.0", "0.0", "25.0"],
            "Daily Normal": ["10.0", "10.0", "10.0", "10.0", "10.0"],
            "Daily Departure Per": ["0%", "-100%", None, "-100%", "150%"],
            "Daily Category": ["N", "NR", "ND", "NR", "LE"],
        }
    )

    clean, meta = clean_imd_district_dataframe(raw)
    report = run_quality_checks(clean, "imd_district_csv", meta)

    assert report["observation_breakdown"]["missing_observation_count"] == 1
    assert report["observation_breakdown"]["recorded_zero_count"] == 2
    assert report["duplicates"]["district_date_key_duplicates"] == 0

    feat = engineer_district_features(clean, wet_day_threshold_mm=2.5, dry_day_threshold_mm=2.5)
    # Day 1 (10.0 mm): rolling_7d = 10.0 (does NOT include future days!), CWD = 1, CDD = 0
    assert feat.iloc[0]["rolling_7d_mm"] == 10.0
    assert feat.iloc[0]["consecutive_wet_days"] == 1
    # Day 2 (0.0 NR): CDD = 1
    assert feat.iloc[1]["consecutive_dry_days"] == 1
    # Day 3 (ND missing): streak resets rather than falsely incrementing CDD
    assert feat.iloc[2]["consecutive_dry_days"] == 0
    # Day 4 (0.0 NR): CDD = 1
    assert feat.iloc[3]["consecutive_dry_days"] == 1
    # Day 5 (25.0 LE): CWD = 1, rolling_7d = 10 + 0 + 0 + 25 = 35.0
    assert feat.iloc[4]["consecutive_wet_days"] == 1
    assert feat.iloc[4]["rolling_7d_mm"] == 35.0
