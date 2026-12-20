import csv
import time
from pathlib import Path
import requests
BASE_URL= "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
_last_request= time.time()
def throttle():
    global _last_request
    wait= 1.1 - (time.time() - _last_request)
    if wait> 0:
        time.sleep(wait)
    _last_request= time.time()
def build_query(station, sts, ets, data= None, network= None):
    params= [f"station={station}", f"sts={sts}", f"ets={ets}"]
    if network:
        params.append(f"network={network}")
    if data:
        params.append(f"data={data}")
    return BASE_URL + "?" + "&".join(params)
def cache_path_for(station, sts, ets, data= None, cache_dir= "data/raw"):
    name= f"{station}_{sts}_{ets}"
    if data:
        name= f"{name}_{data.replace(',', '_')}"
    return Path(cache_dir) / f"{name}.csv"
def fetch_csv(url, cache_path, attempts= 3):
    if cache_path.exists():
        return cache_path.read_text()
    throttle()
    last= None
    for _ in range(attempts):
        try:
            response= requests.get(url, timeout=30)
            if response.status_code!= 200:
                raise RuntimeError(f"HTTP {response.status_code} for {url}")
            text= response.text
            cache_path.parent.mkdir(parents= True, exist_ok=True)
            cache_path.write_text(text)
            return text
        except RuntimeError:
            raise
        except requests.RequestException as e:
            last= e
    raise RuntimeError(f"Failed to fetch {url}: {last}")
def parse_rows(text):
    return list(csv.DictReader(text.splitlines()))
def fetch_observations(station, sts, ets, data= None, cache_dir= "data/raw", network= None):
    url= build_query(station, sts, ets, data, network)
    cache_path= cache_path_for(station, sts, ets, data, cache_dir)
    text= fetch_csv(url, cache_path)
    return parse_rows(text)
