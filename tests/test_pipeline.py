import dhundh.data_sources.iem_asos as client
from dhundh.pipelines import metar_audit as audit


def test_run_audit(monkeypatch):
    rows= [
     {"station": "VIDP", "valid": "2019-10-01 00:00", "vsby": "1/2SM", "metar": "VIDP 000000Z 00000KT"},
     {"station": "VIDP", "valid": "2019-10-01 01:00", "vsby": "2SM", "metar": "VIDP 010000Z 00000KT"},
     {"station": "VIDP", "valid": "2019-10-01 02:00", "vsby": "M", "metar": "VIDP 020000Z 00000KT"},
    ]
    monkeypatch.setattr(client, "fetch_observations", lambda *a, **k: rows)
    report= audit.run_audit("2019-10-01T00:00:00Z", "2019-10-01T03:00:00Z")
    assert report["total_hours"]== 4
    assert report["covered_hours"]== 3
    assert report["fog_hours"]== 1
    assert report["clear_hours"]== 1
    assert report["unknown_hours"]== 1
    assert report["coverage_pct"]== 75.0
    assert report["zero_visibility_observations"]== 0


def test_run_audit_counts_zero_visibility(monkeypatch):
    rows= [
     {"station": "VIDP", "valid": "2019-10-01 00:00", "vsby": "0.00", "metar": "VIDP 000000Z 00000KT"},
    ]
    monkeypatch.setattr(client, "fetch_observations", lambda *a, **k: rows)
    report= audit.run_audit("2019-10-01T00:00:00Z", "2019-10-01T01:00:00Z")
    assert report["unknown_hours"]== 1
    assert report["zero_visibility_observations"]== 1
