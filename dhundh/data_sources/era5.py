import calendar
import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import xarray as xr

from dhundh import config

try:
    import cdsapi
except ImportError:
    cdsapi= None

SINGLE_DATASET= "reanalysis-era5-single-levels"
PRESSURE_DATASET= "reanalysis-era5-pressure-levels"
SINGLE_VARS= {"t2m": "2m_temperature", "d2m": "2m_dewpoint_temperature", "u": "10m_u_component_of_wind", "v": "10m_v_component_of_wind", "blh": "boundary_layer_height", "lcc": "low_cloud_cover"}
_last_request= 0.0
DOWNLOAD_MANIFEST= "data/raw/era5_downloads.json"

def throttle(seconds= 1.1):
    global _last_request
    wait= seconds- (time.time()- _last_request)
    if wait> 0:
        time.sleep(wait)
    _last_request= time.time()

def parse_datetime(value):
    timestamp= pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp= timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC").to_pydatetime().replace(tzinfo= None)

def month_chunks(start, end):
    first= parse_datetime(start).replace(day= 1, hour= 0, minute= 0, second= 0, microsecond= 0)
    last= parse_datetime(end)
    current= first
    while current<= last:
        month_end= current.replace(day= calendar.monthrange(current.year, current.month)[1], hour= 23)
        yield max(current, parse_datetime(start)), min(month_end, last)
        if current.month== 12:
            current= current.replace(year= current.year+ 1, month= 1)
        else:
            current= current.replace(month= current.month+ 1)

def required_month_chunks(start, end):
    requested_start= parse_datetime(start)
    requested_end= parse_datetime(end)
    chunks= []
    for winter_start, winter_end in config.WINTERS:
        winter_start= parse_datetime(winter_start)
        winter_end= parse_datetime(winter_end)
        overlap_start= max(requested_start, winter_start)
        overlap_end= min(requested_end, winter_end)
        if overlap_start<= overlap_end:
            chunks.extend(month_chunks(overlap_start, overlap_end))
    if not chunks:
        return list(month_chunks(start, end))
    unique_chunks= {}
    for chunk_start, chunk_end in chunks:
        key= (chunk_start.year, chunk_start.month)
        if key not in unique_chunks:
            unique_chunks[key]= [chunk_start, chunk_end]
        else:
            unique_chunks[key][0]= min(unique_chunks[key][0], chunk_start)
            unique_chunks[key][1]= max(unique_chunks[key][1], chunk_end)
    return [tuple(unique_chunks[key]) for key in sorted(unique_chunks)]

def request_dates(start, end):
    dates= pd.date_range(parse_datetime(start).date(), parse_datetime(end).date(), freq= "D")
    return sorted({date.strftime("%Y") for date in dates}), sorted({date.strftime("%m") for date in dates}), sorted({date.strftime("%d") for date in dates}), [f"{hour:02d}:00" for hour in range(24)]

def area_for(lat, lon, padding= 0.25):
    return [round(lat+ padding, 5), round(lon- padding, 5), round(lat- padding, 5), round(lon+ padding, 5)]

def build_request(lat, lon, start, end, variables, pressure_levels= None):
    years, months, days, times= request_dates(start, end)
    request= {"product_type": ["reanalysis"], "variable": list(variables), "year": years, "month": months, "day": days, "time": times, "area": area_for(lat, lon), "data_format": "netcdf"}
    if pressure_levels is not None:
        request["pressure_level"]= [str(level) for level in pressure_levels]
    return request

def cache_path_for(lat, lon, start, end, vars, cache_dir= "data/raw", kind= "single"):
    name= f"era5_{kind}_{lat}_{lon}_{start}_{end}_{','.join(vars).replace(',', '_')}"
    return Path(cache_dir)/ f"{name}.nc"

