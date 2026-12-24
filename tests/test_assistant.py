import io
import json
import unittest
from unittest.mock import Mock
from backend.assistant import evidence,structured_answer,route,model_answer,ModelBudget,bounded_commentary,ai_share
from backend.city import CityService,relative_humidity,parse_iem,LiveCityMonitor
from backend.storage import MemoryCache
from backend.district_sources import DistrictSources
from test_city import payload,NOW
from test_district_sources import fixture

class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.city=CityService(MemoryCache(),fetch=payload,clock=lambda:NOW)
        self.extra=DistrictSources(MemoryCache(),fetch=fixture,clock=lambda:NOW)
    def ev(self,q):return evidence(self.city,self.extra,q,"district-3")
    def test_district_routing(self):
        self.assertEqual(route("So sánh quận 1 và Quận 10","district-3")[0],["district-1","district-10"])
        self.assertEqual(route("độ ẩm ở Bình Thạnh","district-3")[0],["binh-thanh"])
        self.assertEqual(route("Humidity now?","district-3")[0],["district-3"])
        self.assertEqual(len(route("quận nào nóng nhất","district-3")[0]),10)
    def test_current_grounded(self):
        e=self.ev("Nhiệt độ độ ẩm quận 1")
        self.assertEqual(e["districts"][0]["area"],"district-1")
        reply=structured_answer(e)
        self.assertIn("25.0 °C",reply);self.assertIn("[weather]",reply);self.assertIn("Giới hạn",reply)
    def test_history_forecast_and_terrain(self):
        e=self.ev("Lịch sử 30 ngày, dự báo mưa và địa hình quận 3")
        self.assertEqual(e["history"]["district-3"]["summary"]["days"],30)
        self.assertEqual(len(e["forecast"]["district-3"]),7)
        self.assertEqual(len(e["terrain"]["district-3"]),5)
        self.assertIn("NASA POWER",structured_answer(e))
    def test_station_is_not_district(self):
        e=self.ev("Quan trắc sân bay Tân Sơn Nhất")
        self.assertEqual(len(e["station_history"]),1)
        self.assertEqual(len(e["iem_history"]),1)
        self.assertIn("Không gộp",structured_answer(e))
    def test_unavailable(self):
        def offline(key):raise OSError("offline")
        self.city=CityService(MemoryCache(),fetch=offline,clock=lambda:NOW)
        reply=structured_answer(self.ev("Nhiệt độ quận 1"))
        self.assertIn("—",reply);self.assertIn("không khả dụng",reply)
        self.assertNotIn("0.0 °C",reply)
    def test_model_mock_and_privacy(self):
        e=self.ev("Weather now")
        captured=[]
        def opening(req,timeout):
            captured.append(json.loads(req.data))
            return io.BytesIO(json.dumps({"status":"completed","output":[{"type":"reasoning"},{"type":"message","content":[{"type":"output_text","text":"Compare the model and station with care."}]}]}).encode())
        self.assertEqual(model_answer("Weather now",e,"test-key","test-model",ModelBudget(),opener=opening),"Compare the model and station with care.")
        self.assertFalse(captured[0]["store"])
        self.assertNotIn("test-key",str(captured[0]))
        self.assertIn("Do not infer flood depth",captured[0]["instructions"])
    def test_ai_text_ceiling_and_reject_values(self):
        base="x"*90
        self.assertEqual(bounded_commentary(base,"abcdefghij"),"abcdefghij")
        self.assertAlmostEqual(ai_share(base,"abcdefghij"),.1)
        self.assertIsNone(bounded_commentary(base,"abcdefghijk"))
        self.assertIsNone(bounded_commentary(base,"Temp 30"))
        self.assertIsNone(bounded_commentary(base,"[source]"))
        self.assertIsNone(bounded_commentary(base,"www.a.io"))
        self.assertEqual(ai_share(base,None),0)
    def test_model_failure_and_budget(self):
        e=self.ev("Weather now")
        opener=Mock(side_effect=OSError("offline"))
        b=ModelBudget(day=1)
        self.assertIsNone(model_answer("Weather now",e,"test-key","model",b,opener=opener))
        self.assertIsNone(model_answer("Weather now",e,"test-key","model",b,opener=opener))
        self.assertEqual(opener.call_count,1)
        self.assertIsNone(model_answer("Weather now",e,"","model",b,opener=opener))
    def test_model_incomplete(self):
        e=self.ev("Weather now")
        self.assertIsNone(model_answer("Weather now",e,"key","model",ModelBudget(),opener=lambda *a,**kw:io.BytesIO(b'{"status":"incomplete"}')))
    def test_station_humidity_and_csv(self):
        self.assertEqual(relative_humidity(25,25),100)
        self.assertIsNone(relative_humidity(25,26));self.assertIsNone(relative_humidity(None,20))
        x=parse_iem("station,valid,tmpc,dwpc,sknt\nVVTS,2026-12-24 05:00,25,20,6\nOTHER,2026-12-24 05:00,25,20,6\nVVTS,2026-12-24 05:00,26,20,6\n")
        self.assertEqual(len(x),1);self.assertEqual(x[0]["temp"],26)
        with self.assertRaises(ValueError):parse_iem("bad,columns\n1,2")
    def test_monitor_polls_and_stops(self):
        from threading import Event
        reached=Event()
        class Service:
            def current(self):reached.set()
        mon=LiveCityMonitor(Service(),interval=.01)
        try:self.assertTrue(reached.wait(2))
        finally:mon.stop();mon.thread.join(2)
        self.assertFalse(mon.thread.is_alive())
    def test_future_station_rejected(self):
        def fetch(key):
            if key=="station":return [{"icaoId":"VVTS","obsTime":NOW+1000,"temp":35}]
            return payload(key)
        c=CityService(MemoryCache(),fetch=fetch,clock=lambda:NOW)
        self.assertIsNone(c.current()["station"])

if __name__=="__main__":unittest.main()
