# Urban Pulse — Portfolio Edition 4.3.1
**Urban environmental analytics & flood-adaptation scenarios for existing buildings**

A student-led software engineering project by Phạm Đình Nghị, developed with AI-assisted implementation and testing, exploring thermal exposure, air-quality indicators and building entrances in Ho Chi Minh City. The project connects public environmental model data with transparent, reproducible engineering calculations. Inspired by road-raising challenges in which existing houses may lie below a newly raised road.

**[Open the public Urban Pulse dashboard](https://urban-pulse-review.streamlit.app/)** · No account or paid AI API required.

This public edition is hosted independently from the original `main` branch. Its Weather assistant is a deterministic Python evidence engine, not a generative chatbot.

## What it does

| Module | Features |
|---|---|
| District explorer | Ten historical district polygons, one-click profiles, five-minute primary data checks, 30/365-day history, MET Norway forecast comparisons, NASA POWER solar history and SRTM terrain samples |
| Weather assistant | Vietnamese/English interactive questions, evidence routing, source timestamps, rule-based analysis without a generative model or API key |
| Overview | 13 environmental variables, derived heat gap, forecast, descriptive threshold-hour counts |
| Compare areas | Four study contexts; 7, 14 or 30 complete days; matched-hour summaries, daily trends, clock-hour profiles, Pearson association and CSV |
| Flood & building adaptation | Road/floor/sill elevations, assumed exterior water level, before/after entrance margins, ceiling clearance and a hypothetical constraint trade-off |
| Data & methodology | Per-context variable coverage, matched keys, returned grid groups, downloadable evidence ZIP with SHA-256 manifest, offline reference and read-only legacy audit |
| Sources & provenance | Live retrieval status, source API URLs, provider limits, publication dates and downloadable audit |
| About me | Phạm Đình Nghị's story, Green City experience, engineering questions and inspiration for flood adaptation |

For the student’s research direction, development history and assistance disclosure, see [Project origins](docs/PROJECT_ORIGINS.md).

The project is entirely software-based. It does not require sensors, IoT hardware or an API key for its deterministic analysis. The public dashboard does not invoke the legacy optional model adapter; see [weather assistant and validation](docs/LIVE_WEATHER_ASSISTANT.md).

See [District Explorer 4.2 documentation](docs/DISTRICT_EXPLORER.md) for geography, six public data provider families, source provenance and validation. [City Explorer 4.1](docs/CITY_EXPLORER.md) remains historical.

Version 4.3 adds a shared five-minute weather/AWC poller, IEM local station archive, 24-hour airport observation timeline, humidity derivation, a bilingual weather assistant and a visual refresh. Data retrieval frequency is not observation frequency.

Version 4.3.1 keeps the full calculation engine independent of generative AI. The final public dashboard uses only the deterministic engine; the earlier optional adapter remains in source history and unit tests. The source directory displays live provider status and provenance. AI-assisted development is disclosed in Project origins.

## Run

**Windows:** double-click `start.bat` (Python 3.11+; internet required on first installation). It starts the FastAPI service on port 8010 and the Streamlit dashboard on 8510.

To run alongside another version, use `start.bat --api-port 8011 --ui-port 8511`.

**Manual/local:**
```bash
python -m pip install -r requirements.txt
python launch.py
```

Dashboard: http://localhost:8510 · API documentation: http://127.0.0.1:8010/docs · Coverage diagnostics: http://127.0.0.1:8010/quality?days=30

**Standalone dashboard / Streamlit Community Cloud:** choose the repository, branch and `dashboard/app.py` as entrypoint. Streamlit directly calls the shared service layer when the local API URL is not supplied. Dependencies are in the root `requirements.txt`. The same interface and analysis work without separately deploying FastAPI. See [public deployment and recovery](docs/DEPLOYMENT.md) and the [public release record](docs/PUBLIC_RELEASE.md).

## Architecture

```text
Open-Meteo Weather     Open-Meteo / CAMS Air Quality
        |                          |
        +---- batched / parallel --+
                       |
               Validated service
                       |
                SQLite cache
                       |
         +-------------+-------------+
         |                           |
  FastAPI (local)           In-process (hosted)
         |                           |
         +-------- Streamlit --------+
```

The weather and air-quality requests use four coordinates in two parallel batches, with independent persistent caches (15-minute freshness), a validated in-process cache, bounded memoization of normalized analysis windows and failure cooldown. The view can optionally refresh every 60 seconds while open (off by default); the manual fetch has a 120-second minimum interval per source. Successful source retrievals are logged in SQLite with UTC receipt time, returned timestamp counts and SHA-256 of the stored payload (last 200 entries). About, archived analysis and the flood geometry calculator do not require a live connection. Missing values are kept missing; timestamps are normalized to ICT and units checked. Historical comparison statistics use matching time keys across all four contexts. Old responses are labelled stale. Source grids can overlap; the project does not claim measurements at exact buildings.

## Flood adaptation method

All heights are in centimetres relative to the original road.
- Exterior water elevation = road raise + assumed water depth above the raised road.
- Entrance threshold = floor elevation + sill; the proposed threshold includes any floor rise and additional barrier.
- Threshold margin = threshold elevation − exterior water elevation.
- Remaining ceiling clearance = original clear ceiling height − floor rise.

**Illustrative example:** road +40 cm, floor +10 cm, sill 10 cm, water depth 20 cm. The existing entrance margin is −40 cm. Raising the floor by 40 cm and adding a hypothetical 20 cm barrier produces a +20 cm margin, while a 275 cm original clear ceiling height becomes 235 cm. These are assumed geometries, not measured elevations or design recommendations.

At zero assumed depth, no standing water is assumed; geometric margins refer to the raised road datum. Rainfall is shown for context only; it is never converted into street-level flood depth. Hydrology, drainage, structural verification, accessibility and safety certification are outside scope.

## Data and reproducibility

- [Open-Meteo forecast API](https://open-meteo.com/en/docs)
- [Open-Meteo air-quality API / Copernicus CAMS](https://open-meteo.com/en/docs/air-quality-api)

The data represent model-derived estimates; the four labels are approximate study contexts carried forward from the prototype, not verified surveyed sites. The global air-quality model has an approximate 45 km grid. Selectable history covers the preceding 7, 14 or 30 complete local days (672, 1,344 or 2,880 distinct time-location records if complete); current and forecast values are not direct observations. The original prototype database is not bundled with the public release or merged with public-source estimates.

See [Methodology and limitations](docs/TECHNICAL_REPORT.md), [Reference validation](docs/REFERENCE_VALIDATION.md) and [Local release validation](docs/VALIDATION.md), and [Quality review](docs/QUALITY_REVIEW.md).

A frozen 30-day reference CSV covers 22 November–21 December 2026 (ICT), retrieved on 22 December. The archived current and history files are explicitly historical; provenance and capture time are embedded. See the reference report for measured coverage and local HTTP timings. These measurements do not establish predictive accuracy or guaranteed performance on another machine.

### Analysis
- Matched statistics use valid values at all four contexts for identical hourly time keys.
- Daily summaries require 24 valid matched intervals; rainfall and solar radiation refer to the preceding hour (an interval ending at midnight belongs to the previous day). Incomplete days are omitted.
- Clock-hour profiles group comparable values by local hour; successive seven-day means are descriptive, not a long-term trend.
- Pearson correlation requires at least 24 paired finite, non-constant values and is descriptive, not causal.
- The original prototype database remains separate and is not needed to run the software.

## Portfolio Edition reproducibility

Under **Data & methodology**, choose the latest model data or the frozen reference, then download the research evidence ZIP. It contains normalized current/history CSVs, exact coverage counts including matched hours, returned model-coordinate groups, quality JSON, and a manifest with SHA-256 and byte counts. Verification detects changes to the included files, not provider authenticity. Neither the raw cache nor the private legacy database is included.

The frozen reference retains its original public CSV bytes; SHA-256 is checked before the archived data are loaded. The interface exposes when all four requested points return the same model-coordinate pair rather than implying street-level measurements. Overview also supports the offline reference.

The geometry trade-off explores a user-selected target threshold margin, retained ceiling-height assumption and barrier-height limit. It enumerates sampled floor rises and the additional barrier height required by those assumptions; it is not a design optimizer, code-compliance assessment or safety recommendation.

See [Portfolio Edition audit and validation](docs/PORTFOLIO_4_AUDIT.md) for results specific to version 4.0. For the latest five-pass review and measured results, see [4.0.1 review record](docs/PORTFOLIO_4_0_1_REVIEW.md). The earlier 3.3 validation reports remain historical.

## Test and benchmark

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python tests/run_ui_regression.py offline
python tests/run_ui_regression.py standalone
python tests/run_ui_regression.py http
python tests/run_city_ui.py
```

The three UI regression modes use an unavailable backend or explicitly synthetic fixtures and isolated temporary databases; they do not provide environmental evidence. To exercise the live standalone application, run `python ui_smoke.py` with internet access.

With the local application running, use `benchmark.bat` or `python benchmark.py`. It records six HTTP roundtrip times and identifies cached responses. No latency or accuracy claim is made without a measured result.

## Version history

Version 4.2.0 replaces landmark selection with ten historical district polygons, adds independent MET Norway forecast comparisons, NASA POWER regional solar/weather history and five SRTM elevation samples per district, and organizes the profile into four scientific analysis tabs. Old landmark URLs route to one district; the original datasets remain unchanged.

Version 4.1.0 adds a geographic central HCMC explorer, hover and click navigation, eight local profiles, compact five-minute public feed checks, an independent airport observation, and daily historical/forecast series. The original four study contexts and frozen reference data remain unchanged.

Version 4.0.1 polishes the five-page UI, adds a responsive layout and real archived temperature chart, makes grid/coverage diagnostics easier to read, adds scenario reset, a bounded memory-cache fallback, and alternate local ports.

Version 4.0 adds auditable coverage, explicit shared-grid diagnostics, versioned research evidence exports, archived-reference integrity checks, an entrance-geometry constraint exploration and automated UI regression coverage.

Version 3.3 expands the software-only prototype to 30-day analysis, controlled auto/manual refresh, traceable retrievals, offline reference analysis and transparent comparisons. The previous experimental IoT/ML prototype remains in Git history but is not required for this release.
