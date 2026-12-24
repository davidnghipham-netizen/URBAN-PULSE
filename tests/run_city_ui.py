"""Synthetic fixture UI checks for all ten district profiles; not environmental evidence."""
from pathlib import Path
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from streamlit.testing.v1 import AppTest
from backend.city import AREAS, CityService
from backend.storage import MemoryCache
from test_city import payload,NOW
from test_district_sources import fixture
from backend.district_sources import DistrictSources

def check(app):
    if app.exception:raise RuntimeError(app.exception[0].message)

def main():
    service=CityService(MemoryCache(),fetch=payload,clock=lambda:NOW)
    extra=DistrictSources(MemoryCache(),fetch=fixture,clock=lambda:NOW)
    with patch("dashboard.city_view.city_service",return_value=service),patch("dashboard.city_view.extra_service",return_value=extra):
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=60).run()
        check(app)
        assert "District explorer" in app.title[0].value
        assert len(app.get("deck_gl_json_chart"))==1
        app.radio(key="city_metric").set_value("PM2.5").run();check(app)
        for key,area in AREAS.items():
            app.button(key="city_area_"+key).click().run();check(app)
            assert app.title[0].value==area[0]
            assert any(m.label=="Sample span" for m in app.metric)
            assert any(m.label=="Mean daily solar exposure" for m in app.metric)
            assert any(t.label=="Climate & terrain" for t in app.tabs)
            assert any("30/30 rain days" in c.value for c in app.caption)
            if key==next(iter(AREAS)):
                app.radio(key="city_history").set_value("365-day historical model").run();check(app)
                assert any("365/365 rain days" in c.value for c in app.caption)
                app.radio(key="city_history").set_value("Recent 30 days + 7-day outlook").run();check(app)
            app.button(key="city_back").click().run();check(app)
            assert "District explorer" in app.title[0].value
            print("PASS:",area[0],flush=True)
        print("10/10 district profiles and map rendering passed (synthetic fixture)")
if __name__=="__main__":main()
