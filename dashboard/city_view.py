"""Interactive HCMC map, area profiles and independent observation context."""
import base64
import gzip
import json
import os
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import defaultdict
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from backend.city import AREAS, CityService, LiveCityMonitor, summarize_days, weather_indicators, monthly_weather, weather_label
from dashboard.style import CHART, TEXT, TEAL, AMBER, BLUE
from backend.districts import GEOGRAPHY,LEGACY_AREAS
from backend.district_sources import DistrictSources,compare_forecast,summarize_nasa,aware_time

@st.cache_resource(show_spinner=False)
def city_service():
    service=CityService()
    if os.environ.get("URBAN_PULSE_BACKGROUND","1")=="1":service.monitor=LiveCityMonitor(service)
    return service

@st.cache_resource(show_spinner=False)
def extra_service():
    return DistrictSources()

def fmt(value,unit="",digits=1):
    return "—" if value is None or pd.isna(value) else f"{value:.{digits}f}{unit}"

def status_line(name,source):
    time=source.get("fetched_at_utc")
    status={"live":"Retrieved","cache":"Cached","stale":"Stale","unavailable":"Unavailable"}.get(source.get("status"),"Unavailable")
    return f"{name}: {status}"+(f" · retrieved {time[:16].replace('T',' ')} UTC" if time else "")

def set_area(key):
    if key in AREAS:
        st.session_state.pop("district_view",None)
        st.session_state["city_selected"]=key
        st.query_params["area"]=key

def open_assistant(key):
    st.session_state["assistant_chat"]=[]
    st.session_state["assistant_district"]=key
    st.session_state["assistant_pending"]=True

def clear_area():
    st.session_state["city_selected"]=None
    if "area" in st.query_params: del st.query_params["area"]

def marker_color(value,low,high):
    if value is None:return [125,139,153,210]
    fraction=max(0,min(1,(value-low)/(high-low)))
    return [round(36+210*fraction),round(184-87*fraction),round(182-110*fraction),225]

def map_rows(snapshot,metric):
    field,unit,low,high=metric
    rows=[]
    for r in snapshot["areas"]:
        feature=GEOGRAPHY[r["area"]];props=feature["properties"]
        color=marker_color(r.get(field),low,high);color[-1]=85 if r.get(field) is not None else 55
        label=r["name"].split(" · ")[-1]
        rows.append({"area":r["area"],"name":r["name"],"label":label,"lat":r["lat"],"lon":r["lon"],
                     "polygon":feature["geometry"]["coordinates"],"color":color,
                     "temp":fmt(r.get("temperature_2m")," °C"),"feels":fmt(r.get("apparent_temperature")," °C"),
                     "humidity":fmt(r.get("relative_humidity_2m")," %",0),"pm":fmt(r.get("pm2_5")," µg/m³"),"metric":fmt(r.get(field),unit),
                     "time":r.get("weather_time") or "Unavailable","air_time":r.get("air_time") or "Unavailable",
                     "area_km2":props["area_km2"]})
    return rows

@st.cache_data(show_spinner=False)
def local_basemap():
    path=Path(__file__).parent/"assets"/"hcmc_osm.json.gz.b64"
    data=json.loads(gzip.decompress(base64.b64decode(path.read_text("ascii"))))
    return data

# Fixed local projection for the small central HCMC study area.
def project(lon,lat):
    return round((lon-106.616)*4400,1),round((10.844-lat)*4480,1)

def path_data(points):
    return "M"+" ".join(f"{x},{y}" for x,y in (project(*p) for p in points))

@st.cache_data(show_spinner=False)
def street_paths():
    groups=defaultdict(list)
    for feature in local_basemap()["features"]:
        groups[feature["kind"]].append(path_data(feature["path"]))
    return {key:"".join(paths) for key,paths in groups.items()}

