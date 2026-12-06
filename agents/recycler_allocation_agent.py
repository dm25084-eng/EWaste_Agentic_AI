
from pathlib import Path
import sqlite3
import math
import pandas as pd
from ortools.linear_solver import pywraplp


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "database" / "ewaste_management.db"
)

COLLECTION_FILE = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "collection_planning"
    / "Collection_Recommendations.csv"
)

DISTANCE_FILE = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "reverse_logistics"
    / "Centre_Recycler_Distance_Matrix.xlsx"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "recycler_allocation"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TRANSPORT_RATE_PER_TONNE_KM = 2.50


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def load_recycler_capacity():

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        query = """
            SELECT
                Simulated_Recycler_ID,
                Recycler_Name_Reference,
                District,
                Available_Capacity_KG,
                Data_Status,
                Authorisation_Verified
            FROM simulated_simulated_recycler_capacity
        """

        recyclers = pd.read_sql_query(
            query, connection
        )

    finally:
        connection.close()

    if recyclers.empty:
        raise ValueError("No recycler capacity records found.")

    if recyclers["Simulated_Recycler_ID"].duplicated().any():
        raise ValueError("Duplicate recycler IDs found.")

    recyclers["Available_Capacity_KG"] = pd.to_numeric(
        recyclers["Available_Capacity_KG"],
        errors="coerce"
    )

    if recyclers["Available_Capacity_KG"].isna().any():
        raise ValueError("Invalid recycler capacity values.")

    if (recyclers["Available_Capacity_KG"] < 0).any():
        raise ValueError("Negative recycler capacity found.")

    return recyclers


# --------------------------------------------------
# LOAD COLLECTION RECOMMENDATIONS
# --------------------------------------------------

def load_collection_requirements():

    if not COLLECTION_FILE.exists():
        raise FileNotFoundError(
            f"Collection recommendations not found: "
            f"{COLLECTION_FILE}"
        )

    centres = pd.read_csv(COLLECTION_FILE)

    required_columns = [
        "Centre_ID",
        "District",
        "Recommended_Collection_KG",
        "Priority",
        "Data_Status"
    ]

    missing = [
        column for column in required_columns
        if column not in centres.columns
    ]

    if missing:
        raise ValueError(
            f"Missing collection columns: {missing}"
        )

    centres["Recommended_Collection_KG"] = pd.to_numeric(
        centres["Recommended_Collection_KG"],
        errors="coerce"
    )

    if centres["Recommended_Collection_KG"].isna().any():
        raise ValueError("Invalid collection quantities.")

    if (centres["Recommended_Collection_KG"] < 0).any():
        raise ValueError("Negative collection quantity found.")

    if centres["Centre_ID"].duplicated().any():
        raise ValueError("Duplicate collection centre IDs found.")

    # Round up to whole kilograms so the recommendation
    # is not under-allocated.
    centres["Required_Allocation_KG"] = (
        centres["Recommended_Collection_KG"].apply(
            lambda value: math.ceil(value)
        )
    )

    centres = centres[
        centres["Required_Allocation_KG"] > 0
    ].copy()

    if centres.empty:
        raise ValueError(
            "No collection quantity requires allocation."
        )

    return centres


# --------------------------------------------------
# LOAD DISTANCE MATRIX
# --------------------------------------------------

def load_distance_data():

    if not DISTANCE_FILE.exists():
        raise FileNotFoundError(
            f"Distance matrix not found: {DISTANCE_FILE}"
        )

    distances = pd.read_excel(
        DISTANCE_FILE,
        sheet_name="Distance_Detail"
    )

    required_columns = [
        "Centre_ID",
        "Centre_District",
        "Recycler_ID",
        "Recycler_District",
        "Straight_Line_Distance_KM",
        "Distance_Status"
    ]

    missing = [
        column for column in required_columns
        if column not in distances.columns
    ]

    if missing:
        raise ValueError(
            f"Missing distance columns: {missing}"
        )

    distances["Straight_Line_Distance_KM"] = pd.to_numeric(
        distances["Straight_Line_Distance_KM"],
        errors="coerce"
    )

    if distances["Straight_Line_Distance_KM"].isna().any():
        raise ValueError("Missing or invalid distances found.")

    if (distances["Straight_Line_Distance_KM"] <= 0).any():
        raise ValueError("Zero or negative distance found.")

    if distances.duplicated(
        subset=["Centre_ID", "Recycler_ID"]
    ).any():
        raise ValueError("Duplicate centre-recycler distances found.")

    return distances


