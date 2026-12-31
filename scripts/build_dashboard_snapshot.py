import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dhundh import config


def load_winter_reports():
    path= Path(config.PROCESSED_DIR)/"winter_reports.json"
    if not path.exists():
        return []
    data= json.loads(path.read_text())
    return list(data.values()) if isinstance(data, dict) else data


def iso_timestamp(value):
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(value).replace("+00:00", "Z")


def aggregate_historical(reports):
    total_hours= sum(r.get("total_hours", 0) for r in reports)
    covered_hours= sum(r.get("covered_hours", 0) for r in reports)
    fog_hours= sum(r.get("fog_hours", 0) for r in reports)
    clear_hours= sum(r.get("clear_hours", 0) for r in reports)
    unknown_hours= sum(r.get("unknown_hours", 0) for r in reports)
    event_count= sum(len(r.get("fog_events", [])) for r in reports)
    zero_vis= sum(r.get("zero_visibility_observations", 0) for r in reports)
    coverage= round(covered_hours*100.0/total_hours, 1) if total_hours else None
    return {"total_hours": total_hours, "covered_hours": covered_hours, "coverage_pct": coverage, "clear_hours": clear_hours, "fog_hours": fog_hours, "unknown_hours": unknown_hours, "fog_event_count": event_count, "zero_visibility_observations": zero_vis}


def load_live_predictions():
    database_url= os.environ.get("DATABASE_URL") or os.environ.get("NEON_DATABASE_URL")
    if not database_url:
        return {}
    from sqlalchemy import select
    from dhundh import db
    engine= db.get_engine(database_url)
    records= {}
    with engine.connect() as connection:
        query= select(db.Station.name, db.Prediction.issue_time, db.Prediction.target_time, db.Prediction.horizon, db.Prediction.probability, db.Prediction.model_version, db.Prediction.threshold, db.VerificationResult.hit, db.VerificationResult.missed, db.VerificationResult.false_alarm, db.VerificationResult.correct_negative).outerjoin(db.VerificationResult, (db.VerificationResult.prediction_id==db.Prediction.id) & (db.VerificationResult.observed_at==db.Prediction.target_time)).join(db.Station, db.Station.id==db.Prediction.station_id).order_by(db.Prediction.issue_time)
        for row in connection.execute(query):
            outcome= next((name for name, flag in (("Hit", row.hit), ("Miss", row.missed), ("False alarm", row.false_alarm), ("Correct negative", row.correct_negative)) if flag==1), None)
            records.setdefault(row.name, []).append({"outcome": outcome, "location": row.name, "issue_time": iso_timestamp(row.issue_time), "target_time": iso_timestamp(row.target_time), "horizon": row.horizon, "model_version": row.model_version, "probability": row.probability, "threshold": row.threshold, "model_available": row.probability is not None, "data_available": True})
    return records


def build_snapshot():
    reports= load_winter_reports()
    live_predictions= load_live_predictions()
    locations= []
    for name, lat, lon in config.LIVE_LOCATIONS:
        entry= {"name": name, "latitude": lat, "longitude": lon, "current_weather": {"available": False, "observed_at": None, "temperature": None, "dew_point": None, "wind_speed": None, "cloud_cover": None, "stale": True}, "fog_probabilities": {"12h": None, "24h": None, "36h": None, "available": False}, "forecast_hours": [], "alerts": [], "models": {"version": None, "available": False}, "historical": None, "live": live_predictions.get(name, []), "verification": None}
        latest_by_horizon= {}
        for record in entry["live"]:
            horizon= record.get("horizon")
            if horizon not in latest_by_horizon or record.get("issue_time", "")>latest_by_horizon[horizon].get("issue_time", ""):
                latest_by_horizon[horizon]= record
        for horizon in config.LIVE_HORIZONS:
            record= latest_by_horizon.get(horizon)
            entry["fog_probabilities"][f"{horizon}h"]= record.get("probability") if record else None
        entry["fog_probabilities"]["available"]= any(entry["fog_probabilities"][f"{horizon}h"] is not None for horizon in config.LIVE_HORIZONS)
        entry["models"]["available"]= entry["fog_probabilities"]["available"]
        if entry["models"]["available"]:
            entry["models"]["version"]= next((record.get("model_version") for record in latest_by_horizon.values() if record.get("model_version")), None)
        evaluation_path= Path(__file__).resolve().parents[1]/"docs"/"evaluation-report.json"
        if name==config.STATION and evaluation_path.is_file():
            entry["evaluation"]= json.loads(evaluation_path.read_text())
        if reports and name==config.STATION:
            historical= aggregate_historical(reports)
            entry["historical"]= historical
            entry["alerts"].append({"season": "2010-2023", "fog_hours": historical["fog_hours"], "coverage_pct": historical["coverage_pct"]})
        locations.append(entry)
    return {"locations": locations, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def main():
    snapshot= build_snapshot()
    out= Path(__file__).resolve().parent.parent/"frontend"/"snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=out.parent, prefix="snapshot.", suffix=".tmp", delete=False) as handle:
        json.dump(snapshot, handle, indent=1)
        temporary= Path(handle.name)
    temporary.replace(out)


if __name__=="__main__":
    main()
