
from pathlib import Path
import re
import sqlite3
import json
from datetime import datetime

import pandas as pd


# ==================================================
# 1. PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DATABASE_DIR = PROJECT_ROOT / "database"
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_FILE = DATABASE_DIR / "ewaste_management.db"


# ==================================================
# 2. TABLE NAME GENERATOR
# ==================================================

def create_table_name(csv_path):

    relative_path = csv_path.relative_to(PROCESSED_DIR)

    table_name = relative_path.with_suffix("").as_posix()

    table_name = table_name.replace("/", "_")

    table_name = re.sub(
        r"[^a-zA-Z0-9_]",
        "_",
        table_name
    )

    return table_name.lower()


# ==================================================
# 3. CREATE DATABASE CONNECTION
# ==================================================

def connect_database():

    connection = sqlite3.connect(DATABASE_FILE)

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ==================================================
# 4. CREATE SOURCE REGISTER
# ==================================================

def create_source_register(connection):

    connection.execute("""
        CREATE TABLE IF NOT EXISTS source_registry (

            source_id INTEGER PRIMARY KEY AUTOINCREMENT,

            source_file TEXT NOT NULL UNIQUE,

            table_name TEXT NOT NULL,

            source_category TEXT,

            row_count INTEGER,

            column_count INTEGER,

            column_names TEXT,

            has_data_status_column INTEGER,

            imported_at TEXT

        )
    """)

    connection.commit()


# ==================================================
# 5. IMPORT CSV FILES
# ==================================================

def import_csv_files(connection):

    csv_files = sorted(PROCESSED_DIR.rglob("*.csv"))

    if not csv_files:

        raise FileNotFoundError(
            f"No CSV files found inside {PROCESSED_DIR}"
        )

    imported_tables = []

    for csv_path in csv_files:

        table_name = create_table_name(csv_path)

        relative_path = csv_path.relative_to(
            PROCESSED_DIR
        ).as_posix()

        source_category = csv_path.parent.name

        print(f"\nImporting: {relative_path}")

        try:

            df = pd.read_csv(
                csv_path,
                encoding="utf-8-sig",
                low_memory=False
            )

            # Remove accidental unnamed Excel index columns
            df = df.loc[
                :,
                ~df.columns.astype(str).str.match(
                    r"^Unnamed:"
                )
            ]

            if df.columns.duplicated().any():

                raise ValueError(
                    f"Duplicate column names in {relative_path}"
                )

            # Import dataframe into SQLite
            df.to_sql(
                name=table_name,
                con=connection,
                if_exists="replace",
                index=False
            )

            # Check imported row count
            database_count = connection.execute(
                f'SELECT COUNT(*) FROM "{table_name}"'
            ).fetchone()[0]

            if database_count != len(df):

                raise ValueError(
                    f"Row count mismatch in {table_name}"
                )

            has_data_status = int(
                "Data_Status" in df.columns
            )

            column_names = json.dumps(
                df.columns.tolist()
            )

            imported_at = datetime.now().isoformat(
                timespec="seconds"
            )

            # Register source details
            connection.execute(
                """
                INSERT INTO source_registry (
                    source_file,
                    table_name,
                    source_category,
                    row_count,
                    column_count,
                    column_names,
                    has_data_status_column,
                    imported_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(source_file)
                DO UPDATE SET

                    table_name = excluded.table_name,
                    source_category = excluded.source_category,
                    row_count = excluded.row_count,
                    column_count = excluded.column_count,
                    column_names = excluded.column_names,
                    has_data_status_column =
                        excluded.has_data_status_column,
                    imported_at = excluded.imported_at
                """,
                (
                    relative_path,
                    table_name,
                    source_category,
                    len(df),
                    len(df.columns),
                    column_names,
                    has_data_status,
                    imported_at
                )
            )

            imported_tables.append({

                "Source_File": relative_path,
                "Table_Name": table_name,
                "Rows": len(df),
                "Columns": len(df.columns),
                "Status_Column": has_data_status

            })

            print(
                f"Imported successfully: "
                f"{len(df)} rows, {len(df.columns)} columns"
            )

        except Exception as error:

            raise RuntimeError(
                f"Import failed for {relative_path}: {error}"
            ) from error

    connection.commit()

    return pd.DataFrame(imported_tables)


# ==================================================
# 6. DATABASE VALIDATION
# ==================================================

def validate_database(connection):

    print("\nDATABASE VALIDATION")
    print("=" * 55)

    registered_tables = connection.execute(
        """
        SELECT table_name, row_count
        FROM source_registry
        ORDER BY table_name
        """
    ).fetchall()

    passed = 0
    failed = 0

    for table_name, expected_count in registered_tables:

        actual_count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]

        if actual_count == expected_count:

            print(
                f"PASS | {table_name} | "
                f"{actual_count} rows"
            )

            passed += 1

        else:

            print(
                f"FAIL | {table_name} | "
                f"Expected {expected_count}, "
                f"found {actual_count}"
            )

            failed += 1

    print("\nValidation summary")
    print(f"Tables checked: {len(registered_tables)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed > 0:

        raise RuntimeError(
            "Database validation failed."
        )

    return passed, failed


# ==================================================
# 7. DISPLAY DATABASE SUMMARY
# ==================================================

def display_database_summary(connection):

    summary = pd.read_sql_query(
        """
        SELECT
            source_category,
            COUNT(*) AS Number_of_Tables,
            SUM(row_count) AS Total_Rows
        FROM source_registry
        GROUP BY source_category
        ORDER BY source_category
        """,
        connection
    )

    print("\nDATABASE SUMMARY")
    print("=" * 55)

    print(summary.to_string(index=False))

    total_tables = connection.execute(
        "SELECT COUNT(*) FROM source_registry"
    ).fetchone()[0]

    total_rows = connection.execute(
        "SELECT SUM(row_count) FROM source_registry"
    ).fetchone()[0]

    print(f"\nTotal imported tables: {total_tables}")
    print(f"Total imported rows: {total_rows or 0}")


# ==================================================
# 8. MAIN EXECUTION
# ==================================================

def main():

    print("\nE-WASTE MANAGEMENT DATABASE")
    print("=" * 55)

    print(f"Processed data folder: {PROCESSED_DIR}")
    print(f"Database location: {DATABASE_FILE}")

    if not PROCESSED_DIR.exists():

        raise FileNotFoundError(
            "Processed data directory does not exist."
        )

    connection = connect_database()

    try:

        create_source_register(connection)

        imported_tables = import_csv_files(
            connection
        )

        validate_database(connection)

        display_database_summary(connection)

        print("\nIMPORT COMPLETED SUCCESSFULLY")

        print(
            f"Database saved at: {DATABASE_FILE}"
        )

    finally:

        connection.close()


if __name__ == "__main__":
    main()
