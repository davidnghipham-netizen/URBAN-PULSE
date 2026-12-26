"""Central HCMC sampling points and independent, quota-conscious public feeds."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from math import exp
from threading import Event, Thread
from threading import Lock
import csv
from urllib.parse import urlencode
from urllib.request import Request,urlopen
import sqlite3
import time
from .analytics import ICT, number, model_time, local_datetime
from .service import download, unit_key
from .storage import create_cache

from .districts import AREAS

WEATHER = "https://api.open-meteo.com/v1/forecast"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
METAR = "https://aviationweather.gov/api/data/metar"
WEATHER_FIELDS = {"temperature_2m": ("°C",-90,70), "apparent_temperature": ("°C",-100,100),
                  "relative_humidity_2m": ("%",0,100), "wind_speed_10m": ("km/h",0,500),
                  "precipitation": ("mm",0,1000),"weather_code":("wmo code",0,99),
                  "cloud_cover":("%",0,100),"surface_pressure":("hPa",300,1100),"dew_point_2m":("°C",-100,70)}
AIR_FIELDS = {"pm2_5": ("µg/m³",0,10000), "pm10": ("µg/m³",0,10000), "us_aqi": ("USAQI",0,5000)}
DAILY_FIELDS = {"temperature_2m_max": ("°C",-90,70), "temperature_2m_min": ("°C",-90,70),
                "temperature_2m_mean": ("°C",-90,70), "precipitation_sum": ("mm",0,3000)}
TTLS = {"weather":300, "air":300, "station":300, "iem":900, "recent":21600, "annual":86400}
IEM="https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"


def fetch_source(source):
    if source == "station":
        return download(METAR, {"ids":"VVTS", "format":"json", "hours":24})
    if source == "iem":
        now=datetime.now(timezone.utc);a=now-timedelta(days=2);b=now+timedelta(days=1)
        params=[("station","VVTS"),("data","tmpc"),("data","dwpc"),("data","sknt"),
                ("year1",a.year),("month1",a.month),("day1",a.day),("year2",b.year),("month2",b.month),("day2",b.day),
                ("tz","Etc/UTC"),("format","onlycomma"),("latlon","no"),("elev","no"),
                ("missing","empty"),("trace","empty"),("direct","no"),("report_type",3),("report_type",4)]
        with urlopen(Request(IEM+"?"+urlencode(params),headers={"User-Agent":"UrbanPulse/4.3 student research"}),timeout=18) as response:
            return parse_iem(response.read(500000).decode("utf-8"))
    params = {"latitude":",".join(str(a[2]) for a in AREAS.values()),
              "longitude":",".join(str(a[3]) for a in AREAS.values()),
              "timezone":"Asia/Ho_Chi_Minh"}
    if source == "weather":
        return download(WEATHER, dict(params,current=",".join(WEATHER_FIELDS),wind_speed_unit="kmh"))
    if source == "air":
        return download(AIR, dict(params,current=",".join(AIR_FIELDS)))
    if source == "recent":
        return download(WEATHER, dict(params,daily=",".join(DAILY_FIELDS),past_days=30,forecast_days=7))
    if source == "annual":
        end = datetime.now(ICT).date()-timedelta(days=7)
        return download(ARCHIVE, dict(params,daily=",".join(DAILY_FIELDS),start_date=(end-timedelta(days=364)).isoformat(),end_date=end.isoformat()))
    raise ValueError("Unknown feed")


def validate(source, payload):
    if not isinstance(payload,list) or not payload:
        raise ValueError("Empty feed")
    if source in ("station","iem"):
        valid=[r for r in payload if isinstance(r,dict) and r.get("icaoId")=="VVTS" and
               number(r.get("obsTime"),0,4102444800) is not None]
        if not valid: raise ValueError("No valid VVTS METAR")
        return sorted({r["obsTime"]:r for r in valid}.values(),key=lambda r:r["obsTime"],reverse=True)[:120]
    if len(payload)!=len(AREAS): raise ValueError("Unexpected location count")
    daily=source in ("recent","annual")
    kind="daily" if daily else "current"
    fields=DAILY_FIELDS if daily else WEATHER_FIELDS if source=="weather" else AIR_FIELDS
    for i,r in enumerate(payload):
        if not isinstance(r,dict) or r.get("utc_offset_seconds")!=25200: raise ValueError("Invalid timezone")
        if r.get("location_id",i)!=i: raise ValueError("Misordered coordinates")
        if number(r.get("latitude"),-90,90) is None or number(r.get("longitude"),-180,180) is None:
            raise ValueError("Invalid returned coordinate")
        block=r.get(kind); units=r.get(kind+"_units")
        if not isinstance(block,dict) or not isinstance(units,dict): raise ValueError("Missing data or units")
        stamps=block.get("time")
        if daily:
            if not isinstance(stamps,list) or not stamps: raise ValueError("Missing daily dates")
            valid_dates=[date.fromisoformat(s) for s in stamps]
            if valid_dates!=sorted(set(valid_dates)): raise ValueError("Duplicate or unordered dates")
        elif model_time(stamps) is None: raise ValueError("Missing model timestamp")
        for key,(unit,_,_) in fields.items():
            if key not in block: continue
            if unit_key(units.get(key))!=unit_key(unit): raise ValueError("Unit mismatch")
            if daily and (not isinstance(block[key],list) or len(block[key])!=len(stamps)):
                raise ValueError("Misaligned daily values")
    return payload


class CityService:
    """Each feed has its own lock, cache key, TTL and failure cooldown."""
    def __init__(self,cache=None,fetch=fetch_source,clock=time.time):
        self.cache=cache if cache is not None else create_cache()
        self.fetch,self.clock=fetch,clock
        self.locks={k:Lock() for k in TTLS}
        self.entries={};self.failures={}

    def source(self,key):
        with self.locks[key]:
            cache_key=("city43:" if key in ("station","iem") else "city42:")+key
            if key not in self.entries:
                try:
                    old=self.cache.get(cache_key)
                    if old: validate(key,old[1])
                    self.entries[key]=old
                except (OSError,sqlite3.Error,ValueError,TypeError,OverflowError):
                    self.entries[key]=None
            old=self.entries[key];now=self.clock()
            def result(status,entry):
                return {"status":status,"fetched_at_utc":datetime.fromtimestamp(entry[0],timezone.utc).isoformat() if entry else None,
                        "age_seconds":max(0,round(self.clock()-entry[0])) if entry else None,
                        "payload":entry[1] if entry else None}
            if old and 0<=now-old[0]<TTLS[key]:return result("cache",old)
            if key in self.failures and now-self.failures[key]<300:
                return result("stale" if old else "unavailable",old)
            try:
                fresh=validate(key,self.fetch(key))
                saved=self.clock()
                try: self.cache.put(cache_key,fresh)
                except (OSError,sqlite3.Error,ValueError): pass
                self.entries[key]=(saved,fresh);self.failures.pop(key,None)
                return result("live",self.entries[key])
            except (OSError,ValueError,TypeError,OverflowError):
                self.failures[key]=self.clock()
                return result("stale" if old else "unavailable",old)

    def current(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            sources=dict(zip(("weather","air","station","iem"),pool.map(self.source,("weather","air","station","iem"))))
        rows=[]
        for i,(key,area) in enumerate(AREAS.items()):
            row={"area":key,"name":area[0],"lat":area[2],"lon":area[3]}
            for name,fields in (("weather",WEATHER_FIELDS),("air",AIR_FIELDS)):
                r=(sources[name]["payload"] or [{}]*len(AREAS))[i]
                current=r.get("current",{})
                row.update({f:number(current.get(f),low,high) for f,(_,low,high) in fields.items()})
                row[name+"_time"]=model_time(current.get("time"))
                valid=local_datetime(row[name+"_time"])
                row[name+"_valid_age_seconds"]=round(self.clock()-valid.replace(tzinfo=ICT).timestamp()) if valid is not None else None
                row[name+"_grid"]=[r.get("latitude"),r.get("longitude")] if r else None
                if name=="weather":row["weather_interval_seconds"]=number(current.get("interval"),1,86400)
            a,b=row["temperature_2m"],row["apparent_temperature"]
            row["heat_gap"]=round(b-a,2) if a is not None and b is not None else None
            rows.append(row)
        observations=[station_observation(r,self.clock()) for r in (sources["station"]["payload"] or [])
                      if 0<=self.clock()-r["obsTime"]<=86400]
        station=observations[0] if observations else None
        # Preserve the latest older observation as stale context, never as new data.
        if station is None and sources["station"]["payload"]:
            r=sources["station"]["payload"][0]
            if r["obsTime"]<=self.clock():station=station_observation(r,self.clock())
        mirror=[station_observation(r,self.clock()) for r in (sources["iem"]["payload"] or [])
                if 0<=self.clock()-r["obsTime"]<=86400]
        return {"areas":rows,"station":station,"station_history":observations,"iem_history":mirror,
                "sources":{k:{f:v for f,v in s.items() if f!="payload"} for k,s in sources.items()}}

    def history(self,key,annual=False):
        if key not in AREAS:raise ValueError("Unknown area")
        feed=self.source("annual" if annual else "recent")
        row=feed["payload"][list(AREAS).index(key)] if feed["payload"] else {}
        data=row.get("daily",{})
        rows=[]
        today=datetime.fromtimestamp(self.clock(),ICT).date()
        start=today-timedelta(days=371 if annual else 30);end=today-timedelta(days=7) if annual else today+timedelta(days=6)
        for i,d in enumerate(data.get("time",[])):
            day=date.fromisoformat(d)
            if not start<=day<=end:continue
            entry={"date":d,"period":"historical model" if day<today else "forecast"}
            for f,(_,low,high) in DAILY_FIELDS.items():
                entry[f]=number(data[f][i],low,high) if f in data else None
            rows.append(entry)
        return {"rows":rows,"grid":[row.get("latitude"),row.get("longitude")] if row else None,
                "source":{k:v for k,v in feed.items() if k!="payload"}}


def summarize_days(rows):
    past=[r for r in rows if r["period"]=="historical model"]
    def values(key):return [r[key] for r in past if r.get(key) is not None]
    temperatures=values("temperature_2m_mean");highs=values("temperature_2m_max");rain=values("precipitation_sum")
    return {"mean_c":mean(temperatures) if temperatures else None,"peak_c":max(highs) if highs else None,
            "rain_mm":sum(rain) if rain else None,"temperature_days":len(temperatures),"rain_days":len(rain),"days":len(past)}


def weather_indicators(rows):
    """Descriptive thresholds and matched seven-day change; not risk categories."""
    past=sorted((r for r in rows if r["period"]=="historical model"),key=lambda r:r["date"])
    highs=[r["temperature_2m_max"] for r in past if r.get("temperature_2m_max") is not None]
    rain=[r["precipitation_sum"] for r in past if r.get("precipitation_sum") is not None]
    recent=past[-14:]
    change=None
    if len(recent)==14 and all(r.get("temperature_2m_mean") is not None for r in recent):
        dates=[date.fromisoformat(r["date"]) for r in recent]
        if all((b-a).days==1 for a,b in zip(dates,dates[1:])):
            change=mean(r["temperature_2m_mean"] for r in recent[7:])-mean(r["temperature_2m_mean"] for r in recent[:7])
    return {"heat_days":sum(v>=35 for v in highs) if highs else None,"high_days":len(highs),
            "rain_days":sum(v>=1 for v in rain) if rain else None,"valid_rain_days":len(rain),
            "seven_day_change_c":change}


def monthly_weather(rows):
    """Month bins retain independent coverage counts and exclude forecast dates."""
    months={}
    for r in rows:
        if r["period"]!="historical model":continue
        m=months.setdefault(r["date"][:7],{"temps":[],"rain":[],"rows":0})
        m["rows"]+=1
        for field,key in (("temperature_2m_mean","temps"),("precipitation_sum","rain")):
            if r.get(field) is not None:m[key].append(r[field])
    return [{"month":month,"mean_c":mean(m["temps"]) if m["temps"] else None,
             "rain_mm":sum(m["rain"]) if m["rain"] else None,"temp_days":len(m["temps"]),
             "rain_days":len(m["rain"]),"rows":m["rows"]} for month,m in sorted(months.items())]

# Open-Meteo's documented WMO weather interpretation codes.
WMO_LABELS={0:"Clear sky",1:"Mainly clear",2:"Partly cloudy",3:"Overcast",45:"Fog",48:"Depositing rime fog",
            51:"Light drizzle",53:"Moderate drizzle",55:"Dense drizzle",56:"Light freezing drizzle",57:"Dense freezing drizzle",
            61:"Slight rain",63:"Moderate rain",65:"Heavy rain",66:"Light freezing rain",67:"Heavy freezing rain",
            71:"Slight snow",73:"Moderate snow",75:"Heavy snow",77:"Snow grains",80:"Slight rain showers",
            81:"Moderate rain showers",82:"Violent rain showers",85:"Slight snow showers",86:"Heavy snow showers",
            95:"Thunderstorm",96:"Thunderstorm with slight hail",99:"Thunderstorm with heavy hail"}
def weather_label(code):
    return WMO_LABELS.get(code,"Unclassified or unavailable")


def relative_humidity(temp,dew):
    """Magnus approximation; reject physically inconsistent input."""
    if temp is None or dew is None or dew>temp or temp<=-243.04 or dew<=-243.04:return None
    return round(100*exp(17.625*dew/(243.04+dew)-17.625*temp/(243.04+temp)),1)


def station_observation(r,now):
    obs=datetime.fromtimestamp(r["obsTime"],timezone.utc)
    temp=number(r.get("temp"),-90,70);dew=number(r.get("dewp"),-100,70)
    wind=number(r.get("wspd"),0,300)
    return {"temperature_c":temp,"dew_point_c":dew,"humidity_pct":relative_humidity(temp,dew),
            "wind_kmh":round(wind*1.852,1) if wind is not None else None,
            "observed_utc":obs.isoformat(),"observed_ict":obs.astimezone(ICT).isoformat(),
            "age_seconds":max(0,round(now-r["obsTime"]))}


class LiveCityMonitor:
    """One daemon per app process. Starts after first city visit; no UI calls."""
    def __init__(self,service,interval=30):
        self.service=service;self.interval=interval;self.stop_event=Event()
        self.thread=Thread(target=self._run,name="urban-pulse-weather",daemon=True)
        self.thread.start()
    def _run(self):
        while not self.stop_event.wait(self.interval):
            try:self.service.current()
            except Exception:
                # A background failure must not terminate polling or alter the original data.
                continue
    def stop(self):
        self.stop_event.set()


def parse_iem(content):
    rows=[]
    def numeric(v):
        try:return float(v)
        except (ValueError,TypeError):return None
    reader=csv.DictReader(line for line in content.splitlines() if line and not line.startswith("#"))
    if not {"station","valid","tmpc","dwpc","sknt"}.issubset(reader.fieldnames or []):raise ValueError("Missing IEM CSV columns")
    for row in reader:
        if row["station"]!="VVTS":continue
        try:dt=datetime.strptime(row["valid"],"%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        except (ValueError,TypeError):continue
        rows.append({"icaoId":"VVTS","obsTime":dt.timestamp(),"temp":numeric(row["tmpc"]),
                     "dewp":numeric(row["dwpc"]),"wspd":numeric(row["sknt"])})
    return validate("iem",rows)
