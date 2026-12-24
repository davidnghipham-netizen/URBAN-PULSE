"""Interactive HCMC map, area profiles and independent observation context."""
import base64
import gzip
import json
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st
from backend.city import AREAS, CityService, summarize_days, weather_indicators, monthly_weather
from dashboard.style import CHART, TEXT, TEAL, AMBER, BLUE

@st.cache_resource(show_spinner=False)
def city_service():
    return CityService()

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

def clear_area():
    st.session_state["city_selected"]=None
    if "area" in st.query_params: del st.query_params["area"]

def map_selected():
    event=st.session_state.get("city_map",{})
    points=event.get("selection",{}).get("objects",{}).get("areas",[])
    if points: set_area(points[0].get("area"))

def marker_color(value,low,high):
    if value is None:return [125,139,153,210]
    fraction=max(0,min(1,(value-low)/(high-low)))
    return [round(36+210*fraction),round(184-87*fraction),round(182-110*fraction),225]

def map_rows(snapshot,metric):
    name,unit,low,high=metric
    rows=[]
    offsets={"turtle-lake":[-20,-15],"palace":[-52,-4],"ben-thanh":[-51,10],"nguyen-hue":[45,-17],"nha-rong":[52,12]}
    for r in snapshot["areas"]:
        rows.append({"area":r["area"],"name":r["name"],"lat":r["lat"],"lon":r["lon"],
                     "district":AREAS[r["area"]][1],"color":marker_color(r.get(name),low,high),
                     "label_offset":offsets.get(r["area"],[0,-19]),
                     "temp":fmt(r.get("temperature_2m")," °C"),"feels":fmt(r.get("apparent_temperature")," °C"),
                     "pm":fmt(r.get("pm2_5")," µg/m³"),"metric":fmt(r.get(name),unit),
                     "time":r.get("weather_time") or "Unavailable","air_time":r.get("air_time") or "Unavailable"})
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
    st.title("Ho Chi Minh City · City explorer")
    st.caption("Eight landmark-centred study areas · historical district names for orientation, not administrative boundaries")
    weather=snapshot["sources"]["weather"];air=snapshot["sources"]["air"]
    columns=st.columns(2)
    for col,name,src in ((columns[0],"Open-Meteo weather",weather),(columns[1],"CAMS air quality",air)):
        with col:
            if src["status"] in ("stale","unavailable"): st.warning(status_line(name,src))
            else: st.caption(status_line(name,src))
    metrics={"Air temperature":("temperature_2m"," °C",23,36),
             "Apparent temperature":("apparent_temperature"," °C",23,42),
             "PM2.5":("pm2_5"," µg/m³",0,60),
             "Humidity":("relative_humidity_2m"," %",25,100)}
    map_col,side=st.columns([2.2,1],gap="medium")
    with map_col:
        selected=st.radio("Map layer",list(metrics),horizontal=True,key="city_metric")
        metric=metrics[selected]
        rows=map_rows(snapshot,metric)
        st.caption("Hover over a marker for weather and air information; click or tap to open that area's analysis. Drag to pan and scroll/pinch to zoom.")
        wide=st.toggle("Wider map view",key="city_wide",help="Show all study points on smaller screens.")
        # Pickable points have a consistent visual size, not an inferred area or risk radius.
        points=pdk.Layer("ScatterplotLayer",rows,id="areas",get_position="[lon, lat]",
                         get_fill_color="color",get_radius=150,radius_min_pixels=10,radius_max_pixels=20,
                         stroked=True,get_line_color=[235,244,251],line_width_min_pixels=2,
                         pickable=True,auto_highlight=True)
        labels=pdk.Layer("TextLayer",rows,id="labels",get_position="[lon, lat]",get_text="name",
                         get_size=12,get_color=[240,245,249],get_pixel_offset="label_offset",character_set="'auto'",
                         get_text_anchor="'middle'",get_alignment_baseline="'bottom'",pickable=False,
                         background=True,get_background_color=[24,38,50,220])
        deck=pdk.Deck(layers=basemap_layers()+[points,labels],initial_view_state=pdk.ViewState(latitude=10.7805,longitude=106.6928,zoom=11.2 if wide else 12.1,pitch=0),
                      map_provider=None,
                      tooltip={"text":"{name}\n{district}\nAir: {temp} · feels: {feels}\nPM2.5: {pm}\nWeather: {time} ICT\nAir model: {air_time} ICT\nClick for area profile",
                               "style":{"backgroundColor":"#152b3b","color":"#f4f7fa","fontSize":"13px"}})
        st.pydeck_chart(deck,height=510,key="city_map",on_select=map_selected,selection_mode="single-object",
                       alt="Map of eight central Ho Chi Minh City study areas. The adjacent area list is an accessible alternative.")
        st.caption(f"Color scale: teal = {metric[2]}{metric[1]} or lower; orange = {metric[3]}{metric[1]} or higher; grey = missing. Display scale only, not a safety classification. Simplified offline basemap: © OpenStreetMap contributors (ODbL), extracted 24 Dec 2026; roads/waterways/parks, not administrative boundaries.")
        st.markdown("[Map data attribution and license](https://www.openstreetmap.org/copyright)")
    with side:
        st.subheader("Explore an area")
        for r in rows:
            st.button(f"{r['name']}  ·  {r['metric']}", key="city_area_"+r["area"],width="stretch",on_click=set_area,args=(r["area"],))
        st.caption("Use the list if your device cannot display the interactive map.")
    weather_grids={tuple(r["weather_grid"]) for r in snapshot["areas"] if r["weather_grid"]}
    air_grids={tuple(r["air_grid"]) for r in snapshot["areas"] if r["air_grid"]}
    c,d=st.columns(2)
    c.metric("Distinct weather grids",str(len(weather_grids)) if weather_grids else "—")
    d.metric("Distinct air-quality grids",str(len(air_grids)) if air_grids else "—")
    st.info("Each point is a requested coordinate, not a local sensor. Identical values can be legitimate when nearby areas share a model grid. No neighbourhood-level ranking is justified solely by these values.")
    station_context(snapshot)
    export=pd.DataFrame(snapshot["areas"])
    for name in ("weather","air"):
        export[name+"_retrieved_utc"]=snapshot["sources"][name]["fetched_at_utc"]
        export[name+"_status"]=snapshot["sources"][name]["status"]
    st.download_button("Download eight-area snapshot (CSV)",export.to_csv(index=False).encode("utf-8-sig"),
                       "urban_pulse_city_current.csv","text/csv",width="stretch")

