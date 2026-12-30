from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from dhundh.models import lgbm
from dhundh.models import registry
from dhundh.evaluation import metrics
from dhundh.models.calibration import fit_isotonic
from dhundh.models.calibration import isotonic_calibration
from dhundh.models.calibration import select_threshold

def winter_start(timestamp):
    moment= pd.Timestamp(timestamp)
    if moment.month<= 2:
        return moment.year- 1
    return moment.year

def split_by_winter(frame, train_end= 2021, validation_winter= 2022, test_winter= 2023):
    frame= frame.copy()
    frame["winter_start"]= frame["time"].map(winter_start)
    return (frame[frame["winter_start"]<= train_end].copy(), frame[frame["winter_start"]== validation_winter].copy(), frame[frame["winter_start"]== test_winter].copy())

def _vectors(frame):
    return [lgbm.row_vector(row) for row in frame.to_dict("records")]

def _calibration(y_true, probabilities):
    if len(y_true)< 20 or len(set(y_true))< 2:
        return None, None, False
    calibrator= fit_isotonic(y_true, probabilities)
    calibrated= isotonic_calibration(y_true, probabilities)
    return calibrator, select_threshold(y_true, calibrated), True

def train_horizon(frame, horizon, output_dir= "models", provenance= None):
    train, validation, test= split_by_winter(frame)
    if train.empty or validation.empty or test.empty:
        raise ValueError("train, validation and held-out test winters must all contain rows")
    if train["label"].nunique()< 2:
        raise ValueError("training winter rows must contain both fog classes")
    booster= lgbm.train_classifier(_vectors(train), train["label"].tolist(), X_val= _vectors(validation), y_val= validation["label"].tolist())
    validation_probability= [float(value) for value in booster.predict(_vectors(validation))]
    calibrator, threshold, calibrated= _calibration(validation["label"].tolist(), validation_probability)
    validation_labels= validation["label"].tolist()
    adjusted= isotonic_calibration(validation_labels, validation_probability) if calibrated else validation_probability
    output= Path(output_dir)
    registry.save_model(booster, output/ f"model_h{horizon}.txt")
    metadata= {"horizon": horizon, "calibrated": calibrated, "calibrator": calibrator, "threshold": threshold, "train_rows": len(train), "validation_rows": len(validation), "test_rows": len(test), "train_winter_end": 2021, "validation_winter": 2022, "test_winter": 2023, "train_period": [str(train["time"].min()), str(train["time"].max())], "validation_period": [str(validation["time"].min()), str(validation["time"].max())], "trained_at": datetime.now(timezone.utc).isoformat(), "training_parameters": dict(lgbm.TRAINING_DEFAULTS), "provenance": provenance or {}}
    metadata["validation_calibration"]= {"raw_brier": metrics.brier_score(validation_labels, validation_probability), "calibrated_brier": metrics.brier_score(validation_labels, adjusted), "raw_reliability": metrics.reliability(validation_labels, validation_probability), "calibrated_reliability": metrics.reliability(validation_labels, adjusted), "note": "Calibration fitted and assessed on validation data"}
    return metadata

def train_all(frame, horizons= (12, 24, 36), output_dir= "models", provenance= None):
    models= {}
    for horizon in horizons:
        models[str(horizon)]= train_horizon(frame, horizon, output_dir, provenance)
    registry.save_metadata(models, Path(output_dir)/ "metadata.json")
    return models

def persistence_baseline(frame, horizon):
    if "visibility_m" not in frame.columns:
        raise ValueError("persistence baseline requires visibility_m")
    frame= frame.copy()
    frame["prediction"]= frame["visibility_m"]< 1000.0
    return frame["prediction"].astype("int64").tolist()

def humidity_wind_baseline(frame, humidity_limit= 95.0, wind_limit= 2.0):
    required= {"relative_humidity", "wind_speed"}
    if not required.issubset(frame.columns):
        raise ValueError("humidity-wind baseline requires relative_humidity and wind_speed")
    return ((frame["relative_humidity"]>= humidity_limit)& (frame["wind_speed"]<= wind_limit)).astype("int64").tolist()

def climatology_baseline(frame, probability):
    if not 0<= probability<= 1:
        raise ValueError("climatology probability must be between 0 and 1")
    return [float(probability)]* len(frame)
