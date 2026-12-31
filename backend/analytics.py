"""Small, auditable calculations; all times are normalized to ICT (UTC+7)."""
from datetime import datetime, timedelta, timezone
from statistics import mean, correlation
import math

ICT = timezone(timedelta(hours=7))
SITES = {
    "School": (10.7769, 106.7009),
    "Dense urban": (10.7820, 106.6950),
    "Park": (10.7730, 106.7040),
    "Residential": (10.7680, 106.6920),
}
WEATHER_FIELDS = {
    "temperature_2m": (-90, 70),
    "apparent_temperature": (-100, 100),
    "precipitation": (0, math.inf),
    "wind_speed_10m": (0, math.inf),
    "relative_humidity_2m": (0, 100),
    "dew_point_2m": (-100,70),
    "cloud_cover": (0,100),
    "shortwave_radiation": (0,2000),
}
AIR_FIELDS = {"pm2_5": (0, math.inf), "pm10": (0, math.inf), "us_aqi": (0, math.inf), "nitrogen_dioxide": (0,math.inf), "ozone": (0,math.inf)}
HISTORY_WINDOWS=(7,14,30)
MAX_HISTORY_DAYS=max(HISTORY_WINDOWS)


def number(value, low=-math.inf, high=math.inf):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            if math.isfinite(value) and low <= value <= high:
                return float(value)
        except (OverflowError, ValueError):
            pass
    return None


def local_datetime(value):
    """API naive ISO strings already use ICT; aware values are converted."""
    try:
        d = value if isinstance(value, datetime) else datetime.fromisoformat(value)
        return d.astimezone(ICT).replace(tzinfo=None) if d.tzinfo else d
    except (TypeError, ValueError, OverflowError):
        return None


def model_time(value):
    d = local_datetime(value)
    return d.isoformat(timespec="minutes") if d else None


def thermal_summary(current):
    t = number(current.get("temperature_2m"), -90, 70)
    a = number(current.get("apparent_temperature"), -100, 100)
    return {
        "temperature_c": t, "apparent_c": a,
        "heat_gap_c": round(a-t, 2) if t is not None and a is not None else None,
        "humidity_pct": number(current.get("relative_humidity_2m"), 0, 100),
        "wind_kmh": number(current.get("wind_speed_10m"), 0),
        "dew_point_c":number(current.get("dew_point_2m"),-100,70),
        "cloud_cover_pct":number(current.get("cloud_cover"),0,100),
        "solar_w_m2":number(current.get("shortwave_radiation"),0,2000),
    }


def hourly_by_time(series, fields, start, end):
    """Normalize exact hour keys, reject malformed rows and preserve nulls."""
    if not isinstance(series, dict) or not isinstance(series.get("time"), list):
        return {}
    result = {}
    for i, stamp in enumerate(series["time"]):
        at = local_datetime(stamp)
        if at is None or at.minute or at.second or at.microsecond or not start <= at < end:
            continue
        key = at.isoformat(timespec="minutes")
        if key in result:  # Never count duplicate time keys as additional samples.
            continue
        result[key] = {"time": key}
        for field, bounds in fields.items():
            values=series.get(field, [])
            result[key][field]=number(values[i], *bounds) if isinstance(values,list) and i<len(values) else None
    return result


def future_hours(hourly, local_now, limit=24):
    """Select complete hourly intervals, labelled by the interval end."""
    local_now=local_datetime(local_now)
    if local_now is None:
        return []
    first_end=local_now.replace(minute=0,second=0,microsecond=0)
    if local_now != first_end:
        first_end += timedelta(hours=1)
    first_end += timedelta(hours=1)
    end=first_end+timedelta(hours=limit)
    rows=hourly_by_time(hourly, WEATHER_FIELDS, first_end, end)
    return [rows[k] for k in sorted(rows)]


def rainfall_total(rows, expected=24):
    """Do not present a partial or non-contiguous interval as a total."""
    if len(rows)!=expected:
        return None
    times=[local_datetime(r.get("time")) for r in rows]
    if any(t is None for t in times):
        return None
    times=sorted(times)
    if any(b-a!=timedelta(hours=1) for a,b in zip(times,times[1:])):
        return None
    values=[number(r.get("precipitation"),0) for r in rows]
    return round(sum(values),2) if all(v is not None for v in values) else None


