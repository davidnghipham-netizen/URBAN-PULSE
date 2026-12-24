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

The router accepts short Vietnamese/English queries, selects district(s) and permitted analysis tasks (current, comparison, history, outlook, weather-source alignment, terrain and station). All calculations run in Python on validated sources; no language model is required. The default Evidence engine is rule-based, not a generative AI. In 4.3.1 the complete computed answer is always displayed; optional AI interpretation is a separate plain-text note of at most 10% of combined analysis characters (excluding whitespace and Markdown markers from computed text). Notes with numeric characters, URLs or markup are rejected. This limits displayed text, not semantic error or software authorship. With the optional model enabled, the server sends the user's question, last two questions, and a bounded public evidence pack to the OpenAI Responses API. It does not pass local file contents, credentials, raw legacy records, or arbitrary URLs. No external tools or writes are available to the model. Source keys and timestamps are shown alongside the answer, and deterministic calculations remain the main answer. LLM responses can still make errors; source data and computed evidence take precedence.

In Windows PowerShell, optional AI configuration (only in the current session):

```powershell
$env:URBAN_PULSE_AI_ENABLED = "1"
$env:URBAN_PULSE_AI_MODEL = "gpt-6.1-terra"
# Prompt for a key without echoing it (PowerShell 5.1).
$secret = Read-Host "OpenAI API key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
Remove-Variable secret
& ".\start.bat"
```

The app functions without that configuration; no credential should be committed or sent in chat. To disable model calls set `URBAN_PULSE_AI_ENABLED=0`. For Streamlit hosting configure **Secrets** on the deployment dashboard (not the repository):

```toml
URBAN_PULSE_AI_ENABLED = "1"
URBAN_PULSE_AI_MODEL = "gpt-6.1-terra"
OPENAI_API_KEY = "YOUR_SERVER_SIDE_KEY"
```

AI requests are optional and billable. The code caps requests per process at 4/minute and 80/24h (including failures), limits questions to 600 characters and response tokens to 1600; session history retains the last 20 messages. These in-memory caps reset on restart and multiply across worker processes. For public deployments use provider-side spend limits and authentication if enabling the model; the unkeyed deterministic mode is a safer public default. Requests use `store: false`; provider data policies still apply. No private user information should be entered. The model adapter falls back to computed evidence on network errors, incomplete output or rate limits. Live model output has not been verified without a user-configured API key; tests mock the Responses API. [Responses API guide](https://developers.openai.com/api/docs/guides/migrate-to-responses).

## Verification (2026-12-24 ICT)

- Real public API smoke at 22:52 ICT: four of four primary feeds returned a valid response; 10 district rows; 48 NOAA and 44 IEM reports in preceding 24 hours. Latest NOAA observation was 22:30 ICT: 30 °C, derived RH 66.2%; first district model validity 22:45 ICT: 27.5 °C, RH 83%, apparent 33.3 °C. These values are a test snapshot, not permanent website readings.
- 75 unit tests passed. Includes new routing, missing data, station humidity, duplicate CSV rows, future observations, model response parsing, model failure and request-budget tests.
- 10/10 district fixture profiles pass; 15/15 existing page checks across offline, standalone and HTTP fixtures pass; dedicated assistant chat, sources, clear and district-to-chat navigation checks pass.
- Real Chromium: map, district navigation and typed chat prompt (live data), sources, mobile 390 px with no horizontal overflow; zero page errors.
- Original reference CSV SHA-256 unchanged: current `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c`, history `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b`.
- Review branch only; public deployment, real key-enabled LLM usage and long-duration production quotas still need review. No claim of absence of all bugs is made.
