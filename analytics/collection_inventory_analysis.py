
from pathlib import Path

import pandas as pd
import plotly.express as px


# --------------------------------------------------
# 1. Project paths
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "processed" / "simulated"

CENTRES_FILE = DATA_DIR / "simulated_centres.csv"
INVENTORY_FILE = DATA_DIR / "simulated_daily_inventory.csv"
CAPACITY_FILE = DATA_DIR / "simulated_recycler_capacity.csv"
TRANSPORT_FILE = DATA_DIR / "simulated_transport.csv"

OUTPUT_DIR = (
    ROOT / "data" / "model_outputs" /
    "collection_inventory_analysis"
)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. Load datasets
# --------------------------------------------------

centres = pd.read_csv(CENTRES_FILE)
inventory = pd.read_csv(INVENTORY_FILE)
recycler_capacity = pd.read_csv(CAPACITY_FILE)
transport = pd.read_csv(TRANSPORT_FILE)

inventory["Date"] = pd.to_datetime(
    inventory["Date"], errors="coerce"
)

# Check required columns
required_inventory = [
    "Date", "Centre_ID", "District",
    "Opening_Stock_KG", "Incoming_KG",
    "Outgoing_KG", "Closing_Stock_KG",
    "Storage_Capacity_KG",
    "Storage_Utilisation_Percent"
]

for column in required_inventory:
    if column not in inventory.columns:
        raise ValueError(
            f"Missing inventory column: {column}"
        )

if inventory["Date"].isna().any():
    raise ValueError("Invalid dates found in inventory data")

if inventory.duplicated(
    subset=["Date", "Centre_ID"]
).any():
    raise ValueError(
        "Duplicate date and centre records found"
    )


# --------------------------------------------------
# 3. Validate inventory calculations
# --------------------------------------------------

inventory["Calculated_Closing_Stock_KG"] = (
    inventory["Opening_Stock_KG"]
    + inventory["Incoming_KG"]
    - inventory["Outgoing_KG"]
)

inventory["Stock_Balance_Check"] = (
    inventory["Calculated_Closing_Stock_KG"]
    - inventory["Closing_Stock_KG"]
).abs() <= 0.01

inventory["Recalculated_Utilisation_Percent"] = (
    inventory["Closing_Stock_KG"]
    / inventory["Storage_Capacity_KG"]
    * 100
)

balance_errors = (
    ~inventory["Stock_Balance_Check"]
).sum()

if balance_errors > 0:
    raise ValueError(
        f"{balance_errors} inventory balance errors found"
    )


# --------------------------------------------------
# 4. Calculate daily storage status
# --------------------------------------------------

inventory["Capacity_Breach"] = (
    inventory["Closing_Stock_KG"]
    > inventory["Storage_Capacity_KG"]
)

inventory["Available_Storage_KG"] = (
    inventory["Storage_Capacity_KG"]
    - inventory["Closing_Stock_KG"]
).clip(lower=0)

inventory["Net_Inventory_Change_KG"] = (
    inventory["Incoming_KG"]
    - inventory["Outgoing_KG"]
)

inventory["Inventory_Status"] = "Within Capacity"

inventory.loc[
    inventory["Recalculated_Utilisation_Percent"] >= 80,
    "Inventory_Status"
] = "High Utilisation"

inventory.loc[
    inventory["Capacity_Breach"],
    "Inventory_Status"
] = "Capacity Exceeded"


# --------------------------------------------------
# 5. Centre-wise inventory KPIs
# --------------------------------------------------

centre_summary = (
    inventory.groupby(
        ["Centre_ID", "District"], as_index=False
    )
    .agg(
        Observation_Days=("Date", "nunique"),
        Total_Incoming_KG=("Incoming_KG", "sum"),
        Total_Outgoing_KG=("Outgoing_KG", "sum"),
        Average_Closing_Stock_KG=("Closing_Stock_KG", "mean"),
        Maximum_Closing_Stock_KG=("Closing_Stock_KG", "max"),
        Average_Utilisation_Percent=(
            "Recalculated_Utilisation_Percent", "mean"
        ),
        Maximum_Utilisation_Percent=(
            "Recalculated_Utilisation_Percent", "max"
        ),
        Capacity_Breach_Days=("Capacity_Breach", "sum"),
        High_Utilisation_Days=(
            "Recalculated_Utilisation_Percent",
            lambda x: (x >= 80).sum()
        )
    )
)

