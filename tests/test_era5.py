import numpy as np
import pytest
import requests
import dhundh.data_sources.era5 as source
from dhundh import config
from dhundh.data_processing import era5 as proc

CSV_TEXT= "time,t2m,d2m,u,v,blh,lcc,t925,t850\n" \
 "2020-01-01T00:00:00Z,10.5,8.0,1.5,2.5,500.0,1.0,-10.0,-20.0\n" \
 "2020-01-01T01:00:00Z,,,,,,\n" \
 "2020-01-01T02:00:00Z,-5.0,-8.0,0.0,0.0,300.0,0.0,-15.0,-25.0\n"


def sample_rows():
    return [
     {"time": "2020-01-01T00:00:00Z", "t2m": "10.5", "d2m": "8.0", "u": "1.5", "v": "2.5", "blh": "500.0", "lcc": "1.0", "t925": "-10.0", "t850": "-20.0", "latitude": 38.0, "longitude": 78.0},
     {"time": "2020-01-01T01:00:00Z", "t2m": "", "d2m": "", "u": "", "v": "", "blh": "", "lcc": "", "t925": "", "t850": "", "latitude": 38.0, "longitude": 78.0},
     {"time": "2020-01-01T02:00:00Z", "t2m": "-5.0", "d2m": "-8.0", "u": "0.0", "v": "0.0", "blh": "300.0", "lcc": "0.0", "t925": "-15.0", "t850": "-25.0", "latitude": 38.0, "longitude": 78.0},
    ]


def test_build_query():
    url= source.build_query(38.0, 78.0, "2010-11-01T00:00:00Z", "2024-03-01T00:00:00Z", config.ERA5_VARS)
    assert url== "https://cds.climate.copernicus.eu/api/v2/data?lat=38.0&lon=78.0&start=2010-11-01T00:00:00Z&end=2024-03-01T00:00:00Z&var=t2m,d2m,u,v,blh,lcc,t925,t850"
    assert "lat=38.0" in url
    assert "lon=78.0" in url
    assert "start=2010-11-01T00:00:00Z" in url
    assert "end=2024-03-01T00:00:00Z" in url
    assert "var=t2m,d2m,u,v,blh,lcc,t925,t850" in url


def test_cache_path_for():
    path= source.cache_path_for(38.0, 78.0, "2010-11-01T00:00:00Z", "2024-03-01T00:00:00Z", config.ERA5_VARS)
    assert path.name== "era5_38.0_78.0_2010-11-01T00:00:00Z_2024-03-01T00:00:00Z_t2m_d2m_u_v_blh_lcc_t925_t850.csv"
    path= source.cache_path_for(38.0, 78.0, "2010-11-01T00:00:00Z", "2024-03-01T00:00:00Z", ["t2m"])
    assert path.name== "era5_38.0_78.0_2010-11-01T00:00:00Z_2024-03-01T00:00:00Z_t2m.csv"


def test_parse_time():
    assert proc.parse_time("2020-01-01T00:00:00Z")== "2020-01-01T00:00:00Z"
    assert proc.parse_time("2020-01-01T05:30:00Z")== "2020-01-01T05:00:00Z"
    assert proc.parse_time("2020-01-01 05:30")== "2020-01-01T05:00:00Z"
    assert proc.parse_time(None) is None


def test_to_float_and_row_time():
    assert proc.to_float("1.5")== 1.5
    assert np.isnan(proc.to_float(""))
    assert np.isnan(proc.to_float(None))
    assert np.isnan(proc.to_float("M"))
    row= {"time": "2020-01-01T00:00:00Z", "t2m": "1.0"}
    assert proc.row_time(row)== "2020-01-01T00:00:00Z"
    row= {"valid": "2020-01-01 03:00"}
    assert proc.row_time(row)== "2020-01-01T03:00:00Z"


def test_fetch_csv_cache_and_auth(monkeypatch, tmp_path):
    class R:
        status_code= 200
        text= "a,b\n1,2"
    monkeypatch.setenv("CDS_API_TOKEN", "tok")
    captured= {}
    def fake_get(url, timeout, headers=None):
        captured["headers"]= headers
        return R()
    monkeypatch.setattr(source.requests, "get", fake_get)
    monkeypatch.setattr(source, "throttle", lambda: None)
    path= tmp_path/"c.csv"
    text= source.fetch_csv("http://x", path)
    assert text== "a,b\n1,2"
    assert captured["headers"]== {"Authorization": "Bearer tok"}
    assert path.exists()
    calls= [0]
    def fail_get(url, timeout, headers=None):
        calls[0]+= 1
        raise AssertionError("should use cache")
    monkeypatch.setattr(source.requests, "get", fail_get)
    text= source.fetch_csv("http://x", path)
    assert text== "a,b\n1,2"
    assert calls[0]== 0


