import importlib.util
from pathlib import Path


def load_run_module():
    path= Path(__file__).resolve().parents[1] / "scripts" / "run_metar_audit.py"
    spec= importlib.util.spec_from_file_location("run_metar_audit", path)
    mod= importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_windows_delegates(monkeypatch):
    from dhundh.pipelines import metar_audit as audit
    sentinel= [ {"total_hours": 1} ]
    monkeypatch.setattr(audit, "run_windows", lambda windows=None: sentinel)
    mod= load_run_module()
    assert mod.run_windows() is sentinel


def test_main_windows_prints_and_returns(monkeypatch, capsys):
    from dhundh.pipelines import metar_audit as audit
    sentinel= [ {"total_hours": 1} ]
    monkeypatch.setattr(audit, "run_windows", lambda windows=None: sentinel)
    mod= load_run_module()
    result= mod.main_windows()
    assert result is sentinel
    out= capsys.readouterr().out
    assert '"total_hours"' in out
