from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA

from backend.ml.configs.ml_config import ARTIFACTS_DIR, SPLIT_CONFIG, ensure_ml_directories
from backend.ml.datasets.loader import load_verified_feature_dataset
from backend.ml.features.builders import PCA_FEATURE_COLS, build_district_profile_dataset
from backend.ml.preprocessing.scalers import (
    atomic_save_artifact_bundle,
    build_standard_preprocessor,
    prepare_numeric_matrix,
)
from backend.ml.training.common import save_experiment_report, update_db_model_registry


def train_pca_patterns() -> dict[str, Any]:
    """
    Fit PCA on standardized district rainfall profiles to extract dominant spatial-temporal
    modes, explained variance, component loadings, and 2D district projections.
    """
    ensure_ml_directories()
    df, ds_meta = load_verified_feature_dataset()
    profiles = build_district_profile_dataset(df)

    X_raw = prepare_numeric_matrix(profiles, PCA_FEATURE_COLS)
    preprocessor = build_standard_preprocessor()
    X_scaled = preprocessor.fit_transform(X_raw)

    pca = PCA(n_components=min(len(PCA_FEATURE_COLS), len(profiles)), random_state=SPLIT_CONFIG.random_state)
    scores = pca.fit_transform(X_scaled)

    explained = [round(float(v), 4) for v in pca.explained_variance_ratio_]
    cumulative = [round(float(v), 4) for v in np.cumsum(pca.explained_variance_ratio_)]

    # Top loadings for PC1, PC2, PC3
    loadings_summary: dict[str, list[dict[str, Any]]] = {}
    for comp_idx in range(min(3, pca.components_.shape[0])):
        comp_vec = pca.components_[comp_idx]
        pairs = [
            {"feature": col, "loading": round(float(w), 4), "abs_loading": round(abs(float(w)), 4)}
            for col, w in zip(PCA_FEATURE_COLS, comp_vec)
        ]
        pairs.sort(key=lambda x: x["abs_loading"], reverse=True)
        loadings_summary[f"PC{comp_idx + 1}"] = pairs

    profiles["pc1"] = np.round(scores[:, 0], 4)
    profiles["pc2"] = np.round(scores[:, 1], 4)

    # Compare against K-Means cluster assignments if already trained
    cluster_comparison = None
    km_meta_path = ARTIFACTS_DIR / "kmeans" / "metadata.json"
    if km_meta_path.exists():
        import joblib
        km_bundle = joblib.load(ARTIFACTS_DIR / "kmeans" / "model_bundle.joblib")
        assign_df = pd.DataFrame(km_bundle.get("district_assignments", []))
        if not assign_df.empty:
            merged = profiles.merge(assign_df[["district_code", "cluster_id", "cluster_label"]], on="district_code", how="left")
            cluster_comparison = (
                merged.groupby(["cluster_id", "cluster_label"], as_index=False)
                .agg(
                    district_count=("district_code", "count"),
                    mean_pc1=("pc1", "mean"),
                    mean_pc2=("pc2", "mean"),
                )
                .round(4)
                .to_dict(orient="records")
            )

    model_version = f"pca-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    metrics_payload = {
        "n_components_total": len(explained),
        "pc1_explained_variance": explained[0] if len(explained) > 0 else None,
        "pc2_explained_variance": explained[1] if len(explained) > 1 else None,
        "cumulative_variance_2d": cumulative[1] if len(cumulative) > 1 else None,
        "cumulative_variance_3d": cumulative[2] if len(cumulative) > 2 else None,
        "explained_variance_ratio": explained,
        "cumulative_explained_variance": cumulative,
        "top_loadings": loadings_summary,
        "kmeans_cluster_comparison": cluster_comparison,
        "interpretation_note": (
            "Principal components represent statistical covariance across district rainfall profiles "
            f"({ds_meta['date_min']} to {ds_meta['date_max']}) and do not directly establish physical causality."
        ),
    }

    metadata = {
        "model_key": "pca",
        "model_version": model_version,
        "algorithm": "PCA",
        "dataset_version": ds_meta["dataset_version"],
        "district_count": int(len(profiles)),
        "feature_columns": PCA_FEATURE_COLS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "observation_period": f"{ds_meta['date_min']} to {ds_meta['date_max']}",
        "model_parameters": {"n_components": pca.n_components_},
        "metrics": metrics_payload,
    }

    projections = profiles[
        ["district_code", "district_name", "state_name", "pc1", "pc2", "period_mean_daily_mm", "rainfall_cv"]
    ].to_dict(orient="records")

    artifact_dir = atomic_save_artifact_bundle(
        "pca",
        bundle={
            "model": pca,
            "preprocessor": preprocessor,
            "feature_columns": PCA_FEATURE_COLS,
            "projections": projections,
            "model_version": model_version,
            "metadata": metadata,
        },
        metadata=metadata,
    )
    metadata["artifact_location"] = str(artifact_dir)
    save_experiment_report("pca", metadata)
    update_db_model_registry(
        model_key="pca",
        name="PCA (Principal Component Analysis)",
        category="Dimensionality Reduction",
        algorithm="Orthogonal Linear Projection",
        status="ready",
        metrics=metrics_payload,
    )
    return metadata


if __name__ == "__main__":
    print(json.dumps(train_pca_patterns(), indent=2, default=str))
