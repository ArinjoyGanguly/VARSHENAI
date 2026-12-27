from __future__ import annotations

from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from backend.api.main import create_app
from backend.data_pipeline.database.models import (
    DatasetSource,
    District,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import create_db_engine, get_db, init_db


def _build_test_client(tmp_path):
    db_path = tmp_path / "api_test.db"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    init_db(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        st = State(code="kerala", name="KERALA")
        db.add(st)
        db.flush()
        d = District(
            district_code="kerala__wayanad",
            state_id=st.id,
            name="WAYANAD",
            centroid_lat=11.685,
            centroid_lon=76.132,
            area_sq_km=2131.0,
            has_geometry=True,
        )
        src = DatasetSource(
            source_key="imd_district_csv",
            name="IMD CSV",
            provider="IMD",
            resolution="District",
            temporal_coverage="2026",
            availability_status="available",
            license="Open",
        )
        db.add_all([d, src])
        db.flush()
        db.add(
            RainfallObservation(
                district_id=d.id,
                dataset_source_id=src.id,
                observation_date=date(2026, 8, 19),
                daily_actual_mm=45.0,
                daily_normal_mm=30.0,
                daily_departure_pct=50.0,
                source_daily_category="E",
                calculated_daily_category="E",
                observation_quality_flag="valid",
                is_missing=False,
                is_extreme_valid=False,
            )
        )
        db.commit()

    app = create_app()

    def _override_get_db():
        db: Session = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_api_endpoints_and_validation(tmp_path):
    client = _build_test_client(tmp_path)

    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"
    assert r_health.json()["databaseObservations"] == 1

    r_states = client.get("/api/v1/states")
    assert r_states.status_code == 200
    assert r_states.json()[0]["name"] == "KERALA"

    r_dist = client.get("/api/v1/districts", params={"q": "WAYANAD"})
    assert r_dist.status_code == 200
    assert len(r_dist.json()) == 1

    r_detail = client.get("/api/v1/districts/kerala__wayanad")
    assert r_detail.status_code == 200
    assert r_detail.json()["timeSeries"][0]["observedMm"] == 45.0

    r_sum = client.get("/api/v1/rainfall/summary")
    assert r_sum.status_code == 200
    assert r_sum.json()["total_observed_mm"] == 45.0

    r_ts = client.get("/api/v1/rainfall/timeseries", params={"aggregation": "daily"})
    assert r_ts.status_code == 200
    assert len(r_ts.json()) == 1

    r_map = client.get("/api/v1/map/rainfall")
    assert r_map.status_code == 200
    assert r_map.json()["count"] == 1

    # Invalid date range must fail cleanly with 422
    r_bad = client.get(
        "/api/v1/rainfall/summary",
        params={"start_date": "2026-09-01", "end_date": "2026-08-01"},
    )
    assert r_bad.status_code == 422
