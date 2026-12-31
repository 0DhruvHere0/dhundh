import numpy as np
import pandas as pd
import xarray as xr
import json
import pytest

import dhundh.data_sources.era5 as source
from dhundh import config
from dhundh.data_processing import era5 as proc

def test_build_request_uses_current_cds_shape():
    request= source.build_request(28.56667, 77.11667, "2020-01-01T00:00:00Z", "2020-01-02T23:00:00Z", ["2m_temperature"], [925, 850])
    assert request["product_type"]== ["reanalysis"]
    assert request["variable"]== ["2m_temperature"]
    assert request["pressure_level"]== ["925", "850"]
    assert request["year"]== ["2020"]
    assert request["month"]== ["01"]
    assert request["day"]== ["01", "02"]
    assert request["time"][0]== "00:00"
    assert request["time"][-1]== "23:00"
    assert request["data_format"]== "netcdf"

def test_month_chunks_are_non_overlapping():
    chunks= list(source.month_chunks("2020-01-31T00:00:00Z", "2020-02-02T03:00:00Z"))
    assert chunks[0][0].day== 31
    assert chunks[0][1].day== 31
    assert chunks[1][0].day== 1
    assert chunks[1][1].day== 2

def test_required_month_chunks_only_include_configured_winter_windows():
    chunks= source.required_month_chunks(config.ERA5_START, config.ERA5_END)
    assert len(chunks)== 70
    assert all(chunk_start.month in {1, 2, 3, 11, 12} for chunk_start, _ in chunks)
    assert not any(chunk_start.month in {4, 5, 6, 7, 8, 9, 10} for chunk_start, _ in chunks)

def test_download_request_is_resumable(tmp_path, monkeypatch):
    calls= []
    class Client:
        request_id= "mock-id"
        def submit(self, dataset, request):
            calls.append((dataset, request))
            return self
        def download(self, target):
            xr.Dataset({"t2m": (("time",), [10.0])}, coords= {"time": pd.date_range("2020-01-01", periods= 1)}).to_netcdf(target)
    monkeypatch.setattr(source, "throttle", lambda: None)
    target= tmp_path/"file.nc"
    manifest= tmp_path/"manifest.json"
    source.download_request("dataset", {"x": 1}, target, client_factory= lambda: Client(), manifest_path= manifest)
    source.download_request("dataset", {"x": 1}, target, client_factory= lambda: Client(), manifest_path= manifest)
    assert len(calls)== 1
    assert source.validate_netcdf(target) is True

def test_validate_netcdf_rejects_invalid_and_accepts_required_variables(tmp_path):
    invalid= tmp_path/"invalid.nc"
    invalid.write_bytes(b"not netcdf")
    assert source.validate_netcdf(invalid, ["t2m"]) is False
    valid= xr.Dataset({"t2m": (("time", "latitude", "longitude"), np.array([[[10.0]]]))}, coords= {"time": pd.date_range("2020-01-01", periods= 1), "latitude": [28.5], "longitude": [77.0]})
    valid_path= tmp_path/"valid.nc"
    valid.to_netcdf(valid_path)
    assert source.validate_netcdf(valid_path, ["t2m"]) is True
    assert source.validate_netcdf(valid_path, ["d2m"]) is False

def test_validate_netcdf_accepts_cds_valid_time_coordinate(tmp_path):
    valid= xr.Dataset({"t2m": (("valid_time", "latitude", "longitude"), np.array([[[10.0]]]))}, coords= {"valid_time": pd.date_range("2020-01-01", periods= 1), "latitude": [28.5], "longitude": [77.0]})
    path= tmp_path/"cds.nc"
    valid.to_netcdf(path)
    assert source.validate_netcdf(path, ["t2m"]) is True

def test_validate_netcdf_rejects_missing_pressure_levels(tmp_path):
    valid= xr.Dataset({"t": (("valid_time", "pressure_level", "latitude", "longitude"), np.ones((1, 1, 1, 1)))}, coords= {"valid_time": pd.date_range("2020-01-01", periods= 1), "pressure_level": [925], "latitude": [28.5], "longitude": [77.0]})
    path= tmp_path/"pressure.nc"
    valid.to_netcdf(path)
    assert source.validate_netcdf(path, ["t"], [925, 850]) is False

