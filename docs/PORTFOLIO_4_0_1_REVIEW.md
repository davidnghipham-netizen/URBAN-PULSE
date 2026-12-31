# Portfolio Edition 4.0.1 — review record

24 December 2026. This is an assisted development and review record, not an independent third-party audit or proof of authorship. The five passes addressed different aspects of the same release candidate.

| Pass | Checks and result |
| --- | --- |
| 1 — UX and visual hierarchy | Inspected the five original pages in Chromium, corrected caption contrast, chart hierarchy, missing archive trend, coverage labels, terminology and About page length. Rechecked the revised desktop interface. |
| 2 — Responsive UI and interactions | Final Chromium checks: all five pages at 1440 × 1000 and at 390 × 844; no visible Streamlit exceptions or uncaught JavaScript errors. All mobile pages had document width = scroll width = 390 px. Scenario reset and comparison interactions also covered by automated Streamlit tests. |
| 3 — Data and correctness | 49/49 unit tests passed (Python 3.12.16, Linux). Added tests for absent hourly payloads and bounded fallback cache. Real public model retrieval returned both sources live, 2,880/2,880 distinct valid keys and 2,880 rows with numeric data. This does not imply all individual variable cells are populated or that street-level model accuracy was established. |
| 4 — Reliability and performance | 15/15 page checks across isolated offline, synthetic standalone and synthetic HTTP modes; another 5/5 with the real HTTP backend. Tested launcher startup on alternate ports and clean shutdown (exit 0). Cold network retrieval and warm HTTP timings below. |
| 5 — Deployment and provenance | Reviewed entry point, dependency and cache behavior, branch-only workflow and deployment instructions. Checked frozen CSV byte hashes; excluded private database/cache/logs from the release. Documented the project origins and AI assistance. Hosted app acceptance and the expanded Windows/Linux CI matrix remain to be confirmed. |

## Measurements

Six actual HTTP roundtrips to a local FastAPI server, using a temporary cache and a 30-day request, on the review environment:

| Request | Source status | Milliseconds |
| --- | --- | ---: |
| 1 | live / live | 7169.32 |
| 2 | cache / cache | 26.75 |
| 3 | cache / cache | 27.59 |
| 4 | cache / cache | 20.27 |
| 5 | cache / cache | 23.60 |
| 6 | cache / cache | 19.96 |

Median of five cached requests: **23.60 ms**. This is local HTTP time, not remote page load time; first fetch includes external provider latency.

An additional controlled 15-repeat in-process comparison using the frozen 30-day snapshot measured median evidence-bundle generation of 102.53 ms before the optimization and 74.32 ms after it (about 27.5% lower); quality-report medians were 23.83 ms and 23.18 ms. Normalized quality-report outputs matched. These are environment-specific CPU measurements.

## Frozen reference integrity

SHA-256, unchanged from the earlier reference:

- `data/reference_current.csv`: `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c`
- `data/reference_history.csv`: `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b`

The local tests used isolated temporary storage for non-reference data. Results from synthetic regression fixtures are not environmental evidence.

## Run again

Use the commands in [README](../README.md) for unit tests, three UI regression modes, live smoke and the HTTP benchmark. For browser checks, open the archived reference mode, navigate all five pages at desktop and phone viewport size, check charts/labels/interactions and the browser console. Verify the separate review deployment with [DEPLOYMENT.md](DEPLOYMENT.md).

## Remaining acceptance work

- Confirm the new commit's six CI matrix jobs on GitHub and test the actual Windows machine.
- Deploy the review branch at a new URL, then validate external data availability and the hosted download flow.
- Owner reviews and approves the draft pull request before any merge into main.
- No penetration test, formal accessibility certification, predictive validation or building-safety certification was performed. Model resolution and assumptions remain documented.
