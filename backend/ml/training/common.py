from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

from backend.data_pipeline.database.models import ModelRegistry
from backend.data_pipeline.database.session import SessionLocal, init_db
from backend.ml.configs.ml_config import EXPERIMENTS_DIR, ensure_ml_directories


def save_experiment_report(model_key: str, payload: dict[str, Any]) -> Path:
    ensure_ml_directories()
    out_path = EXPERIMENTS_DIR / f"{model_key}_experiment.json"
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)
    return out_path


def update_db_model_registry(
    model_key: str,
    name: str,
    category: str,
    algorithm: str,
    status: str,
    metrics: dict[str, Any],
) -> None:
    init_db()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        row = db.scalar(select(ModelRegistry).where(ModelRegistry.model_key == model_key))
        metrics_str = json.dumps(metrics, default=str)
        if row:
            row.name = name
            row.category = category
            row.algorithm = algorithm
            row.status = status
            row.metrics_json = metrics_str
            row.updated_at = now
        else:
            db.add(
                ModelRegistry(
                    model_key=model_key,
                    name=name,
                    category=category,
                    algorithm=algorithm,
                    status=status,
                    metrics_json=metrics_str,
                    updated_at=now,
                )
            )
        db.commit()