def test_validate_netcdf_rejects_incomplete_or_duplicate_hours(tmp_path):
    path= tmp_path/"hours.nc"
    dataset= xr.Dataset({"t2m": ("time", [280.0, 281.0])}, coords= {"time": pd.to_datetime(["2020-01-01T00:00:00", "2020-01-01T02:00:00"])})
    dataset.to_netcdf(path)
    assert not source.validate_netcdf(path, ["t2m"], start= "2020-01-01T00:00:00Z", end= "2020-01-01T02:00:00Z")
    dataset= dataset.assign_coords(time= pd.to_datetime(["2020-01-01T00:00:00", "2020-01-01T00:00:00"]))
    dataset.to_netcdf(path)
    assert not source.validate_netcdf(path, ["t2m"], start= "2020-01-01T00:00:00Z", end= "2020-01-01T00:00:00Z")

def test_netcdf_rows_accepts_cds_valid_time_coordinate(tmp_path):
    times= pd.date_range("2020-01-01", periods= 1, freq= "h")
    single= xr.Dataset({"t2m": (("valid_time", "latitude", "longitude"), np.array([[[10.0]]])), "d2m": (("valid_time", "latitude", "longitude"), np.array([[[8.0]]])), "u10": (("valid_time", "latitude", "longitude"), np.array([[[1.0]]])), "v10": (("valid_time", "latitude", "longitude"), np.array([[[2.0]]])), "blh": (("valid_time", "latitude", "longitude"), np.array([[[500.0]]])), "lcc": (("valid_time", "latitude", "longitude"), np.array([[[0.5]]]))}, coords= {"valid_time": times, "latitude": [28.5], "longitude": [77.0]})
    pressure= xr.Dataset({"t": (("valid_time", "pressure_level", "latitude", "longitude"), np.array([[[[280.0]], [[270.0]]]]))}, coords= {"valid_time": times, "pressure_level": [925, 850], "latitude": [28.5], "longitude": [77.0]})
    single_path= tmp_path/"single.nc"
    pressure_path= tmp_path/"pressure.nc"
    single.to_netcdf(single_path)
    pressure.to_netcdf(pressure_path)
    rows= source._netcdf_rows(single_path, pressure_path, 28.56667, 77.11667, "2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z")
    assert rows[0]["time"]== "2020-01-01T00:00:00Z"

def test_fetch_hourly_missing_cache_never_downloads(tmp_path, monkeypatch):
    calls= []
    monkeypatch.setattr(source, "download_request", lambda *args, **kwargs: calls.append(args))
    try:
        source.fetch_hourly(start="2020-01-01T00:00:00Z", end="2020-01-01T01:00:00Z", cache_dir= tmp_path)
    except FileNotFoundError as error:
        assert "download_era5.py" in str(error)
        assert "2020-01-01" in str(error)
    else:
        raise AssertionError("missing cache should fail before download")
    assert calls== []

def test_invalid_cached_files_are_reported_as_missing(tmp_path):
    single= source.cache_path_for(28.56667, 77.11667, "2020-01", "2020-01", ["t2m", "d2m", "u", "v", "blh", "lcc"], tmp_path, "single")
    pressure= source.cache_path_for(28.56667, 77.11667, "2020-01", "2020-01", ["t925", "t850"], tmp_path, "pressure")
    single.parent.mkdir(parents=True, exist_ok=True)
    single.write_bytes(b"invalid")
    pressure.write_bytes(b"invalid")
    missing= source.missing_cache_chunks(28.56667, 77.11667, "2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z", config.ERA5_VARS, tmp_path)
    assert len(missing)== 1
    assert str(single) in missing[0]["files"]
    assert str(pressure) in missing[0]["files"]

def test_duplicate_accepted_request_is_blocked(tmp_path):
    target= tmp_path/"file.nc"
    request= {"year": ["2020"]}
    manifest= tmp_path/"manifest.json"
    key= source._manifest_key("dataset", request, target)
    manifest.write_text(json.dumps({key: {"status": "accepted", "request_id": "existing-id"}}))
    try:
        source.download_request("dataset", request, target, client_factory= lambda: None, manifest_path= manifest)
    except RuntimeError as error:
        assert "existing-id" in str(error)
    else:
        raise AssertionError("accepted request should not be resubmitted")

def test_submission_id_survives_download_failure(tmp_path, monkeypatch):
    manifest= tmp_path/"manifest.json"
    target= tmp_path/"result.nc"
    class Remote:
        request_id= "existing-id"
        def download(self, path):
            entry= next(iter(json.loads(manifest.read_text()).values()))
            assert entry["request_id"]== "existing-id"
            raise OSError("interrupted")
    class Client:
        def submit(self, dataset, request):
            return Remote()
    monkeypatch.setattr(source, "throttle", lambda: None)
    with pytest.raises(RuntimeError, match= "reconcile"):
        source.download_request("dataset", {"x": 1}, target, client_factory= lambda: Client(), manifest_path= manifest)
    entry= next(iter(json.loads(manifest.read_text()).values()))
    assert entry["status"]== "download_pending"
    assert not target.exists()
    with pytest.raises(RuntimeError, match= "already exists"):
        source.download_request("dataset", {"x": 1}, target, client_factory= lambda: None, manifest_path= manifest)

