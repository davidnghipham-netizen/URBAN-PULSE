"""Source directory, retrieval status, and methodological provenance."""
import pandas as pd
import streamlit as st
from backend.city import AREAS
from backend.provenance import DETAILS,REFERENCE,audit_sources
from dashboard.city_view import city_service,extra_service

def render_sources():
    st.title("Sources & provenance")
    st.caption("Public APIs, source code, versioned references and retrieval checks")
    st.markdown("**Evidence, not invention.** All weather values come from the listed providers. Python validates and calculates results; AI is restricted to optional interpretation, not data acquisition.")
    district=st.selectbox("MET Norway comparison district",list(AREAS),format_func=lambda k:AREAS[k][0],key="source_district")
    @st.fragment(run_every="60s")
    def live():
        with st.spinner("Checking source cache and provider availability…"):
            rows=audit_sources(city_service(),extra_service(),district)
        good=sum(r["status"] in ("live","cache") for r in rows)
        a,b,c=st.columns(3)
        a.metric("Data endpoints",len(rows));b.metric("Retrieved / cached",good);c.metric("Stale / unavailable",len(rows)-good)
        st.caption("Checks refresh every minute while open; actual requests follow provider-specific cache policies. Retrieved does not guarantee current observations or accuracy. Model times and retrieval times differ.")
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
                st.caption(f"Retrieved UTC: {r['retrieved'] or 'Unavailable'} · Latest data time: {r['data_time'] or 'Unavailable'} · Returned records / location blocks: {r['records']}")
                if r["data_note"]:st.warning(r["data_note"])
                st.caption(limits)
        st.download_button("Download source audit CSV",pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),"urban_pulse_source_audit.csv","text/csv")
    live()
    st.subheader("Maps, records and source code")
    for name,url,desc in REFERENCE:
        st.markdown(f"**[{name}]({url})**")
        st.caption(desc)
    st.subheader("AI and calculation policy")
    st.write("The evidence engine produces the complete computed answer first. Optional AI commentary is capped at 10% of the combined analysis characters (excluding whitespace and Markdown markers from computed text) and cannot replace the computed answer. This is a runtime text limit, not an estimate of AI contribution to the project's development.")
    st.caption("AI output is labelled; API credentials remain server-side. The assistant never creates weather observations, changes source data or issues official alerts.")
