import json
import time

import requests

BASE_URL= "https://api.open-meteo.com/v1/forecast"
_last_request= time.time()


def throttle():
    global _last_request
    wait= 1.1 - (time.time() - _last_request)
    if wait> 0:
        time.sleep(wait)
    _last_request= time.time()


def build_query(lat, lon, start, end, vars):
    params= [f"latitude={lat}", f"longitude={lon}", f"hourly={','.join(vars)}", f"start_date={start}", f"end_date={end}"]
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
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_time(text):
    import re
    match= re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):", str(text))
    if not match:
        return None
    return f"{match.group(1)}T{match.group(2)}:00:00Z"


def fetch_hourly(lat=None, lon=None, start=None, end=None, vars=None, cache_dir=None):
    if vars is None:
        from dhundh import config
        vars= config.OPEN_METEO_VARS
    url= build_query(lat, lon, start, end, vars)
    payload= fetch_json(url)
    rows= []
    times= payload.get("hourly", {}).get("time", [])
    series= payload.get("hourly", {})
    for key in times:
        moment= parse_time(key)
        if not moment:
            continue
        row= {"time": moment}
        for var in vars:
            row[var]= to_float(series.get(var, {}).get(key))
        rows.append(row)
    return rows
