from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from backend.config.settings import BASE_DIR, PROCESSED_DATA_DIR, DOCS_DIR

ML_DIR = BASE_DIR / "ml"
ARTIFACTS_DIR = ML_DIR / "artifacts"
EXPERIMENTS_DIR = ML_DIR / "experiments"
PARQUET_FEATURES_PATH = PROCESSED_DATA_DIR / "parquet" / "imd_district_features.parquet"
PARQUET_CROSSWALK_PATH = PROCESSED_DATA_DIR / "parquet" / "district_crosswalk.parquet"
ML_DOCS_DIR = DOCS_DIR


def ensure_ml_directories() -> None:
    for p in (
        ARTIFACTS_DIR,
        EXPERIMENTS_DIR,
        ML_DOCS_DIR,
    ):
        p.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class ChronologicalSplitConfig:
    # Multi-year split when 2021-2025/2026 unified dataset is present:
    # Train: 2021-01-01 .. 2023-12-31 (3 full years across all 4 seasons)
    # Validation: 2024-01-01 .. 2024-12-31 (full leap year 2024)
    # Untouched Test: 2025-01-01 .. 2026-12-15 (full 2025 + 2026)
    train_end_date: str = "2023-12-31"
    val_end_date: str = "2024-12-31"
    short_window_train_end_date: str = "2026-10-31"
    short_window_val_end_date: str = "2026-11-22"
    random_state: int = 42
    geographic_holdout_frac: float = 0.20


SPLIT_CONFIG = ChronologicalSplitConfig()

# Five IMD departure classes requested for Random Forest classification
RF_TARGET_CLASSES: tuple[str, ...] = ("LD", "D", "N", "E", "LE")

RF_CLASS_NAMES: dict[str, str] = {
    "LD": "Large Deficiency",
    "D": "Deficiency",
    "N": "Normal",
    "E": "Excess",
    "LE": "Large Excess",
}
