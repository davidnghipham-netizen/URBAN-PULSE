"""Offline coverage, export, provenance and archive integrity regression tests."""
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from backend import __version__
from backend.analytics import SITES
from backend.evidence import quality_report, evidence_bundle, normalized_rows
from backend.reference import load_reference, ROOT, REFERENCE_HASHES

def tiny_snapshot():
    return {"history_days":7,"history_start":"2026-12-01","history_end":"2026-12-07",
            "weather":{"status":"cache","fetched_at_utc":"2026-12-08T00:00:00+00:00"},
            "air":{"status":"unavailable"},
            "sites":[{"site":name,"weather_grid":{"lat":10.8,"lon":106.7},
                      "air_grid":{"lat":None,"lon":None},
                      "history":[{"time":"2026-12-01T00:00","temperature_2m":30,
                                  "apparent_temperature":34,"relative_humidity_2m":50}]}
                     for name in SITES]}

class EvidenceTests(unittest.TestCase):
    def test_full_reference_all_windows(self):
        for days in (7,14,30):
            with self.subTest(days=days):
                snap=load_reference(days)
                r=quality_report(snap)
                self.assertEqual(r["unique_valid_keys"],days*24*4)
                self.assertEqual(r["rows_with_numeric_data"],days*24*4)
                self.assertEqual(r["missing_keys"],0)
                self.assertEqual(len(r["coverage"]),13*4)
                self.assertTrue(all(x["valid_hours"]==days*24 and x["coverage_pct"]==100 for x in r["coverage"]))
                self.assertTrue(all(x["matched_hours_all_contexts"]==days*24 for x in r["coverage"]))
                self.assertEqual(snap["air"]["status"],"archive")
                self.assertEqual(snap["weather"]["status"],"archive")
                self.assertTrue(all(not s["forecast"] for s in snap["sites"]))

    def test_archive_hash_rejects_modified_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)
            for name in REFERENCE_HASHES:
                shutil.copyfile(ROOT/name,target/name)
            path=target/"reference_history.csv"
            path.write_bytes(path.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"integrity"):
                load_reference(30,target)

    def test_partial_coverage_malformed_values_and_duplicates(self):
        snap=tiny_snapshot()
        snap["sites"][0]["history"] += [
            {"time":"2026-12-01T01:00","temperature_2m":float("nan"),"relative_humidity_2m":101},
            {"time":"2026-12-01T02:00","temperature_2m":25},
            {"time":"2026-11-30T19:00-07:00","temperature_2m":29}, # valid ICT key after normalization
            {"time":"2026-11-30T23:00","temperature_2m":30},
            {"time":"invalid","temperature_2m":31},
            {"time":"2026-12-01T02:00","temperature_2m":29},
        ]
        clean,flags=normalized_rows(snap)
        self.assertEqual(flags,{"out_of_window":1,"invalid_keys":1,"duplicate_rows_excluded":2})
        self.assertIsNone(clean[("School","2026-12-01T01:00")]["temperature_2m"])
        self.assertIsNone(clean[("School","2026-12-01T01:00")]["relative_humidity_2m"])
        self.assertEqual(clean[("School","2026-12-01T00:00")]["heat_gap_c"],4)
        r=quality_report(snap)
        self.assertLessEqual(r["unique_valid_keys"],r["expected_rows"])

    def test_shared_grid_and_missing_grid(self):
        r=quality_report(tiny_snapshot())
        self.assertEqual(r["returned_grids"]["weather"]["distinct_coordinates"],1)
        self.assertEqual(r["returned_grids"]["weather"]["known_contexts"],4)
        self.assertEqual(r["returned_grids"]["air"]["known_contexts"],0)
        self.assertEqual(r["returned_grids"]["air"]["groups"],[])

    def test_missing_context_does_not_shrink_denominator(self):
        snap=tiny_snapshot()
        snap["sites"].pop()
        r=quality_report(snap)
        self.assertEqual(r["expected_rows"],672)
        self.assertEqual(r["missing_keys"],669)
        self.assertTrue(all(x["matched_hours_all_contexts"]==0 for x in r["coverage"]))

    def test_unavailable_without_window(self):
        r=quality_report({"history_days":7,"sites":[]})
        self.assertEqual(r["missing_keys"],672)
        self.assertTrue(all(x["valid_hours"]==0 for x in r["coverage"]))

    def test_invalid_history_window(self):
        snap=tiny_snapshot(); snap["history_end"]="2026-12-08"
        with self.assertRaises(ValueError):
            quality_report(snap)

    def test_export_hashes_and_no_private_data(self):
        snap=tiny_snapshot()
        snap["legacy"]={"private":"DO_NOT_EXPORT"}
        snap["sites"][0]["private"]="DO_NOT_EXPORT"
        blob=evidence_bundle(snap)
        self.assertEqual(blob,evidence_bundle(snap))
        with ZipFile(io.BytesIO(blob)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{"history.csv","current.csv","coverage.csv","quality.json","manifest.json"})
            manifest=json.loads(z.read("manifest.json"))
            self.assertEqual(manifest["software_version"],__version__)
            self.assertEqual(manifest["source_status"]["air"]["status"],"unavailable")
            for name,record in manifest["files"].items():
                raw=z.read(name)
                self.assertEqual(record["bytes"],len(raw))
                self.assertEqual(record["sha256"],hashlib.sha256(raw).hexdigest())
                self.assertNotIn(b"DO_NOT_EXPORT",raw)
            history=list(csv.DictReader(io.StringIO(z.read("history.csv").decode("utf-8-sig"))))
            self.assertEqual(len(history),4)
            self.assertEqual(history[0]["pm2_5"],"")
            self.assertEqual(history[0]["heat_gap_c"],"4.0")

    def test_quality_api(self):
        from fastapi.testclient import TestClient
        from backend import main
        with patch.object(main,"service") as service:
            service.return_value.snapshot.return_value=tiny_snapshot()
            with TestClient(main.app) as client:
                response=client.get("/quality?days=7")
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()["expected_rows"],672)
                self.assertEqual(client.get("/health").json()["version"],__version__)
                service.return_value.snapshot.side_effect=ValueError("invalid window")
                self.assertEqual(client.get("/quality?days=8").status_code,422)

