"""Tests of the new providers and district geometry; fixtures are not environmental evidence."""
from datetime import datetime,timezone,timedelta
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import unittest
from backend.district_sources import (DistrictSources,normalize_met,normalize_nasa,normalize_terrain,
    compare_forecast,summarize_nasa,terrain_points,MET_FIELDS,NASA_FIELDS)
from backend.districts import AREAS,GEOGRAPHY,LEGACY_AREAS
from backend.storage import MemoryCache
from scripts.build_districts import inside

NOW=datetime(2026,12,24,5,tzinfo=timezone.utc)
def raw_met(key="district-1"):
    a=AREAS[key]
    return {"geometry":{"coordinates":[a[3],a[2],8]},"properties":{"meta":{"updated_at":"2026-12-24T04:00:00Z",
        "units":{**{f:v[0] for f,v in MET_FIELDS.items()},"precipitation_amount":"mm"}},
        "timeseries":[{"time":(NOW+timedelta(hours=i)).isoformat(),"data":{"instant":{"details":{"air_temperature":29,
            "relative_humidity":80,"wind_speed":2,"cloud_area_fraction":10}},"next_1_hours":{"details":{"precipitation_amount":0}}}} for i in range(3)]}}
def raw_nasa():
    return {"geometry":{"coordinates":[106.7,10.78,42]},"header":{"time_standard":"UTC","fill_value":-999,"sources":["MERRA2"]},
            "parameters":{f:{"units":v[0]} for f,v in NASA_FIELDS.items()},
            "properties":{"parameter":{f:{"20261201":3,"20261202":-999} for f in NASA_FIELDS}}}
def raw_terrain():
    return {"status":"OK","results":[{"dataset":"srtm90m","location":{"lat":lat,"lng":lon},"elevation":i+2} for key,i,lat,lon in terrain_points()]}
def fixture(key,previous=None):
    if key.startswith("met:"):return {"data":normalize_met(raw_met(key.split(":")[1]),key.split(":")[1]),"not_before":NOW.timestamp()+3600}
    if key=="nasa":return {"data":normalize_nasa(raw_nasa())}
    return {"data":normalize_terrain(raw_terrain())}

class DistrictSourcesTests(unittest.TestCase):
    def test_geometry_and_samples(self):
        self.assertEqual(len(AREAS),10)
        self.assertEqual(len(terrain_points()),50)
        for key,f in GEOGRAPHY.items():
            rings=f["geometry"]["coordinates"]
            self.assertEqual(rings[0][0],rings[0][-1])
            self.assertGreater(f["properties"]["area_km2"],0)
            self.assertEqual(len(set(map(tuple,f["properties"]["samples"]))),5)
            for p in f["properties"]["samples"]:
                self.assertTrue(inside(p,rings[0]));self.assertFalse(any(inside(p,h) for h in rings[1:]))
        self.assertEqual(LEGACY_AREAS["nguyen-hue"],"district-1")
    def test_met_units_and_matching(self):
        raw=raw_met();value=normalize_met(raw,"district-1")
        self.assertEqual(value["rows"][0]["wind_kmh"],7.2)
        result=compare_forecast({"weather_time":"2026-12-24T12:15","temperature_2m":30},value)
        self.assertEqual(result["minutes"],15);self.assertEqual(result["temperature_difference"],1)
        self.assertIsNone(compare_forecast({"weather_time":"2026-12-23T12:00","temperature_2m":30},value))
        raw["properties"]["meta"]["units"]["wind_speed"]="km/h"
        with self.assertRaises(ValueError):normalize_met(raw,"district-1")
    def test_nasa_missing_and_utc(self):
        raw=raw_nasa();n=normalize_nasa(raw)
        self.assertIsNone(n["rows"][1]["ALLSKY_SFC_SW_DWN"])
        self.assertEqual(summarize_nasa(n["rows"])["T2M"]["valid_days"],1)
        raw["header"]["time_standard"]="LST"
        with self.assertRaises(ValueError):normalize_nasa(raw)
    def test_terrain_mismatch(self):
        raw=raw_terrain()
        self.assertEqual(len(normalize_terrain(raw)["rows"]),50)
        raw["results"][0]["location"]["lat"]+=.1
        with self.assertRaises(ValueError):normalize_terrain(raw)
    def test_cache_expiry_shared_feeds_and_fallback(self):
        calls=Counter();now=[NOW.timestamp()];fail=set()
        def fetch(key,old):
            calls[key]+=1
            if key in fail:raise OSError("offline")
            return fixture(key,old)
        s=DistrictSources(MemoryCache(),fetch,lambda:now[0])
        a=s.profile("district-1")
        self.assertEqual(len(a["terrain"]["data"]["rows"]),5)
        with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(lambda _:s.profile("district-1"),range(3)))
        self.assertEqual(calls["met:district-1"],1)
        s.profile("district-3")
        self.assertEqual(calls["nasa"],1);self.assertEqual(calls["terrain"],1)
        now[0]+=3599
        self.assertEqual(s.source("met:district-1")["status"],"cache")
        now[0]+=1;fail.add("met:district-1")
        self.assertEqual(s.source("met:district-1")["status"],"stale")
        self.assertEqual(s.source("met:district-1")["status"],"stale")
        self.assertEqual(calls["met:district-1"],2)