district_map=st.components.v2.component("urban_district_map",
    html='<div class="map"></div><div class="preview" aria-live="polite"></div>',
    css="""
    .map {background:#122039;border-radius:12px;overflow:hidden}
    svg {display:block;width:100%;max-height:475px}
    .district {cursor:pointer;fill-opacity:.55;stroke:#bad7e3;stroke-width:1.4}
    .district:hover,.district:focus {fill-opacity:.95;stroke:#fff;stroke-width:3;outline:none}
    text {font:600 16px sans-serif;fill:white;paint-order:stroke;stroke:#122039;stroke-width:5;stroke-linejoin:round;pointer-events:none}
    .preview {font:14px/1.45 sans-serif;color:#d7e9fa;min-height:3em;padding-top:8px}
    """,
    js="""
    export default function({parentElement:root,data,setTriggerValue}) {
      const host=root.querySelector('.map'), info=root.querySelector('.preview');
      const make=(tag,attrs,parent)=>{
        const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
        for(const [key,val] of Object.entries(attrs)) el.setAttribute(key,val);
        parent.appendChild(el);
        return el;
      };
      host.replaceChildren();
      const svg=make('svg',{viewBox:'0 0 620 535',role:'group','aria-label':'Ho Chi Minh City districts'},host);
      for(const [kind,d] of Object.entries(data.streets)){
        const fill={water:'#285579',park:'#235445'}[kind]||'none';
        const stroke={river:'#34719b',canal:'#34719b',arterial:'#52627a',secondary:'#334461'}[kind]||'none';
        make('path',{d,fill,stroke,'stroke-width':kind==='river'?5:1},svg);
      }
      const reset=()=>info.textContent='Hover for weather details. Select a district to open its profile.';
      reset();
      for(const r of data.areas){
        const el=make('path',{d:r.d,fill:r.fill,tabindex:0,role:'button','aria-label':r.label+' '+r.metric,class:'district'},svg);
        el.onmouseenter=el.onfocus=()=>info.textContent=r.preview;
        el.onmouseleave=el.onblur=reset;
        el.onclick=()=>setTriggerValue('district',r.area);
        el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();el.onclick();}};
      }
      for(const r of data.areas){
        make('text',{x:r.x,y:r.y,'text-anchor':'middle'},svg).textContent=r.label;
      }
    }
    """)

def draw_map(rows):
    areas=[]
    for r in rows:
        x,y=project(r["lon"],r["lat"])
        areas.append(dict(area=r["area"],x=x,y=y,label=r["label"],metric=r["metric"],
            d=path_data(r["polygon"][0])+"Z",fill="rgb(%d,%d,%d)"%tuple(r["color"][:3]),
            preview=f"{r['label']} · {r['temp']} · feels like {r['feels']} · humidity {r['humidity']} ({r['time']} ICT) · PM2.5 {r['pm']} ({r['air_time']} ICT)"))
    event=district_map(data={"areas":areas,"streets":street_paths()},key="city_map",on_district_change=lambda:None)
    if isinstance(event.district,str) and event.district in AREAS:
        set_area(event.district)
        st.rerun()

def render_city_map(snapshot):
    st.title("District explorer")
    st.caption("Ho Chi Minh City · Select a district on the map or in the list. The ten areas follow 2020 boundaries.")
    weather=snapshot["sources"]["weather"];air=snapshot["sources"]["air"]
    metrics={"Air temperature":("temperature_2m"," °C",23,36),
             "Apparent temperature":("apparent_temperature"," °C",23,42),
             "PM2.5":("pm2_5"," µg/m³",0,60),
             "Humidity":("relative_humidity_2m"," %",25,100)}
    map_col,side=st.columns([2.4,1],gap="medium")
    with map_col:
        selected=st.radio("Map layer",list(metrics),horizontal=True,key="city_metric")
        metric=metrics[selected];rows=map_rows(snapshot,metric)
        draw_map(rows)
        st.caption(f"Layer scale: teal ≤ {metric[2]}{metric[1]} · orange ≥ {metric[3]}{metric[1]} · grey missing. Model estimate at representative coordinate, not a district average.")
        st.markdown("[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · [2020 boundaries](https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM2/) · geoBoundaries, OCHA ROAP and Government of Viet Nam (CC BY 3.0 IGO)")
    with side:
        st.subheader("District profiles")
        for r in rows:
            st.button(f"{r['label']}  ·  {r['metric']}",key="city_area_"+r["area"],width="stretch",on_click=set_area,args=(r["area"],))
    for name,src in (("Open-Meteo weather",weather),("CAMS air quality",air)):
        source_caption(name,src)
    if st.checkbox("Show observations from Tân Sơn Nhất airport",key="show_airport"):
        station_context(snapshot)
    download_snapshot(snapshot)

