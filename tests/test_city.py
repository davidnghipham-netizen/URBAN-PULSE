"""City feed and historical-series regression tests, no real network or private DB."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
import unittest
from backend.analytics import ICT
from backend.city import AREAS, AIR_FIELDS, DAILY_FIELDS, WEATHER_FIELDS, CityService, summarize_days, validate, weather_indicators, monthly_weather
from backend.storage import MemoryCache

NOW=datetime(2026,12,24,12,tzinfo=ICT).timestamp()

def payload(source):
    if source in ("station","iem"):
        return [{"icaoId":"VVTS","obsTime":NOW-1800,"temp":31,"dewp":24,"wspd":5}]
    daily=source in ("recent","annual")
    fields=DAILY_FIELDS if daily else WEATHER_FIELDS if source=="weather" else AIR_FIELDS
    result=[]
    for i in range(len(AREAS)):
        r={"latitude":10.79,"longitude":106.71,"utc_offset_seconds":25200,"location_id":i}
        kind="daily" if daily else "current"
        if daily:
            times=[(date(2026,12,24)+timedelta(days=j)).isoformat() for j in (range(-371,-6) if source=="annual" else range(-30,7))]
            block={"time":times,**{f:[1.0]*len(times) for f in fields}}
            block["temperature_2m_mean"][0]=None
        else:
            block={"time":"2026-12-24T12:00",**{f:25.0 for f in fields}}
        r[kind]=block;r[kind+"_units"]={f:v[0] for f,v in fields.items()}
        result.append(r)
    return result

class CityTests(unittest.TestCase):
    def setUp(self):
        self.now=NOW;self.calls=Counter();self.fail=set()
        def fetch(source):
            self.calls[source]+=1
            if source in self.fail:raise OSError("offline")
            return payload(source)
        self.service=CityService(MemoryCache(),fetch=fetch,clock=lambda:self.now)

    def test_all_districts_and_station_distinct(self):
        x=self.service.current()
        self.assertEqual(set(r["area"] for r in x["areas"]),set(AREAS))
        self.assertEqual(x["station"]["temperature_c"],31)
        self.assertAlmostEqual(x["station"]["wind_kmh"],9.3)
        self.assertTrue(all(r["temperature_2m"]==25 for r in x["areas"]))
        self.assertTrue(all(r["air_grid"]==[10.79,106.71] for r in x["areas"]))
        self.assertEqual(self.calls,Counter(weather=1,air=1,station=1,iem=1))

    def test_5_minute_cache_and_independent_fallback(self):
        self.service.current();self.now+=299
        self.assertEqual(self.service.current()["sources"]["weather"]["status"],"cache")
        self.assertEqual(self.calls["weather"],1)
        self.now+=1;self.fail.add("weather")
        x=self.service.current()
        self.assertEqual(x["sources"]["weather"]["status"],"stale")
        self.assertEqual(x["sources"]["air"]["status"],"live")
        self.assertEqual(x["areas"][0]["temperature_2m"],25)
        self.service.current();self.assertEqual(self.calls["weather"],2)

    def test_concurrent_users_fetch_once(self):
        with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda _:self.service.current(),range(4)))
        self.assertEqual(self.calls,Counter(weather=1,air=1,station=1,iem=1))

    def test_unavailable_not_zero_or_substituted_station(self):
        self.fail.add("air");self.fail.add("station")
        x=self.service.current()
        self.assertIsNone(x["areas"][0]["pm2_5"]);self.assertIsNone(x["station"])
        self.assertEqual(x["sources"]["air"]["status"],"unavailable")

    def test_history_forecast_separation_and_coverage(self):
        h=self.service.history("district-1")
        self.assertEqual(len(h["rows"]),37)
        self.assertEqual(sum(r["period"]=="forecast" for r in h["rows"]),7)
        summary=summarize_days(h["rows"])
        self.assertEqual(summary["temperature_days"],29)
        self.assertEqual(summary["rain_days"],30)
        self.assertEqual(summary["rain_mm"],30)
        self.service.history("district-3")
        self.assertEqual(self.calls["recent"],1)
        self.now+=21599;self.service.history("district-1")
        self.assertEqual(self.calls["recent"],1)

    def test_annual_window_excludes_recent_provider_lag(self):
        rows=self.service.history("district-1",True)["rows"]
        self.assertEqual(len(rows),365)
        self.assertEqual(rows[-1]["date"],"2026-12-17")
        self.assertTrue(all(r["period"]=="historical model" for r in rows))

    def test_reject_bad_units_order_and_daily_alignment(self):
        x=payload("weather");x[0]["current_units"]["temperature_2m"]="°F"
        with self.assertRaises(ValueError):validate("weather",x)
        x=payload("air");x[0]["location_id"]=2
        with self.assertRaises(ValueError):validate("air",x)
        x=payload("recent");x[0]["daily"]["precipitation_sum"].pop()
        with self.assertRaises(ValueError):validate("recent",x)

    def test_station_latest_valid_observation(self):
        rows=payload("station")+[{"icaoId":"OTHER","obsTime":NOW},{"icaoId":"VVTS","obsTime":NOW-100,"temp":32}]
        self.assertEqual(validate("station",rows)[0]["temp"],32)

    def test_weather_indicators_and_monthly_coverage(self):
        rows=self.service.history("district-1")["rows"]
        a=weather_indicators(rows)
        self.assertEqual(a["heat_days"],0);self.assertEqual(a["rain_days"],30)
        self.assertEqual(a["seven_day_change_c"],0)
        months=monthly_weather(rows)
        self.assertEqual(sum(m["rain_days"] for m in months),30)
        self.assertEqual(sum(m["temp_days"] for m in months),29)
        rows[-8]["temperature_2m_mean"]=None
        self.assertIsNone(weather_indicators(rows)["seven_day_change_c"])

    def test_no_history_is_not_zero_rain(self):
        self.fail.add("recent")
        h=self.service.history("district-1");self.assertEqual(h["rows"],[])
        self.assertIsNone(summarize_days(h["rows"])["rain_mm"])

if __name__=="__main__":unittest.main()
