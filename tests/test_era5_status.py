import json

import xarray as xr

from scripts.era5_status import status

def test_status_reports_partial_month_readiness(tmp_path):
    manifest= tmp_path/"manifest.json"
    manifest.write_text(json.dumps({"one": {"status": "accepted"}, "two": {"status": "failed"}}))
    report= status("2020-01-01T00:00:00Z", "2020-01-01T01:00:00Z", tmp_path, manifest)
    assert report["required_months"]== 1
    assert report["fully_validated_months"]== 0
    assert report["pending_requests"]== 1
    assert report["failed_requests"]== 1
    assert report["m3_ready"] is False

def test_status_counts_valid_single_and_pressure_files(tmp_path):
    from dhundh.data_sources import era5
    single= era5.cache_path_for(28.56667,77.11667,"2020-01","2020-01",["t2m","d2m","u","v","blh","lcc"],tmp_path,"single")
    pressure= era5.cache_path_for(28.56667,77.11667,"2020-01","2020-01",["t925","t850"],tmp_path,"pressure")
    xr.Dataset({
        "t2m": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
        "d2m": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
        "u10": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
        "v10": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
        "blh": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
        "lcc": (("valid_time", "latitude", "longitude"), [[[1.0]]]),
    }, coords={"valid_time": ["2020-01-01"], "latitude": [28.5], "longitude": [77.0]}).to_netcdf(single)
    xr.Dataset({"t": (("valid_time", "pressure_level", "latitude", "longitude"), [[[[1.0]], [[1.0]]]])}, coords={"valid_time": ["2020-01-01"], "pressure_level": [925, 850], "latitude": [28.5], "longitude": [77.0]}).to_netcdf(pressure)
    report= status("2020-01-01T00:00:00Z", "2020-01-01T00:00:00Z", tmp_path, tmp_path/"missing.json")
    assert report["validated_single_months"]== 1
    assert report["validated_pressure_months"]== 1
    assert report["fully_validated_months"]== 1
