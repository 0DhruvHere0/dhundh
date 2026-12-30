import xarray as xr
import pandas as pd
import pytest

from dhundh import config
from dhundh.data_processing import observations
from dhundh.data_sources import iem_asos
from dhundh.data_processing.training_data import build_training_frame, dataset_report
from scripts.audit_era5_cache import audit_file


def test_cached_winter_labels_never_request_network(tmp_path, monkeypatch):
    start, end= config.WINTERS[0]
    path= iem_asos.cache_path_for(config.STATION, start, end, config.DATA_COLUMNS, tmp_path)
    path.write_text("station,valid,vsby,metar\nVIDP,2010-11-01 00:05,1/2SM,\n")
    monkeypatch.setattr(iem_asos, "fetch_observations", lambda *args, **kwargs: pytest.fail("network access"))
    labels= observations.load_cached_winters(start, end, tmp_path)
    assert labels["2010-11-01T00:00:00Z"]== pytest.approx(804.672)


def test_audit_records_checksum_and_rejects_wrong_units(tmp_path):
    path= tmp_path/"test.nc"
    dataset= xr.Dataset({"t2m": (("time", "latitude", "longitude"), [[[280.0]]])}, coords= {"time": pd.date_range("2020-01-01", periods= 1), "latitude": [28.5], "longitude": [77.0]})
    dataset.t2m.attrs["units"]= "K"
    dataset.to_netcdf(path)
    result= audit_file(path, ["t2m"], (), "2020-01-01T00:00:00Z", "2020-01-01T00:00:00Z")
    assert result["valid"]
    assert len(result["sha256"])== 64
    dataset.t2m.attrs["units"]= "degC"
    dataset.to_netcdf(path)
    assert not audit_file(path, ["t2m"], (), "2020-01-01T00:00:00Z", "2020-01-01T00:00:00Z")["valid"]


def test_dataset_report_counts_unknown_targets():
    weather= {"t2m": 10, "d2m": 8, "u": 1, "v": 2, "blh": 500, "lcc": 0.5, "t925": 5, "t850": 0}
    frame= build_training_frame({"2020-01-01T00:00:00Z": weather}, {"2020-01-01T12:00:00Z": 900})
    report= dataset_report(frame)
    assert report["targets"]["12"]== {"fog": 1, "clear": 0, "unknown_excluded": 0}
    assert report["targets"]["24"]["unknown_excluded"]== 1
