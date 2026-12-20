import dhundh.data_sources.iem_asos as client
from dhundh.data_processing import observations


def test_load_rows_filters_by_window(monkeypatch):
    rows= [
     {"station": "VIDP", "valid": "2019-10-01 00:00", "vsby": "1/2SM", "metar": "VIDP 000000Z 00000KT"},
     {"station": "VIDP", "valid": "2019-10-02 00:00", "vsby": "1SM", "metar": "VIDP 000000Z 00000KT"},
     {"station": "VIDP", "valid": "2019-10-05 00:00", "vsby": "2SM", "metar": "VIDP 000000Z 00000KT"},
    ]
    monkeypatch.setattr(client, "fetch_observations", lambda *a, **k: rows)
    out= observations.load_rows("2019-10-01T00:00:00Z", "2019-10-03T00:00:00Z")
    assert len(out)== 2
    assert out[0]["valid"]== "2019-10-01 00:00"
    assert out[1]["valid"]== "2019-10-02 00:00"


def test_load_hourly_min_visibility(monkeypatch):
    rows= [
     {"station": "VIDP", "valid": "2019-10-01 00:05", "vsby": "2SM", "metar": "VIDP 000000Z 00000KT"},
     {"station": "VIDP", "valid": "2019-10-01 00:35", "vsby": "1/2SM", "metar": "VIDP 000000Z 00000KT"},
    ]
    monkeypatch.setattr(client, "fetch_observations", lambda *a, **k: rows)
    hourly= observations.load_hourly("2019-10-01T00:00:00Z", "2019-10-01T01:00:00Z")
    assert list(hourly)== ["2019-10-01T00:00:00Z"]
    assert abs(hourly["2019-10-01T00:00:00Z"]- 804.672) < 1e-6


def test_count_zero_visibility():
    rows= [
     {"vsby": "0.00"},
     {"vsby": "1/2SM"},
     {"vsby": "0.0"},
     {"vsby": None},
    ]
    assert observations.count_zero_visibility(rows)== 1
