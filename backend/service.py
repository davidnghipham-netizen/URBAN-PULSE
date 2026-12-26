"""Batched, independently validated source retrieval and bounded normalized cache."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from threading import Lock
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import URLError
import json
import sqlite3
import time

from .analytics import SITES,WEATHER_FIELDS,AIR_FIELDS,MAX_HISTORY_DAYS,HISTORY_WINDOWS,number,thermal_summary,future_hours,rainfall_total,recent_history,model_time,local_datetime
from .storage import Cache
from . import __version__

TTL_SECONDS=900
MANUAL_MIN_SECONDS=120
LOCAL_TZ=timezone(timedelta(hours=7))
WEATHER="https://api.open-meteo.com/v1/forecast"
AIR="https://air-quality-api.open-meteo.com/v1/air-quality"
# Versioned cache keys prevent old 7-day payloads being mistaken for new 30-day coverage.
CACHE_VERSION="v33:"


def download(url,params):
    request=Request(url+"?"+urlencode(params),headers={"User-Agent":f"UrbanPulse-StudentPrototype/{__version__}"})
    with urlopen(request,timeout=15) as response:
        payload=json.load(response)
    if isinstance(payload,dict) and payload.get("error"):
        raise ValueError(str(payload.get("reason","API returned error")))
    return payload


def request_data(source):
    params={
        "latitude":",".join(str(v[0]) for v in SITES.values()),
        "longitude":",".join(str(v[1]) for v in SITES.values()),
        "timezone":"Asia/Ho_Chi_Minh","past_days":MAX_HISTORY_DAYS,
    }
    if source=="weather":
        params.update(current=",".join(f for f in WEATHER_FIELDS if f!="precipitation"),
                      hourly=",".join(WEATHER_FIELDS),forecast_days=3,wind_speed_unit="kmh")
        return download(WEATHER,params)
    if source!="air":
        raise ValueError("Unknown source")
    params.update(current=",".join(AIR_FIELDS),hourly=",".join(AIR_FIELDS),forecast_days=1)
    return download(AIR,params)

EXPECTED_UNITS={
    "weather":{"temperature_2m":"°C","apparent_temperature":"°C","relative_humidity_2m":"%","wind_speed_10m":"km/h",
               "precipitation":"mm","dew_point_2m":"°C","cloud_cover":"%","shortwave_radiation":"W/m²"},
    "air":{"pm2_5":"µg/m³","pm10":"µg/m³","us_aqi":"USAQI","nitrogen_dioxide":"µg/m³","ozone":"µg/m³"},
}

def unit_key(s):
    return str(s).replace("μ","µ").replace(" ","").lower()

def validate_batch(payload,source=None):
    if not isinstance(payload,list) or len(payload)!=len(SITES):
        raise ValueError("Unexpected multi-location response.")
    for item in payload:
        if not isinstance(item,dict) or not isinstance(item.get("current"),dict) or model_time(item["current"].get("time")) is None:
            raise ValueError("Missing current conditions or model timestamp.")
        if item.get("utc_offset_seconds",25200)!=25200:
            raise ValueError("Unexpected timezone offset.")
        hourly=item.get("hourly")
        if hourly is not None and (not isinstance(hourly,dict) or not isinstance(hourly.get("time"),list)):
            raise ValueError("Invalid hourly response.")
        if source in EXPECTED_UNITS:
            if isinstance(hourly,dict):
                # An array with a different length cannot be proven to align with
                # the timestamp vector. Missing *fields* remain allowed.
                for field in EXPECTED_UNITS[source]:
                    if field in hourly and (not isinstance(hourly[field],list) or len(hourly[field])!=len(hourly["time"])):
                        raise ValueError(f"Hourly values do not align with timestamps for {field}.")
            for kind in ("current","hourly"):
                data=item.get(kind,{})
                if not isinstance(data,dict):continue
                units=item.get(kind+"_units",{})
                if not isinstance(units,dict):raise ValueError("Invalid units metadata.")
                for field,expected in EXPECTED_UNITS[source].items():
                    if field in data and unit_key(units.get(field))!=unit_key(expected):
                        raise ValueError(f"Unexpected or missing unit for {field}.")
    return payload


class EnvironmentalService:
    def __init__(self,cache,fetch=request_data,ttl=TTL_SECONDS,manual_min=MANUAL_MIN_SECONDS):
        self.cache,self.fetch,self.ttl,self.manual_min=cache,fetch,ttl,manual_min
        self.locks={k:Lock() for k in ("weather","air")}
        self.entries={}
        self.failures={}
        self.normalized=OrderedDict()
        self.row_lock=Lock()

    def source(self,source,force=False):
        with self.locks[source]:
            key=CACHE_VERSION+source
            if source not in self.entries:
                try:
                    old=self.cache.get(key)
                    if old:validate_batch(old[1],source)
                    self.entries[source]=old
                except (OSError,ValueError,TypeError,sqlite3.Error):
                    self.entries[source]=None
            old=self.entries[source]
            age=max(0,time.time()-old[0]) if old else None
            def result(saved,data,status,error=None,note=None):
                return {"status":status,"fetched_at_utc":datetime.fromtimestamp(saved,timezone.utc).isoformat() if saved is not None else None,
                        "age_seconds":round(max(0,time.time()-saved),1) if saved is not None else None,
                        "payload":data,"error":error,"refresh_note":note}
            if old and age<self.ttl and (not force or age<self.manual_min):
                return result(old[0],old[1],"cache",note="Recently fetched; refresh cooldown applies." if force else None)
            last=self.failures.get(source)
            if last and time.monotonic()-last[0]<60:
                return result(old[0],old[1],"stale",last[1]) if old else result(None,None,"unavailable",last[1])
            try:
                fresh=validate_batch(self.fetch(source),source)
                try:
                    saved=self.cache.put(key,fresh)
                    error=None
                except (sqlite3.Error,OSError):
                    saved=time.time();error="Persistent cache write unavailable; retained in memory."
                self.entries[source]=(saved,fresh);self.failures.pop(source,None)
                return result(saved,fresh,"live",error)
            except (OSError,ValueError,TypeError,URLError) as exc:
                self.failures[source]=(time.monotonic(),str(exc))
                return result(old[0],old[1],"stale",str(exc)) if old else result(None,None,"unavailable",str(exc))

    def _build_rows(self,weather,air,now,days):
        result=[]
        for i,(name,coords) in enumerate(SITES.items()):
            wi=weather["payload"][i] if weather["payload"] else {}
            ai=air["payload"][i] if air["payload"] else {}
            wc,ac=wi.get("current",{}),ai.get("current",{})
            hours=future_hours(wi.get("hourly") or {},now)
            result.append({
                "site":name,"latitude":coords[0],"longitude":coords[1],
                "weather_model_time":model_time(wc.get("time")),"air_model_time":model_time(ac.get("time")),
                **thermal_summary(wc),"pm25_ug_m3":number(ac.get("pm2_5"),0),
                "pm10_ug_m3":number(ac.get("pm10"),0),"us_aqi":number(ac.get("us_aqi"),0),
                "no2_ug_m3":number(ac.get("nitrogen_dioxide"),0),"ozone_ug_m3":number(ac.get("ozone"),0),
                "next_24h_precipitation_mm":rainfall_total(hours),"forecast":hours,
                "history":recent_history(wi.get("hourly") or {},ai.get("hourly") or {},now,days),
                "weather_grid":{"lat":number(wi.get("latitude"),-90,90),"lon":number(wi.get("longitude"),-180,180)},
                "air_grid":{"lat":number(ai.get("latitude"),-90,90),"lon":number(ai.get("longitude"),-180,180)},
            })
        return result

    def snapshot(self,now=None,days=7,force=False):
        if days not in HISTORY_WINDOWS:raise ValueError("History window must be 7, 14, or 30 days.")
        started=time.perf_counter()
        now=local_datetime(now) if now is not None else datetime.now(LOCAL_TZ).replace(tzinfo=None)
        if now is None:raise ValueError("Invalid clock")
        warm=not force and all(self.entries.get(k) and 0<=time.time()-self.entries[k][0]<self.ttl for k in ("weather","air"))
        if warm:
            weather,air=self.source("weather"),self.source("air")
        else:
            with ThreadPoolExecutor(max_workers=2) as pool:
                w=pool.submit(self.source,"weather",force);a=pool.submit(self.source,"air",force)
                weather,air=w.result(),a.result()
        # Forecast changes only at the next whole-hour boundary; history at midnight.
        hour=now.replace(minute=0,second=0,microsecond=0)
        key=(weather["fetched_at_utc"],air["fetched_at_utc"],hour.isoformat(),now==hour,days)
        with self.row_lock:
            if key not in self.normalized:
                self.normalized[key]=self._build_rows(weather,air,now,days)
                while len(self.normalized)>6:self.normalized.popitem(last=False)
            else:self.normalized.move_to_end(key)
            rows=self.normalized[key]
        return {"sites":rows,"weather":{k:v for k,v in weather.items() if k!="payload"},
                "air":{k:v for k,v in air.items() if k!="payload"},
                "history_days":days,"expected_rows":days*24*len(SITES),
                "cache_storage":getattr(self.cache,"storage_mode","sqlite"),
                "history_start":(now.date()-timedelta(days=days)).isoformat(),
                "history_end":(now.date()-timedelta(days=1)).isoformat(),
                "snapshot_generated_utc":datetime.now(timezone.utc).isoformat(),
                "processing_ms":round((time.perf_counter()-started)*1000,2)}
