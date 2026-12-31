# Dhundh

Historical and live fog forecasting for the VIDP station (India).

## Current status

- IMPLEMENTED: METAR audit, ERA5 cache/download safeguards, shared feature engineering, LightGBM training code, evaluation utilities, GFS input parsing, database layer, verification logic, and static dashboard.
- TESTED: 113 automated tests, Python compilation, JavaScript syntax, snapshot validation, and a real VIDP Open-Meteo response.
- PARTIALLY COMPLETED: the two original ERA5 smoke-test requests completed successfully and their NetCDF files were validated outside the repository. The full historical ERA5 cache and training dataset are still absent.
- BLOCKED: real model training and live probabilities because no validated historical ERA5 dataset or model artifacts are present locally, and no model artifacts are stored in Git.
- NOT OPERATIONAL: scheduled live inference and long-term verification. They require validated model artifacts, `DATABASE_URL`, and subsequent real observations.

No production forecast probabilities or model performance metrics are claimed until the real ERA5-to-model pipeline has completed.

## Setup

- Python 3.11+ with the project virtual environment: `.venv`
- Install dependencies: `pip install -r requirements.txt` (currently: requests, numpy, pandas, pyarrow, pytest, xarray, lightgbm, sqlalchemy)
- Note: LightGBM training/loading is verified locally after installing Homebrew `libomp`; no project model is claimed until the real ERA5 feature dataset is available.

## Usage

### Local application

See [Operational inference and verification](docs/operational-inference.md)
for the GFS mapping, limitations and forecast lifecycle.

Create the environment and install dependencies from the repository root.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export DATABASE_URL="sqlite:///data/processed/dhundh-local.db"
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/serve_local.py
```

Open http://127.0.0.1:8000. The local server serves the dashboard and generates
the JSON response from the snapshot builder at `/api/snapshot` and
`/snapshot.json`. Refresh reads the configured database again. The static
Cloudflare deployment continues to use a prebuilt `snapshot.json`.
The local server binds to loopback and is intended for development.

SQLite is a convenient local database. For PostgreSQL or Neon, set
`DATABASE_URL` to the connection string in your environment and run
`scripts/init_db.py` against that database. Keep connection strings out of
Git. The Python driver supports `postgresql://` and `postgresql+psycopg://`.
Schema initialization creates missing tables and includes the existing
forecast-input source column update. Production schema changes need review
before running against an existing database.

