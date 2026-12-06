
from pathlib import Path

import pandas as pd
from ortools.linear_solver import pywraplp


# ==================================================
# 1. PROJECT PATHS AND SCENARIO SETTINGS
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

INVENTORY_FILE = (
    ROOT / "data/processed/simulated/"
    "simulated_daily_inventory.csv"
)

RECYCLER_FILE = (
    ROOT / "data/processed/simulated/"
    "simulated_recycler_capacity.csv"
)

DISTANCE_FILE = (
    ROOT / "data/model_outputs/reverse_logistics/"
    "Centre_Recycler_Distance_Matrix.xlsx"
)

OUTPUT_DIR = (
    ROOT / "data/model_outputs/scenario_analysis"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

BASE_TRANSPORT_RATE = 2.50
DEMAND_INCREASE = 0.20
TRANSPORT_INCREASE = 0.25


# ==================================================
# 2. LOAD INPUT DATA
# ==================================================

inventory = pd.read_csv(INVENTORY_FILE)
recyclers = pd.read_csv(RECYCLER_FILE)

distance_df = pd.read_excel(
    DISTANCE_FILE,
    sheet_name="Distance_Detail"
)

inventory["Date"] = pd.to_datetime(
    inventory["Date"],
    errors="coerce"
)

if inventory["Date"].isna().any():
    raise ValueError("Invalid inventory dates found.")

latest_date = inventory["Date"].max()

latest_inventory = inventory[
    inventory["Date"] == latest_date
].copy()


# ==================================================
# 3. PREPARE COLLECTION CENTRE STOCK
# ==================================================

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

centres["Closing_Stock_KG"] = pd.to_numeric(
    centres["Closing_Stock_KG"],
    errors="coerce"
)

if centres["Closing_Stock_KG"].isna().any():
    raise ValueError("Invalid centre stock values.")

if (centres["Closing_Stock_KG"] < 0).any():
    raise ValueError("Negative centre stock found.")

centres["Closing_Stock_KG"] = (
    centres["Closing_Stock_KG"].round().astype(int)
)


# ==================================================
# 4. PREPARE RECYCLER CAPACITY
# ==================================================

required_recycler_columns = [
    "Simulated_Recycler_ID",
    "Recycler_Name_Reference",
    "District",
    "Available_Capacity_KG",
    "Data_Status"
]

if not set(required_recycler_columns).issubset(
    recyclers.columns
):
    raise ValueError(
        "Required recycler columns are missing."
    )

if not recyclers["Data_Status"].astype(str).str.startswith(
    "SIMULATED"
).all():
    raise ValueError(
        "Unexpected recycler records found."
    )

recyclers["Available_Capacity_KG"] = pd.to_numeric(
    recyclers["Available_Capacity_KG"],
    errors="coerce"
)

if recyclers["Available_Capacity_KG"].isna().any():
    raise ValueError("Invalid recycler capacity values.")

if (recyclers["Available_Capacity_KG"] < 0).any():
    raise ValueError("Negative recycler capacity found.")

recyclers["Available_Capacity_KG"] = (
    recyclers["Available_Capacity_KG"].round().astype(int)
)

if recyclers["Simulated_Recycler_ID"].duplicated().any():
    raise ValueError("Duplicate recycler IDs found.")


# ==================================================
# 5. PREPARE DISTANCE MATRIX
# ==================================================

required_distance_columns = [
    "Centre_ID",
    "Recycler_ID",
    "Straight_Line_Distance_KM"
]

if not set(required_distance_columns).issubset(
    distance_df.columns
):
    raise ValueError("Required distance columns are missing.")

distance_df["Straight_Line_Distance_KM"] = pd.to_numeric(
    distance_df["Straight_Line_Distance_KM"],
    errors="coerce"
)

if distance_df["Straight_Line_Distance_KM"].isna().any():
    raise ValueError("Invalid distance values found.")

if (distance_df["Straight_Line_Distance_KM"] <= 0).any():
    raise ValueError("Zero or negative distance found.")

if distance_df.duplicated(
    subset=["Centre_ID", "Recycler_ID"]
).any():
    raise ValueError("Duplicate distance combinations found.")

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

if expected_pairs != available_pairs:
    raise ValueError(
        "Distance matrix does not match all centre-recycler pairs."
    )

distance_lookup = distance_df.set_index(
    ["Centre_ID", "Recycler_ID"]
)["Straight_Line_Distance_KM"]


# ==================================================
# 6. OPTIMISATION FUNCTION
# ==================================================

def solve_scenario(
    scenario_name,
    stock_multiplier=1.0,
    transport_rate=BASE_TRANSPORT_RATE,
    unavailable_recycler=None
):

    solver = pywraplp.Solver.CreateSolver("CBC")

    if solver is None:
        solver = pywraplp.Solver.CreateSolver("SCIP")

    if solver is None:
        raise RuntimeError("OR-Tools solver is unavailable.")

    # Scenario-specific centre stock
    scenario_stock = {}

    for _, row in centres.iterrows():

        centre = row["Centre_ID"]
        original_stock = int(row["Closing_Stock_KG"])

        scenario_stock[centre] = int(
            round(original_stock * stock_multiplier)
        )

    # Decision variables
    allocation = {}

    for centre in centre_ids:

        for recycler in recycler_ids:

            allocation[(centre, recycler)] = solver.IntVar(
                0,
                solver.infinity(),
                f"x_{centre}_{recycler}"
            )

    # Objective: minimise transport cost
    objective = solver.Objective()

    cost_per_kg_km = transport_rate / 1000

    for centre in centre_ids:

        for recycler in recycler_ids:

            distance = float(
                distance_lookup.loc[(centre, recycler)]
            )

            unit_cost = distance * cost_per_kg_km

            objective.SetCoefficient(
                allocation[(centre, recycler)],
                unit_cost
            )

    objective.SetMinimization()

    # Constraint 1: allocate all centre stock
    for centre in centre_ids:

        solver.Add(
            solver.Sum(
                allocation[(centre, recycler)]
                for recycler in recycler_ids
            ) == scenario_stock[centre]
        )

    # Constraint 2: respect recycler capacity
    for _, row in recyclers.iterrows():

        recycler = row["Simulated_Recycler_ID"]
        capacity = int(row["Available_Capacity_KG"])

        if recycler == unavailable_recycler:
            capacity = 0

        solver.Add(
            solver.Sum(
                allocation[(centre, recycler)]
                for centre in centre_ids
            ) <= capacity
        )

    # Solve
    status = solver.Solve()

    if status != pywraplp.Solver.OPTIMAL:

        return {
            "scenario_name": scenario_name,
            "status": "NOT OPTIMAL",
            "total_quantity": 0,
            "total_cost": None,
            "allocation_records": []
        }

    # Extract allocations
    allocation_records = []

    total_quantity = 0
    total_cost = 0

    for centre in centre_ids:

        for recycler in recycler_ids:

            quantity = int(round(
                allocation[(centre, recycler)].solution_value()
            ))

            if quantity > 0:

                distance = float(
                    distance_lookup.loc[(centre, recycler)]
                )

                estimated_cost = (
                    quantity
                    * distance
                    * cost_per_kg_km
                )

                total_quantity += quantity
                total_cost += estimated_cost

                allocation_records.append({

                    "Scenario": scenario_name,
                    "Centre_ID": centre,
                    "Recycler_ID": recycler,
                    "Allocated_Quantity_KG": quantity,
                    "Distance_KM": round(distance, 2),
                    "Transport_Rate_INR_Per_Tonne_KM":
                        transport_rate,
                    "Estimated_Cost_INR": round(
                        estimated_cost, 2
                    ),
                    "Data_Status": "SIMULATED"
                })

    # Check stock allocation
    expected_quantity = sum(scenario_stock.values())

    if total_quantity != expected_quantity:
        raise ValueError(
            f"Stock reconciliation failed in {scenario_name}."
        )

    return {
        "scenario_name": scenario_name,
        "status": "OPTIMAL",
        "total_quantity": total_quantity,
        "total_cost": round(total_cost, 2),
        "allocation_records": allocation_records
    }


# ==================================================
# 7. BASELINE SCENARIO
# ==================================================

scenario_results = []
all_allocations = []

baseline = solve_scenario(
    scenario_name="Baseline",
    stock_multiplier=1.0,
    transport_rate=BASE_TRANSPORT_RATE
)

scenario_results.append(baseline)

all_allocations.extend(
    baseline["allocation_records"]
)


# ==================================================
# 8. SCENARIO 1: DEMAND INCREASE BY 20%
# ==================================================

demand_scenario = solve_scenario(
    scenario_name="Demand Increase 20%",
    stock_multiplier=1 + DEMAND_INCREASE,
    transport_rate=BASE_TRANSPORT_RATE
)

scenario_results.append(demand_scenario)

all_allocations.extend(
    demand_scenario["allocation_records"]
)


# ==================================================
# 9. SCENARIO 2: TRANSPORT RATE INCREASE BY 25%
# ==================================================

transport_scenario = solve_scenario(
    scenario_name="Transport Cost Increase 25%",
    stock_multiplier=1.0,
    transport_rate=(
        BASE_TRANSPORT_RATE * (1 + TRANSPORT_INCREASE)
    )
)

scenario_results.append(transport_scenario)

all_allocations.extend(
    transport_scenario["allocation_records"]
)


# ==================================================
# 10. SCENARIO 3: TEST EACH RECYCLER OUTAGE
# ==================================================

outage_results = []
outage_allocations = []

for recycler_id in recycler_ids:

    recycler_name = recyclers.loc[
        recyclers["Simulated_Recycler_ID"] == recycler_id,
        "Recycler_Name_Reference"
    ].iloc[0]

    result = solve_scenario(
        scenario_name=f"Outage - {recycler_id}",
        stock_multiplier=1.0,
        transport_rate=BASE_TRANSPORT_RATE,
        unavailable_recycler=recycler_id
    )

    outage_results.append({

        "Unavailable_Recycler_ID": recycler_id,
        "Recycler_Name": recycler_name,
        "Solver_Status": result["status"],
        "Total_Quantity_Allocated_KG":
            result["total_quantity"],
        "Estimated_Cost_INR":
            result["total_cost"]

    })

    outage_allocations.extend(
        result["allocation_records"]
    )


# ==================================================
# 11. CREATE SCENARIO SUMMARY
# ==================================================

baseline_cost = baseline["total_cost"]

summary_records = []

for result in scenario_results:

    cost = result["total_cost"]

    if cost is not None and baseline_cost > 0:

        cost_change = round(
            cost - baseline_cost, 2
        )

        cost_change_percent = round(
            (cost - baseline_cost) / baseline_cost * 100,
            2
        )

    else:
        cost_change = None
        cost_change_percent = None

    summary_records.append({

        "Scenario": result["scenario_name"],
        "Solver_Status": result["status"],
        "Total_Allocated_KG": result["total_quantity"],
        "Estimated_Transport_Cost_INR": cost,
        "Cost_Change_INR": cost_change,
        "Cost_Change_Percent": cost_change_percent

    })

scenario_summary = pd.DataFrame(summary_records)

outage_df = pd.DataFrame(outage_results)

allocation_df = pd.DataFrame(all_allocations)

outage_allocation_df = pd.DataFrame(outage_allocations)


# ==================================================
# 12. ADD BASELINE COMPARISON TO OUTAGE ANALYSIS
# ==================================================

if baseline_cost is not None:

    outage_df["Cost_Change_From_Baseline_INR"] = (
        outage_df["Estimated_Cost_INR"] - baseline_cost
    ).round(2)

    outage_df["Cost_Change_From_Baseline_Percent"] = (
        (
            outage_df["Estimated_Cost_INR"] - baseline_cost
        ) / baseline_cost * 100
    ).round(2)


# ==================================================
# 13. EXPORT EXCEL WORKBOOK
# ==================================================

output_file = (
    OUTPUT_DIR / "Scenario_Sensitivity_Analysis.xlsx"
)

with pd.ExcelWriter(
    output_file,
    engine="openpyxl"
) as writer:

    scenario_summary.to_excel(
        writer,
        sheet_name="Scenario_Summary",
        index=False
    )

    allocation_df.to_excel(
        writer,
        sheet_name="Allocation_Detail",
        index=False
    )

    outage_df.to_excel(
        writer,
        sheet_name="Recycler_Outages",
        index=False
    )

    outage_allocation_df.to_excel(
        writer,
        sheet_name="Outage_Allocations",
        index=False
    )

    centres.to_excel(
        writer,
        sheet_name="Input_Stock",
        index=False
    )

    recyclers.to_excel(
        writer,
        sheet_name="Input_Capacity",
        index=False
    )

    distance_df.to_excel(
        writer,
        sheet_name="Distance_Input",
        index=False
    )


# ==================================================
# 14. DISPLAY RESULTS
# ==================================================

print("\nSCENARIO AND SENSITIVITY ANALYSIS")
print("=" * 55)

print("\nSCENARIO SUMMARY")
print(scenario_summary.to_string(index=False))

print("\nRECYCLER OUTAGE ANALYSIS")
print(outage_df.to_string(index=False))

print("\nVALIDATION")
print("-" * 55)

print(
    "Baseline stock allocated:",
    baseline["total_quantity"], "kg"
)

print(
    "Baseline solver status:",
    baseline["status"]
)

print(
    "Demand increase scenario:",
    demand_scenario["status"]
)

print(
    "Transport increase scenario:",
    transport_scenario["status"]
)

print(
    "Recycler outage scenarios tested:",
    len(outage_df)
)

print("\nOUTPUT FILE")
print(output_file)

print("\nNOTE:")
print("All scenario inputs are simulated assumptions.")
print("Transport rates and distances are not verified quotations.")
print("Recycler capacities and availability are not approved for dispatch.")
