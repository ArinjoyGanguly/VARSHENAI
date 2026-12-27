from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _load_dotenv_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv_file(BASE_DIR / ".env")
_load_dotenv_file(PROJECT_ROOT / ".env")
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
REPORTS_DIR = DATA_DIR / "reports"
DOCS_DIR = BASE_DIR / "docs"
CONFIG_DIR = BASE_DIR / "config"

DEFAULT_DB_PATH = DATA_DIR / "varshaai.db"
THRESHOLDS_PATH = CONFIG_DIR / "rainfall_thresholds.json"
REGISTRY_PATH = CONFIG_DIR / "dataset_registry.json"


def ensure_directories() -> None:
    for path in (
        DATA_DIR,
        RAW_DATA_DIR,
        RAW_DATA_DIR / "boundaries",
        RAW_DATA_DIR / "imd_netcdf",
        RAW_DATA_DIR / "chirps",
        RAW_DATA_DIR / "era5_land",
        PROCESSED_DATA_DIR,
        PROCESSED_DATA_DIR / "parquet",
        PROCESSED_DATA_DIR / "geojson",
        REPORTS_DIR,
        DOCS_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def load_thresholds() -> dict[str, Any]:
    with THRESHOLDS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@dataclass(frozen=True)
class Settings:
    app_name: str = "VARSHAAI Climate Intelligence Backend"
    api_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    wet_day_threshold_mm: float = 2.5
    dry_day_threshold_mm: float = 2.5
    physically_plausible_daily_max_mm: float = 1200.0
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    )


settings = Settings()
