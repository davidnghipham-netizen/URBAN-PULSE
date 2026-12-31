# Public portfolio release — 4.3.1 (26 December 2026)

- Website: https://urban-pulse-review.streamlit.app/
- Branch: `portfolio-4.0-review`; entry point: `dashboard/app.py`; Python 3.12.
- The public GitHub repository and independently hosted app are accessible without an API key. The original main branch (3.3) is preserved.
- The Weather assistant is deterministic and bilingual. The public UI no longer invokes the optional generative model adapter, regardless of legacy AI settings. The adapter remains only for historical implementation and tests. This is not a claim about AI-assisted development; see [Project origins](PROJECT_ORIGINS.md).
- This revision passed all 78 unit/integration tests and Python syntax compilation on 26 December. The two original public reference CSV SHA-256 hashes match [the reference record](REFERENCE_VALIDATION.md).
- Before the evidence-only UI revision, all eight hosted pages opened on 26 December; the district profile, history, evidence chat and all nine endpoint status entries rendered. Nine endpoints returned data (retrieved or cached); freshness is provider dependent. The new UI regression asserts no model invocation even with a legacy key and enable flag set.
- The project excludes private legacy database, generated logs, cache, virtual environment and credentials. It does not make a measurement or engineering certification claim.

Known limits: historical 2020 district geography; representative model grids rather than measured district averages; NOAA and IEM report the same airport; fetch cadence is not observation cadence; hosting can sleep. Free-tier availability and long-running provider access cannot be guaranteed. The flood tool is a geometric scenario, not a flood prediction.

For recovery and deployment, see [Deployment](DEPLOYMENT.md). For local testing and startup, see the [README](../README.md).
