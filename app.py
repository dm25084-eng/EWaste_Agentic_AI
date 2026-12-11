from __future__ import annotations
import sys
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from datetime import date
from database.db import init_db, get_centres, add_stock_entry, table_df, connect, add_audit
from services.workflows import generate_collection_plan, allocate_recyclers, generate_transport_plan, request_approval, record_delivery_update
from services.email_service import EmailService
from services.llm_service import run_all

st.set_page_config(page_title="E-Waste Reverse Logistics Control Tower",page_icon="♻️",layout="wide")
init_db()

st.markdown("""
<style>
:root {
    --navy: #102b46;
    --blue: #1d5b86;
    --teal: #128078;
    --ink: #20384f;
    --muted: #64788d;
    --line: #dce5ee;
    --surface: #ffffff;
    --canvas: #f2f6fa;
}
.stApp {
    background: var(--canvas);
    color: var(--ink);
}
.block-container {
    width: 100%;
    max-width: none;
    padding-top: 1.2rem;
    padding-right: clamp(1rem, 2vw, 2rem);
    padding-bottom: 2.5rem;
    padding-left: clamp(1rem, 2vw, 2rem);
}
h1, h2, h3 {
    color: var(--navy);
    letter-spacing: -0.025em;
}
h2 { margin-top: 1.1rem; }
[data-testid="stSidebar"] {
    background: #e8eff6;
    border-right: 1px solid #d5e0ea;
}
[data-testid="stSidebar"] h3 {
    color: var(--navy);
}
.ewaste-hero {
    position: relative;
    isolation: isolate;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: center;
    width: 100%;
    min-height: 176px;
    padding: 1.65rem clamp(1.25rem, 3vw, 2.7rem);
    margin: 0.1rem 0 1.1rem;
    border-radius: 18px;
    color: #ffffff;
    background: linear-gradient(108deg, #102b46 0%, #174d70 53%, #137a78 100%);
    box-shadow: 0 12px 30px rgba(16, 43, 70, 0.15);
}
.ewaste-hero:after {
    content: "";
    position: absolute;
    z-index: -1;
    width: 360px;
    height: 360px;
    right: 2.5%;
    top: -230px;
    border: 1px solid rgba(255,255,255,0.17);
    border-radius: 50%;
    box-shadow: 0 0 0 34px rgba(255,255,255,0.035), 0 0 0 70px rgba(255,255,255,0.025), 0 0 0 108px rgba(255,255,255,0.018);
}
.ewaste-hero .eyebrow {
    color: #b9d8e6;
    font-size: 0.72rem;
    font-weight: 750;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    margin-bottom: 0.45rem;
}
.ewaste-hero h1 {
    color: #ffffff;
    font-size: clamp(1.55rem, 2.6vw, 2.25rem);
    line-height: 1.15;
    font-weight: 800;
    margin: 0 0 0.45rem;
}
.ewaste-hero p {
    color: #d9e8f0;
    font-size: 0.94rem;
    margin: 0;
}
.simulation-banner {
    border: 1px solid #efd49c;
    border-left: 5px solid #d99b28;
    border-radius: 10px;
    background: #fff8e9;
    color: #76521c;
    padding: 0.68rem 0.9rem;
    font-size: 0.86rem;
    margin: 0.65rem 0 1.1rem;
}
.section-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.9rem 1.15rem;
    margin: 0.35rem 0 0.65rem;
    background: #ffffff;
    border: 1px solid var(--line);
    border-radius: 13px;
    box-shadow: 0 3px 12px rgba(26, 55, 82, 0.045);
}
.section-heading .section-kicker {
    color: var(--teal);
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 0.14em;
    margin-bottom: 0.22rem;
}
.section-heading h2 {
    color: var(--navy);
    font-size: 1.2rem;
    margin: 0 0 0.18rem;
    font-weight: 750;
}
.section-heading p {
    color: var(--muted);
    font-size: 0.84rem;
    margin: 0;
}
.section-index {
    flex: 0 0 auto;
    border: 1px solid #d7e5ed;
    color: #42627a;
    background: #f3f8fa;
    border-radius: 999px;
    padding: 0.38rem 0.72rem;
    font-size: 0.7rem;
    font-weight: 750;
    letter-spacing: 0.07em;
}
.stRadio > div[role="radiogroup"] {
    gap: 0.48rem;
    flex-wrap: wrap;
}
.stRadio > div[role="radiogroup"] label {
    background: #e6edf4;
    border: 1px solid #d3dee8;
    border-radius: 10px;
    padding: 0.48rem 0.88rem;
    color: #34546e;
    transition: background 120ms ease, border-color 120ms ease, transform 120ms ease;
}
.stRadio > div[role="radiogroup"] label:hover {
    background: #dce9f2;
    border-color: #abc5d8;
}
.stRadio > div[role="radiogroup"] label:has(input:checked) {
    background: #173f5f;
    border: 1px solid #173f5f;
    color: #ffffff;
    box-shadow: 0 3px 8px rgba(23, 63, 95, 0.16);
}
.stRadio > div[role="radiogroup"] label p {
    color: inherit;
    font-weight: 650;
}
[data-testid="stMetric"] {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 1rem 1.05rem;
    min-height: 132px;
    height: 100%;
    box-shadow: 0 3px 12px rgba(26, 55, 82, 0.045);
}
[data-testid="stMetricLabel"] {
    color: #62788d;
    font-size: 0.82rem;
    font-weight: 650;
    line-height: 1.25;
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
}
[data-testid="stMetricValue"],
[data-testid="stMetricValue"] *,
[data-testid="stMetricValue"] div,
[data-testid="stMetricValue"] span {
    color: var(--navy) !important;
    font-size: clamp(1.05rem, 1.35vw, 1.38rem) !important;
    line-height: 1.25 !important;
    font-weight: 800 !important;
    letter-spacing: -0.015em !important;
    white-space: normal !important;
    overflow: hidden !important;
    text-overflow: clip !important;
    overflow-wrap: break-word !important;
    word-break: normal !important;
    max-width: 100% !important;
    min-width: 0 !important;
}
[data-testid="stMetricValue"] {
    width: 100%;
}
[data-testid="stMetricDelta"] {
    font-size: 0.76rem;
}
@media (max-width: 1100px) {
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] * {
        font-size: 1.15rem !important;
    }
}
@media (max-width: 700px) {
    [data-testid="stMetric"] { min-height: auto; }
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] * {
        font-size: 1.3rem !important;
    }
}
div[data-testid="stPlotlyChart"] {
    background: #ffffff;
    border: 1px solid var(--line);
    border-radius: 13px;
    padding: 0.35rem 0.4rem 0;
    box-shadow: 0 3px 12px rgba(26, 55, 82, 0.035);
}
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border: 1px solid var(--line);
    border-radius: 11px;
    overflow: hidden;
}
[data-testid="stExpander"] {
    background: #ffffff;
    border: 1px solid var(--line);
    border-radius: 11px;
}
div.stButton > button, div[data-testid="stFormSubmitButton"] > button {
    border-radius: 9px;
    font-weight: 700;
    min-height: 2.55rem;
    border: 1px solid #c9d8e5;
}
div.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
    background: #174d70;
    border-color: #174d70;
    color: #ffffff;
}
div.stButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
    border-color: #128078;
    color: #128078;
}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-testid="stTextArea"] textarea {
    border-radius: 9px;
}
hr {
    border-color: #dce5ee;
}
/* Website-style navigation with the preferred radio-circle controls */
.st-key-primary_nav_shell,
.st-key-secondary_nav_shell {
    background: #ffffff;
    border: 1px solid var(--line);
    border-radius: 15px;
    padding: 0.82rem 0.95rem 0.68rem;
    margin: 0.4rem 0 0.95rem;
    box-shadow: 0 5px 18px rgba(26, 55, 82, 0.055);
}
.st-key-primary_nav_shell [data-testid="stRadio"] > div[role="radiogroup"] {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.62rem;
    width: 100%;
}
.st-key-primary_nav_shell [data-testid="stRadio"] label {
    min-height: 2.8rem;
    width: 100%;
    justify-content: center;
    align-items: center;
    border-radius: 11px;
    background: #edf3f8;
    border: 1px solid #dbe5ee;
    padding: 0.62rem 0.58rem;
    color: #294d68;
    text-align: center;
}
.st-key-primary_nav_shell [data-testid="stRadio"] label:has(input:checked) {
    background: #173f5f;
    border-color: #173f5f;
    color: #ffffff;
    box-shadow: 0 4px 10px rgba(23, 63, 95, 0.16);
}
.st-key-primary_nav_shell [data-testid="stRadio"] label p {
    font-size: 0.92rem;
    font-weight: 750;
}
.st-key-secondary_nav_shell {
    background: #edf3f8;
    border: 1px solid #dce7ef;
    padding: 0.78rem 0.9rem 0.62rem;
    margin-top: 1rem;
    margin-bottom: 1.35rem;
    box-shadow: none;
}
.st-key-secondary_nav_shell [data-testid="stRadio"] > div[role="radiogroup"] {
    gap: 0.55rem;
    align-items: center;
    flex-wrap: wrap;
}
.st-key-secondary_nav_shell [data-testid="stRadio"] label {
    background: #ffffff;
    border: 1px solid #d7e2eb;
    border-radius: 9px;
    padding: 0.48rem 0.82rem;
    color: #45627a;
}
.st-key-secondary_nav_shell [data-testid="stRadio"] label:has(input:checked) {
    background: #d8eee9;
    border-color: #8bc4b7;
    color: #116b63;
    box-shadow: inset 0 -2px 0 #128078;
}
.st-key-secondary_nav_shell [data-testid="stRadio"] label p {
    font-size: 0.84rem;
    font-weight: 680;
}
.st-key-primary_nav_shell [data-testid="stRadio"] label p,
.st-key-secondary_nav_shell [data-testid="stRadio"] label p {
    color: inherit;
}
@media (max-width: 760px) {
    .st-key-primary_nav_shell [data-testid="stRadio"] > div[role="radiogroup"] {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .st-key-secondary_nav_shell [data-testid="stRadio"] > div[role="radiogroup"] {
        flex-wrap: wrap;
    }
    .st-key-primary_nav_shell,
    .st-key-secondary_nav_shell {
        padding: 0.55rem;
    }
}
.breadcrumb-bar {
    display: flex;
    align-items: center;
    gap: 0.48rem;
    flex-wrap: wrap;
    color: #71869a;
    font-size: 0.78rem;
    font-weight: 650;
    letter-spacing: 0.025em;
    padding: 0.15rem 0 0.55rem;
}
.breadcrumb-bar .crumb-current {
    color: #1b536c;
    font-weight: 800;
}
.source-note {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    background: #f4f8fb;
    border: 1px solid #dfe8ef;
    border-left: 3px solid #6d9bb2;
    border-radius: 8px;
    padding: 0.58rem 0.75rem;
    color: #5b7084;
    font-size: 0.78rem;
    line-height: 1.45;
    margin: 0.65rem 0 0.95rem;
}
.source-note strong {
    color: #365c75;
    white-space: nowrap;
}
.insight-card {
    min-height: 112px;
    background: linear-gradient(145deg, #ffffff 0%, #f5f9fb 100%);
    border: 1px solid #dce7ee;
    border-radius: 13px;
    padding: 0.95rem 1rem;
    box-shadow: 0 4px 14px rgba(26, 55, 82, 0.04);
}
.insight-card .insight-label {
    color: #678096;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    margin-bottom: 0.42rem;
}
.insight-card .insight-value {
    color: #143b59;
    font-size: 1.3rem;
    font-weight: 800;
    line-height: 1.15;
    margin-bottom: 0.25rem;
}
.insight-card .insight-detail {
    color: #667d90;
    font-size: 0.8rem;
    line-height: 1.4;
}
.portal-footer {
    background: #102b46;
    color: #d7e6ee;
    border-radius: 14px;
    padding: 1.05rem 1.25rem;
    margin-top: 1.6rem;
    font-size: 0.78rem;
    line-height: 1.55;
}
.portal-footer strong {
    color: #ffffff;
    font-size: 0.9rem;
}
.portal-footer .footer-muted {
    color: #a9c0ce;
    margin-top: 0.22rem;
}
div[data-testid="stDownloadButton"] > button {
    border-radius: 9px;
    border: 1px solid #c8d9e5;
    background: #ffffff;
    color: #244e6b;
    font-weight: 700;
    min-height: 2.45rem;
}
div[data-testid="stDownloadButton"] > button:hover {
    border-color: #128078;
    color: #128078;
}
.small-note {
    color: var(--muted);
    font-size: 0.88rem;
}
@media (max-width: 760px) {
    .ewaste-hero { padding: 1.1rem 1.05rem; border-radius: 14px; }
    .section-heading { align-items: flex-start; }
    .section-index { display: none; }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="ewaste-hero">
  <div class="eyebrow">Circular Economy · Tamil Nadu · India</div>
  <h1>♻️ E-Waste Reverse Logistics Control Tower</h1>
  <p>National intelligence, district infrastructure and operational planning in one workspace</p>
</div>
<div class="simulation-banner">
  <strong>ACADEMIC SIMULATION</strong> &nbsp; Centre balances, recycler capacity, distances and vehicle details are illustrative. No real dispatch is authorised by this dashboard.
</div>
""", unsafe_allow_html=True)

