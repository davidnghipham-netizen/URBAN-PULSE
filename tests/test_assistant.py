import io
import json
import unittest
from unittest.mock import Mock
from backend.assistant import evidence,structured_answer,route,model_answer,ModelBudget,bounded_commentary,ai_share,_light_touch
from backend.assistant_prompts import QUESTION_GROUPS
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
        self.assertIn("25.0 °C",reply);self.assertEqual(e["answer_sources"],["weather"]);self.assertNotIn("Giới hạn",reply);self.assertNotIn("[weather]",reply)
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
        self.assertIn("cùng trạm",structured_answer(e));self.assertNotIn("Quận 3",structured_answer(e))
    def test_unavailable(self):
        def offline(key):raise OSError("offline")
        self.city=CityService(MemoryCache(),fetch=offline,clock=lambda:NOW)
        reply=structured_answer(self.ev("Nhiệt độ quận 1"))
        self.assertIn("chưa khả dụng",reply)
        self.assertNotIn("0.0 °C",reply)
    def test_tomorrow_only_and_rain_first(self):
        e=self.ev("Ngày mai Quận 3 có mưa không?")
        self.assertEqual([r["date"] for r in e["forecast"]["district-3"]],["2026-12-25"])
        answer=structured_answer(e)
        self.assertIn("25/12",answer);self.assertIn("1.0 mm",answer)
        self.assertNotIn("24/12",answer);self.assertNotIn("Điều kiện hiện tại",answer)
        self.assertEqual(e["answer_sources"],["recent"])
    def test_topic_specific_and_english_place_name(self):
        e=self.ev("How humid is Bình Thạnh?")
        self.assertEqual(e["language"],"en")
        self.assertIn("humidity",structured_answer(e))
        self.assertNotIn("PM2.5",structured_answer(e))
        self.assertEqual(self.ev("Độ ẩm ở Bình Thạnh?")["intents"],[])
    def test_comparison_tie_and_uncovered_district(self):
        answer=structured_answer(self.ev("Quận nào nóng nhất hiện tại?"))
        self.assertIn("10 khu vực",answer);self.assertIn("cùng giá trị",answer)
        e=self.ev("Nhiệt độ Quận 7?")
        self.assertEqual(e["districts"],[])
        self.assertIn("chưa có dữ liệu riêng",structured_answer(e))
    def test_air_only_and_no_unrelated_sources(self):
        e=self.ev("PM2.5 quận 1")
        reply=structured_answer(e)
        self.assertIn("PM2.5",reply);self.assertNotIn("nhiệt độ",reply)
        self.assertEqual(e["answer_sources"],["air"])
    def test_forecast_does_not_claim_hourly_rain(self):
        reply=structured_answer(self.ev("Chiều nay có mưa không?"))
        self.assertIn("chưa thể xác định giờ",reply)
    def test_greeting_and_unsupported_horizon(self):
        self.assertIn("Chào bạn",structured_answer(self.ev("Xin chào")))
        self.assertIn("don't have data",structured_answer(self.ev("Weather in Hanoi tomorrow?")))
        self.assertIn("don't have data",structured_answer(self.ev("Forecast for the next 14 days")))
    def test_three_day_outlook(self):
        e=self.ev("Dự báo 3 ngày tới")
        self.assertEqual(len(e["forecast"]["district-3"]),3)
    def test_yesterday_is_not_thirty_days(self):
        e=self.ev("Hôm qua ở Quận 3 có mưa không?")
        self.assertEqual(e["history"]["district-3"]["expected"],1)
        self.assertEqual(e["history"]["district-3"]["summary"]["days"],1)
        self.assertFalse(e["forecast"])
    def test_forecast_missing_variable_is_explicit(self):
        answer=structured_answer(self.ev("Ngày mai độ ẩm ở Quận 3 thế nào?"))
        self.assertIn("chưa có chỉ số độ ẩm",answer)
        self.assertNotIn("1.0 mm",answer)
        self.assertIsNone(_light_touch(self.ev("Ngày mai độ ẩm ở Quận 3 thế nào?"),["recent"]))
    def test_all_clickable_samples_grounded_both_languages(self):
        seen=set()
        expected={"overview":"weather","heat":"weather","humidity":"weather","wind":"weather","cloud":"weather","rain_now":"weather",
                  "tomorrow_rain":"recent","today_rain":"recent","tomorrow_heat":"recent","three_days":"recent","week":"recent",
                  "air":"air","pm25":"air","aqi":"air","air_compare":"air","month_heat":"recent","month_rain":"recent","yesterday":"recent","annual":"annual",
                  "hottest":"weather","coolest":"weather","humid":"weather","two":"weather","airport":"station","elevation":"terrain","solar":"nasa","flood":"terrain","sources":"weather"}
        for category,_,_,group in QUESTION_GROUPS:
            for key,vi,en in group:
                self.assertNotIn(key,seen);seen.add(key)
                for lang,question in (("vi",vi),("en",en)):
                    with self.subTest(key=key,lang=lang):
                        e=self.ev(question);answer=structured_answer(e)
                        self.assertEqual(e["language"],lang)
                        self.assertIn(expected[key],e["answer_sources"])
                        self.assertTrue(answer)
                        self.assertNotIn("[weather]",answer)
        self.assertEqual(len(seen),28)
    def test_humor_based_on_conditions_no_change_to_values(self):
        e=self.ev("Nhiệt độ hiện tại")
        reply=structured_answer(e)
        self.assertIn("25.0 °C",reply)
        self.assertIn("Nhiệt kế hôm nay",reply)
        self.assertNotIn("Nhiệt kế hôm nay",structured_answer(self.ev("PM2.5 quận 1")))
        e["districts"][0]["apparent_temperature"]=42
        self.assertIsNone(_light_touch(e,["weather"]))
        e["districts"][0]["apparent_temperature"]=25
        e["sources"]["weather"]["status"]="stale"
        self.assertIsNone(_light_touch(e,["weather"]))
    def test_flood_heavy_rain_and_missing_data_keep_serious_tone(self):
        e=self.ev("Ngày mai có mưa không?")
        self.assertIsNotNone(_light_touch(e,["recent"]))
        e["forecast"]["district-3"][0]["precipitation_sum"]=45
        self.assertIsNone(_light_touch(e,["recent"]))
        e["forecast"]["district-3"][0]["precipitation_sum"]=None
        self.assertIsNone(_light_touch(e,["recent"]))
        flood=self.ev("Địa hình và mưa liên quan thế nào đến ngập?")
        self.assertIsNone(_light_touch(flood,["terrain"]))
    def test_distinct_rain_punchlines_and_english(self):
        e=self.ev("Ngày mai có mưa không?")
        day=e["forecast"]["district-3"][0]
        day["precipitation_sum"]=0
        self.assertIn("chưa duyệt",_light_touch(e,["recent"]))
        self.assertIn("0.0 mm",structured_answer(e))
        day["precipitation_sum"]=1
        self.assertIn("ca làm",_light_touch(e,["recent"]))
        e["language"]="en"
        self.assertIn("on the schedule",_light_touch(e,["recent"]))
    def test_humor_tie_and_annual_period(self):
        self.assertIn("Ban tổ chức chuẩn bị cúp",structured_answer(self.ev("Quận nào nóng nhất hiện tại?")))
        answer=structured_answer(self.ev("Lịch sử thời tiết 365 ngày"))
        self.assertIn("2026-12-17",answer)
        self.assertNotIn("30 ngày đã qua",answer)
    def test_model_mock_and_privacy(self):
        e=self.ev("Weather now")
        captured=[]
        def opening(req,timeout):
            captured.append(json.loads(req.data))
            return io.BytesIO(json.dumps({"status":"completed","output":[{"type":"reasoning"},{"type":"message","content":[{"type":"output_text","text":"Consider local conditions."}]}]}).encode())
        self.assertEqual(model_answer("Weather now",e,"test-key","test-model",ModelBudget(),opener=opening),"Consider local conditions.")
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
