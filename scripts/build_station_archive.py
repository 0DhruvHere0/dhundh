"""Build compact monthly statistics from the configured local METAR caches."""
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT= Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dhundh import config
from dhundh.data_processing.observations import load_cached_winters
from dhundh.pipelines.metar_audit import build_events, parse_ts


def archive():
    hours= load_cached_winters(config.ERA5_START, config.ERA5_END)
    months= defaultdict(list)
    for timestamp, value in sorted(hours.items()):
        months[timestamp[:7]].append((timestamp, value))
    events= defaultdict(list)
    for event in build_events(sorted(t for t, v in hours.items() if v is not None and v<1000)):
        events[event[0][:7]].append(1+(parse_ts(event[-1])-parse_ts(event[0])).total_seconds()/3600)
    rows= []
    for month, records in sorted(months.items()):
        values= [v for _, v in records if v is not None]
        rows.append(dict(month=month, fog=sum(v<1000 for v in values), known=len(values),
                         median_m=statistics.median(values) if values else None,
                         events=len(events[month]), event_span_hours=sum(events[month])))
    return {config.STATION: rows}


if __name__=="__main__":
    (ROOT/"frontend"/"station-archive.json").write_text(json.dumps(archive(), indent=1)+"\n")
