import csv
import os
import time
from pathlib import Path
import requests
from dhundh import config

BASE_URL= "https://cds.climate.copernicus.eu/api/v2/data"
_last_request= time.time()
def throttle():
    global _last_request
    wait= 1.1 - (time.time() - _last_request)
    if wait> 0:
        time.sleep(wait)
    _last_request= time.time()
def build_query(lat, lon, start, end, vars):
    params= [f"lat={lat}", f"lon={lon}", f"start={start}", f"end={end}", f"var={','.join(vars)}"]
    return BASE_URL + "?" + "&".join(params)
def cache_path_for(lat, lon, start, end, vars, cache_dir= "data/raw"):
    name= f"era5_{lat}_{lon}_{start}_{end}_{','.join(vars).replace(',', '_')}"
    return Path(cache_dir) / f"{name}.csv"
def fetch_csv(url, cache_path, attempts= 3):
    if cache_path.exists():
        return cache_path.read_text()
    throttle()
    last= None
    headers= None
    token= os.environ.get("CDS_API_TOKEN")
    if token:
        headers= {"Authorization": f"Bearer {token}"}
    for _ in range(attempts):
        try:
            response= requests.get(url, timeout=30, headers= headers)
            if response.status_code!= 200:
                raise RuntimeError(f"HTTP {response.status_code} for {url}")
            text= response.text
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(text)
            return text
        except RuntimeError:
            raise
        except requests.RequestException as e:
            last= e
    raise RuntimeError(f"Failed to fetch {url}: {last}")
def parse_rows(text):
    return list(csv.DictReader(text.splitlines()))
def fetch_hourly(lat=None, lon=None, start=None, end=None, vars=None, cache_dir= None):
    if lat is None:
        lat= config.ERA5_LAT
    if lon is None:
        lon= config.ERA5_LON
    if start is None:
        start= config.ERA5_START
    if end is None:
        end= config.ERA5_END
    if vars is None:
        vars= config.ERA5_VARS
    if cache_dir is None:
        cache_dir= config.RAW_DIR
    url= build_query(lat, lon, start, end, vars)
    cache_path= cache_path_for(lat, lon, start, end, vars, cache_dir)
    text= fetch_csv(url, cache_path)
    rows= parse_rows(text)
    for row in rows:
        row["latitude"]= lat
        row["longitude"]= lon
    return rows
