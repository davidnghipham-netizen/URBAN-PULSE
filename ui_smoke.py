"""Exercise navigation and analysis interactions in actual Streamlit runtime."""
import os
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
os.environ["URBAN_PULSE_RESEARCH"]="1"
app=AppTest.from_file(str(ROOT/"dashboard"/"app.py"),default_timeout=75)
app.session_state["navigation"]="Overview"
app.run()
pages=("Overview","Compare areas","Flood & adaptation","Data & methodology","About me")
def check():
    if len(app.exception):raise RuntimeError(app.exception[0].message)
for page in pages:
    app.sidebar.radio(key="navigation").set_value(page).run()
    check()
    if page=="Overview":
        assert len(app.metric)>=7
        app.sidebar.toggle(key="auto_refresh").set_value(False).run();check()
        if os.environ.get("URBAN_PULSE_API")!="http://127.0.0.1:1":
            app.sidebar.button[0].click().run();check()
        app.sidebar.radio(key="dataset_mode").set_value("Archived reference").run();check()
        assert any(m.label=="Air temperature" and m.value!="—" for m in app.metric)
        app.sidebar.radio(key="dataset_mode").set_value("Latest model data").run();check()
    elif page=="Compare areas":
        app.selectbox(key="compare_variable").set_value("PM2.5 (µg/m³)").run();check()
        if any(r.key=="analysis_view" for r in app.radio):
            for mode in ("Daily summary","Clock-hour profile","Relationships","Hourly trends"):
                app.radio(key="analysis_view").set_value(mode).run();check()
        app.sidebar.selectbox(key="history_window").set_value(14).run();check()
        app.sidebar.radio(key="dataset_mode").set_value("Archived reference").run();check()
        assert any(r.key=="analysis_view" for r in app.radio), "Archive must work without live sources"
        app.radio(key="analysis_view").set_value("Relationships").run();check()
        assert any(m.label=="Paired valid hours" and m.value=="336" for m in app.metric)
        app.sidebar.radio(key="dataset_mode").set_value("Latest model data").run();check()
    elif page=="Flood & adaptation":
        app.sidebar.checkbox(key="rain_context").set_value(True).run();check()
        app.number_input[3].set_value(0).run();check()
        app.number_input(key="frontier_margin").set_value(20).run();check()
        app.number_input(key="frontier_clearance").set_value(500).run();check()
        assert any("None of the sampled combinations" in msg.value for msg in app.info)
        app.button(key="scenario_reset").click().run();check()
        assert app.number_input(key="scenario_depth").value==20
        assert app.number_input(key="frontier_margin").value==0
    elif page=="Data & methodology":
        app.sidebar.selectbox(key="history_window").set_value(30).run();check()
        app.sidebar.radio(key="dataset_mode").set_value("Archived reference").run();check()
        assert any(m.label=="Distinct time-location keys" and m.value=="2,880 / 2,880" for m in app.metric)
        assert any("Reproducible research export" in h.value for h in app.subheader)
        assert any("research evidence" in b.label.lower() for b in app.get("download_button"))
        app.sidebar.radio(key="dataset_mode").set_value("Latest model data").run();check()
    elif page=="About me":
        assert app.title[0].value=="Phạm Đình Nghị"
        images=app.get("image") or app.get("imgs")
        captions=[image.caption for element in images for image in element.proto.imgs]
        assert captions==["A moment at school.","School days."], "Both author photographs must render in order"
        assert any(h.value=="Get in touch" for h in app.subheader)
        assert any("mailto:" in m.value and "tel:" in m.value for m in app.markdown), "Contact links must render"
        assert not any("source code" in b.label.lower() for b in app.get("link_button"))
    print("PASS:",page,flush=True)
print("5/5 Streamlit pages passed, plus comparison modes, history filters, archive and flood interactions.")
