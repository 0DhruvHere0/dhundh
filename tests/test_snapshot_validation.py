import json
from pathlib import Path

import pytest

from scripts.validate_dashboard_snapshot import validate_snapshot


SNAPSHOT= Path(__file__).resolve().parent.parent/"frontend"/"snapshot.json"


def test_snapshot_validator_accepts_current_snapshot():
    assert validate_snapshot(json.loads(SNAPSHOT.read_text())) is True


def test_snapshot_validator_rejects_invalid_probability():
    payload= json.loads(SNAPSHOT.read_text())
    payload["locations"][0]["live"]=[{"probability": 1.5}]
    with pytest.raises(ValueError):
        validate_snapshot(payload)
