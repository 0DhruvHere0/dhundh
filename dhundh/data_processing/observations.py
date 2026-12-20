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


def count_zero_visibility(rows):
    return sum(1 for row in rows if metar.zero_visibility(row))
