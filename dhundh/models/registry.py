import hashlib
import json
from pathlib import Path

from . import lgbm
try:
    import lightgbm as lgb
except Exception:
    lgb= None


def save_model(booster, path):
    path= Path(path)
    path.parent.mkdir(parents= True, exist_ok=True)
    booster.save_model(str(path))


def load_model(path):
    if lgb is None:
        raise RuntimeError("lightgbm is not available")
    return lgb.Booster(model_file= str(path))


MODEL_VERSION= "1.0"
FEATURE_SCHEMA_VERSION= "1.0"

def file_checksum(path):
    digest= hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024* 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def save_metadata(models, path, provenance= None):
    path= Path(path)
    checksums= {}
    for horizon in models:
        model_path= path.parent/ f"model_h{horizon}.txt"
        if model_path.exists():
            checksums[str(horizon)]= file_checksum(model_path)
    identity= hashlib.sha256(json.dumps({"checksums": checksums, "models": models}, sort_keys= True).encode()).hexdigest()[:12]
    payload= {"version": f"{MODEL_VERSION}-{identity}", "feature_schema_version": FEATURE_SCHEMA_VERSION, "feature_names": lgbm.feature_names(), "supported_horizons": sorted(int(horizon) for horizon in models), "model_checksums": checksums, "provenance": provenance or {}, "models": models}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent= 1))
    return payload


def load_metadata(path):
    path= Path(path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
