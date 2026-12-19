from dhundh.m1 import run
def test_run(monkeypatch):
    expected= { "total_hours": 1, "covered_hours": 1, "coverage_pct": 100.0, "clear_hours": 1, "fog_hours": 0, "unknown_hours": 0, "fog_days": [], "fog_events": [] }
    monkeypatch.setattr(run.audit, "run_audit", lambda: expected)
    assert run.run() == expected