def test_fetch_csv_retries_on_connection_error(monkeypatch, tmp_path):
    class R:
        status_code= 200
        text= "a,b\n1,2"
    state= [0]
    def fake_get(url, timeout, headers=None):
        state[0]+= 1
        if state[0]< 3:
            raise requests.ConnectionError("reset")
        return R()
    monkeypatch.setattr(source.requests, "get", fake_get)
    monkeypatch.setattr(source, "throttle", lambda: None)
    text= source.fetch_csv("http://x", tmp_path/"c.csv")
    assert text== "a,b\n1,2"
    assert (tmp_path/"c.csv").exists()


def test_fetch_csv_raises_after_attempts(monkeypatch, tmp_path):
    def fake_get(url, timeout, headers=None):
        raise requests.ConnectionError("reset")
    monkeypatch.setattr(source.requests, "get", fake_get)
    monkeypatch.setattr(source, "throttle", lambda: None)
    with pytest.raises(RuntimeError):
        source.fetch_csv("http://x", tmp_path/"c.csv")


def test_fetch_csv_http_error(monkeypatch, tmp_path):
    class R:
        status_code= 500
    monkeypatch.setattr(source.requests, "get", lambda url, timeout, headers=None: R())
    monkeypatch.setattr(source, "throttle", lambda: None)
    with pytest.raises(RuntimeError) as e:
        source.fetch_csv("http://x", tmp_path/"c.csv")
    assert "HTTP 500" in str(e.value)


def test_fetch_hourly_http(monkeypatch, tmp_path):
    class R:
        status_code= 200
        text= CSV_TEXT
    urls= []
    def fake_get(url, timeout, headers=None):
        urls.append(url)
        return R()
    monkeypatch.setattr(source.requests, "get", fake_get)
    monkeypatch.setattr(source, "throttle", lambda: None)
    rows= source.fetch_hourly(lat=38.0, lon=78.0, start="2020-01-01T00:00:00Z", end="2020-01-02T00:00:00Z", vars=config.ERA5_VARS, cache_dir=str(tmp_path))
    assert len(rows)== 3
    assert rows[0]["time"]== "2020-01-01T00:00:00Z"
    assert rows[0]["t2m"]== "10.5"
    assert rows[0]["latitude"]== 38.0
    assert rows[0]["longitude"]== 78.0
    assert "lat=38.0" in urls[0]
    assert "var=t2m,d2m,u,v,blh,lcc,t925,t850" in urls[0]
    rows= source.fetch_hourly(lat=38.0, lon=78.0, start="2020-01-01T00:00:00Z", end="2020-01-02T00:00:00Z", vars=config.ERA5_VARS, cache_dir=str(tmp_path))
    assert len(rows)== 3


def test_load_dataset(monkeypatch):
    monkeypatch.setattr(source, "fetch_hourly", lambda **k: sample_rows())
    ds= proc.load_dataset()
    assert set(ds.data_vars)== set(config.ERA5_VARS)
    assert list(ds.time.values)== ["2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z", "2020-01-01T02:00:00Z"]
    assert ds.t2m.values[0]== 10.5
    assert np.isnan(ds.t2m.values[1])
    assert ds.u.values[0]== 1.5
    assert ds.blh.attrs["units"]== "m"
    assert ds.u.attrs["units"]== "m/s"
    assert ds.lcc.attrs["units"]== "1.0"
    assert "source" in ds.attrs


def test_load_dataset_filters_window(monkeypatch):
    rows= sample_rows() + [ {"time": "2019-01-01T00:00:00Z", "t2m": "1.0"} ]
    monkeypatch.setattr(source, "fetch_hourly", lambda **k: rows)
    ds= proc.load_dataset(start="2020-01-01T00:00:00Z", end="2020-01-02T00:00:00Z")
    assert list(ds.time.values)== ["2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z", "2020-01-01T02:00:00Z"]


def test_save_dataset(monkeypatch, tmp_path):
    monkeypatch.setattr(source, "fetch_hourly", lambda **k: sample_rows())
    ds= proc.load_dataset()
    path= tmp_path/"out"/"era5.parquet"
    proc.save_dataset(ds, path)
    assert path.exists()
    import pandas as pd
    frame= pd.read_parquet(path)
    assert "t2m" in frame.columns
