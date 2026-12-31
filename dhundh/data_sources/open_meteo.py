import json
import math
import time

import requests

BASE_URL= "https://api.open-meteo.com/v1/gfs"
SINGLE_RUN_URL= "https://single-runs-api.open-meteo.com/v1/forecast"
_last_request= time.time()
FEATURE_VARIABLES= {
    "temperature_2m": "t2m",
    "dew_point_2m": "d2m",
    "boundary_layer_height": "blh",
    "cloud_cover_low": "lcc",
    "temperature_925hPa": "t925",
    "temperature_850hPa": "t850",
}
EXPECTED_UNITS= {"temperature_2m": "°C", "dew_point_2m": "°C", "wind_speed_10m": "m/s", "wind_direction_10m": "°", "boundary_layer_height": "m", "cloud_cover_low": "%", "temperature_925hPa": "°C", "temperature_850hPa": "°C"}


def throttle():
    global _last_request
    wait= 1.1 - (time.time() - _last_request)
    if wait> 0:
        time.sleep(wait)
    _last_request= time.time()


def build_query(lat, lon, start, end, vars):
    params= [f"latitude={lat}", f"longitude={lon}", f"hourly={','.join(vars)}", f"start_date={str(start)[:10]}", f"end_date={str(end)[:10]}", "wind_speed_unit=ms", "timezone=GMT"]
    return BASE_URL + "?" + "&".join(params)


def fetch_json(url, attempts= 3):
    throttle()
    last= None
    for _ in range(attempts):
        try:
            response= requests.get(url, timeout= 30)
            if response.status_code!= 200:
                raise RuntimeError(f"HTTP {response.status_code} for {url}")
            return response.json()
        except RuntimeError:
            raise
        except requests.RequestException as exc:
            last= exc
    raise RuntimeError(f"request failed for {url}: {last}")


def to_float(value):
    if value is None:
        return None
    try:
        number= float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def wind_components(speed, direction):
    if speed is None or direction is None:
        return None, None
    angle= math.radians(direction)
    return -speed*math.sin(angle), -speed*math.cos(angle)


def series_value(series,var,index,key):
    values= series.get(var, [])
    if isinstance(values,list):
        return values[index] if index<len(values) else None
    if isinstance(values,dict):
        return values.get(key)
    return None


def parse_time(text):
    import re
    match= re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):", str(text))
    if not match:
        return None
    return f"{match.group(1)}T{match.group(2)}:00:00Z"


def fetch_hourly(lat=None, lon=None, start=None, end=None, vars=None, cache_dir=None, run_time=None):
    if vars is None:
        from dhundh import config
        vars= config.OPEN_METEO_VARS
    if run_time:
        from urllib.parse import urlencode
        params= {"latitude": lat, "longitude": lon, "hourly": ",".join(vars), "models": "gfs_global", "run": run_time, "forecast_days": 3, "wind_speed_unit": "ms", "timezone": "GMT"}
        url= SINGLE_RUN_URL + "?" + urlencode(params)
    else:
        url= build_query(lat, lon, start, end, vars)
    payload= fetch_json(url)
    units= payload.get("hourly_units", {})
    if payload.get("utc_offset_seconds", 0)!=0:
        raise ValueError("GFS response must use UTC")
    for variable in vars:
        if variable not in EXPECTED_UNITS or units.get(variable)!=EXPECTED_UNITS[variable]:
            raise ValueError(f"Unexpected GFS unit for {variable}")
    rows= []
    times= payload.get("hourly", {}).get("time", [])
    series= payload.get("hourly", {})
    for index,key in enumerate(times):
        moment= parse_time(key)
        if not moment:
            continue
        row= {"time": moment, "grid_latitude": payload.get("latitude"), "grid_longitude": payload.get("longitude"), "run_time": run_time}
        for var in vars:
            if var in ("wind_speed_10m", "wind_direction_10m"):
                continue
            value= to_float(series_value(series,var,index,key))
            if var== "cloud_cover_low" and value is not None:
                value= value/ 100.0
            row[FEATURE_VARIABLES.get(var,var)]= value
        speed= to_float(series_value(series,"wind_speed_10m",index,key))
        direction= to_float(series_value(series,"wind_direction_10m",index,key))
        row["u"], row["v"]= wind_components(speed,direction)
        rows.append(row)
    return rows
