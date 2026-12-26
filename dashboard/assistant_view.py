"""Interactive weather research chat; no key is required for the evidence engine."""
import time
import streamlit as st
from backend.assistant import MAX_QUESTION, SOURCES, LINKS, evidence, structured_answer
from backend.city import AREAS
from dashboard.city_view import city_service,extra_service,fmt,status_line

def show_message(item):
    with st.chat_message(item["role"]):
        if item["role"]=="user":st.text(item["text"])
        else:
            st.markdown(item["text"])
            st.caption(item["mode"])
            with st.expander("Evidence sources · nguồn và thời điểm"):
                for key,src in item["sources"].items():
                    base=key.split(":")[0]
                    st.markdown(f"[{SOURCES[base]}]({LINKS[base]}) · {key} · **{src.get('status','unavailable')}** · {src.get('fetched_at_utc') or '—'} UTC")
                st.caption("Evidence captured at "+item["generated"]+" UTC. Earlier chat replies do not automatically change.")


def render_assistant():
    st.title("Urban Pulse · Weather assistant")
    st.caption("Hỏi về môi trường đô thị TP.HCM · Ask about local weather in Vietnamese or English")
    st.markdown('<div class="up-hero"><strong>Ask the city.</strong><span>Explore local conditions, historical patterns and the evidence behind each answer.</span></div>',unsafe_allow_html=True)
    left,right=st.columns([2.4,1],gap="large")
    if "assistant_next_district" in st.session_state:st.session_state["assistant_district"]=st.session_state.pop("assistant_next_district")
    if "assistant_district" not in st.session_state:st.session_state["assistant_district"]=st.session_state.get("city_selected") or next(iter(AREAS))
    if st.session_state["assistant_district"] not in AREAS:st.session_state["assistant_district"]=next(iter(AREAS))
    if "assistant_chat" not in st.session_state:st.session_state["assistant_chat"]=[]
    with right:
        st.selectbox("Study district",list(AREAS),format_func=lambda k:AREAS[k][0],key="assistant_district")
        st.success("Evidence mode · Python analysis · no API key required")
        st.caption("Answers use validated public data and reproducible calculations. This public edition does not call a generative AI provider. Ask about weather, history, forecasts, terrain or source evidence.")
        if st.button("Clear conversation",width="stretch",key="assistant_clear"):
            st.session_state["assistant_chat"]=[];st.rerun()
        st.subheader("Live data context")
        @st.fragment(run_every="60s")
        def live_context():
            snap=city_service().current()
            row=next(r for r in snap["areas"] if r["area"]==st.session_state["assistant_district"])
            st.metric("Temperature · model",fmt(row.get("temperature_2m")," °C"))
            st.metric("Humidity · model",fmt(row.get("relative_humidity_2m")," %",0))
            st.caption("Valid "+str(row.get("weather_time") or "—")+" ICT")
            for source in ("weather","air","station","iem"):
                st.caption(status_line(SOURCES[source],snap["sources"][source]))
        live_context()
    with left:
        st.markdown("**Explore a question**")
        a,b=st.columns(2)
        suggestions=[("Điều kiện thời tiết hiện tại",a),("Dự báo mưa 7 ngày",b),("Lịch sử 30 ngày",a),("Quan trắc Tân Sơn Nhất",b)]
        prompt=None
        for i,(q,col) in enumerate(suggestions):
            if col.button(q,key="assistant_suggest_"+str(i),width="stretch"):prompt=q
        for item in st.session_state["assistant_chat"]:show_message(item)
        question=st.chat_input("Hỏi về nhiệt độ, độ ẩm, dự báo, nguồn dữ liệu…",max_chars=MAX_QUESTION,key="assistant_input")
        question=(question or prompt or "").strip()
        if question:
            if len(question)>MAX_QUESTION:st.warning("Question is too long.");return
            last=st.session_state.get("assistant_last",0)
            if time.monotonic()-last<2:st.warning("Please wait two seconds between questions.");return
            st.session_state["assistant_last"]=time.monotonic()
            e=None;computed=None
            with st.spinner("Retrieving and analysing public weather evidence…"):
                try:
                    e=evidence(city_service(),extra_service(),question,st.session_state["assistant_district"])
                    if len(e["districts"])==1:st.session_state["assistant_next_district"]=e["districts"][0]["area"]
                    reply=structured_answer(e);computed=reply
                    mode="Evidence engine · rule-based analysis"
                except (OSError,ValueError,TypeError,KeyError):
                    reply="Weather evidence could not be analysed. Please try again later. No values have been invented."
                    mode="Unavailable"
            item={"role":"assistant","text":reply,"mode":mode,"sources":e["sources"] if e else {},"generated":e["generated_utc"] if e else "—","computed":computed}
            st.session_state["assistant_chat"]=(st.session_state["assistant_chat"]+[{"role":"user","text":question},item])[-20:]
            st.rerun()
