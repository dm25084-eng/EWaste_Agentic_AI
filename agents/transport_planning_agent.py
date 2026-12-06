
from pathlib import Path
import math
import pandas as pd


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ALLOCATION_FILE = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "recycler_allocation"
    / "Recycler_Allocation_Report.xlsx"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "transport_planning"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VEHICLE_CAPACITY_KG = 1000


# --------------------------------------------------
# LOAD ALLOCATION DATA
# --------------------------------------------------

def load_allocation_data():

    if not ALLOCATION_FILE.exists():
        raise FileNotFoundError(
            f"Allocation report not found: {ALLOCATION_FILE}"
        )

    allocation = pd.read_excel(
        ALLOCATION_FILE,
        sheet_name="Optimal_Allocation"
    )

    required_columns = [
        "Centre_ID",
        "Centre_District",
        "Recycler_ID",
        "Recycler_Name",
        "Recycler_District",
        "Allocated_Quantity_KG",
        "Distance_KM",
        "Estimated_Transport_Cost_INR",
        "Authorisation_Verified",
        "Allocation_Status"
    ]

    missing = [
        column for column in required_columns
        if column not in allocation.columns
    ]

    if missing:
        raise ValueError(
            f"Missing allocation columns: {missing}"
        )

    numeric_columns = [
        "Allocated_Quantity_KG",
        "Distance_KM",
        "Estimated_Transport_Cost_INR"
    ]

    for column in numeric_columns:

        allocation[column] = pd.to_numeric(
            allocation[column],
            errors="coerce"
        )

    if allocation[numeric_columns].isna().any().any():
        raise ValueError(
            "Invalid quantity, distance or cost found."
        )

    if (allocation["Allocated_Quantity_KG"] <= 0).any():
        raise ValueError("Invalid allocation quantity found.")

    if (allocation["Distance_KM"] <= 0).any():
        raise ValueError("Invalid distance found.")

    if allocation[
        ["Centre_ID", "Recycler_ID"]
    ].duplicated().any():
        raise ValueError(
            "Duplicate centre-recycler allocation found."
        )

    return allocation


# --------------------------------------------------
# GENERATE VEHICLE TRIPS
# --------------------------------------------------

def generate_transport_plan(allocation):

    trips = []

    vehicle_number = 1

    for _, row in allocation.iterrows():

        quantity = int(row["Allocated_Quantity_KG"])

        required_trips = math.ceil(
            quantity / VEHICLE_CAPACITY_KG
        )

        remaining_quantity = quantity

        for trip_number in range(1, required_trips + 1):

            load_quantity = min(
                remaining_quantity,
                VEHICLE_CAPACITY_KG
            )

            remaining_quantity -= load_quantity

            # Allocate the existing estimated transport cost
            # proportionally to the quantity on this trip.

            trip_cost = (
                float(row["Estimated_Transport_Cost_INR"])
                * load_quantity
                / quantity
            )

            trips.append({

                "Trip_ID": f"TRIP_{vehicle_number:03d}",

                "Vehicle_ID": f"SIM_VEH_{vehicle_number:03d}",

                "Centre_ID": row["Centre_ID"],

                "Origin_District": row["Centre_District"],

                "Recycler_ID": row["Recycler_ID"],

                "Recycler_Name": row["Recycler_Name"],

                "Destination_District": row["Recycler_District"],

                "Trip_Number_For_Allocation": trip_number,

                "Vehicle_Capacity_KG": VEHICLE_CAPACITY_KG,

                "Planned_Load_KG": load_quantity,

                "Unused_Capacity_KG": (
                    VEHICLE_CAPACITY_KG - load_quantity
                ),

                "Vehicle_Utilisation_Percent": round(
                    load_quantity / VEHICLE_CAPACITY_KG * 100,
                    2
                ),

                "One_Way_Distance_KM": round(
                    float(row["Distance_KM"]), 2
                ),

                "Estimated_Transport_Cost_INR": round(
                    trip_cost, 2
                ),

                "Authorisation_Verified": (
                    row["Authorisation_Verified"]
                ),

                "Trip_Status": (
                    "PROPOSED - HUMAN APPROVAL REQUIRED"
                ),

                "Data_Status": "SIMULATED"

            })

            vehicle_number += 1

    return pd.DataFrame(trips)


# --------------------------------------------------
# VALIDATE TRANSPORT PLAN
# --------------------------------------------------

