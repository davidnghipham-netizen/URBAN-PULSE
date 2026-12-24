"""Urban Pulse: a compact, data-first Streamlit portfolio application."""
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
from urllib.request import urlopen,Request
import sys

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.analytics import SITES, WEATHER_FIELDS, AIR_FIELDS, HISTORY_WINDOWS, common_hourly_summary, flood_scenario, adaptation_options, daily_series, diurnal_profile, paired_association, period_change, threshold_hours, adaptation_frontier

from backend import __version__
from backend.evidence import quality_report, evidence_bundle, LABELS

ROOT=Path(__file__).resolve().parents[1]
API=os.environ.get("URBAN_PULSE_API")
PAGES=["Overview","Compare areas","Flood & adaptation","Data & methodology","About me"]
COLOURS={"School":"#75ddce","Dense urban":"#f6ba73","Park":"#a9cc89","Residential":"#91aeea"}
FG="#e8edf4"
MUTED="#a7b6c9"
TEAL="#75ddce"
AMBER="#f6ba73"
BLUE="#91aeea"
st.set_page_config(page_title="Urban Pulse",page_icon="🌆",layout="wide",initial_sidebar_state="expanded")

# Small style layer; chart and widget surfaces remain native Streamlit.
st.markdown("""
<style>
.stApp {background:#101923;color:#e8edf4}
[data-testid="stSidebar"] {background:#121d29}
[data-testid="stSidebarContent"] {padding-top:0.85rem}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:0.34rem 0}
.block-container {max-width:1230px;padding-top:2.2rem;padding-bottom:2.4rem}
[data-testid="stMetric"] {background:#182634;border:1px solid #2c4050;border-radius:12px;padding:14px 15px;min-height:110px}
[data-testid="stMetricLabel"] {color:#c5d0de}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;letter-spacing:-0.025em}
h1,h2,h3 {letter-spacing:-0.035em}
[data-testid="stCaptionContainer"] {color:#a7b6c9}
[data-testid="stPlotlyChart"] {border:1px solid #293c4b;border-radius:12px;overflow:hidden;background:#15212e}
.stDownloadButton button {border-color:#486274}
.about-line {border-left:3px solid #75ddce;padding:8px 0 8px 16px;color:#dbe9ec;font-size:1.04rem;line-height:1.7}
@media(max-width:640px) {.block-container {padding-top:1.1rem;padding-left:1rem;padding-right:1rem}}
</style>
""",unsafe_allow_html=True)

@st.cache_resource(show_spinner=False)
def local_service():
    from backend.service import EnvironmentalService
    from backend.storage import Cache
    return EnvironmentalService(Cache())

def remote_snapshot(days,force=False):
    if API:
        url=API+("/refresh" if force else "/snapshot")+f"?days={days}"
        request=Request(url,method="POST" if force else "GET")
        with urlopen(request,timeout=35) as response:
            return json.load(response)
    return local_service().snapshot(days=days,force=force)

@st.cache_data(ttl=45,show_spinner=False)
def snapshot_data(days):
    return remote_snapshot(days)

@st.cache_data(show_spinner=False)
def archived_snapshot(days):
    """A frozen reference is integrity-checked and never presented as live."""
    from backend.reference import load_reference
    return load_reference(days)


@st.cache_data(ttl=120,show_spinner=False)
def audit_data():
    if API:
        with urlopen(API+"/legacy",timeout=10) as response:
            return json.load(response)
    from backend.storage import legacy_audit
    return legacy_audit()

@st.cache_data(ttl=30,show_spinner=False)
def ingestion_data():
    if API:
        with urlopen(API+"/ingestion",timeout=3) as response:
            return json.load(response)
    return local_service().cache.recent_fetches()


def fmt(value, unit="", digits=1):
    return "—" if value is None or pd.isna(value) else f"{value:.{digits}f}{unit}"


def stamp(value):
    if not value:
        return "Unavailable"
    try:
        d=datetime.fromisoformat(value)
        return d.strftime("%d %b · %H:%M")
    except (TypeError,ValueError):
        return str(value)


def source_text(source):
    status=source.get("status","unavailable")
    age=source.get("age_seconds")
    labels={"live":"Fetched", "cache":"Cached", "stale":"Stale · saved response", "unavailable":"Unavailable","archive":"Archived reference"}
    info=labels.get(status,status)
    if source.get("fetched_at_utc"):
        info+=f" · {stamp(source['fetched_at_utc'])} UTC"
    if age is not None:
        info+=f" · age {age/60:.1f} min"
    return info


def sources(snap):
    a,b=st.columns(2)
    for c,label,key in ((a,"Weather · Open-Meteo","weather"),(b,"Air quality · CAMS","air")):
        src=snap.get(key,{})
        with c:
            if src.get("status") in ("stale","unavailable"):
                st.warning(f"**{label}**  \n{source_text(src)}")
            else:
                st.caption(f"**{label}** · {source_text(src)}")
    if snap.get("weather",{}).get("status")=="archive":
        st.info(f"Archived research snapshot, {snap.get('history_start')} to {snap.get('history_end')} ICT. These are historical model values, not current conditions.")
    if any(snap.get(k,{}).get("refresh_note") for k in ("weather","air")):
        st.caption("Refresh requested; a recently fetched source remains cached to avoid unnecessary API calls.")
    if snap.get("weather",{}).get("status")=="stale" or snap.get("air",{}).get("status")=="stale":
        st.caption("Stored values may describe an earlier model run. Their timestamps are shown; they are not live observations.")


def get_snapshot(days,archive=False,force=False):
    try:
        if archive:
            return archived_snapshot(days)
        if force:
            snapshot_data.clear()
            with st.spinner("Updating model data…"):
                return remote_snapshot(days,True)
        with st.spinner("Retrieving environmental data…"):
            return snapshot_data(days)
    except Exception:
        if archive:
            st.warning("The archived reference could not be loaded or did not pass its integrity check. No archived results are shown.")
        else:
            st.warning("The data service is unavailable. Select Archived reference for reproducible historical analysis, or use the offline scenario calculator.")
        return {"sites":[],"weather":{"status":"unavailable"},"air":{"status":"unavailable"},"history_days":days,"expected_rows":24*days*len(SITES)}


