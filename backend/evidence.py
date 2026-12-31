"""Research evidence for normalized public model values; no legacy/cache payloads."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO, StringIO
import csv
import json
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from . import __version__
from .analytics import SITES, WEATHER_FIELDS, AIR_FIELDS, HISTORY_WINDOWS, number, local_datetime

FIELDS = {**WEATHER_FIELDS, **AIR_FIELDS}
SOURCE_FIELDS = {"weather": WEATHER_FIELDS, "air": AIR_FIELDS}
LABELS = {
    "temperature_2m": "Air temperature", "apparent_temperature": "Apparent temperature",
    "precipitation": "Precipitation", "wind_speed_10m": "Wind speed",
    "relative_humidity_2m": "Relative humidity", "dew_point_2m": "Dew point",
    "cloud_cover": "Cloud cover", "shortwave_radiation": "Solar radiation",
    "pm2_5": "PM2.5", "pm10": "PM10", "us_aqi": "US AQI",
    "nitrogen_dioxide": "Nitrogen dioxide", "ozone": "Ozone",
}
CURRENT_FIELDS = ("weather_model_time", "air_model_time", "temperature_c", "apparent_c",
                  "heat_gap_c", "humidity_pct", "wind_kmh", "dew_point_c", "cloud_cover_pct",
                  "solar_w_m2", "pm25_ug_m3", "pm10_ug_m3", "us_aqi", "no2_ug_m3", "ozone_ug_m3")
LIMITATIONS = (
    "Public model estimates, not on-site measurements.",
    "Returned coordinate pairs may be shared across contexts; distinct pairs do not prove independent observations.",
    "Coverage measures availability of valid values, not model accuracy.",
    "Comparison windows use identical ICT hourly keys; missing values are not imputed.",
    "No raw cache, private legacy database, or user credentials are included.",
)

def expected_hours(snapshot):
    days = snapshot.get("history_days")
    if days not in HISTORY_WINDOWS:
        raise ValueError("Unknown history window")
    start = snapshot.get("history_start")
    end = snapshot.get("history_end")
    if not start or not end:
        # Unavailable data may have no interval; denominator remains explicit.
        return None
    first = datetime.fromisoformat(start)
    last = datetime.fromisoformat(end)
    if first.hour or first.minute or first.second or first.microsecond or first.tzinfo or last != first + timedelta(days=days-1):
        raise ValueError("Inconsistent ICT history window")
    return {(first+timedelta(hours=i)).isoformat(timespec="minutes") for i in range(days*24)}

def normalized_rows(snapshot):
    """Validate unique in-window site/hour keys; exclude all ambiguous duplicate keys."""
    hours = expected_hours(snapshot)
    grouped = defaultdict(list)
    reasons = Counter()
    for site in snapshot.get("sites", []):
        name = site.get("site")
        for row in site.get("history", []):
            stamp = local_datetime(row.get("time"))
            if name not in SITES or stamp is None or stamp.minute or stamp.second or stamp.microsecond:
                reasons["invalid_keys"] += 1
                continue
            key = stamp.isoformat(timespec="minutes")
            if hours is None or key not in hours:
                reasons["out_of_window"] += 1
                continue
            grouped[name, key].append(row)
    clean = {}
    for key, candidates in grouped.items():
        if len(candidates) != 1:
            reasons["duplicate_rows_excluded"] += len(candidates)
            continue
        row = candidates[0]
        fields = {f: number(row.get(f), *bounds) for f, bounds in FIELDS.items()}
        a, b = fields["apparent_temperature"], fields["temperature_2m"]
        fields["heat_gap_c"] = round(a-b, 2) if a is not None and b is not None else None
        clean[key] = fields
    return clean, dict(reasons)

def grid_groups(snapshot, source):
    """Exact returned coordinate pairs, not a claim about the model's grid resolution."""
    grouped = defaultdict(list)
    names = set()
    for site in snapshot.get("sites", []):
        name = site.get("site")
        if name not in SITES or name in names:
            continue
        names.add(name)
        grid = site.get(source + "_grid") or {}
        lat, lon = number(grid.get("lat"), -90,90), number(grid.get("lon"), -180,180)
        if lat is not None and lon is not None:
            grouped[lat, lon].append(name)
    return [{"latitude":lat,"longitude":lon,"contexts":sorted(contexts)}
            for (lat,lon),contexts in sorted(grouped.items())]