def validate_transport_plan(allocation, transport_plan):

    # Check that every allocation is fully covered.

    original_quantity = int(
        allocation["Allocated_Quantity_KG"].sum()
    )

    planned_quantity = int(
        transport_plan["Planned_Load_KG"].sum()
    )

    if original_quantity != planned_quantity:
        raise ValueError(
            "Transport quantity does not match allocation quantity."
        )

    # No vehicle should exceed its capacity.

    if (
        transport_plan["Planned_Load_KG"]
        > VEHICLE_CAPACITY_KG
    ).any():

        raise ValueError(
            "Vehicle capacity exceeded."
        )

    # Check allocation-wise quantity reconciliation.

    original = allocation.groupby(
        ["Centre_ID", "Recycler_ID"]
    )["Allocated_Quantity_KG"].sum()

    planned = transport_plan.groupby(
        ["Centre_ID", "Recycler_ID"]
    )["Planned_Load_KG"].sum()

    comparison = pd.concat(
        [original, planned],
        axis=1
    ).fillna(0)

    comparison.columns = [
        "Allocated_Quantity_KG",
        "Planned_Load_KG"
    ]

    if not (
        comparison["Allocated_Quantity_KG"]
        == comparison["Planned_Load_KG"]
    ).all():

        raise ValueError(
            "Centre-recycler trip reconciliation failed."
        )

    return True


# --------------------------------------------------
# CREATE SUMMARY
# --------------------------------------------------

def create_transport_summary(transport_plan):

    summary = pd.DataFrame([{

        "Total_Trips": len(transport_plan),

        "Total_Vehicles_Required": (
            transport_plan["Vehicle_ID"].nunique()
        ),

        "Vehicle_Capacity_KG": VEHICLE_CAPACITY_KG,

        "Total_Planned_Quantity_KG": int(
            transport_plan["Planned_Load_KG"].sum()
        ),

        "Total_One_Way_Distance_KM": round(
            transport_plan["One_Way_Distance_KM"].sum(),
            2
        ),

        "Estimated_Transport_Cost_INR": round(
            transport_plan[
                "Estimated_Transport_Cost_INR"
            ].sum(),
            2
        ),

        "Average_Vehicle_Utilisation_Percent": round(
            transport_plan[
                "Vehicle_Utilisation_Percent"
            ].mean(),
            2
        ),

        "Fleet_Status": "SIMULATED - AVAILABILITY NOT VERIFIED",

        "Approval_Status": "PENDING HUMAN APPROVAL"

    }])

    return summary


# --------------------------------------------------
# SAVE OUTPUTS
# --------------------------------------------------

def save_outputs(transport_plan, summary):

    excel_file = (
        OUTPUT_DIR / "Transport_Planning_Report.xlsx"
    )

    csv_file = (
        OUTPUT_DIR / "Proposed_Transport_Schedule.csv"
    )

    with pd.ExcelWriter(
        excel_file,
        engine="openpyxl"
    ) as writer:

        summary.to_excel(
            writer,
            sheet_name="Transport_Summary",
            index=False
        )

        transport_plan.to_excel(
            writer,
            sheet_name="Proposed_Trips",
            index=False
        )

    transport_plan.to_csv(
        csv_file,
        index=False
    )

    return excel_file, csv_file


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\n" + "=" * 60)
    print("E-WASTE TRANSPORT PLANNING AGENT")
    print("=" * 60)

    allocation = load_allocation_data()

    transport_plan = generate_transport_plan(
        allocation
    )

    validate_transport_plan(
        allocation,
        transport_plan
    )

    summary = create_transport_summary(
        transport_plan
    )

    excel_file, csv_file = save_outputs(
        transport_plan,
        summary
    )

    print("\nPROPOSED TRANSPORT SCHEDULE\n")

    print(
        transport_plan.to_string(index=False)
    )

    print("\nTRANSPORT SUMMARY\n")

    print(
        summary.to_string(index=False)
    )

    print("\nVALIDATION")

    print("Vehicle capacity: PASSED")

    print("Total quantity reconciliation: PASSED")

    print("Centre-recycler allocation reconciliation: PASSED")

    print("\nOUTPUT FILES")

    print("Excel:", excel_file)

    print("CSV:", csv_file)

    print("\nIMPORTANT")

    print(
        "Vehicle IDs and fleet availability are simulated."
    )

    print(
        "Transport schedules require human approval."
    )

    print(
        "Recycler authorisation must be independently verified."
    )

    print("\nTransport planning completed successfully.")


if __name__ == "__main__":
    main()
