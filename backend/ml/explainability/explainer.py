from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def explain_anomaly_observation(
    row: dict[str, Any],
    anomaly_score: float,
    is_anomaly: bool,
) -> dict[str, Any]:
    """
    Generate a genuine data-driven explanation of an Isolation Forest anomaly prediction
    from actual observed rainfall vs climatological normal and causal district history.
    Never asserts flood or drought disaster risk automatically.
    """
    obs_mm = float(row.get("daily_actual_clean_mm") or 0.0)
    norm_mm = row.get("daily_normal_mm")
    hist_mean = row.get("annual_running_mean_mm")
    hist_std = row.get("annual_running_std_mm")
    roll7 = row.get("rolling_7d_mm")
    roll30 = row.get("rolling_30d_mm")
    cdd = int(row.get("consecutive_dry_days") or 0)
    dep = row.get("departure_pct")

    drivers: list[str] = []
    if norm_mm is not None and not pd.isna(norm_mm) and float(norm_mm) > 0:
        ratio = obs_mm / float(norm_mm)
        if obs_mm > float(norm_mm):
            category = "unusually_high_rainfall" if is_anomaly else "normal_range"
            drivers.append(
                f"Observed daily rainfall ({obs_mm:.1f} mm) was {ratio:.1f}x the climatological normal ({float(norm_mm):.1f} mm)."
            )
        elif dep is not None and not pd.isna(dep) and float(dep) <= -60.0:
            category = "unusually_low_rainfall" if is_anomaly else "normal_range"
            drivers.append(
                f"Observed daily rainfall ({obs_mm:.1f} mm) deviated by {float(dep):.1f}% below the daily normal ({float(norm_mm):.1f} mm)."
            )
        else:
            category = "unusual_pattern_shift" if is_anomaly else "normal_range"
    else:
        category = "unusually_high_rainfall" if (is_anomaly and obs_mm > 0) else ("unusual_pattern_shift" if is_anomaly else "normal_range")

    if hist_mean is not None and not pd.isna(hist_mean):
        z_str = ""
        if hist_std is not None and not pd.isna(hist_std) and float(hist_std) > 0:
            z = (obs_mm - float(hist_mean)) / float(hist_std)
            z_str = f" ({z:+.2f} historical std devs)"
        drivers.append(
            f"District running mean up to observation date is {float(hist_mean):.2f} mm/day{z_str}."
        )

    if roll7 is not None and not pd.isna(roll7):
        drivers.append(f"7-day trailing accumulation stood at {float(roll7):.1f} mm.")
    if roll30 is not None and not pd.isna(roll30):
        drivers.append(f"30-day trailing accumulation stood at {float(roll30):.1f} mm.")
    if cdd >= 7:
        drivers.append(f"Preceded by {cdd} consecutive dry days (< 2.5 mm/day).")

    if is_anomaly:
        lead = (
            f"Flagged by Isolation Forest (score={anomaly_score:.4f}) as {category.replace('_', ' ')} "
            f"because observed conditions diverged from the district's seasonal distribution."
        )
    else:
        lead = (
            f"Within expected multi-feature distribution (Isolation Forest score={anomaly_score:.4f})."
        )

    return {
        "anomaly_category": category,
        "explanation": " ".join([lead] + drivers),
        "caveat": "Unsupervised anomaly detection identifies statistical departures and does not automatically establish flood or drought disaster risk.",
    }


def generate_cluster_description(
    cluster_stats: dict[str, float],
    global_medians: dict[str, float],
) -> tuple[str, str]:
    """
    Generate human-readable cluster label & profile purely from computed centroid statistics
    compared against all-district medians. Never uses hardcoded regional names.
    """
    tags: list[str] = []
    mean_d = cluster_stats["period_mean_daily_mm"]
    med_d = global_medians["period_mean_daily_mm"]

    if mean_d >= med_d * 1.4:
        tags.append("High Rainfall")
    elif mean_d <= med_d * 0.65:
        tags.append("Relatively Low Rainfall")
    else:
        tags.append("Moderate Rainfall")

    if cluster_stats["sw_monsoon_share"] >= 0.72:
        tags.append("SW Monsoon-Concentrated")
    elif cluster_stats["post_monsoon_mean_daily_mm"] > cluster_stats["sw_monsoon_mean_daily_mm"] * 0.85:
        tags.append("Strong Post-Monsoon Share")

    if cluster_stats["rainfall_cv"] >= global_medians["rainfall_cv"] * 1.15:
        tags.append("High Variability")
    elif cluster_stats["dry_day_ratio"] >= global_medians["dry_day_ratio"] * 1.1:
        tags.append("Frequent Dry Days")

    label = " · ".join(tags)
    desc = (
        f"Period mean {mean_d:.2f} mm/day (SW Monsoon {cluster_stats['sw_monsoon_mean_daily_mm']:.2f} mm/day, "
        f"Post-Monsoon {cluster_stats['post_monsoon_mean_daily_mm']:.2f} mm/day), "
        f"monsoon concentration {cluster_stats['sw_monsoon_share']*100:.1f}%, "
        f"CV {cluster_stats['rainfall_cv']:.2f}, dry-day share {cluster_stats['dry_day_ratio']*100:.1f}%."
    )
    return label, desc
