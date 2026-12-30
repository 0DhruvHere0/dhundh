from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh.data_processing import features
from dhundh.models import lgbm
from dhundh.models import registry
from dhundh.models.calibration import fit_isotonic
from dhundh.models.calibration import isotonic_calibration
from dhundh.models.calibration import select_threshold
from dhundh.models.experiment import train_horizon


def run_training(frame, vis, horizons= (12, 24, 36), output_dir= "models"):
    rows= features.build_feature_frame(frame)
    models= {}
    for horizon in horizons:
        X= []
        y= []
        for row in rows:
            target= features.shift_hour_key(row["time"], horizon)
            value= vis.get(target, None)
            if value is None:
                continue
            X.append(lgbm.row_vector(row))
            y.append(1 if value< 1000 else 0)
        if len(X)< 2:
            continue
        split, rest= lgbm.chronological_split(y)
        X_train= [X[i] for i in split]
        y_train= [y[i] for i in split]
        X_val= [X[i] for i in rest]
        y_val= [y[i] for i in rest]
        booster= lgbm.train_classifier(X_train, y_train, X_val=X_val, y_val=y_val)
        raw_val= booster.predict(X_val)
        calibrator= fit_isotonic(y_val, raw_val)
        calibrated= isotonic_calibration(y_val, raw_val)
        threshold= select_threshold(y_val, calibrated)
        name= f"model_h{horizon}"
        path= Path(output_dir)/ f"{name}.txt"
        registry.save_model(booster, path)
        models[horizon]= {"threshold": threshold, "calibrated": True, "calibrator": calibrator}
    if models:
        registry.save_metadata(models, Path(output_dir)/"metadata.json", {"mode": "feature-frame", "horizons": list(horizons)})
    return models

def train_dataset(path= "data/processed/training_dataset.parquet", output_dir= "models", horizons= (12, 24, 36)):
    import pandas as pd
    if not Path(path).exists():
        raise FileNotFoundError(f"training dataset not found: {path}; run scripts/build_training_dataset.py first")
    frame= pd.read_parquet(path)
    metadata= {}
    provenance= {"dataset": str(path), "dataset_sha256": registry.file_checksum(path)}
    for horizon in horizons:
        target= f"target_{horizon}h"
        subset= frame[frame[target].notna()].copy()
        subset["label"]= (subset[target]< 1000.0).astype("int64")
        metadata[str(horizon)]= train_horizon(subset, horizon, output_dir, provenance)
    registry.save_metadata(metadata, Path(output_dir)/ "metadata.json", {**provenance, "horizons": list(horizons)})
    return metadata

if __name__== "__main__":
    train_dataset()
