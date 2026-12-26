"""Source directory, retrieval status, and methodological provenance."""
import pandas as pd
import streamlit as st
from backend.city import AREAS
from backend.provenance import DETAILS,REFERENCE,audit_sources
from dashboard.city_view import city_service,extra_service

def render_sources():
    st.title("Sources & provenance")
    st.caption("Public APIs, versioned references and retrieval checks")
    st.markdown("Weather inputs come from the providers below. Python validates the inputs and derives the statistics, including relative humidity from airport temperature and dew point.")
    district=st.selectbox("MET Norway comparison district",list(AREAS),format_func=lambda k:AREAS[k][0],key="source_district")
    @st.fragment(run_every="60s")
    def live():
        with st.spinner("Checking source cache and provider availability…"):
            rows=audit_sources(city_service(),extra_service(),district)
        good=sum(r["status"] in ("live","cache") for r in rows)
        a,b,c=st.columns(3)
        a.metric("Data endpoints",len(rows));b.metric("Retrieved / cached",good);c.metric("Stale / unavailable",len(rows)-good)
        st.caption("The page checks status every minute while open. The nine endpoints include multiple feeds from the same provider and airport station. Cache intervals govern retrieval, not how often the original data change.")
        for r in rows:
            key=r["key"];endpoint,kind,cadence,variables,limits=DETAILS[key]
            with st.container(border=True):
                x,y=st.columns([3,1])
                x.markdown(f"**[{r['name']}]({r['url']})**")
                if r["status"] in ("live","cache"):y.success(r["status"].title())
                else:y.warning(r["status"].title())
                st.caption(f"{kind} · Check interval: {cadence}")
                st.write(variables)
                st.code(endpoint,language=None)
                st.caption(f"Retrieved UTC: {r['retrieved'] or 'Unavailable'} · Data time / model issue: {r['data_time'] or 'Unavailable'} · Returned records / location blocks: {r['records']}")
                if r["data_note"]:st.warning(r["data_note"])
                st.caption(limits)
        st.download_button("Download source audit CSV",pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),"urban_pulse_source_audit.csv","text/csv")
    live()
    st.subheader("Maps and reference records")
    for name,url,desc in REFERENCE:
        if name == "Project code and review history":
            continue
        st.markdown(f"**[{name}]({url})**")
        st.caption(desc)
    st.subheader("Calculation policy")
    st.write("The weather assistant uses Python rules and validated source data. It does not send questions to a generative AI provider. See About me for the author’s account of the development process.")
    st.caption("The assistant never creates weather observations, changes source data or issues official alerts.")