def _client():
    if cdsapi is None:
        raise RuntimeError("cdsapi is not installed; install cdsapi>=0.7.7 and configure ~/.cdsapirc")
    token= os.environ.get("CDS_API_TOKEN")
    if token:
        return cdsapi.Client(url= os.environ.get("CDS_API_URL", "https://cds.climate.copernicus.eu/api"), key= token, retry_max= 1, progress= False).client
    if not Path.home().joinpath(".cdsapirc").exists():
        raise RuntimeError("CDS credentials are missing; configure ~/.cdsapirc with the CDS API URL and personal access token")
    return cdsapi.Client(retry_max= 1, progress= False).client

def validate_netcdf(path, required_variables= (), required_pressure_levels= (), start= None, end= None):
    path= Path(path)
    if not path.exists() or path.stat().st_size== 0:
        return False
    try:
        with _open_netcdf(path) as dataset:
            time_name= "time" if "time" in dataset.coords else "valid_time" if "valid_time" in dataset.coords else None
            if time_name is None or not dataset.sizes.get(time_name):
                return False
            if not set(required_variables).issubset(dataset.data_vars):
                return False
            if start is not None and end is not None:
                times= pd.DatetimeIndex(pd.to_datetime(dataset[time_name].values, utc= True))
                expected= pd.date_range(parse_datetime(start), parse_datetime(end), freq= "h", tz= "UTC")
                if times.has_duplicates or not times.is_monotonic_increasing or not expected.isin(times).all():
                    return False
            if required_pressure_levels:
                level_name= "pressure_level" if "pressure_level" in dataset.coords else "level" if "level" in dataset.coords else None
                if level_name is None or not set(required_pressure_levels).issubset(set(dataset[level_name].values.tolist())):
                    return False
            return True
    except Exception:
        return False

def _open_netcdf(path):
    try:
        return xr.open_dataset(path, engine= "h5netcdf")
    except (ImportError, ValueError):
        return xr.open_dataset(path)

def _with_time_coordinate(dataset):
    if "time" in dataset.coords:
        return dataset
    if "valid_time" in dataset.coords:
        return dataset.rename({"valid_time": "time"})
    raise ValueError("ERA5 NetCDF has no time or valid_time coordinate")

def _request_key(dataset, request, target):
    payload= json.dumps({"dataset": dataset, "request": request, "target": str(target)}, sort_keys= True, separators= (",", ":"))
    return payload

def _read_manifest(path):
    path= Path(path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"ERA5 download manifest is invalid: {path}") from error

def _write_manifest(path, manifest):
    path= Path(path)
    path.parent.mkdir(parents= True, exist_ok= True)
    temporary= path.with_suffix(path.suffix+ ".tmp")
    temporary.write_text(json.dumps(manifest, indent= 2, sort_keys= True)+ "\n")
    temporary.replace(path)

def file_sha256(path):
    digest= hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()

def _manifest_key(dataset, request, target):
    return _request_key(dataset, request, target)

def _record_state(entry, status, **details):
    entry.setdefault("history", []).append({"status": status, "at": datetime.now(timezone.utc).isoformat(), **details})
    entry.update(status= status, **details)

def _validate_download(path, variables, levels, start, end):
    if variables and start is not None and end is not None:
        from dhundh.data_processing.era5_validation import audit_file
        return audit_file(path, variables, levels, start, end)["valid"]
    return validate_netcdf(path, variables, levels, start, end)

def _save_remote_result(remote, target, required_variables, required_pressure_levels, start, end):
    target= Path(target)
    target.parent.mkdir(parents= True, exist_ok= True)
    descriptor, temporary= tempfile.mkstemp(prefix= target.name+ ".", suffix= ".part", dir= target.parent)
    os.close(descriptor)
    try:
        remote.download(temporary)
        if not _validate_download(temporary, required_variables, required_pressure_levels, start, end):
            raise RuntimeError("CDS returned an invalid NetCDF file")
        if target.exists():
            raise RuntimeError(f"Refusing to replace existing ERA5 file: {target}")
        Path(temporary).replace(target)
    finally:
        Path(temporary).unlink(missing_ok= True)

