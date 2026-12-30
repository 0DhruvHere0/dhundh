from pathlib import Path

from dhundh import config
from dhundh.data_sources import iem_asos
from dhundh.data_processing import metar


def load_rows(start, end, station= None, data= None, cache_dir= None, network= None):
    station= station if station is not None else config.STATION
    data= data if data is not None else config.DATA_COLUMNS
    cache_dir= cache_dir if cache_dir is not None else config.RAW_DIR
    network= network if network is not None else config.NETWORK
    rows= iem_asos.fetch_observations(station, start, end, data, cache_dir, network)
    out= []
    for row in rows:
        t= metar.observation_time(row)
        if not t:
            continue
        if start <= t <= end:
            out.append(row)
    return out


def load_hourly(start, end, **kwargs):
    rows= load_rows(start, end, **kwargs)
    series= metar.hourly_resample(rows)
    return { h["time"]: h["visibility_m"] for h in series }

def load_cached_winters(start, end, cache_dir= None):
    cache_dir= config.RAW_DIR if cache_dir is None else cache_dir
    combined= {}
    for winter_start, winter_end in config.WINTERS:
        if winter_end<start or winter_start>end:
            continue
        path= iem_asos.cache_path_for(config.STATION, winter_start, winter_end, config.DATA_COLUMNS, cache_dir)
        if not Path(path).is_file():
            raise FileNotFoundError(f"Cached METAR winter missing: {path}; run the METAR audit first")
        rows= iem_asos.parse_rows(Path(path).read_text())
        for hour in metar.hourly_resample(rows):
            if start<=hour["time"]<=end:
                combined[hour["time"]]= hour["visibility_m"]
    return combined


def count_zero_visibility(rows):
    return sum(1 for row in rows if metar.zero_visibility(row))
