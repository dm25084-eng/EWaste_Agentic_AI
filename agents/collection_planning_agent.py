
from pathlib import Path
import sqlite3
import pandas as pd


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "database" / "ewaste_management.db"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "model_outputs" / "collection_planning"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WARNING_THRESHOLD = 80
TARGET_UTILISATION = 70
FORECAST_DAYS = 3
HISTORY_DAYS = 7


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
# LOAD INVENTORY DATA
# --------------------------------------------------

def load_inventory_data():

    connection = get_connection()

    try:
        query = """
            SELECT
                Date,
                Centre_ID,
                District,
                Opening_Stock_KG,
                Incoming_KG,
                Outgoing_KG,
                Closing_Stock_KG,
                Storage_Capacity_KG,
                Data_Status
            FROM simulated_simulated_daily_inventory
        """

        inventory = pd.read_sql_query(query, connection)

    finally:
        connection.close()

    if inventory.empty:
        raise ValueError("Inventory data is empty.")

    inventory["Date"] = pd.to_datetime(
        inventory["Date"], errors="coerce"
    )

    numeric_columns = [
        "Incoming_KG",
        "Outgoing_KG",
        "Closing_Stock_KG",
        "Storage_Capacity_KG"
    ]

    for column in numeric_columns:
        inventory[column] = pd.to_numeric(
            inventory[column], errors="coerce"
        )

    if inventory["Date"].isna().any():
        raise ValueError("Invalid dates found in inventory data.")

    if inventory[numeric_columns].isna().any().any():
        raise ValueError("Missing or invalid inventory values found.")

    if (inventory["Storage_Capacity_KG"] <= 0).any():
        raise ValueError("Invalid storage capacity found.")

    if inventory.duplicated(
        subset=["Date", "Centre_ID"]
    ).any():
        raise ValueError("Duplicate date-centre records found.")

    return inventory


# --------------------------------------------------
# CALCULATE COLLECTION REQUIREMENTS
# --------------------------------------------------

def generate_collection_plan(inventory):

    latest_date = inventory["Date"].max()

    latest_records = inventory[
        inventory["Date"] == latest_date
    ].copy()

    recommendations = []

    for _, centre in latest_records.iterrows():

        centre_id = centre["Centre_ID"]

        history = inventory[
            (inventory["Centre_ID"] == centre_id)
            & (inventory["Date"] <= latest_date)
        ].sort_values("Date").tail(HISTORY_DAYS)

        current_stock = float(
            centre["Closing_Stock_KG"]
        )

        capacity = float(
            centre["Storage_Capacity_KG"]
        )

        current_utilisation = (
            current_stock / capacity
        ) * 100

        average_incoming = history[
            "Incoming_KG"
        ].mean()

        average_outgoing = history[
            "Outgoing_KG"
        ].mean()

        average_net_inflow = (
            average_incoming - average_outgoing
        )

        projected_stock = max(
            0,
            current_stock
            + average_net_inflow * FORECAST_DAYS
        )

        projected_utilisation = (
            projected_stock / capacity
        ) * 100

        target_stock = (
            capacity * TARGET_UTILISATION / 100
        )

        collection_quantity = max(
            0,
            projected_stock - target_stock
        )

        # Collection is recommended if current or
        # projected utilisation reaches the threshold.

        if current_utilisation >= 100:
            priority = "URGENT"
            action = "Immediate collection recommended"

        elif current_utilisation >= WARNING_THRESHOLD:
            priority = "HIGH"
            action = "Collection recommended"

        elif projected_utilisation >= 100:
            priority = "URGENT"
            action = "Collection required before projected capacity breach"

        elif projected_utilisation >= WARNING_THRESHOLD:
            priority = "MEDIUM"
            action = "Plan collection within forecast period"

        else:
            priority = "LOW"
            action = "No immediate collection required"

        if priority == "LOW":
            collection_quantity = 0

        recommendations.append({

            "Planning_Date": latest_date.strftime("%Y-%m-%d"),

            "Centre_ID": centre_id,

            "District": centre["District"],

            "Current_Stock_KG": round(current_stock, 2),

            "Storage_Capacity_KG": round(capacity, 2),

            "Current_Utilisation_Percent": round(
                current_utilisation, 2
            ),

            "Average_Daily_Incoming_KG": round(
                average_incoming, 2
            ),

            "Average_Daily_Outgoing_KG": round(
                average_outgoing, 2
            ),

            "Average_Net_Inflow_KG": round(
                average_net_inflow, 2
            ),

            "Projected_Stock_KG": round(
                projected_stock, 2
            ),

            "Projected_Utilisation_Percent": round(
                projected_utilisation, 2
            ),

            "Recommended_Collection_KG": round(
                collection_quantity, 2
            ),

            "Priority": priority,

            "Recommended_Action": action,

            "Data_Status": "SIMULATED"

        })

    return pd.DataFrame(recommendations)


# --------------------------------------------------
# SAVE COLLECTION PLAN
# --------------------------------------------------

def save_collection_plan(plan):

    excel_file = (
        OUTPUT_DIR / "Collection_Planning_Report.xlsx"
    )

    csv_file = (
        OUTPUT_DIR / "Collection_Recommendations.csv"
    )

    plan.to_excel(excel_file, index=False)

    plan.to_csv(csv_file, index=False)

    return excel_file, csv_file


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("\n" + "=" * 60)
    print("E-WASTE COLLECTION PLANNING AGENT")
    print("=" * 60)

    inventory = load_inventory_data()

    plan = generate_collection_plan(inventory)

    excel_file, csv_file = save_collection_plan(plan)

    print("\nCOLLECTION RECOMMENDATIONS\n")

    print(
        plan.to_string(index=False)
    )

    print("\nPLANNING SUMMARY")

    print(
        "Centres analysed:",
        len(plan)
    )

    print(
        "Urgent:",
        (plan["Priority"] == "URGENT").sum()
    )

    print(
        "High:",
        (plan["Priority"] == "HIGH").sum()
    )

    print(
        "Medium:",
        (plan["Priority"] == "MEDIUM").sum()
    )

    print(
        "Low:",
        (plan["Priority"] == "LOW").sum()
    )

    print(
        "Total recommended collection (kg):",
        round(plan["Recommended_Collection_KG"].sum(), 2)
    )

    print("\nOUTPUT FILES")

    print("Excel:", excel_file)

    print("CSV:", csv_file)

    print("\nCollection planning completed successfully.")


if __name__ == "__main__":
    main()
