# Operational inference and verification

The local flow is Open-Meteo GFS → unit normalization → backward-looking
features → model schema and checksum validation → prediction → optional
validation-fitted calibration → database → snapshot → dashboard. Missing
inputs or models produce unavailable records in memory. Only valid
probabilities are persisted as issued forecasts.

## Input mapping

| ERA5 input | GFS hourly field | Normalized units |
|---|---|---|
| 2 m temperature | `temperature_2m` | °C |
| 2 m dew point | `dew_point_2m` | °C |
| 10 m u/v wind | `wind_speed_10m`, `wind_direction_10m` | m/s, meteorological direction in degrees |
| Boundary-layer height | `boundary_layer_height` | m |
| Low cloud cover | `cloud_cover_low` | fraction, divided by 100 |
| 925/850 hPa temperature | `temperature_925hPa`, `temperature_850hPa` | °C |

ERA5 uses hourly reanalysis on its 0.25° grid. The nearest cached VIDP
cell is 28.5° N, 77.0° E. GFS uses Open-Meteo's selected grid point and
hourly output. The real VIDP response checked during development returned
28.525871° N, 77.109375° E. Native resolution and interpolation can vary
by field. Boundary-layer and cloud parameterizations differ between models.
Matching units do not establish equivalent distributions or predictive skill.
See [Open-Meteo GFS documentation](https://open-meteo.com/en/docs/gfs-api).

The Forecast API stitches model runs. The stored issue time is the most
recent nominal six-hour UTC cycle, and creation time records when Dhundh
actually issued the prediction. This does not establish the upstream run's
initialization time. Avoid retrospective backfilling from this endpoint.
Use archived single-run inputs for strict run-based evaluation.

## Persistence and verification

Predictions retain their original probability, model version, source features,
status and creation time. The existing uniqueness constraint preserves the
first prediction for a station, issue time and horizon even if a later model
is deployed. Schema initialization adds the new columns to existing tables.

Verification waits until the target hour has ended, matches station and
target hour against minimum valid METAR visibility, and excludes unknown
observations. Reports are grouped by station, horizon and model version.
Persistence uses the issue-hour observation. Fog means visibility below
1,000 m. Event matching uses overlap of episodes grouped by the configured
three-hour separation rule. Live skill remains unavailable until real
issued forecasts and subsequent observations exist.
