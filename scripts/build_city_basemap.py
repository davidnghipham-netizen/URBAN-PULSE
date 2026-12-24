import math,json,gzip,base64
from collections import Counter
from pathlib import Path
import argparse
parser=argparse.ArgumentParser(description='Convert a saved Overpass JSON response into the bundled simplified ODbL map.')
parser.add_argument('input',type=Path)
args=parser.parse_args()
raw=json.loads(args.input.read_text(encoding='utf-8'))
def dist(a,b):return math.hypot((a[0]-b[0])*0.982,a[1]-b[1])*111000
def simplify(points,tolerance=0.000045):
    if len(points)<3:return points
    a,b=points[0],points[-1];dx=b[0]-a[0];dy=b[1]-a[1];d2=dx*dx+dy*dy
    distances=[]
    for p in points[1:-1]:
        u=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/d2)) if d2 else 0
        distances.append(math.hypot(p[0]-a[0]-u*dx,p[1]-a[1]-u*dy))
    largest=max(distances)
    if largest<tolerance:return [a,b]
    i=1+distances.index(largest)
    return simplify(points[:i+1],tolerance)[:-1]+simplify(points[i:],tolerance)
# Omit tiny road/path fragments and minor roads; keep actual positions, clip to display bbox by ignoring distant features.
features=[]
for way in raw["elements"]:
    tags=way["tags"];geom=way.get("geometry",[])
    p=[[round(q["lon"],5),round(q["lat"],5)] for q in geom]
    if len(p)<2:continue
    length=sum(dist(a,b) for a,b in zip(p,p[1:]))
    road=tags.get("highway")
    if road:
        if road=="tertiary" or length<45:continue
        kind="arterial" if road in ("motorway","trunk","primary") else "secondary"
    elif tags.get("waterway"):kind="river" if tags["waterway"]=="river" else "canal"
    elif tags.get("natural")=="water" and p[0]==p[-1] and length>350:kind="water"
    elif tags.get("leisure")=="park" and p[0]==p[-1] and length>350:kind="park"
    else:continue
    p=simplify(p)
    if kind in ("park","water") and len(p)<4:continue
    features.append({"kind":kind,"path":p})
data={"source":"OpenStreetMap contributors","license":"ODbL 1.0","source_timestamp":raw["osm3s"]["timestamp_osm_base"],
      "bbox":[106.635,10.735,106.753,10.825],"features":features}
b=json.dumps(data,separators=(",",":"),ensure_ascii=False).encode()
packed=base64.b64encode(gzip.compress(b,mtime=0)).decode()
destination=Path(__file__).resolve().parents[1]/"dashboard/assets/hcmc_osm.json.gz.b64"
destination.write_text(packed+"\n",encoding="ascii")
print(Counter(f["kind"] for f in features),"features",len(features),"raw",len(b),"packed",len(packed))
