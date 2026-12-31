"""Extract ten historical district boundaries and interior sampling coordinates."""
import argparse,json,math
from pathlib import Path

IDS={
"district-1": "81297802B34545275526363","district-3":"81297802B4427483692725",
"district-4":"81297802B29563104023098","district-5":"81297802B17569327634169",
"district-6":"81297802B35379290873600","district-10":"81297802B93335721036450",
"district-11":"81297802B37641712637141","binh-thanh":"81297802B74412015974526",
"phu-nhuan":"81297802B72603937188235","tan-binh":"81297802B72151759297882"}
def inside(point,ring):
    x,y=point
    result=False
    for (x1,y1),(x2,y2) in zip(ring,ring[1:]):
        if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1:result=not result
    return result
def select_points(rings):
    ring=rings[0]
    xmin,ymin=min(p[0] for p in ring),min(p[1] for p in ring)
    xmax,ymax=max(p[0] for p in ring),max(p[1] for p in ring)
    points=[(round(xmin+(xmax-xmin)*i/30,4),round(ymin+(ymax-ymin)*j/30,4)) for i in range(2,29) for j in range(2,29)]
    points=[p for p in set(points) if inside(p,ring) and not any(inside(p,h) for h in rings[1:])]
    if not points:raise ValueError("No interior candidates")
    targets=[(.5,.5),(.25,.25),(.25,.75),(.75,.25),(.75,.75)]
    selected=[]
    for x,y in targets:
        q=(xmin+x*(xmax-xmin),ymin+y*(ymax-ymin))
        chosen=min((p for p in points if p not in selected),key=lambda p:((p[0]-q[0])**2+(p[1]-q[1])**2,p))
        selected.append(chosen)
    return selected
def area(ring):
    # Local equirectangular approximation, rounded for descriptive display.
    scale=111.195**2*math.cos(math.radians(sum(y for x,y in ring)/len(ring)))
    return abs(sum(x1*y2-x2*y1 for (x1,y1),(x2,y2) in zip(ring,ring[1:])))*scale/2
def build(data):
    result=[]
    byid={f["properties"]["shapeID"]:f for f in data["features"]}
    for key,shape in IDS.items():
        f=byid[shape];g=f["geometry"]
        if g["type"]!="Polygon":raise ValueError("Unexpected geometry")
        rings=[[[round(x,5),round(y,5)] for x,y,*_ in ring] for ring in g["coordinates"]]
        points=select_points(rings)
        result.append({"type":"Feature","geometry":{"type":"Polygon","coordinates":rings},
                       "properties":{"district":key,"source_id":shape,"source_name":f["properties"]["shapeName"],"anchor":points[0],"samples":points,
                                     "area_km2":round(area(rings[0])-sum(area(r) for r in rings[1:]),1)}})
    return {"type":"FeatureCollection","features":result,"source":"geoBoundaries VNM ADM2 2020, OCHA ROAP / Government of Viet Nam",
            "license":"CC BY 3.0 IGO","boundary_id":"VNM-ADM2-81297802"}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);args=p.parse_args()
    out=Path(__file__).resolve().parents[1]/"dashboard/assets/districts_2020.geojson"
    out.write_text(json.dumps(build(json.loads(args.input.read_text())),ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(out)