def quality_report(snapshot):
    return _quality_report(snapshot, *normalized_rows(snapshot))

def _quality_report(snapshot, rows, flags):
    n = 24 * snapshot["history_days"]
    expected = n * len(SITES)
    coverage = []
    # Build valid timestamp sets in one pass rather than rescanning every row
    # once per source variable and per requested context.
    valid = {field:{site:set() for site in SITES} for field in FIELDS}
    for (site,stamp), row in rows.items():
        for field in FIELDS:
            if row[field] is not None:
                valid[field][site].add(stamp)
    for field, site_keys in valid.items():
        matched = len(set.intersection(*site_keys.values()))
        for name, keys in site_keys.items():
            coverage.append({"context":name,"variable":field,"valid_hours":len(keys),
                             "expected_hours":n,"coverage_pct":round(100*len(keys)/n,2),
                             "matched_hours_all_contexts":matched})
    valid_count=sum(any(row[f] is not None for f in FIELDS) for row in rows.values())
    grids={}
    for source in SOURCE_FIELDS:
        groups=grid_groups(snapshot,source)
        grids[source]={"known_contexts":sum(len(g["contexts"]) for g in groups),
                       "distinct_coordinates":len(groups),"groups":groups}
    return {"schema_version":1,"history_start":snapshot.get("history_start"),"history_end":snapshot.get("history_end"),
            "expected_rows":expected,"unique_valid_keys":len(rows),"rows_with_numeric_data":valid_count,
            "missing_keys":expected-len(rows),"excluded_rows":flags,"coverage":coverage,"returned_grids":grids}

def _csv_bytes(columns, rows):
    out=StringIO(newline="")
    writer=csv.DictWriter(out,fieldnames=columns,lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")

def evidence_bundle(snapshot):
    """Downloadable, self-describing ZIP of normalized values and their digest manifest."""
    rows, flags=normalized_rows(snapshot)
    report=_quality_report(snapshot,rows,flags)
    sites={s["site"]: s for s in snapshot.get("sites",[]) if s.get("site") in SITES}
    provenance={}
    for source in SOURCE_FIELDS:
        src=snapshot.get(source,{})
        provenance[source]={k:src.get(k) for k in ("status","fetched_at_utc","age_seconds")}
    def meta(name):
        item=sites.get(name,{})
        result={"site":name,"requested_latitude":SITES[name][0],"requested_longitude":SITES[name][1]}
        for source in SOURCE_FIELDS:
            grid=item.get(source+"_grid") or {}
            result.update({source+"_grid_latitude":number(grid.get("lat"),-90,90),
                           source+"_grid_longitude":number(grid.get("lon"),-180,180),
                           source+"_status":provenance[source]["status"],
                           source+"_retrieved_utc":provenance[source]["fetched_at_utc"]})
        return result
    metadata={name:meta(name) for name in SITES}
    columns=list(metadata[next(iter(SITES))])
    history=[{**metadata[site],"time_ict":t,**row} for (site,t),row in sorted(rows.items())]
    current=[{**metadata[name],**{f:sites[name].get(f) if f.endswith("_model_time") else number(sites[name].get(f))
                              for f in CURRENT_FIELDS}} for name in SITES if name in sites]
    files={
        "history.csv":_csv_bytes(columns+["time_ict",*FIELDS,"heat_gap_c"],history),
        "current.csv":_csv_bytes(columns+list(CURRENT_FIELDS),current),
        "coverage.csv":_csv_bytes(["context","variable","valid_hours","expected_hours","coverage_pct","matched_hours_all_contexts"],report["coverage"]),
        "quality.json":json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False).encode("utf-8"),
    }
    manifest={"schema_version":1,"software_version":__version__,"source_status":provenance,
              "history_start":report["history_start"],"history_end":report["history_end"],"timezone":"UTC+07:00",
              "sources":{"weather":"Open-Meteo forecast model","air":"Open-Meteo / Copernicus CAMS"},
              "limitations":list(LIMITATIONS),"files":{name:{"sha256":sha256(data).hexdigest(),"bytes":len(data)} for name,data in files.items()}}
    files["manifest.json"]=json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False).encode("utf-8")
    out=BytesIO()
    with ZipFile(out,"w",compression=ZIP_DEFLATED) as archive:
        for name,data in files.items():
            entry=ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.compress_type=ZIP_DEFLATED
            archive.writestr(entry,data)
    return out.getvalue()
