import datetime as dt
from dhundh.m1 import asos_client
from dhundh.m1 import config
from dhundh.m1 import metar
FOG_VIS_LIMIT= 1000.0
GAP_LIMIT_HOURS= 3
def parse_ts(text):
    return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo= dt.timezone.utc)
def expected_times(start, end):
    t0= parse_ts(start)
    t1= parse_ts(end)
    out= []
    t= t0
    while t<= t1:
        out.append(t.strftime("%Y-%m-%dT%H:00:00Z"))
        t= t+ dt.timedelta(hours= 1)
    return out
def load_hourly():
    rows= asos_client.fetch_observations(config.STATION, config.SAMPLE_START, config.SAMPLE_END, config.DATA_COLUMNS, config.RAW_DIR, config.NETWORK)
    base= parse_ts(config.SAMPLE_START)
    series= metar.hourly_resample(rows, base)
    return { h["time"]: h["visibility_m"] for h in series }
def classify(vis):
    if vis is None:
        return "unknown"
    if vis< FOG_VIS_LIMIT:
        return "fog"
    return "clear"
def build_events(fog_times):
    events= []
    cur= []
    for t in fog_times:
        if cur and (parse_ts(t)- parse_ts(cur[-1])).total_seconds()> GAP_LIMIT_HOURS* 3600:
            events.append(cur)
            cur= []
        cur.append(t)
    if cur:
        events.append(cur)
    return events
def build_audit(hourly, expected):
    audit= { "total_hours": len(expected), "covered": 0, "unknown": 0, "clear": 0, "fog": 0, "fog_times": [], "fog_days": set() }
    for t in expected:
        if t not in hourly:
            continue
        audit["covered"]+= 1
        label= classify(hourly[t])
        if label== "fog":
            audit["fog"]+= 1
            audit["fog_times"].append(t)
            audit["fog_days"].add(t[:10])
        elif label== "clear":
            audit["clear"]+= 1
        else:
            audit["unknown"]+= 1
    audit["fog_times"].sort( )
    audit["fog_days"]= sorted(audit["fog_days"])
    audit["events"]= build_events(audit["fog_times"])
    return audit
def make_report(audit):
    total= audit["total_hours"]
    coverage= round( audit["covered"]/total* 100, 1) if total else None
    return {
        "total_hours": total,
        "covered_hours": audit["covered"],
        "coverage_pct": coverage,
        "clear_hours": audit["clear"],
        "fog_hours": audit["fog"],
        "unknown_hours": audit["unknown"],
        "fog_days": audit["fog_days"],
        "fog_events": [ {"start": e[0], "end": e[-1], "hours": len(e)} for e in audit["events"] ],
    }
def run_audit():
    hourly= load_hourly()
    expected= expected_times(config.SAMPLE_START, config.SAMPLE_END)
    return make_report(build_audit(hourly, expected))
