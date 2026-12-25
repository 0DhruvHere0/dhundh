STATION= "VIDP"
NETWORK= "IN__ASOS"
SAMPLE_START= "2019-10-01T00:00:00Z"
SAMPLE_END= "2020-03-01T00:00:00Z"
RAW_DIR= "data/raw"
DATA_COLUMNS= "vsby,metar"
WINTERS= [ (f"{y}-11-01T00:00:00Z", f"{y+1}-03-01T00:00:00Z") for y in range(2010, 2024) ]
ERA5_LAT= 28.56667
ERA5_LON= 77.11667
ERA5_VARS= ["t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850"]
ERA5_START= WINTERS[0][0]
ERA5_END= WINTERS[-1][1]
OPEN_METEO_LAT= 28.56667
OPEN_METEO_LON= 77.11667
OPEN_METEO_VARS= [
    "temperature_2m",
    "dew_point_2m",
    "wind_speed_10m",
    "wind_direction_10m",
    "boundary_layer_height",
    "cloud_cover_low",
    "temperature_925hPa",
    "temperature_850hPa",
]
LIVE_LOCATIONS= [ ("VIDP", OPEN_METEO_LAT, OPEN_METEO_LON) ]
LIVE_HORIZONS= (12, 24, 36)
PROCESSED_DIR= "data/processed"
