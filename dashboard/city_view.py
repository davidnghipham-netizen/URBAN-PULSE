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
import pydeck as pdk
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
        st.session_state["city_selected"]=key
        st.query_params["area"]=key

def open_assistant(key):
    st.session_state["assistant_district"]=key
    st.session_state["assistant_pending"]=True

def clear_area():
    st.session_state["city_selected"]=None
    if "area" in st.query_params: del st.query_params["area"]

def map_selected():
    event=st.session_state.get("city_map",{})
    points=event.get("selection",{}).get("objects",{}).get("districts",[])
    if points: set_area(points[0].get("area"))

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
                     "pm":fmt(r.get("pm2_5")," µg/m³"),"metric":fmt(r.get(field),unit),
                     "time":r.get("weather_time") or "Unavailable","air_time":r.get("air_time") or "Unavailable",
                     "area_km2":props["area_km2"]})
    return rows

@st.cache_data(show_spinner=False)
def local_basemap():
    path=Path(__file__).parent/"assets"/"hcmc_osm.json.gz.b64"
    data=json.loads(gzip.decompress(base64.b64decode(path.read_text("ascii"))))
    return data

def basemap_layers():
    data=local_basemap()
    layers=[]
    for kind,color in (("park",[44,85,67,185]),("water",[41,91,125,230])):
        features=[f for f in data["features"] if f["kind"]==kind]
        layers.append(pdk.Layer("PolygonLayer",features,id="base-"+kind,get_polygon="path",
                                get_fill_color=color,stroked=False,pickable=False))
    for kind,color,width in (("river",[40,88,128,220],100),("canal",[40,88,128,210],24),
                             ("secondary",[65,81,93,200],10),("arterial",[110,126,136,230],16)):
        features=[f for f in data["features"] if f["kind"]==kind]
        layers.append(pdk.Layer("PathLayer",features,id="base-"+kind,get_path="path",
                                get_color=color,get_width=width,width_min_pixels=1,
                                cap_rounded=True,joint_rounded=True,pickable=False))
    return layers

def render_city_map(snapshot):
    st.title("Ho Chi Minh City · District explorer")
    st.caption("Central Ho Chi Minh City · 10 historical district research zones · 2020 boundaries")
    st.markdown('<div class="up-hero"><strong>Saigon, in focus.</strong><span>Select a district to explore modelled weather, historical patterns and local engineering questions.</span></div>',unsafe_allow_html=True)
    weather=snapshot["sources"]["weather"];air=snapshot["sources"]["air"]
    grids={k:{tuple(r[k+"_grid"]) for r in snapshot["areas"] if r[k+"_grid"]} for k in ("weather","air")}
    a,b=st.columns(2)
    for col,name,src in ((a,"Open-Meteo weather",weather),(b,"CAMS air quality",air)):
        with col:source_caption(name,src)
    metrics={"Air temperature":("temperature_2m"," °C",23,36),
             "Apparent temperature":("apparent_temperature"," °C",23,42),
             "PM2.5":("pm2_5"," µg/m³",0,60),
             "Humidity":("relative_humidity_2m"," %",25,100)}
    map_col,side=st.columns([2.4,1],gap="medium")
    with map_col:
        selected=st.radio("Map layer",list(metrics),horizontal=True,key="city_metric")
        metric=metrics[selected];rows=map_rows(snapshot,metric)
        a,b,c=st.columns(3)
        wide=a.toggle("Wider view",key="city_wide",help="Use on small screens.")
        online=b.toggle("Online streets",key="city_online",help="Optional CARTO tiles require a browser network connection.")
        landmarks=c.toggle("Landmarks",key="city_landmarks",help="Context labels only; select the district polygon.")

        polygons=pdk.Layer("PolygonLayer",rows,id="districts",get_polygon="polygon",get_fill_color="color",
                           get_line_color=[138,188,196,235],line_width_min_pixels=1.5,stroked=True,filled=True,
                           pickable=True,auto_highlight=True,highlight_color=[110,225,212,90])
        labels=pdk.Layer("TextLayer",rows,id="labels",get_position="[lon, lat]",get_text="label",get_size=12,
                         get_color=[246,250,252],character_set="'auto'",get_text_anchor="'middle'",
                         get_alignment_baseline="'center'",pickable=False,background=True,get_background_color=[24,38,50,230])
        context=[]
        if landmarks:
            points=[{"label":name,"lat":lat,"lon":lon} for name,lat,lon in (
                ("Bến Thành",10.7725,106.6980),("Nguyễn Huệ",10.7744,106.7030),
                ("Hồ Con Rùa",10.7826,106.6959),("Bến Nhà Rồng",10.7686,106.7069),
                ("Chợ Lớn",10.7540,106.6635),("Phan Xích Long",10.7972,106.6861),
                ("Landmark 81",10.7949,106.7218),("Dinh Độc Lập",10.7772,106.6954))]
            context=[pdk.Layer("ScatterplotLayer",points,id="landmark-dots",get_position="[lon,lat]",get_radius=55,
                               radius_min_pixels=3,get_fill_color=[255,195,130,230],pickable=False),
                     pdk.Layer("TextLayer",points,id="landmark-labels",get_position="[lon,lat]",get_text="label",
                               get_size=10,get_color=[255,195,130],get_pixel_offset=[0,12],character_set="'auto'",pickable=False)]
        deck=pdk.Deck(layers=([] if online else basemap_layers())+[polygons,labels]+context,
                      initial_view_state=pdk.ViewState(latitude=10.786,longitude=106.686,zoom=10.5 if wide else 11.5,pitch=0),
                      map_provider="carto" if online else None,map_style=pdk.map_styles.DARK if online else None,tooltip={"text":"{name}\n{area_km2} km² (approx.)\nAir: {temp} · feels: {feels}\nPM2.5: {pm}\nWeather: {time} ICT\nClick to open district profile",
                      "style":{"backgroundColor":"#152b3b","color":"#f4f7fa","fontSize":"13px"}})
        st.pydeck_chart(deck,height=510,key="city_map",on_select=map_selected,selection_mode="single-object",
                       alt="Map of ten historical districts in central HCMC. Select one polygon or use the list.")
        st.caption(f"Layer scale: teal ≤ {metric[2]}{metric[1]} · orange ≥ {metric[3]}{metric[1]} · grey missing. Model estimate at representative coordinate, not a district average.")
        st.caption("Offline streets cover the original central extract; online CARTO street tiles offer wider coverage when available. © OpenStreetMap contributors (ODbL) · © CARTO (online) · 2020 boundaries: geoBoundaries, OCHA ROAP and Government of Viet Nam (CC BY 3.0 IGO). Not current administrative boundaries.")
        st.markdown("[Map attribution](https://www.openstreetmap.org/copyright) · [Boundary dataset](https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM2/)")
    with side:
        st.subheader("District profiles")
        for r in rows:
            st.button(f"{r['label']}  ·  {r['metric']}",key="city_area_"+r["area"],width="stretch",on_click=set_area,args=(r["area"],))
        st.caption("Hover for a preview. Click a district or use this list.")
    a,b,c=st.columns(3)
    a.metric("Districts in study",str(len(AREAS)))
    b.metric("Weather model grids",str(len(grids["weather"])) if grids["weather"] else "—")
    c.metric("Air-quality model grids",str(len(grids["air"])) if grids["air"] else "—")
    st.info("Current data represent one interior model sampling point per historical district. Shared model grids are expected; the colour layer is not a measured district-wide average.")
    station_context(snapshot)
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
        with st.expander("24-hour airport observation history"):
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

