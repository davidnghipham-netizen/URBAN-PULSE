# Reference validation · development environment

Run time (UTC): 2026-12-22T11:15:43.832287+00:00.
Results below were measured in the development environment before release; they do not certify engineering performance or model accuracy.

## Automated validation

- Unit/integration tests: 32 passed, 0 skipped, 32 total.
- Streamlit pages tested via local HTTP: 5/5.
- Streamlit pages tested in hosted/direct mode: 5/5.
- All five pages also passed with the HTTP backend intentionally unavailable; archived 14-day paired analysis returned 336 valid hours.

## Environmental data

- Weather: live (retrieval UTC: 2026-12-22T11:15:35.292286+00:00).
- Air: live (retrieval UTC: 2026-12-22T11:15:36.005059+00:00).
- 30-day model time-location rows: 2880/2880 (unique keys: 2880).
- Rows containing at least one numeric environmental variable: 2880.

| Variable | Available hourly values |
|---|---:|
| temperature_2m | 2880 |
| apparent_temperature | 2880 |
| precipitation | 2880 |
| wind_speed_10m | 2880 |
| relative_humidity_2m | 2880 |
| dew_point_2m | 2880 |
| cloud_cover | 2880 |
| shortwave_radiation | 2880 |
| pm2_5 | 2880 |
| pm10 | 2880 |
| us_aqi | 2880 |
| nitrogen_dioxide | 2880 |
| ozone | 2880 |

Data are public model-derived estimates, not local sensor observations. Stale or unavailable status is retained; the 30-day window has at most 2,880 time-location keys.

## Local API performance

| Request | HTTP roundtrip (ms) | Service (ms) | Weather | Air |
|---:|---:|---:|---|---|
| 1 | 7541.65 | 7507.27 | live | live |
| 2 | 22.19 | 0.06 | cache | cache |
| 3 | 22.19 | 0.07 | cache | cache |
| 4 | 13.94 | 0.06 | cache | cache |
| 5 | 13.65 | 0.07 | cache | cache |
| 6 | 13.46 | 0.09 | cache | cache |

Median two-source cached HTTP roundtrip: 13.94 ms over 5 samples.
This is a local HTTP roundtrip, not browser rendering time or a controlled comparison against the earlier prototype.

Legacy database unavailable for local audit; not bundled with the public release.

No raw local database, machine-specific paths or credentials are included in this report.

## Reproducible interpretation

The reference covers 22 November–21 December 2026 (ICT), with 720 matched hours per requested context. All four requested contexts shared one returned weather grid coordinate pair and one returned air-quality grid coordinate pair. These model estimates do not establish building-scale microclimate or land-use effects.

| Context | Mean air temperature (°C) | Mean apparent − air temperature (°C) | Mean PM2.5 (µg/m³) |
|---|---:|---:|---:|
| School | 29.10 | 5.05 | 25.15 |
| Dense urban | 29.05 | 5.04 | 25.15 |
| Park | 29.10 | 5.08 | 25.15 |
| Residential | 29.15 | 5.04 | 25.15 |

Means use the same 720 matched time keys. The files below are explicitly labelled archived_reference, not current conditions. Attribution: Open-Meteo and Copernicus CAMS.

- `data/reference_history.csv` SHA-256: `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b`
- `data/reference_current.csv` SHA-256: `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c`
