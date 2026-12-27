from __future__ import annotations

import pandas as pd
from backend.data_pipeline.ingestion.ingest_district_csv import ingest_district_csv
from backend.data_pipeline.preprocessing.clean_district_csv import clean_imd_district_dataframe


def test_clean_irregular_headers_and_typos():
    raw = pd.DataFrame(
        {
            "State": ["CHHATISGARH", "TAMILNADU", "MAHARASHTRA", "MAHARASHTRA", "MAHARASHTRA"],
            "District": ["RAIPUR", "CHENNAI", "PUNE", "PUNE", "PUNE"],
            "Date": ["2026-08-19", "2026-08-19", "2026-08-19", "2026-08-20", "2026-08-21"],
            "Daily Actual": ["0.0", "0.0", "250.5", "-5.0", "1500.0"],
            "Daily Normal": ["10.0", "5.0", "12.0", "10.0", "10.0"],
            "Daily Departure Per": [None, "-100%", "1988%", "-150%", "14900%"],
            "Daily Category": ["ND", "NR", "LE", "LD", "LE"],
            "Weekly \nActual": ["10", "0", "260", "260", "260"],
            "Cumulative Departue Per": ["-10%", "-100%", "50%", "50%", "50%"],
            "Cumulative \nCategory": ["N", "NR", "E", "E", "E"],
            "Monthly Acutual": ["20", "0", "300", "300", "300"],
        }
    )

    clean, meta = clean_imd_district_dataframe(raw)

    assert "weekly_actual_mm" in clean.columns
    assert "cumulative_departure_pct" in clean.columns
    assert "cumulative_category" in clean.columns
    assert "monthly_actual_mm" in clean.columns
    assert set(clean["state_norm"]) == {"CHHATTISGARH", "TAMIL NADU", "MAHARASHTRA"}
    assert meta["canonical_state_count"] == 3

    # Row 0: ND missing observation -> daily_actual_clean_mm is NaN, is_missing=True
    row_nd = clean[clean["district_raw"] == "RAIPUR"].iloc[0]
    assert bool(row_nd["is_missing"]) is True
    assert pd.isna(row_nd["daily_actual_clean_mm"])
    assert row_nd["observation_quality_flag"] == "missing_nd"

    # Row 1: NR recorded zero -> 0.0 mm preserved, is_missing=False
    row_nr = clean[clean["district_raw"] == "CHENNAI"].iloc[0]
    assert bool(row_nr["is_missing"]) is False
    assert row_nr["daily_actual_clean_mm"] == 0.0
    assert row_nr["observation_quality_flag"] == "recorded_zero"

    # Row 2: 250.5 mm extreme valid event -> preserved!
    row_ext = clean[(clean["district_raw"] == "PUNE") & (clean["date_raw"] == "2026-08-19")].iloc[0]
    assert bool(row_ext["is_extreme_valid"]) is True
    assert row_ext["daily_actual_clean_mm"] == 250.5
    assert row_ext["observation_quality_flag"] == "extreme_valid"

    # Rows 3 & 4: negative (-5.0) and impossible (1500.0) -> flagged invalid
    pune_inv = clean[(clean["district_raw"] == "PUNE") & (clean["is_invalid"])]
    assert len(pune_inv) == 2
    assert pune_inv["daily_actual_clean_mm"].isna().all()


def test_csv_ingestion_duplicate_hash_skip(tmp_path):
    csv_file = tmp_path / "rainfall_districtwise_daily_imd_sample.csv"
    csv_file.write_text(
        "State,District,Date,Daily Actual,Daily Normal,Daily Departure Per,Daily Category\n"
        "MAHARASHTRA,PUNE,2026-08-19,12.5,10.0,25%,E\n",
        encoding="utf-8",
    )

    res1 = ingest_district_csv(csv_path=csv_file, processed_dir=tmp_path / "proc")
    assert res1["status"] == "completed"
    assert res1["rows_read"] == 1

    res2 = ingest_district_csv(
        csv_path=csv_file,
        processed_dir=tmp_path / "proc",
        already_ingested_hashes={res1["file_sha256"]},
    )
    assert res2["status"] == "skipped_duplicate"
