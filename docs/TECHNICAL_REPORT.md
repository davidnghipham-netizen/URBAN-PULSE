# Technical methodology

## Research question
How can publicly available environmental data and simple geometric calculations support preliminary reasoning about heat exposure, urban environmental conditions and existing building entrances in a dense city?

Urban Pulse is a student analytics prototype, not an environmental monitoring network or a hydrological forecast system. The flood module was inspired by the practical challenge of a raised road reducing the clearance between street water and the doorway of an existing house.

## Environmental data pipeline
Four approximate geographic points are requested as batches from the Open-Meteo weather and air-quality APIs. The service validates response shape, reported units, timestamps and numeric ranges, records retrieval/model timestamps, and preserves missing data as null. Weather and air-quality model values are aligned by local ISO timestamp over the preceding 7, 14 or 30 complete ICT calendar days (up to 2,880 time-location keys). A distinct time-location row can contain one or both source types; availability is reported for each variable. Forecasts use the next complete hourly intervals to avoid presenting earlier hours as future output.

Matched comparisons use only timestamps with valid observations at every requested context, avoiding unfair means with unequal time coverage. The service keeps the most recent successful response for each independent source in SQLite, using a primary-key lookup. A validated in-memory view avoids repeated SQLite decoding; normalized results are memoized by source receipt, current hour and history window. HTTP returns the already-normalized finite JSON directly. Successful retrievals append metadata and a SHA-256 of the serialized payload to a bounded 200-entry SQLite journal. The journal hashes identify the received cache payload; they do not independently prove provider authenticity. Cold requests are concurrent, with a 15-minute cache TTL and a 60-second cooldown after fetch failures. When enabled, the view refreshes every minute while open (off by default); normal provider retrieval follows the TTL and manual retrieval has a two-minute cooldown. A failed source does not preclude use of the other. Stale values remain visibly labelled. The public application uses exactly the same service as local FastAPI mode.

## Descriptive analysis
The 13 source variables are temperature, apparent temperature, precipitation, relative humidity, wind speed, dew point, cloud cover, shortwave radiation, PM2.5, PM10, US AQI, nitrogen dioxide and ozone. Heat gap is derived from apparent minus air temperature. The comparison page offers matched hourly values, complete-day means/maxima/minima, local clock-hour means with sample counts, and within-context paired scatterplots and Pearson correlations (minimum 24 finite pairs; no correlation if a variable is constant). Two successive complete seven-day periods can be compared. Rainfall totals and solar radiation intervals belong to the start of the preceding hour; incomplete boundary days are excluded from complete-day aggregation. No causal or statistical significance claim is inferred from these descriptive analyses.

## Thermal and air-quality interpretation
The apparent–air temperature difference is a descriptive contextual indicator, not an independently measured cooling effect. Wind at 10 m is a rough environmental input and cannot determine building-scale ventilation. Air pollution values are model outputs, not measurements made by the student. Geographic comparisons must account for shared model grid cells. The project uses no training or claims of predictive accuracy.

## Building adaptation scenario
The geometry uses a common relative elevation datum. The user controls an assumed exterior water surface separately from precipitation; rainfall alone cannot establish local water levels. Positive entrance margin means the assumed water elevation is below the threshold, negative means it is above, and zero means it reaches the threshold. The interface compares existing, barrier-only, floor-rise-only and combined scenarios as geometric alternatives. At zero assumed water depth, there is no standing water; margins reference the raised road datum. Ceiling clearance decreases one-for-one with the floor rise, which exposes a trade-off in existing buildings.

The geometry does not determine structural feasibility, water flow, drainage capacity, interior flood depth, accessibility or safety. Real studies would require surveyed levels, rainfall/drainage and flood data, structural inspection and suitable engineering standards.

## Performance and validation
Automated unit/integration tests use clearly identified synthetic fixtures and temporary databases. The local release preparation additionally tests the live local API and Streamlit pages, audits the old database without write access, exports the sourced current and recent dataset, and measures repeated roundtrips. The resulting validation report distinguishes unavailable or stale values from fresh/cached source values. Latency is measured on the actual machine, not assumed. No result from test fixtures is used as empirical evidence of environmental conditions.

## Reproducible output
The interface exports current source data, recent model history, comparisons and flood-scenario inputs/outputs in CSV format. The two archived reference CSVs are public model estimates with explicit source, grid, timestamp and snapshot metadata. Local validation logs and raw cache/database files are intentionally excluded from the public repository. Only aggregated, non-sensitive validation evidence is intended for publication following review.

## References
- Open-Meteo forecast API: https://open-meteo.com/en/docs
- Open-Meteo air-quality API (Copernicus CAMS): https://open-meteo.com/en/docs/air-quality-api
