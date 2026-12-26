import pandas as pd

from dhundh.data_processing.training_data import build_horizon_frame
from dhundh.data_processing.training_data import build_training_frame

def weather_row(value):
    return {"t2m": value, "d2m": value- 2, "u": 1.0, "v": 2.0, "blh": 500.0, "lcc": 0.5, "t925": 280.0, "t850": 270.0}

def test_issue_times_and_target_alignment():
    era5= {f"2020-01-01T{hour:02d}:00:00Z": weather_row(10.0) for hour in range(0, 13, 6)}
    era5["2020-01-01T01:00:00Z"]= weather_row(99.0)
    visibility= {"2020-01-01T12:00:00Z": 900.0}
    frame= build_horizon_frame(era5, visibility, 12)
    assert list(frame["time"])== ["2020-01-01T00:00:00Z"]
    assert frame.iloc[0]["target_12h"]== 900.0
    assert frame.iloc[0]["label"]== 1

def test_unknown_target_is_dropped_not_clear():
    era5= {"2020-01-01T00:00:00Z": weather_row(10.0)}
    frame= build_horizon_frame(era5, {}, 12)
    assert frame.empty

def test_missing_feature_remains_missing():
    era5= {"2020-01-01T00:00:00Z": weather_row(10.0), "2020-01-01T12:00:00Z": weather_row(10.0)}
    era5["2020-01-01T00:00:00Z"]["t2m"]= None
    visibility= {"2020-01-01T12:00:00Z": 1200.0}
    frame= build_horizon_frame(era5, visibility, 12)
    assert pd.isna(frame.iloc[0]["t2m"])
    assert frame.iloc[0]["label"]== 0

def test_dataframe_input_and_all_targets():
    frame= pd.DataFrame([{"time": "2020-01-01T00:30:00Z", **weather_row(10.0)}, {"time": "2020-01-02T00:00:00Z", **weather_row(10.0)}, {"time": "2020-01-02T12:00:00Z", **weather_row(10.0)}])
    visibility= {"2020-01-01T12:00:00Z": 900.0, "2020-01-02T00:00:00Z": 900.0, "2020-01-02T12:00:00Z": 900.0}
    output= build_training_frame(frame, visibility)
    assert list(output["time"])== ["2020-01-01T00:00:00Z", "2020-01-02T00:00:00Z", "2020-01-02T12:00:00Z"]
    assert output.iloc[0]["target_12h"]== 900.0
