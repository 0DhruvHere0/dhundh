import json
import re
import sys
from pathlib import Path

TIME_RE= re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
LOCATION_KEYS= {"name", "latitude", "longitude", "current_weather", "fog_probabilities", "forecast_hours", "alerts", "models", "historical", "live", "verification"}
WEATHER_KEYS= {"available", "observed_at", "temperature", "dew_point", "wind_speed", "cloud_cover", "stale"}


def validate_snapshot(data):
    if set(data)!= {"locations", "generated_at"} or not TIME_RE.match(str(data["generated_at"])):
        raise ValueError("invalid snapshot root")
    if not isinstance(data["locations"], list) or not data["locations"]:
        raise ValueError("snapshot must contain at least one location")
    for location in data["locations"]:
        if set(location)-{"evaluation"}!= LOCATION_KEYS:
            raise ValueError(f"invalid location fields for {location.get('name', 'unknown')}")
        if "evaluation" in location:
            report= location["evaluation"]
            if not isinstance(report, dict) or any(h not in {"12", "24", "36"} or not isinstance(v, dict) or not isinstance(v.get("model"), dict) for h,v in report.items()):
                raise ValueError("invalid station evaluation")
        if set(location["current_weather"])!= WEATHER_KEYS:
            raise ValueError("invalid current_weather fields")
        if set(location["fog_probabilities"])!= {"12h", "24h", "36h", "available"}:
            raise ValueError("invalid fog_probabilities fields")
        for timestamp in location["forecast_hours"]:
            if not isinstance(timestamp, str) or not TIME_RE.match(timestamp):
                raise ValueError("invalid forecast hour")
        for record in location["live"]:
            probability= record.get("probability")
            if probability is not None and not 0<= float(probability)<=1:
                raise ValueError("probability outside 0-1")
    return True


def main():
    path= Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/"frontend"/"snapshot.json"
    validate_snapshot(json.loads(path.read_text()))
    print(f"valid snapshot: {path}")


if __name__=="__main__":
    main()
