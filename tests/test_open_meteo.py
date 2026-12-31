import pytest

from dhundh.data_sources import open_meteo


def test_gfs_rejects_unexpected_units(monkeypatch):
    monkeypatch.setattr(open_meteo, "fetch_json", lambda url: {"hourly_units": {"temperature_2m": "°F"}})
    with pytest.raises(ValueError, match="Unexpected GFS unit"):
        open_meteo.fetch_hourly(28.5, 77, "2020-01-01", "2020-01-01", vars= ["temperature_2m"])

def test_single_run_request_preserves_initialization(monkeypatch):
    urls= []
    def response(url):
        urls.append(url)
        return {"hourly_units": {"temperature_2m": "°C"}, "hourly": {"time": ["2024-01-01T12:00"], "temperature_2m": [10]}}
    monkeypatch.setattr(open_meteo, "fetch_json", response)
    rows= open_meteo.fetch_hourly(28.5, 77, "2024-01-01", "2024-01-02", vars= ["temperature_2m"], run_time= "2024-01-01T00:00")
    assert "single-runs-api.open-meteo.com" in urls[0]
    assert "models=gfs_global" in urls[0]
    assert "run=2024-01-01T00%3A00" in urls[0]
    assert rows[0]["run_time"]=="2024-01-01T00:00"


def test_build_query_uses_provider_variables_and_dates():
    url=open_meteo.build_query(
        28.56667,
        77.11667,
        "2026-12-19T18:00:00Z",
        "2026-12-20T23:00:00Z",
        ["temperature_2m"]
    )
    assert "start_date=2026-12-19" in url
    assert "end_date=2026-12-20" in url
    assert "wind_speed_unit=ms" in url
    assert "timezone=GMT" in url


def test_fetch_hourly_parses_array_series_and_maps_features(monkeypatch):
    payload={
        "hourly_units": dict(open_meteo.EXPECTED_UNITS),
        "hourly": {
            "time":["2026-12-19T18:00"],
            "temperature_2m":[12.5],
            "dew_point_2m":[8.0],
            "wind_speed_10m":[3.0],
            "wind_direction_10m":[180.0],
            "boundary_layer_height":[400.0],
            "cloud_cover_low":[20.0],
            "temperature_925hPa":[8.5],
            "temperature_850hPa":[5.0],
        }
    }
    monkeypatch.setattr(open_meteo,"fetch_json",lambda url: payload)
    rows=open_meteo.fetch_hourly(
        lat=28.56667,
        lon=77.11667,
        start="2026-12-19T18:00:00Z",
        end="2026-12-19T18:00:00Z",
        vars=list(payload["hourly"])[1:]
    )
    assert rows[0]["time"]== "2026-12-19T18:00:00Z"
    assert rows[0]["t2m"]== 12.5
    assert rows[0]["d2m"]== 8.0
    assert rows[0]["blh"]== 400.0
    assert rows[0]["lcc"]== 0.2
    assert rows[0]["t925"]== 8.5
    assert rows[0]["t850"]== 5.0
    assert abs(rows[0]["u"])<1e-9
    assert rows[0]["v"]== 3.0
