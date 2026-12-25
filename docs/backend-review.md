# Independent Backend Review

## Fixed in this review

- ERA5 coordinates now use the configured VIDP coordinates.
- Open-Meteo requests now use provider variable names, request metre-per-second wind speed, derive ERA5-compatible `u` and `v` components, and expose the pressure-level temperatures used by the feature registry.
- Live inference now requires an exact issue-time feature row and does not mark an all-missing row as available.
- Persistence verification no longer swaps false positives and false negatives.
- Prediction writes handle a concurrent duplicate race, and verification writes are idempotent for a prediction/observation pair.
- Dashboard alert coverage now uses the weighted aggregate coverage rather than an unweighted mean of seasonal percentages.
- Observation and forecast-input writes are now idempotent and protected by station/time uniqueness constraints.
- Event-level verification now matches partially overlapping predicted and observed events rather than requiring identical event starts.
- Training writes an isotonic calibration mapping to `models/metadata.json`; live inference applies it when present and marks calibrated records explicitly.

## Remaining high-priority limitations

- Training and live inference now share a persisted isotonic calibration mapping. Existing model directories without `metadata.json` remain legacy/un-calibrated and should not be presented as calibrated.
- Training currently uses a train/validation split only. The documented held-out test winter is not enforced by the training script.
- ERA5 and GFS feature distributions are not automatically used to block or annotate inference. The evaluation comparison helper exists, but no deployment gate consumes it.
- Event-level verification matches events by exact start timestamp, which can undercount partially overlapping events.
- Open-Meteo request shape and units were verified against a real VIDP response. CDS, Neon, and LightGBM native loading were not available for a production integration test.

## Test environment

The repository virtual environment ran the complete suite successfully. The system `pytest` executable required `PYTHONPATH=.` and lacked `xarray`; this was an environment issue, not a repository test failure.
