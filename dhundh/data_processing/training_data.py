from pathlib import Path
import json

import pandas as pd

from dhundh.data_processing import features
from dhundh.models import lgbm

ISSUE_HOURS= {0, 6, 12, 18}
HORIZONS= (12, 24, 36)

def _hour_mapping(era5):
    if isinstance(era5, pd.DataFrame):
        frame= era5.copy()
        if "time" not in frame.columns:
            frame= frame.reset_index()
        out= {}
        for _, row in frame.iterrows():
            key= features.normalize_hour_key(row.get("time"))
            if key:
                out[key]= {column: row[column] for column in frame.columns if column not in ("time", "index")}
        return out
    if hasattr(era5, "to_dataframe"):
        return _hour_mapping(era5.to_dataframe())
    out= {}
    for key, value in dict(era5).items():
        normalized= features.normalize_hour_key(key)
        if normalized and isinstance(value, dict):
            out[normalized]= value
    return out

def _visibility_mapping(visibility):
    out= {}
    for key, value in dict(visibility).items():
        normalized= features.normalize_hour_key(key)
        if normalized and value is not None:
            try:
                out[normalized]= float(value)
            except (TypeError, ValueError):
                continue
    return out

def build_training_frame(era5, visibility, horizons= HORIZONS, issue_hours= ISSUE_HOURS):
    hours= _hour_mapping(era5)
    vis= _visibility_mapping(visibility)
    feature_rows= features.build_feature_frame(hours)
    records= []
    for row in feature_rows:
        timestamp= row["time"]
        hour= int(timestamp[11:13])
        if hour not in issue_hours:
            continue
        record= dict(row)
        record["visibility_m"]= vis.get(timestamp)
        for horizon in horizons:
            target= features.shift_hour_key(timestamp, horizon)
            record[f"target_{horizon}h"]= vis.get(target)
        records.append(record)
    return pd.DataFrame(records)

def build_horizon_frame(era5, visibility, horizon, issue_hours= ISSUE_HOURS):
    if horizon not in HORIZONS:
        raise ValueError(f"unsupported horizon: {horizon}")
    frame= build_training_frame(era5, visibility, (horizon,), issue_hours)
    target= f"target_{horizon}h"
    if frame.empty:
        return frame
    frame= frame[frame[target].notna()].copy()
    frame["label"]= (frame[target]< 1000.0).astype("int64")
    return frame

def save_training_frame(frame, path):
    path= Path(path)
    path.parent.mkdir(parents= True, exist_ok= True)
    frame.to_parquet(path, index= False)
    return path

def dataset_report(frame):
    if frame.empty or frame["time"].duplicated().any():
        raise ValueError("Training rows must have unique issue times")
    times= pd.to_datetime(frame["time"], utc= True)
    if not times.dt.hour.isin(ISSUE_HOURS).all():
        raise ValueError("Unexpected issue hour")
    winters= times.dt.year.where(times.dt.month>= 11, times.dt.year-1)
    targets= {}
    for horizon in HORIZONS:
        values= frame[f"target_{horizon}h"]
        targets[str(horizon)]= {"fog": int((values.notna() & (values<1000)).sum()), "clear": int((values.notna() & (values>=1000)).sum()), "unknown_excluded": int(values.isna().sum())}
    schema= lgbm.feature_names()
    return {"rows": len(frame), "start": times.min().isoformat(), "end": times.max().isoformat(), "winters": sorted(int(year) for year in winters.unique()), "rows_by_month": {str(month): int(count) for month, count in times.dt.strftime("%Y-%m").value_counts().sort_index().items()}, "targets": targets, "missing_features": {name: int(frame[name].isna().sum()) for name in schema}, "feature_order": schema, "duplicate_issue_times": 0, "split_winter_starts": {"train_end": 2021, "validation": 2022, "test": 2023}}

def save_dataset_report(frame, path):
    report= dataset_report(frame)
    Path(path).write_text(json.dumps(report, indent= 2))
    return report
