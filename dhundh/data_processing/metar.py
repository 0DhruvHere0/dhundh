import math
import re

MILES_TO_METRES= 1609.344


def is_missing(value):
    if value is None:
        return True
    if isinstance(value,float) and math.isnan(value):
        return True
    return False


def parse_amount(text):
    total= 0.0
    for part in text.split():
        if "/" in part:
            whole,den= part.split("/",1)
            total+= int(whole or 0)/int(den or 1)
        else:
            total+= float(part)
    return total


def parse_visibility_value(text):
    if is_missing(text):
        return None
    text= str(text).strip()
    if not text or text in ("M","-","missing","null"):
        return None
    match= re.match(r"^(\d+(?:\.\d+)?(?:\s+\d+/\d+)?|\d+/\d+)\s*(SM|MI)$",text)
    if not match:
        return None
    return parse_amount(match.group(1))


def parse_visibility(row):
    value= row.get("vsby",None)
    if is_missing(value):
        return None
    value= str(value).strip()
    if not value or value in ("M","-","missing","null"):
        return None
    if value.endswith("SM") or value.endswith("MI"):
        miles= parse_visibility_value(value)
    else:
        try:
            miles= float(value)
        except ValueError:
            return None
    if miles is None or miles<= 0:
        return None
    return miles*MILES_TO_METRES


def row_time(row):
    text= row.get("metar",None)
    if is_missing(text):
        return None
    match= re.search(r"\b(\d{6})Z\b",str(text))
    if not match:
        return None
    t= match.group(1)
    return f"{t[:2]}:{t[2:4]}:{t[4:6]}Z"


def observation_time(row):
    valid= row.get("valid",None)
    if not is_missing(valid):
        valid= str(valid).strip()
        if valid:
            match= re.match(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})",valid)
            if not match:
                return None
            return f"{match.group(1)}T{match.group(2)}:{match.group(3)}:00Z"
    return row_time(row)


def hourly_key(timestamp):
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",timestamp):
        return f"{timestamp[:13]}:00:00Z"
    if re.match(r"^\d{2}:\d{2}:\d{2}Z$",timestamp):
        return f"{timestamp[:2]}:00:00Z"
    return None


def hourly_resample(observations):
    hours= {}
    for row in observations:
        timestamp= observation_time(row)
        if not timestamp:
            continue
        key= hourly_key(timestamp)
        if not key:
            continue
        visibility= parse_visibility(row)
        if key not in hours:
            hours[key]= {"time":key,"visibility_m":None}
        if visibility is not None:
            current= hours[key]["visibility_m"]
            hours[key]["visibility_m"]= visibility if current is None else min(current,visibility)
    return sorted(hours.values(),key=lambda row: row["time"])
def zero_visibility(row):
    value= row.get("vsby", None)
    if not isinstance(value, str):
        return False
    return value.strip() == "0.00"
