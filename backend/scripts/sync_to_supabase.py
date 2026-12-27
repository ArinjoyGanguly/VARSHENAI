"""Sync remaining 2021-2025 monthly and 2026 daily rainfall rows from local SQLite
directly into Supabase Postgres using PostgREST with a Supabase secret/service_role key.

Usage:
  set SUPABASE_SERVICE_ROLE_KEY=<your_secret_or_service_role_key>
  python -m backend.scripts.sync_to_supabase
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

SUPABASE_URL = os.getenv("SUPABASE_URL", "https://fvkyejnpscjzbkcgdnpg.supabase.co").rstrip("/")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
DB_PATH = Path(__file__).resolve().parents[1] / "data" / "varshaai.db"


def postgrest_upsert(table: str, rows: list[dict], on_conflict: str) -> None:
    url = f"{SUPABASE_URL}/rest/v1/{table}?on_conflict={on_conflict}"
    data = json.dumps(rows, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "apikey": SERVICE_KEY,
            "Authorization": f"Bearer {SERVICE_KEY}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status not in (200, 201, 204):
                raise RuntimeError(f"Unexpected status {resp.status} for {table}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"HTTP {exc.code} on {table}: {body}") from exc


def main() -> int:
    if not SERVICE_KEY:
        print(
            "Error: Set SUPABASE_SERVICE_ROLE_KEY in your environment first.\n"
            "You can copy the secret / service_role key from Supabase Dashboard -> Project Settings -> API.",
            file=sys.stderr,
        )
        return 1

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 1. Monthly 2021-2025 summary (~40,140 rows)
    monthly_rows = cur.execute(
        """
        SELECT
            district_id,
            substr(observation_date, 1, 7) || '-01' AS month_start,
            ROUND(SUM(daily_actual_mm), 2),
            ROUND(SUM(daily_normal_mm), 2),
            COUNT(*),
            SUM(CASE WHEN daily_actual_mm >= 2.5 THEN 1 ELSE 0 END),
            SUM(CASE WHEN daily_actual_mm >= 64.5 THEN 1 ELSE 0 END),
            ROUND(MAX(daily_actual_mm), 2)
        FROM rainfall_observations
        WHERE is_missing = 0 AND observation_date < '2026-01-01'
        GROUP BY district_id, substr(observation_date, 1, 7)
        ORDER BY month_start, district_id
        """
    ).fetchall()

    print(f"Uploading {len(monthly_rows)} monthly rows to Supabase...")
    for i in range(0, len(monthly_rows), 1000):
        batch = [
            {
                "district_id": int(did),
                "month_start": ms,
                "observed_mm": float(obs or 0.0),
                "normal_mm": float(norm) if norm is not None else None,
                "obs_days": int(cnt),
                "rainy_days": int(r_days),
                "heavy_rain_days": int(h_days),
                "peak_daily_mm": float(pk) if pk is not None else None,
            }
            for did, ms, obs, norm, cnt, r_days, h_days, pk in monthly_rows[i : i + 1000]
        ]
        postgrest_upsert("district_monthly_rainfall", batch, "district_id,month_start")
        print(f"  monthly {min(i + 1000, len(monthly_rows))}/{len(monthly_rows)}")

    # 2. Daily 2026 rows + features (~85,838 rows)
    daily_rows = cur.execute(
        """
        SELECT
            ro.district_id,
            ro.observation_date,
            ro.daily_actual_mm,
            ro.daily_normal_mm,
            ro.daily_departure_pct,
            COALESCE(ro.calculated_daily_category, ro.source_daily_category),
            ro.weekly_actual_mm,
            ro.weekly_normal_mm,
            ro.weekly_category,
            ro.monthly_actual_mm,
            ro.monthly_normal_mm,
            ro.monthly_category,
            rf.rolling_7d_mm,
            rf.rolling_14d_mm,
            rf.rolling_30d_mm,
            rf.rolling_90d_mm,
            COALESCE(rf.consecutive_dry_days, 0),
            COALESCE(rf.consecutive_wet_days, 0),
            rf.rainfall_variability_cv,
            rf.season
        FROM rainfall_observations ro
        LEFT JOIN rainfall_features rf ON rf.observation_id = ro.id
        WHERE ro.is_missing = 0 AND ro.observation_date >= '2026-01-01'
        ORDER BY ro.observation_date, ro.district_id
        """
    ).fetchall()

    print(f"Uploading {len(daily_rows)} 2026 daily rows to Supabase...")
    for i in range(0, len(daily_rows), 1000):
        batch = [
            {
                "district_id": int(r[0]),
                "observation_date": r[1],
                "daily_actual_mm": float(r[2]) if r[2] is not None else None,
                "daily_normal_mm": float(r[3]) if r[3] is not None else None,
                "daily_departure_pct": float(r[4]) if r[4] is not None else None,
                "calculated_category": r[5],
                "weekly_actual_mm": float(r[6]) if r[6] is not None else None,
                "weekly_normal_mm": float(r[7]) if r[7] is not None else None,
                "weekly_category": r[8],
                "monthly_actual_mm": float(r[9]) if r[9] is not None else None,
                "monthly_normal_mm": float(r[10]) if r[10] is not None else None,
                "monthly_category": r[11],
                "rolling_7d_mm": float(r[12]) if r[12] is not None else None,
                "rolling_14d_mm": float(r[13]) if r[13] is not None else None,
                "rolling_30d_mm": float(r[14]) if r[14] is not None else None,
                "rolling_90d_mm": float(r[15]) if r[15] is not None else None,
                "consec_dry_days": int(r[16]),
                "consec_wet_days": int(r[17]),
                "variability_cv": float(r[18]) if r[18] is not None else None,
                "season": r[19],
            }
            for r in daily_rows[i : i + 1000]
        ]
        postgrest_upsert("district_daily_rainfall", batch, "district_id,observation_date")
        print(f"  daily {min(i + 1000, len(daily_rows))}/{len(daily_rows)}")

    print("Done! All monthly and daily rows synced to Supabase.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
