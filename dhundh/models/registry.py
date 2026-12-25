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


def save_metadata(models, path):
    payload= {"version": "1.0", "feature_names": lgbm.feature_names(), "models": models}
    path= Path(path)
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
