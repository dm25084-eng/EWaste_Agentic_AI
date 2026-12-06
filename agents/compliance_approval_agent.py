
from pathlib import Path
import sqlite3
import pandas as pd
from datetime import datetime


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "database" / "ewaste_management.db"
)

TRANSPORT_FILE = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "transport_planning"
    / "Transport_Planning_Report.xlsx"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "compliance_approval"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VEHICLE_CAPACITY_KG = 1000


# --------------------------------------------------
# LOAD TRANSPORT PROPOSALS
# --------------------------------------------------

def load_transport_proposals():

    if not TRANSPORT_FILE.exists():
        raise FileNotFoundError(
            f"Transport report not found: {TRANSPORT_FILE}"
        )

    trips = pd.read_excel(
        TRANSPORT_FILE,
        sheet_name="Proposed_Trips"
    )

    required_columns = [
        "Trip_ID",
        "Vehicle_ID",
        "Centre_ID",
        "Recycler_ID",
        "Recycler_Name",
        "Planned_Load_KG",
        "Vehicle_Capacity_KG",
        "One_Way_Distance_KM",
        "Authorisation_Verified",
        "Data_Status"
    ]

    missing = [
        column for column in required_columns
        if column not in trips.columns
    ]

    if missing:
        raise ValueError(
            f"Missing transport columns: {missing}"
        )

    if trips.empty:
        raise ValueError("No proposed transport trips found.")

    if trips["Trip_ID"].duplicated().any():
        raise ValueError("Duplicate trip IDs found.")

    if trips["Vehicle_ID"].duplicated().any():
        raise ValueError("Duplicate vehicle IDs found.")

    return trips


# --------------------------------------------------
# LOAD RECYCLER AUTHORISATION INFORMATION
# --------------------------------------------------

def load_recycler_records():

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
        raise ValueError(
            "Recycler capacity records are unavailable."
        )

    if recyclers["Simulated_Recycler_ID"].duplicated().any():
        raise ValueError("Duplicate recycler IDs found.")

    recyclers["Available_Capacity_KG"] = pd.to_numeric(
        recyclers["Available_Capacity_KG"],
        errors="coerce"
    )

    return recyclers


# --------------------------------------------------
# COMPLIANCE CHECKS
# --------------------------------------------------

def check_recycler_authorisation(value):

    if pd.isna(value):
        return "BLOCKED - AUTHORISATION STATUS MISSING"

    status = str(value).strip().upper()

    if "NO - DO NOT USE FOR REAL DISPATCH" in status:
        return "BLOCKED - NOT AUTHORISED FOR REAL DISPATCH"

    if status in ["YES", "VERIFIED", "APPROVED"]:
        return "REQUIRES DOCUMENT VERIFICATION"

    return "BLOCKED - AUTHORISATION NOT VERIFIED"


def run_compliance_checks(trips, recyclers):

    recycler_lookup = recyclers.set_index(
        "Simulated_Recycler_ID"
    )

    results = []

    for _, trip in trips.iterrows():

        recycler_id = trip["Recycler_ID"]

        checks = []

        if recycler_id not in recycler_lookup.index:

            checks.append(
                "Recycler not found in capacity database"
            )

            authorisation_status = (
                "BLOCKED - RECYCLER RECORD MISSING"
            )

            recycler_data_status = "UNKNOWN"

            available_capacity = 0

        else:

            recycler = recycler_lookup.loc[recycler_id]

            authorisation_status = (
                check_recycler_authorisation(
                    recycler["Authorisation_Verified"]
                )
            )

            recycler_data_status = str(
                recycler["Data_Status"]
            )

            available_capacity = float(
                recycler["Available_Capacity_KG"]
            )

            if "SIMULATED" in recycler_data_status.upper():
                checks.append(
                    "Recycler capacity is simulated"
                )

            if not authorisation_status.startswith(
                "REQUIRES DOCUMENT VERIFICATION"
            ):
                checks.append(
                    "Real dispatch authorisation not established"
                )

        # Vehicle capacity check.

        planned_load = float(trip["Planned_Load_KG"])

        vehicle_capacity = float(
            trip["Vehicle_Capacity_KG"]
        )

        if planned_load > vehicle_capacity:
            checks.append(
                "Vehicle load exceeds declared capacity"
            )

        # Distance data check.

        if float(trip["One_Way_Distance_KM"]) <= 0:
            checks.append(
                "Invalid transport distance"
            )

        # Simulation data check.

        if str(trip["Data_Status"]).upper() != "SIMULATED":
            checks.append(
                "Transport data status is not SIMULATED"
            )

        # Every proposal requires a human decision.

        checks.append(
            "Human manager approval required"
        )

        # The current dataset cannot establish real dispatch eligibility.

        dispatch_status = "BLOCKED"

        approval_status = "PENDING HUMAN REVIEW"

        results.append({

            "Trip_ID": trip["Trip_ID"],

            "Vehicle_ID": trip["Vehicle_ID"],

            "Centre_ID": trip["Centre_ID"],

            "Recycler_ID": recycler_id,

            "Recycler_Name": trip["Recycler_Name"],

            "Planned_Load_KG": planned_load,

            "Recycler_Available_Capacity_KG": (
                available_capacity
            ),

            "Recycler_Data_Status": recycler_data_status,

            "Authorisation_Status": authorisation_status,

            "Vehicle_Capacity_Check": (
                "PASSED"
                if planned_load <= vehicle_capacity
                else "FAILED"
            ),

            "Dispatch_Status": dispatch_status,

            "Approval_Status": approval_status,

            "Compliance_Findings": "; ".join(checks),

            "Data_Status": "SIMULATED"

        })

    return pd.DataFrame(results)