def recent_history(weather_hourly, air_hourly, local_now, days=7):
    now=local_datetime(local_now)
    if now is None:
        return []
    end=now.replace(hour=0,minute=0,second=0,microsecond=0)
    start=end-timedelta(days=days)
    weather=hourly_by_time(weather_hourly, WEATHER_FIELDS, start, end)
    air=hourly_by_time(air_hourly, AIR_FIELDS, start, end)
    rows=[]
    for t in sorted(weather.keys() | air.keys()):
        row={"time":t, **{f:weather.get(t,{}).get(f) for f in WEATHER_FIELDS},
             **{f:air.get(t,{}).get(f) for f in AIR_FIELDS}}
        a,b=row["apparent_temperature"],row["temperature_2m"]
        row["heat_gap_c"]=round(a-b,2) if a is not None and b is not None else None
        rows.append(row)
    return rows


def common_hourly_summary(sites, field):
    """Compare equal time windows; no imputations or unmatched means."""
    by_site={}
    for site in sites:
        values={r["time"]:v for r in site.get("history",[])
                if (v:=number(r.get(field))) is not None}
        by_site[site["site"]]=values
    common=set.intersection(*(set(v) for v in by_site.values())) if by_site else set()
    summary=[]
    for name, values in by_site.items():
        vals=[values[t] for t in sorted(common)]
        summary.append({
            "Context":name,
            "Available hours":len(values),
            "Matched hours":len(vals),
            "Mean (matched)":round(mean(vals),2) if vals else None,
            "Minimum (matched)":round(min(vals),2) if vals else None,
            "Maximum (matched)":round(max(vals),2) if vals else None,
        })
    return summary


def flood_scenario(road_raise_cm, floor_cm, sill_cm, water_depth_cm,
                   floor_raise_cm=0, barrier_cm=0, ceiling_height_cm=280):
    """Geometry, not a flood simulation; datum is the original road."""
    vals=[road_raise_cm,floor_cm,sill_cm,water_depth_cm,floor_raise_cm,barrier_cm,ceiling_height_cm]
    if any(number(x) is None for x in vals):
        raise ValueError("All scenario inputs must be finite numbers.")
    if min(road_raise_cm,sill_cm,water_depth_cm,floor_raise_cm,barrier_cm)<0:
        raise ValueError("Raise, sill, water depth and barrier cannot be negative.")
    if ceiling_height_cm<=0 or floor_raise_cm>=ceiling_height_cm:
        raise ValueError("Floor raising must leave positive ceiling clearance.")
    road=road_raise_cm
    water=road+water_depth_cm
    old=floor_cm+sill_cm
    new_floor=floor_cm+floor_raise_cm
    new=new_floor+sill_cm+barrier_cm
    def evaluate(threshold):
        margin=threshold-water
        state="Above threshold" if margin<0 else "At threshold" if margin==0 else "Below threshold"
        return {"threshold_cm":threshold,"freeboard_cm":margin,"exceedance_cm":max(0,-margin) if water_depth_cm>0 else None,
                "water_reaches_threshold":water_depth_cm>0 and margin<=0,
                "status":state if water_depth_cm>0 else "No standing water assumed"}
    return {"road_cm":road,"water_cm":water,"floor_cm":floor_cm,
            "proposed_floor_cm":new_floor,"road_above_floor_cm":road-floor_cm,
            "assumed_ponding":water_depth_cm>0,
            "existing":evaluate(old),"proposed":evaluate(new),
            "original_clearance_cm":ceiling_height_cm,
            "remaining_clearance_cm":ceiling_height_cm-floor_raise_cm}


def adaptation_options(road, floor, sill, depth, raise_floor, barrier, clearance):
    """Compare neutral what-if scenarios without recommending a design."""
    out=[]
    for label,r,b in (("Existing entrance",0,0),("Barrier only",0,barrier),
                      ("Floor raise only",raise_floor,0),("Combined",raise_floor,barrier)):
        sample=flood_scenario(road,floor,sill,depth,r,b,clearance)
        out.append({"Option":label,"Threshold margin (cm)":sample["proposed"]["freeboard_cm"],
                    "Clear ceiling height (cm)":sample["remaining_clearance_cm"],
                    "Status":sample["proposed"]["status"]})
    return out


def matched_values(sites, field):
    """One common timestamp index across every requested site."""
    values={s["site"]:{r["time"]:v for r in s.get("history",[]) if (v:=number(r.get(field))) is not None} for s in sites}
    common=sorted(set.intersection(*(set(v) for v in values.values()))) if values else []
    return common, values


