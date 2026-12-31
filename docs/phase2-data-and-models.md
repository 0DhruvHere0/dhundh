# Phase 2: ERA5, features, models and evaluation

## Current status

The code for M2-M5 is implemented and covered by unit tests. No model artifacts or performance metrics are claimed by this document because the full historical ERA5 training dataset is not present.

The original Single Levels request `0d1c2286-86cb-42f6-a085-32f32c6e84ef` and Pressure Levels request `d13d155a-122a-4428-b1be-a2b1accbec90` later completed successfully. Small NetCDF results were retrieved outside the repository and validated. These smoke tests do not constitute the historical training dataset; the full monthly cache remains to be downloaded explicitly.

The measured METAR audit remains the source of label counts. See [`data-audit.md`](data-audit.md).

## ERA5 ingestion

The ingestion uses the official `cdsapi` client and the current CDS dataset names:

- `reanalysis-era5-single-levels` for 2 m temperature/dew point, 10 m wind, boundary-layer height and low cloud cover.
- `reanalysis-era5-pressure-levels` for temperature at 925 and 850 hPa.

Requests are split by calendar month, cached as NetCDF under `data/raw`, retried, and filtered to the requested VIDP point using the nearest ERA5 grid cell. The processed row representation uses UTC timestamps and the stable project names `t2m`, `d2m`, `u`, `v`, `blh`, `lcc`, `t925`, and `t850`.

Set up access once by accepting the terms on the two CDS dataset pages and configuring either:

```text
~/.cdsapirc
url: https://cds.climate.copernicus.eu/api
key: <PERSONAL-ACCESS-TOKEN>
```

or the environment variables `CDS_API_TOKEN` and optionally `CDS_API_URL`. Download missing monthly files explicitly:

```bash
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/download_era5.py --start 2010-11-01T00:00:00Z --end 2024-03-01T00:00:00Z
```

The downloader resumes from validated monthly NetCDF files and records request state in `data/raw/era5_downloads.json`. It does not automatically retry a rejected request. After downloads complete, build the dataset locally:

```bash
.venv/bin/python scripts/build_training_dataset.py --start 2010-11-01T00:00:00Z --end 2024-03-01T00:00:00Z
```

Dataset construction never contacts CDS. Missing or invalid periods are reported with the exact files that must be downloaded.

The current raw dependency table is intentionally small:

| Feature/input | ERA5 source | Units after extraction | Required |
|---|---|---|---|
| `t2m`, `d2m` | Single Levels: 2 m temperature/dew point | Celsius | Yes |
| `u`, `v` | Single Levels: 10 m wind components | m/s | Yes |
| `blh` | Single Levels: boundary-layer height | m | Yes |
| `lcc` | Single Levels: low cloud cover | fraction 0–1 | Yes |
| `t925`, `t850` | Pressure Levels: temperature at 925 and 850 hPa | Kelvin in ERA5; converted to °C by the extractor | Yes |

The feature code derives relative humidity, dew-point depression, wind speed, inversion strength, backward 3-hour and 6-hour tendencies, and calendar cycles from those eight inputs. Total cloud cover, surface pressure, mean sea-level pressure, pressure-level humidity, pressure-level wind and geopotential are not used by the current feature schema and are not requested.

The configured historical range is `2010-11-01T00:00:00Z` through `2024-03-01T00:00:00Z`, covering the 2010–11 through 2023–24 winter windows. Acquisition is limited to the 70 November–February winter months plus the March 1 endpoint for each configured winter; spring through autumn months are not requested. Raw requests use a small 0.5° × 0.5° bounding box around VIDP and nearest-grid extraction; the airport remains a proxy for the nearest ERA5 grid cell. ERA5 temperatures are stored in Kelvin and converted to Celsius before feature calculations.

Report cache readiness without contacting CDS:

```bash
.venv/bin/python scripts/era5_status.py
```

For a deeper local audit, run `.venv/bin/python scripts/audit_era5_cache.py`.
It records file checksums, units, missing-value counts, grid coordinates and
paired timestamp alignment in `data/raw/era5_validation.json`. The download
manifest remains owned by the downloader. Dataset construction requires this
audit to pass and reads the existing winter METAR CSV files locally.
The builder writes a dataset summary beside the Parquet file as
`training_dataset.report.json`.

