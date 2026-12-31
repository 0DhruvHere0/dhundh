import math
from dhundh.data_processing import features

def test_hour_keys_convert_offsets_to_utc():
    assert features.normalize_hour_key("2020-01-01T05:30:00+05:30")== "2020-01-01T00:00:00Z"
    assert features.normalize_hour_key("2020-01-01T00:00:00-04:00")== "2020-01-01T04:00:00Z"
    assert features.normalize_hour_key("2020-02-31T00:00:00Z") is None

def test_nonfinite_weather_does_not_create_humidity_or_trends():
    rows= features.build_feature_frame({
        "2020-01-01T00:00:00Z": {"t2m": 10.0, "d2m": 8.0},
        "2020-01-01T03:00:00Z": {"t2m": float("nan"), "d2m": 8.0, "u": float("inf"), "v": 1.0},
    })
    assert rows[1]["relative_humidity"] is None
    assert rows[1]["wind_speed"] is None
    assert rows[1]["trend_3h_t2m"] is None


def test_dew_point_temperature_roundtrip():
    td= features.dew_point_temperature(10.0, 50.0)
    assert td is not None
    assert abs(features.relative_humidity(10.0, td)- 50.0) < 1e-6


def test_dew_point_depression():
    assert abs(features.dew_point_depression(10.0, 5.0)- 5.0) < 1e-9
    assert features.dew_point_depression(None, 5.0) is None

def test_relative_humidity_at_saturation_is_100_percent():
    assert features.relative_humidity(10.0, 10.0)== 100.0


def test_wind_speed():
    assert abs(features.wind_speed(3.0, 4.0)- 5.0) < 1e-9
    assert features.wind_speed(None, 4.0) is None


def test_tendency():
    assert features.tendency([1.0, 2.0, 3.0], 1)== 1.0
    assert features.tendency([1.0], 1) is None
    assert features.tendency([1.0, 2.0], 2) is None


def test_hourly_cyclical_sums_to_one():
    c= features.hour_cyclical(6)
    assert abs(c["sin"]**2 + c["cos"]**2 - 1.0) < 1e-9
