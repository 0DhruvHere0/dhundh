import datetime as dt

from dhundh.pipelines import live_forecast


def make_rows(now):
    rows= []
    base= dt.datetime.strptime(now, "%Y-%m-%dT%H:%M:%SZ")
    for hour in range(-72, 72):
        key= (base + dt.timedelta(hours= hour)).strftime("%Y-%m-%dT%H:00:00Z")
        rows.append({
            "time": key,
            "t2m": 20.0 + hour,
            "d2m": 10.0,
            "u": 1.0,
            "v": 2.0,
            "blh": 500.0,
            "lcc": 2.0,
            "t925": 280.0,
            "t850": 270.0,
        })
    return rows


class FakeBooster:
    def predict(self, X):
        import numpy as np
        return np.array([0.9])


def test_issue_times_step_six_hours():
    now= "2024-01-01T18:30:00Z"
    times= live_forecast.issue_times(now, count= 4)
    assert all(t.endswith("T00:00:00Z") or t.endswith("T06:00:00Z") or t.endswith("T12:00:00Z") or t.endswith("T18:00:00Z") for t in times)
    assert len(times)== 4
    assert times[0]== "2024-01-01T00:00:00Z"


def test_run_live_forecast_with_mocks():
    now= "2024-01-01T18:30:00Z"
    rows= make_rows(now)
    records= live_forecast.run_live_forecast(
        now= now,
        locations= [ ("VIDP", 38.0, 78.0) ],
        horizons= (12, ),
        models_dir= "models",
        fetcher= lambda ** kwargs: rows,
        model_loader= lambda name, horizon, models_dir: (FakeBooster(), "lightgbm-v1"),
    )
    assert len(records)== 1
    for record in records:
        assert record["model_available"] is True
        assert record["probability"] is not None
        assert record["model_version"]== "lightgbm-v1"
        assert record["data_available"] is True
        assert record["target_time"] is not None
        assert record["horizon"] in (12, )


def test_run_live_forecast_handles_fetch_failure():
    def bad_fetcher(** kwargs):
        raise RuntimeError("network down")
    records= live_forecast.run_live_forecast(
        now= "2024-01-01T18:30:00Z",
        locations= [ ("VIDP", 38.0, 78.0) ],
        horizons= (12, ),
        models_dir= "models",
        fetcher= bad_fetcher,
    )
    assert records[0]["location"]== "VIDP"
    assert records[0]["error"]== "fetch_failed"


def test_run_live_forecast_without_model_is_idempotent():
    now= "2024-01-01T18:30:00Z"
    rows= make_rows(now)
    records1= live_forecast.run_live_forecast(
        now= now,
        locations= [ ("VIDP", 38.0, 78.0) ],
        horizons= (12, ),
        models_dir= "models",
        fetcher= lambda ** kwargs: rows,
    )
    records2= live_forecast.run_live_forecast(
        now= now,
        locations= [ ("VIDP", 38.0, 78.0) ],
        horizons= (12, ),
        models_dir= "models",
        fetcher= lambda ** kwargs: rows,
    )
    assert records1== records2
    for record in records1:
        assert record["probability"] is None
        assert record["model_available"] is False


def test_run_live_forecast_marks_missing_issue_row_unavailable():
    records= live_forecast.run_live_forecast(
        now="2024-01-01T18:30:00Z",
        locations=[("VIDP",38.0,78.0)],
        horizons=(12,),
        models_dir="models",
        fetcher=lambda **kwargs: [],
    )
    assert len(records)== 1
    assert all(record["data_available"] is False for record in records)
    assert all(record["probability"] is None for record in records)

def test_missing_derived_feature_makes_issue_unavailable():
    rows= make_rows("2024-01-01T18:30:00Z")
    rows= [row for row in rows if int(row["time"][11:13]) in {0, 6, 12, 18}]
    records= live_forecast.run_live_forecast(
        now="2024-01-01T18:30:00Z",
        locations=[("VIDP",38.0,78.0)],
        horizons=(12,),
        models_dir="models",
        fetcher=lambda **kwargs: rows,
        model_loader=lambda name, horizon, models_dir: (FakeBooster(), "lightgbm-v1"),
    )
    assert all(record["data_available"] is False for record in records)
    assert all(record["probability"] is None for record in records)

def test_issue_times_round_to_utc_cycle():
    assert live_forecast.issue_times("2024-01-01T17:45:00Z", count=1)== ["2024-01-01T12:00:00Z"]
