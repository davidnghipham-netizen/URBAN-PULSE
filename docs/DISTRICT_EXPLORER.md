# Urban Pulse 4.2 — Central HCMC District Explorer

The active City explorer now opens **one historical district** per click, not a landmark or a ward. Select the polygon or adjacent button list. Optional landmark labels are non-pickable context only; older links such as `?area=ben-thanh` redirect to the appropriate district key. The profile has four sections: Current conditions, History & outlook, Climate & terrain, and Data & evidence.

## Geography and scope

Ten historical central urban districts: 1, 3, 4, 5, 6, 10, 11, Bình Thạnh, Phú Nhuận and Tân Bình. This is the selected central study footprint, not the entire enlarged 2026 municipality or all former districts. Viet Nam removed its district administrative tier in July 2025 (see [Law 72/2025/QH15, Article 51](https://english.luatvietnam.vn/law-on-organization-of-local-administration-no-72-2025-qh15-dated-june-16-2025-of-the-national-assembly-403006-doc1.html)); the polygons are explicitly historical research geography.

The boundaries are extracted from the full, unsimplified **geoBoundaries VNM ADM2 2020** dataset, boundary ID `VNM-ADM2-81297802`, supplied by OCHA ROAP and Government of Viet Nam, distributed under CC BY 3.0 IGO. Metadata: https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM2/. The input full GeoJSON was downloaded on 24 December 2026 from the snapshot URL returned by the metadata endpoint. The source-specific shape IDs, original polygon rings rounded to five decimals and five deterministic interior sample coordinates per district are retained in the separate asset `dashboard/assets/districts_2020.geojson`. Derived area is a local planar approximation, not an official administrative statistic. Rebuild with `python scripts/build_districts.py path/to/full.geojson`. Source license: https://creativecommons.org/licenses/by/3.0/igo/.

The original detailed, local ODbL OpenStreetMap street/water/park extract is unchanged and still renders when the browser cannot access external map tiles. It covers the original central extent, not every street in the expanded district footprint. The optional online street basemap uses CARTO/OSM (browser connectivity required) for wider context. Attempts to retrieve expanded offline Overpass strips returned gateway/time-out errors; no fabricated road geometry was added. See [4.1 map scheme and ODbL provenance](CITY_EXPLORER.md). Optional landmark labels preserve the prior eight coordinates as orientation only. Current weather colours are model values at the representative interior anchor of each district, not measured polygon-wide averages.

## Public sources and cadence

| Provider/dataset | Role | Update policy |
|---|---|---|
| Open-Meteo Forecast | Ten batched current anchors: temperature, apparent temperature, humidity, wind, precipitation, WMO condition, cloud, surface pressure, dew point; 30 complete daily model dates and 7 forecast dates | 5 minutes current; 6 hours daily |
| Copernicus CAMS via Open-Meteo | PM2.5, PM10 and US AQI model values | 5 minutes |
| NOAA Aviation Weather Center | VVTS airport METAR observation, independent of district estimates | 5 minutes checks; provider observation cadence varies |
| Open-Meteo Historical Weather | 365-day historical daily model series, ends 7 days before current date | 24 hours |
| **MET Norway Locationforecast** | Separate point forecast at the selected district anchor; temperature, relative humidity, wind, cloud, one-hour precipitation | On-demand, at least 30 minutes and never before HTTP Expires; uses If-Modified-Since |
| **NASA POWER** | Regional daily solar radiation, temperature and precipitation, single shared point (10.78°N, 106.70°E), 365-day requested UTC series ending 14 days before today | 24 hours, shared across profiles |
| **SRTM 90 m via OpenTopoData** | 50 interior samples across ten districts; show five samples within selected district | 7 days, one batched request |

The primary data checks run only while the page is open. No 24/7 collection is claimed. Additional providers are on demand when a profile opens and use independent lock-protected caches, source-specific expiry, normalized payloads and a 15-minute retry cooldown. MET identification uses the public project URL and four-decimal coordinates. Its API cache headers and conditional request are honored. NASA POWER is queried once for the city region, not redundantly per district. OpenTopoData allows up to 100 locations/request; our 50 are batched. External availability and quotas are not guaranteed. The former 4.1 cache keys and frozen reference files remain untouched.

## Analysis rules

- Primary weather valid times and fetch times are distinct, WMO codes are interpreted via documented mapping, rain totals retain the provider interval.
- MET comparison selects the nearest valid timestamp within 60 minutes of the primary model valid time. It shows the exact time gap and separate values/differences for air temperature, relative humidity and wind (converted m/s to km/h). No simple average or replacement is made; when either feed is stale/unavailable, paired interpretation is suppressed. Model agreement is not independent observational evidence, and models may share meteorological inputs.
- NASA data are UTC-day regional history, not an independent district weather measurement. Do not directly blend UTC-day regional precipitation with ICT-day Open-Meteo totals. NASA fill values become missing. Ratios show numeric coverage; monthly bars use available days only. Solar data may have substantial lag.
- SRTM is an elevation surface at ~90 m resolution. Five samples describe only those points, not district extrema, actual road heights, elevation survey, drainage or flood-risk prediction.
- Observed METAR remains airport-only. No synthetic fill values, no site sensor claims, no safety certificate.
- Raw values and source timestamps/status are downloadable in CSV. Historical series separately distinguish forecast dates; 14 consecutive nonmissing daily means are needed for seven-day comparison.
- The public-free endpoints are subject to their respective quotas and licenses. Review hosting should monitor usage; a larger production deployment may need a shared multi-worker cache and approved plans.

## Provider documentation and attribution

- Open-Meteo: https://open-meteo.com/en/docs
- Copernicus CAMS: https://open-meteo.com/en/docs/air-quality-api
- NOAA Aviation Weather Center: https://aviationweather.gov/data/api/
- MET Norway: https://api.met.no/weatherapi/locationforecast/2.0/documentation and https://docs.api.met.no/doc/TermsOfService.html
- NASA POWER: https://power.larc.nasa.gov/docs/services/api/temporal/daily/
- NASA/USGS SRTM via OpenTopoData: https://www.opentopodata.org/datasets/srtm/ and https://www.opentopodata.org/

## Verification · 24 Dec 2026

Real provider calls: all six current/complementary feeds responded; weather/CAMS provided ten requested positions, MET gave 91 forecast valid times for District 1, NASA returned 365 daily rows (365 valid temperature and precipitation, 294 valid solar days), SRTM supplied five District 1 interior samples from the successful 50-point request. The Open-Meteo daily responses returned 37 dates (30 past, 7 forecast) and 365 annual dates. These are empirical checks, not guaranteed uptime or precision.

- 64 unit tests passed, including five new tests for polygon/sample integrity, units, UTC/missing values, forecast matching and provider caching/fallback.
- 10/10 district profile fixtures passed, plus the 15 older page checks in offline, standalone and HTTP fixture modes.
- Chromium desktop clicked directly inside District 1 polygon, opened its one district view, checked all four profile tabs (MET pair, NASA/SRTM, 30/365-day range and data evidence), navigated back and selected Phú Nhuận. No uncaught JavaScript errors were observed.
- Mobile 390 px deep-link route resolved the old landmark URI to District 1 with no root horizontal overflow.
- The original two reference CSV SHA-256 hashes remain unchanged: current `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c`, history `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b`.
- Online external street tiles have not been verified in this network-restricted browser. Public-hosting and the new GitHub CI are separate acceptance checks. No merge to main is authorized by this review.