def station_context(snapshot):
    st.subheader("Independent observation · Tân Sơn Nhất airport")
    station=snapshot.get("station")
    src=snapshot["sources"]["station"]
    st.caption(status_line("NOAA / Aviation Weather Center METAR (VVTS)",src))
    if station:
        if src["status"]=="stale" or station["age_seconds"]>7200:
            st.warning("The displayed airport observation is old or the source check failed.")
        a,b,c=st.columns(3)
        a.metric("Observed air temperature",fmt(station["temperature_c"]," °C"))
        b.metric("Observed dew point",fmt(station["dew_point_c"]," °C"))
        c.metric("Observed wind speed",fmt(station["wind_kmh"]," km/h"))
        st.caption(f"Observation: {station['observed_ict'][:16].replace('T',' ')} ICT · airport only, not a measurement at any mapped area.")
    else:
        st.info("No airport observation is currently available. No model value is substituted for it.")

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

def render_area(snapshot,key):
    area=AREAS[key]
    st.button("← Back to city map",key="city_back",on_click=clear_area)
    st.title(area[0])
    st.caption(f"{area[1]} · {area[3]:.4f}° E, {area[2]:.4f}° N · {area[4]}")
    row=next(r for r in snapshot["areas"] if r["area"]==key)
    for name,src in (("Open-Meteo weather",snapshot["sources"]["weather"]),("CAMS air quality",snapshot["sources"]["air"])):
        if src["status"] in ("unavailable","stale"): st.warning(status_line(name,src))
        else: st.caption(status_line(name,src))
    a,b,c,d=st.columns(4)
    a.metric("Air temperature",fmt(row["temperature_2m"]," °C"))
    b.metric("Apparent temperature",fmt(row["apparent_temperature"]," °C"))
    c.metric("Humidity",fmt(row["relative_humidity_2m"]," %",0))
    d.metric("Wind speed",fmt(row["wind_speed_10m"]," km/h"))
    a,b,c,d=st.columns(4)
    a.metric("PM2.5",fmt(row["pm2_5"]," µg/m³"))
    b.metric("PM10",fmt(row["pm10"]," µg/m³"))
    c.metric("US AQI · model",fmt(row["us_aqi"],"",0))
    d.metric("Heat gap",fmt(row["heat_gap"]," °C"))
    st.caption(f"Weather model time: {row['weather_time'] or 'unavailable'} ICT · Air model time: {row['air_time'] or 'unavailable'} ICT")
    st.write("**Local context.** "+area[5])
    st.markdown(f"[Historical background source]({area[6]})")
    st.write("**Engineering research question.** "+area[7])
    if row["heat_gap"] is not None:
        gap=row["heat_gap"]
        comparison=f"{abs(gap):.1f} °C {'higher' if gap>0 else 'lower'} than its air temperature" if gap else "equal to its air temperature at displayed precision"
        st.write(f"The model's apparent temperature is {comparison}. This is an environmental indicator, not a measurement of comfort inside buildings.")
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
    st.subheader("Limits and provenance")
    st.write(f"Returned weather grid: {row['weather_grid'] or 'Unavailable'} · air-quality grid: {row['air_grid'] or 'Unavailable'} · daily model grid: {hist['grid'] or 'Unavailable'}.")
    st.markdown("- Study points are approximate landmark coordinates, not official ward boundaries or surveyed area averages.\n"
                "- The global CAMS grid is roughly 45 km; this cannot resolve individual streets or buildings.\n"
                "- Daily series are model data. The annual archive ends seven days before today to allow for provider delay.\n"
                "- Rainfall does not measure flood depth. Street levels, drainage and local exposure require field surveys.")
    station_context(snapshot)

def render_city():
    if "city_selected" not in st.session_state:
        key=st.query_params.get("area")
        st.session_state["city_selected"]=key if key in AREAS else None
    @st.fragment(run_every="300s")
    def refresh():
        with st.spinner("Checking public environmental feeds…"):
            snapshot=city_service().current()
        key=st.session_state.get("city_selected")
        if key in AREAS:render_area(snapshot,key)
        else:render_city_map(snapshot)
        st.caption("Sources checked every 5 minutes while this page is open. Shared cache prevents repeated fetches within 5 minutes. Provider model/report times may update less often. History caches: 6 h / 24 h.")
        st.markdown("[Weather](https://open-meteo.com/en/docs) · [CAMS air quality](https://open-meteo.com/en/docs/air-quality-api) · [Historical weather](https://open-meteo.com/en/docs/historical-weather-api) · [METAR](https://aviationweather.gov/data/api/)")
    refresh()
