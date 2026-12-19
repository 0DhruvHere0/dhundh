import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from dhundh.data_processing import metar


def test_observation_time_accepts_space_and_t_separator():
    row={"valid":"2019-10-01 05:07"}
    assert metar.observation_time(row)== "2019-10-01T05:07:00Z"
    row={"valid":"2019-10-01T05:07"}
    assert metar.observation_time(row)== "2019-10-01T05:07:00Z"


def test_malformed_present_valid_does_not_fall_back():
    row={
        "valid":"not-a-timestamp",
        "metar":"VIDP 150000Z 00000KT"
    }
    assert metar.observation_time(row) is None


def test_observation_time_falls_back_when_valid_is_empty():
    row={
        "valid":"",
        "metar":"VIDP 150000Z 00000KT"
    }
    assert metar.observation_time(row)== "15:00:00Z"


def test_decimal_and_fractional_visibility_are_converted_to_metres():
    assert abs(metar.parse_visibility({"vsby":"2.17"})-2.17*1609.344)<1e-9
    assert abs(metar.parse_visibility({"vsby":"1/2SM"})-804.672)<1e-9
    assert abs(metar.parse_visibility({"vsby":"2 1/2SM"})-4023.36)<1e-9


def test_visibility_missing_and_zero_are_unknown():
    for value in (None,"","M","0.00"):
        assert metar.parse_visibility({"vsby":value}) is None


def test_hourly_resample_keeps_minimum_valid_visibility():
    rows=[
        {"valid":"2019-10-01 05:05","vsby":"2SM"},
        {"valid":"2019-10-01T05:35","vsby":"1/2SM"},
    ]
    result= metar.hourly_resample(rows)
    assert len(result)== 1
    assert result[0]["time"]== "2019-10-01T05:00:00Z"
    assert abs(result[0]["visibility_m"]-804.672)<1e-9


def test_unknown_only_hour_is_retained():
    rows=[{"valid":"2019-10-01 05:05","vsby":"M"}]
    assert metar.hourly_resample(rows)== [
        {"time":"2019-10-01T05:00:00Z","visibility_m":None}
    ]


def test_rows_without_usable_timestamps_are_skipped():
    rows=[
        {"valid":"bad","metar":"VIDP 150000Z","vsby":"1SM"},
        {"valid":None,"metar":"no-time","vsby":"1SM"},
        {"valid":"","metar":"VIDP 150000Z","vsby":"1SM"},
    ]
    result= metar.hourly_resample(rows)
    assert len(result)== 1
    assert result[0]["time"]== "15:00:00Z"

def test_zero_visibility_identifies_only_exact_zero():
    assert metar.zero_visibility({"vsby": "0.00"}) is True
    assert metar.zero_visibility({"vsby": "0.0"}) is False
    assert metar.zero_visibility({"vsby": "1/2SM"}) is False
    assert metar.zero_visibility({"vsby": None}) is False
    assert metar.zero_visibility({}) is False

def test_zero_visibility_rows_stay_unknown_in_hourly():
    rows=[{"valid":"2019-10-01 05:05","vsby":"0.00"}]
    result= metar.hourly_resample(rows)
    assert len(result)== 1
    assert result[0]["visibility_m"] is None
