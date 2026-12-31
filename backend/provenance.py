"""Public source inventory and live retrieval audit; no AI or secrets involved."""
from concurrent.futures import ThreadPoolExecutor
from .city import WEATHER,AIR,ARCHIVE,METAR,IEM,TTLS
from .district_sources import MET,NASA,TERRAIN
from .assistant import LINKS,SOURCES
from .districts import AREAS

# Source types distinguish station reports, predictive models and reference assets.
DETAILS={
    "weather":(WEATHER,"Model forecast / current conditions","5 min","Temperature, humidity, wind, rain, pressure, cloud, dew point","CC BY 4.0; non-commercial free API. Representative grid, not station data."),
    "air":(AIR,"CAMS model via Open-Meteo","5 min","PM2.5, PM10, US AQI","CC BY 4.0; CAMS attribution. Global model grid ~45 km, native three-hourly data and model updates every 12 hours; not a street sensor."),
    "station":(METAR,"Airport station report · VVTS","5 min","Air temperature, dew point, wind, derived humidity","US NOAA/NWS AWC. Airport only; observation cadence is provider-controlled."),
    "iem":(IEM,"Same airport station archive · VVTS","15 min","Historical station reports, 24-hour view","Iowa State University IEM. Same station as NOAA; not independent."),
    "recent":(WEATHER,"Historical model + forecast","6 h","Thirty historical days and seven-day outlook","Forecast separated from past model values; no observed district totals."),
    "annual":(ARCHIVE,"Historical reanalysis/model","24 h","365-day daily temperature and precipitation","Window ends seven days before today; not measured station history."),
    "met":(MET,"Independent forecast model","≥30 min / provider expiry","Hourly model comparison","MET Norway. Forecast valid-time matching; model agreement is not accuracy."),
    "nasa":(NASA,"Regional model/analysis","24 h","Daily temperature, precipitation, solar exposure","NASA POWER. Regional point/grid, not a district sensor."),
    "terrain":(TERRAIN,"Terrain reference sample","7 days","Five SRTM elevation samples per district","SRTM v3, ~90 m grid. Static reference, not surveyed building elevation or a full district elevation range."),
}
REFERENCE=[
    ("2020 ADM2 district boundaries","https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM2/","geoBoundaries / OCHA ROAP / Government of Viet Nam · historical geography; CC BY 3.0 IGO. Not present administrative boundaries."),
    ("OpenStreetMap","https://www.openstreetmap.org/copyright","Road, water and park context; ODbL, © OpenStreetMap contributors."),
    ("CARTO basemap","https://carto.com/attributions","Optional online tiles; attribution retained."),
    ("Frozen reference CSVs","https://github.com/davidnghipham-netizen/URBAN-PULSE/tree/portfolio-4.0-review/data","Historical reference values with SHA-256 verification; not live readings."),
    ("Project code and review history","https://github.com/davidnghipham-netizen/URBAN-PULSE/tree/portfolio-4.0-review","Source code, reproducible tests, methodology and contributions."),
]

def audit_sources(city,extra,district):
    if district not in AREAS:raise ValueError("Unknown district")
    keys=list(DETAILS)
    def obtain(key):
        note=None
        if key in TTLS:
            src=city.source(key);data=src.get("payload") or []
            if key in ("weather","air"):
                valid=[r.get("current",{}).get("time") for r in data if r.get("current",{}).get("time")]
                stamp=max(valid) if valid else None
                if stamp:
                    from datetime import datetime
                    from .analytics import ICT
                    age=city.clock()-datetime.fromisoformat(stamp).replace(tzinfo=ICT).timestamp()
                    if age>7200 or age < -3600:note="Model validity differs substantially from current time."
                stamp=stamp+" ICT" if stamp else None
            elif key in ("recent","annual"):
                valid=[d for r in data for d in r.get("daily",{}).get("time",[])]
                stamp=max(valid)+(" ICT (last forecast date)" if key=="recent" else " ICT (last historical day)") if valid else None
            else:
                from datetime import datetime,timezone
                stamps=[r["obsTime"] for r in data if r.get("obsTime") is not None and r["obsTime"]<=city.clock()]
                stamp=datetime.fromtimestamp(max(stamps),timezone.utc).isoformat() if stamps else None
                if stamps and city.clock()-max(stamps)>7200:note="Latest station report is more than two hours old; retrieval may still be successful."
            count=len(data)
        else:
            src=extra.source("met:"+district if key=="met" else key);data=src.get("data") or {};rows=data.get("rows",[])
            count=len(rows)
            stamp=data.get("updated_at_utc") if key=="met" else max((r.get("date_utc","") for r in rows),default="") if key=="nasa" else "Static terrain"
        return {"key":key,"name":SOURCES[key],"status":src.get("status","unavailable"),
                "retrieved":src.get("fetched_at_utc"),"data_time":stamp or None,"records":count,"url":LINKS[key],"data_note":note}
    with ThreadPoolExecutor(max_workers=4) as executor:return list(executor.map(obtain,keys))
