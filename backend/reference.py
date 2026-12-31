"""Load the frozen public model reference only after checking its exact bytes."""
import csv
from hashlib import sha256
from pathlib import Path
from datetime import datetime, timedelta
from .analytics import SITES, WEATHER_FIELDS, AIR_FIELDS, HISTORY_WINDOWS, number

ROOT = Path(__file__).resolve().parents[1] / "data"
REFERENCE_HASHES = {
    "reference_current.csv": "91b3f67e0d87312d09385d3fbeeadf419362385f79dd2aac6ef5a9102779b43c",
    "reference_history.csv": "b8c5389146049fee2489ca4f4a74883dc2f109d4ad261c85b07fbefb429d950b",
}
REFERENCE_END = datetime(2026,12,21)
CURRENT_TEXT = {"site","weather_model_time","air_model_time","weather_retrieved_utc","air_retrieved_utc"}
CURRENT_NUMERIC = ("temperature_c","apparent_c","heat_gap_c","humidity_pct","wind_kmh","dew_point_c",
                   "cloud_cover_pct","solar_w_m2","pm25_ug_m3","pm10_ug_m3","us_aqi","no2_ug_m3","ozone_ug_m3")
def read_reference(name, root):
    path = root / name
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != REFERENCE_HASHES[name]:
        raise ValueError("Archived reference integrity check failed: " + name)
    return list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))

def _num(value):
    try:
        return number(float(value))
    except (TypeError,ValueError):
        return None

def load_reference(days, root=ROOT):
    if days not in HISTORY_WINDOWS:
        raise ValueError("History window must be 7, 14 or 30 days")
    root = Path(root)
    history = read_reference("reference_history.csv",root)
    current = read_reference("reference_current.csv",root)
    first = REFERENCE_END-timedelta(days=days-1)
    first_key=first.isoformat(timespec="minutes")
    rows=[]
    for name,coords in SITES.items():
        raw=next(r for r in current if r["site"]==name)
        hist=[]
        for r in history:
            if r["site"]==name and r["time"]>=first_key:
                hist.append({"time":r["time"],**{k:number(_num(r.get(k)),*bounds) for k,bounds in {**WEATHER_FIELDS,**AIR_FIELDS}.items()},
                             "heat_gap_c":_num(r.get("heat_gap_c"))})
        rows.append({**{k:raw.get(k) for k in CURRENT_TEXT},**{k:_num(raw.get(k)) for k in CURRENT_NUMERIC},
                     "site":name,"latitude":coords[0],"longitude":coords[1],"history":hist,"forecast":[],
                     "next_24h_precipitation_mm":None,
                     **{source+"_grid":{"lat":_num(raw.get(source+"_grid_lat")),"lon":_num(raw.get(source+"_grid_lon"))} for source in ("weather","air")}})
    return {"sites":rows,**{source:{"status":"archive","fetched_at_utc":rows[0][source+"_retrieved_utc"]} for source in ("weather","air")},
            "history_days":days,"expected_rows":days*24*len(SITES),"history_start":first.date().isoformat(),
            "history_end":REFERENCE_END.date().isoformat(),"processing_ms":None}