class FrontierTests(unittest.TestCase):
    def test_floor_barrier_clearance_tradeoff(self):
        from backend.analytics import adaptation_frontier
        rows=adaptation_frontier(40,10,10,20,275,235,10,60,30,10)
        self.assertEqual(rows[0]["minimum_additional_barrier_cm"],50)
        self.assertFalse(rows[0]["both_geometric_constraints_met"])
        self.assertEqual(rows[2]["minimum_additional_barrier_cm"],30)
        self.assertTrue(rows[2]["both_geometric_constraints_met"])
        self.assertEqual(rows[4]["remaining_clearance_cm"],235)
        self.assertTrue(rows[4]["both_geometric_constraints_met"])
        self.assertFalse(rows[5]["both_geometric_constraints_met"])

    def test_no_feasible_sample_or_invalid_assumptions(self):
        from backend.analytics import adaptation_frontier
        rows=adaptation_frontier(40,10,10,0,275,300,0,20,0)
        self.assertFalse(any(r["both_geometric_constraints_met"] for r in rows))
        with self.assertRaises(ValueError):
            adaptation_frontier(40,10,10,0,275,235,0,100,100,0)

    def test_grid_includes_endpoint(self):
        from backend.analytics import adaptation_frontier
        rows=adaptation_frontier(40,10,10,20,275,235,0,12,100,5)
        self.assertEqual([r["floor_raise_cm"] for r in rows],[0,5,10,12])


class SourceAlignmentTests(unittest.TestCase):
    def test_reject_misaligned_hourly_arrays(self):
        from backend.service import validate_batch
        from test_core import fake_payload
        payload=fake_payload("weather")
        payload[0]["hourly"]["temperature_2m"].pop()
        with self.assertRaisesRegex(ValueError,"align"):
            validate_batch(payload,"weather")

    def test_missing_optional_field_remains_missing(self):
        from backend.service import validate_batch
        from test_core import fake_payload
        payload=fake_payload("air")
        del payload[0]["hourly"]["pm10"]
        self.assertIs(validate_batch(payload,"air"),payload)

class DeploymentReliabilityTests(unittest.TestCase):
    def test_missing_hourly_block_is_logged_without_crash(self):
        from backend.service import EnvironmentalService
        from backend.storage import Cache
        from test_core import fake_payload, NOW
        with tempfile.TemporaryDirectory() as d:
            cache=Cache(Path(d)/"cache.sqlite3")
            def fetch(source):
                payload=fake_payload(source)
                for row in payload:
                    row["hourly"]=None
                return payload
            snap=EnvironmentalService(cache,fetch).snapshot(NOW)
            self.assertEqual(snap["weather"]["status"],"live")
            self.assertEqual(snap["air"]["status"],"live")
            self.assertEqual(len(cache.recent_fetches()),2)
            self.assertTrue(all(r["hourly_timestamps"]==0 for r in cache.recent_fetches()))
            self.assertEqual(snap["sites"][0]["history"],[])

    def test_cache_fallback_and_bounded_receipts(self):
        from backend.storage import create_cache,MemoryCache
        from backend.service import EnvironmentalService
        from test_core import fake_payload, NOW
        with patch("backend.storage.Cache",side_effect=PermissionError("read only")):
            cache=create_cache()
        self.assertIsInstance(cache,MemoryCache)
        snap=EnvironmentalService(cache,fake_payload).snapshot(NOW,days=30)
        self.assertEqual(snap["cache_storage"],"memory")
        self.assertEqual(len(cache.recent_fetches()),2)
        for i in range(205):
            cache.put(str(i),[])
        self.assertEqual(len(cache.recent_fetches(200)),200)
        self.assertIsNone(cache.get("0"))
        self.assertIsNotNone(cache.get("204"))

    def test_memory_cache_returns_independent_payloads(self):
        from backend.storage import MemoryCache
        cache=MemoryCache()
        cache.put("weather",[{"hourly":None}])
        payload=cache.get("weather")[1]
        payload[0]["hourly"]="changed"
        self.assertIsNone(cache.get("weather")[1][0]["hourly"])
