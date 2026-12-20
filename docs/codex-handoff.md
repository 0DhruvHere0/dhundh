# Codex Handoff — Dhundh Backend, ML and Data

This document describes the backend/ML implementation for Codex's independent review. It is descriptive only; nothing here constitutes a review or approval.

## Backend architecture

Modular layout (Python package `dhundh`):

- `dhundh/config.py` — all configuration (station, windows, ERA5/Open-Meteo settings, live horizons).
- `dhundh/data_sources/iem_asos.py` — IEM ASOS fetch (CSV cache, retry on network errors).
- `dhundh/data_sources/era5.py` — Copernicus ERA5 CDS query builder, fetch with retries, cache path helper.
- `dhundh/data_sources/open_meteo.py` — Open-Meteo GFS forecast query builder, JSON fetch with retries, hourly row parsing.
- `dhundh/data_processing/metar.py` — METAR parsing, visibility rules (missing/invalid → None; fog if vis < 1000 m; zero-visibility sentinel `"0.00"`).
- `dhundh/data_processing/observations.py` — observation row/hourly loading and zero-visibility counting.
- `dhundh/data_processing/features.py` — M3 feature engineering (dew point, relative humidity, wind speed, boundary layer height, low cloud cover, inversion strength, pressure differences, 3h/6h trends, cyclical time features), `VARIABLES`, `build_feature_frame`.
- `dhundh/data_processing/era5.py` — ERA5 row → xarray Dataset (NaN for missing), Parquet save.
- `dhundh/models/lgbm.py` — feature name registry, row vectors, chronological split, LightGBM training (unavailable-runtime safe).
- `dhundh/models/calibration.py` — isotonic calibration, threshold selection (best F1).
- `dhundh/models/registry.py` — save/load model artifacts and metadata.
- `dhundh/evaluation/metrics.py` — precision, recall, FAR, PR-AUC (rank-based), Brier score, reliability bins.
- `dhundh/evaluation/pipeline.py` — record evaluation, fog-event grouping via the 3h gap rule, day-level bootstrap CIs, ERA5 vs GFS distribution comparison.
- `dhundh/evaluation/verification.py` — M9: verify model predictions against subsequent METAR observations, persistence baseline (previous-hour fog state), event-level precision/recall.
- `dhundh/pipelines/metar_audit.py` — audit pipeline: parse timestamps, expected inclusive hourly times, classification, event building (gap > 3h splits), report building, winter report writing.
- `dhundh/pipelines/live_forecast.py` — M6: issue times every 6h, feature frames from forecast data up to the issue time (no leakage), model prediction for each horizon (12/24/36), idempotent records.
- `dhundh/db.py` — SQLAlchemy models and helpers.

## Commands to run the backend

- Run audit/winter reports: `.venv/bin/python scripts/run_metar_audit.py`
- Train models: `.venv/bin/python scripts/train_models.py`
- Build dashboard snapshot: `.venv/bin/python scripts/build_dashboard_snapshot.py`
- DB init: `.venv/bin/python scripts/init_db.py`
- Tests: `.venv/bin/python -m pytest tests -q` (78 tests currently pass)

## Environment variables

- `CDS_API_TOKEN` — Copernicus ERA5 (required for real ERA5 ingestion; unverified).
- `DATABASE_URL` or `NEON_DATABASE_URL` — Neon PostgreSQL for the SQLAlchemy layer (unverified; tests use SQLite).

## Database schema overview (`dhundh/db.py`)

- `stations(id, name unique, latitude, longitude)`
- `observations(id, station_id FK, observed_at, temperature, dew_point, wind_speed, cloud_cover, vsby)` with index on (station_id, observed_at)
- `forecast_inputs(id, station_id FK, issue_time, t2m, d2m, u, v, blh, lcc)` with index on (station_id, issue_time)
- `predictions(id, station_id FK, issue_time, target_time, horizon, probability, threshold, model_version)` with unique constraint (station_id, issue_time, horizon); duplicates are rejected/deduped
- `verification_results(id, prediction_id FK, observed_at, hit, missed, false_alarm, correct_negative)`

## JSON contract

See `docs/frontend-integration-contract.md`. The snapshot is `frontend/snapshot.json`, generated from `data/processed/winter_reports.json`.

## Real integrations verified

- None fully: no CDS token, no Neon database, no live Open-Meteo run, no LightGBM native runtime on this machine.

## Mock-only integrations

- ERA5 ingestion (mocked HTTP tests), LightGBM training/prediction (mocked tests), Neon DB (SQLite), live forecast (mocked fetch/model loader).

## Known limitations

- LightGBM imports degrade to "unavailable" in this environment.
- ERA5/GFS pressure-level variables (t925, t850) are not available from Open-Meteo; ERA5 path is unverified without credentials.
- The dashboard snapshot currently has no current weather or model probabilities (data unavailable); the contract supports them via `null`/`available: false`.

## Recommended review priorities

1. Correctness rules for visibility/fog/unknown and event gap merging (M1/M3 contract).
2. Temporal leakage in trend/cyclical features and issue-time feature frames in M6.
3. Calibration/threshold selection and class imbalance handling in M4.
4. M5 evaluation metrics (PR-AUC ties, bootstrap CI, event matching heuristics).
5. M9 verification semantics: baseline definition, unknown handling, event matching.
6. DB schema: constraint enforcement, duplicate prediction prevention.
7. Frontend contract conformance and the JSON schema stability of the snapshot.