def render_evidence(key,row,snapshot,extra,hist):
    st.subheader("Source coverage & provenance")
    sources=[("Open-Meteo weather",snapshot["sources"]["weather"]),("CAMS air",snapshot["sources"]["air"]),
             ("NOAA VVTS",snapshot["sources"]["station"]),("Open-Meteo history",hist["source"]),
             ("MET Norway",extra["met"]),("NASA POWER",extra["nasa"]),("SRTM 90 m",extra["terrain"])]
    st.dataframe(pd.DataFrame([{"Feed":name,"Status":src["status"],"Retrieved UTC":src.get("fetched_at_utc")} for name,src in sources]),hide_index=True,width="stretch")
    st.write(f"Requested anchor: {row['lat']:.4f}° N, {row['lon']:.4f}° E · Weather grid {row['weather_grid'] or 'Unavailable'} · CAMS grid {row['air_grid'] or 'Unavailable'}.")
    st.markdown("- Historical polygon (2020) is a research zone; the district administrative level ceased in July 2025.\n- Source timestamps and units are retained. Forecast, reanalysis, observations and elevation are separate.\n- Shared model cells, incomplete dates and terrain samples cannot establish microclimate or flood safety.")
    for label,src in (("MET forecast",extra["met"]),("NASA regional climate",extra["nasa"]),("Terrain samples",extra["terrain"])):
        if src["data"]:
            export=pd.DataFrame(src["data"]["rows"]);export["retrieved_utc"]=src["fetched_at_utc"];export["source_status"]=src["status"]
            st.download_button("Download "+label+" (CSV)",export.to_csv(index=False).encode("utf-8-sig"),f"urban_pulse_{key}_{label.lower().replace(' ','_')}.csv","text/csv",width="stretch")
    st.markdown("[Open-Meteo](https://open-meteo.com/en/docs) · [CAMS](https://open-meteo.com/en/docs/air-quality-api) · [NOAA](https://aviationweather.gov/data/api/) · [MET Norway](https://api.met.no/weatherapi/locationforecast/2.0/documentation) · [NASA POWER](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) · [SRTM](https://www.opentopodata.org/datasets/srtm/)")

def render_area(snapshot,key):
    area=AREAS[key];props=GEOGRAPHY[key]["properties"]
    st.button("← Back to district map",key="city_back",on_click=clear_area)
    st.title(area[0])
    st.button("Ask weather assistant about this district",key="city_assistant",on_click=open_assistant,args=(key,),type="primary")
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
    st.write("**District context.** "+area[5])
    st.markdown(f"[Local background reference]({area[6]})")
    st.write("**Engineering research question.** "+area[7])
    with st.spinner("Checking complementary public datasets…"):
        extra=extra_service().profile(key)
    now,history,climate,evidence=st.tabs(["Current conditions","History & outlook","Climate & terrain","Data & evidence"])
    with now:
        st.subheader("Current model estimates")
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
        st.subheader("Independent forecast comparison")
        render_weather_crosscheck(row,snapshot,extra)
    with history:
        hist=render_history(key)
    with climate:
        render_climate(extra,key)
    with evidence:
        render_evidence(key,row,snapshot,extra,hist)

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
        st.caption("Dashboard checks cache every 60 s; weather, air and NOAA feeds fetched at most every 5 min per app process; IEM every 15 min. Background polling continues while the app process runs (unless disabled). Provider observation and model timestamps may update less often. Hosting sleep pauses collection.")
        st.markdown("[Weather](https://open-meteo.com/en/docs) · [CAMS air quality](https://open-meteo.com/en/docs/air-quality-api) · [Historical weather](https://open-meteo.com/en/docs/historical-weather-api) · [METAR](https://aviationweather.gov/data/api/)")
    refresh()