def recover_request(dataset, request, target, request_id, required_variables= (), required_pressure_levels= (), start= None, end= None, manifest_path= DOWNLOAD_MANIFEST, client_factory= None):
    target= Path(target)
    manifest= _read_manifest(manifest_path)
    key= _manifest_key(dataset, request, target)
    previous= manifest.get(key)
    if previous is None:
        raise RuntimeError("No matching manifest entry; reconcile the request before recovery")
    if previous.get("request_id") not in (None, request_id):
        raise RuntimeError("Request ID differs from the manifest")
    client= client_factory() if client_factory else _client()
    remote= client.get_remote(request_id)
    if remote.collection_id != dataset or remote.request != request:
        raise RuntimeError("CDS request does not match the manifest")
    status= remote.status
    if status != "successful":
        raise RuntimeError(f"CDS request {request_id} is {status}; no download attempted")
    if target.exists() and not _validate_download(target, required_variables, required_pressure_levels, start, end):
        raise RuntimeError(f"Existing invalid file requires manual inspection: {target}")
    if target.exists() and previous.get("sha256") and file_sha256(target)!=previous["sha256"]:
        raise RuntimeError(f"Cached ERA5 checksum mismatch: {target}")
    _record_state(previous, "download_pending", request_id= request_id)
    _write_manifest(manifest_path, manifest)
    if not target.exists():
        _save_remote_result(remote, target, required_variables, required_pressure_levels, start, end)
    _record_state(previous, "successful", sha256= file_sha256(target), bytes= target.stat().st_size, validated_at= datetime.now(timezone.utc).isoformat())
    _write_manifest(manifest_path, manifest)
    return target

def download_request(dataset, request, target, attempts= 1, client_factory= None, required_variables= (), manifest_path= DOWNLOAD_MANIFEST, request_id= None, required_pressure_levels= (), start= None, end= None):
    if request_id is not None:
        raise ValueError("Use recover_request to recover an existing CDS request")
    target= Path(target)
    manifest= _read_manifest(manifest_path)
    key= _manifest_key(dataset, request, target)
    if _validate_download(target, required_variables, required_pressure_levels, start, end):
        checksum= manifest.get(key, {}).get("sha256")
        if checksum and file_sha256(target)!=checksum:
            raise RuntimeError(f"Cached ERA5 checksum mismatch: {target}")
        return target
    previous= manifest.get(key, {})
    for other_key, entry in manifest.items():
        if other_key != key and entry.get("dataset")==dataset and entry.get("request")==request:
            raise RuntimeError(f"Equivalent ERA5 request already exists for {entry.get('target')}; reconcile the manifest")
    if previous.get("status") in {"submitting", "accepted", "running", "download_pending", "successful"}:
        request_id= previous.get("request_id", "unknown")
        raise RuntimeError(f"ERA5 request already exists for {target}: {request_id}")
    if previous:
        raise RuntimeError(f"ERA5 request previously recorded for {target}; inspect {manifest_path} before retrying")
    if target.exists():
        raise RuntimeError(f"Existing invalid file requires manual inspection: {target}")
    target.parent.mkdir(parents= True, exist_ok= True)
    client= client_factory() if client_factory else _client()
    manifest[key]= {"dataset": dataset, "target": str(target), "status": "submitting", "request_id": request_id, "request": request}
    _record_state(manifest[key], "submitting")
    _write_manifest(manifest_path, manifest)
    try:
        throttle()
        remote= client.submit(dataset, request)
        remote_id= remote.request_id
        if not remote_id:
            raise RuntimeError("CDS did not return a request ID")
        _record_state(manifest[key], "accepted", request_id= remote_id)
        _write_manifest(manifest_path, manifest)
        print(f"ERA5 request {remote_id} accepted for {target}", flush= True)
        _save_remote_result(remote, target, required_variables, required_pressure_levels, start, end)
        _record_state(manifest[key], "successful", sha256= file_sha256(target), bytes= target.stat().st_size, validated_at= datetime.now(timezone.utc).isoformat())
        _write_manifest(manifest_path, manifest)
        return target
    except Exception as error:
        if manifest[key].get("request_id"):
            _record_state(manifest[key], "download_pending")
        else:
            response= getattr(error, "response", None)
            code= getattr(response, "status_code", None)
            if code is not None:
                manifest[key]["http_status"]= code
                if 400<=code<500 and code not in (408, 429):
                    _record_state(manifest[key], "failed")
        manifest[key]["error_type"]= type(error).__name__
        _write_manifest(manifest_path, manifest)
        raise RuntimeError(f"CDS request or download interrupted for {dataset}; reconcile the manifest before retrying") from None

