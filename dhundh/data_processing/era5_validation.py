import hashlib
from pathlib import Path

import pandas as pd

from dhundh import config
from dhundh.data_sources import era5


def audit_file(path, variables, levels, start, end):
    path= Path(path)
    result= {"path": str(path), "valid": False}
    if not era5.validate_netcdf(path, variables, levels, start, end):
        result["error"]= "Missing file, variables, levels or required hourly timestamps"
        return result
    try:
        with era5._open_netcdf(path) as dataset:
            time= "time" if "time" in dataset.coords else "valid_time"
            latitude= "latitude" if "latitude" in dataset.coords else "lat"
            longitude= "longitude" if "longitude" in dataset.coords else "lon"
            latitudes= dataset[latitude].values
            longitudes= dataset[longitude].values
            if not len(latitudes) or not len(longitudes):
                raise ValueError("Empty spatial coordinates")
            lat= float(latitudes[abs(latitudes-config.ERA5_LAT).argmin()])
            lon= float(longitudes[abs(longitudes-config.ERA5_LON).argmin()])
            if abs(lat-config.ERA5_LAT)>0.25 or abs(lon-config.ERA5_LON)>0.25:
                raise ValueError("Grid does not cover VIDP")
            times= pd.DatetimeIndex(pd.to_datetime(dataset[time].values, utc= True))
            units= {name: dataset[name].attrs.get("units") for name in variables}
            expected_units= {"t2m": {"K"}, "d2m": {"K"}, "t": {"K"}, "u10": {"m s**-1", "m/s"}, "v10": {"m s**-1", "m/s"}, "blh": {"m"}, "lcc": {"(0 - 1)", "1"}}
            if any(units[name] not in expected_units[name] for name in variables):
                raise ValueError("Unexpected variable units")
            for name in variables:
                dimensions= set(dataset[name].dims)
                if not {time, latitude, longitude}.issubset(dimensions):
                    raise ValueError("Variable lacks time or spatial dimensions")
                if levels and not dimensions.intersection({"level", "pressure_level"}):
                    raise ValueError("Variable lacks pressure dimension")
            missing= {name: int(dataset[name].isnull().sum().values) for name in variables}
            if any(count==dataset[name].size for name, count in missing.items()):
                raise ValueError("Variable contains no usable values")
            result.update(time_start= times[0].isoformat(), time_end= times[-1].isoformat(), grid_latitude= lat, grid_longitude= lon, units= units, missing_values= missing)
        digest= hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024*1024), b""):
                digest.update(block)
        result.update(valid= True, bytes= path.stat().st_size, sha256= digest.hexdigest())
    except (OSError, KeyError, ValueError, IndexError) as error:
        result["error"]= str(error)
    return result
