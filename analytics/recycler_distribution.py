
from pathlib import Path

import pandas as pd
import plotly.express as px


# --------------------------------------------------
# 1. Project paths
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

RECYCLER_FILE = (
    ROOT / "data" / "processed" /
    "tamil_nadu_recyclers" / "e_waste_recyclers.csv"
)

GDDP_FILE = (
    ROOT / "data" / "processed" /
    "tamil_nadu" / "gddp_master_38.csv"
)

OUTPUT_DIR = ROOT / "data" / "model_outputs" / "recycler_distribution"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 2. Load source data
# --------------------------------------------------

recyclers = pd.read_csv(RECYCLER_FILE)
gddp = pd.read_csv(GDDP_FILE)

required_recycler_columns = [
    "Recycler_Name_as_Published",
    "District_as_Published",
    "Current_Authorisation_Verified"
]

for column in required_recycler_columns:
    if column not in recyclers.columns:
        raise ValueError(f"Missing recycler column: {column}")

if "District" not in gddp.columns:
    raise ValueError("District column not found in GDDP data")

if "GDDP_Current_RsLakh_2023-24_Provisional" not in gddp.columns:
    raise ValueError("2023-24 provisional GDDP column not found")


# --------------------------------------------------
# 3. Check source records
# --------------------------------------------------

recyclers["District_as_Published"] = (
    recyclers["District_as_Published"]
    .astype("string")
    .str.strip()
)

gddp["District"] = gddp["District"].astype("string").str.strip()

if recyclers["Recycler_Name_as_Published"].isna().any():
    raise ValueError("Recycler names contain missing values")

if gddp["District"].duplicated().any():
    raise ValueError("Duplicate district names found in GDDP data")

if len(gddp) != 38:
    raise ValueError(
        f"Expected 38 current districts, found {len(gddp)}"
    )


# --------------------------------------------------
# 4. Standardise district names and count entries
# --------------------------------------------------

district_name_mapping = {
    "Tiruvallur": "Thiruvallur",
    "Tiruvannamalai": "Thiruvannamalai"
}

recyclers["District_Standardised"] = (
    recyclers["District_as_Published"]
    .replace(district_name_mapping)
)

directory_counts = (
    recyclers.groupby("District_Standardised")
    .size()
    .reset_index(name="Listed_Recycler_Entries")
)

directory_counts = directory_counts.rename(
    columns={"District_Standardised": "District"}
)

# --------------------------------------------------
# 5. Build current 38-district summary
# --------------------------------------------------

district_summary = gddp[
    [
        "District",
        "GDDP_Current_RsLakh_2023-24_Provisional"
    ]
].copy()

district_summary = district_summary.merge(
    directory_counts,
    on="District",
    how="left"
)

# Missing directory entries are retained as NA.
# They are not interpreted as confirmed zero facilities.

district_summary["Directory_Status"] = (
    district_summary["Listed_Recycler_Entries"]
    .notna()
    .map({
        True: "Listed in TNPCB directory",
        False: "No entry in this directory"
    })
)

district_summary["Listed_Recycler_Entries"] = (
    district_summary["Listed_Recycler_Entries"]
    .astype("Int64")
)


# --------------------------------------------------
# 6. Prepare district-level ranking
# --------------------------------------------------

district_summary = district_summary.sort_values(
    by="Listed_Recycler_Entries",
    ascending=False,
    na_position="last"
)

district_summary["GDDP_Rank"] = (
    district_summary[
        "GDDP_Current_RsLakh_2023-24_Provisional"
    ]
    .rank(method="min", ascending=False)
    .astype(int)
)


# --------------------------------------------------
# 7. Create chart for listed recycler entries
# --------------------------------------------------

chart_data = directory_counts.sort_values(
    "Listed_Recycler_Entries",
    ascending=True
)

fig = px.bar(
    chart_data,
    x="Listed_Recycler_Entries",
    y="District",
    orientation="h",
    title="E-Waste Recycler Entries by District",
    labels={
        "Listed_Recycler_Entries": "Directory entries",
        "District": "District"
    },
    text="Listed_Recycler_Entries"
)

fig.update_layout(
    template="plotly_white",
    height=650,
    xaxis_title="Number of entries in TNPCB directory",
    yaxis_title="District"
)

fig.write_html(
    OUTPUT_DIR / "recycler_distribution.html"
)


# --------------------------------------------------
# 8. Create Excel output
# --------------------------------------------------

source_notes = pd.DataFrame({
    "Item": [
        "Source",
        "Directory reference date",
        "Directory entries",
        "District coverage",
        "Authorisation status",
        "Capacity information",
        "Interpretation"
    ],
    "Details": [
        "TNPCB E-Waste Recyclers Directory, September 2025",
        "31 August 2025",
        "31 published entries",
        "Entries listed across 11 districts",
        "Current authorisation has not been independently verified",
        "Facility-level capacity is not available in this directory",
        "No directory entry does not prove that a district has no recycler"
    ]
})

output_file = OUTPUT_DIR / "TN_Recycler_Distribution_Analysis.xlsx"

with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
    district_summary.to_excel(
        writer,
        sheet_name="District_Summary_38",
        index=False
    )

    directory_counts.sort_values(
        "Listed_Recycler_Entries",
        ascending=False
    ).to_excel(
        writer,
        sheet_name="Listed_District_Counts",
        index=False
    )

    recyclers.to_excel(
        writer,
        sheet_name="Source_Directory_31",
        index=False
    )

    source_notes.to_excel(
        writer,
        sheet_name="Source_Notes",
        index=False
    )


# --------------------------------------------------
# 9. Print summary
# --------------------------------------------------

print("\nRECYCLER DISTRIBUTION ANALYSIS")
print("-----------------------------------")

print(f"Directory entries: {len(recyclers)}")
print(f"Districts with directory entries: {len(directory_counts)}")
print(f"Current districts in GDDP dataset: {len(district_summary)}")

print("\nDistrict-wise directory counts:")
print(
    directory_counts.sort_values(
        "Listed_Recycler_Entries",
        ascending=False
    ).to_string(index=False)
)

print("\nOutput files saved:")
print(OUTPUT_DIR)
print("1. TN_Recycler_Distribution_Analysis.xlsx")
print("2. recycler_distribution.html")
