import math
from dhundh.data_processing import features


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
