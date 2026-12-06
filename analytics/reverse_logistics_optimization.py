
from pathlib import Path

import pandas as pd
from ortools.linear_solver import pywraplp


# --------------------------------------------------
# 1. PROJECT PATHS AND SETTINGS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INVENTORY_FILE = (
    PROJECT_ROOT
    / "data/processed/simulated/simulated_daily_inventory.csv"
)

RECYCLER_FILE = (
    PROJECT_ROOT
    / "data/processed/simulated/simulated_recycler_capacity.csv"
)

DISTANCE_FILE = (
    PROJECT_ROOT
    / "data/model_outputs/reverse_logistics/"
    / "Centre_Recycler_Distance_Matrix.xlsx"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data/model_outputs/reverse_logistics"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Illustrative transport rate, not an actual quotation
TRANSPORT_RATE_PER_TONNE_KM = 2.50

# Convert INR per tonne-km into INR per kg-km
COST_PER_KG_KM = TRANSPORT_RATE_PER_TONNE_KM / 1000


# --------------------------------------------------
# 2. LOAD INPUT DATA
# --------------------------------------------------

inventory = pd.read_csv(INVENTORY_FILE)
recyclers = pd.read_csv(RECYCLER_FILE)

distance_df = pd.read_excel(
    DISTANCE_FILE,
    sheet_name="Distance_Detail"
)

# Check required columns
inventory_columns = {
    "Date", "Centre_ID", "District", "Closing_Stock_KG"
}

recycler_columns = {
    "Simulated_Recycler_ID",
    "District",
    "Recycler_Name_Reference",
    "Available_Capacity_KG",
    "Data_Status"
}

distance_columns = {
    "Centre_ID",
    "Recycler_ID",
    "Straight_Line_Distance_KM"
}

if not inventory_columns.issubset(inventory.columns):
    raise ValueError(
        f"Missing inventory columns: "
        f"{inventory_columns - set(inventory.columns)}"
    )

if not recycler_columns.issubset(recyclers.columns):
    raise ValueError(
        f"Missing recycler columns: "
        f"{recycler_columns - set(recyclers.columns)}"
    )

if not distance_columns.issubset(distance_df.columns):
    raise ValueError(
        f"Missing distance columns: "
        f"{distance_columns - set(distance_df.columns)}"
    )


# --------------------------------------------------
# 3. PREPARE CENTRE STOCK
# --------------------------------------------------

inventory["Date"] = pd.to_datetime(
    inventory["Date"],
    errors="coerce"
)

inventory["Closing_Stock_KG"] = pd.to_numeric(
    inventory["Closing_Stock_KG"],
    errors="coerce"
)

if inventory["Date"].isna().any():
    raise ValueError("Invalid dates found in inventory data.")

if inventory["Closing_Stock_KG"].isna().any():
    raise ValueError("Missing or invalid closing stock values.")

latest_date = inventory["Date"].max()

latest_inventory = inventory[
    inventory["Date"] == latest_date
].copy()

centres = (
    latest_inventory[
        ["Centre_ID", "District", "Closing_Stock_KG"]
    ]
    .groupby(
        ["Centre_ID", "District"],
        as_index=False
    )
    .sum()
)

if centres.empty:
    raise ValueError("No collection centre stock found.")

if (centres["Closing_Stock_KG"] < 0).any():
    raise ValueError("Negative stock values found.")

if not (centres["Closing_Stock_KG"] % 1 == 0).all():
    raise ValueError(
        "Closing stock must be in whole kilograms for this model."
    )

centres["Closing_Stock_KG"] = (
    centres["Closing_Stock_KG"].astype(int)
)


# --------------------------------------------------
# 4. PREPARE RECYCLER CAPACITY
# --------------------------------------------------

recyclers = recyclers.copy()

if not recyclers["Data_Status"].astype(str).str.startswith(
    "SIMULATED"
).all():
    raise ValueError(
        "Unexpected recycler records found. "
        "Check the Data_Status column."
    )

recyclers["Available_Capacity_KG"] = pd.to_numeric(
    recyclers["Available_Capacity_KG"],
    errors="coerce"
)

if recyclers["Available_Capacity_KG"].isna().any():
    raise ValueError("Missing or invalid recycler capacity.")

if (recyclers["Available_Capacity_KG"] < 0).any():
    raise ValueError("Negative recycler capacity found.")

if not (
    recyclers["Available_Capacity_KG"] % 1 == 0
).all():
    raise ValueError(
        "Recycler capacity must be in whole kilograms."
    )

recyclers["Available_Capacity_KG"] = (
    recyclers["Available_Capacity_KG"].astype(int)
)

if recyclers["Simulated_Recycler_ID"].duplicated().any():
    raise ValueError("Duplicate recycler IDs found.")


# --------------------------------------------------
# 5. PREPARE DISTANCE DATA
# --------------------------------------------------

distance_df = distance_df.copy()

distance_df["Straight_Line_Distance_KM"] = pd.to_numeric(
    distance_df["Straight_Line_Distance_KM"],
    errors="coerce"
)

if distance_df["Straight_Line_Distance_KM"].isna().any():
    raise ValueError("Missing or invalid distance values.")

if (distance_df["Straight_Line_Distance_KM"] < 0).any():
    raise ValueError("Negative distances found.")

if distance_df.duplicated(
    subset=["Centre_ID", "Recycler_ID"]
).any():
    raise ValueError(
        "Duplicate centre-recycler distance combinations found."
    )


# --------------------------------------------------
# 6. CHECK ALL CENTRE-RECYCLER COMBINATIONS
# --------------------------------------------------

centre_ids = centres["Centre_ID"].tolist()

recycler_ids = recyclers[
    "Simulated_Recycler_ID"
].tolist()

expected_pairs = {
    (centre, recycler)
    for centre in centre_ids
    for recycler in recycler_ids
}

available_pairs = set(
    zip(
        distance_df["Centre_ID"],
        distance_df["Recycler_ID"]
    )
)

missing_pairs = expected_pairs - available_pairs

if missing_pairs:
    raise ValueError(
        f"Missing {len(missing_pairs)} distance combinations. "
        f"Examples: {list(missing_pairs)[:5]}"
    )

distance_lookup = distance_df.set_index(
    ["Centre_ID", "Recycler_ID"]
)["Straight_Line_Distance_KM"]


# --------------------------------------------------
# 7. CALCULATE DISTANCE-BASED COST MATRIX
# --------------------------------------------------

cost_records = []

for centre in centre_ids:

    for recycler in recycler_ids:

        distance = float(
            distance_lookup.loc[(centre, recycler)]
        )

        cost_per_kg = distance * COST_PER_KG_KM

        cost_records.append({
            "Centre_ID": centre,
            "Recycler_ID": recycler,
            "Distance_KM": distance,
            "Assumed_Cost_Per_KG_INR": cost_per_kg
        })

cost_df = pd.DataFrame(cost_records)

cost_matrix = cost_df.pivot(
    index="Centre_ID",
    columns="Recycler_ID",
    values="Assumed_Cost_Per_KG_INR"
)


# --------------------------------------------------
# 8. CREATE OR-TOOLS MODEL
# --------------------------------------------------

solver = pywraplp.Solver.CreateSolver("CBC")

if solver is None:
    solver = pywraplp.Solver.CreateSolver("SCIP")

if solver is None:
    raise RuntimeError(
        "No suitable OR-Tools solver is available."
    )

# Decision variable: quantity allocated in whole kilograms
allocation = {}

for centre in centre_ids:

    for recycler in recycler_ids:

        allocation[(centre, recycler)] = solver.IntVar(
            0,
            solver.infinity(),
            f"x_{centre}_{recycler}"
        )


# --------------------------------------------------
# 9. OBJECTIVE: MINIMISE TRANSPORT COST
# --------------------------------------------------

objective = solver.Objective()

for centre in centre_ids:

    for recycler in recycler_ids:

        unit_cost = cost_matrix.loc[centre, recycler]

        objective.SetCoefficient(
            allocation[(centre, recycler)],
            float(unit_cost)
        )

objective.SetMinimization()


# --------------------------------------------------
# 10. CONSTRAINT 1: ALLOCATE ALL CENTRE STOCK
# --------------------------------------------------

for _, row in centres.iterrows():

    centre = row["Centre_ID"]
    stock = int(row["Closing_Stock_KG"])

    solver.Add(
        solver.Sum(
            allocation[(centre, recycler)]
            for recycler in recycler_ids
        ) == stock
    )


# --------------------------------------------------
# 11. CONSTRAINT 2: RECYCLER CAPACITY
# --------------------------------------------------

for _, row in recyclers.iterrows():

    recycler = row["Simulated_Recycler_ID"]
    capacity = int(row["Available_Capacity_KG"])

    solver.Add(
        solver.Sum(
            allocation[(centre, recycler)]
            for centre in centre_ids
        ) <= capacity
    )


# --------------------------------------------------
# 12. SOLVE MODEL
# --------------------------------------------------

status = solver.Solve()

if status != pywraplp.Solver.OPTIMAL:

    raise RuntimeError(
        f"Optimal solution not found. Solver status: {status}"
    )


# --------------------------------------------------
# 13. EXTRACT ALLOCATION RESULTS
# --------------------------------------------------

results = []

for centre in centre_ids:

    for recycler in recycler_ids:

        quantity = allocation[
            (centre, recycler)
        ].solution_value()

        if quantity > 0:

            quantity = int(round(quantity))

            distance = float(
                distance_lookup.loc[(centre, recycler)]
            )

            estimated_cost = (
                quantity
                * distance
                * COST_PER_KG_KM
            )

            results.append({

                "Centre_ID": centre,
                "Recycler_ID": recycler,
                "Allocated_Quantity_KG": quantity,

                "Straight_Line_Distance_KM": round(
                    distance, 2
                ),

                "Assumed_Rate_INR_Per_Tonne_KM":
                    TRANSPORT_RATE_PER_TONNE_KM,

                "Estimated_Transport_Cost_INR": round(
                    estimated_cost, 2
                ),

                "Cost_Data_Status": "ASSUMED - SIMULATED",

                "Distance_Status":
                    "APPROXIMATE_HEADQUARTERS_REFERENCE",

                "Recycler_Status":
                    "SIMULATED - NOT APPROVED"
            })


allocation_df = pd.DataFrame(results)


# --------------------------------------------------
# 14. ADD CENTRE AND RECYCLER DETAILS
# --------------------------------------------------

allocation_df = allocation_df.merge(
    centres[
        ["Centre_ID", "District"]
    ].rename(
        columns={"District": "Centre_District"}
    ),
    on="Centre_ID",
    how="left"
)

allocation_df = allocation_df.merge(
    recyclers[
        [
            "Simulated_Recycler_ID",
            "Recycler_Name_Reference",
            "District"
        ]
    ].rename(
        columns={
            "Simulated_Recycler_ID": "Recycler_ID",
            "District": "Recycler_District"
        }
    ),
    on="Recycler_ID",
    how="left"
)


# --------------------------------------------------
# 15. CENTRE-WISE SUMMARY
# --------------------------------------------------

centre_summary = (
    allocation_df
    .groupby("Centre_ID", as_index=False)
    .agg(
        Total_Stock_Allocated_KG=(
            "Allocated_Quantity_KG", "sum"
        ),
        Estimated_Cost_INR=(
            "Estimated_Transport_Cost_INR", "sum"
        )
    )
    .merge(
        centres[
            ["Centre_ID", "District", "Closing_Stock_KG"]
        ],
        on="Centre_ID",
        how="left"
    )
)

centre_summary["Allocation_Check"] = (
    centre_summary["Total_Stock_Allocated_KG"]
    == centre_summary["Closing_Stock_KG"]
)


# --------------------------------------------------
# 16. RECYCLER-WISE SUMMARY
# --------------------------------------------------

recycler_summary = (
    allocation_df
    .groupby("Recycler_ID", as_index=False)
    .agg(
        Total_Quantity_Received_KG=(
            "Allocated_Quantity_KG", "sum"
        ),
        Estimated_Cost_INR=(
            "Estimated_Transport_Cost_INR", "sum"
        )
    )
)

recycler_summary = recyclers[
    [
        "Simulated_Recycler_ID",
        "Recycler_Name_Reference",
        "District",
        "Available_Capacity_KG"
    ]
].rename(
    columns={
        "Simulated_Recycler_ID": "Recycler_ID",
        "District": "Recycler_District"
    }
).merge(
    recycler_summary,
    on="Recycler_ID",
    how="left"
)

recycler_summary["Total_Quantity_Received_KG"] = (
    recycler_summary["Total_Quantity_Received_KG"]
    .fillna(0)
    .astype(int)
)

recycler_summary["Estimated_Cost_INR"] = (
    recycler_summary["Estimated_Cost_INR"]
    .fillna(0)
)

recycler_summary["Capacity_Check"] = (
    recycler_summary["Total_Quantity_Received_KG"]
    <= recycler_summary["Available_Capacity_KG"]
)


# --------------------------------------------------
# 17. MODEL SUMMARY
# --------------------------------------------------

total_quantity = int(
    allocation_df["Allocated_Quantity_KG"].sum()
)

total_cost = float(
    allocation_df["Estimated_Transport_Cost_INR"].sum()
)

total_centre_stock = int(
    centres["Closing_Stock_KG"].sum()
)

summary = pd.DataFrame({

    "Metric": [
        "Inventory Date",
        "Number of Collection Centres",
        "Number of Simulated Recyclers",
        "Total Centre Stock (KG)",
        "Total Stock Allocated (KG)",
        "Total Estimated Transport Cost (INR)",
        "Average Assumed Cost per KG (INR)",
        "Assumed Transport Rate (INR/Tonne-KM)",
        "Optimisation Status",
        "Data Classification"
    ],

    "Value": [
        latest_date.strftime("%Y-%m-%d"),
        len(centres),
        len(recyclers),
        total_centre_stock,
        total_quantity,
        round(total_cost, 2),
        round(total_cost / total_quantity, 4)
        if total_quantity > 0 else 0,
        TRANSPORT_RATE_PER_TONNE_KM,
        "OPTIMAL",
        "SIMULATED DEMONSTRATION ONLY"
    ]
})


# --------------------------------------------------
# 18. FINAL VALIDATION
# --------------------------------------------------

if total_quantity != total_centre_stock:
    raise ValueError(
        "Validation failed: total allocated stock "
        "does not match total centre stock."
    )

if not centre_summary["Allocation_Check"].all():
    raise ValueError(
        "Validation failed: centre stock allocation mismatch."
    )

if not recycler_summary["Capacity_Check"].all():
    raise ValueError(
        "Validation failed: recycler capacity exceeded."
    )

if (allocation_df["Allocated_Quantity_KG"] <= 0).any():
    raise ValueError("Invalid allocation quantity found.")


# --------------------------------------------------
# 19. EXPORT EXCEL WORKBOOK
# --------------------------------------------------

output_file = (
    OUTPUT_DIR / "Reverse_Logistics_Optimization.xlsx"
)

with pd.ExcelWriter(
    output_file,
    engine="openpyxl"
) as writer:

    summary.to_excel(
        writer,
        sheet_name="Model_Summary",
        index=False
    )

    allocation_df.to_excel(
        writer,
        sheet_name="Optimal_Allocation",
        index=False
    )

    centre_summary.to_excel(
        writer,
        sheet_name="Centre_Summary",
        index=False
    )

    recycler_summary.to_excel(
        writer,
        sheet_name="Recycler_Summary",
        index=False
    )

    distance_df.to_excel(
        writer,
        sheet_name="Distance_Input",
        index=False
    )

    cost_df.to_excel(
        writer,
        sheet_name="Calculated_Cost_Input",
        index=False
    )

    centres.to_excel(
        writer,
        sheet_name="Centre_Stock_Input",
        index=False
    )

    recyclers.to_excel(
        writer,
        sheet_name="Recycler_Capacity_Input",
        index=False
    )


# --------------------------------------------------
# 20. DISPLAY RESULTS
# --------------------------------------------------

print("\nREVERSE LOGISTICS OPTIMISATION")
print("--------------------------------------")

print(f"Inventory date: {latest_date.date()}")

print(f"Collection centres: {len(centres)}")

print(f"Simulated recyclers: {len(recyclers)}")

print(f"Total stock: {total_centre_stock:,} kg")

print(f"Total stock allocated: {total_quantity:,} kg")

print(f"Estimated transport cost: Rs. {total_cost:,.2f}")

print(
    "Average assumed cost per kg: "
    f"Rs. {total_cost / total_quantity:.4f}"
)

print(
    "Assumed transport rate: "
    f"Rs. {TRANSPORT_RATE_PER_TONNE_KM:.2f} per tonne-km"
)

print("\nOPTIMAL ALLOCATION")

print(
    allocation_df[
        [
            "Centre_District",
            "Recycler_Name_Reference",
            "Recycler_District",
            "Allocated_Quantity_KG",
            "Straight_Line_Distance_KM",
            "Estimated_Transport_Cost_INR"
        ]
    ].to_string(index=False)
)

print("\nVALIDATION")
print("--------------------------------------")
print("Centre stock allocation: PASS")
print("Recycler capacity constraints: PASS")
print("Distance combinations: PASS")
print("Total stock reconciliation: PASS")

print("\nOUTPUT FILE")
print(output_file)

print("\nNOTE:")
print("This is a simulated optimisation exercise.")
print("Distances are approximate headquarters references.")
print("Transport rates are assumed, not actual quotations.")
print("Recycler authorisations are not verified.")
