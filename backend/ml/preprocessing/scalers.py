from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.ml.configs.ml_config import ARTIFACTS_DIR


def build_standard_preprocessor() -> Pipeline:
    """Create median imputer + standard scaler pipeline fitted strictly on training data."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )


def prepare_numeric_matrix(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Select exact ordered columns as float64 DataFrame, coercing non-numeric cleanly to NaN."""
    mat = pd.DataFrame(index=df.index)
    for col in feature_cols:
        if col in df.columns:
            mat[col] = pd.to_numeric(df[col], errors="coerce").astype(float)
        else:
            mat[col] = np.nan
    return mat


def atomic_save_artifact_bundle(
    model_key: str,
    bundle: dict[str, Any],
    metadata: dict[str, Any],
    artifacts_root: Path | None = None,
) -> Path:
    """
    Save model artifact to staging directory, validate loadability, and atomically promote
    to production directory so a failed run never overwrites a previously valid artifact.
    """
    root = artifacts_root or ARTIFACTS_DIR
    root.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    staging_dir = root / f".staging_{model_key}_{ts_tag}"
    prod_dir = root / model_key
    backup_dir = root / f".backup_{model_key}_{ts_tag}"

    staging_dir.mkdir(parents=True, exist_ok=True)
    try:
        model_path = staging_dir / "model_bundle.joblib"
        meta_path = staging_dir / "metadata.json"

        joblib.dump(bundle, model_path, compress=3)
        with meta_path.open("w", encoding="utf-8") as fh:
            json.dump(metadata, fh, indent=2, default=str)

        # Smoke-verify staged artifact loads cleanly before promotion
        loaded = joblib.load(model_path)
        if not isinstance(loaded, dict) or "model" not in loaded:
            raise ValueError("Staged artifact failed integrity verification.")

        if prod_dir.exists():
            shutil.move(str(prod_dir), str(backup_dir))
        shutil.move(str(staging_dir), str(prod_dir))
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
        return prod_dir
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        if not prod_dir.exists() and backup_dir.exists():
            shutil.move(str(backup_dir), str(prod_dir))
        raise
