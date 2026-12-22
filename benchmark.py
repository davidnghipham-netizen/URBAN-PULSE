"""Measure actual response time for an already-running local API."""
from urllib.request import urlopen
from statistics import median
from pathlib import Path
import json
import time

URL = "http://127.0.0.1:8010/snapshot?days=30"
results = []
for i in range(6):
    t = time.perf_counter()
    try:
        with urlopen(URL, timeout=45) as response:
            snapshot = json.load(response)
    except OSError as exc:
        raise SystemExit(f"Start Urban Pulse first: {exc}")
    result = {"request":i+1, "http_roundtrip_ms": round((time.perf_counter()-t)*1000,2),
              "backend_ms":snapshot["processing_ms"],"weather_status":snapshot["weather"]["status"],
              "air_status":snapshot["air"]["status"]}
    results.append(result)
    print(result)
warm = [r["http_roundtrip_ms"] for r in results if r["weather_status"]==r["air_status"]=="cache"]
summary = {"samples":results,"median_both_cached_ms":round(median(warm),2) if warm else None,
           "note":"Local HTTP roundtrip; not page-render timing. First request is not necessarily cold. Use only results with appropriate source status."}
path = Path(__file__).resolve().parent / "data" / "benchmark.json"
path.parent.mkdir(exist_ok=True)
path.write_text(json.dumps(summary,indent=2),encoding="utf-8")
print("Cached median:",summary["median_both_cached_ms"],"ms; saved:",path)