# --------------------------------------------------
# PREPARE OPTIMISATION INPUTS
# --------------------------------------------------

def prepare_inputs(centres, recyclers, distances):

    valid_centre_ids = set(centres["Centre_ID"])

    valid_recycler_ids = set(
        recyclers["Simulated_Recycler_ID"]
    )

    distances = distances[
        distances["Centre_ID"].isin(valid_centre_ids)
        & distances["Recycler_ID"].isin(valid_recycler_ids)
    ].copy()

    expected_pairs = (
        len(valid_centre_ids) * len(valid_recycler_ids)
    )

    actual_pairs = len(distances)

    if actual_pairs != expected_pairs:
        raise ValueError(
            f"Distance matrix incomplete. Expected "
            f"{expected_pairs} pairs, found {actual_pairs}."
        )

    if set(distances["Centre_ID"]) != valid_centre_ids:
        raise ValueError("Some centres have no distance records.")

    if set(distances["Recycler_ID"]) != valid_recycler_ids:
        raise ValueError("Some recyclers have no distance records.")

    # This is a demonstration optimisation only.
    # Do not use unverified recyclers for real dispatch.
    if not recyclers["Authorisation_Verified"].astype(str).str.contains(
        "NO - DO NOT USE FOR REAL DISPATCH",
        case=False,
        na=False
    ).all():
        raise ValueError(
            "Unexpected authorisation status. "
            "Review recycler records before proceeding."
        )

    if not recyclers["Data_Status"].astype(str).str.upper().str.contains(
        "SIMULATED"
    ).all():
        raise ValueError(
            "Recycler capacity data is not consistently labelled simulated."
        )

    return distances


# --------------------------------------------------
# COST CALCULATION
# --------------------------------------------------

def calculate_transport_cost(quantity_kg, distance_km):

    # Cost = tonnes x distance x rate per tonne-km

    quantity_tonnes = quantity_kg / 1000

    return (
        quantity_tonnes
        * distance_km
        * TRANSPORT_RATE_PER_TONNE_KM
    )


# --------------------------------------------------
# OR-TOOLS OPTIMISATION
# --------------------------------------------------

