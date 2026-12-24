"""Historical district research geography, derived from the 2020 ADM2 dataset."""
import json
from pathlib import Path

_ASSET=Path(__file__).resolve().parents[1]/"dashboard/assets/districts_2020.geojson"
BOUNDARIES=json.loads(_ASSET.read_text(encoding="utf-8"))
GEOGRAPHY={f["properties"]["district"]:f for f in BOUNDARIES["features"]}
TOURISM="https://vietnam.travel/place-to-go/southeastern-vietnam/ho-chi-minh-city/"
CHO_LON="https://vietnam.travel/things-to-do/best-ways-explore-cho-lon/"
INFO={
"district-1":("District 1 · Quận 1","Historic civic and commercial core","The historic centre includes Bến Thành Market, Independence Palace and Nguyễn Huệ walking street.",TOURISM,"Compare pedestrian shade and ventilation at open plazas and street-facing buildings."),
"district-3":("District 3 · Quận 3","Central streets and public spaces","Hồ Con Rùa (International Square) is a historic public-space landmark.", "https://en.wikipedia.org/wiki/Turtle_Lake_%28Ho_Chi_Minh_City%29","Investigate pedestrian thermal exposure and shading in central street corridors."),
"district-4":("District 4 · Quận 4","Historic riverfront","Bến Nhà Rồng, built in 1863, is a former wharf and museum.", "https://vietnamtourism.vn/en/index.php/tourism/items/280","Survey river-adjacent street and entrance levels independently of rainfall."),
"district-5":("District 5 · Quận 5","Chợ Lớn commercial heritage","Chợ Lớn preserves Chinese-Vietnamese trading traditions and architectural heritage.",CHO_LON,"Examine shade and ventilation in older shop houses and commercial streets."),
"district-6":("District 6 · Quận 6","Western Chợ Lớn study zone","The wider Chợ Lớn trading quarter includes Bình Tây Market.",CHO_LON,"Investigate drainage and ventilation around market approaches; do not infer local flood depth from precipitation."),
"district-10":("District 10 · Quận 10","Inner-city study zone","This profile uses the historical district polygon; local street observations remain a future survey task.",TOURISM,"Compare shaded and exposed street segments and measure building entrance levels."),
"district-11":("District 11 · Quận 11","Western inner-city study zone","Đầm Sen Cultural Park is a historical District 11 recreational landmark.", "https://vietnamtourism.vn/en/index.php/tourism/items/288","Compare green and hard-surface contexts with local measurements."),
"binh-thanh":("Bình Thạnh","River-adjacent urban study zone","Landmark 81 is part of the Vinhomes Central Park development on the Saigon River.", "https://dt.gov.vn/data/landmark-81","Assess urban morphology and local wind exposure through field surveys."),
"phu-nhuan":("Phú Nhuận","Mixed-use inner-city study zone","Phan Xích Long developed as a dining street and was formally designated a food street in 2024.", "https://www.discoversaigon.vn/en/places/phan-xich-long-food-street","Explore evening thermal exposure and ventilation along street-facing businesses."),
"tan-binh":("Tân Bình","Western and airport gateway","The former district connects to Tân Sơn Nhất International Airport and has roots in Saigon–Gia Định history.", "https://visithcmc.net/en/news/du-lich-quan-tan-binh","Compare model estimates with the airport observation without treating the station as a district average.")}
# Preserve the existing service's tuple layout while moving keys to one district each.
AREAS={}
for key,feature in GEOGRAPHY.items():
    name,kind,history,url,question=INFO[key]
    lon,lat=feature["properties"]["anchor"]
    AREAS[key]=(name,"2020 historical district",lat,lon,kind,history,url,question)

# Former 4.1 URLs remain usable, but route into a single district profile.
LEGACY_AREAS={"ben-thanh":"district-1","nguyen-hue":"district-1","palace":"district-1",
              "turtle-lake":"district-3","nha-rong":"district-4","cho-lon":"district-6",
              "phan-xich-long":"phu-nhuan","landmark":"binh-thanh"}
