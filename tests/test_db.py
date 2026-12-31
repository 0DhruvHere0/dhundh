import datetime as dt

import pytest

import dhundh.db as db


@pytest.fixture
def engine(tmp_path, monkeypatch):
    url= f"sqlite:///{tmp_path}/test.db"
    monkeypatch.setenv("DATABASE_URL", url)
    engine= db.get_engine()
    db.init_db(engine)
    return engine


def test_schema_creation_and_station_unique(engine):
    station= db.add_station("VIDP", 38.0, 78.0)
    assert station.id is not None
    duplicate= db.add_station("VIDP", 38.0, 78.0)
    assert duplicate.id== station.id


def test_prediction_dedup(engine):
    station= db.add_station("VIDP", 38.0, 78.0)
    issue= dt.datetime(2024, 1, 1, 6, 0, tzinfo= dt.timezone.utc)
    target= dt.datetime(2024, 1, 1, 18, 0, tzinfo= dt.timezone.utc)
    first= db.add_prediction(station, issue, target, 12, 0.9, 0.5, "lightgbm-v1")
    second= db.add_prediction(station, issue, target, 12, 0.8, 0.5, "lightgbm-v1")
    assert first.id== second.id
    engine= db.get_engine()
    from dhundh.db import Prediction
    from sqlalchemy import select
    with engine.connect() as connection:
        count= connection.execute(select(Prediction)).fetchall()
        assert len(count)== 1


def test_observations_forecast_inputs_and_verification(engine):
    station= db.add_station("VIDP", 38.0, 78.0)
    observed= dt.datetime(2024, 1, 1, 0, 0, tzinfo= dt.timezone.utc)
    db.add_observation(station, observed, temperature= 20.0, dew_point= 10.0, wind_speed= 3.0, cloud_cover= 2.0, vsby= "10SM")
    db.add_forecast_input(station, observed, t2m= 20.0, d2m= 10.0, u= 1.0, v= 2.0, blh= 500.0, lcc= 2.0)
    prediction= db.add_prediction(station, observed, observed, 0, 0.9, 0.5, "lightgbm-v1")
    db.add_verification(prediction.id, observed, hit= 1, missed= 0, false_alarm= 0, correct_negative= 0)
    engine= db.get_engine()
    from dhundh.db import VerificationResult
    from sqlalchemy import select
    with engine.connect() as connection:
        rows= connection.execute(select(VerificationResult)).fetchall()
        assert len(rows)== 1
        assert rows[0].hit== 1


def test_observation_and_forecast_input_writes_are_idempotent(engine):
    station= db.add_station("VIDP", 28.56667, 77.11667)
    observed= dt.datetime(2024, 1, 1, 0, 0, tzinfo= dt.timezone.utc)
    first= db.add_observation(station, observed, vsby="2SM")
    second= db.add_observation(station, observed, vsby="1SM")
    first_input= db.add_forecast_input(station, observed, t2m=10.0)
    second_input= db.add_forecast_input(station, observed, t2m=11.0)
    assert first.id== second.id
    assert first_input.id== second_input.id


def test_get_engine_requires_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising= False)
    monkeypatch.delenv("NEON_DATABASE_URL", raising= False)
    with pytest.raises(RuntimeError):
        db.get_engine()

def test_issued_prediction_retains_provenance_and_rejects_missing_probability(engine):
    station= db.add_station("VIDP")
    issue= dt.datetime(2024, 1, 1)
    target= issue+dt.timedelta(hours=12)
    with pytest.raises(ValueError):
        db.add_prediction(station, issue, target, 12, None, 0.5, "test-only")
    prediction= db.add_prediction(station, issue, target, 12, 0.7, 0.5, "test-only", {"source": "fixture"})
    assert prediction.status=="issued"
    assert prediction.created_at is not None
    assert prediction.input_metadata=={"source": "fixture"}
