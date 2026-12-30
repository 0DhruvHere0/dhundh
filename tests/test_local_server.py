import json
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from dhundh import db
from scripts.serve_local import DashboardHandler


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/local.db")
    monkeypatch.delenv("NEON_DATABASE_URL", raising= False)
    monkeypatch.setattr("dhundh.config.PROCESSED_DIR", str(tmp_path))
    engine= db.init_db()
    http= ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
    thread= Thread(target= http.serve_forever, daemon= True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    http.server_close()
    thread.join()
    engine.dispose()


def test_local_snapshot_and_static_dashboard(server):
    with urlopen(server + "/api/snapshot") as response:
        snapshot= json.load(response)
        assert response.headers["Cache-Control"]== "no-store"
    assert snapshot["locations"][0]["fog_probabilities"]["12h"] is None
    with urlopen(server + "/snapshot.json") as response:
        assert json.load(response)["locations"]== snapshot["locations"]
    with urlopen(server + "/") as response:
        assert b"Dhundh" in response.read()
    with pytest.raises(HTTPError) as error:
        urlopen(server + "/api/unknown")
    assert error.value.code== 404


def test_local_snapshot_reports_database_failure(server, monkeypatch):
    def fail():
        raise RuntimeError("private connection details")
    monkeypatch.setattr("scripts.serve_local.build_snapshot", fail)
    with pytest.raises(HTTPError) as error:
        urlopen(server + "/api/snapshot")
    assert error.value.code== 503
    assert b"private" not in error.value.read()
