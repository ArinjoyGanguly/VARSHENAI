from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from backend.config.settings import load_thresholds


VALID_IMD_CODES = {"LE", "E", "N", "D", "LD", "NR", "ND"}

CATEGORY_LABELS: dict[str, str] = {
    "LE": "Large Excess",
    "E": "Excess",
    "N": "Normal",
    "D": "Deficient",
    "LD": "Large Deficient",
    "NR": "No Rain",
    "ND": "No Data",
}


@lru_cache(maxsize=1)
def _cached_thresholds() -> dict[str, Any]:
    return load_thresholds()


def compute_departure_pct(actual_mm: float | None, normal_mm: float | None) -> float | None:
    """Compute IMD rainfall departure percentage: ((Actual - Normal) / Normal) * 100."""
    if actual_mm is None or normal_mm is None or normal_mm <= 0.0:
        return None
    return ((actual_mm - normal_mm) / normal_mm) * 100.0


def classify_rainfall_imd(
    actual_mm: float | None,
    normal_mm: float | None,
    is_missing: bool = False,
    thresholds_cfg: dict[str, Any] | None = None,
) -> str:
    """Independently calculate IMD rainfall departure category from verified thresholds."""
    if is_missing or actual_mm is None:
        return "ND"

    if actual_mm == 0.0 and (normal_mm is not None and normal_mm > 0.0):
        return "NR"

    departure = compute_departure_pct(actual_mm, normal_mm)
    if departure is None:
        return "NR" if actual_mm == 0.0 else "ND"

    rounded_dep = round(departure)
    cfg = thresholds_cfg or _cached_thresholds()

    for cat in cfg["categories"]:
        code = cat["code"]
        min_v = cat["min_departure_pct"]
        max_v = cat["max_departure_pct"]
        if code == "NR":
            if rounded_dep <= -100 and actual_mm == 0.0:
                return "NR"
            continue
        if min_v is not None and rounded_dep < min_v:
            continue
        if max_v is not None and rounded_dep >= max_v:
            continue
        return code

    if rounded_dep >= 60:
        return "LE"
    if rounded_dep >= 20:
        return "E"
    if rounded_dep >= -19:
        return "N"
    if rounded_dep >= -59:
        return "D"
    if rounded_dep >= -99:
        return "LD"
    return "NR" if actual_mm == 0.0 else "LD"


def classify_rainfall_vectorized(
    actual_mm: pd.Series | np.ndarray,
    normal_mm: pd.Series | np.ndarray,
    is_missing: pd.Series | np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Vectorized IMD departure percentage and category calculation for 1M+ row datasets.
    Returns (departure_pct_array, category_code_array).
    """
    act = np.asarray(actual_mm, dtype=float)
    norm = np.asarray(normal_mm, dtype=float)
    miss = np.asarray(is_missing, dtype=bool) | np.isnan(act)

    valid_norm = (~miss) & (~np.isnan(norm)) & (norm > 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        dep = np.where(valid_norm, ((act - norm) / norm) * 100.0, np.nan)

    rounded_dep = np.round(dep)
    is_zero_nr = (~miss) & (act == 0.0) & (valid_norm | np.isnan(dep))
    no_dep_non_zero = (~miss) & (~valid_norm) & (act != 0.0)

    cats = np.select(
        [
            miss | no_dep_non_zero,
            is_zero_nr,
            rounded_dep >= 60,
            rounded_dep >= 20,
            rounded_dep >= -19,
            rounded_dep >= -59,
            rounded_dep >= -99,
        ],
        ["ND", "NR", "LE", "E", "N", "D", "LD"],
        default="LD",
    )
    return dep, cats
