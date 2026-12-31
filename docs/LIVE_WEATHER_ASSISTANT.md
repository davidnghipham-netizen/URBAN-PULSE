# Urban Pulse 4.3 — Live weather and weather assistant

## Data flow and provenance

The city view and the assistant use the same process-scoped CityService singleton and isolated cache keys. Each primary provider has its own lock, TTL, validation, fetch timestamp and stale fallback. The city dashboard displays new cached results every 60 seconds; primary provider requests are limited to approximately five minutes per app process. A single background daemon starts when the first visitor opens a city or assistant view and independently checks cache expiry every 30 seconds (five-minute primary TTL) until the process stops. Set `URBAN_PULSE_BACKGROUND=0` to disable background polling. This is not a guaranteed continuous 24/7 station recorder: machines off, sleeping hosts, outages and free-tier limits pause retrieval. No raw-stream archive has been promised; the SQLite service cache retains recent provider responses.

| Feed | Nature | Check interval |
|---|---|---|
| [Open-Meteo](https://open-meteo.com/en/docs) | Model at ten representative historical-district coordinates | 5 min |
| [CAMS](https://open-meteo.com/en/docs/air-quality-api) | Air-quality model at the same locations; shared grid possible | 5 min |
| [NOAA Aviation Weather Center](https://aviationweather.gov/data/api/) | Actual VVTS airport METAR observations, last 24 h | 5 min |
| [IEM VVTS archive](https://mesonet.agron.iastate.edu/sites/site.php?network=VN__ASOS&station=VVTS) | Open CSV archive of the same airport reports, separately retrieved | 15 min |
| [MET Norway](https://api.met.no/weatherapi/locationforecast/2.0/documentation) | Supplementary model, matched valid times, on demand | Provider expiry, at least 30 min |
| Historical Open-Meteo | Historical model and daily outlook, on demand | 6/24 h |
| [NASA POWER](https://power.larc.nasa.gov/) | Coarse regional historical weather/solar series, not district observations | 24 h |
| [OpenTopoData SRTM](https://www.opentopodata.org/datasets/srtm/) | Five static terrain samples per district, not flood simulation | 7 days |

Airport humidity is a Magnus-formula approximation derived from the observed temperature and dew point, not a separate humidity sensor. The two local archive feeds are not independent measurements. Duplicates and future timestamps are excluded; missing values are not zero. Airport readings over two hours old are explicitly flagged. Model-valid-time, observation time, and retrieval time are distinct. Historic district boundaries are from 2020 and do not purport to be current administrative boundaries.

## Weather assistant

The router accepts short Vietnamese/English queries, selects district(s) and permitted analysis tasks (current, comparison, history, outlook, weather-source alignment, terrain and station). All calculations run in Python on validated sources; no language model is required. The public Evidence engine is rule-based, not a generative AI. It displays computed answers with source keys, timestamps and limits. The public dashboard does not send questions or evidence to any external model provider, even if a legacy AI environment variable is set. Questions are limited to 600 characters and session history retains the last 20 messages. Avoid entering personal information.

An optional model adapter from earlier review iterations remains in the backend and its mocked unit tests for development history. It is not connected to the public interface and no API key is needed. The prior 10% cap concerned generated commentary, not development authorship. AI-assisted development is disclosed in Project origins.

## Verification (2026-12-24 ICT)

- Real public API smoke at 22:52 ICT: four of four primary feeds returned a valid response; 10 district rows; 48 NOAA and 44 IEM reports in preceding 24 hours. Latest NOAA observation was 22:30 ICT: 30 °C, derived RH 66.2%; first district model validity 22:45 ICT: 27.5 °C, RH 83%, apparent 33.3 °C. These values are a test snapshot, not permanent website readings.
- 75 unit tests passed. Includes new routing, missing data, station humidity, duplicate CSV rows, future observations, model response parsing, model failure and request-budget tests.
- 10/10 district fixture profiles pass; 15/15 existing page checks across offline, standalone and HTTP fixtures pass; dedicated assistant chat, sources, clear and district-to-chat navigation checks pass.
- Real Chromium: map, district navigation and typed chat prompt (live data), sources, mobile 390 px with no horizontal overflow; zero page errors.
- Original reference CSV SHA-256 unchanged: current `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c`, history `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b`.
- Historical pre-deployment check; the public deployment is recorded in the release report. Long-duration hosting/provider quotas are not guaranteed. No claim of absence of all bugs is made.