def optimise_allocation(centres, recyclers, distances):

    solver = pywraplp.Solver.CreateSolver("CBC")

    if solver is None:
        solver = pywraplp.Solver.CreateSolver("SCIP")

    if solver is None:
        raise RuntimeError(
            "OR-Tools CBC/SCIP solver is unavailable."
        )

    centre_ids = centres["Centre_ID"].tolist()

    recycler_ids = (
        recyclers["Simulated_Recycler_ID"].tolist()
    )

    demand = dict(
        zip(
            centres["Centre_ID"],
            centres["Required_Allocation_KG"]
        )
    )

    capacity = dict(
        zip(
            recyclers["Simulated_Recycler_ID"],
            recyclers["Available_Capacity_KG"]
        )
    )

    distance_lookup = {
        (row["Centre_ID"], row["Recycler_ID"]):
        float(row["Straight_Line_Distance_KM"])
        for _, row in distances.iterrows()
    }

    # Check total available capacity before solving.

    total_demand = sum(demand.values())

    total_capacity = sum(capacity.values())

    if total_capacity < total_demand:
        raise ValueError(
            f"Insufficient recycler capacity. "
            f"Demand={total_demand} kg, "
            f"Capacity={total_capacity} kg."
        )

    # Decision variable: quantity allocated from each
    # collection centre to each recycler.

    allocation = {}

    for centre_id in centre_ids:

        for recycler_id in recycler_ids:

            allocation[(centre_id, recycler_id)] = (
                solver.IntVar(
                    0,
                    solver.infinity(),
                    f"x_{centre_id}_{recycler_id}"
                )
            )

    # Objective: minimise total transport cost.

    objective = solver.Objective()

    for centre_id in centre_ids:

        for recycler_id in recycler_ids:

            distance = distance_lookup[
                (centre_id, recycler_id)
            ]

            unit_cost = calculate_transport_cost(
                1, distance
            )

            objective.SetCoefficient(
                allocation[(centre_id, recycler_id)],
                unit_cost
            )

    objective.SetMinimization()

    # Every centre's recommended quantity must be allocated.

    for centre_id in centre_ids:

        solver.Add(
            solver.Sum(
                allocation[(centre_id, recycler_id)]
                for recycler_id in recycler_ids
            ) == demand[centre_id]
        )

    # Total allocation to a recycler cannot exceed
    # its available simulated capacity.

    for recycler_id in recycler_ids:

        solver.Add(
            solver.Sum(
                allocation[(centre_id, recycler_id)]
                for centre_id in centre_ids
            ) <= capacity[recycler_id]
        )

    status = solver.Solve()

    if status != pywraplp.Solver.OPTIMAL:
        raise RuntimeError(
            "Optimal allocation could not be found. "
            f"Solver status: {status}"
        )

    # Extract allocation results.

    allocation_rows = []

    for centre_id in centre_ids:

        for recycler_id in recycler_ids:

            quantity = allocation[
                (centre_id, recycler_id)
            ].solution_value()

            if quantity > 0:

                distance = distance_lookup[
                    (centre_id, recycler_id)
                ]

                cost = calculate_transport_cost(
                    quantity, distance
                )

                centre_district = centres.loc[
                    centres["Centre_ID"] == centre_id,
                    "District"
                ].iloc[0]

                recycler_record = recyclers.loc[
                    recyclers["Simulated_Recycler_ID"]
                    == recycler_id
                ].iloc[0]

                allocation_rows.append({

                    "Centre_ID": centre_id,

                    "Centre_District": centre_district,

                    "Recycler_ID": recycler_id,

                    "Recycler_Name": recycler_record[
                        "Recycler_Name_Reference"
                    ],

                    "Recycler_District": recycler_record[
                        "District"
                    ],

                    "Allocated_Quantity_KG": int(
                        round(quantity)
                    ),

                    "Distance_KM": distance,

                    "Estimated_Transport_Cost_INR": cost,

                    "Authorisation_Verified": (
                        recycler_record["Authorisation_Verified"]
                    ),

                    "Allocation_Status": (
                        "SIMULATED - NOT APPROVED FOR DISPATCH"
                    )

                })

    allocation_df = pd.DataFrame(allocation_rows)

    return allocation_df, solver.Objective().Value()


# --------------------------------------------------
# VALIDATE ALLOCATION
# --------------------------------------------------

def validate_allocation(
    centres,
    recyclers,
    allocation_df
):

    centre_check = allocation_df.groupby(
        "Centre_ID"
    )["Allocated_Quantity_KG"].sum()

    recycler_check = allocation_df.groupby(
        "Recycler_ID"
    )["Allocated_Quantity_KG"].sum()

    demand = dict(
        zip(
            centres["Centre_ID"],
            centres["Required_Allocation_KG"]
        )
    )

    capacity = dict(
        zip(
            recyclers["Simulated_Recycler_ID"],
            recyclers["Available_Capacity_KG"]
        )
    )

    for centre_id, required in demand.items():

        allocated = int(centre_check.get(centre_id, 0))

        if allocated != required:
            raise ValueError(
                f"Stock allocation mismatch for {centre_id}."
            )

    for recycler_id, allocated in recycler_check.items():

        if allocated > capacity[recycler_id]:
            raise ValueError(
                f"Capacity exceeded for {recycler_id}."
            )

    return True


# --------------------------------------------------
# SAVE OUTPUTS
# --------------------------------------------------