def chart(fig,height=345,ylab=None,xlab=None,legend_bottom=False):
    fig.update_layout(
        template="plotly_dark",paper_bgcolor="#15212e",plot_bgcolor="#15212e",
        font=dict(family="Arial, sans-serif",size=12,color=FG),height=height,
        margin=dict(l=20,r=20,b=88 if legend_bottom else 30,t=22),hoverlabel=dict(bgcolor="#243646",font_size=12),
        legend=dict(orientation="h",yanchor="top" if legend_bottom else "bottom",y=-0.14 if legend_bottom else 1.005,xanchor="left",x=0),
        xaxis_title=xlab,yaxis_title=ylab,
    )
    fig.update_xaxes(gridcolor="#2b3c4a",zerolinecolor="#455568")
    fig.update_yaxes(gridcolor="#2b3c4a",zerolinecolor="#455568")
    st.plotly_chart(fig,width="stretch",config={"displayModeBar":False,"responsive":True})


def csv_button(label,rows,name):
    if isinstance(rows,pd.DataFrame):
        frame=rows
    else:
        frame=pd.DataFrame(rows)
    if not frame.empty:
        st.download_button(label,frame.to_csv(index=False).encode("utf-8-sig"),name,"text/csv",width="stretch")


def forecast_chart(rows):
    fig=go.Figure()
    for field,label,c in (("temperature_2m","Air temperature",TEAL),("apparent_temperature","Apparent temperature",AMBER)):
        fig.add_trace(go.Scatter(x=[r["time"] for r in rows],y=[r.get(field) for r in rows],
                    mode="lines+markers",name=label,line=dict(color=c,width=2.8),marker=dict(size=4),
                    connectgaps=False,hovertemplate="%{x|%d %b, %H:%M}<br>%{y:.1f} °C<extra>%{fullData.name}</extra>"))
    return fig


def location_plot(sites):
    fig=go.Figure()
    for r in sites:
        label=r["site"]
        fig.add_trace(go.Scatter(x=[r["longitude"]],y=[r["latitude"]],mode="markers+text",
              text=[label],textposition="top center",name=label,
              marker=dict(size=13,color=COLOURS.get(label,TEAL),line=dict(width=2,color="#15212e")),
              hovertemplate="Requested lat %{y:.4f}<br>lon %{x:.4f}<extra>%{fullData.name}</extra>",
              showlegend=False))
    fig.update_xaxes(tickformat=".3f",range=[min(p[1] for p in SITES.values())-.009,max(p[1] for p in SITES.values())+.009])
    fig.update_yaxes(tickformat=".3f",range=[min(p[0] for p in SITES.values())-.004,max(p[0] for p in SITES.values())+.005])
    return fig


def cross_section(scenario):
    # Geometric section with labelled entrance threshold and both floors.
    fig=go.Figure()
    road,water=scenario["road_cm"],scenario["water_cm"]
    floor,newfloor=scenario["floor_cm"],scenario["proposed_floor_cm"]
    old,new=scenario["existing"]["threshold_cm"],scenario["proposed"]["threshold_cm"]
    low=min(0,road,floor,newfloor)-25
    high=max(0,water,old,new,road,newfloor)+30
    for x0,x1,y,c in ((0,2.7,road,"#667b8e"),(3.2,7,floor,"#a59277")):
        fig.add_shape(type="rect",x0=x0,x1=x1,y0=low,y1=y,line=dict(width=0),fillcolor=c,opacity=.2,layer="below")
    if scenario["assumed_ponding"]:
        fig.add_shape(type="rect",x0=0,x1=2.7,y0=road,y1=water,line=dict(width=0),fillcolor="#507ed9",opacity=.28,layer="below")
        fig.add_trace(go.Scatter(x=[0,3.2],y=[water,water],mode="lines",name="Assumed water surface",
                     line=dict(color=BLUE,width=3),hovertemplate="%{y:.0f} cm<extra>Water level</extra>"))
    fig.add_trace(go.Scatter(x=[0,2.7],y=[road,road],mode="lines",name="Raised road",
                 line=dict(color="#b8c4d3",width=5),hovertemplate="%{y:.0f} cm<extra>Road</extra>"))
    fig.add_trace(go.Scatter(x=[3.2,7],y=[floor,floor],mode="lines",name="Existing floor",
                 line=dict(color=AMBER,width=4),hovertemplate="%{y:.0f} cm<extra>Existing floor</extra>"))
    fig.add_trace(go.Scatter(x=[3.0,7],y=[newfloor,newfloor],mode="lines",name="Proposed floor",
                 line=dict(color=TEAL,width=3,dash="dash"),hovertemplate="%{y:.0f} cm<extra>Proposed floor</extra>"))
    fig.add_trace(go.Scatter(x=[2.9,2.9],y=[floor,old],mode="lines+markers",name="Existing threshold",
                 line=dict(color=AMBER,width=4),marker=dict(size=7),hovertemplate="%{y:.0f} cm<extra>Existing threshold</extra>"))
    fig.add_trace(go.Scatter(x=[3.18,3.18],y=[newfloor,new],mode="lines+markers",name="Proposed threshold",
                 line=dict(color=TEAL,width=5),marker=dict(size=7,symbol="diamond"),hovertemplate="%{y:.0f} cm<extra>Proposed threshold</extra>"))
    fig.add_hline(y=0,line_dash="dot",line_color="#8593a2",annotation_text="Original road datum",annotation_position="bottom right")
    fig.update_xaxes(tickvals=[1.35,3.05,5.3],ticktext=["Street","Doorway","Interior"],range=[-.2,7.3],fixedrange=True,showgrid=False)
    fig.update_yaxes(range=[low,high])
    return fig


