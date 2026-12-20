import re
from pathlib import Path
import numpy as np
import xarray as xr
from dhundh import config
from dhundh.data_sources import era5 as era5_source

VAR_UNITS= {"t2m": "degC", "d2m": "degC", "t925": "degC", "t850": "degC", "u": "m/s", "v": "m/s", "blh": "m", "lcc": "1.0"}


def parse_time(text):
    if text is None:
        return None
    text= str(text).strip()
    match= re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):", text)
    if not match:
        return None
    return f"{match.group(1)}T{match.group(2)}:00:00Z"


def to_float(value):
    if value is None:
        return float("nan")
    text= str(value).strip()
    if not text or text in ("M", "-", "missing", "null"):
        return float("nan")
    try:
        return float(text)
    except ValueError:
        return float("nan")


def row_time(row):
    if "time" in row:
        key= parse_time(row["time"])
        if key:
            return key
    for name, value in row.items():
        if name in ("latitude", "longitude"):
            continue
        key= parse_time(value)
        if key:
            return key
    return None


def load_dataset(start=None, end=None, lat=None, lon=None, vars=None):
    rows= era5_source.fetch_hourly(lat=lat, lon=lon, start=start, end=end, vars=vars)
    if vars is None:
        vars= config.ERA5_VARS
    by_time= {}
    for row in rows:
        key= row_time(row)
        if not key:
            continue
        if start is not None and key< start:
            continue
        if end is not None and key> end:
            continue
        entry= by_time.setdefault(key, {})
        for var in vars:
            if var in row:
                entry[var]= to_float(row[var])
    times= sorted(by_time.keys())
    arrays= {}
    for var in vars:
        values= []
        for key in times:
            if var in by_time[key]:
                values.append(by_time[key][var])
            else:
                values.append(float("nan"))
        arrays[var]= np.array(values, dtype= "float64")
    ds= xr.Dataset(
        {var: ("time", arrays[var]) for var in vars},
        coords= {"time": ("time", np.array(times, dtype= "object"))},
    )
    for var in vars:
        ds[var].attrs= {"units": VAR_UNITS[var]}
    ds.attrs= {"source": "Copernicus ERA5", "dataset": "era5"}
    return ds


def save_dataset(dataset, path):
    path= Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(dataset, "to_parquet"):
        dataset.to_parquet(path)
        return
    dataset.to_dataframe().to_parquet(path)