PR-AUC is reported as average precision over distinct score thresholds.
False-alarm ratio is false positives divided by all positive predictions.
Calibration is fitted on the validation winter only. ERA5 is retrospective
reanalysis, so its issue-time features may be more accurate than operational
GFS inputs. Evaluate that distribution difference before relying on forecasts.

## M3 dataset rules

Rows are limited to 00, 06, 12 and 18 UTC issue times. Features use issue-time weather and backward-looking 3-hour and 6-hour tendencies. Targets are the visibility-derived METAR labels at issue time plus 12, 24 or 36 hours. Unknown target labels are dropped for that horizon; missing weather inputs remain missing and are never converted into clear labels.

## M4 training

After the dataset exists:

```bash
.venv/bin/python scripts/train_models.py
```

The experiment path uses winter-based splits: winters through 2021 for training, winter 2022 for validation, and winter 2023 for the held-out test. Calibration and the F1 threshold are learned from validation data only, and calibration is skipped when validation data has fewer than 20 rows or lacks both classes. Model text files and JSON metadata are written to `models/`, which is excluded from Git.

Evaluate saved artifacts only after training:

```bash
.venv/bin/python scripts/evaluate_models.py
```

This writes `docs/evaluation-report.json` and evaluates the untouched 2023 winter test split against persistence, humidity-wind and climatology baselines. The report includes day-bootstrap PR-AUC intervals and event-level scores.

## M5 evaluation

The evaluation utilities provide PR-AUC, precision, recall, false-alarm rate, Brier score, confusion matrices, reliability bins, fog-event grouping and day-level bootstrap support. A held-out metric must only be calculated after feature, model, calibration and threshold decisions are frozen. Until ERA5 is downloaded and the real dataset is built, there are no valid model metrics to report.

## Model artifacts

Model files are intentionally excluded from Git. A valid model directory contains `model_h12.txt`, `model_h24.txt`, `model_h36.txt`, and `metadata.json`. Metadata records the feature schema, supported horizons and SHA-256 checksums. Validate an artifact directory with:

```bash
.venv/bin/python scripts/validate_model_artifacts.py --models-dir models
```

Live inference rejects missing, incompatible or checksum-mismatched artifacts and leaves probabilities unavailable.

To distribute approved models without committing them to Git, package the validated directory:

```bash
.venv/bin/python scripts/package_model_artifacts.py --models-dir models --output /tmp/dhundh-models.tar.gz
```

Upload the archive to a versioned GitHub Release and configure repository secrets `DHUNDH_MODEL_ARTIFACT_URL` and `DHUNDH_MODEL_ARTIFACT_SHA256`. The live workflow fetches that exact URL, checks the archive digest, safely extracts only the four expected files, and validates the embedded metadata checksums before using the models. Missing configuration, HTTP authentication failures, checksum mismatches, invalid archives and model validation failures are reported as separate errors.

## Recovering an existing CDS request

Inspect local readiness and, optionally, query an existing request without
submitting or downloading anything.

```bash
.venv/bin/python scripts/era5_status.py --request-id REQUEST_ID
```

The remote dataset and request parameters are matched to the local manifest.
An accepted request is not a validated file. The downloader is sequential
to limit load on CDS. New submissions record the request ID before waiting
for the result. A connection failure during submission may leave the
submission outcome unknown. Reconcile that entry against the CDS request
history before taking any further action.

If a downloader has stopped and an existing request is successful, recover
it with the matching target from the manifest.

```bash
.venv/bin/python scripts/recover_era5_request.py --request-id REQUEST_ID --target PATH_FROM_MANIFEST
```

Recovery checks the remote request identity and validates the temporary
NetCDF before installing it. It refuses to run while the standard downloader
is active. Keep a single manifest writer. For accepted or running requests,
leave them in place and check later. Never rerun a submission to recover
an unknown request. Invalid existing files require manual inspection.

At the December 31, 2026 diagnostic, CDS reported the March 2011 Pressure
Levels request as accepted. Four of 70 chunks had both files validated.
The March Single Levels file was present. The active downloader used the
older blocking client, so its request ID was reconciled against CDS request
parameters. This is a point-in-time observation. Use the status command for
current state. The available complete months cover one winter and cannot
support the configured independent winter-based training, validation and test
splits.

## Verified locally

- `cdsapi` 0.7.7 imports in the project virtual environment.
- LightGBM 4.7.0 can train, save, reload and predict after installing Homebrew `libomp`.
- The full test suite passes with synthetic fixtures only; synthetic fixtures are not production data.