centre_summary["Net_Inventory_Change_KG"] = (
    centre_summary["Total_Incoming_KG"]
    - centre_summary["Total_Outgoing_KG"]
)

centre_summary = centre_summary.merge(
    centres[
        ["Centre_ID", "Centre_Name", "Storage_Capacity_KG"]
    ],
    on="Centre_ID",
    how="left"
)

centre_summary = centre_summary[
    [
        "Centre_ID",
        "Centre_Name",
        "District",
        "Observation_Days",
        "Storage_Capacity_KG",
        "Total_Incoming_KG",
        "Total_Outgoing_KG",
        "Net_Inventory_Change_KG",
        "Average_Closing_Stock_KG",
        "Maximum_Closing_Stock_KG",
        "Average_Utilisation_Percent",
        "Maximum_Utilisation_Percent",
        "High_Utilisation_Days",
        "Capacity_Breach_Days"
    ]
]


# --------------------------------------------------
# 6. Daily inventory trend
# --------------------------------------------------

daily_summary = (
    inventory.groupby("Date", as_index=False)
    .agg(
        Total_Incoming_KG=("Incoming_KG", "sum"),
        Total_Outgoing_KG=("Outgoing_KG", "sum"),
        Total_Closing_Stock_KG=("Closing_Stock_KG", "sum"),
        Total_Storage_Capacity_KG=(
            "Storage_Capacity_KG", "sum"
        ),
        Capacity_Breach_Centres=("Capacity_Breach", "sum")
    )
)

daily_summary["Overall_Utilisation_Percent"] = (
    daily_summary["Total_Closing_Stock_KG"]
    / daily_summary["Total_Storage_Capacity_KG"]
    * 100
)


# --------------------------------------------------
# 7. Transport analysis
# --------------------------------------------------

transport_summary = (
    transport.groupby("Centre_ID", as_index=False)
    .agg(
        Transport_Quantity_KG=("Quantity_KG", "sum"),
        Illustrative_Distance_KM=(
            "Illustrative_Distance_KM", "mean"
        ),
        Illustrative_Transit_Days=(
            "Illustrative_Transit_Days", "mean"
        ),
        Illustrative_Transport_Cost_INR=(
            "Illustrative_Transport_Cost_INR", "sum"
        ),
        Transport_Records=("Transport_ID", "count")
    )
)

transport_summary = transport_summary.merge(
    centres[["Centre_ID", "Centre_Name", "District"]],
    on="Centre_ID",
    how="left"
)

transport_summary["Illustrative_Cost_Per_KG_INR"] = (
    transport_summary["Illustrative_Transport_Cost_INR"]
    / transport_summary["Transport_Quantity_KG"]
)

# Recycler capacity is kept as a separate reference.
# It is simulated and must not be treated as verified capacity.


# --------------------------------------------------
# 8. Create inventory utilisation chart
# --------------------------------------------------

fig1 = px.bar(
    centre_summary.sort_values(
        "Average_Utilisation_Percent",
        ascending=False
    ),
    x="Centre_Name",
    y="Average_Utilisation_Percent",
    title="Average Storage Utilisation by Collection Centre",
    labels={
        "Centre_Name": "Collection Centre",
        "Average_Utilisation_Percent": "Average utilisation (%)"
    },
    text_auto=".1f"
)

fig1.add_hline(
    y=80,
    line_dash="dash",
    annotation_text="80% reference level"
)

fig1.update_layout(
    template="plotly_white",
    yaxis_title="Average storage utilisation (%)"
)

fig1.write_html(
    OUTPUT_DIR / "centre_storage_utilisation.html"
)


# --------------------------------------------------
# 9. Create daily inventory trend chart
# --------------------------------------------------

fig2 = px.line(
    daily_summary,
    x="Date",
    y=[
        "Total_Incoming_KG",
        "Total_Outgoing_KG"
    ],
    title="Daily E-Waste Inflow and Outflow",
    labels={
        "value": "Quantity (KG)",
        "Date": "Date",
        "variable": "Inventory movement"
    }
)

