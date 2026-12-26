# Public deployment and recovery

The public app is deployed at https://urban-pulse-review.streamlit.app/. The review branch runs on Streamlit Community Cloud as a single process. It does not require a separately hosted FastAPI server: the dashboard uses the same service layer directly when `URBAN_PULSE_API` is absent.

## Community Cloud settings

To recreate the public app without replacing the original main deployment, create a **new app** at https://share.streamlit.io/ with the following coordinates:

| Setting | Value |
| --- | --- |
| Repository | `davidnghipham-netizen/URBAN-PULSE` |
| Branch | `portfolio-4.0-review` |
| Main file path | `dashboard/app.py` |
| Python version (Advanced settings) | 3.12 (tested) |
| App URL | `urban-pulse-review` (already in use); choose a different available subdomain for a recovery copy |
| Secrets | None required. Public assistant does not invoke generative AI. |

Do not set `URBAN_PULSE_API` to localhost on the hosted app. Do not upload the private legacy database, generated cache, logs, validation folder, .env files or virtual environment. Dependencies are in `requirements.txt`. The review branch and its public CSVs are already available from GitHub.

Official deployment documentation: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy

## Public evidence mode

The deployed dashboard is a deterministic Python application. No paid AI API key is required or used. The optional model adapter is retained in the backend for historical tests but is not called from the public assistant. Public data providers still have usage limits and hosting may sleep.

## Acceptance checklist

- [ ] New review URL opens in an incognito browser without an account.
- [ ] District explorer: hover/click on historical district polygons opens one district, list navigation and old landmark URLs work, local/optional online basemaps, current-source status and 30/365-day coverage are visible. Check all four profile tabs, MET comparison, NASA coverage and SRTM sample counts.
- [ ] Latest model data: Overview and Compare areas show source status; stale/unavailable sources are labelled.
- [ ] Archived reference: all analytic views render without needing provider access.
- [ ] Flood & adaptation: calculations, hypothetical constraints and reset work without a source connection.
- [ ] Data & methodology: 30-day archived coverage is 2,880/2,880 distinct keys; evidence ZIP downloads and its file hashes match.
- [ ] Sources & provenance: nine endpoint status cards, exact URLs, timestamps, stale warnings, export; no invented values.
- [ ] Weather assistant: deterministic reply, source provenance and no generative AI calls.
- [ ] About me: project history and assistance disclosure are visible.
- [ ] Test desktop and mobile viewport; no clipping or unexpected horizontal scrolling.
- [ ] Main deployment is unchanged. Merge only after owner approval.

The hosted cache is expendable; if SQLite cannot be initialized the service uses a bounded process-local fallback. Neither persistence nor availability is guaranteed across restarts. The frozen reference remains a distinct, verified historical dataset. The public app must not be interpreted as a street sensor network or an engineering safety certificate.

## Local review alongside version 3.3

For Windows, stop the earlier launcher or use alternate ports:

```powershell
.\start.bat --api-port 8011 --ui-port 8511
.\.venv\Scripts\python.exe benchmark.py --api-port 8011
```

Use the URL printed by the launcher. The default remains API 8010 / dashboard 8510. Review and main are separate; no merge or deployment is performed by the launcher.
