# Urban Pulse 4.1 — Central HCMC City Explorer

Historical release record. The active review branch now uses [District Explorer 4.2](DISTRICT_EXPLORER.md).

The map represents eight **approximate landmark-centred sampling points**, not the current administrative boundaries, surveyed area averages, or a network of physical sensors. The former district names orient visitors familiar with central Saigon and do not assert the current ward names. Click/tap a marker or use the accessible adjacent area buttons. Hover shows environmental values and their model timestamps. Profiles have shareable URLs with an area identifier, daily history/forecast, local background references, and engineering research questions.

## Public-source retrieval

| Feed | Data type | Cache interval | Source |
| --- | --- | --- | --- |
| Open-Meteo Forecast | Current weather estimates at eight requested coordinates | 300 s | https://open-meteo.com/en/docs |
| Open-Meteo / Copernicus CAMS | Model PM2.5, PM10 and US AQI | 300 s | https://open-meteo.com/en/docs/air-quality-api |
| NOAA Aviation Weather Center | VVTS METAR airport observation, separate from the map estimates | 300 s | https://aviationweather.gov/data/api/ |
| Open-Meteo Forecast daily | 30 complete local days and 7 forecast dates including today | 6 h | https://open-meteo.com/en/docs |
| Open-Meteo Historical Weather | 365 days ending seven days before the current date (provider lag allowance) | 24 h | https://open-meteo.com/en/docs/historical-weather-api |

The active city page checks its feeds every five minutes while open, using a shared per-process service, independent caches and locks. Other pages retain the original prototype's cache policy. This is not a background 24/7 collector. Provider observations and model updates do not necessarily change every five minutes; the fetch time is not the measurement/model time. Current calls are compact batched requests; eight locations still count as eight locations for Open-Meteo quota calculations. Daily or annual feeds are fetched only when an area profile requires them, not every five minutes. A public multi-worker deployment or heavy traffic would require quota monitoring and possibly a shared cache or approved paid plan. Open-Meteo free API is non-commercial and subject to provider rate limits; NOAA advises limited requests based on report frequency.

CAMS has a coarse global grid (about 45 km). Identical grid coordinates across areas are expected. Model weather may use shared grids too. The UI shows distinct returned coordinate counts, not fictional street-by-street rankings. The METAR report is an actual airport observation; it is never substituted for an area-specific observation or averaged with the model. Wind in knots is converted to km/h. Missing cells and missing days remain null; totals include only available records and coverage is explicitly shown. Historical daily estimates and forecast dates are separated. No claim of measured local weather, safety advice, flood depth or certified engineering analysis is made.

## Offline map data license and provenance

The simplified central HCMC map is derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Its data file is separately available under that license: `dashboard/assets/hcmc_osm.json.gz.b64`. The software code is independent of the ODbL dataset. This file contains a gzip-compressed JSON data extract encoded as base64 for text-only source control. Decode:

```python
import base64, gzip
from pathlib import Path
p = Path("dashboard/assets/hcmc_osm.json.gz.b64")
Path("hcmc_osm.json").write_bytes(gzip.decompress(base64.b64decode(p.read_text())))
```

Retrieved from `https://overpass-api.de/api/interpreter`, OSM base timestamp 2026-12-24T15:26:21Z. Extract query:

```text
[out:json][timeout:25];
(
 way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"](10.735,106.635,10.825,106.753);
 way["waterway"~"^(river|canal)$"](10.735,106.635,10.825,106.753);
 way["natural"="water"](10.735,106.635,10.825,106.753);
 way["leisure"="park"](10.735,106.635,10.825,106.753);
);
out geom;
```

The conversion tool `scripts/build_city_basemap.py` accepts the saved raw Overpass JSON. It retains major roads, river/canal centerlines, selected larger closed water/park ways, and simplifies coordinates. It omits tertiary roads, tiny segments, administrative boundaries and many other features, is not a navigation map, and is not continuously refreshed. River line width and marker size are visual styling, not measurements. Source coordinates are WGS84. The rendered map does not depend on a browser fetching third-party tiles; WebGL is required, and the area button list is an alternate interaction. This avoids storing or prefetching map tile images.

## Local history sources

Background reading is linked per profile (Vietnam Tourism, Vietnam National Authority of Tourism, national cultural data portal, Discover Saigon and Turtle Lake reference). Descriptions are brief paraphrases and research questions are illustrative, not measured site conditions. Approximate coordinates were selected for exploration; they should be checked against a survey before engineering work.

## Hosting

Deploy the existing review branch with the same `dashboard/app.py` entry point and Python 3.12 as documented in [DEPLOYMENT.md](DEPLOYMENT.md). The city map is now the landing page. The old Overview, comparison, flood calculator, methodology and biography remain available. No API credentials are required for the public feeds; actual availability is provider- and quota-dependent.

## Review results · 24 December 2026

- 59/59 unit tests passed in Python 3.12; 8/8 synthetic profile UI checks passed (including map rendering, layer selection, recent/annual range switching and back navigation).
- Original application's 15 page regression checks passed in offline, synthetic standalone and synthetic HTTP modes.
- Real public feed check returned weather, air and VVTS METAR successfully, covering eight requested positions; the Bến Thành recent/history responses had 37 daily dates (30 prior complete dates + 7 forecast dates) and 365 historical dates. The browser test confirmed 30/30 and 365/365 mean-temperature days on Landmark 81. Two distinct weather grid positions and one air-quality grid position were returned during the map check; these are not eight independent observations.
- Actual Chromium at 1440 × 1000: geographic basemap rendered; hovered Landmark 81 marker displayed its information, clicked marker navigated to `?area=landmark`, selected annual history, returned to map, changed map layer, and navigated by the area list. At 390 × 844, wide-map mode and Bến Thành profile navigation worked without root horizontal scrolling. No uncaught JavaScript errors observed in this test. The later monthly and threshold analysis also passed unit and fixture UI tests.
- The earlier four-context reference CSVs were unchanged, SHA-256 `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c` (current) and `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b` (history).
- The five-minute source-cache boundary, concurrent fetch coalescing and failure fallback were tested with an injected clock, not an uninterrupted production uptime test. Current GitHub CI and public-hosting acceptance are separate from these local results.
