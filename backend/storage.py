"""Independent persistent cache; legacy data are opened strictly read-only."""
import hashlib
from datetime import datetime, timezone
import json
import os
import sqlite3
import time
from pathlib import Path
from contextlib import closing
from collections import deque
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
CACHE_DB = Path(os.environ.get("URBAN_PULSE_CACHE_DB", str(ROOT / "data" / "environment_cache.sqlite3")))
# A public deployment contains no original prototype database. Local validation
# uses an explicit read-only path; nested installations can still access the parent.
LEGACY_DB = Path(os.environ.get("URBAN_PULSE_LEGACY_DB", str(
    ROOT / "data" / "urban_pulse.db" if (ROOT / "data" / "urban_pulse.db").is_file()
    else ROOT.parent / "data" / "urban_pulse.db"
)))


def _receipt(source, saved, payload, serialized):
    if not isinstance(payload,list) or not all(isinstance(x,dict) for x in payload):
        return None
    # A source may provide current data without an hourly block.
    count=sum(len((x.get("hourly") or {}).get("time", [])) for x in payload)
    return (source,saved,len(payload),count,hashlib.sha256(serialized.encode("utf-8")).hexdigest())


def _receipt_record(row):
    return {"source":row[0].split(":")[-1],"retrieved_utc":datetime.fromtimestamp(row[1],timezone.utc).isoformat(),
            "locations":row[2],"hourly_timestamps":row[3],"sha256":row[4]}


class Cache:
    storage_mode = "sqlite"
    def __init__(self, path=CACHE_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS responses (source TEXT PRIMARY KEY, saved_at REAL NOT NULL, payload TEXT NOT NULL)")

            c.execute("CREATE TABLE IF NOT EXISTS fetch_log (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, saved_at REAL NOT NULL, locations INTEGER NOT NULL, hourly_timestamps INTEGER NOT NULL, sha256 TEXT NOT NULL)")

    def get(self, source):
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            row = c.execute("SELECT saved_at, payload FROM responses WHERE source=?", (source,)).fetchone()
        if row:
            try:
                return row[0], json.loads(row[1])
            except (ValueError, TypeError):
                return None
        return None

    def put(self, source, payload):
        saved = time.time()
        serialized = json.dumps(payload, allow_nan=False)
        with closing(sqlite3.connect(self.path, timeout=5)) as c, c:
            c.execute("INSERT INTO responses VALUES (?, ?, ?) ON CONFLICT(source) DO UPDATE SET saved_at=excluded.saved_at, payload=excluded.payload",
                      (source, saved, serialized))
            receipt=_receipt(source,saved,payload,serialized)
            if receipt:
                c.execute("INSERT INTO fetch_log(source,saved_at,locations,hourly_timestamps,sha256) VALUES (?,?,?,?,?)",receipt)
                c.execute("DELETE FROM fetch_log WHERE id NOT IN (SELECT id FROM fetch_log ORDER BY id DESC LIMIT 200)")
        return saved

    def recent_fetches(self, limit=12):
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            rows = c.execute("SELECT source,saved_at,locations,hourly_timestamps,sha256 FROM fetch_log ORDER BY id DESC LIMIT ?", (min(max(int(limit),1),200),)).fetchall()
        return [_receipt_record(r) for r in rows]


class MemoryCache:
    """Bounded process-local fallback when the deployment filesystem is read-only."""
    storage_mode = "memory"

    def __init__(self):
        self._entries={}
        self._receipts=deque(maxlen=200)
        self._lock=Lock()

    def get(self,source):
        with self._lock:
            entry=self._entries.get(source)
            return (entry[0],json.loads(entry[1])) if entry else None

    def put(self,source,payload):
        saved=time.time()
        serialized=json.dumps(payload,allow_nan=False)
        receipt=_receipt(source,saved,payload,serialized)
        with self._lock:
            self._entries[source]=(saved,serialized)
            # Only the two current, independently versioned sources are expected.
            while len(self._entries)>8:
                self._entries.pop(next(iter(self._entries)))
            if receipt:
                self._receipts.appendleft(receipt)
        return saved

    def recent_fetches(self,limit=12):
        with self._lock:
            return [_receipt_record(r) for r in list(self._receipts)[:min(max(int(limit),1),200)]]


def create_cache(path=CACHE_DB):
    """Keep the existing SQLite database untouched if opening it fails."""
    try:
        return Cache(path)
    except (OSError,sqlite3.Error):
        return MemoryCache()


def legacy_audit(path=LEGACY_DB):
    """Read-only inspection of original candidate test dataset."""
    path = Path(path)
    if not path.is_file():
        return {"available": False, "note": "Original prototype database is not included in the public distribution. Its local read-only audit is separate from the public environmental data."}
    try:
        start = time.perf_counter()
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as c:
            integrity = c.execute("PRAGMA quick_check").fetchone()[0]
            count = c.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
            groups = c.execute("""SELECT device_id, COUNT(*), MIN(timestamp), MAX(timestamp),
                       ROUND(AVG(temperature),2), ROUND(AVG(humidity),2)
                       FROM measurements GROUP BY device_id ORDER BY device_id""").fetchall()
            duplicates = c.execute("""SELECT COALESCE(SUM(n-1),0) FROM
                (SELECT COUNT(*) AS n FROM measurements GROUP BY device_id,timestamp HAVING n>1)""").fetchone()[0]
            invalid = c.execute("""SELECT COUNT(*) FROM measurements WHERE
                temperature IS NULL OR temperature NOT BETWEEN -50 AND 60 OR
                humidity IS NULL OR humidity NOT BETWEEN 0 AND 100 OR
                latitude IS NULL OR latitude NOT BETWEEN -90 AND 90 OR
                longitude IS NULL OR longitude NOT BETWEEN -180 AND 180 OR
                device_id IS NULL OR TRIM(device_id)='' OR timestamp IS NULL OR TRIM(timestamp)=''""").fetchone()[0]
        return {
            "available": True, "integrity": integrity, "count": count,
            "duplicate_device_timestamp": duplicates, "out_of_range_or_missing": invalid,
            "groups": [dict(zip(("device_id","count","first_timestamp","last_timestamp","mean_temperature_c","mean_humidity_pct"), g)) for g in groups],
            "audit_ms": round((time.perf_counter()-start)*1000, 2),
            "note": "Legacy prototype records; provenance unverified. The old simulator generated synthetic readings. Never merge with sourced model data.",
        }
    except sqlite3.Error as exc:
        return {"available": False, "note": f"Read-only audit failed: {exc}"}