def test_recover_existing_request_checks_identity_and_validates(tmp_path):
    target= tmp_path/"result.nc"
    manifest= tmp_path/"manifest.json"
    request= {"year": ["2020"]}
    key= source._manifest_key("dataset", request, target)
    manifest.write_text(json.dumps({key: {"dataset": "dataset", "request": request, "target": str(target), "status": "submitting"}}))
    class Remote:
        collection_id= "dataset"
        status= "successful"
        def __init__(self):
            self.request= request
        def download(self, path):
            xr.Dataset({"t2m": ("time", [280.0])}, coords= {"time": pd.date_range("2020-01-01", periods= 1)}).to_netcdf(path)
    remote= Remote()
    class Client:
        def get_remote(self, request_id):
            assert request_id== "existing-id"
            return remote
    remote.collection_id= "other"
    with pytest.raises(RuntimeError, match= "does not match"):
        source.recover_request("dataset", request, target, "existing-id", manifest_path= manifest, client_factory= lambda: Client())
    remote.collection_id= "dataset"
    source.recover_request("dataset", request, target, "existing-id", required_variables= ("t2m",), manifest_path= manifest, client_factory= lambda: Client())
    entry= json.loads(manifest.read_text())[key]
    assert entry["status"]== "successful"
    assert entry["request_id"]== "existing-id"
    assert entry["sha256"]== source.file_sha256(target)

def test_invalid_download_never_replaces_cache(tmp_path):
    target= tmp_path/"result.nc"
    class Remote:
        def download(self, path):
            from pathlib import Path
            Path(path).write_bytes(b"invalid")
    with pytest.raises(RuntimeError, match= "invalid NetCDF"):
        source._save_remote_result(Remote(), target, ("t2m",), (), None, None)
    assert not target.exists()
    assert not list(tmp_path.glob("*.part"))

def test_same_request_cannot_be_submitted_to_another_path(tmp_path):
    manifest= tmp_path/"manifest.json"
    original= tmp_path/"original.nc"
    request= {"year": ["2020"]}
    key= source._manifest_key("dataset", request, original)
    manifest.write_text(json.dumps({key: {"dataset": "dataset", "request": request, "target": str(original), "status": "accepted"}}))
    with pytest.raises(RuntimeError, match= "Equivalent ERA5 request"):
        source.download_request("dataset", request, tmp_path/"other.nc", manifest_path= manifest, client_factory= lambda: None)

def test_checksum_mismatch_blocks_cached_result(tmp_path):
    target= tmp_path/"result.nc"
    xr.Dataset({"t2m": ("time", [280.0])}, coords= {"time": pd.date_range("2020-01-01", periods= 1)}).to_netcdf(target)
    manifest= tmp_path/"manifest.json"
    key= source._manifest_key("dataset", {}, target)
    manifest.write_text(json.dumps({key: {"sha256": "wrong"}}))
    with pytest.raises(RuntimeError, match= "checksum mismatch"):
        source.download_request("dataset", {}, target, manifest_path= manifest)

def test_download_cached_validates_mocked_files(tmp_path):
    class Client:
        request_id= "mock-id"
        def submit(self, dataset, request):
            self.dataset= dataset
            return self
        def download(self, target):
            dataset= self.dataset
            if dataset== source.SINGLE_DATASET:
                variables= {name: (("time", "latitude", "longitude"), np.ones((2, 1, 1))) for name in ("t2m", "d2m", "u10", "v10", "blh", "lcc")}
            else:
                variables= {"t": (("time", "level", "latitude", "longitude"), np.ones((2, 2, 1, 1)))}
            coords= {"time": pd.date_range("2020-01-01", periods= 2, freq= "h"), "latitude": [28.5], "longitude": [77.0]}
            if dataset== source.PRESSURE_DATASET:
                coords["level"]= [925, 850]
            result= xr.Dataset(variables, coords= coords)
            units= {"t2m": "K", "d2m": "K", "u10": "m s**-1", "v10": "m s**-1", "blh": "m", "lcc": "1", "t": "K"}
            for name in result.data_vars:
                result[name].attrs["units"]= units[name]
            result.to_netcdf(target)
    manifest= tmp_path/"manifest.json"
    paths= source.download_cached(start="2020-01-01T00:00:00Z", end="2020-01-01T01:00:00Z", cache_dir= tmp_path, client_factory= lambda: Client(), manifest_path= manifest)
    assert len(paths)== 2
    assert all(source.validate_netcdf(path) for path in paths)
    assert json.loads(manifest.read_text())

