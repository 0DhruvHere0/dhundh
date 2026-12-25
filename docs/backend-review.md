# Independent Backend Review

## Fixed in this review

- ERA5 coordinates now use the configured VIDP coordinates.
- Open-Meteo requests now use provider variable names, request metre-per-second wind speed, derive ERA5-compatible `u` and `v` components, and expose the pressure-level temperatures used by the feature registry.
- Live inference now requires an exact issue-time feature row and does not mark an all-missing row as available.
- Persistence verification no longer swaps false positives and false negatives.
- Prediction writes handle a concurrent duplicate race, and verification writes are idempotent for a prediction/observation pair.
- Dashboard alert coverage now uses the weighted aggregate coverage rather than an unweighted mean of seasonal percentages.

## Remaining high-priority limitations

- `scripts/train_models.py` calibrates validation probabilities but does not persist a reusable calibration mapping. `live_forecast.py` therefore emits the raw LightGBM probability. These values must not be described as calibrated until an artifact format for the calibrator is added.
- Training currently uses a train/validation split only. The documented held-out test winter is not enforced by the training script.
- ERA5 and GFS feature distributions are not automatically used to block or annotate inference. The evaluation comparison helper exists, but no deployment gate consumes it.
- Event-level verification matches events by exact start timestamp, which can undercount partially overlapping events.
- No live Open-Meteo, CDS, Neon, or LightGBM native integration was available in this environment; those paths remain mock-tested or unverified.

## Test environment

The repository virtual environment ran the complete suite successfully. The system `pytest` executable required `PYTHONPATH=.` and lacked `xarray`; this was an environment issue, not a repository test failure.
