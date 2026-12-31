import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from dhundh.evaluation import metrics
from dhundh.evaluation.pipeline import bootstrap_days
from dhundh.models import lgbm
from dhundh.models import registry
from dhundh.models.calibration import apply_isotonic
from dhundh.models.experiment import split_by_winter

def event_scores(times, y_true, y_pred):
    actual= {time for time, value in zip(times, y_true) if value}
    predicted= {time for time, value in zip(times, y_pred) if value}
    actual_events= len(_events(actual))
    predicted_events= len(_events(predicted))
    matched_actual= sum(1 for event in _events(actual) if event& predicted)
    matched_predicted= sum(1 for event in _events(predicted) if event& actual)
    return {"actual_events": actual_events, "predicted_events": predicted_events, "event_recall": matched_actual/actual_events if actual_events else None, "event_precision": matched_predicted/predicted_events if predicted_events else None}

def _events(times):
    ordered= sorted(times)
    events= []
    current= set()
    previous= None
    for timestamp in ordered:
        moment= pd.Timestamp(timestamp)
        if previous is not None and (moment- previous).total_seconds()> 3* 3600:
            events.append(current)
            current= set()
        current.add(timestamp)
        previous= moment
    if current:
        events.append(current)
    return events

def _records(frame, probabilities, threshold):
    predictions= [int(value>= threshold) for value in probabilities]
    return [{"target": time, "fog": int(label), "probability": float(probability)} for time, label, probability in zip(frame["valid_time"], frame["label"], probabilities)], predictions

def _report(frame, probabilities, threshold):
    y_true= frame["label"].astype(int).tolist()
    report= metrics.evaluate(y_true, probabilities, threshold)
    records, predictions= _records(frame, probabilities, threshold)
    report.update(event_scores(frame["valid_time"].tolist(), y_true, predictions))
    report["bootstrap_pr_auc"]= bootstrap_days(records, metric= "pr_auc", n_bootstrap= 1000, seed= 42)
    return report

def evaluate_dataset(dataset_path= "data/processed/training_dataset.parquet", models_dir= "models", output_path= "docs/evaluation-report.json"):
    if not Path(dataset_path).exists():
        raise FileNotFoundError(f"training dataset not found: {dataset_path}; run scripts/build_training_dataset.py first")
    frame= pd.read_parquet(dataset_path)
    metadata= registry.load_metadata(Path(models_dir)/ "metadata.json")
    reports= {}
    for horizon in (12, 24, 36):
        target= f"target_{horizon}h"
        subset= frame[frame[target].notna()].copy()
        subset["label"]= (subset[target]< 1000.0).astype("int64")
        subset["valid_time"]= (pd.to_datetime(subset["time"], utc=True)+pd.Timedelta(hours=horizon)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        train, _, test= split_by_winter(subset)
        prevalence= float(train["label"].mean()) if len(train) else None
        baselines= {"climatology": _report(test, [prevalence]*len(test), 0.5) if prevalence is not None else None}
        persistence= test["visibility_m"].notna()
        if persistence.any():
            persistence_frame= test[persistence].copy()
            persistence_prob= (persistence_frame["visibility_m"]< 1000.0).astype(float).tolist()
            baselines["persistence"]=_report(persistence_frame, persistence_prob, 0.5)
        humidity= test["relative_humidity"].notna()& test["wind_speed"].notna()
        if humidity.any():
            humidity_frame= test[humidity].copy()
            humidity_prob=((humidity_frame["relative_humidity"]>= 95)& (humidity_frame["wind_speed"]<= 2)).astype(float).tolist()
            baselines["humidity_wind"]=_report(humidity_frame, humidity_prob, 0.5)
        model_path= Path(models_dir)/ f"model_h{horizon}.txt"
        if not model_path.exists():
            raise FileNotFoundError(f"model artifact not found: {model_path}")
        booster= registry.load_model(model_path)
        raw_probabilities= [float(value) for value in booster.predict([lgbm.row_vector(row) for row in test.to_dict("records")])]
        probabilities= raw_probabilities
        model_metadata= metadata.get("models", {}).get(str(horizon), {})
        calibrator= model_metadata.get("calibrator")
        if calibrator:
            probabilities= [apply_isotonic(calibrator, value) for value in probabilities]
        threshold= model_metadata.get("threshold")
        if threshold is None:
            threshold= 0.5
        reports[str(horizon)]= {"n_test": len(test), "fog_test": int(test["label"].sum()), "model": _report(test, probabilities, threshold), "raw_brier": metrics.brier_score(test["label"].tolist(), raw_probabilities), "raw_reliability": metrics.reliability(test["label"].tolist(), raw_probabilities), "baselines": baselines}
    output= Path(output_path)
    output.parent.mkdir(parents= True, exist_ok= True)
    output.write_text(json.dumps(reports, indent= 2))
    return reports

if __name__== "__main__":
    evaluate_dataset()