# --------------------------------------------------
# RECYCLER CAPACITY CHECK
# --------------------------------------------------

def check_total_recycler_capacity(trips, recyclers):

    allocated = trips.groupby(
        "Recycler_ID",
        as_index=False
    )["Planned_Load_KG"].sum()

    comparison = allocated.merge(
        recyclers[
            [
                "Simulated_Recycler_ID",
                "Available_Capacity_KG"
            ]
        ],
        left_on="Recycler_ID",
        right_on="Simulated_Recycler_ID",
        how="left"
    )

    comparison["Capacity_Check"] = comparison.apply(
        lambda row: (
            "PASSED"
            if pd.notna(row["Available_Capacity_KG"])
            and row["Planned_Load_KG"]
            <= row["Available_Capacity_KG"]
            else "FAILED"
        ),
        axis=1
    )

    return comparison


# --------------------------------------------------
# CREATE HUMAN APPROVAL LOG
# --------------------------------------------------

def create_approval_log(results):

    approval_log = results[
        [
            "Trip_ID",
            "Centre_ID",
            "Recycler_ID",
            "Planned_Load_KG",
            "Dispatch_Status",
            "Approval_Status"
        ]
    ].copy()

    approval_log["Manager_Decision"] = "PENDING"

    approval_log["Approved_By"] = ""

    approval_log["Decision_Date"] = ""

    approval_log["Manager_Comments"] = ""

    approval_log["Log_Created_At"] = (
        datetime.now().isoformat()
    )

    return approval_log


# --------------------------------------------------
# SAVE COMPLIANCE REPORT
# --------------------------------------------------

def save_outputs(
    results,
    capacity_check,
    approval_log
):

    output_file = (
        OUTPUT_DIR / "Compliance_Approval_Report.xlsx"
    )

    csv_file = (
        OUTPUT_DIR / "Dispatch_Compliance_Checks.csv"
    )

    approval_file = (
        OUTPUT_DIR / "Human_Approval_Log.csv"
    )

    summary = pd.DataFrame([{

        "Trips_Reviewed": len(results),

        "Dispatches_Blocked": (
            results["Dispatch_Status"] == "BLOCKED"
        ).sum(),

        "Pending_Human_Approvals": (
            results["Approval_Status"]
            == "PENDING HUMAN REVIEW"
        ).sum(),

        "Vehicle_Capacity_Failures": (
            results["Vehicle_Capacity_Check"] == "FAILED"
        ).sum(),

        "Recycler_Capacity_Failures": (
            capacity_check["Capacity_Check"] == "FAILED"
        ).sum(),

        "Data_Status": "SIMULATED",

        "Real_Dispatch_Approval": "NOT GRANTED"

    }])

    with pd.ExcelWriter(
        output_file,
        engine="openpyxl"
    ) as writer:

        summary.to_excel(
            writer,
            sheet_name="Compliance_Summary",
            index=False
        )

        results.to_excel(
            writer,
            sheet_name="Trip_Compliance",
            index=False
        )

        capacity_check.to_excel(
            writer,
            sheet_name="Recycler_Capacity_Check",
            index=False
        )

        approval_log.to_excel(
            writer,
            sheet_name="Human_Approval_Log",
            index=False
        )

    results.to_csv(
        csv_file,
        index=False
    )

    approval_log.to_csv(
        approval_file,
        index=False
    )

    return output_file, csv_file, approval_file, summary


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\n" + "=" * 60)
    print("E-WASTE COMPLIANCE AND APPROVAL AGENT")
    print("=" * 60)

    trips = load_transport_proposals()

    recyclers = load_recycler_records()

    results = run_compliance_checks(
        trips, recyclers
    )

    capacity_check = check_total_recycler_capacity(
        trips, recyclers
    )

    approval_log = create_approval_log(results)

    (
        output_file,
        csv_file,
        approval_file,
        summary
    ) = save_outputs(
        results,
        capacity_check,
        approval_log
    )

    print("\nTRIP COMPLIANCE RESULTS\n")

    print(
        results[
            [
                "Trip_ID",
                "Recycler_ID",
                "Authorisation_Status",
                "Vehicle_Capacity_Check",
                "Dispatch_Status",
                "Approval_Status"
            ]
        ].to_string(index=False)
    )

    print("\nRECYCLER CAPACITY CHECK\n")

    print(
        capacity_check.to_string(index=False)
    )

    print("\nCOMPLIANCE SUMMARY\n")

    print(
        summary.to_string(index=False)
    )

    print("\nIMPORTANT CONTROL")

    print(
        "No dispatch has been authorised."
    )

    print(
        "Human approval cannot override missing or unverified "
        "legal authorisation evidence."
    )

    print(
        "The approval log records pending decisions only."
    )

    print("\nOUTPUT FILES")

    print("Excel:", output_file)

    print("CSV:", csv_file)

    print("Approval log:", approval_file)

    print("\nCompliance checks completed successfully.")


if __name__ == "__main__":
    main()
