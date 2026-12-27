"""Interactive weather research chat; no key is required for the evidence engine."""
import time
import streamlit as st
from backend.assistant import MAX_QUESTION, SOURCES, LINKS, evidence, structured_answer
from backend.city import AREAS
from backend.assistant_prompts import QUESTION_GROUPS, POPULAR
from dashboard.city_view import city_service,extra_service,fmt,status_line

def show_message(item):
    with st.chat_message(item["role"]):
        if item["role"]=="user":st.text(item["text"])
        else:
            st.markdown(item["text"])
            with st.expander("Sources & data time · Nguồn và thời điểm"):
                for key,src in item["sources"].items():
                    base=key.split(":")[0]
                    st.markdown(f"[{SOURCES[base]}]({LINKS[base]}) · {key} · **{src.get('status','unavailable')}** · {src.get('fetched_at_utc') or '—'} UTC")
                st.caption("Answer prepared at "+item["generated"]+" UTC. Data times refer to this answer.")


def render_assistant():
    st.title("Urban Pulse · Weather assistant")
    st.caption("Hỏi về môi trường đô thị TP.HCM · Ask about local weather in Vietnamese or English")
    st.markdown('<div class="up-hero"><strong>Ask the city.</strong><span>Explore local conditions, historical patterns and the evidence behind each answer.</span></div>',unsafe_allow_html=True)
    left,right=st.columns([2.4,1],gap="large")
    if "assistant_next_district" in st.session_state:st.session_state["assistant_district"]=st.session_state.pop("assistant_next_district")
    if "assistant_district" not in st.session_state:st.session_state["assistant_district"]=st.session_state.get("city_selected") or next(iter(AREAS))
    if st.session_state["assistant_district"] not in AREAS:st.session_state["assistant_district"]=next(iter(AREAS))
    st.session_state["assistant_chat"]=st.session_state.get("assistant_chat",[])[-2:]
    with right:
        st.selectbox("Study district",list(AREAS),format_func=lambda k:AREAS[k][0],key="assistant_district")
        st.caption("Analysis based on current weather feeds and historical data.")
        st.caption("Select a district or name one in your question.")
        if st.button("Clear answer",width="stretch",key="assistant_clear"):
            st.session_state["assistant_chat"]=[];st.rerun()
        st.subheader("Weather at a glance")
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
        st.markdown("**Try a question · Hỏi thử**")
        lang=st.radio("Question language",["Tiếng Việt","English"],horizontal=True,key="assistant_prompt_lang",label_visibility="collapsed")
        index=1 if lang=="Tiếng Việt" else 2
        questions={q[0]:q[index] for _,_,_,group in QUESTION_GROUPS for q in group}
        prompt=None
        a,b=st.columns(2)
        for i,key in enumerate(POPULAR):
            if (a if i%2==0 else b).button(questions[key],key="assistant_suggest_"+str(i),width="stretch"):prompt=questions[key]
        with st.expander("Thêm câu hỏi · More questions ("+str(len(questions))+" questions)"):
            categories={key:f"{vi} / {en}" for key,vi,en,_ in QUESTION_GROUPS}
            category=st.radio("Chủ đề · Topic",list(categories),format_func=categories.get,horizontal=True,key="assistant_prompt_category")
            group=next(group for key,_,_,group in QUESTION_GROUPS if key==category)
            cols=st.columns(2)
            for i,q in enumerate(group):
                if cols[i%2].button(q[index],key="assistant_extra_"+q[0],width="stretch"):prompt=q[index]
        st.caption("Each new question replaces the previous answer.")
        response=st.container()
        question=st.chat_input("Ví dụ: Ngày mai Quận 3 có mưa không?",max_chars=MAX_QUESTION,key="assistant_input")
        question=(question or prompt or "").strip()
        if question:
            if len(question)>MAX_QUESTION:
                with response:
                    for item in st.session_state["assistant_chat"]:show_message(item)
                st.warning("Question is too long.");return
            last=st.session_state.get("assistant_last",0)
            if time.monotonic()-last<2:
                with response:
                    for item in st.session_state["assistant_chat"]:show_message(item)
                st.warning("Please wait two seconds between questions.");return
            st.session_state["assistant_last"]=time.monotonic()
            st.session_state["assistant_chat"]=[]
            e=None;computed=None
            with response:
                show_message({"role":"user","text":question})
            with response, st.spinner("Retrieving and analysing public weather evidence…"):
                try:
                    e=evidence(city_service(),extra_service(),question,st.session_state["assistant_district"])
                    if len(e["districts"])==1:st.session_state["assistant_next_district"]=e["districts"][0]["area"]
                    reply=structured_answer(e);computed=reply
                    mode="Evidence engine · rule-based analysis"
                except (OSError,ValueError,TypeError,KeyError):
                    reply="Chưa lấy được dữ liệu phù hợp lúc này. Bạn thử lại sau ít phút nhé. / Data is temporarily unavailable. Please try again shortly."
                    mode="Unavailable"
            item={"role":"assistant","text":reply,"mode":mode,"sources":{k:v for k,v in e["sources"].items() if k in e.get("answer_sources",[])} if e else {},"generated":e["generated_utc"] if e else "—","computed":computed}
            st.session_state["assistant_chat"]=[{"role":"user","text":question},item]
            st.rerun()
        else:
            with response:
                for item in st.session_state["assistant_chat"]:show_message(item)
