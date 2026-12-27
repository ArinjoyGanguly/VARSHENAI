from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.ml.datasets.loader import chronological_split, load_verified_feature_dataset
from backend.ml.features.builders import (
    RF_CLASSIFICATION_FEATURE_COLS,
    XGB_PREDICTION_FEATURE_COLS,
    build_classification_dataset,
    build_prediction_dataset,
)
from backend.ml.inference.predictor import (
    ArtifactNotFoundError,
    infer_anomaly,
    infer_classification,
    infer_prediction,
    load_artifact_bundle,
)
from backend.ml.preprocessing.scalers import atomic_save_artifact_bundle


def test_no_target_leakage_in_feature_sets():
    df, _ = load_verified_feature_dataset()
    sample = df[df["district_code"] == "maharashtra__pune"].copy()

    # Check RF classification dataset: target day t's actual rainfall must NOT appear in predictors
    assert "daily_actual_clean_mm" not in RF_CLASSIFICATION_FEATURE_COLS
    assert "departure_pct" not in RF_CLASSIFICATION_FEATURE_COLS
    assert "rolling_7d_mm" not in RF_CLASSIFICATION_FEATURE_COLS

    cls_df = build_classification_dataset(sample)
    if len(cls_df) >= 2:
        # prev_1d_actual_mm on row i must equal prior valid day's actual, NOT current row's daily_actual_clean_mm
        assert not (cls_df["prev_1d_actual_mm"] == cls_df["daily_actual_clean_mm"]).all()

    # Check XGBoost next-day prediction: target_date must strictly follow observation_date by 1 day
    pred_df = build_prediction_dataset(sample, horizon_days=1)
    assert (pred_df["target_date"] - pred_df["obs_dt"]).dt.days.eq(1).all()
    assert "target_rainfall_mm" not in XGB_PREDICTION_FEATURE_COLS

    # Check chronological split preserves strict temporal ordering
    tr, va, te = chronological_split(pred_df, date_col="target_date")
    if len(tr) and len(va):
        assert tr["target_date"].max() < va["target_date"].min()
    if len(va) and len(te):
        assert va["target_date"].max() < te["target_date"].min()


def test_atomic_artifact_preserves_existing_on_failure(tmp_path):
    prod = atomic_save_artifact_bundle(
        "demo_model",
        bundle={"model": "valid_v1", "feature_columns": ["a"]},
        metadata={"version": "v1"},
        artifacts_root=tmp_path,
    )
    assert (prod / "model_bundle.joblib").exists()

    # Failed save (missing 'model' key) must raise and leave v1 intact
    with pytest.raises(ValueError):
        atomic_save_artifact_bundle(
            "demo_model",
            bundle={"broken": True},
            metadata={"version": "v2"},
            artifacts_root=tmp_path,
        )

    loaded = load_artifact_bundle("demo_model", artifacts_root=tmp_path)
    assert loaded["model"] == "valid_v1"

    with pytest.raises(ArtifactNotFoundError):
        load_artifact_bundle("nonexistent_model", artifacts_root=tmp_path)


def test_saved_models_inference_and_missing_inputs():
    # Ensure all 5 trained artifacts load cleanly with exact feature ordering
    for key in ("isolation_forest", "kmeans", "random_forest", "xgboost", "pca"):
        bundle = load_artifact_bundle(key)
        assert "model" in bundle
        assert "feature_columns" in bundle
        assert "model_version" in bundle

    # Test missing-feature handling via train-fitted imputers
    anom = infer_anomaly(
        db=None,
        features_override={"daily_actual_clean_mm": 120.0, "daily_normal_mm": 8.0, "month": 9},
    )
    assert "anomaly_score" in anom
    assert "explanation" in anom

    cls = infer_classification(
        db=None,
        features_override={"prev_1d_actual_mm": 5.0, "daily_normal_mm": 10.0, "month": 9},
    )
    assert cls["predicted_category_code"] in {"LD", "D", "N", "E", "LE"}
    assert pytest.approx(sum(cls["class_probabilities"].values()), abs=0.02) == 1.0

    pred = infer_prediction(
        db=None,
        horizon_days=1,
        features_override={"lag_1d_mm": 8.0, "target_daily_normal_mm": 6.0, "target_month": 9},
    )
    assert pred["predicted_rainfall_mm"] >= 0.0
    assert pred["uncertainty_upper_mm"] >= pred["uncertainty_lower_mm"]


