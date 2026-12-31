from datetime import datetime, timedelta, timezone

import os
from collections import defaultdict
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dhundh import config, db
from dhundh.data_processing import observations
from dhundh.evaluation.verification import prediction_label
from dhundh.evaluation.verification import verify_predictions
from dhundh.pipelines.metar_audit import classify


def utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def timestamp(value):
    return utc(value).strftime("%Y-%m-%dT%H:00:00Z")


def main():
    if not (os.environ.get("DATABASE_URL") or os.environ.get("NEON_DATABASE_URL")):
        print("verification skipped: DATABASE_URL or NEON_DATABASE_URL is not configured")
        return
    engine= db.get_engine()
    now=datetime.now(timezone.utc)
    with Session(engine) as session:
        rows= list(session.execute(select(db.Prediction, db.Station.name).join(db.Station, db.Station.id==db.Prediction.station_id).where(db.Prediction.target_time<=now-timedelta(hours=1)).order_by(db.Prediction.target_time)))
    if not rows:
        print("verification: no due predictions")
        return
    groups= defaultdict(list)
    for prediction, station_name in rows:
        groups[(station_name, prediction.horizon, prediction.model_version)].append(prediction)
    report= []
    for (station, horizon, version), predictions in groups.items():
        start= min(utc(prediction.issue_time) for prediction in predictions).strftime("%Y-%m-%dT%H:00:00Z")
        end=(max(utc(prediction.target_time) for prediction in predictions)+timedelta(hours=1)).strftime("%Y-%m-%dT%H:00:00Z")
        hourly= observations.load_hourly(start, end, station=station, network=config.NETWORK)
        observations_by_hour= {key: classify(value) if value is not None else None for key, value in hourly.items()}
        records= [{"issue_time": timestamp(p.issue_time), "target_time": timestamp(p.target_time), "probability": p.probability, "threshold": p.threshold} for p in predictions]
        report.append({"station": station, "horizon": horizon, "model_version": version, "metrics": verify_predictions(records, observations_by_hour)})
        for prediction, record in zip(predictions, records):
            actual= observations_by_hour.get(record["target_time"])
            label= prediction_label(record)
            if actual not in ("fog", "clear") or label is None:
                continue
            fog= actual== "fog"
            db.add_verification(prediction.id, prediction.target_time, hit=int(label==1 and fog), missed=int(label==0 and fog), false_alarm=int(label==1 and not fog), correct_negative=int(label==0 and not fog))
    print(f"verification: {report}")
    engine.dispose()


if __name__=="__main__":
    main()