def test_netcdf_rows_selects_nearest_point_and_pressure_levels(tmp_path):
    times= pd.date_range("2020-01-01", periods= 2, freq= "h")
    single= xr.Dataset({"t2m": (("time", "latitude", "longitude"), np.array([[[10.0]], [[11.0]]] )), "d2m": (("time", "latitude", "longitude"), np.array([[[8.0]], [[9.0]]] )), "u10": (("time", "latitude", "longitude"), np.array([[[1.0]], [[2.0]]] )), "v10": (("time", "latitude", "longitude"), np.array([[[2.0]], [[3.0]]] )), "blh": (("time", "latitude", "longitude"), np.array([[[500.0]], [[400.0]]] )), "lcc": (("time", "latitude", "longitude"), np.array([[[0.5]], [[0.6]]] ))}, coords= {"time": times, "latitude": [28.5], "longitude": [77.0]})
    pressure= xr.Dataset({"t": (("time", "level", "latitude", "longitude"), np.array([[[[280.0]], [[270.0]]], [[[281.0]], [[271.0]]]]))}, coords= {"time": times, "level": [925, 850], "latitude": [28.5], "longitude": [77.0]})
    single_path= tmp_path/"single.nc"
    pressure_path= tmp_path/"pressure.nc"
    single.to_netcdf(single_path)
    pressure.to_netcdf(pressure_path)
    rows= source._netcdf_rows(single_path, pressure_path, 28.56667, 77.11667, "2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z")
    assert len(rows)== 2
    assert rows[0]["t2m"]== 10.0
    assert rows[0]["t925"]== 280.0
    assert rows[0]["t850"]== 270.0
    assert rows[0]["latitude"]== 28.56667

def test_netcdf_rows_converts_era5_kelvin_to_celsius(tmp_path):
    times= pd.date_range("2020-01-01", periods= 1, freq= "h")
    single= xr.Dataset({"t2m": (("time", "latitude", "longitude"), [[[283.15]]]), "d2m": (("time", "latitude", "longitude"), [[[278.15]]]), "u10": (("time", "latitude", "longitude"), [[[1.0]]]), "v10": (("time", "latitude", "longitude"), [[[2.0]]]), "blh": (("time", "latitude", "longitude"), [[[500.0]]]), "lcc": (("time", "latitude", "longitude"), [[[0.5]]])}, coords= {"time": times, "latitude": [28.5], "longitude": [77.0]})
    single["t2m"].attrs["units"]= "K"
    single["d2m"].attrs["units"]= "K"
    pressure= xr.Dataset({"t": (("time", "level", "latitude", "longitude"), [[[[283.15]], [[273.15]]]])}, coords= {"time": times, "level": [925, 850], "latitude": [28.5], "longitude": [77.0]})
    pressure["t"].attrs["units"]= "K"
    single_path= tmp_path/"single.nc"
    pressure_path= tmp_path/"pressure.nc"
    single.to_netcdf(single_path)
    pressure.to_netcdf(pressure_path)
    rows= source._netcdf_rows(single_path, pressure_path, 28.56667, 77.11667, "2020-01-01T00:00:00Z", "2020-01-01T00:00:00Z")
    assert rows[0]["t2m"]== 10.0
    assert rows[0]["d2m"]== 5.0
    assert rows[0]["t925"]== 10.0
    assert rows[0]["t850"]== 0.0

def test_processing_preserves_missing_values(monkeypatch):
    rows= [{"time": "2020-01-01T00:00:00Z", "t2m": "10", "d2m": "8", "u": "1", "v": "2", "blh": "500", "lcc": "0.5", "t925": "280", "t850": "270"}, {"time": "2020-01-01T01:00:00Z", "t2m": None}]
    monkeypatch.setattr(source, "fetch_hourly", lambda **kwargs: rows)
    dataset= proc.load_dataset(vars= config.ERA5_VARS)
    assert dataset.t2m.values[0]== 10.0
    assert np.isnan(dataset.t2m.values[1])

def test_save_dataset(monkeypatch, tmp_path):
    rows= [{"time": "2020-01-01T00:00:00Z", "t2m": "10"}]
    monkeypatch.setattr(source, "fetch_hourly", lambda **kwargs: rows)
    dataset= proc.load_dataset(vars= ["t2m"])
    path= tmp_path/"era5.parquet"
    proc.save_dataset(dataset, path)
    assert path.exists()
    assert "t2m" in pd.read_parquet(path).columns
