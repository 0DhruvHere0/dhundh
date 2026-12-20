import math

from dhundh.data_processing import features
from dhundh.data_processing import build_feature_frame


def values(**overrides):
    data= {
     "t2m": 10.0,
     "d2m": 5.0,
     "u": 3.0,
     "v": 4.0,
     "blh": 500.0,
     "lcc": 2.0,
     "t925": 900.0,
     "t850": 850.0,
    }
    data.update(overrides)
    return data


def build_frame():
    frame= {}
    frame["2024-01-01T00:00:00Z"]= values()
    frame["2024-01-01T03:00:00Z"]= values(t2m= 12.0, d2m= 6.0, u= 0.0, v= 0.0, blh= 600.0, lcc= 3.0, t925= 890.0, t850= 830.0)
    frame["2024-01-01T06:00:00Z"]= values(t2m= 14.0, d2m= 8.0, u= 1.0, v= 1.0, blh= 700.0, lcc= 4.0, t925= 880.0, t850= 810.0)
    frame["2024-01-01T09:00:00Z"]= values(t2m= 16.0, d2m= None, u= 2.0, v= 2.0, blh= 800.0, lcc= 5.0, t925= 870.0, t850= None)
    frame["2024-01-01T12:00:00Z"]= values(t2m= 18.0, d2m= 10.0, u= 3.0, v= 4.0, blh= 900.0, lcc= 6.0, t925= 860.0, t850= 820.0)
    frame["2024-01-01T18:00:00Z"]= values(t2m= 20.0, d2m= 12.0, u= 0.0, v= 0.0, blh= 1000.0, lcc= 1.0, t925= 850.0, t850= 800.0)
    frame["2024-01-01T21:00:00Z"]= {var: 9999.0 for var in features.VARIABLES}
    frame["2024-01-02T00:00:00Z"]= {var: 9999.0 for var in features.VARIABLES}
    return frame


def test_parse_hour_key():
    assert features.parse_hour_key("2024-01-01T06:00:00Z")== ("2024-01-01", 6)
    assert features.parse_hour_key("2024-01-01T00:00:00Z")== ("2024-01-01", 0)
    assert features.parse_hour_key("2024-01-01T12:00:00Z")== ("2024-01-01", 12)
    assert features.parse_hour_key("2024-01-01T18:00:00Z")== ("2024-01-01", 18)
    assert features.parse_hour_key("not-a-time") is None


def test_variables_constant():
    assert features.VARIABLES== ["t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850"]


def test_row_keys():
    rows= build_feature_frame(build_frame())
    expected= {"time", "t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850", "dew_point_depression", "relative_humidity", "wind_speed", "boundary_layer_height", "low_cloud_cover", "inversion_strength", "pressure_diff", "hour_sin", "hour_cos", "doy_sin", "doy_cos"}
    for var in ["t2m", "d2m", "t850", "t925"]:
        expected.add("trend_3h_"+var)
        expected.add("trend_6h_"+var)
    assert set(rows[0])== expected


def test_first_hour_derived_features():
    rows= build_feature_frame(build_frame())
    r= {row["time"]: row for row in rows}["2024-01-01T00:00:00Z"]
    assert r["t2m"]== 10.0
    assert r["d2m"]== 5.0
    assert r["u"]== 3.0
    assert r["v"]== 4.0
    assert r["blh"]== 500.0
    assert r["lcc"]== 2.0
    assert r["t925"]== 900.0
    assert r["t850"]== 850.0
    assert r["dew_point_depression"]== 5.0
    assert abs(r["relative_humidity"]- features.relative_humidity(10.0, 5.0)) < 1e-9
    assert abs(r["wind_speed"]- 5.0) < 1e-9
    assert r["boundary_layer_height"]== 500.0
    assert r["low_cloud_cover"]== 2.0
    assert r["inversion_strength"]== -50.0
    assert r["pressure_diff"]== -50.0
    for var in ["t2m", "d2m", "t850", "t925"]:
        assert r["trend_3h_"+var] is None
        assert r["trend_6h_"+var] is None
    hour_cyclical= features.hour_cyclical(0)
    assert r["hour_sin"]== hour_cyclical["sin"]
    assert r["hour_cos"]== hour_cyclical["cos"]
    doy_cyclical= features.day_of_year_cyclical(features.day_of_year("2024-01-01"))
    assert r["doy_sin"]== doy_cyclical["sin"]
    assert r["doy_cos"]== doy_cyclical["cos"]


