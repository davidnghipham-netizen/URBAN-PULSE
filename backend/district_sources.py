"""Three supplementary public providers with separate provenance and cache policies."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,date,timedelta,timezone
from email.utils import parsedate_to_datetime
from threading import Lock
from statistics import mean
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json,sqlite3,time
from .analytics import ICT,number,local_datetime
from .districts import AREAS,GEOGRAPHY
from .storage import create_cache

MET="https://api.met.no/weatherapi/locationforecast/2.0/compact"
NASA="https://power.larc.nasa.gov/api/temporal/daily/point"
TERRAIN="https://api.opentopodata.org/v1/srtm90m"
USER_AGENT="UrbanPulse/4.3 student research (https://github.com/davidnghipham-netizen/URBAN-PULSE)"
NASA_FIELDS={"T2M":("C",-90,70),"PRECTOTCORR":("mm/day",0,3000),"ALLSKY_SFC_SW_DWN":("kW-hr/m^2/day",0,20)}
MET_FIELDS={"air_temperature":("celsius",-90,70),"relative_humidity":("%",0,100),"wind_speed":("m/s",0,150),"cloud_area_fraction":("%",0,100)}


def aware_time(value):
    try:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError,AttributeError,TypeError,OverflowError):return None


def normalize_met(payload,key):
    info=payload["properties"];meta=info["meta"];units=meta["units"]
    coords=payload["geometry"]["coordinates"]
    if abs(coords[0]-AREAS[key][3])>.001 or abs(coords[1]-AREAS[key][2])>.001:raise ValueError("MET coordinate mismatch")
    updated=aware_time(meta["updated_at"])
    if updated is None:raise ValueError("MET model time")
    for f,(u,_,_) in MET_FIELDS.items():
        if units.get(f)!=u:raise ValueError("MET unit mismatch")
    if units.get("precipitation_amount")!="mm":raise ValueError("MET precipitation unit")
    rows=[];prior=None
    for item in info["timeseries"]:
        stamp=aware_time(item["time"])
        if stamp is None or prior is not None and stamp<=prior:raise ValueError("MET time order")
        prior=stamp;data=item["data"];details=data["instant"]["details"]
        row={"time_utc":stamp.isoformat(),"time_ict":stamp.astimezone(ICT).isoformat()}
        row.update({f:number(details.get(f),low,high) for f,(_,low,high) in MET_FIELDS.items()})
        row["wind_kmh"]=round(row["wind_speed"]*3.6,2) if row["wind_speed"] is not None else None
        row["precip_1h_mm"]=number(data.get("next_1_hours",{}).get("details",{}).get("precipitation_amount"),0,1000)
        rows.append(row)
    if not rows:raise ValueError("Empty forecast")
    return {"rows":rows,"updated_at_utc":updated.isoformat(),"requested":[coords[1],coords[0]]}


def normalize_nasa(payload):
    hdr=payload["header"]
    if hdr.get("time_standard")!="UTC":raise ValueError("NASA time basis")
    coords=payload["geometry"]["coordinates"]
    if abs(coords[0]-106.7)>.01 or abs(coords[1]-10.78)>.01:raise ValueError("NASA coordinate mismatch")
    params=payload["properties"]["parameter"]
    fill=hdr.get("fill_value",-999)
    for f,(u,_,_) in NASA_FIELDS.items():
        if payload["parameters"][f]["units"]!=u:raise ValueError("NASA unit mismatch")
    keys=sorted(set().union(*(params[f].keys() for f in NASA_FIELDS)))
    rows=[]
    for d in keys:
        stamp=datetime.strptime(d,"%Y%m%d").date()
        row={"date_utc":stamp.isoformat()}
        for f,(_,lo,hi) in NASA_FIELDS.items():
            v=params[f].get(d)
            row[f]=number(v,lo,hi) if v!=fill else None
        rows.append(row)
    if not rows:raise ValueError("Empty NASA series")
    return {"rows":rows,"source_models":hdr.get("sources",[]),"requested":[10.78,106.7],"time_standard":"UTC"}


def terrain_points():
    return [(key,index,lat,lon) for key,f in GEOGRAPHY.items() for index,(lon,lat) in enumerate(f["properties"]["samples"])]

def normalize_terrain(payload):
    expected=terrain_points();results=payload["results"]
    if payload.get("status")!="OK" or len(results)!=len(expected):raise ValueError("SRTM count")
    rows=[]
    for (key,index,lat,lon),r in zip(expected,results):
        loc=r["location"]
        if r["dataset"]!="srtm90m" or abs(loc["lat"]-lat)>.00001 or abs(loc["lng"]-lon)>.00001:
            raise ValueError("SRTM location mismatch")
        rows.append({"district":key,"sample":index+1,"lat":lat,"lon":lon,"elevation_m":number(r["elevation"],-500,9000)})
    return {"rows":rows}


def request_extra(key,previous=None):
    headers={"User-Agent":USER_AGENT}
    if key.startswith("met:"):
        district=key.split(":")[1];a=AREAS[district]
        url=MET;params={"lat":f"{a[2]:.4f}","lon":f"{a[3]:.4f}"}
        if previous and previous.get("last_modified"):headers["If-Modified-Since"]=previous["last_modified"]
    elif key=="nasa":
        url=NASA;end=datetime.now(timezone.utc).date()-timedelta(days=14)
        params={"parameters":",".join(NASA_FIELDS),"community":"RE","latitude":10.78,"longitude":106.7,
                "start":(end-timedelta(days=364)).strftime("%Y%m%d"),"end":end.strftime("%Y%m%d"),"format":"JSON","time-standard":"UTC"}
    elif key=="terrain":
        url=TERRAIN;params={"locations":"|".join(f"{lat:.4f},{lon:.4f}" for _,_,lat,lon in terrain_points())}
    else:raise ValueError("Unknown source")
    request=Request(url+"?"+urlencode(params),headers=headers)
    try:
        with urlopen(request,timeout=25) as response:
            raw=json.load(response);expires=response.headers.get("Expires");modified=response.headers.get("Last-Modified")
    except HTTPError as exc:
        if exc.code!=304 or not previous:raise
        expires=exc.headers.get("Expires");modified=exc.headers.get("Last-Modified") or previous.get("last_modified")
        raw=None
    if key.startswith("met:"):
        data=normalize_met(raw,district) if raw is not None else previous["data"]
        try:expiry=parsedate_to_datetime(expires).timestamp() if expires else 0
        except (ValueError,TypeError,OverflowError):expiry=0
        return {"data":data,"not_before":expiry,"last_modified":modified}
    return {"data":normalize_nasa(raw) if key=="nasa" else normalize_terrain(raw)}


class DistrictSources:
    """Finite source keys, lock-protected persistent cache and stale fallback."""
    def __init__(self,cache=None,fetch=request_extra,clock=time.time):
        self.cache=cache if cache is not None else create_cache()
        self.fetch,self.clock=fetch,clock
        self.keys={"met:"+key:1800 for key in AREAS}|{"nasa":86400,"terrain":604800}
        self.locks={key:Lock() for key in self.keys};self.entries={};self.failures={}
    def source(self,key):
        if key not in self.keys:raise ValueError("Unknown source")
        with self.locks[key]:
            cache_key="district42:"+key
            if key not in self.entries:
                try:
                    old=self.cache.get(cache_key)
                    if old and (not isinstance(old[1],dict) or not isinstance(old[1].get("data",{}).get("rows"),list)):old=None
                    self.entries[key]=old
                except (OSError,sqlite3.Error,ValueError,TypeError,AttributeError):self.entries[key]=None
            old=self.entries[key];now=self.clock()
            def result(status,entry):
                return {"status":status,"fetched_at_utc":datetime.fromtimestamp(entry[0],timezone.utc).isoformat() if entry else None,
                        "data":entry[1]["data"] if entry else None}
            if old and now<max(old[0]+self.keys[key],old[1].get("not_before",0)):return result("cache",old)
            if key in self.failures and now-self.failures[key]<900:return result("stale" if old else "unavailable",old)
            try:
                data=self.fetch(key,old[1] if old else None)
                if not data["data"]["rows"]:raise ValueError("Empty normalized data")
                self.entries[key]=(self.clock(),data);self.failures.pop(key,None)
                try:self.cache.put(cache_key,data)
                except (OSError,sqlite3.Error,ValueError):pass
                return result("live",self.entries[key])
            except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
                self.failures[key]=self.clock();return result("stale" if old else "unavailable",old)
    def profile(self,district):
        if district not in AREAS:raise ValueError("Unknown district")
        keys=("met:"+district,"nasa","terrain")
        with ThreadPoolExecutor(max_workers=3) as executor:
            data=dict(zip(("met","nasa","terrain"),executor.map(self.source,keys)))
        if data["terrain"]["data"]:
            data["terrain"]={**data["terrain"],"data":{"rows":[r for r in data["terrain"]["data"]["rows"] if r["district"]==district]}}
        return data


def compare_forecast(model_row,met):
    """Compare matched forecast valid times, never substitute or average sources."""
    if not met or not model_row.get("weather_time"):return None
    target=local_datetime(model_row["weather_time"])
    if target is None:return None
    target=target.replace(tzinfo=ICT).astimezone(timezone.utc)
    rows=[r for r in met["rows"] if aware_time(r["time_utc"]) is not None]
    if not rows:return None
    r=min(rows,key=lambda r:abs((aware_time(r["time_utc"])-target).total_seconds()))
    minutes=abs((aware_time(r["time_utc"])-target).total_seconds())/60
    if minutes>60:return None
    a=model_row.get("temperature_2m");b=r.get("air_temperature")
    return {"row":r,"minutes":minutes,"temperature_difference":round(a-b,2) if a is not None and b is not None else None}

def summarize_nasa(rows):
    out={}
    for f in NASA_FIELDS:
        values=[r[f] for r in rows if r.get(f) is not None]
        out[f]={"valid_days":len(values),"mean":mean(values) if values else None,"sum":sum(values) if values else None}
    return out