def download_snapshot(snapshot):
    export=pd.DataFrame(snapshot["areas"])
    for name in ("weather","air"):
        export[name+"_retrieved_utc"]=snapshot["sources"][name]["fetched_at_utc"]
        export[name+"_status"]=snapshot["sources"][name]["status"]
    st.download_button("Download district snapshot (CSV)",export.to_csv(index=False).encode("utf-8-sig"),"urban_pulse_district_current.csv","text/csv",width="stretch")

def station_context(snapshot):
    st.subheader("Airport observation · Tân Sơn Nhất")
    station=snapshot.get("station")
    src=snapshot["sources"]["station"]
    st.caption(status_line("NOAA / Aviation Weather Center METAR (VVTS)",src))
    if station:
        if src["status"]=="stale" or station["age_seconds"]>7200:
            st.warning("The displayed airport observation is old or the source check failed.")
        a,b,c,d=st.columns(4)
        a.metric("Observed air temperature",fmt(station["temperature_c"]," °C"))
        b.metric("Observed dew point",fmt(station["dew_point_c"]," °C"))
        c.metric("Observed wind speed",fmt(station["wind_kmh"]," km/h"))
        d.metric("Derived humidity",fmt(station.get("humidity_pct")," %",0))
        st.caption(f"Observation: {station['observed_ict'][:16].replace('T',' ')} ICT · airport only, not a measurement at any mapped area.")
    else:
        st.info("No airport observation is currently available. No model value is substituted for it.")
    history=snapshot.get("station_history",[]);mirror=snapshot.get("iem_history",[])
    st.caption(status_line("Iowa Environmental Mesonet · VVTS observation archive",snapshot["sources"].get("iem",{})))
    st.caption(f"Last 24 h: {len(history)} NOAA reports · {len(mirror)} IEM reports. Both report the same station, not two independent sensors. Humidity is derived from temperature and dew point.")
    if history or mirror:
        if st.checkbox("Show the last 24 hours",key="airport_chart"):
            fig=go.Figure()
            for name,rows,color in (("NOAA",history,TEAL),("IEM archive",mirror,AMBER)):
                rows=list(reversed(rows))
                if rows:fig.add_trace(go.Scatter(x=[r["observed_ict"] for r in rows],y=[r["temperature_c"] for r in rows],mode="lines+markers",name=name,line=dict(color=color),connectgaps=False))
            fig.update_layout(height=290,paper_bgcolor=CHART,plot_bgcolor=CHART,font_color=TEXT,yaxis_title="Observed °C",margin=dict(l=10,r=10,t=15,b=10))
            st.plotly_chart(fig,width="stretch",key="station_history_chart")
            st.markdown("[IEM station metadata](https://mesonet.agron.iastate.edu/sites/site.php?network=VN__ASOS&station=VVTS)")