def test_trend_3h_and_6h_values():
    rows= build_feature_frame(build_frame())
    r= {row["time"]: row for row in rows}
    assert r["2024-01-01T03:00:00Z"]["trend_3h_t2m"]== 2.0
    assert r["2024-01-01T03:00:00Z"]["trend_3h_d2m"]== 1.0
    assert r["2024-01-01T03:00:00Z"]["trend_3h_t850"]== -20.0
    assert r["2024-01-01T03:00:00Z"]["trend_3h_t925"]== -10.0
    assert r["2024-01-01T03:00:00Z"]["trend_6h_t2m"] is None
    assert r["2024-01-01T06:00:00Z"]["trend_3h_t2m"]== 2.0
    assert r["2024-01-01T06:00:00Z"]["trend_3h_d2m"]== 2.0
    assert r["2024-01-01T06:00:00Z"]["trend_3h_t850"]== -20.0
    assert r["2024-01-01T06:00:00Z"]["trend_3h_t925"]== -10.0
    assert r["2024-01-01T06:00:00Z"]["trend_6h_t2m"]== 4.0
    assert r["2024-01-01T06:00:00Z"]["trend_6h_d2m"]== 3.0
    assert r["2024-01-01T06:00:00Z"]["trend_6h_t850"]== -40.0
    assert r["2024-01-01T06:00:00Z"]["trend_6h_t925"]== -20.0
    assert r["2024-01-01T12:00:00Z"]["trend_3h_t2m"]== 2.0
    assert r["2024-01-01T12:00:00Z"]["trend_3h_d2m"] is None
    assert r["2024-01-01T12:00:00Z"]["trend_3h_t850"] is None
    assert r["2024-01-01T12:00:00Z"]["trend_3h_t925"]== -10.0
    assert r["2024-01-01T18:00:00Z"]["trend_3h_t2m"] is None
    assert r["2024-01-01T18:00:00Z"]["trend_6h_t2m"]== 2.0
    assert r["2024-01-01T18:00:00Z"]["trend_6h_d2m"]== 2.0
    assert r["2024-01-01T18:00:00Z"]["trend_6h_t850"]== -20.0
    assert r["2024-01-01T18:00:00Z"]["trend_6h_t925"]== -10.0


def test_missing_values_propagate_as_none():
    rows= build_feature_frame(build_frame())
    r= {row["time"]: row for row in rows}["2024-01-01T09:00:00Z"]
    assert r["d2m"] is None
    assert r["t850"] is None
    assert r["dew_point_depression"] is None
    assert r["relative_humidity"] is None
    assert r["inversion_strength"] is None
    assert r["pressure_diff"] is None
    assert r["trend_3h_t2m"]== 2.0
    assert r["trend_3h_d2m"] is None
    assert r["trend_3h_t850"] is None
    assert r["trend_3h_t925"]== -10.0
    assert r["trend_6h_t2m"]== 4.0
    assert r["trend_6h_d2m"] is None
    assert r["trend_6h_t850"] is None
    assert r["trend_6h_t925"]== -20.0


def test_trends_use_only_past_data():
    frame= build_frame()
    rows= build_feature_frame(frame)
    trimmed= {k: v for k, v in frame.items() if k <= "2024-01-01T09:00:00Z"}
    rows_trimmed= build_feature_frame(trimmed)
    full= {row["time"]: row for row in rows}
    for row in rows_trimmed:
        assert row== full[row["time"]]


def test_issue_times_present():
    rows= build_feature_frame(build_frame())
    times= [row["time"] for row in rows]
    for t in ["2024-01-01T00:00:00Z", "2024-01-01T06:00:00Z", "2024-01-01T12:00:00Z", "2024-01-01T18:00:00Z"]:
        assert t in times


def test_frame_keys_normalized():
    frame= {
     "2024-01-01 00:00:00": values(),
     "2024-01-01T06:00:00Z": values(t2m= 14.0, d2m= 8.0, u= 1.0, v= 1.0, blh= 700.0, lcc= 4.0, t925= 880.0, t850= 810.0),
    }
    rows= build_feature_frame(frame)
    assert [row["time"] for row in rows]== ["2024-01-01T00:00:00Z", "2024-01-01T06:00:00Z"]


def test_empty_frame_entry_gives_none_values():
    rows= build_feature_frame({"2024-01-01T00:00:00Z": {}})
    assert len(rows)== 1
    row= rows[0]
    for var in features.VARIABLES:
        assert row[var] is None
    assert row["dew_point_depression"] is None
    assert row["relative_humidity"] is None
    assert row["wind_speed"] is None
    assert row["boundary_layer_height"] is None
    assert row["low_cloud_cover"] is None
    assert row["inversion_strength"] is None
    assert row["pressure_diff"] is None
