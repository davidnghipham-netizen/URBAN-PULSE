"""Shared visual tokens and Streamlit styles."""
BG = "#0C1428"
PANEL = "#172540"
CHART = "#152139"
TEXT = "#F1F6FF"
MUTED = "#ADC0DC"
BORDER = "#33496C"
TEAL = "#5DEAD1"
AMBER = "#FFB37C"
BLUE = "#9CAEFF"
COLOURS = {"School":TEAL,"Dense urban":AMBER,"Park":"#AFCF97","Residential":BLUE}

CSS = """
<style>
.stApp {background:radial-gradient(ellipse at 85% 0%,#21325b 0%,#0C1428 48%);color:#F1F6FF}
[data-testid="stHeader"] {background:rgba(12,20,40,.84)}
[data-testid="stAppDeployButton"] {display:none}
[data-testid="stHeader"] button[aria-label="source"],
[data-testid="stHeader"] button[aria-label="edit"] {display:none !important}
.up-brand {display:flex;align-items:center;gap:12px;font-weight:800;font-size:1.25rem;letter-spacing:-.04em;padding:.8rem 0 .3rem}
.up-brand span {display:grid;place-items:center;width:42px;height:42px;background:linear-gradient(135deg,#5DEAD1,#8C9AFF);color:#142144;border-radius:14px;font-weight:900;letter-spacing:-.08em}
.up-hero {background:linear-gradient(115deg,#183958 0%,#293b70 62%,#482d64 100%);border:1px solid #4a669a;border-radius:18px;padding:1.2rem 1.4rem;margin:.3rem 0 .8rem;box-shadow:0 12px 34px #080d1b66}
.up-hero strong {display:block;color:#F5FAFF;font-size:clamp(1.55rem,3vw,2.2rem);letter-spacing:-.05em;line-height:1.2}
.up-hero span {display:block;color:#d4e4fb;margin-top:.35rem;font-size:.95rem}
[data-testid="stChatMessage"] {background:#172540;border:1px solid #33496C;border-radius:15px;padding:1rem}
[data-testid="stChatInput"] {border-radius:14px}
[data-testid="stSidebar"] button {border-radius:10px}
[data-testid="stMetric"]:hover {border-color:#5DEAD1}
[data-testid="stMetric"] {border-top:2px solid #5DEAD1 !important}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] {border-top-color:#9CAEFF !important}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] {border-top-color:#FFB37C !important}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] {border-top-color:#E6A7FF !important}
.stButton button {border-radius:11px;transition:border-color .15s,background .15s}

[data-testid="stSidebar"] {background:#101B34;border-right:1px solid #304564}
[data-testid="stSidebarContent"] {padding-top:.2rem}
[data-testid="stSidebar"] [data-testid="stRadio"] label {padding:.32rem 0}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {background:#233958;border-radius:6px}
[data-testid="stSidebar"] hr {margin:.9rem 0}
.block-container {max-width:1280px;padding-top:3.3rem;padding-bottom:2.5rem}
[data-testid="stMetric"] {background:#172540;border:1px solid #33496C;border-radius:10px;padding:.8rem 1rem;min-height:95px}
[data-testid="stMetricLabel"] p {color:#D5E0E8 !important;font-size:.9rem}
[data-testid="stMetricValue"] {font-variant-numeric:tabular-nums;letter-spacing:-.025em;font-size:clamp(1.35rem,2.1vw,1.9rem)}
[data-testid="stMetricValue"] div {white-space:normal;overflow-wrap:anywhere}
h1 {font-size:clamp(1.9rem,3.1vw,2.45rem) !important;letter-spacing:-.035em;line-height:1.12 !important}
h2 {font-size:1.47rem !important;letter-spacing:-.02em}
h3 {font-size:1.15rem !important;letter-spacing:-.012em}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color:#ADC0DC !important;opacity:1 !important;line-height:1.5}
[data-testid="stPlotlyChart"] {border:1px solid #33496C;border-radius:10px;overflow:hidden;background:#152139}
[data-testid="stExpander"] summary {min-height:2.5rem}
[data-testid="stDataFrame"] {border-radius:8px}
.stDownloadButton button {border-color:#668596;font-weight:600}
button:focus-visible, input:focus-visible, [role="radio"]:focus-visible {outline:2px solid #5DEAD1 !important;outline-offset:2px}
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
