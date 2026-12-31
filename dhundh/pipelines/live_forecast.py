import datetime as dt
import math
from pathlib import Path

from dhundh import config
from dhundh.data_processing import features
from dhundh.models import lgbm
from dhundh.models import registry
from dhundh.models.calibration import apply_isotonic


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def parse_now(now):
    if isinstance(now, str):
        return dt.datetime.strptime(now, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo= dt.timezone.utc)
    return now


def issue_times(now=None, step_hours= 6, count= 4):
    now= parse_now(now or now_utc())
    now= now.astimezone(dt.timezone.utc) if now.tzinfo else now.replace(tzinfo=dt.timezone.utc)
    current= now.replace(hour=now.hour//step_hours*step_hours, minute= 0, second= 0, microsecond= 0)
    times= []
    for _ in range(count):
        times.append(current.strftime("%Y-%m-%dT%H:00:00Z"))
        current= current - dt.timedelta(hours= step_hours)
    return list(reversed(times))


def frame_from_rows(rows, upto=None):
    frame= {}
    for row in rows:
        key= row.get("time", None)
        if not key:
            continue
        if upto is not None and key> upto:
            continue
        entry= frame.setdefault(key, {})
        for var in row:
            if var== "time":
                continue
            value= row.get(var, None)
            if value is not None:
                entry[var]= value
    return frame


def load_model_for(models_dir, horizon):
    try:
        return registry.load_validated_horizon(models_dir, horizon)
    except Exception:
        return None, None


def run_live_forecast(now=None, locations=None, horizons=None, models_dir= "models", fetcher=None, model_loader=None):
    from pathlib import Path
    from dhundh.data_sources import open_meteo
    now= now or now_utc()
    if locations is None:
        locations= config.LIVE_LOCATIONS
    if horizons is None:
        horizons= config.LIVE_HORIZONS
    times= issue_times(now, count= 1)
    min_time= (dt.datetime.strptime(times[0], "%Y-%m-%dT%H:%M:%SZ")-dt.timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
    run_time= (dt.datetime.strptime(times[0], "%Y-%m-%dT%H:%M:%SZ")-dt.timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M")
    max_time= times[-1]
    records= []
    seen= set()
    metadata= registry.load_metadata(Path(models_dir)/"metadata.json")
    for location in locations:
        name, lat, lon= location[0], location[1], location[2]
        end_time= f"{max_time[:10]}T23:00:00Z"
        try:
            if fetcher is not None:
                rows= fetcher(lat= lat, lon= lon, start= min_time, end= end_time)
            else:
                rows= open_meteo.fetch_hourly(lat= lat, lon= lon, start= min_time, end= end_time, run_time= run_time)
        except Exception:
            records.append({"location": name, "error": "fetch_failed"})
            continue
        for issue in times:
            upto= frame_from_rows(rows, upto= issue)
            feature_rows= features.build_feature_frame(upto)
            row= next((item for item in feature_rows if item["time"]== issue),None)
            data_available= bool(row is not None and all(isinstance(row.get(var), (float, int)) and math.isfinite(row[var]) for var in lgbm.feature_names()))
            for horizon in horizons:
                target= features.shift_hour_key(issue, horizon)
                if target is None:
                    continue
                key= (name, issue, horizon)
                if key in seen:
                    continue
                seen.add(key)
                record= {
                    "location": name,
                    "issue_time": issue,
                    "target_time": target,
                    "horizon": horizon,
                    "model_version": None,
                    "probability": None,
                    "model_available": False,
                    "data_available": data_available,
                    "calibrated": False,
                    "threshold": None,
                    "input_source": "open-meteo-gfs",
                    "input_latitude": lat,
                    "input_longitude": lon,
                    "run_time": next((r.get("run_time") for r in rows if r.get("run_time")), None),
                    "lead_hours": 12 if fetcher is None else None,
                    "grid_latitude": next((r.get("grid_latitude") for r in rows if r.get("grid_latitude") is not None), None),
                    "grid_longitude": next((r.get("grid_longitude") for r in rows if r.get("grid_longitude") is not None), None),
                    "input_features": {var: row.get(var) for var in features.VARIABLES} if row is not None else None,
                }
                if row is not None and data_available:
                    loader= model_loader or (lambda name, horizon, models_dir: load_model_for(Path(models_dir), horizon))
                    booster, version= loader(name, horizon, models_dir)
                    if booster is not None:
                        try:
                            vector= lgbm.row_vector(row)
                            prob= float(booster.predict([vector])[0])
                            model_metadata= metadata.get("models", {}).get(str(horizon), metadata.get("models", {}).get(horizon, {}))
                            threshold= model_metadata.get("threshold")
                            if threshold is None:
                                threshold= 0.5
                            calibrated= apply_isotonic(model_metadata.get("calibrator"), prob)
                            if calibrated is not None:
                                prob= calibrated
                                record["calibrated"]= True
                            if 0<= prob<= 1:
                                record["probability"]= prob
                                record["threshold"]= threshold
                                record["model_available"]= True
                                record["model_version"]= version or metadata.get("version")
                            else:
                                record["error"]= "probability_out_of_range"
                        except Exception:
                            record["error"]= "prediction_failed"
                records.append(record)
    return records
