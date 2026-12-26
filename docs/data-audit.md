# Dhundh data audit

This audit describes the data actually present in the repository. It does not claim that a forecasting model has been trained.

## METAR / ASOS labels

The repository contains 14 VIDP winter reports covering winter start years 2010 through 2023. Across the reports:

- Expected hourly labels: 40,430
- Covered hours: 38,254
- Weighted coverage: 94.6%
- Fog hours: 13,196
- Clear hours: 24,559
- Unknown hours: 499
- Independent fog events using the three-hour gap rule: 1,387

Coverage is uneven. The 2010–2011 winter has 68.8% coverage and the 2015–2016 winter has 85.7%; the other winters are above 90%. These lower-coverage winters should remain in the audit but should be reported explicitly in model evaluation.

## Features and model blocker

The repository does not contain a processed ERA5 feature dataset. The raw data directory contains METAR CSV files, but `data/era5/` and the processed feature inputs contain no usable ERA5 time series. Therefore a scientifically valid LightGBM training run cannot currently be completed from the checked-in data.

Training on METAR labels alone, substituting Open-Meteo forecast values for historical ERA5, or fabricating missing atmospheric features would violate the project methodology. The training scripts remain runnable once the ERA5 ingestion step produces the required eight variables:

`t2m`, `d2m`, `u`, `v`, `blh`, `lcc`, `t925`, and `t850`.

## Reproduction

Run the historical audit with:

```bash
.venv/bin/python scripts/run_metar_audit.py
```

Run the snapshot validation with:

```bash
.venv/bin/python scripts/validate_dashboard_snapshot.py
```

ERA5 ingestion requires `CDS_API_TOKEN`; production persistence requires `DATABASE_URL` or `NEON_DATABASE_URL`.

## Operational checks

A real current Open-Meteo GFS response for VIDP was fetched successfully. It returned UTC/GMT hourly timestamps and all configured variables; low cloud cover was returned in percent and is normalized to the 0–1 convention used by the ERA5 feature path. No saved VIDP model artifacts are present, so M6 correctly produced unavailable probabilities rather than zeros.

The M6 writer was exercised against local SQLite twice. The rerun remained idempotent at one station, four issue-time forecast-input rows and twelve prediction rows. Neon PostgreSQL was not tested because no database URL is configured.