def plot_history(rows,annual):
    if not rows:
        st.info("No validated history is available; try again later.")
        return
    fig=go.Figure()
    for period,dash in (("historical model","solid"),("forecast","dot")):
        data=[r for r in rows if r["period"]==period]
        if not data:continue
        for field,label,color in (("temperature_2m_max","Daily high",AMBER),("temperature_2m_min","Daily low",BLUE),("temperature_2m_mean","Daily mean",TEAL)):
            fig.add_trace(go.Scatter(x=[r["date"] for r in data],y=[r.get(field) for r in data],mode="lines",name=f"{label} · {period}",
                         line=dict(color=color,dash=dash,width=2),connectgaps=False))
    fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=330,
                      margin=dict(l=15,r=15,t=15,b=50),yaxis_title="Temperature (°C)",legend=dict(orientation="h",y=-.22),hovermode="x unified")
    st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
    fig2=go.Figure()
    for period,color in (("historical model",BLUE),("forecast",AMBER)):
        data=[r for r in rows if r["period"]==period]
        if data:fig2.add_trace(go.Bar(x=[r["date"] for r in data],y=[r.get("precipitation_sum") for r in data],name=period,marker_color=color))
    fig2.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=245,
                       margin=dict(l=15,r=15,t=10,b=50),yaxis_title="Rain (mm/day)",legend=dict(orientation="h",y=-.27))
    st.plotly_chart(fig2,width="stretch",config={"displayModeBar":False})

def render_history(key):
    area=AREAS[key]
    st.subheader("Weather history and forecast")
    annual=st.radio("Time range",["Recent 30 days + 7-day outlook","365-day historical model"],horizontal=True,key="city_history")=="365-day historical model"
    with st.spinner("Retrieving daily model data…"):
        hist=city_service().history(key,annual)
    st.caption(status_line("Open-Meteo Historical Weather" if annual else "Open-Meteo daily weather",hist["source"]))
    if hist["source"]["status"] in ("stale","unavailable"):
        st.warning("Historical feed is unavailable or stale; displayed dates and coverage are shown below.")
    summary=summarize_days(hist["rows"])
    a,b,c=st.columns(3)
    a.metric("Mean daily temperature",fmt(summary["mean_c"]," °C"))
    b.metric("Highest daily maximum",fmt(summary["peak_c"]," °C"))
    c.metric("Sum of available daily rain",fmt(summary["rain_mm"]," mm"))
    expected=365 if annual else 30
    st.caption(f"Past-date coverage: {summary['temperature_days']}/{expected} mean-temperature days · {summary['rain_days']}/{expected} rain days. Forecast dates are excluded from the summary. Missing days are not treated as zero.")
    plot_history(hist["rows"],annual)
    if hist["rows"]:
        insights=weather_indicators(hist["rows"])
        st.subheader("Weather patterns")
        a,b,c=st.columns(3)
        a.metric("Days with high ≥ 35 °C",str(insights["heat_days"]) if insights["heat_days"] is not None else "—")
        b.metric("Days with rain ≥ 1 mm",str(insights["rain_days"]) if insights["rain_days"] is not None else "—")
        c.metric("Last 7 vs prior 7 · mean",fmt(insights["seven_day_change_c"]," °C"))
        st.caption(f"Threshold counts use {insights['high_days']} valid daily maxima and {insights['valid_rain_days']} valid rainfall days. Thresholds are descriptive, not safety ratings; the seven-day change requires 14 consecutive valid daily means.")
        if annual:
            st.subheader("Monthly history")
            monthly=monthly_weather(hist["rows"])
            fig=go.Figure(go.Bar(x=[r["month"] for r in monthly],y=[r["rain_mm"] for r in monthly],name="Available rain total",
                      customdata=[r["rain_days"] for r in monthly],hovertemplate="%{x}<br>%{y:.1f} mm · %{customdata} valid days<extra></extra>",marker_color=BLUE))
            fig.add_trace(go.Scatter(x=[r["month"] for r in monthly],y=[r["mean_c"] for r in monthly],yaxis="y2",name="Daily mean temperature",
                      customdata=[r["temp_days"] for r in monthly],hovertemplate="%{x}<br>%{y:.1f} °C · %{customdata} valid days<extra></extra>",line=dict(color=AMBER,width=3),mode="lines+markers"))
            fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=310,
                              margin=dict(l=15,r=15,t=10,b=50),yaxis_title="Rain (mm)",yaxis2=dict(title="Mean (°C)",overlaying="y",side="right"),legend=dict(orientation="h",y=-.25))
            st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
            st.caption("First/last calendar months may be partial; hover for valid-day counts. Rain totals are not adjusted for missing dates.")

        export=pd.DataFrame(hist["rows"])
        export["area"]=area[0];export["requested_lat"]=area[2];export["requested_lon"]=area[3]
        export["source"]="Open-Meteo Historical Weather" if annual else "Open-Meteo daily weather"
        export["retrieved_utc"]=hist["source"]["fetched_at_utc"];export["source_status"]=hist["source"]["status"]
        st.download_button("Download daily history and forecast (CSV)",export.to_csv(index=False).encode("utf-8-sig"),
                           f"urban_pulse_{key}_{'annual' if annual else 'recent'}.csv","text/csv",width="stretch")
    return hist

