import math

ES_A= 17.62
ES_B= 243.12
ES_REF= 6.112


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
    if dew_point_c is None or dew_point_c>= temperature_c:
        return None
    return saturation_vapour_pressure(dew_point_c)/ saturation_vapour_pressure(temperature_c)* 100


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
