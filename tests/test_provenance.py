import unittest
from backend.city import CityService
from backend.district_sources import DistrictSources
from backend.storage import MemoryCache
from backend.provenance import audit_sources,DETAILS,REFERENCE
from test_city import payload,NOW
from test_district_sources import fixture

class ProvenanceTests(unittest.TestCase):
    def test_inventory_and_source_status(self):
        c=CityService(MemoryCache(),fetch=payload,clock=lambda:NOW)
        x=DistrictSources(MemoryCache(),fetch=fixture,clock=lambda:NOW)
        rows=audit_sources(c,x,"district-3")
        self.assertEqual(set(r["key"] for r in rows),set(DETAILS))
        self.assertEqual(len(rows),9)
        self.assertTrue(all(r["status"]=="live" and r["retrieved"] for r in rows))
        cache=audit_sources(c,x,"district-3")
        self.assertTrue(all(r["status"]=="cache" for r in cache))
        self.assertEqual(len(REFERENCE),5)
    def test_outage_is_explicit(self):
        def offline(*args):raise OSError("offline")
        rows=audit_sources(CityService(MemoryCache(),fetch=offline),DistrictSources(MemoryCache(),fetch=offline),"district-1")
        self.assertTrue(all(r["status"]=="unavailable" and r["retrieved"] is None and r["records"]==0 for r in rows))
