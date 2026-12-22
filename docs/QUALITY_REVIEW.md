# Release quality review · 3.3

Three completed review rounds were used instead of promising that software is error-free.

## 1 — Information and calculations
- Confirmed the weather and air-quality multi-location API responses, including current/hourly units and model timestamps.
- Enforced finite numeric ranges, canonical ICT timestamps, duplicate rejection, contiguous rainfall intervals and matched-hour comparisons within the preceding 7, 14 or 30 complete days.
- Separated sourced model values, derived heat gap, archived reference data and the unverified legacy dataset.
- Checked flood geometry, dry-road cases, and four adaptation alternatives. No hydraulic or structural claims.

## 2 — Reliability and performance
- Tested simultaneous requests, one fetch per source, warm in-memory cache without a disk reread, normalized snapshot reuse, manual refresh cooldown, source receipt journal, stale cache, missing source data, invalid cache and failure cooldown.
- Collected actual public-source data and measured local API HTTP roundtrips with separate fresh and warm requests.
- Confirmed 2,880 unique historical time-location keys and thirteen complete raw variable columns in the archived reference.
- About and the scenario calculator work independently of source availability.

## 3 — Interface, reproducibility and release
- Streamlit interaction harness passed all five pages in local-HTTP mode and all five in standalone mode, including variable changes, four analysis modes, 14-day window, manual refresh, archived mode and a dry flood scenario.
- All five pages also passed with an intentionally unavailable HTTP backend.
- Checked English copy, labels, model provenance, archived CSV integrity, source attribution, and personal biography without university names.
- Final 32/32 unit/integration tests passed; see REFERENCE_VALIDATION.md for the actual measured run.

### Remaining installation-machine checks
The exact Windows installation, user's private legacy database and public hosting environment must still be verified through PREPARE_RELEASE.bat and user review. The release has been exercised through Streamlit's actual test runtime, but a pixel-level browser screenshot review could not be completed in the development environment because the browser binary was unavailable and its download was blocked. No public push was made.
