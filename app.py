from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px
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

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#332288", "#999933"]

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
        key=f"subnav_{main_section}",
    )
page = section_pages[main_section][selected_label]

section_descriptions = {
    "India Analysis": ("National performance", "Explore reported e-waste generation, recycling trends and state-wise processing."),
    "Tamil Nadu": ("District intelligence", "Review the 38-district economic profile, recycler directory and infrastructure coverage."),
    "Live Operations": ("Reverse logistics workspace", "Record collections, monitor inventory and create planning proposals with compliance controls."),
    "System Monitor": ("Data and activity oversight", "Review operational audit records, stock movements and database tables."),
}
section_order = ["India Analysis", "Tamil Nadu", "Live Operations", "System Monitor"]
section_number = section_order.index(main_section) + 1
section_title, section_description = section_descriptions[main_section]
st.markdown(
    f"""<div class="section-heading">
      <div>
        <div class="section-kicker">{main_section.upper()}</div>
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

if page=="India E-Waste Analysis":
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
        st.caption("Source: Rajya Sabha Unstarred Question No. 525, answered 4 December 2025. The difference is a simple subtraction, not a measure of uncollected or illegally handled waste.")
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
            st.subheader("Five-year comparison table")
            st.dataframe(comparison_table, use_container_width=True, hide_index=True)
            st.caption("Ranking excludes Union Territories and includes only states with a reported numeric value for the selected year. A dash in the source is treated as missing information, not zero.")
        else:
            st.warning(f"Tamil Nadu has no reported processing value for FY {year_label}, so a state ranking cannot be calculated for that year.")

        st.caption("A dash in the source means information was not provided. It is not treated as zero. Values are reported processing quantities, not e-waste generation or a measure of recycling efficiency.")
        with st.expander("View all state / UT records"):
            st.dataframe(states,use_container_width=True,hide_index=True)

elif page=="Tamil Nadu Overview":
    st.header("Tamil Nadu E-Waste Overview")
    rec=load_public_csv("data/processed/tamil_nadu_recyclers/e_waste_recyclers.csv")
    gddp=load_public_csv("data/processed/tamil_nadu/gddp_master_38.csv")
    counts=rec.copy()
    if not counts.empty:
        counts["District_Clean"]=counts["District_as_Published"].replace({"Tiruvallur":"Thiruvallur","Tiruvannamalai":"Thiruvannamalai"})
        district_counts=counts.groupby("District_Clean").size().reset_index(name="Recycler_Directory_Entries")
        districts=sorted(gddp["District"].dropna().unique()) if not gddp.empty else []
        covered=district_counts["District_Clean"].nunique()
        k1,k2,k3,k4=st.columns(4)
        k1.metric("Current districts",len(districts))
        k2.metric("TNPCB directory entries",len(rec))
        k3.metric("Districts with entries",covered)
        k4.metric("Districts without entries",max(len(districts)-covered,0))
        st.caption("Recycler directory entries are from the TNPCB directory published in September 2025, with status stated as of 31 August 2025. Directory coverage does not establish current authorisation or prove absence of recycling activity in other districts.")
        st.subheader("District-wise recycler directory entries")
        st.plotly_chart(px.bar(district_counts.sort_values("Recycler_Directory_Entries",ascending=False),x="District_Clean",y="Recycler_Directory_Entries",title="Listed recycler entries by district",labels={"District_Clean":"District","Recycler_Directory_Entries":"Directory entries"}),use_container_width=True)
        st.dataframe(district_counts.sort_values("Recycler_Directory_Entries",ascending=False),use_container_width=True,hide_index=True)

elif page=="District Economic Analysis":
    st.header("Tamil Nadu District Economic Analysis")
    st.markdown("**GDDP = Gross District Domestic Product.** It measures the value of goods and services produced within a district during a financial year.")
    gddp=load_public_csv("data/processed/tamil_nadu/gddp_master_38.csv")
    if not gddp.empty:
        metric=st.radio("Gross District Domestic Product (GDDP) measure",["Current prices","Constant prices (2011–12 base)"],horizontal=True)
        prefix="GDDP_Current_RsLakh_" if metric=="Current prices" else "GDDP_Constant2011_12_RsLakh_"
        year_cols={"2020–21":prefix+"2020-21","2021–22":prefix+"2021-22","2022–23":prefix+"2022-23","2023–24 (provisional)":prefix+"2023-24_Provisional"}
        year=st.selectbox("Financial year",list(year_cols.keys()),index=3)
        col=year_cols[year]
        gddp[col]=pd.to_numeric(gddp[col],errors="coerce")
        ranked=gddp[["District",col,"Data_Status"]].dropna().sort_values(col,ascending=False)
        top=ranked.head(10)
        st.metric("Districts in dataset",gddp["District"].nunique(),"38-district series")
        st.plotly_chart(px.bar(top.sort_values(col),x=col,y="District",orientation="h",title=f"Top 10 districts by GDDP — {year}",labels={col:"GDDP (₹ lakh)","District":"District"}),use_container_width=True)
        st.dataframe(ranked,use_container_width=True,hide_index=True)
        st.caption("FY 2023–24 figures are provisional. Current-price and constant-price series are shown separately; constant prices use the 2011–12 base year. Historical 32-district data is not merged into this 38-district series.")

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
        st.plotly_chart(px.bar(coverage.sort_values("Directory_Entries",ascending=False),x="District",y="Directory_Entries",color="Directory_Status",title="Recycler directory coverage across 38 districts"),use_container_width=True)
        st.subheader("District coverage table")
        st.dataframe(coverage[["District","Directory_Entries","Directory_Status"]].sort_values(["Directory_Entries","District"],ascending=[False,True]),use_container_width=True,hide_index=True)
        st.subheader("Directory records")
        st.dataframe(rec[["Serial_No","Recycler_Name_as_Published","District_as_Published","Registered_Address_as_Published","Current_Authorisation_Verified","Notes"]],use_container_width=True,hide_index=True)
        st.warning("This is a directory-based coverage analysis, not a verified live map of authorised facilities. Current authorisation, operating status, capacity and exact coordinates are not established by this dataset.")

elif page=="Overview":
    total=float(inv.stock_kg.sum()); cap=float(inv.capacity_kg.sum()); breaches=int((inv.status=="BREACH").sum())
    trips=table_df("SELECT COUNT(*) n FROM transport_trips").iloc[0,0]
    c1,c2,c3,c4=st.columns(4); c1.metric("Current stock",f"{total:,.0f} kg"); c2.metric("Storage capacity",f"{cap:,.0f} kg"); c3.metric("Network utilisation",f"{total/cap*100:.1f}%" if cap else "—"); c4.metric("Centres over capacity",breaches)
    st.subheader("Collection centre status")
    st.dataframe(inv[["centre_id","centre_name","stock_kg","capacity_kg","utilisation_pct","status"]],use_container_width=True,hide_index=True)
    st.plotly_chart(px.bar(inv,x="centre_name",y="utilisation_pct",color="status",title="Storage utilisation by centre",text_auto=".1f"),use_container_width=True)
    st.subheader("Recent operational activity")
    st.dataframe(table_df("SELECT created_at,action,entity_type,entity_id,details,actor FROM audit_log ORDER BY audit_id DESC LIMIT 15"),use_container_width=True,hide_index=True)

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
            df=pd.DataFrame(st.session_state.trips); st.dataframe(df,use_container_width=True,hide_index=True)
            st.download_button("Download transport schedule",df.to_csv(index=False),"transport_schedule.csv","text/csv")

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
    trips=table_df("SELECT trip_id,centre_id,recycler_name,quantity_kg,compliance_status,dispatch_status,approval_status FROM transport_trips ORDER BY created_at DESC")
    if trips.empty: st.info("Generate a transport plan first.")
    else:
        st.dataframe(trips,use_container_width=True,hide_index=True)
        selected=st.selectbox("Select trip",trips.trip_id.tolist()); check=None
        from services.workflows import compliance_for_trip
        check=compliance_for_trip(selected)
        st.error("DISPATCH BLOCKED" if not check['passed'] else "Compliance checks passed")
        for reason in check['reasons']: st.write("• "+reason)
        with st.form("approval_request"):
            requester=st.text_input("Requested by",value="Operations user"); recipient=st.text_input("Manager email"); comments=st.text_area("Request notes")
            send=st.form_submit_button("Record and send approval request",type="primary")
        if send:
            result=request_approval(selected,requester,recipient,comments)
            email=EmailService()
            body=f"Dispatch review requested for {selected}.\n\nCompliance result: BLOCKED\nReasons: {result['reasons']}\n\nThis email is a review request only. It does not authorise dispatch."
            mail=email.send(f"Dispatch review request - {selected}",body,recipient or None)
            st.warning(f"Request recorded. Email status: {mail['status']}. Dispatch remains BLOCKED; the approval workflow cannot override missing authorisation.")
        st.subheader("Approval request history")
        st.dataframe(table_df("SELECT * FROM approval_requests ORDER BY request_id DESC LIMIT 30"),use_container_width=True,hide_index=True)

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
    st.subheader("Multi-LLM operational analysis")
    st.caption("Calls configured Gemini, Groq and local Ollama models. LLM output is advisory only; deterministic checks control compliance.")
    if st.button("Run Gemini + Groq + Ollama",type="primary"):
        with st.spinner("Running configured providers. Ollama may take longer..."):
            st.session_state["llm_results"]=run_all()
    results=st.session_state.get("llm_results",[])
    if results:
        for r in results:
            with st.expander(f"{r['provider'].upper()} | {r['model']} | {'SUCCESS' if r['success'] else 'FAILED'} | {r['seconds']} sec",expanded=(r['provider']=="gemini")):
                if r['success']: st.markdown(r['response'])
                else: st.error(r['error'])
    st.subheader("Previous model runs")
    st.dataframe(table_df("SELECT created_at,provider,model,success,execution_seconds,error FROM llm_runs ORDER BY run_id DESC LIMIT 30"),use_container_width=True,hide_index=True)

elif page=="Audit & Database":
    st.subheader("Operational audit trail")
    st.dataframe(table_df("SELECT * FROM audit_log ORDER BY audit_id DESC LIMIT 200"),use_container_width=True,hide_index=True)
    st.subheader("Stock ledger")
    st.dataframe(table_df("SELECT * FROM stock_ledger ORDER BY entry_id DESC LIMIT 200"),use_container_width=True,hide_index=True)
    st.subheader("Database tables")
    st.dataframe(table_df("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"),use_container_width=True,hide_index=True)

st.markdown("---")
st.caption("Control rule: LLM recommendations and email requests never grant dispatch permission. Simulated recycler authorisation remains unverified; real dispatch is not enabled.")