portal_template = go.layout.Template(
    layout=go.Layout(
        font=dict(family="Aptos, Segoe UI, Arial, sans-serif", size=12, color="#29445b"),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin=dict(l=38, r=24, t=68, b=42),
        title=dict(font=dict(size=17, color="#173a55"), x=0.02, xanchor="left"),
        xaxis=dict(
            showgrid=False, zeroline=False, linecolor="#dce5ee",
            tickfont=dict(color="#61788d"), title_font=dict(color="#36566e")
        ),
        yaxis=dict(
            showgrid=True, gridcolor="#edf2f6", zeroline=False,
            linecolor="#dce5ee", tickfont=dict(color="#61788d"),
            title_font=dict(color="#36566e")
        ),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, x=0,
            xanchor="left", title_text="", font=dict(size=11, color="#526b80")
        ),
        hoverlabel=dict(bgcolor="#102b46", bordercolor="#102b46", font=dict(color="#ffffff")),
        colorway=["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#332288", "#999933"],
    )
)
pio.templates["ewaste_portal"] = portal_template
px.defaults.template = "ewaste_portal"
px.defaults.color_discrete_sequence = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#332288", "#999933"]
px.defaults.color_continuous_scale = ["#e9f2f5", "#91c4bd", "#128078", "#102b46"]

# Section-wise navigation: website-style primary navigation with a
# focused secondary navigation row for each section.
with st.container(key="primary_nav_shell"):
    main_section = st.radio(
        "DASHBOARD SECTIONS",
        ["India Analysis", "Tamil Nadu", "Live Operations", "System Monitor"],
        horizontal=True,
        label_visibility="collapsed",
        key="main_dashboard_section",
    )

section_pages = {
    "India Analysis": {
        "Executive Overview": "Executive Overview",
        "National KPIs & Trends": "India E-Waste Analysis",
        "State-wise Comparison": "State-wise Comparison",
    },
    "Tamil Nadu": {
        "Tamil Nadu Overview": "Tamil Nadu Overview",
        "District Economic Analysis": "District Economic Analysis",
        "Recycler Network & Infrastructure": "Recycler Network & Infrastructure",
    },
    "Live Operations": {
        "Operational Overview": "Overview",
        "Add Collection Entry": "Add Collection Entry",
        "Update Inventory": "Update Inventory",
        "Collection Planning": "Collection Planning",
        "Recycler Allocation": "Recycler Allocation",
        "Transport Planning": "Transport Planning",
        "Email Alerts & Notifications": "Email Alerts",
        "Dispatch Approval": "Dispatch Approval",
        "Delivery Updates": "Delivery Updates",
        "Multi-LLM Analysis": "Multi-LLM Analysis",
    },
    "System Monitor": {
        "Audit Trail & Database": "Audit & Database",
    },
}

with st.container(key="secondary_nav_shell"):
    selected_label = st.radio(
        f"{main_section.upper()} — SELECT VIEW",
        list(section_pages[main_section].keys()),
        horizontal=True,
        key=f"subnav_v2_{main_section}",
    )
page = section_pages[main_section][selected_label]