def daily_series(sites, field, mode="mean"):
    """Complete, matched 24-hour local days only; no partial daily totals/means."""
    common,values=matched_values(sites,field)
    groups={}
    for stamp in common:
        day=stamp[:10]
        if field in ("precipitation","shortwave_radiation"):
            d=local_datetime(stamp)-timedelta(hours=1)
            day=d.date().isoformat()
        groups.setdefault(day,[]).append(stamp)
    out=[]
    for day,times in sorted(groups.items()):
        # Precipitation and solar radiation describe preceding-hour intervals.
        # Group by interval-start day, not the calendar day of its end timestamp.
        if len(times)!=24:
            continue
        for site,series in values.items():
            nums=[series[t] for t in times]
            v=sum(nums) if mode=="sum" else max(nums) if mode=="max" else min(nums) if mode=="min" else mean(nums)
            out.append({"site":site,"day":day,"value":round(v,3),"hours":24})
    return out


def diurnal_profile(sites,field):
    """Mean by local clock hour; matching timestamps ensures same sampling window."""
    common,values=matched_values(sites,field)
    by_hour={}
    for stamp in common:
        by_hour.setdefault(int(stamp[11:13]),[]).append(stamp)
    return [{"site":site,"hour":hour,"value":round(mean(series[t] for t in times),3),"count":len(times)}
            for hour,times in sorted(by_hour.items()) for site,series in values.items()]


def paired_association(rows,xfield,yfield):
    """Pearson correlation on finite paired hours, never causal inference."""
    pairs=[{"time":r["time"],"x":a,"y":b} for r in rows
           if (a:=number(r.get(xfield))) is not None and (b:=number(r.get(yfield))) is not None]
    n=len(pairs)
    if n<24:
        return pairs,None
    x=[r["x"] for r in pairs];y=[r["y"] for r in pairs]
    if min(x)==max(x) or min(y)==max(y):
        return pairs,None
    return pairs,round(correlation(x,y),3)


def period_change(daily,site,days=7):
    """Compare two complete equal windows ending at the selected latest day."""
    rows=sorted([r for r in daily if r["site"]==site],key=lambda r:r["day"])
    if len(rows)<2*days:
        return None
    block=rows[-2*days:]
    dates=[datetime.fromisoformat(r["day"]) for r in block]
    if any(b-a!=timedelta(days=1) for a,b in zip(dates,dates[1:])):
        return None
    old=mean(r["value"] for r in block[:days]);new=mean(r["value"] for r in block[days:])
    return {"previous":round(old,3),"recent":round(new,3),"difference":round(new-old,3),
            "previous_start":block[0]["day"],"recent_start":block[days]["day"],"recent_end":block[-1]["day"]}


def threshold_hours(rows,field,threshold):
    values=[v for r in rows if (v:=number(r.get(field))) is not None]
    return {"above":sum(v>=threshold for v in values),"available":len(values)}


def adaptation_frontier(road, floor, sill, depth, clearance,
                        minimum_clearance, target_margin, maximum_floor_raise,
                        maximum_barrier, step=5):
    """Enumerate illustrative floor-rise / threshold trade-offs under user assumptions.

    At every sampled floor rise, compute the minimum additional barrier needed
    for the chosen geometric margin. This is not a feasible building design.
    """
    flood_scenario(road, floor, sill, depth, 0, 0, clearance)
    values=(minimum_clearance,target_margin,maximum_floor_raise,maximum_barrier,step)
    if any(number(x,0) is None for x in values) or minimum_clearance<=0 or step<=0:
        raise ValueError("Provide finite non-negative assumptions and positive clearance and step.")
    if maximum_floor_raise / step > 1000:
        raise ValueError("Limit the exploratory grid to 1,001 steps.")
    rises=[i*step for i in range(math.floor(maximum_floor_raise/step)+1)]
    if rises[-1]<maximum_floor_raise:
        rises.append(maximum_floor_raise)
    rows=[]
    for rise in rises:
        remaining=clearance-rise
        threshold=floor+sill+rise
        required=max(0,road+depth+target_margin-threshold)
        clearance_ok=remaining>=minimum_clearance and remaining>0
        barrier_ok=required<=maximum_barrier
        rows.append({"floor_raise_cm":rise,"remaining_clearance_cm":round(remaining,3),
                     "minimum_additional_barrier_cm":round(required,3),
                     "clearance_assumption_met":clearance_ok,"barrier_limit_met":barrier_ok,
                     "both_geometric_constraints_met":clearance_ok and barrier_ok})
    return rows
