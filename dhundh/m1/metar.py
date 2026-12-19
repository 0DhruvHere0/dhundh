import datetime as dt
import re
def parse_amount(text):
    total= 0.0
    for part in text.split():
        if "/" in part:
            whole, den= part.split("/", 1)
            total+= int(whole or 0) / int(den or 1)
        else:
            try:
                total+= int(part)
            except ValueError:
                total+= float(part)
    return total
def parse_visibility_value(text):
    text= text.strip()
    if not text or text in ("M", "-", "missing", "null"):
        return None
    text= text.lstrip("M").strip( )
    match= re.match(r"^(\d+(?:\.\d+)?(?:\s+\d+/\d+)?|\d+/\d+|\d+(?:\.\d+)?)\s*(SM|MI)?$", text)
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
    if value.endswith("SM") or value.endswith("MI"):
        miles= parse_visibility_value(value)
    else:
        try:
            miles= float(value)
        except ValueError:
            return None
    if miles is None or miles<= 0:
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
def observation_time(row):
    valid= row.get("valid", None)
    match= re.match(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})", valid or "")
    if match:
        return f"{match.group(1)}T{match.group(2)}:{match.group(3)}:00Z"
    t= row_time(row)
    if not t:
        return None
    return t
def hourly_resample(observations):
    hours= {}
    for row in observations:
        t= observation_time(row)
        if not t:
            continue
        vis= parse_visibility(row)
        if "T" in t:
            key= t[:11] + t[11:13] + ":00:00Z"
        else:
            key= t[:3] + "00:00Z"
        if key not in hours:
            hours[key]= { "time": key, "visibility_m": None }
        if vis is not None:
            cur= hours[key]["visibility_m"]
            hours[key]["visibility_m"]= vis if cur is None else min( cur, vis )
    return sorted(hours.values(), key= lambda r: r["time"] )
