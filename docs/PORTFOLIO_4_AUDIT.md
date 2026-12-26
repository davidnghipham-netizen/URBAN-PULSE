# Urban Pulse 4.0 — Portfolio Edition review

Review date: 24 December 2026. This is a branch-only release candidate, not a claim of production certification.

## Audit scope
The public repository at commit `ef07c9109912b39e91f9885360145ba4e982f60b` (3.3) was checked against its Git tree and reconstructed byte-for-byte before edits. Reviewed tracked Python modules, launch scripts, Streamlit application, tests, dependencies, public reference CSV metadata, documented methodology and data-exclusion rules. The private Windows installation, unpublished local commit, original legacy database and Git history were not accessed or changed.

| Area | Finding and disposition |
|---|---|
| Data ingestion | Existing independent batching, cache, units and timestamps are retained. Malformed hourly vectors with a length different from their timestamps are rejected instead of being silently misaligned. |
| Geographic inference | The frozen reference contains one distinct returned weather coordinate pair and one distinct air-quality coordinate pair across the four requested contexts. The interface makes shared returns explicit; no street-level difference is inferred. |
| Missingness and matching | Earlier aggregate counts did not show individual context coverage. New coverage uses unique in-window keys, finite/range-validated values, all four expected contexts and full 7/14/30-day denominators. Ambiguous duplicate keys are excluded from the evidence report. |
| Reference reproducibility | Frozen public CSVs are not rewritten. Their exact SHA-256 is checked before archived use. Git attributes retain their original bytes on Windows. |
| Evidence export | Versioned normalized CSV/JSON ZIP includes source status, retrieval time, returned coordinates, validation counts, and file hashes. No raw legacy records, cache, log files or credentials are bundled. Digest validation confirms byte integrity, not source authenticity. |
| Geometry | Existing scenario equations are retained. A new sampled trade-off compares the required additional barrier against selected clearance and barrier assumptions. There is no engineering safety, structural feasibility, accessibility or code-compliance claim. |
| User interface | Existing five pages remain. Overview supports frozen reference; Data & methodology presents a context-by-variable heatmap, exact counts, returned grids and downloadable evidence. Flood and adaptation exposes the geometry trade-off. Existing biography is retained. |
| Reliability | Explicit offline and synthetic-fixture UI regression modes exercise all five pages without relying on external services. Public version metadata is centralized. Dependencies are bounded by major version, not fully locked. |

## Archived dataset integrity

| File | SHA-256 |
|---|---|
| reference_current.csv | `91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c` |
| reference_history.csv | `b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b` |

Frozen reference: 22 November–21 December 2026 ICT. For 7/14/30 days, exact unique row counts: 672/1,344/2,880. In this specific archive, each of the 13 raw variables is valid for every expected key. This is availability, not measurement accuracy.

## Validation
- Original 3.3 baseline: 32/32 unit/integration tests in the development environment.
- Portfolio Edition tests: 46/46 unit/integration checks, including archive corruption, missingness, duplicates, provenance and ZIP digest checks, source-vector alignment, geometry, API route and prior regression tests.
- UI AppTest: all five pages passed in unavailable-backend, synthetic standalone and synthetic HTTP modes (15 page checks), including archive selection, analysis modes, evidence-export control and geometry constraint interaction.
- A live HTTP test also checks actual public-source retrieval and the five pages. See the measured run below; no synthetic fixture is described as a real model result.
- Pixel-level browser inspection could not be completed: the available Chromium launcher lacks its browser executable. Windows and Streamlit Community Cloud deployment still require verification; the older local 3.3 report is not a 4.0 test result.

## Measured live HTTP run (24 December 2026)

Development runtime: Python 3.12.16, FastAPI 0.141.1, Uvicorn 0.52.1, Streamlit 1.69.0, pandas 2.2.3 and Plotly 7.3.0. Private cache and legacy database are not used; an isolated temporary cache held the source responses.

| Request | HTTP roundtrip (ms) | Weather | Air |
|---:|---:|---|---|
| 1 | 3909.74 | live | live |
| 2 | 25.25 | cache | cache |
| 3 | 22.92 | cache | cache |
| 4 | 24.05 | cache | cache |
| 5 | 23.00 | cache | cache |
| 6 | 21.09 | cache | cache |

Median two-source cached HTTP roundtrip: **23.00 ms** (5 samples). The quality endpoint counted **2,880 unique keys and 2,880 rows with at least one finite, in-range source value** out of 2,880 expected. All five UI pages passed with this live HTTP backend as well (20 page checks in total across four modes). Roundtrip timings are machine-specific and do not measure browser rendering or compare controlled speedups against 3.3.

## Next review
Review the branch changes, verify the software on Windows and optionally deploy the review branch separately. Do not merge simply because the automated checks pass. Check live provider status, assumptions, and actual layout before any production release.
