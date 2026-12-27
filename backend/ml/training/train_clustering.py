from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sqlalchemy import delete, select

from backend.data_pipeline.database.models import District, DistrictCluster
from backend.data_pipeline.database.session import SessionLocal, init_db
from backend.ml.configs.ml_config import SPLIT_CONFIG, ensure_ml_directories
from backend.ml.datasets.loader import load_verified_feature_dataset
from backend.ml.explainability.explainer import generate_cluster_description
from backend.ml.features.builders import DISTRICT_CLUSTER_FEATURE_COLS, build_district_profile_dataset
from backend.ml.preprocessing.scalers import (
    atomic_save_artifact_bundle,
    build_standard_preprocessor,
    prepare_numeric_matrix,
)
from backend.ml.training.common import save_experiment_report, update_db_model_registry


def train_kmeans_clustering() -> dict[str, Any]:
    """
    Train K-Means district rainfall behavior clustering over the verified observation window.
    Tests k=2..8 using inertia (elbow) and silhouette scores, selects optimal k,
    generates data-driven cluster descriptions from actual statistics, and computes
    2D PCA coordinates for cluster visualization.
    """
    ensure_ml_directories()
    df, ds_meta = load_verified_feature_dataset()
    profiles = build_district_profile_dataset(df)

    X_raw = prepare_numeric_matrix(profiles, DISTRICT_CLUSTER_FEATURE_COLS)
    preprocessor = build_standard_preprocessor()
    X_scaled = preprocessor.fit_transform(X_raw)

    k_candidates = list(range(2, 9))
    elbow_and_silhouette: list[dict[str, Any]] = []
    best_k = 4
    best_sil = -1.0
    models_by_k: dict[int, KMeans] = {}

    for k in k_candidates:
        km = KMeans(n_clusters=k, n_init=20, random_state=SPLIT_CONFIG.random_state)
        labels = km.fit_predict(X_scaled)
        sil = float(silhouette_score(X_scaled, labels))
        inertia = float(km.inertia_)
        elbow_and_silhouette.append(
            {
                "k": k,
                "inertia": round(inertia, 2),
                "silhouette_score": round(sil, 4),
            }
        )
        models_by_k[k] = km
        if k >= 3 and sil > best_sil:
            best_sil = sil
            best_k = k

    final_km = models_by_k[best_k]
    cluster_ids = final_km.predict(X_scaled)
    profiles["cluster_id"] = cluster_ids

    # 2D PCA projection of the clustering feature space for scatter plots
    pca_2d = PCA(n_components=2, random_state=SPLIT_CONFIG.random_state)
    coords = pca_2d.fit_transform(X_scaled)
    profiles["pca_1"] = np.round(coords[:, 0], 4)
    profiles["pca_2"] = np.round(coords[:, 1], 4)

    # Data-driven cluster descriptions from actual cluster statistics vs all-district medians
    global_medians = {
        col: float(profiles[col].median())
        for col in ("period_mean_daily_mm", "rainfall_cv", "dry_day_ratio")
    }

    cluster_profiles: list[dict[str, Any]] = []
    label_map: dict[int, str] = {}
    for cid, grp in profiles.groupby("cluster_id"):
        stats = {
            "period_mean_daily_mm": float(grp["period_mean_daily_mm"].mean()),
            "mean_annual_rainfall_mm": float(grp["mean_annual_rainfall_mm"].mean()),
            "sw_monsoon_mean_daily_mm": float(grp["sw_monsoon_mean_daily_mm"].mean()),
            "winter_mean_daily_mm": float(grp["winter_mean_daily_mm"].mean()),
            "pre_monsoon_mean_daily_mm": float(grp["pre_monsoon_mean_daily_mm"].mean()),
            "post_monsoon_mean_daily_mm": float(grp["post_monsoon_mean_daily_mm"].mean()),
            "sw_monsoon_share": float(grp["sw_monsoon_share"].mean()),
            "rainfall_cv": float(grp["rainfall_cv"].mean()),
            "dry_day_ratio": float(grp["dry_day_ratio"].mean()),
            "extreme_departure_freq": float(grp["extreme_departure_freq"].mean()),
        }
        label, desc = generate_cluster_description(stats, global_medians)
        label_map[int(cid)] = label
        cluster_profiles.append(
            {
                "cluster_id": int(cid),
                "label": label,
                "description": desc,
                "district_count": int(len(grp)),
                "centroid_means": {k: round(v, 4) for k, v in stats.items()},
                "top_states": grp["state_name"].value_counts().head(5).to_dict(),
            }
        )

    profiles["cluster_label"] = profiles["cluster_id"].map(label_map)

    # State-level cluster summary
    state_summary = (
        profiles.groupby(["state_name", "cluster_id"])
        .size()
        .reset_index(name="district_count")
        .to_dict(orient="records")
    )

    # Persist to SQLite district_clusters
    model_version = f"kmeans-v1-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    init_db()
    with SessionLocal() as db:
        dist_map = {d.district_code: d.id for d in db.scalars(select(District)).all()}
        db.execute(delete(DistrictCluster))
        now = datetime.now(timezone.utc)
        objs = []
        for r in profiles.to_dict(orient="records"):
            d_id = dist_map.get(str(r["district_code"]))
            if d_id is None:
                continue
            objs.append(
                DistrictCluster(
                    district_id=d_id,
                    cluster_id=int(r["cluster_id"]),
                    cluster_label=str(r["cluster_label"]),
                    pca_1=float(r["pca_1"]),
                    pca_2=float(r["pca_2"]),
                    model_version=model_version,
                    created_at=now,
                )
            )
        db.bulk_save_objects(objs)
        db.commit()

    metrics_payload = {
        "selected_k": best_k,
        "silhouette_score": round(best_sil, 4),
        "inertia": round(float(final_km.inertia_), 2),
        "elbow_and_silhouette_analysis": elbow_and_silhouette,
        "pca_2d_explained_variance_ratio": [round(float(x), 4) for x in pca_2d.explained_variance_ratio_],
        "cluster_profiles": cluster_profiles,
        "observation_window_note": (
            f"Clusters reflect observed district behavior during {ds_meta['date_min']} to {ds_meta['date_max']} "
            "(late SW Monsoon and Post-Monsoon). Full annual/winter regimes require multi-year datasets."
        ),
    }

    metadata = {
        "model_key": "kmeans",
        "model_version": model_version,
        "algorithm": "KMeans",
        "dataset_version": ds_meta["dataset_version"],
        "district_count": int(len(profiles)),
        "feature_columns": DISTRICT_CLUSTER_FEATURE_COLS,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "observation_period": f"{ds_meta['date_min']} to {ds_meta['date_max']}",
        "model_parameters": final_km.get_params(),
        "metrics": metrics_payload,
        "state_cluster_summary": state_summary,
    }

    artifact_dir = atomic_save_artifact_bundle(
        "kmeans",
        bundle={
            "model": final_km,
            "preprocessor": preprocessor,
            "pca_2d": pca_2d,
            "feature_columns": DISTRICT_CLUSTER_FEATURE_COLS,
            "cluster_profiles": cluster_profiles,
            "district_assignments": profiles[
                ["district_code", "district_name", "state_name", "cluster_id", "cluster_label", "pca_1", "pca_2"]
            ].to_dict(orient="records"),
            "state_cluster_summary": state_summary,
            "model_version": model_version,
            "metadata": metadata,
        },
        metadata=metadata,
    )
    metadata["artifact_location"] = str(artifact_dir)
    save_experiment_report("kmeans", metadata)
    update_db_model_registry(
        model_key="kmeans",
        name="K-Means Clustering",
        category="Clustering",
        algorithm="Centroid-Based Unsupervised Partitioning",
        status="ready",
        metrics=metrics_payload,
    )
    return metadata


if __name__ == "__main__":
    print(json.dumps(train_kmeans_clustering(), indent=2, default=str))