def source_caption(name,src):
    label=status_line(name,src)
    if src["status"] in ("stale","unavailable"):st.warning(label)
    else:st.caption(label)

def render_weather_crosscheck(row,snapshot,extra):
    source_caption("MET Norway · Locationforecast",extra["met"])
    met=extra["met"]["data"]
    if not met:
        st.info("No MET Norway forecast is available; primary model values are not replaced.")
    else:
        st.caption("Forecast model issued "+met["updated_at_utc"]+" · requested district anchor")
        check=compare_forecast(row,met) if extra["met"]["status"]!="stale" and snapshot["sources"]["weather"]["status"] not in ("stale","unavailable") else None
        if check:
            r=check["row"];c,d,e=st.columns(3)
            c.metric("MET air temperature",fmt(r["air_temperature"]," °C"))
            d.metric("MET relative humidity",fmt(r["relative_humidity"]," %",0))
            e.metric("Open-Meteo − MET",fmt(check["temperature_difference"]," °C"))
            st.caption(f"Paired forecast valid-time gap: {check['minutes']:.0f} minutes · MET valid {r['time_ict'][:16].replace('T',' ')} ICT. Difference is model disagreement, not measurement error.")
            pairs=[("Air temperature (°C)",row.get("temperature_2m"),r.get("air_temperature")),
                   ("Relative humidity (%)",row.get("relative_humidity_2m"),r.get("relative_humidity")),
                   ("Wind at 10 m (km/h)",row.get("wind_speed_10m"),r.get("wind_kmh"))]
            st.dataframe(pd.DataFrame([{"Variable":name,"Open-Meteo":a,"MET Norway":b,"Difference":round(a-b,2) if a is not None and b is not None else None}
                for name,a,b in pairs]),hide_index=True,width="stretch")

        else:st.info("No sufficiently time-aligned, non-stale forecast pair for the comparison.")
        now=aware_time(met["rows"][0]["time_utc"])
        current=aware_time(snapshot["sources"]["weather"].get("fetched_at_utc")) or now
        horizon=[r for r in met["rows"] if current<=aware_time(r["time_utc"])<=current+timedelta(hours=24)]
        if horizon:
            fig=go.Figure(go.Scatter(x=[r["time_ict"] for r in horizon],y=[r["air_temperature"] for r in horizon],
                      mode="lines+markers",name="MET temperature",line=dict(color=TEAL,width=3),connectgaps=False))
            fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),
                              height=250,margin=dict(l=15,r=15,t=10,b=38),yaxis_title="Temperature (°C)",showlegend=False)
            st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
            st.caption("MET forecast valid times over the next 24 hours; no interpolation between missing values.")
            rain=[r for r in horizon if r["precip_1h_mm"] is not None]
            if rain:
                fig=go.Figure(go.Bar(x=[r["time_ict"] for r in rain],y=[r["precip_1h_mm"] for r in rain],marker_color=BLUE))
                fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=210,
                                  margin=dict(l=15,r=15,t=10,b=35),yaxis_title="Next-hour rain (mm)")
                st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
                st.caption("Forward one-hour MET precipitation totals only; unavailable 1-hour intervals are omitted.")

    station_context(snapshot)

