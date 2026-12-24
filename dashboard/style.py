"""Shared visual tokens and Streamlit styles."""
BG = "#101820"
PANEL = "#192631"
CHART = "#16232D"
TEXT = "#F0F4F7"
MUTED = "#B6C4D0"
BORDER = "#3A4B59"
TEAL = "#76D8C8"
AMBER = "#FFC382"
BLUE = "#A6BFF4"
COLOURS = {"School":TEAL,"Dense urban":AMBER,"Park":"#AFCF97","Residential":BLUE}

CSS = """
<style>
.stApp {background:#101820;color:#F0F4F7}
[data-testid="stSidebar"] {background:#121E28;border-right:1px solid #354352}
[data-testid="stSidebarContent"] {padding-top:.2rem}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:.32rem 0}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {background:#20303E;border-radius:6px}
[data-testid="stSidebar"] hr {margin:.9rem 0}
.block-container {max-width:1280px;padding-top:3.3rem;padding-bottom:2.5rem}
[data-testid="stMetric"] {background:#192631;border:1px solid #3A4B59;border-radius:10px;padding:.8rem 1rem;min-height:95px}
[data-testid="stMetricLabel"] p {color:#D5E0E8 !important;font-size:.9rem}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;letter-spacing:-.025em;font-size:clamp(1.35rem,2.1vw,1.9rem)}
[data-testid="stMetricValue"] div {white-space:normal;overflow-wrap:anywhere}
h1 {font-size:clamp(1.9rem,3.1vw,2.45rem) !important;letter-spacing:-.035em;line-height:1.12 !important}
h2 {font-size:1.47rem !important;letter-spacing:-.02em}
h3 {font-size:1.15rem !important;letter-spacing:-.012em}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color:#B6C4D0 !important;opacity:1 !important;line-height:1.5}
[data-testid="stPlotlyChart"] {border:1px solid #3A4B59;border-radius:10px;overflow:hidden;background:#16232D}
[data-testid="stExpander"] summary {min-height:2.5rem}
[data-testid="stDataFrame"] {border-radius:8px}
.stDownloadButton button {border-color:#668596;font-weight:600}
button:focus-visible, input:focus-visible, [role="radio"]:focus-visible {outline:2px solid #76D8C8 !important;outline-offset:2px}
@media(max-width:700px) {
    .block-container {padding-top:3rem;padding-left:1rem;padding-right:1rem}
    [data-testid="stHorizontalBlock"] {flex-wrap:wrap}
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 100% !important;min-width:0 !important}
    [data-testid="stMetric"] {min-height:75px;padding:.6rem .85rem}
    [data-testid="stMetricValue"] {font-size:1.65rem}
    h2 {font-size:1.28rem !important}
}
</style>
"""
