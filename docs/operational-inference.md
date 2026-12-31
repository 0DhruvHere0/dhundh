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

Inference requests one `gfs_global` run from the
[Single Runs API](https://open-meteo.com/en/docs/single-runs-api).
The selected initialization is 12 hours before the nominal six-hour issue
cycle. All backward tendencies use that same run. The run time and lead
are stored with the input provenance. If the run is unavailable, inference
fails closed without switching to a stitched forecast. The database creation
time records when Dhundh stored the prediction. This selection does not prove
the run was available at the nominal issue time. Use archived availability
timestamps and GFS/ERA5 paired validation before making operational skill
claims. Avoid retrospective backfilling.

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