section_descriptions = {
    "India Analysis": ("National performance", "Explore reported e-waste generation, recycling trends and state-wise processing."),
    "Tamil Nadu": ("District intelligence", "Review the 38-district economic profile, recycler directory and infrastructure coverage."),
    "Live Operations": ("Reverse logistics workspace", "Record collections, monitor inventory and create planning proposals with compliance controls."),
    "System Monitor": ("Data and activity oversight", "Review operational audit records, stock movements and database tables."),
}
section_icons = {
    "India Analysis": "🌐",
    "Tamil Nadu": "📍",
    "Live Operations": "🚚",
    "System Monitor": "🧭",
}
section_order = ["India Analysis", "Tamil Nadu", "Live Operations", "System Monitor"]
section_number = section_order.index(main_section) + 1
section_title, section_description = section_descriptions[main_section]
st.markdown(
    f'<div class="breadcrumb-bar"><span>HOME</span><span>›</span><span>{section_icons[main_section]} {main_section}</span><span>›</span><span class="crumb-current">{selected_label}</span></div>',
    unsafe_allow_html=True,
)
st.markdown(
    f"""<div class="section-heading">
      <div>
        <div class="section-kicker">{section_icons[main_section]} &nbsp; {main_section.upper()}</div>
        <h2>{section_title}</h2>
        <p>{section_description}</p>
      </div>
      <div class="section-index">SECTION {section_number:02d} / 04</div>
    </div>""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### ♻️ E-Waste Control Tower")
    st.caption("India analysis · Tamil Nadu · Live operations")
    st.divider()
    st.caption("DATABASE LOCATION")
    st.code(str(__import__('database.db',fromlist=['DB_PATH']).DB_PATH),language=None)
    if st.button("Refresh dashboard",use_container_width=True):
        st.rerun()

centres=get_centres(); inv=pd.DataFrame(centres)
inv["utilisation_pct"]=inv.apply(lambda r: (r.stock_kg/r.capacity_kg*100) if r.capacity_kg else 0,axis=1)
inv["status"]=inv.utilisation_pct.apply(lambda x:"BREACH" if x>=100 else ("WARNING" if x>=80 else "NORMAL"))

def load_public_csv(relative_path):
    path = ROOT / relative_path
    if not path.exists():
        st.error(f"Required analytical dataset not found: {relative_path}")
        return pd.DataFrame()
    return pd.read_csv(path)


def load_geojson(relative_path):
    path = ROOT / relative_path
    if not path.exists():
        st.error(f"Required district boundary file not found: {relative_path}")
        return None
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read district boundary file: {exc}")
        return None


def source_note(text):
    st.markdown(
        f'<div class="source-note"><strong>DATA SOURCE</strong><span>{text}</span></div>',
        unsafe_allow_html=True,
    )


def download_csv(dataframe, label, filename, key):
    if dataframe is not None and not dataframe.empty:
        st.download_button(
            label,
            data=dataframe.to_csv(index=False).encode("utf-8-sig"),
            file_name=filename,
            mime="text/csv",
            key=key,
            use_container_width=True,
        )

if page=="Executive Overview":
    st.header("E-Waste Intelligence Overview")
    st.caption("National snapshot of reported e-waste generation, recycling and state-wise processing.")

    national = load_public_csv("data/processed/national/national_generation_recycling.csv")
    states = load_public_csv("data/processed/national/state_ut_processing_5y.csv")
    if not national.empty:
        latest = national.sort_values("Financial_Year").iloc[-1]
        generated = float(latest["National_Ewaste_Generation_MT"])
        recycled = float(latest["National_Ewaste_Recycled_MT"])
        ratio = recycled / generated * 100 if generated else 0
        gap = generated - recycled
        st.markdown("#### India · National indicators")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("E-waste generated", f"{generated / 100000:,.2f} lakh MT", str(latest["Financial_Year"]))
        k2.metric("E-waste recycled", f"{recycled / 100000:,.2f} lakh MT")
        k3.metric("Recycled / generated", f"{ratio:.2f}%")
        k4.metric("Generation–recycling gap", f"{gap / 100000:,.2f} lakh MT")
        source_note("Rajya Sabha Unstarred Question No. 525, answered 4 December 2025. The generation–recycling difference is a subtraction of reported quantities; it is not a measure of uncollected or illegally handled waste.")

        trend = national.melt(
            id_vars="Financial_Year",
            value_vars=["National_Ewaste_Generation_MT", "National_Ewaste_Recycled_MT"],
            var_name="Measure",
            value_name="Quantity_MT",
        )
        trend["Measure"] = trend["Measure"].map({
            "National_Ewaste_Generation_MT": "Generated",
            "National_Ewaste_Recycled_MT": "Recycled",
        })
        national_fig = px.line(
            trend, x="Financial_Year", y="Quantity_MT", color="Measure",
            line_dash="Measure", symbol="Measure", markers=True,
            title="India · E-waste generation and recycling trend",
            labels={"Financial_Year": "Financial year", "Quantity_MT": "Quantity (MT)", "Measure": ""},
            color_discrete_map={"Generated": "#0072B2", "Recycled": "#D55E00"},
            line_dash_map={"Generated": "solid", "Recycled": "dash"},
            symbol_map={"Generated": "circle", "Recycled": "square"},
        )
        national_fig.update_traces(line=dict(width=3), marker=dict(size=8))
        national_fig.update_layout(height=370, hovermode="x unified", legend_title_text="")
        st.plotly_chart(national_fig, use_container_width=True)

    if not states.empty:
        state_col = "FY2024_25_MT"
        union_territories = {
            "Andaman & Nicobar Island", "Chandigarh", "DNH & DD", "Delhi",
            "Jammu & Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
        }
        state_ranked = states.loc[
            ~states["State_UT"].isin(union_territories),
            ["State_UT", state_col],
        ].copy()
        state_ranked[state_col] = pd.to_numeric(state_ranked[state_col], errors="coerce")
        state_ranked = (
            state_ranked.dropna(subset=[state_col])
            .sort_values(state_col, ascending=False)
            .reset_index(drop=True)
        )
        st.markdown("#### India · State-wise processing snapshot")
        st.caption("Top states by reported e-waste processing in FY 2024–25. This is a national comparison; district-level Tamil Nadu analysis is available under the Tamil Nadu section.")
        state_top = state_ranked.head(10).sort_values(state_col, ascending=True)
        state_fig = px.bar(
            state_top,
            x=state_col,
            y="State_UT",
            orientation="h",
            title="Top 10 states by reported e-waste processing · FY 2024–25",
            labels={state_col: "Reported processing (MT)", "State_UT": "State"},
            text=state_col,
            color_discrete_sequence=["#1D5B86"],
        )
        state_fig.update_traces(texttemplate="%{text:,.0f} MT", textposition="outside", cliponaxis=False)
        state_fig.update_layout(height=430, margin=dict(l=15, r=95, t=65, b=35), showlegend=False)
        st.plotly_chart(state_fig, use_container_width=True)
        source_note("State data source: Rajya Sabha Unstarred Question No. 525, answered 4 December 2025. Only states with numeric values for FY 2024–25 are ranked; Union Territories are excluded from this state-only comparison.")
        download_csv(state_ranked, "Download state ranking", "india_state_processing_ranking_fy2024_25.csv", "overview_state_rank_download")

    dl1, dl2 = st.columns(2)
    with dl1:
        download_csv(national, "Download national KPI data", "india_national_ewaste_kpis.csv", "overview_national_download")
    with dl2:
        download_csv(states, "Download state-wise data", "india_state_processing.csv", "overview_state_download")

    with st.expander("How to read this overview"):
        st.markdown(
            "- National figures show reported generation and recycling quantities.\n"
            "- State figures show reported processing quantities, not generation.\n"
            "- Tamil Nadu directory counts reflect the published Tamil Nadu Pollution Control Board (TNPCB) directory, not a live authorisation register.\n"
            "- Live reverse-logistics values elsewhere in this dashboard are explicitly marked as simulated."
        )

elif page=="India E-Waste Analysis":
    st.header("India E-Waste Analysis")
    national=load_public_csv("data/processed/national/national_generation_recycling.csv")
    if not national.empty:
        latest=national.sort_values("Financial_Year").iloc[-1]
        generated=float(latest["National_Ewaste_Generation_MT"])
        recycled=float(latest["National_Ewaste_Recycled_MT"])
        ratio=recycled/generated*100 if generated else 0
        gap=generated-recycled
        k1,k2,k3,k4=st.columns(4)
        k1.metric("E-waste generated", f"{generated/100000:,.2f} lakh MT")
        k2.metric("E-waste recycled", f"{recycled/100000:,.2f} lakh MT")
        k3.metric("Recycled / generated", f"{ratio:.2f}%")
        k4.metric("Generation–recycling gap", f"{gap/100000:,.2f} lakh MT")
        source_note("Rajya Sabha Unstarred Question No. 525, answered 4 December 2025. The difference is a simple subtraction, not a measure of uncollected or illegally handled waste.")
        download_csv(national, "Download national data CSV", "national_generation_recycling.csv", "national_page_download")
        st.subheader("National generation and recycling trend")
        trend=national.melt(id_vars="Financial_Year",value_vars=["National_Ewaste_Generation_MT","National_Ewaste_Recycled_MT"],var_name="Measure",value_name="Quantity_MT")
        trend["Measure"]=trend["Measure"].map({"National_Ewaste_Generation_MT":"Generated","National_Ewaste_Recycled_MT":"Recycled"})
        national_line = px.line(
            trend,
            x="Financial_Year",
            y="Quantity_MT",
            color="Measure",
            line_dash="Measure",
            symbol="Measure",
            markers=True,
            title="India e-waste: generation vs recycling",
            labels={"Financial_Year": "Financial year", "Quantity_MT": "Quantity (MT)", "Measure": ""},
            color_discrete_map={"Generated": "#0072B2", "Recycled": "#D55E00"},
            line_dash_map={"Generated": "solid", "Recycled": "dash"},
            symbol_map={"Generated": "circle", "Recycled": "square"},
        )
        national_line.update_traces(line=dict(width=3), marker=dict(size=9))
        national_line.update_layout(
            height=390,
            margin=dict(l=15, r=20, t=65, b=35),
            legend_title_text="",
            hovermode="x unified",
        )
        st.plotly_chart(national_line, use_container_width=True)
        st.plotly_chart(px.bar(national,x="Financial_Year",y="Recycled_as_percent_of_generated",title="Recycling as a percentage of reported generation",labels={"Recycled_as_percent_of_generated":"Percentage (%)"},text_auto=".1f"),use_container_width=True)
        with st.expander("View national source data"):
            st.dataframe(national,use_container_width=True,hide_index=True)

elif page=="State-wise Comparison":
    st.header("State-wise E-Waste Processing")
    states=load_public_csv("data/processed/national/state_ut_processing_5y.csv")
    if not states.empty:
        years={"2020–21":"FY2020_21_MT","2021–22":"FY2021_22_MT","2022–23":"FY2022_23_MT","2023–24":"FY2023_24_MT","2024–25":"FY2024_25_MT"}
        year_label=st.selectbox("Financial year",list(years.keys()),index=4)
        col=years[year_label]
        plot=states[["State_UT",col,"Missing_Data_Interpretation"]].copy()
        plot[col]=pd.to_numeric(plot[col],errors="coerce")
        plot=plot.dropna(subset=[col]).sort_values(col,ascending=False)
        st.metric("States / UTs with reported values",f"{len(plot)}",f"FY {year_label}")
        source_note("Source: Rajya Sabha Unstarred Question No. 525, answered 4 December 2025. A dash means information was not provided; it is not treated as zero.")
        st.plotly_chart(px.bar(plot.head(15),x=col,y="State_UT",orientation="h",title=f"Top 15 states/UTs by reported e-waste processing — FY {year_label}",labels={col:"Reported processing (MT)","State_UT":"State / UT"}),use_container_width=True)

        st.markdown("---")
        st.subheader("Tamil Nadu vs Top 5 States")
        st.caption(f"Comparison peers are selected dynamically from the five highest-reporting states in FY {year_label}. Tamil Nadu is always included, even when it is outside the top five.")

        union_territories = {
            "Andaman & Nicobar Island", "Chandigarh", "DNH & DD", "Delhi",
            "Jammu & Kashmir", "Ladakh", "Lakshadweep", "Puducherry"
        }
        state_ranked = states.loc[~states["State_UT"].isin(union_territories), ["State_UT", col]].copy()
        state_ranked[col] = pd.to_numeric(state_ranked[col], errors="coerce")
        state_ranked = state_ranked.dropna(subset=[col]).sort_values(col, ascending=False).reset_index(drop=True)
        comparison_export = plot[["State_UT", col]].copy()

        tamil_nadu_row = state_ranked[state_ranked["State_UT"] == "Tamil Nadu"]
        if not tamil_nadu_row.empty:
            tamil_nadu_value = float(tamil_nadu_row.iloc[0][col])
            tamil_nadu_rank = int(tamil_nadu_row.index[0]) + 1
            top_state = state_ranked.iloc[0]
            peer_states = state_ranked[state_ranked["State_UT"] != "Tamil Nadu"].head(5)["State_UT"].tolist()
            comparison_names = peer_states + ["Tamil Nadu"]
            comparison = state_ranked[state_ranked["State_UT"].isin(comparison_names)].copy()
            comparison["Group"] = comparison["State_UT"].apply(
                lambda name: "Tamil Nadu" if name == "Tamil Nadu" else "Top 5 states"
            )
            comparison["Value_Label"] = comparison[col].map(lambda value: f"{value:,.2f}")
            comparison_bar = comparison.sort_values(col, ascending=True)
            color_map = {"Top 5 states": "#1d5b86", "Tamil Nadu": "#128078"}
            bar_fig = px.bar(
                comparison_bar,
                x=col,
                y="State_UT",
                orientation="h",
                color="Group",
                text="Value_Label",
                title=f"Tamil Nadu and five leading states — reported processing, FY {year_label}",
                labels={col: "Reported processing (MT)", "State_UT": "State"},
                color_discrete_map=color_map,
                category_orders={"State_UT": comparison_bar["State_UT"].tolist()},
            )
            bar_fig.update_traces(textposition="outside", cliponaxis=False)
            bar_fig.update_layout(
                height=440,
                margin=dict(l=15, r=85, t=65, b=35),
                legend_title_text="",
                xaxis_title="Reported processing (MT)",
                yaxis_title="",
            )

            m1, m2, m3 = st.columns(3)
            m1.metric("Tamil Nadu processing", f"{tamil_nadu_value:,.2f} MT")
            m2.metric("Tamil Nadu state rank", f"{tamil_nadu_rank} of {len(state_ranked)}")
            m3.metric("Leading state", str(top_state["State_UT"]))

            st.plotly_chart(bar_fig, use_container_width=True)

            trend_columns = list(years.values())
            trend = states.loc[
                states["State_UT"].isin(comparison_names),
                ["State_UT"] + trend_columns
            ].copy()
            for year_col in trend_columns:
                trend[year_col] = pd.to_numeric(trend[year_col], errors="coerce")
            trend = trend.melt(
                id_vars="State_UT",
                value_vars=trend_columns,
                var_name="Financial_Year",
                value_name="Processing_MT",
            ).dropna(subset=["Processing_MT"])
            reverse_years = {value: label for label, value in years.items()}
            trend["Financial_Year"] = trend["Financial_Year"].map(reverse_years)
            # Use a colour-blind-friendly, high-contrast palette. Also vary
            # dash patterns and marker shapes so series remain distinguishable
            # in screenshots, projectors and greyscale printouts.
            peer_palette = ["#0072B2", "#E69F00", "#D55E00", "#CC79A7", "#56B4E9"]
            peer_dashes = ["dash", "dot", "dashdot", "longdash", "longdashdot"]
            peer_symbols = ["square", "diamond", "cross", "x", "triangle-up"]
            line_colors = {name: peer_palette[i] for i, name in enumerate(peer_states)}
            line_dashes = {name: peer_dashes[i] for i, name in enumerate(peer_states)}
            line_symbols = {name: peer_symbols[i] for i, name in enumerate(peer_states)}
            line_colors["Tamil Nadu"] = "#009E73"
            line_dashes["Tamil Nadu"] = "solid"
            line_symbols["Tamil Nadu"] = "circle"
            trend_fig = px.line(
                trend,
                x="Financial_Year",
                y="Processing_MT",
                color="State_UT",
                line_dash="State_UT",
                symbol="State_UT",
                markers=True,
                title="Five-year reported e-waste processing trend",
                labels={
                    "Financial_Year": "Financial year",
                    "Processing_MT": "Reported processing (MT)",
                    "State_UT": "State",
                },
                color_discrete_map=line_colors,
                line_dash_map=line_dashes,
                symbol_map=line_symbols,
            )
            for series in trend_fig.data:
                emphasis = series.name == "Tamil Nadu"
                series.line.width = 3.6 if emphasis else 2.5
                series.marker.size = 10 if emphasis else 8
            trend_fig.update_layout(
                height=460,
                margin=dict(l=15, r=25, t=65, b=35),
                legend_title_text="",
                yaxis_title="Reported processing (MT)",
                hovermode="x unified",
            )
            st.plotly_chart(trend_fig, use_container_width=True)

            display_columns = ["State_UT"] + trend_columns
            comparison_table = states.loc[
                states["State_UT"].isin(comparison_names), display_columns
            ].copy()
            for year_col in trend_columns:
                comparison_table[year_col] = pd.to_numeric(comparison_table[year_col], errors="coerce")
            comparison_table.insert(1, "Rank in selected year", comparison_table["State_UT"].map(
                state_ranked.reset_index().set_index("State_UT")["index"].add(1)
            ))
            comparison_table = comparison_table.sort_values("Rank in selected year")
            comparison_export = comparison_table.copy()
            st.subheader("Five-year comparison table")
            st.dataframe(comparison_table, use_container_width=True, hide_index=True)
            st.caption("Ranking excludes Union Territories and includes only states with a reported numeric value for the selected year. A dash in the source is treated as missing information, not zero.")
        else:
            st.warning(f"Tamil Nadu has no reported processing value for FY {year_label}, so a state ranking cannot be calculated for that year.")

        st.caption("A dash in the source means information was not provided. It is not treated as zero. Values are reported processing quantities, not e-waste generation or a measure of recycling efficiency.")
        download_csv(comparison_export, "Download selected state comparison", "state_processing_comparison.csv", "state_compare_download")
        download_csv(states, "Download all state / UT records", "state_ut_processing_5y.csv", "state_all_download")
        with st.expander("View all state / UT records"):
            st.dataframe(states,use_container_width=True,hide_index=True)

elif page=="Tamil Nadu Overview":
    st.header("Tamil Nadu E-Waste Overview")
    rec = load_public_csv("data/processed/tamil_nadu_recyclers/e_waste_recyclers.csv")
    gddp = load_public_csv("data/processed/tamil_nadu/gddp_master_38.csv")
    coords = load_public_csv("data/processed/tamil_nadu/district_map_reference_points.csv")

    if not rec.empty and not gddp.empty and not coords.empty:
        clean_rec = rec.copy()
        clean_rec["District_Clean"] = clean_rec["District_as_Published"].replace({
            "Tiruvallur": "Thiruvallur",
            "Tiruvannamalai": "Thiruvannamalai",
        })
        district_counts = clean_rec.groupby("District_Clean").size().reset_index(name="Directory_Entries")
        latest_gddp_col = "GDDP_Current_RsLakh_2023-24_Provisional"
        coverage = gddp[["District", latest_gddp_col]].merge(
            district_counts, left_on="District", right_on="District_Clean", how="left"
        ).merge(coords, on="District", how="left")
        coverage["Directory_Entries"] = coverage["Directory_Entries"].fillna(0).astype(int)
        coverage["Directory_Status"] = coverage["Directory_Entries"].apply(
            lambda value: "Listed entries" if value > 0 else "No directory entry"
        )
        coverage["Map_Marker_Size"] = 8 + coverage["Directory_Entries"] * 1.35
        coverage["GDDP_Current_RsLakh"] = pd.to_numeric(coverage[latest_gddp_col], errors="coerce")

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Current districts", f"{gddp['District'].nunique()}")
        k2.metric("Tamil Nadu Pollution Control Board (TNPCB) directory entries", f"{len(rec)}")
        k3.metric("Districts with entries", f"{int((coverage['Directory_Entries'] > 0).sum())}")
        k4.metric("Districts without entries", f"{int((coverage['Directory_Entries'] == 0).sum())}")

        st.subheader("District map · recycler-directory coverage")
        boundary_geojson = load_geojson("data/processed/tamil_nadu/tamil_nadu_district_boundaries_simplified.geojson")
        if boundary_geojson:
            # Restore the previously working Folium GeoJSON renderer.
            import folium
            from streamlit_folium import st_folium
            from branca.colormap import LinearColormap

            district_values = coverage.set_index("District").to_dict("index")
            map_geojson = json.loads(json.dumps(boundary_geojson))
            for feature in map_geojson.get("features", []):
                district_name = feature.get("properties", {}).get("District")
                district_row = district_values.get(district_name, {})
                feature.setdefault("properties", {})["Directory_Entries"] = int(
                    district_row.get("Directory_Entries", 0) or 0
                )
                feature["properties"]["Directory_Status"] = district_row.get(
                    "Directory_Status", "No directory entry"
                )

            max_entries = max(int(coverage["Directory_Entries"].max()), 1)
            colour_scale = LinearColormap(
                colors=["#D9F0EE", "#91D5CF", "#48B6B0", "#168A91", "#07546B"],
                vmin=1,
                vmax=max_entries,
            )
            no_entry_colour = "#DCE3EB"
            listed_count = int((coverage["Directory_Entries"] > 0).sum())
            unlisted_count = int((coverage["Directory_Entries"] == 0).sum())
            total_directory_entries = int(coverage["Directory_Entries"].fillna(0).sum())
            tn_map = folium.Map(
                location=[10.75, 78.25],
                zoom_start=7,
                tiles=None,
                control_scale=True,
                prefer_canvas=True,
                width="100%",
                height=760,
                scrollWheelZoom=True,
            )
            # Keep the map focused on Tamil Nadu only; do not show neighbouring states.
            from branca.element import Element
            tn_map.get_root().html.add_child(Element(
                "<style>.leaflet-container { background: #F3F6FA !important; }</style>"
            ))

            district_layer = folium.GeoJson(
                map_geojson,
                name="Tamil Nadu districts",
                style_function=lambda feature: {
                    "fillColor": (
                        no_entry_colour
                        if int(feature["properties"].get("Directory_Entries", 0) or 0) == 0
                        else colour_scale(int(feature["properties"].get("Directory_Entries", 0) or 0))
                    ),
                    "color": "#FFFFFF",
                    "weight": 2.2,
                    "fillOpacity": 0.96,
                },
                highlight_function=lambda feature: {
                    "weight": 3.2,
                    "color": "#102F46",
                    "fillOpacity": 1.0,
                },
                tooltip=folium.GeoJsonTooltip(
                    fields=["District", "Directory_Entries", "Directory_Status"],
                    aliases=[
                        "District",
                        "Tamil Nadu Pollution Control Board (TNPCB) entries",
                        "Directory status",
                    ],
                    sticky=True,
                    localize=True,
                ),
                popup=folium.GeoJsonPopup(
                    fields=["District", "Directory_Entries", "Directory_Status"],
                    aliases=["District", "TNPCB entries", "Directory status"],
                    localize=True,
                ),
                smooth_factor=0.5,
            ).add_to(tn_map)
            # Add district labels with deliberate offsets so nearby districts remain readable.
            # Offsets are geographic display positions; connector lines point back to district centroids.
            reference_lookup = (
                coords.dropna(subset=["Latitude", "Longitude"])
                .set_index("District")[["Latitude", "Longitude"]]
                .to_dict("index")
            )
            marker_offsets = {
                # Northern cluster
                "Thiruvallur": (0.58, 0.30),
                "Chennai": (0.05, 1.02),
                "Kancheepuram": (-0.35, 1.08),
                "Chengalpattu": (-0.78, 0.82),
                "Thiruvannamalai": (-0.48, -0.88),
                "Vellore": (0.48, -0.90),
                # Western cluster
                "Coimbatore": (-0.34, -0.95),
                "Tiruppur": (0.20, 0.82),
                # Remaining labels
                "Namakkal": (0.34, 0.15),
                "Sivagangai": (-0.12, 0.38),
                "Tirunelveli": (-0.10, -0.38),
            }
            label_locations = []
            for feature in map_geojson.get("features", []):
                props = feature.get("properties", {})
                district_name = props.get("District", "District")
                entry_count = int(props.get("Directory_Entries", 0) or 0)
                if entry_count <= 0:
                    continue
                reference_point = reference_lookup.get(district_name)
                if not reference_point:
                    continue
                base_lat = float(reference_point["Latitude"])
                base_lon = float(reference_point["Longitude"])
                offset_lat, offset_lon = marker_offsets.get(district_name, (0.0, 0.0))
                marker_lat = base_lat + offset_lat
                marker_lon = base_lon + offset_lon

                if offset_lat or offset_lon:
                    folium.PolyLine(
                        locations=[[base_lat, base_lon], [marker_lat, marker_lon]],
                        color="#36596D",
                        weight=1.2,
                        opacity=0.7,
                        dash_array="3, 4",
                        interactive=False,
                    ).add_to(tn_map)

                label_width = max(112, min(176, 20 + len(district_name) * 7))
                folium.Marker(
                    location=[marker_lat, marker_lon],
                    icon=folium.DivIcon(
                        html=(
                            "<div style='white-space:nowrap;background:#123F59;color:#fff;"
                            "border:2px solid #fff;border-radius:16px;padding:5px 10px;"
                            "display:inline-flex;align-items:center;justify-content:center;"
                            "font-size:11px;font-weight:700;line-height:16px;"
                            "box-shadow:0 2px 8px rgba(15,35,55,.22);'>"
                            f"{district_name} <span style='margin-left:7px;color:#BFECE5;'>"
                            f"{entry_count}</span></div>"
                        ),
                        icon_size=(label_width, 30),
                        icon_anchor=(label_width // 2, 15),
                    ),
                    tooltip=f"{district_name}: {entry_count} Tamil Nadu Pollution Control Board directory entries",
                    interactive=True,
                ).add_to(tn_map)
                label_locations.append([marker_lat, marker_lon])

            # Fit the viewport to both the district polygons and offset labels so none are clipped.
            district_bounds = district_layer.get_bounds()
            all_latitudes = [district_bounds[0][0], district_bounds[1][0]] + [p[0] for p in label_locations]
            all_longitudes = [district_bounds[0][1], district_bounds[1][1]] + [p[1] for p in label_locations]
            tn_map.fit_bounds(
                [[min(all_latitudes), min(all_longitudes)], [max(all_latitudes), max(all_longitudes)]],
                padding=(90, 90),
                max_zoom=8,
            )

            folium.LayerControl(collapsed=True).add_to(tn_map)

            map_spacer_left, map_display, map_spacer_right = st.columns([1, 2.4, 1])
            with map_display:
                with st.container(border=True):
                    st.markdown(
                        "<div style='text-align:center;padding:4px 0 12px 0;'>"
                        "<div style='font-size:20px;font-weight:750;color:#173B55;'>Tamil Nadu · District recycler coverage</div>"
                        "<div style='font-size:12px;color:#687B8D;margin-top:3px;'>TNPCB recycler-directory entries by district</div>"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    k1, k2, k3 = st.columns(3)
                    k1.metric("Districts with entries", f"{listed_count} / {len(coverage)}")
                    k2.metric("Directory entries", f"{total_directory_entries:,}")
                    k3.metric("No listed entry", f"{unlisted_count} districts")
                    st_folium(
                        tn_map,
                        width=760,
                        height=760,
                        use_container_width=False,
                        returned_objects=[],
                        key="tn_folium_district_map_final",
                    )
                    st.markdown(
                        "<div style='display:flex;justify-content:center;align-items:center;"
                        "gap:12px;flex-wrap:wrap;font-size:13px;color:#526579;padding:8px 0;'>"
                        "<span style='display:flex;align-items:center;gap:5px;'>"
                        "<span style='width:14px;height:14px;background:#C9D3DE;border:1px solid #fff;display:inline-block;'></span>"
                        "No directory entry</span><span>Listed districts:</span>"
                        "<span style='width:150px;height:12px;border-radius:3px;display:inline-block;"
                        "background:linear-gradient(90deg,#D9F0EE,#91D5CF,#48B6B0,#168A91,#07546B);'></span>"
                        "<span>Low to high entries</span></div>",
                        unsafe_allow_html=True,
                    )
                st.caption(
                    "Districts with no Tamil Nadu Pollution Control Board (TNPCB) directory entry are grey; "
                    "listed districts are shaded from light to dark teal by entry count."
                )



            selected_map_district = st.selectbox(
                "Inspect a district",
                sorted(coverage["District"].tolist()),
                index=sorted(coverage["District"].tolist()).index("Chennai") if "Chennai" in coverage["District"].tolist() else 0,
                key="tn_map_district_selector",
            )
            selected_map_row = coverage.loc[coverage["District"] == selected_map_district].iloc[0]
            d1, d2, d3 = st.columns(3)
            d1.metric("Directory entries", f"{int(selected_map_row['Directory_Entries'])}")
            gddp_crore = float(selected_map_row["GDDP_Current_RsLakh"]) / 100 if pd.notna(selected_map_row["GDDP_Current_RsLakh"]) else float("nan")
            d2.metric("GDDP · FY 2023–24", f"₹{gddp_crore:,.2f} crore" if pd.notna(gddp_crore) else "—")
            d3.metric("Directory status", str(selected_map_row["Directory_Status"]))
            source_note("Map source: datta07/INDIAN-SHAPEFILES, TAMIL NADU_DISTRICTS.geojson (MIT License; attribution is documented in MAP_DATA_ATTRIBUTION.md). Boundaries are simplified for display and contain mixed reference vintages (2011, 2019–20 and 2022). Directory counts are from the Tamil Nadu Pollution Control Board (TNPCB) directory published in September 2025, with status stated as of 31 August 2025; these are not facility locations or live authorisation records.")
        else:
            st.warning("The district boundary layer could not be loaded. Check data/processed/tamil_nadu/tamil_nadu_district_boundaries_simplified.geojson.")

        st.subheader("Recycler-directory concentration")
        left, right = st.columns([1.2, 0.8])
        with left:
            top_coverage = coverage.nlargest(10, "Directory_Entries").sort_values("Directory_Entries", ascending=True)
            coverage_chart = px.bar(
                top_coverage,
                x="Directory_Entries",
                y="District",
                orientation="h",
                color="Directory_Status",
                title="Top 10 districts by Tamil Nadu Pollution Control Board (TNPCB) directory entries",
                color_discrete_map={"Listed entries": "#128078", "No directory entry": "#A8B8C5"},
                labels={"Directory_Entries": "Directory entries", "District": "District", "Directory_Status": "Coverage"},
                text="Directory_Entries",
            )
            coverage_chart.update_traces(textposition="outside", cliponaxis=False)
            coverage_chart.update_layout(height=440, legend_title_text="", margin=dict(l=15, r=35, t=65, b=35))
            st.plotly_chart(coverage_chart, use_container_width=True)
        with right:
            districts_with_entries = int((coverage["Directory_Entries"] > 0).sum())
            districts_without_entries = int((coverage["Directory_Entries"] == 0).sum())
            st.markdown(
                f'<div class="insight-card"><div class="insight-label">Coverage reading</div><div class="insight-value">{districts_with_entries} of {len(coverage)} districts</div><div class="insight-detail">Have entries in the published Tamil Nadu Pollution Control Board (TNPCB) recycler directory. The other {districts_without_entries} have no entry in this particular directory; this does not establish that recycling activity is absent.</div></div>',
                unsafe_allow_html=True,
            )
            st.markdown("<br>", unsafe_allow_html=True)
            download_csv(coverage[["District", "Directory_Entries", "Directory_Status", "GDDP_Current_RsLakh", "Boundary_Reference_Year"]], "Download district coverage CSV", "tn_district_recycler_coverage.csv", "tn_coverage_download")
            download_csv(rec, "Download Tamil Nadu Pollution Control Board (TNPCB) directory records", "tnpcb_recycler_directory.csv", "tn_recycler_directory_download")

        with st.expander("View all 38 district coverage records"):
            st.dataframe(
                coverage[["District", "Directory_Entries", "Directory_Status", "GDDP_Current_RsLakh", "Boundary_Reference_Year"]].sort_values(["Directory_Entries", "District"], ascending=[False, True]),
                use_container_width=True,
                hide_index=True,
            )
        st.caption("GDDP values are FY 2023–24 provisional, at current prices. They are an economic indicator and are not used as a proxy for e-waste generation.")
    else:
        st.warning("The Tamil Nadu Pollution Control Board (TNPCB) directory, GDDP file or 38-district reference-point file could not be loaded. Check the repository data files.")

elif page=="District Economic Analysis":
    st.header("Tamil Nadu District Economic Analysis")
    st.markdown("**GDDP = Gross District Domestic Product.** It measures the value of goods and services produced within a district during a financial year.")
    gddp = load_public_csv("data/processed/tamil_nadu/gddp_master_38.csv")
    if not gddp.empty:
        metric = st.radio(
            "Gross District Domestic Product (GDDP) measure",
            ["Current prices", "Constant prices (2011–12 base)"],
            horizontal=True,
            key="gddp_measure",
        )
        prefix = "GDDP_Current_RsLakh_" if metric == "Current prices" else "GDDP_Constant2011_12_RsLakh_"
        year_cols = {
            "2020–21": prefix + "2020-21",
            "2021–22": prefix + "2021-22",
            "2022–23": prefix + "2022-23",
            "2023–24 (provisional)": prefix + "2023-24_Provisional",
        }
        for value_col in year_cols.values():
            gddp[value_col] = pd.to_numeric(gddp[value_col], errors="coerce")

        districts = sorted(gddp["District"].dropna().unique().tolist())
        selected_district = st.selectbox(
            "Select a district for its economic profile",
            districts,
            index=districts.index("Chennai") if "Chennai" in districts else 0,
            key="gddp_district_profile",
        )
        selected_row = gddp.loc[gddp["District"] == selected_district].iloc[0]
        latest_label = list(year_cols.keys())[-1]
        latest_col = year_cols[latest_label]
        previous_col = year_cols[list(year_cols.keys())[-2]]
        latest_value = float(selected_row[latest_col])
        previous_value = float(selected_row[previous_col])
        growth = ((latest_value / previous_value) - 1) * 100 if previous_value else float("nan")
        ranked = gddp[["District", latest_col, "Data_Status"]].dropna().sort_values(latest_col, ascending=False).reset_index(drop=True)
        selected_rank = int(ranked.index[ranked["District"] == selected_district][0]) + 1

        st.markdown(f"#### {selected_district} · district profile")
        p1, p2, p3 = st.columns(3)
        p1.metric(f"GDDP · {latest_label}", f"₹{latest_value / 100:,.2f} crore")
        p2.metric("Change from previous year", f"{growth:+.2f}%" if pd.notna(growth) else "—")
        p3.metric("District rank", f"{selected_rank} of {len(ranked)}")

        profile = pd.DataFrame({
            "Financial_Year": list(year_cols.keys()),
            "GDDP_RsLakh": [float(selected_row[value_col]) for value_col in year_cols.values()],
        })
        profile_fig = px.line(
            profile,
            x="Financial_Year",
            y="GDDP_RsLakh",
            markers=True,
            title=f"{selected_district} · GDDP trend ({metric.lower()})",
            labels={"Financial_Year": "Financial year", "GDDP_RsLakh": "GDDP (₹ lakh)"},
            color_discrete_sequence=["#128078"],
        )
        profile_fig.update_traces(line=dict(width=3), marker=dict(size=9))
        profile_fig.update_layout(height=350, showlegend=False)
        st.plotly_chart(profile_fig, use_container_width=True)

        st.subheader(f"Top 10 districts · {latest_label}")
        top = ranked.head(10).sort_values(latest_col, ascending=True)
        rank_fig = px.bar(
            top,
            x=latest_col,
            y="District",
            orientation="h",
            title=f"Highest GDDP districts · {metric.lower()}",
            labels={latest_col: "GDDP (₹ lakh)", "District": "District"},
            color_discrete_sequence=["#1D5B86"],
        )
        rank_fig.update_layout(height=460, showlegend=False)
        st.plotly_chart(rank_fig, use_container_width=True)

        st.subheader("Full district ranking")
        st.dataframe(ranked, use_container_width=True, hide_index=True)
        exp1, exp2 = st.columns(2)
        with exp1:
            download_csv(ranked, "Download district ranking", "tn_district_gddp_ranking.csv", "gddp_ranking_download")
        with exp2:
            download_csv(profile, "Download selected district trend", f"{selected_district.lower().replace(' ', '_')}_gddp_trend.csv", "gddp_profile_download")
        source_note("Source: Tamil Nadu district GDDP dataset included in this project. FY 2023–24 is provisional. Current-price and constant-price series are kept separate; the constant-price series uses a 2011–12 base year. Historical 32-district data is not merged into the current 38-district series.")

elif page=="Recycler Network & Infrastructure":
    st.header("Tamil Nadu Recycler Network & Infrastructure Gaps")
    rec=load_public_csv("data/processed/tamil_nadu_recyclers/e_waste_recyclers.csv")
    gddp=load_public_csv("data/processed/tamil_nadu/gddp_master_38.csv")
    if not rec.empty and not gddp.empty:
        rec["District_Clean"]=rec["District_as_Published"].replace({"Tiruvallur":"Thiruvallur","Tiruvannamalai":"Thiruvannamalai"})
        counts=rec.groupby("District_Clean").size().reset_index(name="Directory_Entries")
        coverage=gddp[["District"]].drop_duplicates().merge(counts,left_on="District",right_on="District_Clean",how="left")
        coverage["Directory_Entries"]=coverage["Directory_Entries"].fillna(0).astype(int)
        coverage["Directory_Status"]=coverage["Directory_Entries"].apply(lambda x:"Listed entries" if x>0 else "No listed entries")
        a,b=st.columns(2)
        a.metric("Districts with no listed entries",int((coverage.Directory_Entries==0).sum()))
        b.metric("Largest district directory count",int(coverage.Directory_Entries.max()))
        top_coverage = coverage.nlargest(10, "Directory_Entries").sort_values("Directory_Entries", ascending=True)
        network_fig = px.bar(
            top_coverage,
            x="Directory_Entries",
            y="District",
            orientation="h",
            color="Directory_Status",
            text="Directory_Entries",
            title="Top 10 districts by recycler-directory entries",
            color_discrete_map={"Listed entries": "#128078", "No listed entries": "#A8B8C5"},
            labels={"Directory_Entries": "Directory entries", "District": "District", "Directory_Status": "Coverage"},
        )
        network_fig.update_traces(textposition="outside", cliponaxis=False)
        network_fig.update_layout(height=440, legend_title_text="", margin=dict(l=15, r=35, t=65, b=35))
        st.plotly_chart(network_fig, use_container_width=True)
        st.caption("The chart shows the 10 districts with the highest directory counts. Full district coverage is retained in the downloadable file.")
        with st.expander("View all 38 district coverage records"):
            st.dataframe(coverage[["District","Directory_Entries","Directory_Status"]].sort_values(["Directory_Entries","District"],ascending=[False,True]),use_container_width=True,hide_index=True)
        st.subheader("Directory records")
        st.dataframe(rec[["Serial_No","Recycler_Name_as_Published","District_as_Published","Registered_Address_as_Published","Current_Authorisation_Verified","Notes"]],use_container_width=True,hide_index=True)
        st.warning("This is a directory-based coverage analysis, not a verified live map of authorised facilities. Current authorisation, operating status, capacity and exact coordinates are not established by this dataset.")
        dl1, dl2 = st.columns(2)
        with dl1:
            download_csv(coverage, "Download 38-district coverage", "tn_recycler_coverage_38_districts.csv", "network_coverage_download")
        with dl2:
            download_csv(rec, "Download recycler directory", "tnpcb_recycler_directory.csv", "network_directory_download")
        source_note("Tamil Nadu Pollution Control Board (TNPCB) Recyclers Directory, published September 2025; status stated as of 31 August 2025. Directory entries are not a verified live count of currently authorised recyclers.")

elif page=="Overview":
    total = float(inv.stock_kg.sum())
    capacity = float(inv.capacity_kg.sum())
    utilisation = total / capacity * 100 if capacity else 0.0
    normal_count = int((inv["status"] == "NORMAL").sum())
    warning_count = int((inv["status"] == "WARNING").sum())
    breach_count = int((inv["status"] == "BREACH").sum())
    trips_df = table_df(
        "SELECT trip_id,centre_id,recycler_name,quantity_kg,compliance_status,dispatch_status,approval_status,delivery_status,data_status FROM transport_trips ORDER BY created_at DESC"
    )
    blocked_count = 0
    pending_review_count = 0
    if not trips_df.empty:
        blocked_count = int((trips_df["dispatch_status"].astype(str) != "AUTHORISED").sum())
        pending_review_count = int(trips_df["approval_status"].astype(str).str.contains("PENDING", case=False, na=False).sum())

    st.markdown("#### Live operations · network status")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Current inventory", f"{total:,.0f} kg")
    c2.metric("Combined capacity", f"{capacity:,.0f} kg")
    c3.metric("Network utilisation", f"{utilisation:.1f}%")
    c4.metric("Dispatch proposals not authorised", f"{blocked_count}")

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Normal centres", normal_count)
    s2.metric("Warning centres", warning_count)
    s3.metric("Capacity breaches", breach_count)
    s4.metric("Pending human reviews", pending_review_count)

    if breach_count:
        st.error(f"{breach_count} simulated collection centre(s) currently exceed their stated storage capacity.")
    if blocked_count:
        st.warning(f"{blocked_count} transport proposal(s) remain blocked or unauthorised. The dashboard does not permit dispatch while recycler authorisation and operational data remain unverified.")

    st.subheader("Collection-centre capacity")
    utilisation_fig = px.bar(
        inv.sort_values("utilisation_pct", ascending=False),
        x="centre_name",
        y="utilisation_pct",
        color="status",
        title="Storage utilisation by collection centre",
        text_auto=".1f",
        color_discrete_map={"NORMAL": "#128078", "WARNING": "#E69F00", "BREACH": "#C44536"},
        category_orders={"status": ["NORMAL", "WARNING", "BREACH"]},
        labels={"centre_name": "Collection centre", "utilisation_pct": "Capacity utilisation (%)", "status": "Status"},
    )
    utilisation_fig.add_hline(y=100, line_dash="dash", line_color="#C44536", annotation_text="100% capacity")
    utilisation_fig.update_layout(height=390, showlegend=True, legend_title_text="")
    st.plotly_chart(utilisation_fig, use_container_width=True)

    left, right = st.columns([1.15, 0.85])
    with left:
        st.subheader("Centre-level inventory")
        inventory_view = inv[["centre_id", "centre_name", "stock_kg", "capacity_kg", "utilisation_pct", "status"]].copy()
        st.dataframe(inventory_view, use_container_width=True, hide_index=True)
        download_csv(inventory_view, "Download inventory status", "simulated_centre_inventory.csv", "ops_inventory_download")
    with right:
        st.subheader("Transport and review queue")
        if trips_df.empty:
            st.info("No transport proposals have been generated yet.")
        else:
            st.dataframe(trips_df.head(12), use_container_width=True, hide_index=True)
            download_csv(trips_df, "Download transport proposals", "simulated_transport_proposals.csv", "ops_trips_download")
        st.caption("All operating balances, recycler capacity and fleet information shown in this section are academic simulation data.")

    st.subheader("Recent operational activity")
    audit_view = table_df("SELECT created_at,action,entity_type,entity_id,details,actor FROM audit_log ORDER BY audit_id DESC LIMIT 15")
    st.dataframe(audit_view, use_container_width=True, hide_index=True)
    download_csv(audit_view, "Download recent audit activity", "recent_operations_audit.csv", "ops_audit_download")

elif page=="Add Collection Entry":
    st.subheader("Record incoming e-waste collection")
    with st.form("collection_entry"):
        centre=st.selectbox("Collection centre",inv.centre_name.tolist()); qty=st.number_input("Quantity received (kg)",min_value=0.1,max_value=100000.0,value=50.0,step=1.0)
        d=st.date_input("Collection date",value=date.today()); ref=st.text_input("Collection reference / receipt no."); notes=st.text_area("Notes")
        confirm=st.checkbox("I confirm this is an academic/simulated entry")
        submit=st.form_submit_button("Save collection entry",type="primary")
    if submit:
        if not confirm: st.error("Confirm the data status before saving.")
        else:
            try:
                cid=inv.loc[inv.centre_name==centre,"centre_id"].iloc[0]
                add_stock_entry(cid,"COLLECTION_IN",qty,d.isoformat(),ref,notes)
                st.success("Collection entry saved to SQLite. Inventory has been recalculated."); st.rerun()
            except Exception as e: st.error(str(e))
    st.caption("Entries are appended to the stock ledger; previous records are not overwritten.")

elif page=="Update Inventory":
    st.subheader("Manual inventory adjustment")
    st.dataframe(inv[["centre_name","stock_kg","capacity_kg","utilisation_pct","status"]],use_container_width=True,hide_index=True)
    with st.form("inventory_adjust"):
        centre=st.selectbox("Centre",inv.centre_name.tolist()); typ=st.selectbox("Adjustment type",["MANUAL_IN","MANUAL_OUT"])
        qty=st.number_input("Adjustment quantity (kg)",min_value=0.1,max_value=100000.0,value=10.0); d=st.date_input("Effective date",value=date.today(),key="adjdate")
        reason=st.text_input("Reason / reference",placeholder="e.g. stock count correction"); actor=st.text_input("Recorded by",value="Operations user")
        ok=st.checkbox("I have checked the supporting record")
        submit=st.form_submit_button("Apply inventory adjustment",type="primary")
    if submit:
        if not ok: st.error("Supporting-record confirmation is required.")
        else:
            try:
                cid=inv.loc[inv.centre_name==centre,"centre_id"].iloc[0]
                add_stock_entry(cid,typ,qty,d.isoformat(),reason,reason,actor); st.success("Inventory adjustment recorded."); st.rerun()
            except Exception as e: st.error(str(e))

elif page=="Collection Planning":
    st.subheader("Generate collection plan")
    a,b=st.columns(2); horizon=a.number_input("Planning horizon (days)",1,30,3); target=b.slider("Target stock utilisation (%)",30,90,70)
    if st.button("Generate collection plan",type="primary"):
        try:
            pid,rows=generate_collection_plan(int(horizon),target/100); st.session_state["active_plan_id"]=pid; st.session_state["active_plan_rows"]=rows
            st.success(f"Plan generated: {pid}")
        except Exception as e: st.error(str(e))
    pid=st.session_state.get("active_plan_id")
    if pid:
        st.info(f"Active plan: {pid}"); df=pd.DataFrame(st.session_state.get("active_plan_rows",[])); st.dataframe(df,use_container_width=True,hide_index=True)
        st.metric("Proposed collection quantity",f"{df.recommended_collection_kg.sum():,.2f} kg")
        st.download_button("Download collection plan CSV",df.to_csv(index=False),file_name=f"{pid}.csv",mime="text/csv")

elif page=="Recycler Allocation":
    st.subheader("Optimise recycler allocation")
    pid=st.session_state.get("active_plan_id"); rows=st.session_state.get("active_plan_rows")
    if not pid or not rows: st.info("Generate a collection plan first.")
    else:
        st.caption("Runs the existing integer linear-programming model across all 10 simulated recyclers, using the project's assumed INR/kg cost matrix and simulated capacities. Recycler authorisations remain unverified; route distances are not inferred.")
        if st.button("Run recycler allocation",type="primary"):
            try: st.session_state["allocations"]=allocate_recyclers(pid,rows); st.success("Allocation proposal saved. Dispatch remains blocked.")
            except Exception as e: st.error(str(e))
        if st.session_state.get("allocations"):
            df=pd.DataFrame(st.session_state.allocations); st.dataframe(df,use_container_width=True,hide_index=True)
            st.metric("Estimated cost",f"₹{df.estimated_cost_inr.sum():,.2f}")

elif page=="Transport Planning":
    st.subheader("Generate proposed transport schedule")
    alloc=st.session_state.get("allocations")
    if not alloc: st.info("Run recycler allocation first.")
    else:
        st.caption("Vehicle capacity is an illustrative 1,000 kg. Fleet availability is not verified.")
        if st.button("Generate transport plan",type="primary"):
            try: st.session_state["trips"]=generate_transport_plan(alloc); st.success("Proposed trips saved. All dispatches are blocked pending compliance.")
            except Exception as e: st.error(str(e))
        if st.session_state.get("trips"):
            df=pd.DataFrame(st.session_state.trips)
            st.dataframe(df,use_container_width=True,hide_index=True)
            st.download_button("Download transport schedule",df.to_csv(index=False),"transport_schedule.csv","text/csv")

            st.divider()
            st.subheader("Submit a proposed trip for manager review")
            st.caption("This records a review request only. It does not authorise dispatch or override compliance restrictions.")
            trip_options = df["trip_id"].dropna().astype(str).tolist() if "trip_id" in df.columns else []
            if not trip_options:
                st.info("No trip IDs are available in the generated schedule.")
            else:
                selected_review_trip = st.selectbox("Select trip to submit", trip_options, key="transport_review_trip")
                pending_requests = table_df(
                    "SELECT trip_id FROM approval_requests WHERE request_status='PENDING'"
                )
                already_pending = (
                    not pending_requests.empty
                    and selected_review_trip in pending_requests["trip_id"].astype(str).tolist()
                )
                if already_pending:
                    st.info("A pending manager-review request already exists for this trip. Open Dispatch Approval to view its status.")
                with st.form("transport_manager_review_request"):
                    requester = st.text_input("Requested by", value="Operations user", key="transport_review_requester")
                    manager_email = st.text_input("Manager email (optional)", key="transport_review_email")
                    request_comments = st.text_area("Review notes (optional)", key="transport_review_comments")
                    submit_review = st.form_submit_button(
                        "Submit for manager review",
                        type="primary",
                        disabled=already_pending,
                    )
                if submit_review:
                    try:
                        review_result = request_approval(
                            selected_review_trip,
                            requester.strip() or "Operations user",
                            manager_email.strip(),
                            request_comments.strip(),
                        )
                        email_status = "NOT SENT"
                        if manager_email.strip():
                            email_service = EmailService()
                            message = (
                                f"Manager review requested for proposed trip {selected_review_trip}.\\n\\n"
                                f"Compliance result: {'PASSED' if review_result['passed'] else 'BLOCKED'}\\n"
                                f"Reasons: {'; '.join(review_result['reasons']) if review_result['reasons'] else 'No deterministic compliance flags returned.'}\\n\\n"
                                "This is a review request only. It does not authorise dispatch."
                            )
                            mail_result = email_service.send(
                                f"Dispatch review request - {selected_review_trip}",
                                message,
                                manager_email.strip(),
                            )
                            email_status = mail_result.get("status", "UNKNOWN")
                        st.success(
                            f"Review request recorded for {selected_review_trip}. "
                            f"Email status: {email_status}. Dispatch remains subject to compliance verification."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not submit the review request: {exc}")

elif page=="Email Alerts":
    st.subheader("Email alerts and notifications")
    email=EmailService(); st.write("Gmail configuration:","Configured" if email.configured() else "Not configured")
    if not email.configured(): st.info("Add GMAIL_SENDER, GMAIL_APP_PASSWORD and ALERT_RECIPIENT to the project-root .env file. Never paste the App Password into this dashboard or chat.")
    recipient=st.text_input("Recipient email (optional; defaults to .env recipient)")
    if st.button("Send inventory alert",type="primary"):
        alerts=inv[inv.status.isin(["WARNING","BREACH"])]
        body="E-WASTE INVENTORY ALERT (SIMULATED DATA)\n\n"+alerts[["centre_name","stock_kg","capacity_kg","utilisation_pct","status"]].to_string(index=False)
        result=email.send("E-Waste inventory capacity alert",body,recipient or None)
        (st.success if result['status']=="SENT" else st.error)(f"Email status: {result['status']} {result.get('error','')}")
    if st.button("Send collection notification"):
        plans=st.session_state.get("active_plan_rows",[])
        if not plans: st.warning("Generate a collection plan first.")
        else:
            body="COLLECTION PLAN NOTIFICATION (SIMULATED)\n\n"+pd.DataFrame(plans).to_string(index=False)+"\n\nThis is a proposal, not a collection instruction."
            result=email.send("E-Waste proposed collection plan",body,recipient or None)
            (st.success if result['status']=="SENT" else st.error)(f"Email status: {result['status']} {result.get('error','')}")
    st.subheader("Email history")
    st.dataframe(table_df("SELECT created_at,recipient,subject,status,error FROM email_log ORDER BY email_id DESC LIMIT 30"),use_container_width=True,hide_index=True)

elif page=="Dispatch Approval":
    st.subheader("Dispatch approval requests")
    st.caption("Manager review is an internal decision record only. It cannot override statutory or operational compliance blocks.")
    pending = table_df("SELECT request_id,trip_id,requested_by,recipient,request_status,compliance_result,comments,created_at FROM approval_requests ORDER BY request_id DESC")
    if pending.empty:
        st.info("No approval requests have been submitted. Submit one from Live Operations → Transport Planning.")
    else:
        st.dataframe(pending,use_container_width=True,hide_index=True)
        open_requests=pending[pending["request_status"].astype(str).str.upper()=="PENDING"]
        if not open_requests.empty:
            st.markdown("#### Manager decision")
            request_options={f"Request #{int(r.request_id)} · {r.trip_id} · {r.requested_by}":int(r.request_id) for r in open_requests.itertuples()}
            selected_label=st.selectbox("Select pending request",list(request_options.keys()),key="manager_decision_request")
            selected_request_id=request_options[selected_label]
            with st.form("manager_decision_form"):
                manager_name=st.text_input("Manager name",value="Operations manager")
                decision=st.radio("Decision",["APPROVED FOR SIMULATION ONLY","REJECTED"],horizontal=True)
                decision_notes=st.text_area("Decision comments")
                save_decision=st.form_submit_button("Record manager decision",type="primary")
            if save_decision:
                from datetime import datetime
                with connect() as con:
                    req=con.execute("SELECT trip_id,request_status FROM approval_requests WHERE request_id=?",(selected_request_id,)).fetchone()
                    if not req:
                        st.error("Approval request no longer exists.")
                    elif str(req["request_status"]).upper()!="PENDING":
                        st.warning("This request has already been decided.")
                    else:
                        con.execute("UPDATE approval_requests SET request_status=?,decided_by=?,decision=?,decision_at=?,comments=COALESCE(comments,'') || ? WHERE request_id=?",
                            ("DECIDED",manager_name.strip() or "Operations manager",decision,datetime.now().isoformat(timespec="seconds"),"\nManager comments: "+decision_notes if decision_notes else "",selected_request_id))
                        con.execute("UPDATE transport_trips SET approval_status=? WHERE trip_id=?",
                            (decision,req["trip_id"]))
                        from database.db import add_audit
                        add_audit(con,"MANAGER_DISPATCH_REVIEW_RECORDED","TRIP",req["trip_id"],f"{decision}; internal review only; dispatch status unchanged",manager_name.strip() or "Operations manager")
                        st.success("Manager decision recorded. Real dispatch remains blocked until all required verification is complete.")
                        st.rerun()
        else:
            st.info("There are no pending requests awaiting a manager decision.")
    st.subheader("Transport trip compliance status")
    trips=table_df("SELECT trip_id,compliance_status,dispatch_status,approval_status,data_status FROM transport_trips ORDER BY created_at DESC")
    if not trips.empty:
        st.dataframe(trips,use_container_width=True,hide_index=True)
        st.warning("An approval decision does not change dispatch_status to AUTHORISED. Recycler authorisation, trip data, vehicle documents and permits must be independently verified before real dispatch.")

elif page=="Delivery Updates":
    st.subheader("Record delivery / tracking event")
    trips=table_df("SELECT trip_id,centre_id,recycler_name,dispatch_status,delivery_status,data_status FROM transport_trips ORDER BY created_at DESC")
    if trips.empty: st.info("Generate a transport plan first.")
    else:
        st.dataframe(trips,use_container_width=True,hide_index=True)
        with st.form("delivery_update"):
            trip=st.selectbox("Trip ID",trips.trip_id.tolist()); status=st.selectbox("Event",["NOT DISPATCHED","ON HOLD","PICKUP RECORDED (SIMULATION)","IN TRANSIT (SIMULATION)","DELIVERED (SIMULATION)","CANCELLED"])
            actor=st.text_input("Recorded by",value="Operations user"); notes=st.text_area("Event notes")
            confirm=st.checkbox("I understand simulated delivery events do not authorise dispatch or reduce inventory")
            submit=st.form_submit_button("Save delivery update",type="primary")
        if submit:
            if not confirm: st.error("Confirmation is required.")
            else:
                try: record_delivery_update(trip,status,notes,actor); st.success("Delivery event recorded in the audit trail. No dispatch authorisation or stock reduction was created."); st.rerun()
                except Exception as e: st.error(str(e))
        st.subheader("Delivery event history")
        st.dataframe(table_df("SELECT * FROM delivery_events ORDER BY event_id DESC LIMIT 50"),use_container_width=True,hide_index=True)

elif page=="Multi-LLM Analysis":
    from services.llm_service import ANALYSIS_PROMPTS
    st.subheader("Multi-LLM operational analysis")
    st.caption("Runs the same analysis prompt through configured Gemini, Groq and Ollama models. Responses are advisory; deterministic compliance checks remain authoritative.")
    prompt_choice = st.selectbox("Analysis focus", list(ANALYSIS_PROMPTS.keys()), key="llm_prompt_choice")
    custom_prompt = st.text_area("Custom analysis prompt (optional)", placeholder="Enter a specific operational question. If provided, it replaces the selected focus prompt.", key="llm_custom_prompt")
    st.info("Operational records may be simulated. The models must not treat simulated information as verified or approve real dispatch.")
    if st.button("Run Gemini + Groq + Ollama",type="primary"):
        with st.spinner("Running configured providers. Ollama may take longer..."):
            st.session_state["llm_results"]=run_all(prompt_choice, custom_prompt)
            st.session_state["llm_prompt_used"]=custom_prompt.strip() or prompt_choice
    results=st.session_state.get("llm_results",[])
    if results:
        st.markdown("#### Prompt used")
        st.write(st.session_state.get("llm_prompt_used", prompt_choice))
        successful=[r for r in results if r["success"]]
        if len(successful)>=2:
            st.markdown("#### Provider comparison")
            compare_cols=st.columns(len(successful))
            for col,r in zip(compare_cols,successful):
                with col:
                    st.markdown(f"**{r['provider'].upper()}**")
                    st.caption(f"{r['model']} · {r['seconds']} sec")
                    st.write(r["response"][:900]+("…" if len(r["response"])>900 else ""))
        st.markdown("#### Full model responses")
        for r in results:
            with st.expander(f"{r['provider'].upper()} | {r['model']} | {'SUCCESS' if r['success'] else 'FAILED'} | {r['seconds']} sec",expanded=False):
                if r["success"]: st.markdown(r["response"])
                else: st.error(r["error"])
        if len(successful)>=2:
            st.markdown("#### Common points and differences")
            st.caption("Compare the full responses above. The dashboard does not automatically convert model agreement into a compliance decision.")
            st.dataframe(pd.DataFrame([{"Provider":r["provider"].upper(),"Model":r["model"],"Status":"SUCCESS" if r["success"] else "FAILED","Execution (sec)":r["seconds"],"Response length (characters)":len(r["response"])} for r in results]),use_container_width=True,hide_index=True)
    st.subheader("Previous model runs")
    st.dataframe(table_df("SELECT created_at,provider,model,success,execution_seconds,error FROM llm_runs ORDER BY run_id DESC LIMIT 30"),use_container_width=True,hide_index=True)

elif page=="Audit & Database":
    st.subheader("Operational audit trail")
    st.dataframe(table_df("SELECT * FROM audit_log ORDER BY audit_id DESC LIMIT 200"),use_container_width=True,hide_index=True)
    st.subheader("Stock ledger")
    st.dataframe(table_df("SELECT * FROM stock_ledger ORDER BY entry_id DESC LIMIT 200"),use_container_width=True,hide_index=True)
    st.subheader("Database tables")
    st.dataframe(table_df("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"),use_container_width=True,hide_index=True)

st.markdown("""
<div class="portal-footer">
  <strong>♻️ E-Waste Reverse Logistics Control Tower</strong>
  <div class="footer-muted">India e-waste indicators · Tamil Nadu district intelligence · Reverse logistics planning · Multi-LLM decision support</div>
  <div class="footer-muted">Public-data reporting periods differ by source. Operational centre, recycler-capacity, vehicle and transport figures are academic simulation data.</div>
  <div>Control rule: LLM recommendations and email requests never grant dispatch permission. Unverified recycler authorisation keeps real dispatch disabled.</div>
</div>
""", unsafe_allow_html=True)