def sensitivity_figure(road,floor,sill,raise_floor,barrier,clearance,depth):
    levels=sorted(set(range(0,max(101,(depth//10+2)*10),5))|{depth})
    fig=go.Figure()
    for key,label,c in (("existing","Existing threshold",AMBER),("proposed","Proposed threshold",TEAL)):
        margins=[flood_scenario(road,floor,sill,d,raise_floor,barrier,clearance)[key]["freeboard_cm"] for d in levels]
        fig.add_trace(go.Scatter(x=levels,y=margins,mode="lines",name=label,line=dict(color=c,width=3),
                     hovertemplate="Water depth %{x} cm<br>Margin %{y} cm<extra>%{fullData.name}</extra>"))
    fig.add_hline(y=0,line_dash="dash",line_color="#b0bdcb",annotation_text="Threshold reached")
    fig.add_vline(x=depth,line_dash="dot",line_color=BLUE)
    return fig


st.sidebar.markdown("## Urban Pulse")
st.sidebar.caption(f"Ho Chi Minh City · Portfolio Edition {__version__}")
page=st.sidebar.radio("Explore",PAGES,key="navigation",label_visibility="collapsed")
st.sidebar.divider()
if page in ("Overview","Flood & adaptation"):
    location=st.sidebar.selectbox("Study context",list(SITES),key="selected_context")
else:
    location="School"
archive=False
window_days=7
load_rain=True
auto_refresh=False
if page in ("Compare areas","Data & methodology","Flood & adaptation"):
    window_days=st.sidebar.selectbox("History window",HISTORY_WINDOWS,index=2,format_func=lambda n:f"{n} complete days",key="history_window")
if page in ("Overview","Compare areas","Data & methodology"):
    archive=st.sidebar.radio("Data mode",["Latest model data","Archived reference"],key="dataset_mode")=="Archived reference"
if page=="Flood & adaptation":
    load_rain=st.sidebar.checkbox("Load rainfall context",value=False,key="rain_context")
if page!="About me" and not archive and load_rain:
    auto_refresh=st.sidebar.toggle("Auto-refresh while open",value=True,key="auto_refresh")
    if st.sidebar.button("Fetch latest model data",width="stretch"):
        st.session_state["force_refresh_once"]=True
        snapshot_data.clear()
    st.sidebar.caption("View refresh: 60 s while open. Each source keeps a 15-minute cache; manual retrieval has a 2-minute cooldown.")
st.sidebar.divider()
st.sidebar.caption("A project by Phạm Đình Nghị")
st.sidebar.caption("Model estimates · not on-site measurements")

# The biography is deliberately self-contained, with no network calls.
if page=="About me":
    st.title("Phạm Đình Nghị")
    st.caption("Student developer · Ho Chi Minh City, Vietnam")
    intro,project=st.columns([1.55,1],gap="large")
    with intro:
        st.markdown("### A city seen from its doorways")
        st.write("When I was working on my Green City project, I spent a great deal of time looking at Ho Chi Minh City as lines on a page: roads, pavements, routes that might make getting around a little easier without making the roads any wider. Drawing a street was one thing. I found myself more interested in where the street ended — in those last few steps between a pavement and the entrance of a shop or a home. A line that seemed small on the drawing could become something quite different for the person who had to cross it every day.")
        st.write("I've always enjoyed maths and physics more when I can see what a calculation refers to. I like changing one assumption and watching how the result changes. It is a small thing, but there is something satisfying about being able to explain why a number is what it is, rather than simply accepting it.")
        st.markdown("### Where the project began")
        st.write("Urban Pulse began as a modest Python project about the environment around me. I wanted to understand what lies behind a weather reading: the difference between the temperature of the air and the temperature it feels like, the humidity, the movement of air, and the quality of the air itself. At first the task was mostly technical — getting data into a form I could read, comparing it, and making a dashboard that would let me return to the same questions. Over time, the interesting part became what the data could mean outside the screen.")
        st.write("Growing the project has also meant learning to be less certain about my own results. Two places can return nearly identical environmental values because the model sees them as part of the same grid. A clean line on a graph does not mean that I have measured what happens on a particular street. I wanted Urban Pulse to make those boundaries visible, not hide them behind a confident-looking number.")
        st.markdown("### Why I added a flood module")
        st.write("Later, I read about a resident on Đặng Thùy Trâm Street who had to hold the brake while wheeling his motorbike down into his own home. The road had been raised to reduce flooding. Raising his floor could leave too little headroom; rebuilding the house would be expensive. What stayed with me was the ordinary act of going home, made difficult by a change in the level of the street.")
        st.write("I sketched a few ways an entrance might be altered. The drawings immediately gave me more questions than answers. How high would the threshold need to be under a given water level? What would raising the floor do to the space inside? Could an intervention at the entrance change one problem without creating another? I did not know enough to determine whether any of my sketches would work in a real building. But I could begin with the geometry, one assumption at a time.")
        st.write("That is what the flood page is for. It does not pretend to predict the water on someone’s doorstep. It lets me examine a small part of the problem — the relative levels of a road, a floor and an entrance — and compare what changes when the assumptions change. Even in a simple model, a solution is rarely just a number going in the right direction. A gain in one place may mean giving something up in another.")
    with project:
        with st.container(border=True):
            st.markdown("### My aim")
            st.markdown('<div class="about-line">To use data and practical engineering reasoning to better understand how cities and existing buildings can adapt to changing environmental conditions.</div>',unsafe_allow_html=True)
            st.markdown("**What I want to improve next**")
            st.write("I want to learn to work with better site-specific data, test my assumptions more carefully, and understand what can be changed in an existing building without losing what is already useful about it.")
        with st.container(border=True):
            st.markdown("### From a street to a doorway")
            st.caption("Illustrative cross-section · not measurements from the actual street")
            chart(cross_section(flood_scenario(40,10,10,20,40,20,275)),335,"Elevation (cm)",legend_bottom=True)
            st.caption("A change at street level can alter the relationship between the entrance, the floor and an assumed exterior water surface.")
    st.divider()
    st.markdown("### About the work")
    st.write("Urban Pulse is still a student project. I am most interested in the space between a technical decision and the person who will live with it. I want to understand how buildings that already exist can be adapted, rather than treating replacement as the only answer. The software is one way for me to practice that kind of thinking: to work with evidence, admit what I do not know, and ask a slightly better question the next time.")
    st.write("I would like the project to become something I can keep returning to as my knowledge develops. For now, I am trying to make every part — the source data, the calculations, the charts and the limitations — clear enough that someone else can follow my reasoning. The city isn't just the subject of a dashboard. It is where the questions came from in the first place.")
    st.link_button("View the source on GitHub","https://github.com/davidnghipham-netizen/URBAN-PULSE")
else:
    @st.fragment(run_every="60s" if auto_refresh and not archive and load_rain else None)
    def render_data_page():
        snap=get_snapshot(window_days,archive,st.session_state.pop("force_refresh_once",False)) if load_rain else {"sites":[],"weather":{"status":"unavailable"},"air":{"status":"unavailable"},"history_days":window_days,"expected_rows":24*window_days*len(SITES)}
        sites=snap.get("sites",[])
        row=next((r for r in sites if r["site"]==location),{})
        site_note="The labels are approximate sampling contexts from the original prototype, not surveyed sites. Nearby locations may share model grid cells."
        if page=="Overview":
            st.title("Urban environment")
            if archive: st.caption("Frozen research reference · forecasts are intentionally unavailable")
            st.caption(f"{location} · requested coordinate {SITES[location][0]:.4f}° N, {SITES[location][1]:.4f}° E · Ho Chi Minh City")
            sources(snap)
            st.caption(f"Weather model time: {stamp(row.get('weather_model_time'))} ICT · Air model time: {stamp(row.get('air_model_time'))} ICT")
            a,b,c,d=st.columns(4)
            a.metric("Air temperature",fmt(row.get("temperature_c")," °C"))
            b.metric("Apparent temperature",fmt(row.get("apparent_c")," °C"))
            c.metric("Relative humidity",fmt(row.get("humidity_pct")," %",0))
            d.metric("Wind at 10 m",fmt(row.get("wind_kmh")," km/h"))
            st.subheader("Air quality")
            a,b,c=st.columns(3)
            a.metric("PM2.5",fmt(row.get("pm25_ug_m3")," µg/m³"))
            b.metric("PM10",fmt(row.get("pm10_ug_m3")," µg/m³"))
            c.metric("US AQI (model)",fmt(row.get("us_aqi"),"",0))
            st.caption("Air-quality estimates from Open-Meteo / Copernicus CAMS, not local sensor measurements.")
            with st.expander("Additional environmental variables"):
                a,b,c=st.columns(3)
                a.metric("Dew point",fmt(row.get("dew_point_c")," °C"))
                b.metric("Cloud cover",fmt(row.get("cloud_cover_pct")," %",0))
                c.metric("Solar radiation",fmt(row.get("solar_w_m2")," W/m²",0))
                a,b=st.columns(2)
                a.metric("NO₂",fmt(row.get("no2_ug_m3")," µg/m³"))
                b.metric("Ozone",fmt(row.get("ozone_ug_m3")," µg/m³"))
                st.caption("Radiation is modelled shortwave energy flux; it is not the solar gain of an individual building.")
            main,side=st.columns([1.7,1],gap="large")
            with main:
                st.subheader("Temperature outlook" if not archive else "Archived temperature context")
                rows=row.get("forecast",[])
                if rows and any(r.get("temperature_2m") is not None or r.get("apparent_temperature") is not None for r in rows):
                    chart(forecast_chart(rows),340,"Temperature (°C)")
                    st.caption("Next complete hourly intervals · ICT · third-party weather model")
                else:
                    st.info("Forecasts are not part of the frozen archive." if archive else "No usable future temperature values available.")
            with side:
                st.subheader("Reading the data")
                gap=row.get("heat_gap_c")
                if gap is not None:
                    st.metric("Apparent − air temperature",f"{gap:+.1f} °C")
                    if gap>0:
                        st.write("The modelled apparent temperature is higher than air temperature. This is a useful prompt to examine thermal exposure, humidity and shading.")
                    elif gap<0:
                        st.write("The modelled apparent temperature is lower than air temperature; apparent temperature combines environmental influences and is not a direct measurement of personal comfort.")
                    else:
                        st.write("The two modelled temperature values are equal at displayed precision.")
                else:
                    st.info("Both temperature values are needed to calculate a heat gap.")
                if row.get("wind_kmh") is not None:
                    st.caption(f"The model reports {row['wind_kmh']:.1f} km/h wind at 10 m. Building ventilation still depends on local geometry and airflow.")
            with st.expander("Recent thermal-exposure pattern"):
                h=row.get("history",[])
                level=st.slider("Descriptive apparent-temperature threshold (°C)",min_value=25,max_value=45,value=35)
                count=threshold_hours(h,"apparent_temperature",level)
                st.metric(f"Hours at or above {level} °C",f"{count['above']} / {count['available']}" if count["available"] else "—")
                st.caption("A user-selected descriptive threshold, not a clinical or safety classification. Denominator contains valid modelled hours.")
            st.caption(site_note)

        elif page=="Compare areas":
            st.title("Compare urban environments")
            st.caption("Compare the same variable across four approximate study contexts.")
            sources(snap)
            metrics={
                "Air temperature (°C)":("temperature_c","temperature_2m","weather"),
                "Apparent temperature (°C)":("apparent_c","apparent_temperature","weather"),
                "Apparent − air temperature (°C)":("heat_gap_c","heat_gap_c","weather"),
                "Relative humidity (%)":("humidity_pct","relative_humidity_2m","weather"),
                "Wind (km/h)":("wind_kmh","wind_speed_10m","weather"),
                "PM2.5 (µg/m³)":("pm25_ug_m3","pm2_5","air"),
                "PM10 (µg/m³)":("pm10_ug_m3","pm10","air"),
                "US AQI (model)":("us_aqi","us_aqi","air"),
                "Dew point (°C)":("dew_point_c","dew_point_2m","weather"),
                "Cloud cover (%)":("cloud_cover_pct","cloud_cover","weather"),
                "Solar radiation (W/m²)":("solar_w_m2","shortwave_radiation","weather"),
                "Nitrogen dioxide (µg/m³)":("no2_ug_m3","nitrogen_dioxide","air"),
                "Ozone (µg/m³)":("ozone_ug_m3","ozone","air"),
            }
            selected=st.selectbox("Variable",list(metrics),key="compare_variable")
            current_field,hist_field,source=metrics[selected]
            if sites:
                a,b=st.columns([1.25,1],gap="large")
                with a:
                    st.subheader("Archived model values" if archive else "Current model values")
                    fig=go.Figure(go.Bar(x=[r["site"] for r in sites],y=[r.get(current_field) for r in sites],
                                      marker_color=[COLOURS[r["site"]] for r in sites],showlegend=False,
                                      text=[fmt(r.get(current_field)) for r in sites],textposition="auto",
                                      hovertemplate="%{x}<br>%{y:.1f}<extra></extra>"))
                    if any(r.get(current_field) is not None for r in sites):
                        chart(fig,315,selected)
                    else:
                        st.info("This variable is unavailable.")
                with b:
                    st.subheader("Sampling coordinates")
                    chart(location_plot(sites),315,"Latitude (° N)","Longitude (° E)")
                    st.caption("Coordinate plot, not a street map.")
                model_key=source+"_model_time"
                current_table=pd.DataFrame([{"Context":r["site"],selected:r.get(current_field),
                              "Model time (ICT)":r.get(model_key),"Grid latitude":r[source+"_grid"]["lat"],"Grid longitude":r[source+"_grid"]["lon"]} for r in sites])
                st.dataframe(current_table,hide_index=True,width="stretch")
                grids={(r[source+"_grid"]["lat"],r[source+"_grid"]["lon"]) for r in sites
                       if r[source+"_grid"]["lat"] is not None and r[source+"_grid"]["lon"] is not None}
                if grids and len(grids)<len(sites):
                    st.info(f"{len(grids)} distinct returned model grid coordinate pair(s) for {len(sites)} requested points. Differences between local land uses cannot be inferred from shared grids.")
                st.caption(site_note)
                st.divider()
                st.subheader(f"Historical analysis · {window_days} days")
                if snap.get("history_start"):
                    st.caption(f"{snap['history_start']} to {snap['history_end']} · local time (ICT)")
                stats=pd.DataFrame(common_hourly_summary(sites,hist_field))
                matched=int(stats["Matched hours"].min()) if not stats.empty else 0
                means=stats["Mean (matched)"].dropna()
                a,b,c=st.columns(3)
                a.metric("Shared valid hours",f"{matched} / {24*window_days}")
                b.metric("Matched mean range",f"{min(means):.2f} – {max(means):.2f}" if not means.empty else "—")
                c.metric("Spread of modelled means",fmt(max(means)-min(means),digits=2) if len(means)==len(sites) else "—")
                mode=st.radio("Analysis view",["Hourly trends","Daily summary","Clock-hour profile","Relationships"],horizontal=True,key="analysis_view")
                if mode=="Hourly trends":
                    fig=go.Figure()
                    historical=[]
                    for item in sites:
                        h=pd.DataFrame(item.get("history",[]))
                        if h.empty or hist_field not in h or not h[hist_field].notna().any():continue
                        h=h.set_index(pd.to_datetime(h["time"]))
                        series=h[hist_field].sort_index().asfreq("h")
                        fig.add_trace(go.Scatter(x=series.index,y=series.values,name=item["site"],mode="lines",
                            line=dict(color=COLOURS[item["site"]],width=2),connectgaps=False,
                            hovertemplate="%{x|%d %b, %H:%M}<br>%{y:.2f}<extra>%{fullData.name}</extra>"))
                        historical.extend({"Context":item["site"],"Time (ICT)":r["time"],selected:r.get(hist_field)} for r in item["history"])
                    if fig.data:
                        chart(fig,360,selected)
                        csv_button("Export hourly comparison",historical,"urban_pulse_hourly.csv")
                    else:st.info("No usable history for this variable.")
                elif mode=="Daily summary":
                    aggregation=st.selectbox("Daily statistic",["Mean","Maximum","Minimum"],key="aggregation")
                    daily=daily_series(sites,hist_field,{"Mean":"mean","Maximum":"max","Minimum":"min"}[aggregation])
                    if daily:
                        fig=go.Figure()
                        for name in SITES:
                            values=[r for r in daily if r["site"]==name]
                            fig.add_trace(go.Scatter(x=[r["day"] for r in values],y=[r["value"] for r in values],
                                mode="lines+markers",name=name,line=dict(color=COLOURS[name],width=2),connectgaps=False))
                        chart(fig,355,selected)
                        st.caption("Only complete days containing 24 common valid hours. Solar radiation is assigned to the start day of its preceding-hour interval.")
                        if window_days>=14:
                            changes=[{"Context":name,**v} for name in SITES if (v:=period_change(daily,name))]
                            if changes:
                                st.markdown("**Two successive seven-day windows**")
                                st.dataframe(pd.DataFrame(changes),hide_index=True,width="stretch")
                                st.caption("Descriptive changes in the selected daily statistic, not a long-term trend or causal effect.")
                        csv_button("Export daily summary",daily,"urban_pulse_daily.csv")
                    else:st.info("No complete matched days for this variable.")
                elif mode=="Clock-hour profile":
                    profile=diurnal_profile(sites,hist_field)
                    if profile:
                        fig=go.Figure()
                        for name in SITES:
                            values=[r for r in profile if r["site"]==name]
                            fig.add_trace(go.Scatter(x=[r["hour"] for r in values],y=[r["value"] for r in values],
                                          mode="lines+markers",name=name,line=dict(color=COLOURS[name],width=2),
                                          customdata=[r["count"] for r in values],
                                          hovertemplate="Hour %{x}:00<br>%{y:.2f}<br>%{customdata} matched samples<extra>%{fullData.name}</extra>"))
                        fig.update_xaxes(dtick=3,range=[0,23])
                        chart(fig,350,selected,"Clock hour (ICT)")
                        st.caption("Average at each local clock hour over timestamps shared by all four contexts; hourly sample count is available on hover.")
                        csv_button("Export clock-hour profile",profile,"urban_pulse_clock_hour.csv")
                    else:st.info("No matched hourly observations.")
                else:
                    st.caption("Explore paired hourly model values for a single context, not causal relationships.")
                    context=st.selectbox("Context",list(SITES),key="association_context")
                    candidates={k:v[1] for k,v in metrics.items()}
                    a,b=st.columns(2)
                    with a:xlabel=st.selectbox("Horizontal variable",list(candidates),index=0,key="association_x")
                    with b:ylabel=st.selectbox("Vertical variable",list(candidates),index=10,key="association_y")
                    one=next((r for r in sites if r["site"]==context),{})
                    pairs,r=paired_association(one.get("history",[]),candidates[xlabel],candidates[ylabel])
                    a,b=st.columns(2)
                    a.metric("Paired valid hours",str(len(pairs)))
                    b.metric("Pearson r",fmt(r,digits=3) if xlabel!=ylabel else "Same variable")
                    if pairs and xlabel!=ylabel:
                        fig=go.Figure(go.Scatter(x=[v["x"] for v in pairs],y=[v["y"] for v in pairs],mode="markers",
                            marker=dict(color=TEAL,size=6,opacity=.55),text=[v["time"] for v in pairs],
                            hovertemplate="%{text}<br>x=%{x:.2f}<br>y=%{y:.2f}<extra></extra>"))
                        chart(fig,355,ylabel,xlabel)
                        st.caption("Pearson r requires at least 24 paired finite points and non-constant variables. Time-of-day, weather patterns and model structure may produce associations; correlation does not establish causation.")
                        csv_button("Export paired values",pairs,"urban_pulse_paired.csv")
                    elif xlabel==ylabel:st.info("Choose two different variables.")
                    else:st.info("No paired values for this selection.")
                st.dataframe(stats,hide_index=True,width="stretch")
                st.caption("Matched statistics use values present at every context for the same hourly key; missing entries are never treated as zero. Interpret small differences together with source grid coordinates.")
            else:
                st.info("No environmental snapshot available.")

        elif page=="Flood & adaptation":
            st.title("Flood & building adaptation")
            st.caption("Explore the relationship between a raised street, the entrance of an existing house and an assumed exterior water surface.")
            with st.expander("Rainfall context",expanded=False):
                src=snap.get("weather",{})
                if not load_rain:
                    st.info("Enable Load rainfall context in the sidebar to retrieve modelled rainfall. The scenario calculator otherwise works entirely offline.")
                st.caption(f"Weather · {source_text(src)} · {location} · {stamp(row.get('weather_model_time'))} ICT")
                st.metric("Next 24 complete hourly intervals",fmt(row.get("next_24h_precipitation_mm")," mm",2))
                rain=row.get("forecast",[])
                if rain and any(r.get("precipitation") is not None for r in rain):
                    fig=go.Figure(go.Bar(x=[r["time"] for r in rain],y=[r.get("precipitation") for r in rain],
                        marker_color=BLUE,showlegend=False,hovertemplate="%{x|%d %b, %H:%M}<br>%{y:.2f} mm<extra></extra>"))
                    chart(fig,260,"Precipitation (mm)")
                    st.caption(f"Hourly totals end at the labelled time, from {stamp(rain[0]['time'])} to {stamp(rain[-1]['time'])} ICT. A full total requires all 24 intervals.")
                hist_rain=daily_series([row],"precipitation","sum") if row else []
                if hist_rain:
                    st.markdown("**Historical rainfall · complete daily intervals**")
                    fig=go.Figure(go.Bar(x=[r["day"] for r in hist_rain],y=[r["value"] for r in hist_rain],marker_color=BLUE,showlegend=False))
                    chart(fig,255,"Precipitation (mm/day)")
                    st.caption("Hourly precipitation is a preceding-hour total. Only days with all 24 intervals are summed; the last day may lack its closing midnight interval.")
                st.caption("Rainfall provides environmental context only. It is not converted into flood depth.")
            inputs,result=st.columns([1,1.65],gap="large")
            with inputs:
                st.subheader("Scenario inputs")
                st.caption("All elevations are relative to the original road surface (0 cm). Defaults are illustrative, not surveyed measurements.")
                with st.container(border=True):
                    road=st.number_input("Road raise (cm)",0,150,40,step=5)
                    floor=st.number_input("Existing floor elevation (cm)",-150,200,10,step=5)
                    sill=st.number_input("Door sill above floor (cm)",0,100,10,step=5)
                    depth=st.number_input("Assumed water depth above road (cm)",0,200,20,step=5)
                with st.container(border=True):
                    st.markdown("**Possible adaptation**")
                    clearance=st.number_input("Existing clear ceiling height (cm)",160,500,275,step=5)
                    raise_floor=st.number_input("Proposed floor raise (cm)",0,150,40,step=5)
                    barrier=st.number_input("Additional entrance barrier (cm)",0,100,20,step=5)
            scenario=flood_scenario(road,floor,sill,depth,raise_floor,barrier,clearance)
            old,new=scenario["existing"],scenario["proposed"]
            with result:
                st.subheader("Entrance cross-section")
                a,b,c=st.columns(3)
                a.metric("Road − floor",fmt(scenario["road_above_floor_cm"]," cm",0))
                b.metric("Existing margin",fmt(old["freeboard_cm"]," cm",0))
                c.metric("Proposed margin",fmt(new["freeboard_cm"]," cm",0),f"{new['freeboard_cm']-old['freeboard_cm']:+.0f} cm",delta_color="off")
                chart(cross_section(scenario),380,"Relative elevation (cm)",legend_bottom=True)
                if depth==0:
                    st.info("No standing water is assumed. Margins are relative to the raised road datum, not a prediction of water entering the home.")
                else:
                    st.write(f"At the assumed water depth, the water surface is **{old['status'].lower()}** for the existing entrance: {old['freeboard_cm']:+.0f} cm margin. The proposed margin is **{new['freeboard_cm']:+.0f} cm**.")
                st.caption("A positive margin means threshold above the assumed water surface; a negative margin means water above the threshold.")
            st.divider()
            st.subheader("Compare adaptation options")
            table=pd.DataFrame(adaptation_options(road,floor,sill,depth,raise_floor,barrier,clearance))
            st.dataframe(table,hide_index=True,width="stretch")
            st.caption(f"Raising the floor by {raise_floor} cm reduces the hypothetical clear ceiling height from {clearance} to {scenario['remaining_clearance_cm']} cm. An entrance barrier is a separate geometric assumption, not a design recommendation.")
            st.subheader("Sensitivity to assumed water depth")
            chart(sensitivity_figure(road,floor,sill,raise_floor,barrier,clearance,depth),315,"Threshold margin (cm)","Assumed depth above road (cm)")
            st.caption("The line at zero is the point where the assumed exterior water surface reaches the threshold.")
            st.subheader("Entrance geometry trade-off")
            st.caption("Explore how an assumed margin competes with retained ceiling height. The constraints are hypothetical inputs, not building-code requirements.")
            a,b,c=st.columns(3)
            target=a.number_input("Assumed target margin (cm)",0,100,0,step=5,key="frontier_margin")
            min_clearance=b.number_input("Assumed minimum clearance (cm)",100,500,220,step=5,key="frontier_clearance")
            max_barrier=c.number_input("Assumed barrier limit (cm)",0,150,100,step=5,key="frontier_barrier")
            tradeoff=adaptation_frontier(road,floor,sill,depth,clearance,min_clearance,target,150,max_barrier)
            fig=go.Figure()
            fig.add_trace(go.Scatter(x=[r["floor_raise_cm"] for r in tradeoff],
                y=[r["minimum_additional_barrier_cm"] for r in tradeoff],mode="lines",
                line=dict(color=BLUE,width=3),name="Required additional barrier"))
            matching=[r for r in tradeoff if r["both_geometric_constraints_met"]]
            if matching:
                fig.add_trace(go.Scatter(x=[r["floor_raise_cm"] for r in matching],
                    y=[r["minimum_additional_barrier_cm"] for r in matching],mode="markers",
                    marker=dict(color=TEAL,size=7),name="Meets selected geometric assumptions",
                    customdata=[r["remaining_clearance_cm"] for r in matching],
                    hovertemplate="Floor raise %{x} cm<br>Barrier %{y} cm<br>Retained clearance %{customdata} cm<extra></extra>"))
            fig.add_hline(y=max_barrier,line_dash="dash",line_color=AMBER,annotation_text="Assumed barrier limit")
            max_clearance_rise=clearance-min_clearance
            if 0<=max_clearance_rise<=150:
                fig.add_vline(x=max_clearance_rise,line_dash="dot",line_color=AMBER,annotation_text="Assumed clearance limit")
            chart(fig,330,"Required additional barrier (cm)","Hypothetical floor raise (cm)",legend_bottom=True)
            if not matching:
                st.info("None of the sampled combinations meets both selected geometric assumptions. Change assumptions to explore the trade-off.")
            else:
                st.caption(f"{len(matching)} of {len(tradeoff)} sampled combinations meet the stated geometric assumptions. This does not establish structural, hydraulic or accessibility feasibility.")
            if depth==0:
                st.caption("No standing water is assumed; the target is relative to the raised-road datum.")
            with st.expander("Trade-off calculation table"):
                st.dataframe(pd.DataFrame(tradeoff),hide_index=True,width="stretch")
                csv_button("Export geometry trade-off",[{**r,"road_raise_cm":road,"existing_floor_cm":floor,
                    "sill_cm":sill,"assumed_water_depth_cm":depth,"original_clearance_cm":clearance,
                    "assumed_target_margin_cm":target,"assumed_minimum_clearance_cm":min_clearance,
                    "assumed_maximum_barrier_cm":max_barrier} for r in tradeoff],"urban_pulse_geometry_tradeoff.csv")
            csv_button("Export scenario",[{
                "road_raise_cm":road,"existing_floor_cm":floor,"sill_cm":sill,"assumed_depth_cm":depth,
                "original_clearance_cm":clearance,"proposed_floor_raise_cm":raise_floor,"barrier_cm":barrier,
                "existing_margin_cm":old["freeboard_cm"],"proposed_margin_cm":new["freeboard_cm"],
                "remaining_clearance_cm":scenario["remaining_clearance_cm"],"existing_status":old["status"],"proposed_status":new["status"]
            }],"urban_pulse_flood_scenario.csv")
            st.caption("Geometric what-if calculation only. No estimates of indoor flood depth, drainage capacity, structural feasibility, accessibility or safety.")

        elif page=="Data & methodology":
            st.title("Data & methodology")
            st.caption("Inspect coverage, source provenance and how the software processes environmental data.")
            sources(snap)
            historical=[]
            current=[]
            for item in sites:
                meta={"site":item["site"],"latitude":item["latitude"],"longitude":item["longitude"],
                      "weather_retrieved_utc":snap["weather"].get("fetched_at_utc"),
                      "air_retrieved_utc":snap["air"].get("fetched_at_utc"),
                      "weather_status":snap["weather"].get("status"),"air_status":snap["air"].get("status"),
                      "weather_source":"Open-Meteo forecast model","air_source":"Open-Meteo / CAMS",
                      "weather_grid_lat":item["weather_grid"]["lat"],"weather_grid_lon":item["weather_grid"]["lon"],
                      "air_grid_lat":item["air_grid"]["lat"],"air_grid_lon":item["air_grid"]["lon"]}
                current.append({**meta,**{k:v for k,v in item.items() if k not in ("forecast","history","weather_grid","air_grid")}})
                historical.extend({**meta,**h} for h in item.get("history",[]))
            report=quality_report(snap)
            expected=report["expected_rows"]
            a,b,c=st.columns(3)
            a.metric("Rows with model values",f"{report['rows_with_numeric_data']:,} / {expected:,}")
            b.metric("Distinct time-location keys",f"{report['unique_valid_keys']:,} / {expected:,}")
            c.metric("Missing time-location keys",f"{report['missing_keys']:,}")
            st.caption("A complete key is not proof that all variables are valid or that the model is accurate.")
            if report["excluded_rows"]:
                st.warning("Invalid, duplicate or out-of-window rows were excluded from the evidence export.")
                st.json(report["excluded_rows"])
            st.subheader("Coverage by context and variable")
            matrix=pd.DataFrame(report["coverage"])
            matrix["variable_label"]=matrix["variable"].map(LABELS)
            heat=matrix.pivot(index="variable_label",columns="context",values="coverage_pct").reindex(index=list(LABELS.values()),columns=list(SITES))
            values=heat.to_numpy()
            fig=go.Figure(go.Heatmap(z=values,x=list(heat.columns),y=list(heat.index),
                zmin=0,zmax=100,colorscale=[[0,"#273747"],[.55,"#46717b"],[1,"#75ddce"]],
                colorbar=dict(title="Valid %",ticksuffix="%"),
                customdata=matrix.pivot(index="variable_label",columns="context",values="valid_hours").reindex(index=heat.index,columns=heat.columns).to_numpy(),
                hovertemplate="%{y} · %{x}<br>%{z:.1f}% valid<br>%{customdata} hourly values<extra></extra>"))
            fig.update_yaxes(autorange="reversed")
            chart(fig,470)
            st.caption("Each cell counts unique, valid, in-window hours against the full selected history window.")
            with st.expander("Exact coverage and matched-hour counts"):
                st.dataframe(matrix[["context","variable_label","valid_hours","expected_hours","coverage_pct","matched_hours_all_contexts"]],hide_index=True,width="stretch")
            st.subheader("Returned model-grid coordinates")
            for source,label in (("weather","Weather"),("air","Air quality")):
                grids=report["returned_grids"][source]
                st.markdown(f"**{label}: {grids['distinct_coordinates']} distinct coordinate pairs across {grids['known_contexts']} known contexts**")
                if grids["groups"]:
                    st.dataframe(pd.DataFrame([{**g,"contexts":", ".join(g["contexts"])} for g in grids["groups"]]),hide_index=True,width="stretch")
                if grids["known_contexts"]<len(SITES):
                    st.caption("One or more returned grid coordinates are unavailable.")
                if grids["distinct_coordinates"]<grids["known_contexts"]:
                    st.info("Several requested contexts share returned coordinates. These values cannot resolve street-level differences.")
            st.caption("Distinct returned coordinate pairs do not prove independent observations or street-level accuracy.")
            st.subheader("Reproducible research export")
            st.write("Download the normalized public model values, per-context coverage, quality report and SHA-256 manifest together. The ZIP excludes the private legacy database, cache files, logs and credentials.")
            if report["unique_valid_keys"]:
                st.download_button("Download research evidence (ZIP)",evidence_bundle(snap),
                    "urban_pulse_evidence.zip","application/zip",width="stretch",key="evidence_zip")
            else:
                st.info("Select an available dataset to export research evidence.")
            st.caption(f"Service processing time: {fmt(snap.get('processing_ms'),' ms',2)}. This does not measure browser-render latency.")
            a,b=st.columns(2)
            with a: csv_button("Export current snapshot",current,"urban_pulse_current.csv")
            with b: csv_button("Export recent history",historical,"urban_pulse_history.csv")
            reference=ROOT/"data"/"reference_history.csv"
            if reference.is_file():
                with st.expander("Archived research snapshot"):
                    st.caption("A fixed 30-day model dataset retrieved on 22 December 2026 for reproducibility, not current weather or on-site measurements. Select Archived reference in the sidebar to analyze it offline.")
                    st.download_button("Download archived hourly CSV",reference.read_bytes(),"urban_pulse_reference_history.csv","text/csv",width="stretch")
                    ref_report=ROOT/"docs"/"REFERENCE_VALIDATION.md"
                    if ref_report.is_file():
                        st.markdown(ref_report.read_text(encoding="utf-8"))
            st.divider()
            st.subheader("Sources and assumptions")
            st.markdown("- [Weather forecast model — Open-Meteo](https://open-meteo.com/en/docs)\n- [Air quality forecasts — Open-Meteo / Copernicus CAMS](https://open-meteo.com/en/docs/air-quality-api)")
            st.write("The weather and air-quality values are public model estimates. The global CAMS atmospheric model grid is approximately 45 km, so neighbouring contexts may share air-quality values. The timestamps use ICT (UTC+7).")
            st.write("The service requests each source in a batch, preserves missing values as null and caches valid source responses in SQLite for 15 minutes. Historical comparisons use matched time keys, complete-day aggregation and descriptive paired association; rainfall is never used to calculate water depth.")
            if not archive:
                with st.expander("Recent successful source retrievals"):
                    try:
                        receipts=ingestion_data()
                        if receipts:
                            st.dataframe(pd.DataFrame(receipts),hide_index=True,width="stretch")
                            st.caption("UTC receipt times, number of locations and returned hourly timestamps (including forecast), plus the payload SHA-256. Cached reads do not create new receipts.")
                        else:
                            st.caption("No recorded successful retrievals yet.")
                    except Exception:
                        st.caption("Retrieval log not available.")
                with st.expander("Original prototype data (local audit only)"):
                    try:
                        audit=audit_data()
                    except Exception:
                        audit={"available":False,"note":"Local audit unavailable."}
                    if audit.get("available"):
                        a,b,c=st.columns(3)
                        a.metric("Legacy records",audit["count"])
                        b.metric("Duplicate keys",audit["duplicate_device_timestamp"])
                        c.metric("Missing / range flags",audit["out_of_range_or_missing"])
                        st.caption(f"SQLite quick check: {audit['integrity']} · audit {audit['audit_ms']:.2f} ms")
                        st.dataframe(pd.DataFrame(audit["groups"]),hide_index=True,width="stretch")
                    st.caption(audit.get("note",""))
            report=ROOT/"docs"/"VALIDATION.md"
            if report.is_file():
                with st.expander("Historical 3.3 release validation report"):
                    st.markdown(report.read_text(encoding="utf-8"))
            st.caption(site_note)

    render_data_page()

st.divider()
st.caption(f"Urban Pulse · Phạm Đình Nghị · Student engineering project · v{__version__}")
