from __future__ import annotations

from datetime import date
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.data_pipeline.database.models import (
    DatasetSource,
    District,
    RainfallObservation,
    State,
)
from backend.data_pipeline.database.session import create_db_engine, init_db


def test_sqlite_foreign_keys_and_unique_constraints(tmp_path):
    db_path = tmp_path / "test_varshaai.db"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    init_db(engine)

    with Session(engine) as db:
        fk_status = db.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1

        st = State(code="maharashtra", name="MAHARASHTRA")
        db.add(st)
        db.flush()

        dist = District(district_code="maharashtra__pune", state_id=st.id, name="PUNE", has_geometry=True)
        src = DatasetSource(
            source_key="imd_district_csv",
            name="IMD CSV",
            provider="IMD",
            resolution="District",
            temporal_coverage="2026",
            availability_status="available",
            license="Open",
        )
        db.add_all([dist, src])
        db.flush()

        obs = RainfallObservation(
            district_id=dist.id,
            dataset_source_id=src.id,
            observation_date=date(2026, 8, 19),
            daily_actual_mm=12.4,
            daily_normal_mm=10.0,
            daily_departure_pct=24.0,
            source_daily_category="E",
            calculated_daily_category="E",
            observation_quality_flag="valid",
            is_missing=False,
            is_extreme_valid=False,
        )
        db.add(obs)
        db.commit()

        # Inserting duplicate (district_id, dataset_source_id, observation_date) must fail
        dup = RainfallObservation(
            district_id=dist.id,
            dataset_source_id=src.id,
            observation_date=date(2026, 8, 19),
            daily_actual_mm=15.0,
            observation_quality_flag="valid",
            is_missing=False,
            is_extreme_valid=False,
        )
        db.add(dup)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
