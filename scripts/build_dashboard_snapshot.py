import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dhundh import config


def load_winter_reports():
    path= Path(config.PROCESSED_DIR) / "winter_reports.json"
    if not path.exists():
        return []
    data= json.loads(path.read_text())
    if isinstance(data, dict):
        return list(data.values())
    return data


def aggregate_historical(reports):
    total_hours= sum(r.get("total_hours", 0) for r in reports)
    covered_hours= sum(r.get("covered_hours", 0) for r in reports)
    fog_hours= sum(r.get("fog_hours", 0) for r in reports)
    clear_hours= sum(r.get("clear_hours", 0) for r in reports)
    unknown_hours= sum(r.get("unknown_hours", 0) for r in reports)
    event_count= sum(len(r.get("fog_events", [])) for r in reports)
    zero_vis= sum(r.get("zero_visibility_observations", 0) for r in reports)
    coverage= round(covered_hours* 100.0/total_hours, 1) if total_hours else None
    return {
        "total_hours": total_hours,
        "covered_hours": covered_hours,
        "coverage_pct": coverage,
        "clear_hours": clear_hours,
        "fog_hours": fog_hours,
        "unknown_hours": unknown_hours,
        "fog_event_count": event_count,
        "zero_visibility_observations": zero_vis,
    }


def build_snapshot():
    reports= load_winter_reports()
    locations= []
    for name, lat, lon in config.LIVE_LOCATIONS:
        entry= {
            "name": name,
            "latitude": lat,
            "longitude": lon,
            "current_weather": {"available": False, "observed_at": None, "temperature": None, "dew_point": None, "wind_speed": None, "cloud_cover": None, "stale": True},
            "fog_probabilities": {"12h": None, "24h": None, "36h": None, "available": False},
            "forecast_hours": [],
            "alerts": [],
            "models": {"version": None, "available": False},
            "historical": None,
            "live": [],
            "verification": None,
        }
        seasons= reports
        if seasons:
            entry["historical"]= aggregate_historical(seasons)
            total_fog= sum(r.get("fog_hours", 0) for r in seasons)
            total_cov= sum(r.get("coverage_pct", 0) for r in seasons)
            entry["alerts"].append({"season": "2010-2023", "fog_hours": total_fog, "coverage_pct": round(total_cov/len(seasons), 1)})
        locations.append(entry)
    return {
        "locations": locations,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main():
    snapshot= build_snapshot()
    out= Path(__file__).resolve().parent.parent / "frontend" / "snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, indent= 1))


if __name__ == "__main__":
    main()