def render_climate(extra,key):
    st.subheader("Solar and regional climate")
    source_caption("NASA POWER · Regional reference",extra["nasa"])
    nasa=extra["nasa"]["data"]
    if nasa:
        rows=nasa["rows"];report=summarize_nasa(rows)
        a,b,c=st.columns(3)
        a.metric("Mean daily solar exposure",fmt(report["ALLSKY_SFC_SW_DWN"]["mean"]," kWh/m²"))
        b.metric("Mean daily temperature",fmt(report["T2M"]["mean"]," °C"))
        c.metric("Available rainfall total",fmt(report["PRECTOTCORR"]["sum"]," mm"))
        st.caption(f"{rows[0]['date_utc']} to {rows[-1]['date_utc']} UTC · valid solar {report['ALLSKY_SFC_SW_DWN']['valid_days']}/{len(rows)}, temperature {report['T2M']['valid_days']}/{len(rows)}, rain {report['PRECTOTCORR']['valid_days']}/{len(rows)} days. Shared city-region reference at 10.78°N, 106.70°E; not a district measurement or jointly aligned with ICT daily series.")
        grouped=defaultdict(list)
        for r in rows:
            if r["ALLSKY_SFC_SW_DWN"] is not None:grouped[r["date_utc"][:7]].append(r["ALLSKY_SFC_SW_DWN"])
        months=sorted(grouped)
        if months:
            fig=go.Figure(go.Bar(x=months,y=[sum(grouped[m])/len(grouped[m]) for m in months],marker_color=AMBER,
                         customdata=[len(grouped[m]) for m in months],hovertemplate="%{x}<br>%{y:.2f} kWh/m²/day · %{customdata} valid days<extra></extra>"))
            fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=280,
                              margin=dict(l=15,r=15,t=12,b=45),yaxis_title="Daily solar exposure (kWh/m²)")
            st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
            st.caption("Monthly means use available days only; first and last months may be partial.")
    else:st.info("Regional solar history unavailable.")
    st.divider()
    st.subheader("Terrain sampling")
    source_caption("SRTM 90 m · OpenTopoData",extra["terrain"])
    samples=extra["terrain"]["data"]["rows"] if extra["terrain"]["data"] else []
    valid=[r["elevation_m"] for r in samples if r["elevation_m"] is not None]
    if valid:
        a,b,c=st.columns(3)
        a.metric("Sample minimum",fmt(min(valid)," m",0))
        b.metric("Sample maximum",fmt(max(valid)," m",0))
        c.metric("Sample span",fmt(max(valid)-min(valid)," m",0))
        fig=go.Figure(go.Bar(x=[f"Point {r['sample']}" for r in samples],y=[r["elevation_m"] for r in samples],marker_color=BLUE))
        fig.update_layout(template="plotly_dark",paper_bgcolor=CHART,plot_bgcolor=CHART,font=dict(color=TEXT),height=230,
                          margin=dict(l=15,r=15,t=12,b=38),yaxis_title="SRTM elevation (m)")
        st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
        st.caption(f"{len(valid)}/5 valid interior samples. SRTM is a coarse elevation surface; these are sample elevations, not full district extrema or surveyed road/floor levels.")
        st.dataframe(pd.DataFrame(samples)[["sample","lat","lon","elevation_m"]],hide_index=True,width="stretch")
    else:st.info("No validated elevation samples available.")
    st.warning("Elevation differences and rainfall are not flood-depth predictions. Drainage, ground survey, water level and structural checks are still required.")

