import datetime as dt
import re
def parse_amount(text):
    parts= text.split()
    total= 0.0
    for part in parts:
        if "/" in part:
            whole, den= part.split("/", 1)
            total+= int(whole or 0) / int(den or 1)
        else:
            total+= int(part)
    return total
def parse_visibility_value(text):
    text= text.strip()
    if not text or text in ("M", "-", "missing", "null"):
        return None
    text= text.lstrip("M").strip( )
    match= re.match(r"^(\d+(?:\s+\d+/\d+)?|\d+/\d+|\d+)\s*(SM|MI)?$", text)
    if not match:
        return None
    value= parse_amount( match.group(1) )
    if not match.group(2):
        return None
    return value
def parse_visibility(row):
    value= row.get("vsby", None)
    if value is None:
        return None
    value= value.strip( )
    if not value or value in ("M", "-", "missing", "null"):
        return None
    miles= parse_visibility_value(value)
    if miles is None:
        return None
    return miles* 1609.344
def row_time(row):
    text= row.get("metar", None)
    if not text:
        return None
    match= re.search(r"\b(\d{6})Z\b", text)
    if not match:
        return None
    t= match.group(1)
    return f"{t[:2]}:{t[2:4]}:{t[4:6]}Z"
def hourly_resample(observations, base= None):
    hours= {}
    for row in observations:
        t= row_time(row)
        if not t:
            continue
        vis= parse_visibility(row)
        if base is not None:
            off= dt.timedelta(hours= int(t[0:2]), minutes= int(t[3:5]), seconds= int(t[6:8]))
            key= (base+ off).strftime("%Y-%m-%dT%H:00:00Z")
        else:
            key= t[:3] + "00:00Z"
        if key not in hours:
            hours[key]= { "time": key, "visibility_m": None }
        if vis is not None:
            cur= hours[key]["visibility_m"]
            hours[key]["visibility_m"]= vis if cur is None else min( cur, vis )
    return sorted(hours.values(), key= lambda r: r["time"] )
