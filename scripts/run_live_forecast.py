import os
from datetime import datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dhundh import config, db
from dhundh.pipelines.live_forecast import run_live_forecast


def parse_timestamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def main():
    if not (os.environ.get("DATABASE_URL") or os.environ.get("NEON_DATABASE_URL")):
        print("live inference skipped: DATABASE_URL or NEON_DATABASE_URL is not configured")
        return
    engine= db.init_db()
    models_dir= os.environ.get("DHUNDH_MODELS_DIR", "models")
    records= run_live_forecast(models_dir=models_dir)
    stations= {}
    for name, latitude, longitude in config.LIVE_LOCATIONS:
        stations[name]= db.add_station(name, latitude, longitude)
    written= 0
    unavailable= 0
    failed= 0
    for record in records:
        if record.get("error"):
            failed+= 1
            continue
        station= stations.get(record["location"])
        if station is None:
            failed+= 1
            continue
        input_values= record.get("input_features") or {}
        db.add_forecast_input(station, parse_timestamp(record["issue_time"]), t2m= input_values.get("t2m"), d2m= input_values.get("d2m"), u= input_values.get("u"), v= input_values.get("v"), blh= input_values.get("blh"), lcc= input_values.get("lcc"), source= record.get("input_source"))
        if record.get("probability") is None:
            unavailable+= 1
            continue
        provenance= {"source": record.get("input_source"), "run_time": record.get("run_time"), "lead_hours": record.get("lead_hours"), "latitude": record.get("input_latitude"), "longitude": record.get("input_longitude"), "grid_latitude": record.get("grid_latitude"), "grid_longitude": record.get("grid_longitude"), "features": input_values, "calibrated": record.get("calibrated", False)}
        db.add_prediction(station, parse_timestamp(record["issue_time"]), parse_timestamp(record["target_time"]), record["horizon"], record.get("probability"), record.get("threshold"), record.get("model_version"), provenance)
        written+= 1
    engine.dispose()
    print(f"predictions={written} unavailable={unavailable} failures={failed}")
    if failed:
        raise SystemExit(1)


if __name__=="__main__":
    main()
