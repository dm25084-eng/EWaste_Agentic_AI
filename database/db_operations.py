
from pathlib import Path
import sqlite3
import re

import pandas as pd


# ==================================================
# 1. DATABASE PATH
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

DATABASE_FILE = (
    ROOT / "database" / "ewaste_management.db"
)


# ==================================================
# 2. DATABASE CONNECTION
# ==================================================

def get_connection():

    if not DATABASE_FILE.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_FILE}"
        )

    connection = sqlite3.connect(DATABASE_FILE)

    connection.row_factory = sqlite3.Row

    return connection


# ==================================================
# 3. GET REGISTERED TABLES
# ==================================================

def get_available_tables():

    connection = get_connection()

    try:

        query = """
            SELECT
                table_name,
                source_file,
                source_category,
                row_count,
                column_count
            FROM source_registry
            ORDER BY source_category, table_name
        """

        return pd.read_sql_query(query, connection)

    finally:
        connection.close()


# ==================================================
# 4. VALIDATE TABLE NAME
# ==================================================

def validate_table_name(table_name):

    tables = get_available_tables()

    available = tables["table_name"].tolist()

    if table_name not in available:
        raise ValueError(
            f"Table '{table_name}' is not registered."
        )

    # Extra protection for SQL identifiers
    if not re.fullmatch(r"[a-zA-Z0-9_]+", table_name):
        raise ValueError("Invalid table name.")

    return table_name


# ==================================================
# 5. GET TABLE COLUMN NAMES
# ==================================================

def get_table_columns(table_name):

    table_name = validate_table_name(table_name)

    connection = get_connection()

    try:

        cursor = connection.execute(
            f'PRAGMA table_info("{table_name}")'
        )

        return [
            row["name"]
            for row in cursor.fetchall()
        ]

    finally:
        connection.close()


# ==================================================
# 6. RETRIEVE TABLE RECORDS
# ==================================================

def get_table_data(table_name, limit=100):

    table_name = validate_table_name(table_name)

    if not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer.")

    connection = get_connection()

    try:

        query = f"""
            SELECT *
            FROM "{table_name}"
            LIMIT ?
        """

        return pd.read_sql_query(
            query,
            connection,
            params=(limit,)
        )

    finally:
        connection.close()


# ==================================================
# 7. RETRIEVE ALL RECORDS FROM A TABLE
# ==================================================

def get_all_table_data(table_name):

    table_name = validate_table_name(table_name)

    connection = get_connection()

    try:

        query = f'SELECT * FROM "{table_name}"'

        return pd.read_sql_query(
            query,
            connection
        )

    finally:
        connection.close()


# ==================================================
# 8. FILTER RECORDS BY DISTRICT
# ==================================================

def get_district_data(
    table_name,
    district,
    district_column="District"
):

    table_name = validate_table_name(table_name)

    columns = get_table_columns(table_name)

    if district_column not in columns:
        raise ValueError(
            f"Column '{district_column}' not found "
            f"in table '{table_name}'."
        )

    connection = get_connection()

    try:

        query = f"""
            SELECT *
            FROM "{table_name}"
            WHERE LOWER(TRIM("{district_column}")) = LOWER(TRIM(?))
        """

        return pd.read_sql_query(
            query,
            connection,
            params=(district,)
        )

    finally:
        connection.close()


# ==================================================
# 9. GET LATEST COLLECTION CENTRE INVENTORY
# ==================================================

def get_latest_inventory():

    table_name = "simulated_simulated_daily_inventory"

    table_name = validate_table_name(table_name)

    columns = get_table_columns(table_name)

    required_columns = {
        "Date",
        "Centre_ID",
        "District",
        "Closing_Stock_KG"
    }

    if not required_columns.issubset(columns):
        raise ValueError(
            "Inventory table does not contain the "
            "required columns."
        )

    connection = get_connection()

    try:

        query = f"""
            SELECT
                Date,
                Centre_ID,
                District,
                Closing_Stock_KG
            FROM "{table_name}"
            WHERE Date = (
                SELECT MAX(Date)
                FROM "{table_name}"
            )
            ORDER BY District
        """

        return pd.read_sql_query(
            query,
            connection
        )

    finally:
        connection.close()


# ==================================================
# 10. GET RECYCLER CAPACITY
# ==================================================

def get_recycler_capacity():

    table_name = "simulated_simulated_recycler_capacity"

    table_name = validate_table_name(table_name)

    columns = get_table_columns(table_name)

    required_columns = {
        "Simulated_Recycler_ID",
        "District",
        "Available_Capacity_KG",
        "Data_Status"
    }

    if not required_columns.issubset(columns):
        raise ValueError(
            "Recycler capacity table does not contain "
            "the required columns."
        )

    connection = get_connection()

    try:

        query = f"""
            SELECT *
            FROM "{table_name}"
            ORDER BY District
        """

        return pd.read_sql_query(
            query,
            connection
        )

    finally:
        connection.close()


# ==================================================
# 11. GET SOURCE INFORMATION
# ==================================================

def get_source_information(table_name):

    table_name = validate_table_name(table_name)

    connection = get_connection()

    try:

        query = """
            SELECT *
            FROM source_registry
            WHERE table_name = ?
        """

        return pd.read_sql_query(
            query,
            connection,
            params=(table_name,)
        )

    finally:
        connection.close()


# ==================================================
# 12. DATABASE SUMMARY
# ==================================================

def get_database_summary():

    tables = get_available_tables()

    return {
        "database_file": str(DATABASE_FILE),
        "total_tables": len(tables),
        "total_rows": int(tables["row_count"].sum()),
        "categories": (
            tables.groupby("source_category")["row_count"]
            .sum()
            .to_dict()
        )
    }


# ==================================================
# 13. TEST DATABASE OPERATIONS
# ==================================================

if __name__ == "__main__":

    print("\nE-WASTE DATABASE ACCESS TEST")
    print("=" * 55)

    # Test 1: Database summary
    summary = get_database_summary()

    print("\nDATABASE SUMMARY")
    print(summary)

    # Test 2: Available tables
    print("\nAVAILABLE TABLES")

    tables = get_available_tables()

    print(tables.to_string(index=False))

    # Test 3: Latest inventory
    print("\nLATEST COLLECTION CENTRE INVENTORY")

    inventory = get_latest_inventory()

    print(inventory.to_string(index=False))

    # Test 4: Recycler capacity
    print("\nSIMULATED RECYCLER CAPACITY")

    capacity = get_recycler_capacity()

    print(capacity.to_string(index=False))

    # Test 5: Source information
    print("\nINVENTORY SOURCE INFORMATION")

    source = get_source_information(
        "simulated_simulated_daily_inventory"
    )

    print(source.to_string(index=False))

    print("\nDATABASE ACCESS TEST COMPLETED")
