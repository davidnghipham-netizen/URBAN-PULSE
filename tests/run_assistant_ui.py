"""UI interaction with synthetic evidence, no model invocation."""
from pathlib import Path
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from streamlit.testing.v1 import AppTest
from backend.city import CityService
from backend.storage import MemoryCache
from backend.district_sources import DistrictSources
from test_city import payload,NOW
from test_district_sources import fixture

def check(app):assert not app.exception, [e.message for e in app.exception]
def main():
    service=CityService(MemoryCache(),fetch=payload,clock=lambda:NOW)
    extra=DistrictSources(MemoryCache(),fetch=fixture,clock=lambda:NOW)
    with patch("dashboard.city_view.city_service",return_value=service),patch("dashboard.city_view.extra_service",return_value=extra),patch.dict("os.environ",{"URBAN_PULSE_AI_ENABLED":"1","OPENAI_API_KEY":"not-a-real-key"}),patch("backend.assistant.model_answer",side_effect=AssertionError("public app must not call a model")) as model_call:
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=60).run();check(app)
        app.button(key="city_area_district-3").click().run();check(app)
        app.button(key="city_assistant").click().run();check(app)
        assert "Weather assistant" in app.title[0].value
        assert app.selectbox(key="assistant_district").value=="district-3"
        app.chat_input(key="assistant_input").set_value("Nhiệt độ quận 1").run();check(app)
        assert len(app.session_state["assistant_chat"])==2
        assert "25.0 °C" in app.session_state["assistant_chat"][-1]["text"]
        assert "rule-based" in app.session_state["assistant_chat"][-1]["mode"]
        assert not model_call.called
        assert len(app.get("chat_message"))==2
        assert "Giới hạn" not in app.session_state["assistant_chat"][-1]["text"]
        assert set(app.session_state["assistant_chat"][-1]["sources"])=={"weather"}
        app.selectbox(key="assistant_district").set_value("district-3").run();check(app)
        assert not app.get("chat_message") and not app.session_state["assistant_chat"]
        app.radio(key="assistant_prompt_category").set_value("air").run();check(app)
        app.radio(key="assistant_prompt_lang").set_value("English").run();check(app)
        assert app.button(key="assistant_extra_pm25").label=="What are the current PM2.5 and PM10 levels?"
        app.session_state["assistant_last"]=0
        app.button(key="assistant_extra_pm25").click().run();check(app)
        assert len(app.session_state["assistant_chat"])==2
        assert app.session_state["assistant_chat"][0]["text"]=="What are the current PM2.5 and PM10 levels?"
        assert len(app.get("chat_message"))==2
        assert not any("Nhiệt độ quận 1" in t.value for t in app.text)
        assert "PM2.5" in app.session_state["assistant_chat"][-1]["text"]
        assert set(app.session_state["assistant_chat"][-1]["sources"])=={"air"}
        app.session_state["assistant_last"]=0
        app.chat_input(key="assistant_input").set_value("Nhiệt độ quận 3").run();check(app)
        assert len(app.get("chat_message"))==2
        assert len(app.session_state["assistant_chat"])==2
        assert app.session_state["assistant_chat"][0]["text"]=="Nhiệt độ quận 3"
        assert not any("What are the current PM2.5" in t.value for t in app.text)
        app.button(key="assistant_clear").click().run();check(app)
        assert len(app.get("chat_message"))==0
        assert app.session_state["assistant_chat"]==[]
        app.radio(key="navigation").set_value("Sources & provenance").run();check(app)
        assert app.title[0].value=="Sources & provenance"
        assert any(m.label=="Data endpoints" and m.value=="9" for m in app.metric)
        print("PASS: source page and nine endpoint statuses")
        print("PASS: district-to-assistant navigation, selection, question, grounded reply, sources and clear conversation")
if __name__=="__main__":main()
