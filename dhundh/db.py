import os
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    create_engine,
    insert,
    select,
    inspect,
    text,
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.exc import IntegrityError

Base= declarative_base()


def get_engine(url=None):
    if url is None:
        url= os.environ.get("DATABASE_URL")
        if not url:
            url= os.environ.get("NEON_DATABASE_URL")
        if not url:
            raise RuntimeError("database url not configured (set DATABASE_URL or NEON_DATABASE_URL)")
    if url.startswith("postgres://"):
        url= "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url= "postgresql+psycopg://" + url[len("postgresql://"):]
    return create_engine(url, pool_pre_ping= True, hide_parameters= True)


def init_db(engine=None):
    if engine is None:
        engine= get_engine()
    Base.metadata.create_all(engine)
    if "source" not in {column["name"] for column in inspect(engine).get_columns("forecast_inputs")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE forecast_inputs ADD COLUMN source VARCHAR"))
    prediction_columns= {column["name"] for column in inspect(engine).get_columns("predictions")}
    with engine.begin() as connection:
        for name, sql_type in (("created_at", "TIMESTAMP"), ("status", "VARCHAR"), ("input_metadata", "JSON")):
            if name not in prediction_columns:
                connection.execute(text(f"ALTER TABLE predictions ADD COLUMN {name} {sql_type}"))
    return engine


def utcnow():
    return datetime.now(timezone.utc)


class Station(Base):
    __tablename__ = "stations"
    id= Column(Integer, primary_key=True)
    name= Column(String, unique= True, nullable= False)
    latitude= Column(Float)
    longitude= Column(Float)


class Observation(Base):
    __tablename__ = "observations"
    id= Column(Integer, primary_key=True)
    station_id= Column(Integer, ForeignKey("stations.id"))
    observed_at= Column(DateTime)
    temperature= Column(Float)
    dew_point= Column(Float)
    wind_speed= Column(Float)
    cloud_cover= Column(Float)
    vsby= Column(String)
    __table_args__= (Index("ix_observations_station_time", "station_id", "observed_at"), UniqueConstraint("station_id", "observed_at"))


class ForecastInput(Base):
    __tablename__ = "forecast_inputs"
    id= Column(Integer, primary_key=True)
    station_id= Column(Integer, ForeignKey("stations.id"))
    issue_time= Column(DateTime)
    t2m= Column(Float)
    d2m= Column(Float)
    u= Column(Float)
    v= Column(Float)
    blh= Column(Float)
    lcc= Column(Float)
    source= Column(String)
    __table_args__= (Index("ix_forecast_inputs_station_issue", "station_id", "issue_time"), UniqueConstraint("station_id", "issue_time"))


class Prediction(Base):
    __tablename__ = "predictions"
    id= Column(Integer, primary_key=True)
    station_id= Column(Integer, ForeignKey("stations.id"))
    issue_time= Column(DateTime)
    target_time= Column(DateTime)
    horizon= Column(Integer)
    probability= Column(Float)
    threshold= Column(Float)
    model_version= Column(String)
    created_at= Column(DateTime, default= utcnow)
    status= Column(String, default= "issued")
    input_metadata= Column(JSON)
    __table_args__= (UniqueConstraint("station_id", "issue_time", "horizon"),)


class VerificationResult(Base):
    __tablename__ = "verification_results"
    id= Column(Integer, primary_key=True)
    prediction_id= Column(Integer, ForeignKey("predictions.id"))
    observed_at= Column(DateTime)
    hit= Column(Integer)
    missed= Column(Integer)
    false_alarm= Column(Integer)
    correct_negative= Column(Integer)
    __table_args__= (UniqueConstraint("prediction_id", "observed_at"),)


def add_station(name, latitude=None, longitude=None):
    engine= get_engine()
    with engine.begin() as connection:
        existing= connection.execute(select(Station).where(Station.name == name)).first()
        if existing is not None:
            return existing
        try:
            connection.execute(insert(Station).values(name= name, latitude= latitude, longitude= longitude))
        except IntegrityError:
            pass
        return connection.execute(select(Station).where(Station.name == name)).first()


def add_observation(station, observed_at, temperature=None, dew_point=None, wind_speed=None, cloud_cover=None, vsby=None):
    engine= get_engine()
    with engine.begin() as connection:
        existing= connection.execute(select(Observation).where(Observation.station_id == station.id, Observation.observed_at == observed_at)).first()
        if existing is not None:
            return existing
        try:
            connection.execute(insert(Observation).values(station_id= station.id, observed_at= observed_at, temperature= temperature, dew_point= dew_point, wind_speed= wind_speed, cloud_cover= cloud_cover, vsby= vsby))
        except IntegrityError:
            pass
    with engine.connect() as connection:
        return connection.execute(select(Observation).where(Observation.station_id == station.id, Observation.observed_at == observed_at)).first()


def add_forecast_input(station, issue_time, t2m=None, d2m=None, u=None, v=None, blh=None, lcc=None, source=None):
    engine= get_engine()
    with engine.begin() as connection:
        existing= connection.execute(select(ForecastInput).where(ForecastInput.station_id == station.id, ForecastInput.issue_time == issue_time)).first()
        if existing is not None:
            return existing
        try:
            connection.execute(insert(ForecastInput).values(station_id= station.id, issue_time= issue_time, t2m= t2m, d2m= d2m, u= u, v= v, blh= blh, lcc= lcc, source= source))
        except IntegrityError:
            pass
    with engine.connect() as connection:
        return connection.execute(select(ForecastInput).where(ForecastInput.station_id == station.id, ForecastInput.issue_time == issue_time)).first()


def add_prediction(station, issue_time, target_time, horizon, probability, threshold, model_version, input_metadata=None):
    if probability is None or not 0<=probability<=1 or not model_version:
        raise ValueError("Issued predictions require a valid probability and model version")
    engine= get_engine()
    try:
        with engine.begin() as connection:
            existing= connection.execute(select(Prediction).where(Prediction.station_id == station.id, Prediction.issue_time == issue_time, Prediction.horizon == horizon)).first()
            if existing is not None:
                return existing
            connection.execute(insert(Prediction).values(station_id= station.id, issue_time= issue_time, target_time= target_time, horizon= horizon, probability= probability, threshold= threshold, model_version= model_version, status= "issued", input_metadata= input_metadata))
    except IntegrityError:
        pass
    query= select(Prediction).where(Prediction.station_id == station.id, Prediction.issue_time == issue_time, Prediction.horizon == horizon)
    with engine.connect() as connection:
        return connection.execute(query).first()


def add_verification(prediction_id, observed_at, hit= 0, missed= 0, false_alarm= 0, correct_negative= 0):
    engine= get_engine()
    with engine.begin() as connection:
        existing= connection.execute(select(VerificationResult).where(VerificationResult.prediction_id == prediction_id, VerificationResult.observed_at == observed_at)).first()
        if existing is not None:
            return existing
        connection.execute(insert(VerificationResult).values(prediction_id= prediction_id, observed_at= observed_at, hit= hit, missed= missed, false_alarm= false_alarm, correct_negative= correct_negative))
    with engine.connect() as connection:
        return connection.execute(select(VerificationResult).where(VerificationResult.prediction_id == prediction_id, VerificationResult.observed_at == observed_at)).first()