def render_area(snapshot,key):
    area=AREAS[key];props=GEOGRAPHY[key]["properties"]
    st.button("← Back to district map",key="city_back",on_click=clear_area)
    st.title(area[0])
    st.caption(f"Historical district · {props['area_km2']:.1f} km² approximate polygon area · {area[4]}")
    row=next(r for r in snapshot["areas"] if r["area"]==key)
    source_caption("Open-Meteo weather",snapshot["sources"]["weather"])
    source_caption("CAMS air quality",snapshot["sources"]["air"])
    a,b,c,d=st.columns(4)
    a.metric("Air temperature",fmt(row["temperature_2m"]," °C"))
    b.metric("Apparent temperature",fmt(row["apparent_temperature"]," °C"))
    c.metric("Humidity",fmt(row["relative_humidity_2m"]," %",0))
    d.metric("PM2.5",fmt(row["pm2_5"]," µg/m³"))
    st.caption(f"Weather model time: {row['weather_time'] or 'unavailable'} ICT · Air-quality model time: {row['air_time'] or 'unavailable'} ICT")
    for source in ("weather","air"):
        age=row.get(source+"_valid_age_seconds")
        if age is not None and (age>7200 or age < -3600):st.warning(f"{source.title()} model validity differs substantially from current time. Treat these values as time-stamped estimates.")
    st.button("Ask about "+area[0],key="city_assistant",on_click=open_assistant,args=(key,))
    with st.expander("About this district"):
        st.write(area[5])
        st.markdown(f"[Local background reference]({area[6]})")
        st.write("**My research question**")
        st.write(area[7])
    view=st.radio("District details",["Current conditions","History & outlook","Climate & terrain"],horizontal=True,key="district_view")
    if view=="Current conditions":
        st.write("**Modelled weather:** "+weather_label(row.get("weather_code"))+".")
        a,b,c,d=st.columns(4)
        a.metric("Wind",fmt(row["wind_speed_10m"]," km/h"))
        b.metric("PM10",fmt(row["pm10"]," µg/m³"))
        c.metric("US AQI · model",fmt(row["us_aqi"],"",0))
        d.metric("Apparent − air",fmt(row["heat_gap"]," °C"))
        a,b,c,d=st.columns(4)
        a.metric("Cloud cover",fmt(row.get("cloud_cover")," %",0))
        b.metric("Dew point",fmt(row.get("dew_point_2m")," °C"))
        c.metric("Surface pressure",fmt(row.get("surface_pressure")," hPa"))
        d.metric("Rain in model interval",fmt(row.get("precipitation")," mm"))
        interval=row.get("weather_interval_seconds")
        st.caption(f"Precipitation interval: {interval/60:.0f} minutes preceding the model valid time." if interval else "Precipitation interval metadata unavailable; do not interpret as an hourly total.")
        if row["heat_gap"] is not None:
            gap=row["heat_gap"]
            comparison=f"{abs(gap):.1f} °C {'higher' if gap>0 else 'lower'} than the air temperature" if gap else "equal to air temperature at displayed precision"
            st.write("The modelled apparent temperature is "+comparison+". This does not measure indoor comfort.")
        if st.checkbox("Compare with MET Norway",key="compare_met"):
            render_weather_crosscheck(row,snapshot,{"met":extra_service().source("met:"+key)})
    elif view=="History & outlook":
        render_history(key)
    else:
        with st.spinner("Loading climate and terrain data…"):
            service=extra_service()
            terrain=service.source("terrain")
            if terrain["data"]:
                samples=[r for r in terrain["data"]["rows"] if r["district"]==key]
                terrain={**terrain,"data":{"rows":samples}}
            extra={"terrain":terrain,"nasa":service.source("nasa")}
        render_climate(extra,key)

def render_city():
    if "city_selected" not in st.session_state:
        key=st.query_params.get("area")
        key=LEGACY_AREAS.get(key,key)
        st.session_state["city_selected"]=key if key in AREAS else None
        if key in AREAS:st.query_params["area"]=key
    @st.fragment(run_every="60s")
    def refresh():
        if st.session_state.get("assistant_pending"):
            st.rerun()
        with st.spinner("Checking public environmental feeds…"):
            snapshot=city_service().current()
        key=st.session_state.get("city_selected")
        if key in AREAS:render_area(snapshot,key)
        else:render_city_map(snapshot)
        st.caption("Weather and air data are checked every five minutes while the app runs. Providers may update less often.")
    refresh()