def test_fastapi_ml_endpoints():
    with TestClient(app) as client:
        assert client.get("/api/v1/models").status_code == 200
        st = client.get("/api/v1/models/status")
        assert st.status_code == 200
        assert st.json()["ready_models"] == 5

        assert client.get("/api/v1/models/metrics").status_code == 200
        comp = client.get("/api/v1/models/comparison")
        assert comp.status_code == 200
        assert len(comp.json()["models"]) == 5

        assert client.get("/api/v1/ml/clusters").status_code == 200
        assert client.get("/api/v1/ml/pca").status_code == 200
        assert client.get("/api/v1/ml/explanations").status_code == 200

        # Live DB-backed district inference
        r_anom = client.post(
            "/api/v1/ml/anomalies",
            json={"district": "maharashtra__pune", "observation_date": "2026-09-15"},
        )
        assert r_anom.status_code == 200
        assert r_anom.json()["district"].startswith("PUNE")

        r_cls = client.post(
            "/api/v1/ml/classify",
            json={"district": "maharashtra__pune", "observation_date": "2026-09-15"},
        )
        assert r_cls.status_code == 200
        assert r_cls.json()["predicted_category_code"] in {"LD", "D", "N", "E", "LE"}

        r_pred = client.post(
            "/api/v1/ml/predict",
            json={"district": "maharashtra__pune", "observation_date": "2026-09-15", "horizon_days": 1},
        )
        assert r_pred.status_code == 200
        assert r_pred.json()["predicted_rainfall_mm"] >= 0.0

        # 30d horizon works when multi-year trained, or returns 422 if insufficient; invalid 15d -> 422
        r_30d = client.post(
            "/api/v1/ml/predict",
            json={"district": "maharashtra__pune", "horizon_days": 30},
        )
        assert r_30d.status_code in (200, 422)
        assert (
            client.post("/api/v1/ml/predict", json={"district": "maharashtra__pune", "horizon_days": 15}).status_code
            == 422
        )

        # Unknown district -> 404; invalid date format -> 422
        assert client.post("/api/v1/ml/anomalies", json={"district": "unknown_xyz"}).status_code == 404
        assert (
            client.post("/api/v1/ml/anomalies", json={"district": "maharashtra__pune", "observation_date": "bad-date"}).status_code
            == 422
        )


def test_modelvarsha_dashboard_endpoints():
    with TestClient(app) as client:
        ov = client.get("/api/v1/dashboard/overview?start_date=2026-08-19&end_date=2026-12-15")
        assert ov.status_code == 200
        ov_data = ov.json()
        assert ov_data["activeDistrictsCount"] > 0
        assert isinstance(ov_data["regionalSummary"], list)

        mv = client.get("/api/v1/models/modelvarsha")
        assert mv.status_code == 200
        mv_data = mv.json()
        assert mv_data["available"] is True
        assert "xgboost_metrics" in mv_data
        assert len(mv_data["pca"]["explained_variance"]) > 0

        cl = client.get("/api/v1/clusters")
        assert cl.status_code == 200
        assert len(cl.json()) >= 3

        pr = client.get("/api/v1/predictions?horizon_days=7&model_type=xgboost")
        assert pr.status_code == 200
        assert len(pr.json()) >= 1
        assert len(pr.json()[0]["series"]) > 0

        an = client.get("/api/v1/anomalies?start_date=2026-08-19&end_date=2026-12-15")
        assert an.status_code == 200
        assert isinstance(an.json(), list)

        dist = client.get("/api/v1/districts/west_bengal__kolkata?start_date=2026-08-19&end_date=2026-12-15")
        assert dist.status_code == 200
        d_json = dist.json()
        assert "precipitationSummary" in d_json
        assert d_json["precipitationSummary"]["weekly"] is not None
        assert d_json["precipitationSummary"]["monthly"] is not None
        assert "hazardRisk" in d_json
        assert 0 <= d_json["hazardRisk"]["flood"]["scorePct"] <= 100
        assert 0 <= d_json["hazardRisk"]["drought"]["scorePct"] <= 100
