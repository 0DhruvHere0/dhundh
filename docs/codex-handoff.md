# Codex Handoff — Dhundh Backend, ML and Data

This document describes the backend/ML implementation for Codex's independent review. It is descriptive only; nothing here constitutes a review or approval.

## Backend architecture

Modular layout (Python package `dhundh`):

- `dhundh/config.py` — all configuration (station, windows, ERA5/Open-Meteo settings, live horizons).
- `dhundh/data_sources/iem_asos.py` — IEM ASOS fetch (CSV cache, retry on network errors).
- `dhundh/data_sources/era5.py` — official `cdsapi` ERA5 single-level and pressure-level requests, monthly NetCDF caching, retries and nearest-grid extraction.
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
- `dhundh/db.py` — SQLAlchemy models and idempotent helpers.
- `scripts/run_live_forecast.py` — persist M6 records into the configured database.
- `scripts/run_verification.py` — fetch due METAR observations and persist idempotent M9 results.
- `scripts/validate_dashboard_snapshot.py` — validate the published static JSON contract.

## Commands to run the backend

- Run audit/winter reports: `.venv/bin/python scripts/run_metar_audit.py`
- Train models: `.venv/bin/python scripts/train_models.py`
- Build dashboard snapshot: `.venv/bin/python scripts/build_dashboard_snapshot.py`
- DB init: `.venv/bin/python scripts/init_db.py`
- Tests: `.venv/bin/python -m pytest tests -q` (78 tests currently pass)

## Environment variables

- `CDS_API_TOKEN` or `~/.cdsapirc` — Copernicus ERA5 (required for real ERA5 ingestion; no credential is available here).
- `DATABASE_URL` or `NEON_DATABASE_URL` — Neon PostgreSQL for the SQLAlchemy layer (unverified; tests use SQLite).

## Database schema overview (`dhundh/db.py`)

- `stations(id, name unique, latitude, longitude)`
- `observations(id, station_id FK, observed_at, temperature, dew_point, wind_speed, cloud_cover, vsby)` with index and unique constraint on (station_id, observed_at)
- `forecast_inputs(id, station_id FK, issue_time, t2m, d2m, u, v, blh, lcc)` with index and unique constraint on (station_id, issue_time)
- `predictions(id, station_id FK, issue_time, target_time, horizon, probability, threshold, model_version)` with unique constraint (station_id, issue_time, horizon); duplicates are rejected/deduped
- `verification_results(id, prediction_id FK, observed_at, hit, missed, false_alarm, correct_negative)`

## JSON contract

See `docs/frontend-integration-contract.md`. The snapshot is `frontend/snapshot.json`, generated from `data/processed/winter_reports.json`. The contract was corrected and extended: VIDP example coordinates are 28.56667/77.11667; the snapshot schema now includes `historical`, `live` (currently an empty array) and `verification` (currently null); `forecast_hours` contains timestamps only, not weather objects.

## Real integrations verified

- None fully: no CDS token, no Neon database, no project model artifacts; a real Open-Meteo VIDP response has been fetched and validated, but it has not produced a model probability.

## Mock-only integrations

- ERA5 ingestion (synthetic NetCDF tests), LightGBM native train/save/load smoke test, Neon DB (SQLite), live forecast (mocked fetch/model loader).

## Known limitations

- Real LightGBM requires the native OpenMP runtime; this macOS environment now has Homebrew `libomp` installed and the native cycle was verified.
- ERA5/GFS distributions require monitoring; Open-Meteo supplies t925/t850 and its low-cloud percentage is normalized to the ERA5 fraction convention. ERA5 path remains unverified without credentials.
- The dashboard snapshot currently has no current weather or model probabilities (data unavailable); the contract supports them via `null`/`available: false`.

## Recommended review priorities

1. Correctness rules for visibility/fog/unknown and event gap merging (M1/M3 contract).
2. Temporal leakage in trend/cyclical features and issue-time feature frames in M6.
3. Calibration/threshold selection and class imbalance handling in M4.
4. M5 evaluation metrics (PR-AUC ties, bootstrap CI, event matching heuristics).
5. M9 verification semantics: baseline definition, unknown handling, event matching.
6. DB schema: constraint enforcement, duplicate prediction prevention.
7. Frontend contract conformance and the JSON schema stability of the snapshot.

## Corrections applied (this handoff)

- VIDP coordinates corrected to latitude 28.56667, longitude 77.11667 in config and in the contract examples.
- `scripts/build_dashboard_snapshot.py` was audited and now emits the stable location schema: `name`, `latitude`, `longitude`, `current_weather`, `fog_probabilities` (12h/24h/36h + `available`), `forecast_hours` (timestamps only), `alerts`, `models`, `historical`, `live`, `verification`.
- `historical` is the aggregate audit summary from winter reports; `alerts` are per-season activity summaries derived from the same winter reports. They are historical audit data, not live forecast outputs.
- `live` is currently an empty array and `verification` is currently null; live predictions cannot be generated here (no model artifacts, no populated database).
- A schema validation test (`tests/test_frontend_contract.py`) checks the generated snapshot against the documented contract.

## Codex responsibilities

Codex owns all frontend development: `frontend/index.html`, `frontend/styles.css`, `frontend/app.js`. Codex performs the independent review of the backend (correctness rules, leakage prevention, evaluation semantics, DB schema, pipeline reliability), refines the visual design and responsive behavior, and connects the frontend to the published JSON snapshot contract. Do not treat this document as a review or approval.
