from datetime import datetime, timedelta, timezone

import os
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dhundh import config, db
from dhundh.data_processing import observations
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
    with engine.connect() as connection:
        rows= list(connection.execute(select(db.Prediction, db.Station.name).join(db.Station, db.Station.id==db.Prediction.station_id).where(db.Prediction.target_time<=now).order_by(db.Prediction.target_time)))
    if not rows:
        print("verification: no due predictions")
        return
    start= min(utc(row.Prediction.target_time) for row in rows).strftime("%Y-%m-%dT%H:00:00Z")
    end=(max(utc(row.Prediction.target_time) for row in rows)+timedelta(hours=1)).strftime("%Y-%m-%dT%H:00:00Z")
    hourly= observations.load_hourly(start, end, station=config.STATION, network=config.NETWORK)
    counts={"hit":0, "missed":0, "false_alarm":0, "correct_negative":0, "unknown":0}
    for row in rows:
        prediction=row.Prediction
        actual= hourly.get(timestamp(prediction.target_time))
        label= None if prediction.probability is None else int(prediction.probability>= (prediction.threshold if prediction.threshold is not None else .5))
        if actual is None or label is None:
            counts["unknown"]+=1
            continue
        fog= classify(actual)=="fog"
        key="hit" if label and fog else "missed" if not label and fog else "false_alarm" if label else "correct_negative"
        counts[key]+=1
        db.add_verification(prediction.id, prediction.target_time, hit=int(key=="hit"), missed=int(key=="missed"), false_alarm=int(key=="false_alarm"), correct_negative=int(key=="correct_negative"))
    print(f"verification: {counts}")


if __name__=="__main__":
    main()
