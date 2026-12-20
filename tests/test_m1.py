from dhundh.data_processing import metar
from dhundh.pipelines import metar_audit as audit


def test_visibility_conversion():
    value= metar.parse_visibility({"vsby": "1/2SM"})
    assert abs(value- 804.672) < 1e-6
def test_visibility_missing():
    assert metar.parse_visibility({"vsby": None}) is None
    assert metar.parse_visibility({"vsby": "M"}) is None
    assert metar.parse_visibility({"vsby": "-"}) is None
def test_row_time():
    row= {"metar": "VIDP 150000Z 00000KT 9999 NNE"}
    assert metar.row_time(row)== "15:00:00Z"
def test_hourly_resample_min():
    rows= [
     {"vsby": "1/2SM", "metar": "VIDP 150000Z 00000KT"},
     {"vsby": "2SM", "metar": "VIDP 153000Z 00000KT"},
    ]
    result= metar.hourly_resample(rows)
    assert len(result)== 1
    assert abs(result[0]["visibility_m"]- 804.672) < 1e-6
def test_build_audit():
    expected= audit.expected_times("2019-10-01T00:00:00Z", "2019-10-01T05:00:00Z")
    hourly= {
     "2019-10-01T00:00:00Z": 500.0,
     "2019-10-01T01:00:00Z": 2000.0,
     "2019-10-01T02:00:00Z": None,
    }
    report= audit.make_report(audit.build_audit(hourly, expected))
    assert report["total_hours"]== 6
    assert report["covered_hours"]== 3
    assert report["clear_hours"]== 1
    assert report["fog_hours"]== 1
    assert report["unknown_hours"]== 1
def test_event_merging():
    times= ["2019-10-01T00:00:00Z", "2019-10-01T03:00:00Z", "2019-10-01T07:00:00Z"]
    events= audit.build_events(times)
    assert len(events)== 2
    assert events[0]== ["2019-10-01T00:00:00Z", "2019-10-01T03:00:00Z"]
    assert events[1]== ["2019-10-01T07:00:00Z"]
