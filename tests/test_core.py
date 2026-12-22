import hashlib
import sqlite3
from contextlib import closing
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from unittest.mock import patch

from backend.analytics import SITES, flood_scenario, future_hours, rainfall_total, thermal_summary, recent_history, common_hourly_summary, adaptation_options, daily_series, diurnal_profile, paired_association, period_change, threshold_hours
from backend.storage import Cache, legacy_audit
from backend.service import EnvironmentalService, validate_batch, EXPECTED_UNITS, CACHE_VERSION

NOW = datetime(2026, 12, 22, 17, 30)


def fake_payload(source):
    times = [(NOW.replace(hour=0, minute=0) - timedelta(days=30) + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(792)]
    rows=[]
    for lat,lon in SITES.values():
        current = {"time": NOW.isoformat(timespec="minutes")}
        if source=="weather":
            current.update(temperature_2m=31.2, apparent_temperature=34.4, relative_humidity_2m=53, wind_speed_10m=6.5)
            hourly={"time":times,"temperature_2m":[31]*792,"apparent_temperature":[34]*792,
                    "precipitation":[0.5]*792,"wind_speed_10m":[6]*792}
        else:
            current.update(pm2_5=13, pm10=23, us_aqi=54)
            hourly={"time":times,"pm2_5":[13]*792,"pm10":[23]*792,"us_aqi":[54]*792}
        rows.append({"latitude":lat,"longitude":lon,"current":current,"hourly":hourly,
                     "current_units":EXPECTED_UNITS[source],"hourly_units":EXPECTED_UNITS[source]})
    return rows


class AnalyticsTests(unittest.TestCase):
    def test_flood_example(self):
        result=flood_scenario(40,10,10,20,40,20,275)
        self.assertEqual(result["road_above_floor_cm"],30)
        self.assertEqual(result["water_cm"],60)
        self.assertEqual(result["existing"]["freeboard_cm"],-40)
        self.assertEqual(result["existing"]["exceedance_cm"],40)
        self.assertEqual(result["proposed"]["freeboard_cm"],20)
        self.assertEqual(result["remaining_clearance_cm"],235)

    def test_threshold_equal(self):
        self.assertEqual(flood_scenario(10,10,10,10)["existing"]["status"],"At threshold")

    def test_zero_water_not_flooding(self):
        case=flood_scenario(40,10,10,0)
        self.assertFalse(case["existing"]["water_reaches_threshold"])
        self.assertIsNone(case["existing"]["exceedance_cm"])
        self.assertEqual(case["existing"]["status"],"No standing water assumed")

    def test_options_and_headroom(self):
        rows=adaptation_options(40,10,10,20,40,20,275)
        self.assertEqual([r["Threshold margin (cm)"] for r in rows],[-40,-20,0,20])
        self.assertEqual([r["Clear ceiling height (cm)"] for r in rows],[275,275,235,235])

    def test_duplicate_timestamps_and_offsets(self):
        weather={"time":["2026-12-21T00:00","2026-12-20T17:00+00:00",
                          "2026-12-21T01:30","invalid","2026-12-21T01:00"],
                 "temperature_2m":[30,99,50,0,32]}
        result=recent_history(weather,{},NOW)
        self.assertEqual([r["time"] for r in result],["2026-12-21T00:00","2026-12-21T01:00"])
        self.assertEqual(result[0]["temperature_2m"],30)
        self.assertIsNone(result[0]["heat_gap_c"])

    def test_matched_comparison(self):
        sites=[{"site":"A","history":[{"time":"1","x":10},{"time":"2","x":100}]},
               {"site":"B","history":[{"time":"1","x":20},{"time":"3","x":200}]}]
        result=common_hourly_summary(sites,"x")
        self.assertEqual([r["Matched hours"] for r in result],[1,1])
        self.assertEqual([r["Mean (matched)"] for r in result],[10,20])
        self.assertEqual(common_hourly_summary([sites[0],{"site":"B","history":[]}],"x")[0]["Mean (matched)"],None)

    def test_rain_requires_contiguous_hours(self):
        rows=[{"time":f"2026-12-22T{i:02}:00","precipitation":1} for i in (1,2,4)]
        self.assertIsNone(rainfall_total(rows,3))

    def test_negative_and_ceiling(self):
        with self.assertRaises(ValueError):
            flood_scenario(20,10,10,-1)
        with self.assertRaises(ValueError):
            flood_scenario(20,10,10,2,280,0,280)

    def test_missing_fields_are_not_zero(self):
        self.assertIsNone(thermal_summary({"temperature_2m":31,"relative_humidity_2m":105})["heat_gap_c"])
        self.assertIsNone(thermal_summary({"relative_humidity_2m":105})["humidity_pct"])

    def test_forecast_skip_past_and_partial_hour(self):
        hourly=fake_payload("weather")[0]["hourly"]
        rows=future_hours(hourly,NOW)
        self.assertEqual(len(rows),24)
        self.assertEqual(rows[0]["time"],"2026-12-22T19:00")
        self.assertEqual(rainfall_total(rows),12)
        rows[0]["precipitation"]=None
        self.assertIsNone(rainfall_total(rows))

    def test_recent_history_window(self):
        weather=fake_payload("weather")[0]["hourly"]
        air=fake_payload("air")[0]["hourly"]
        history=recent_history(weather,air,NOW)
        self.assertEqual(len(history),168)
        self.assertEqual(history[0]["time"],"2026-12-15T00:00")
        self.assertEqual(history[-1]["time"],"2026-12-21T23:00")
        self.assertEqual(history[0]["pm2_5"],13)
        self.assertEqual(history[0]["temperature_2m"],31)
        self.assertEqual(history[0]["heat_gap_c"],3)
        self.assertIsNone(history[0]["relative_humidity_2m"])

    def test_numeric_rejection(self):
        from backend.analytics import number
        for bad in (float("nan"),float("inf"),True,"31",10**1000):
            self.assertIsNone(number(bad))

    def test_daily_matched_complete_days(self):
        history=[{"time":f"2026-12-21T{i:02}:00","temperature_2m":i} for i in range(24)]
        sites=[{"site":"A","history":history},{"site":"B","history":history}]
        rows=daily_series(sites,"temperature_2m","mean")
        self.assertEqual([r["value"] for r in rows],[11.5,11.5])
        self.assertEqual(daily_series([sites[0],{"site":"B","history":history[:-1]}],"temperature_2m"),[])

    def test_precipitation_daily_interval_alignment(self):
        history=[{"time":f"2026-12-21T{i:02}:00","precipitation":1} for i in range(1,24)]
        history.append({"time":"2026-12-22T00:00","precipitation":1})
        rows=daily_series([{"site":"A","history":history}],"precipitation","sum")
        self.assertEqual(rows,[{"site":"A","day":"2026-12-21","value":24.0,"hours":24}])

    def test_diurnal_matched(self):
        a={"site":"A","history":[{"time":"2026-12-20T04:00","x":1},{"time":"2026-12-21T04:00","x":9}]}
        b={"site":"B","history":[{"time":"2026-12-20T04:00","x":5}]}
        self.assertEqual([r["value"] for r in diurnal_profile([a,b],"x")],[1,5])

    def test_association_and_sample_requirements(self):
        rows=[{"time":str(i),"x":i,"y":2*i+1} for i in range(24)]
        self.assertEqual(paired_association(rows,"x","y")[1],1.0)
        self.assertIsNone(paired_association(rows[:20],"x","y")[1])
        self.assertIsNone(paired_association([{"time":str(i),"x":1,"y":i} for i in range(24)],"x","y")[1])
        self.assertEqual(threshold_hours([{"x":30},{"x":None},{"x":35}],"x",35),{"above":1,"available":2})

    def test_period_change_requires_consecutive_days(self):
        rows=[{"site":"A","day":f"2026-12-{i:02}","value":i} for i in range(1,15)]
        self.assertEqual(period_change(rows,"A")["difference"],7)
        self.assertIsNone(period_change(rows[:-1],"A"))

    def test_missing_rainfall(self):
        self.assertIsNone(rainfall_total([]))


class StorageServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.cache=Cache(Path(self.temp.name)/"cache.sqlite3")
        self.calls=[]
        self.lock=Lock()
        def fetch(source):
            with self.lock:
                self.calls.append(source)
            return fake_payload(source)
        self.service=EnvironmentalService(self.cache,fetch)

    def tearDown(self):
        self.temp.cleanup()

    def test_cache_only_two_source_requests(self):
        first=self.service.snapshot(NOW)
        second=self.service.snapshot(NOW)
        self.assertEqual(first["weather"]["status"],"live")
        self.assertEqual(first["air"]["status"],"live")
        self.assertEqual(second["weather"]["status"],"cache")
        self.assertEqual(second["air"]["status"],"cache")
        self.assertEqual(sorted(self.calls),["air","weather"])
        self.assertEqual(len(second["sites"]),4)
        self.assertEqual(second["sites"][0]["pm25_ug_m3"],13)
        self.assertEqual(second["sites"][0]["heat_gap_c"],3.2)
        self.assertEqual(sum(len(s["history"]) for s in second["sites"]),672)

    def test_partial_failure(self):
        def fetch(source):
            if source=="air":
                raise OSError("offline")
            return fake_payload(source)
        partial=EnvironmentalService(self.cache,fetch).snapshot(NOW)
        self.assertEqual(partial["weather"]["status"],"live")
        self.assertEqual(partial["air"]["status"],"unavailable")
        self.assertIsNone(partial["sites"][0]["pm25_ug_m3"])

    def test_stale_cache(self):
        self.service.snapshot(NOW)
        def fail(_):
            raise OSError("offline")
        stale=EnvironmentalService(self.cache,fail,ttl=0).snapshot(NOW)
        self.assertEqual(stale["weather"]["status"],"stale")
        self.assertEqual(stale["sites"][0]["temperature_c"],31.2)

    def test_failed_source_backoff(self):
        failures=[]
        def fail(source):
            failures.append(source)
            raise OSError("offline")
        s=EnvironmentalService(self.cache,fail)
        s.snapshot(NOW)
        s.snapshot(NOW)
        self.assertEqual(sorted(failures),["air","weather"])

    def test_unit_validation(self):
        from copy import deepcopy
        payload=deepcopy(fake_payload("weather"))
        payload[0]["current_units"]=dict(payload[0]["current_units"],temperature_2m="°F")
        with self.assertRaises(ValueError):
            validate_batch(payload,"weather")

    def test_warm_cache_does_not_reread_sqlite(self):
        self.service.snapshot(NOW)
        with patch.object(self.cache,"get",side_effect=AssertionError("unexpected disk read")):
            self.assertEqual(self.service.snapshot(NOW)["weather"]["status"],"cache")

    def test_corrupt_cached_payload_is_replaced(self):
        self.cache.put(CACHE_VERSION+"weather",{"damaged":True})
        self.assertEqual(self.service.snapshot(NOW)["weather"]["status"],"live")

    def test_concurrent_requests_fetch_once(self):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.service.snapshot(NOW),range(4)))
        self.assertEqual(sorted(self.calls),["air","weather"])
        self.assertTrue(all(len(r["sites"])==4 for r in results))

    def test_history_window_and_normalized_reuse(self):
        first=self.service.snapshot(NOW,days=30)
        self.assertEqual(sum(len(s["history"]) for s in first["sites"]),2880)
        self.assertEqual(first["expected_rows"],2880)
        with patch.object(self.service,"_build_rows",side_effect=AssertionError("recomputed")):
            self.assertEqual(self.service.snapshot(NOW,days=30)["expected_rows"],2880)
        self.assertEqual(self.service.snapshot(NOW,days=14)["expected_rows"],1344)
        self.assertEqual(sorted(self.calls),["air","weather"])
        with self.assertRaises(ValueError):self.service.snapshot(NOW,days=8)

    def test_manual_refresh_cooldown_and_force(self):
        self.service.snapshot(NOW)
        forced=self.service.snapshot(NOW,force=True)
        self.assertEqual(forced["weather"]["status"],"cache")
        self.assertIsNotNone(forced["weather"]["refresh_note"])
        self.assertEqual(len(self.calls),2)
        self.service.manual_min=0
        self.assertEqual(self.service.snapshot(NOW,force=True)["weather"]["status"],"live")
        self.assertEqual(len(self.calls),4)

    def test_ingestion_receipts_only_on_fetch(self):
        self.service.snapshot(NOW,days=30)
        receipts=self.cache.recent_fetches()
        self.assertEqual(len(receipts),2)
        self.assertEqual({r["source"] for r in receipts},{"weather","air"})
        self.assertTrue(all(r["locations"]==4 and len(r["sha256"])==64 for r in receipts))
        self.service.snapshot(NOW,days=7)
        self.assertEqual(self.cache.recent_fetches(),receipts)

    def test_reject_invalid_batch(self):
        with self.assertRaises(ValueError):
            validate_batch([{}])

    def test_legacy_is_read_only(self):
        path=Path(self.temp.name)/"urban_pulse.db"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE measurements (device_id TEXT,timestamp TEXT,latitude REAL,longitude REAL,temperature REAL,humidity REAL)")
            db.executemany("INSERT INTO measurements VALUES (?,?,?,?,?,?)",[
                ("park","2026-09-22",10,106,30,60),
                ("park","2026-09-22",10,106,30,60),
                ("school","2026-09-22",10,106,30,105),
            ])
        before=hashlib.sha256(path.read_bytes()).hexdigest()
        audit=legacy_audit(path)
        self.assertEqual(audit["count"],3)
        self.assertEqual(audit["duplicate_device_timestamp"],1)
        self.assertEqual(audit["out_of_range_or_missing"],1)
        self.assertEqual(audit["integrity"],"ok")
        self.assertEqual(before,hashlib.sha256(path.read_bytes()).hexdigest())

    def test_fastapi_routes(self):
        try:
            from fastapi.testclient import TestClient
        except (ImportError, RuntimeError):
            self.skipTest("HTTP client test requires optional httpx dependency")
        from backend import main
        with patch.object(main,"service",return_value=self.service):
            with TestClient(main.app) as client:
                self.assertEqual(client.get("/health").status_code,200)
                response=client.get("/snapshot")
                self.assertEqual(response.status_code,200)
                self.assertEqual(len(response.json()["sites"]),4)
                self.assertEqual(client.get("/legacy").status_code,200)
                self.assertEqual(len(client.get("/ingestion").json()),2)
                self.assertEqual(client.get("/snapshot?days=30").json()["expected_rows"],2880)
                self.assertEqual(client.get("/snapshot?days=8").status_code,422)
                self.assertEqual(client.post("/refresh?days=14").status_code,200)


if __name__=="__main__":
    unittest.main()

