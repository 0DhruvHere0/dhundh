import json
import re
from pathlib import Path

SNAPSHOT= Path(__file__).resolve().parent.parent / "frontend" / "snapshot.json"

TIME_RE= re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:00:00Z$")

LOCATION_KEYS= {"name", "latitude", "longitude", "current_weather", "fog_probabilities", "forecast_hours", "alerts", "models", "historical", "live", "verification"}
WEATHER_KEYS= {"available", "observed_at", "temperature", "dew_point", "wind_speed", "cloud_cover", "stale"}
HISTORICAL_KEYS= {"total_hours", "covered_hours", "coverage_pct", "clear_hours", "fog_hours", "unknown_hours", "fog_event_count", "zero_visibility_observations"}


def test_snapshot_conforms_to_documented_contract():
    data= json.loads(SNAPSHOT.read_text())
    assert set(data)== {"locations", "generated_at"}
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", data["generated_at"])
    assert isinstance(data["locations"], list) and len(data["locations"])>= 1
    for location in data["locations"]:
        assert set(location)== LOCATION_KEYS
        assert isinstance(location["name"], str)
        assert isinstance(location["latitude"], float)
        assert isinstance(location["longitude"], float)
        assert set(location["current_weather"])== WEATHER_KEYS
        assert set(location["fog_probabilities"])== {"12h", "24h", "36h", "available"}
        assert isinstance(location["forecast_hours"], list)
        for key in location["forecast_hours"]:
            assert isinstance(key, str) and TIME_RE.match(key)
        assert isinstance(location["alerts"], list)
        assert isinstance(location["live"], list)
        assert location["verification"] is None
        assert isinstance(location["models"], dict)
        assert set(location["models"])== {"version", "available"}
        if not location["models"]["available"]:
            assert location["models"]["version"] is None
            assert all(location["fog_probabilities"][h] is None for h in ("12h", "24h", "36h"))
        if location["historical"] is not None:
            assert set(location["historical"])== HISTORICAL_KEYS


def test_snapshot_coordinates_match_config():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from dhundh import config
    data= json.loads(SNAPSHOT.read_text())
    for location in data["locations"]:
        assert location["latitude"]== config.OPEN_METEO_LAT
        assert location["longitude"]== config.OPEN_METEO_LON


def test_frontend_contains_all_contract_views_and_mounts():
    html= (SNAPSHOT.parent/"index.html").read_text()
    for element_id in ("forecast-map", "selected-location", "current-weather", "timeline", "alerts", "model-status", "historical-summary", "verification-summary", "summary-strip"):
        assert f'id="{element_id}"' in html
    for view in ("overview", "forecast", "historical", "performance", "about"):
        assert f'id="view-{view}"' in html
    assert 'src="app.js?' in html
    assert 'href="styles.css?' in html
