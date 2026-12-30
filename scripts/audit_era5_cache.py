import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

ROOT= Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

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


def audit_cache(start, end, cache_dir):
    rows= []
    for first, last, single, pressure, names in era5._cache_chunks(config.ERA5_LAT, config.ERA5_LON, start, end, config.ERA5_VARS, cache_dir):
        variables= ["u10" if name=="u" else "v10" if name=="v" else name for name in names]
        single_result= audit_file(single, variables, (), first, last)
        pressure_result= audit_file(pressure, ["t"], (925, 850), first, last)
        aligned= False
        if single_result["valid"] and pressure_result["valid"]:
            with era5._open_netcdf(single) as a, era5._open_netcdf(pressure) as b:
                a= era5._with_time_coordinate(a)
                b= era5._with_time_coordinate(b)
                aligned= a.time.equals(b.time) and single_result["grid_latitude"]==pressure_result["grid_latitude"] and single_result["grid_longitude"]==pressure_result["grid_longitude"]
        rows.append({"month": first.strftime("%Y-%m"), "single": single_result, "pressure": pressure_result, "aligned": aligned, "ready": aligned})
    return {"required_chunks": len(rows), "validated_chunks": sum(row["ready"] for row in rows), "chunks": rows}


def main():
    parser= argparse.ArgumentParser(description="Audit local ERA5 files without contacting CDS")
    parser.add_argument("--start", default= config.ERA5_START)
    parser.add_argument("--end", default= config.ERA5_END)
    parser.add_argument("--cache-dir", default= config.RAW_DIR)
    parser.add_argument("--output", default= "data/raw/era5_validation.json")
    args= parser.parse_args()
    report= audit_cache(args.start, args.end, args.cache_dir)
    era5._write_manifest(args.output, report)
    print(f"Validated {report['validated_chunks']}/{report['required_chunks']} chunks; report: {args.output}")


if __name__== "__main__":
    main()
