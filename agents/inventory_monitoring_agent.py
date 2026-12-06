
from pathlib import Path
import sqlite3
import pandas as pd
import json
from datetime import datetime


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "database" / "ewaste_management.db"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "model_outputs" / "inventory_monitoring"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_connection():

    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}"
        )

    return sqlite3.connect(DATABASE_PATH)


# --------------------------------------------------
# LOAD LATEST INVENTORY AND CENTRE CAPACITY
# --------------------------------------------------

def load_inventory_data():

    connection = get_connection()

    try:
        inventory_query = """
            SELECT *
            FROM simulated_simulated_daily_inventory
        """

        centres_query = """
            SELECT
                Centre_ID,
                Centre_Name,
                District,
                Storage_Capacity_KG,
                Data_Status,
                Coordinate_Status
            FROM simulated_simulated_centres
        """

        inventory = pd.read_sql_query(
            inventory_query, connection
        )

        centres = pd.read_sql_query(
            centres_query, connection
        )

    finally:
        connection.close()

    if inventory.empty:
        raise ValueError("Inventory table is empty.")

    if centres.empty:
        raise ValueError("Collection centre table is empty.")

    inventory["Date"] = pd.to_datetime(
        inventory["Date"], errors="coerce"
    )

    latest_date = inventory["Date"].max()

    latest_inventory = inventory[
        inventory["Date"] == latest_date
    ].copy()

    if latest_inventory["Centre_ID"].duplicated().any():
        raise ValueError(
            "Duplicate centre records found for the latest date."
        )

    if centres["Centre_ID"].duplicated().any():
        raise ValueError(
            "Duplicate Centre_ID values found in centre master."
        )

    monitoring_data = latest_inventory.merge(
        centres,
        on="Centre_ID",
        how="left",
        suffixes=("_Inventory", "_Master"),
        validate="one_to_one"
    )

    if monitoring_data["Centre_Name"].isna().any():
        raise ValueError(
            "Some inventory records do not match the centre master."
        )

    # Use the master centre capacity as the reference.
    monitoring_data["Storage_Capacity_KG"] = pd.to_numeric(
        monitoring_data["Storage_Capacity_KG_Master"],
        errors="coerce"
    )

    monitoring_data["Closing_Stock_KG"] = pd.to_numeric(
        monitoring_data["Closing_Stock_KG"],
        errors="coerce"
    )

    if (
        monitoring_data["Storage_Capacity_KG"].isna().any()
        or (monitoring_data["Storage_Capacity_KG"] <= 0).any()
    ):
        raise ValueError(
            "Missing or invalid storage capacity found."
        )

    if monitoring_data["Closing_Stock_KG"].isna().any():
        raise ValueError(
            "Missing or invalid closing stock found."
        )

    return monitoring_data, latest_date


# --------------------------------------------------
# INVENTORY MONITORING RULES
# --------------------------------------------------

def classify_inventory(utilisation):

    if utilisation >= 100:
        return "CAPACITY BREACH"

    elif utilisation >= 80:
        return "WARNING"

    else:
        return "NORMAL"


# --------------------------------------------------
# GENERATE INVENTORY ALERTS
# --------------------------------------------------

def generate_inventory_alerts():

    data, latest_date = load_inventory_data()

    data["Calculated_Utilisation_Percent"] = (
        data["Closing_Stock_KG"]
        / data["Storage_Capacity_KG"]
    ) * 100

    data["Remaining_Capacity_KG"] = (
        data["Storage_Capacity_KG"]
        - data["Closing_Stock_KG"]
    )

    data["Alert_Status"] = data[
        "Calculated_Utilisation_Percent"
    ].apply(classify_inventory)

    data["Alert_Message"] = data.apply(
        lambda row: (
            f"Capacity exceeded by "
            f"{abs(row['Remaining_Capacity_KG']):.0f} kg"
            if row["Alert_Status"] == "CAPACITY BREACH"
            else (
                f"Storage utilisation is "
                f"{row['Calculated_Utilisation_Percent']:.2f}%. "
                f"Monitor available capacity."
                if row["Alert_Status"] == "WARNING"
                else "Storage capacity is within normal limits."
            )
        ),
        axis=1
    )

    data["Data_Status"] = "SIMULATED"

    result_columns = [
        "Date",
        "Centre_ID",
        "Centre_Name",
        "District_Master",
        "Closing_Stock_KG",
        "Storage_Capacity_KG",
        "Calculated_Utilisation_Percent",
        "Remaining_Capacity_KG",
        "Alert_Status",
        "Alert_Message",
        "Data_Status"
    ]

    result = data[result_columns].copy()

    result = result.rename(
        columns={"District_Master": "District"}
    )

    result["Date"] = result["Date"].dt.strftime("%Y-%m-%d")

    return result, latest_date


# --------------------------------------------------
# SAVE MONITORING OUTPUTS
# --------------------------------------------------

def save_monitoring_outputs(result, latest_date):

    output_file = OUTPUT_DIR / "Inventory_Monitoring_Report.xlsx"

    alert_file = OUTPUT_DIR / "Inventory_Alerts.csv"

    result.to_excel(output_file, index=False)

    alerts = result[
        result["Alert_Status"] != "NORMAL"
    ].copy()

    alerts.to_csv(alert_file, index=False)

    summary = {
        "monitoring_date": latest_date.strftime("%Y-%m-%d"),
        "centres_monitored": int(len(result)),
        "normal_centres": int(
            (result["Alert_Status"] == "NORMAL").sum()
        ),
        "warning_centres": int(
            (result["Alert_Status"] == "WARNING").sum()
        ),
        "capacity_breach_centres": int(
            (result["Alert_Status"] == "CAPACITY BREACH").sum()
        ),
        "total_closing_stock_kg": float(
            result["Closing_Stock_KG"].sum()
        ),
        "total_storage_capacity_kg": float(
            result["Storage_Capacity_KG"].sum()
        ),
        "data_status": "SIMULATED",
        "generated_at": datetime.now().isoformat()
    }

    summary_file = OUTPUT_DIR / "Monitoring_Summary.json"

    with open(summary_file, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)

    return output_file, alert_file, summary_file, summary


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\n" + "=" * 55)
    print("E-WASTE INVENTORY MONITORING AGENT")
    print("=" * 55)

    result, latest_date = generate_inventory_alerts()

    output_file, alert_file, summary_file, summary = (
        save_monitoring_outputs(result, latest_date)
    )

    print("\nINVENTORY MONITORING RESULTS")

    print(
        result.to_string(
            index=False,
            formatters={
                "Calculated_Utilisation_Percent": "{:.2f}%".format
            }
        )
    )

    print("\nMONITORING SUMMARY")

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nOUTPUT FILES")
    print(f"Excel report: {output_file}")
    print(f"Alerts CSV: {alert_file}")
    print(f"Summary JSON: {summary_file}")

    print("\nMonitoring completed successfully.")


if __name__ == "__main__":
    main()
