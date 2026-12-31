import datetime as dt
import math
import re

ES_A= 17.62
ES_B= 243.12
ES_REF= 6.112

VARIABLES= ["t2m", "d2m", "u", "v", "blh", "lcc", "t925", "t850"]
TREND_VARIABLES= ["t2m", "d2m", "t850", "t925"]


def saturation_vapour_pressure(temperature_c):
    return ES_REF* math.exp(ES_A* temperature_c/ (ES_B+ temperature_c))


def dew_point_temperature(temperature_c, relative_humidity):
    target= saturation_vapour_pressure(temperature_c)* relative_humidity/ 100
    lo= -40.0
    hi= temperature_c
    if target>= saturation_vapour_pressure(hi):
        return hi
    for _ in range(60):
        mid= (lo+ hi)/ 2
        if saturation_vapour_pressure(mid)< target:
            lo= mid
        else:
            hi= mid
    return (lo+ hi)/ 2


def relative_humidity(temperature_c, dew_point_c):
    if temperature_c is None or dew_point_c is None:
        return None
    value= saturation_vapour_pressure(dew_point_c)/ saturation_vapour_pressure(temperature_c)* 100
    return min(100.0, max(0.0, value))


def dew_point_depression(temperature_c, dew_point_c):
    if temperature_c is None or dew_point_c is None:
        return None
    return temperature_c- dew_point_c


def wind_speed(u, v):
    if u is None or v is None:
        return None
    return math.sqrt(u*u + v*v)


def low_cloud_cover(cover):
    if cover is None:
        return None
    return cover


def tendency(values, window):
    if not values or len(values)< window+ 1:
        return None
    return values[-1]- values[-window- 1]


def hour_cyclical(hour):
    angle= 2* math.pi* hour/ 24
    return {"sin": math.sin(angle), "cos": math.cos(angle)}


def day_of_year_cyclical(day_of_year):
    angle= 2* math.pi* day_of_year/ 365.25
    return {"sin": math.sin(angle), "cos": math.cos(angle)}


def parse_hour_key(text):
    match= re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}):", str(text))
    if not match:
        return None
    return (match.group(1), int(match.group(2)))


def normalize_hour_key(timestamp):
    text= str(timestamp)
    if not re.match(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", text):
        return None
    try:
        moment= dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment= moment.astimezone(dt.timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:00:00Z")


def shift_hour_key(key, offset):
    try:
        moment= dt.datetime.strptime(key, "%Y-%m-%dT%H:%M:%SZ")+ dt.timedelta(hours= offset)
    except ValueError:
        return None
    return moment.strftime("%Y-%m-%dT%H:00:00Z")


def day_of_year(date_str):
    return dt.date.fromisoformat(date_str).timetuple().tm_yday


def hour_value(hours, key, var):
    data= hours.get(key)
    if not isinstance(data, dict):
        return None
    return data.get(var, None)

def finite_value(value):
    try:
        value= float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def trend_value(hours, key, var, lag):
    current= hour_value(hours, key, var)
    if current is None:
        return None
    previous_key= shift_hour_key(key, -lag)
    if not previous_key:
        return None
    previous= hour_value(hours, previous_key, var)
    if previous is None:
        return None
    return current- previous


def build_feature_frame(frame):
    hours= {}
    for key, data in frame.items():
        norm= normalize_hour_key(key)
        if not norm:
            continue
        hours[norm]= {var: finite_value(data.get(var)) for var in VARIABLES} if isinstance(data, dict) else {}
    rows= []
    for key in sorted(hours):
        data= hours[key]
        row= {"time": key}
        for var in VARIABLES:
            row[var]= data.get(var, None)
        t2m= row["t2m"]
        d2m= row["d2m"]
        row["dew_point_depression"]= dew_point_depression(t2m, d2m)
        if t2m is None or d2m is None:
            row["relative_humidity"]= None
        else:
            row["relative_humidity"]= relative_humidity(t2m, d2m)
        row["wind_speed"]= wind_speed(row["u"], row["v"])
        row["boundary_layer_height"]= row["blh"]
        row["low_cloud_cover"]= row["lcc"]
        if row["t850"] is None or row["t925"] is None:
            level_diff= None
        else:
            level_diff= row["t850"]- row["t925"]
        row["inversion_strength"]= level_diff
        row["pressure_diff"]= level_diff
        for var in TREND_VARIABLES:
            row["trend_3h_"+var]= trend_value(hours, key, var, 3)
            row["trend_6h_"+var]= trend_value(hours, key, var, 6)
        (date_str, hour)= parse_hour_key(key)
        hour_cyclical_value= hour_cyclical(hour)
        row["hour_sin"]= hour_cyclical_value["sin"]
        row["hour_cos"]= hour_cyclical_value["cos"]
        day_of_year_value= day_of_year(date_str)
        doy_cyclical_value= day_of_year_cyclical(day_of_year_value)
        row["doy_sin"]= doy_cyclical_value["sin"]
        row["doy_cos"]= doy_cyclical_value["cos"]
        rows.append(row)
    return rows