def _cache_chunks(lat, lon, start, end, vars, cache_dir):
    chunks= []
    for chunk_start, chunk_end in required_month_chunks(start, end):
        single_names= [name for name in vars if name in SINGLE_VARS]
        single_path= cache_path_for(lat, lon, chunk_start.strftime("%Y-%m"), chunk_end.strftime("%Y-%m"), single_names, cache_dir, "single")
        pressure_path= cache_path_for(lat, lon, chunk_start.strftime("%Y-%m"), chunk_end.strftime("%Y-%m"), ["t925", "t850"], cache_dir, "pressure")
        chunks.append((chunk_start, chunk_end, single_path, pressure_path, single_names))
    return chunks

def missing_cache_chunks(lat, lon, start, end, vars, cache_dir):
    missing= []
    for chunk_start, chunk_end, single_path, pressure_path, single_names in _cache_chunks(lat, lon, start, end, vars, cache_dir):
        single_required= ["u10" if name=="u" else "v10" if name=="v" else name for name in single_names]
        missing_parts= []
        if not validate_netcdf(single_path, single_required, start= chunk_start, end= chunk_end):
            missing_parts.append(str(single_path))
        if not validate_netcdf(pressure_path, ["t"], [925, 850], chunk_start, chunk_end):
            missing_parts.append(str(pressure_path))
        if missing_parts:
            missing.append({"start": chunk_start.isoformat(), "end": chunk_end.isoformat(), "files": missing_parts})
    return missing

def download_cached(lat= None, lon= None, start= None, end= None, vars= None, cache_dir= None, client_factory= None, manifest_path= DOWNLOAD_MANIFEST):
    lat= config.ERA5_LAT if lat is None else lat
    lon= config.ERA5_LON if lon is None else lon
    start= config.ERA5_START if start is None else start
    end= config.ERA5_END if end is None else end
    vars= config.ERA5_VARS if vars is None else vars
    cache_dir= config.RAW_DIR if cache_dir is None else cache_dir
    results= []
    for chunk_start, chunk_end, single_path, pressure_path, single_names in _cache_chunks(lat, lon, start, end, vars, cache_dir):
        chunk_start_text= chunk_start.strftime("%Y-%m-%dT%H:%M:%SZ")
        chunk_end_text= chunk_end.strftime("%Y-%m-%dT%H:%M:%SZ")
        single_request= build_request(lat, lon, chunk_start_text, chunk_end_text, [SINGLE_VARS[name] for name in single_names])
        pressure_request= build_request(lat, lon, chunk_start_text, chunk_end_text, ["temperature"], [925, 850])
        results.append(download_request(SINGLE_DATASET, single_request, single_path, client_factory= client_factory, required_variables=["u10" if name=="u" else "v10" if name=="v" else name for name in single_names], manifest_path=manifest_path, start= chunk_start, end= chunk_end))
        results.append(download_request(PRESSURE_DATASET, pressure_request, pressure_path, client_factory= client_factory, required_variables=["t"], manifest_path=manifest_path, required_pressure_levels=[925, 850], start= chunk_start, end= chunk_end))
    return results

