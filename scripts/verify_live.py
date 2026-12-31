"""Opt-in live source and model smoke, not an uptime guarantee. No key is printed."""
import argparse
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.provenance import audit_sources
from backend.city import CityService
from backend.district_sources import DistrictSources
from backend.storage import MemoryCache
from backend.assistant import evidence,structured_answer,model_answer,ModelBudget,ai_share

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--ai",action="store_true",help="Make one billable API request using configured server key")
    args=parser.parse_args()
    city=CityService(MemoryCache());extra=DistrictSources(MemoryCache())
    rows=audit_sources(city,extra,"district-3")
    for r in rows:
        print(f"{r['key']:8} {r['status']:12} {r['data_time'] or 'unavailable'}")
    ok=all(r["status"]=="live" for r in rows)
    if args.ai:
        key=os.environ.get("OPENAI_API_KEY")
        if not key:print("AI NOT TESTED: no server API key");return 2
        question="Explain how to interpret the current district model versus airport observations."
        e=evidence(city,extra,question,"district-3")
        note=model_answer(question,e,key,os.environ.get("URBAN_PULSE_AI_MODEL","gpt-6.1-terra"),ModelBudget())
        if not note:print("AI NOT VERIFIED: request failed or note did not satisfy limits");return 3
        print(f"AI note accepted; share={ai_share(structured_answer(e),note):.1%}")
    return 0 if ok else 1

if __name__=="__main__":raise SystemExit(main())