fig2.update_layout(
    template="plotly_white",
    yaxis_title="Quantity (KG)"
)

fig2.write_html(
    OUTPUT_DIR / "daily_inflow_outflow.html"
)


# --------------------------------------------------
# 10. Create storage breach chart
# --------------------------------------------------

fig3 = px.bar(
    centre_summary,
    x="Centre_Name",
    y="Capacity_Breach_Days",
    title="Days with Storage Capacity Exceeded",
    labels={
        "Centre_Name": "Collection Centre",
        "Capacity_Breach_Days": "Number of days"
    },
    text="Capacity_Breach_Days"
)

fig3.update_layout(
    template="plotly_white",
    yaxis_title="Number of days"
)

fig3.write_html(
    OUTPUT_DIR / "capacity_breach_days.html"
)


# --------------------------------------------------
# 11. Create data quality and source notes
# --------------------------------------------------

quality_summary = pd.DataFrame({
    "Check": [
        "Inventory records",
        "Collection centres",
        "Duplicate date-centre records",
        "Inventory balance errors",
        "Records with simulated status",
        "Records exceeding storage capacity"
    ],
    "Result": [
        len(inventory),
        inventory["Centre_ID"].nunique(),
        inventory.duplicated(
            subset=["Date", "Centre_ID"]
        ).sum(),
        balance_errors,
        inventory["Data_Status"].astype(str).str.upper()
        .str.startswith("SIMULATED").sum(),
        int(inventory["Capacity_Breach"].sum())
    ]
})

source_notes = pd.DataFrame({
    "Dataset": [
        "Simulated_Centres",
        "Simulated_Daily_Inventory",
        "Simulated_Recycler_Capacity",
        "Simulated_Transport"
    ],
    "Interpretation": [
        "Illustrative collection centre details",
        "Simulated daily inventory records",
        "Demonstration capacity values only",
        "Illustrative distances, transit times and costs"
    ]
})


# --------------------------------------------------
# 12. Export Excel workbook
# --------------------------------------------------

output_file = (
    OUTPUT_DIR / "TN_Collection_Inventory_Analysis.xlsx"
)

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:

    centre_summary.to_excel(
        writer,
        sheet_name="Centre_KPIs",
        index=False
    )

    daily_summary.to_excel(
        writer,
        sheet_name="Daily_Inventory",
        index=False
    )

    transport_summary.to_excel(
        writer,
        sheet_name="Transport_Analysis",
        index=False
    )

    inventory.to_excel(
        writer,
        sheet_name="Inventory_Detail",
        index=False
    )

    recycler_capacity.to_excel(
        writer,
        sheet_name="Simulated_Recycler_Capacity",
        index=False
    )

    quality_summary.to_excel(
        writer,
        sheet_name="Data_Quality",
        index=False
    )

    source_notes.to_excel(
        writer,
        sheet_name="Source_Notes",
        index=False
    )


# --------------------------------------------------
# 13. Print final results
# --------------------------------------------------

print("\nCOLLECTION CENTRE INVENTORY ANALYSIS")
print("----------------------------------------")

print("Inventory records:", len(inventory))
print("Collection centres:", inventory["Centre_ID"].nunique())
print("Inventory balance errors:", balance_errors)

print(
    "Capacity breach records:",
    int(inventory["Capacity_Breach"].sum())
)

print("\nCENTRE-WISE SUMMARY")

print(
    centre_summary[
        [
            "District",
            "Total_Incoming_KG",
            "Total_Outgoing_KG",
            "Average_Utilisation_Percent",
            "Capacity_Breach_Days"
        ]
    ].round(2).to_string(index=False)
)

print("\nTRANSPORT SUMMARY")

print(
    transport_summary[
        [
            "Centre_ID",
            "Transport_Quantity_KG",
            "Illustrative_Transport_Cost_INR",
            "Illustrative_Cost_Per_KG_INR"
        ]
    ].round(2).to_string(index=False)
)

print("\nOUTPUT FOLDER:")
print(OUTPUT_DIR)
print("\nAnalysis completed successfully.")