def _select_coordinate(dataset, lat, lon):
    latitude= "latitude" if "latitude" in dataset.coords else "lat"
    longitude= "longitude" if "longitude" in dataset.coords else "lon"
    return dataset.sel({latitude: lat, longitude: lon}, method= "nearest")

def _netcdf_rows(single_path, pressure_path, lat, lon, start, end):
    with _open_netcdf(single_path) as single_file:
        single_units= {name: single_file[name].attrs.get("units", "") for name in single_file.data_vars}
        single= _select_coordinate(_with_time_coordinate(single_file), lat, lon).load()
    with _open_netcdf(pressure_path) as pressure_file:
        pressure_units= pressure_file["t"].attrs.get("units", "")
        pressure= _select_coordinate(_with_time_coordinate(pressure_file), lat, lon).load()
    level_name= "level" if "level" in pressure.coords else "pressure_level"
    pressure= pressure.sel({level_name: [925, 850]})
    frame= single.to_dataframe().reset_index()
    pressure_frame= pressure.to_dataframe().reset_index().pivot(index= "time", columns= level_name, values= "t")
    pressure_frame= pressure_frame.rename(columns= {925: "t925", 850: "t850"}).reset_index()
    frame= frame.merge(pressure_frame, on= "time", how= "left")
    frame["time"]= pd.to_datetime(frame["time"], utc= True)
    frame= frame[(frame["time"]>= pd.Timestamp(start))& (frame["time"]<= pd.Timestamp(end))]
    names= {"t2m": "t2m", "d2m": "d2m", "u10": "u", "v10": "v", "blh": "blh", "lcc": "lcc"}
    rows= []
    for _, item in frame.iterrows():
        row= {"time": item["time"].strftime("%Y-%m-%dT%H:%M:%SZ"), "latitude": lat, "longitude": lon}
        for source_name, target_name in names.items():
            value= None if pd.isna(item.get(source_name)) else float(item[source_name])
            if value is not None and source_name in ("t2m", "d2m") and str(single_units.get(source_name, "")).lower() in {"k", "kelvin"}:
                value-= 273.15
            row[target_name]= value
        for name in ("t925", "t850"):
            value= None if pd.isna(item.get(name)) else float(item[name])
            if value is not None and str(pressure_units).lower() in {"k", "kelvin"}:
                value-= 273.15
            row[name]= value
        rows.append(row)
    return rows

def fetch_hourly(lat= None, lon= None, start= None, end= None, vars= None, cache_dir= None, client_factory= None, allow_download= False):
    lat= config.ERA5_LAT if lat is None else lat
    lon= config.ERA5_LON if lon is None else lon
    start= config.ERA5_START if start is None else start
    end= config.ERA5_END if end is None else end
    vars= config.ERA5_VARS if vars is None else vars
    cache_dir= config.RAW_DIR if cache_dir is None else cache_dir
    all_rows= []
    chunks= _cache_chunks(lat, lon, start, end, vars, cache_dir)
    missing= missing_cache_chunks(lat, lon, start, end, vars, cache_dir)
    if missing and not allow_download:
        details= "; ".join(f"{item['start']} to {item['end']}: {', '.join(item['files'])}" for item in missing)
        raise FileNotFoundError(f"validated ERA5 cache files are missing or invalid; run scripts/download_era5.py first. Missing periods: {details}")
    if missing and allow_download:
        download_cached(lat, lon, start, end, vars, cache_dir, client_factory)
    for chunk_start, chunk_end, single_path, pressure_path, single_names in chunks:
        chunk_start_text= chunk_start.strftime("%Y-%m-%dT%H:%M:%SZ")
        chunk_end_text= chunk_end.strftime("%Y-%m-%dT%H:%M:%SZ")
        all_rows.extend(_netcdf_rows(single_path, pressure_path, lat, lon, chunk_start_text, chunk_end_text))
    by_time= {row["time"]: row for row in all_rows}
    return [by_time[key] for key in sorted(by_time)]