def save_outputs(
    centres,
    recyclers,
    distances,
    allocation_df,
    objective_value
):

    allocation_df = allocation_df.round({
        "Distance_KM": 2,
        "Estimated_Transport_Cost_INR": 2
    })

    centre_summary = allocation_df.groupby(
        ["Centre_ID", "Centre_District"],
        as_index=False
    ).agg(
        Required_Quantity_KG=(
            "Allocated_Quantity_KG", "sum"
        ),
        Estimated_Cost_INR=(
            "Estimated_Transport_Cost_INR", "sum"
        )
    )

    recycler_summary = allocation_df.groupby(
        ["Recycler_ID", "Recycler_Name", "Recycler_District"],
        as_index=False
    ).agg(
        Allocated_Quantity_KG=(
            "Allocated_Quantity_KG", "sum"
        ),
        Estimated_Cost_INR=(
            "Estimated_Transport_Cost_INR", "sum"
        )
    )

    summary = pd.DataFrame([{

        "Centres_Analysed": len(centres),

        "Simulated_Recyclers": len(recyclers),

        "Total_Required_Quantity_KG": int(
            centres["Required_Allocation_KG"].sum()
        ),

        "Total_Allocated_Quantity_KG": int(
            allocation_df["Allocated_Quantity_KG"].sum()
        ),

        "Estimated_Total_Transport_Cost_INR": round(
            objective_value, 2
        ),

        "Assumed_Rate_INR_Per_Tonne_KM": (
            TRANSPORT_RATE_PER_TONNE_KM
        ),

        "Optimisation_Status": "OPTIMAL",

        "Data_Status": "SIMULATED",

        "Dispatch_Authorisation": (
            "NOT APPROVED - HUMAN VERIFICATION REQUIRED"
        )

    }])

    output_file = (
        OUTPUT_DIR / "Recycler_Allocation_Report.xlsx"
    )

    with pd.ExcelWriter(
        output_file, engine="openpyxl"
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

        centres.to_excel(
            writer,
            sheet_name="Collection_Input",
            index=False
        )

        recyclers.to_excel(
            writer,
            sheet_name="Recycler_Capacity_Input",
            index=False
        )

        distances.to_excel(
            writer,
            sheet_name="Distance_Input",
            index=False
        )

    return output_file


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\n" + "=" * 60)
    print("E-WASTE RECYCLER ALLOCATION AGENT")
    print("=" * 60)

    centres = load_collection_requirements()

    recyclers = load_recycler_capacity()

    distances = load_distance_data()

    distances = prepare_inputs(
        centres,
        recyclers,
        distances
    )

    allocation_df, objective_value = optimise_allocation(
        centres,
        recyclers,
        distances
    )

    validate_allocation(
        centres,
        recyclers,
        allocation_df
    )

    output_file = save_outputs(
        centres,
        recyclers,
        distances,
        allocation_df,
        objective_value
    )

    print("\nOPTIMAL ALLOCATION\n")

    print(
        allocation_df.to_string(index=False)
    )

    print("\nALLOCATION SUMMARY")

    print(
        "Collection centres:",
        len(centres)
    )

    print(
        "Simulated recyclers:",
        len(recyclers)
    )

    print(
        "Total required quantity:",
        centres["Required_Allocation_KG"].sum(),
        "kg"
    )

    print(
        "Total allocated quantity:",
        allocation_df["Allocated_Quantity_KG"].sum(),
        "kg"
    )

    print(
        "Estimated transport cost:",
        f"Rs. {objective_value:.2f}"
    )

    print("\nVALIDATION")

    print("Centre stock allocation: PASSED")

    print("Recycler capacity limits: PASSED")

    print("Distance matrix completeness: PASSED")

    print("\nIMPORTANT")

    print(
        "All recycler records are simulated and unverified."
    )

    print(
        "This output is not an approved real-world dispatch plan."
    )

    print("\nOUTPUT FILE")

    print(output_file)

    print("\nRecycler allocation completed successfully.")


if __name__ == "__main__":
    main()