The data flow is GFS inputs → shared features → validated model artifacts →
prediction records in the database → snapshot builder → dashboard. Without
trained artifacts, inference cannot produce forecasts. Local startup and
historical summaries can be used before training finishes.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/build_dashboard_snapshot.py
.venv/bin/python scripts/validate_dashboard_snapshot.py
```

The snapshot build command writes the static file. Once genuine models have
been trained and validated, use `scripts/run_live_forecast.py` with the same
database configuration and model directory. The local API reads persisted
predictions. It does not run inference on page requests.

Run the existing METAR/ASOS audit pipeline:

```
.venv/bin/python scripts/run_metar_audit.py
```

Regenerate winter reports:

```
.venv/bin/python -m dhundh.pipelines.metar_audit
```

Download and validate missing ERA5 monthly files explicitly:

```
.venv/bin/python scripts/download_era5.py --start 2010-11-01T00:00:00Z --end 2024-03-01T00:00:00Z
```

Check cache readiness without contacting CDS:

```bash
.venv/bin/python scripts/era5_status.py
```

Build the training dataset from validated local ERA5 files. This command never contacts CDS:

```
.venv/bin/python scripts/build_training_dataset.py --start 2010-11-01T00:00:00Z --end 2024-03-01T00:00:00Z
```

Train LightGBM models for the 12h, 24h and 36h horizons:

```
.venv/bin/python scripts/train_models.py
```

Validate model files, metadata, feature schema and checksums before inference:

```
.venv/bin/python scripts/validate_model_artifacts.py --models-dir models
```

Package validated models for a versioned GitHub Release:

```
.venv/bin/python scripts/package_model_artifacts.py --models-dir models --output /tmp/dhundh-models.tar.gz
```

Publish that archive as a release asset, then configure repository secrets `DHUNDH_MODEL_ARTIFACT_URL` and `DHUNDH_MODEL_ARTIFACT_SHA256`. The live workflow downloads the exact URL, verifies the outer SHA-256 and the internal model checksums, and only then runs inference. The URL is kept as a secret because release URLs may contain signed query parameters.

Build the static dashboard snapshot (reads `data/processed/winter_reports.json`):

```
.venv/bin/python scripts/build_dashboard_snapshot.py
.venv/bin/python scripts/validate_dashboard_snapshot.py
```

Run live inference into the configured database:

```
DATABASE_URL='postgresql+psycopg://...' .venv/bin/python scripts/run_live_forecast.py
```

Run verification for due predictions:

```
DATABASE_URL='postgresql+psycopg://...' .venv/bin/python scripts/run_verification.py
```

Serve the frontend (static files; any static server works, e.g. `python -m http.server`):

```
cd frontend && python -m http.server 8000
```

## Configuration

`dhundh/config.py` holds all settings: station, sample window, winter windows, ERA5 coordinates/variables, Open-Meteo location and live horizons (12, 24, 36).

## Environment variables

- `CDS_API_TOKEN`: optional alternative to `~/.cdsapirc` for Copernicus ERA5 CDS ingestion. A personal CDS API token and accepted dataset terms are required for real downloads. `CDS_API_URL` is optional.
- `DATABASE_URL` or `NEON_DATABASE_URL`: required for the SQLAlchemy database layer (Neon PostgreSQL in production; unverified here).
- No other credentials are required.

## Layout

- `dhundh/config.py` — configuration
- `dhundh/data_sources/` — network data sources (IEM ASOS, Copernicus ERA5 CDS, Open-Meteo GFS)
- `dhundh/data_processing/` — metar parsing, observation loading, ERA5 dataset loading, feature engineering (M3)
- `dhundh/models/` — LightGBM wrappers, isotonic calibration, threshold selection, artifact registry
- `dhundh/evaluation/` — metrics (PR-AUC, precision, recall, FAR, Brier, reliability), event-level evaluation, bootstrap CIs by day, input distribution comparison
- `dhundh/pipelines/` — audit, live forecast pipelines
- `dhundh/db.py` — SQLAlchemy models (stations, observations, forecast inputs, predictions, verification results)
- `scripts/` — runnable entry points
- `.github/workflows/` — tests, six-hour inference and daily verification workflows
- `frontend/` — static dashboard (Leaflet, dark weather-intelligence workspace with overview, forecast, historical, performance and about views)
- `tests/` — unit tests (mocked external dependencies)

## Unverified integrations

- ERA5 CDS ingestion: requires accepted dataset terms and a CDS API token; no successful historical ERA5 file has been validated in this repository yet.
- LightGBM training/loading: verified locally with Homebrew `libomp`; no project model has been trained because the real ERA5 dataset is not present.
- Neon PostgreSQL: database layer implemented with env-var configuration; integration tests use SQLite.
- Open-Meteo live forecast: a real VIDP GFS response was verified, including UTC timestamps, units, required variables and low-cloud conversion from percent to the ERA5 fraction convention; live model inference remains unavailable without trained artifacts.

The scheduled inference and verification workflows are dormant until the `DATABASE_URL` GitHub secret is configured. Model artifacts must also be supplied in the `models/` directory or downloaded by a deliberate release/artifact step before probabilities can be generated. The live workflow validates artifact metadata and checksums before running.

## Static deployment

The deployable output is the `frontend/` directory. It contains no server-side runtime dependency. Generate a current snapshot before deployment, then publish the directory with Cloudflare Pages using no build command and `frontend` as the output directory when configuring from the repository root. The browser reads `snapshot.json` relative to `index.html` and shows explicit unavailable states when live records or model artifacts are absent.

For a CLI deployment, install Wrangler and authenticate with a Cloudflare API token that has Pages deployment permission, then run:

```bash
npx wrangler pages deploy frontend --project-name <cloudflare-pages-project>
```

No Cloudflare credentials or Pages project are configured in this environment, so no public deployment is claimed. Before deploying, run `scripts/build_dashboard_snapshot.py`, `scripts/validate_dashboard_snapshot.py`, `node --check frontend/app.js`, and `python -m pytest -q`.

## Data

Raw data is kept outside Git under `data/raw`, processed data under `data/processed`. Winter reports are written to `data/processed/winter_reports.json`.

See [`docs/data-audit.md`](docs/data-audit.md) for the measured METAR coverage and the current ERA5 training-data blocker.
