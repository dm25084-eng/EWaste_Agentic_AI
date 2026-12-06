
from pathlib import Path

import pandas as pd
import plotly.express as px


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

GDDP_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "tamil_nadu"
    / "gddp_master_38.csv"
)

SECTOR_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "tamil_nadu"
    / "sector_constant_2023_24.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "model_outputs"
    / "district_analysis"
)


# ============================================================
# COLUMN DEFINITIONS
# ============================================================

CURRENT_COLUMNS = {
    "2020-21": "GDDP_Current_RsLakh_2020-21",
    "2021-22": "GDDP_Current_RsLakh_2021-22",
    "2022-23": "GDDP_Current_RsLakh_2022-23",
    "2023-24": "GDDP_Current_RsLakh_2023-24",
}

CONSTANT_COLUMNS = {
    "2020-21": "GDDP_Constant2011_12_RsLakh_2020-21",
    "2021-22": "GDDP_Constant2011_12_RsLakh_2021-22",
    "2022-23": "GDDP_Constant2011_12_RsLakh_2022-23",
    "2023-24": "GDDP_Constant2011_12_RsLakh_2023-24",
}


# ============================================================
# LOAD DATA
# ============================================================

def load_data():

    print("\nLoading Tamil Nadu district datasets...")

    if not GDDP_FILE.exists():
        raise FileNotFoundError(
            f"GDDP dataset not found: {GDDP_FILE}"
        )

    if not SECTOR_FILE.exists():
        raise FileNotFoundError(
            f"Sector dataset not found: {SECTOR_FILE}"
        )

    gddp = pd.read_csv(GDDP_FILE)
    sector = pd.read_csv(SECTOR_FILE)

    # Remove accidental spaces in column names
    gddp.columns = gddp.columns.str.strip()
    sector.columns = sector.columns.str.strip()

    print(f"GDDP records loaded: {len(gddp)}")
    print(f"Sector records loaded: {len(sector)}")

    return gddp, sector


# ============================================================
# COLUMN NAME HANDLING
# ============================================================

def resolve_column(df, expected_column):

    """
    Finds the requested column.
    Automatically handles the provisional 2023-24 column.
    """

    if expected_column in df.columns:
        return expected_column

    if expected_column.endswith("2023-24"):

        provisional_column = expected_column + "_Provisional"

        if provisional_column in df.columns:
            return provisional_column

    raise KeyError(
        f"Required column not found: {expected_column}\n"
        f"Available columns: {df.columns.tolist()}"
    )


# ============================================================
# DATA VALIDATION
# ============================================================

def validate_district_data(gddp, sector):

    print("\nValidating district records...")

    if "District" not in gddp.columns:
        raise KeyError("District column missing in GDDP dataset.")

    if "District" not in sector.columns:
        raise KeyError("District column missing in sector dataset.")

    if gddp["District"].duplicated().any():
        duplicates = gddp.loc[
            gddp["District"].duplicated(),
            "District"
        ].tolist()

        raise ValueError(
            f"Duplicate districts found in GDDP data: {duplicates}"
        )

    if sector["District"].duplicated().any():
        duplicates = sector.loc[
            sector["District"].duplicated(),
            "District"
        ].tolist()

        raise ValueError(
            f"Duplicate districts found in sector data: {duplicates}"
        )

    if len(gddp) != 38:
        raise ValueError(
            f"Expected 38 districts in GDDP data, found {len(gddp)}."
        )

    if len(sector) != 38:
        raise ValueError(
            f"Expected 38 districts in sector data, found {len(sector)}."
        )

    gddp_districts = set(gddp["District"].dropna())
    sector_districts = set(sector["District"].dropna())

    if gddp_districts != sector_districts:

        missing_in_sector = sorted(
            gddp_districts - sector_districts
        )

        missing_in_gddp = sorted(
            sector_districts - gddp_districts
        )

        raise ValueError(
            "District names do not match between datasets.\n"
            f"Missing in sector data: {missing_in_sector}\n"
            f"Missing in GDDP data: {missing_in_gddp}"
        )

    print("District validation successful.")
    print("All 38 districts are present in both datasets.")


# ============================================================
# CALCULATE GROWTH
# ============================================================

def calculate_growth(df, price_type):

    """
    Calculates:
    1. Annual GDDP values
    2. Year-on-year growth percentage
    3. Three-year CAGR (2020-21 to 2023-24)

    price_type: current or constant
    """

    if price_type == "current":
        column_mapping = CURRENT_COLUMNS.copy()

    elif price_type == "constant":
        column_mapping = CONSTANT_COLUMNS.copy()

    else:
        raise ValueError(
            "price_type must be 'current' or 'constant'."
        )

    actual_columns = {}

    for year, expected_column in column_mapping.items():

        actual_columns[year] = resolve_column(
            df,
            expected_column
        )

    result = df[["District"]].copy()

    # Copy annual GDDP values using standardised column names
    for year, actual_column in actual_columns.items():

        result[f"GDDP_{year}"] = pd.to_numeric(
            df[actual_column],
            errors="coerce"
        )

    # Calculate annual growth
    years = list(column_mapping.keys())

    for i in range(1, len(years)):

        previous_year = years[i - 1]
        current_year = years[i]

        previous_value = result[f"GDDP_{previous_year}"]
        current_value = result[f"GDDP_{current_year}"]

        growth_column = f"Growth_{current_year}_Percent"

        result[growth_column] = (
            (current_value - previous_value)
            / previous_value.replace(0, pd.NA)
        ) * 100

    # Calculate three-year CAGR
    start_value = result["GDDP_2020-21"]
    end_value = result["GDDP_2023-24"]

    result["CAGR_2020-21_to_2023-24_Percent"] = (
        (
            end_value / start_value.replace(0, pd.NA)
        ) ** (1 / 3) - 1
    ) * 100

    result["Price_Basis"] = (
        "Current Prices"
        if price_type == "current"
        else "Constant Prices (2011-12)"
    )

    return result


# ============================================================
# DISTRICT RANKINGS
# ============================================================

def calculate_rankings(gddp):

    print("\nCalculating district rankings...")

    current_column = resolve_column(
        gddp,
        CURRENT_COLUMNS["2023-24"]
    )

    constant_column = resolve_column(
        gddp,
        CONSTANT_COLUMNS["2023-24"]
    )

    rankings = gddp[
        [
            "District",
            current_column,
            constant_column
        ]
    ].copy()

    rankings.rename(
        columns={
            current_column: "Current_Price_GDDP_2023-24_RsLakh",
            constant_column: "Constant_Price_GDDP_2023-24_RsLakh",
        },
        inplace=True
    )

    rankings[
        "Current_Price_GDDP_2023-24_RsLakh"
    ] = pd.to_numeric(
        rankings["Current_Price_GDDP_2023-24_RsLakh"],
        errors="coerce"
    )

    rankings[
        "Constant_Price_GDDP_2023-24_RsLakh"
    ] = pd.to_numeric(
        rankings["Constant_Price_GDDP_2023-24_RsLakh"],
        errors="coerce"
    )

    rankings["Current_Price_Rank"] = (
        rankings[
            "Current_Price_GDDP_2023-24_RsLakh"
        ]
        .rank(ascending=False, method="min")
        .astype("Int64")
    )

    rankings["Constant_Price_Rank"] = (
        rankings[
            "Constant_Price_GDDP_2023-24_RsLakh"
        ]
        .rank(ascending=False, method="min")
        .astype("Int64")
    )

    rankings.sort_values(
        "Current_Price_Rank",
        inplace=True
    )

    return rankings


# ============================================================
# SECTOR CONTRIBUTION
# ============================================================


def calculate_sector_contribution(sector):

    print("\nCalculating sector contribution...")

    required_columns = [
        "Primary (7+8)",
        "Secondary (10+11+12)",
        "Services (Sum: 15-23)",
        "Gross District\nValue Added",
        "Gross District\nDomestic Product",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in sector.columns
    ]

    if missing_columns:
        raise KeyError(
            f"Missing sector columns: {missing_columns}"
        )

    result = sector[
        [
            "District",
            "Primary (7+8)",
            "Secondary (10+11+12)",
            "Services (Sum: 15-23)",
            "Gross District\nValue Added",
            "Gross District\nDomestic Product",
        ]
    ].copy()

    result.rename(
        columns={
            "Primary (7+8)": "Primary_GDVA_RsLakh",
            "Secondary (10+11+12)": "Secondary_GDVA_RsLakh",
            "Services (Sum: 15-23)": "Services_GDVA_RsLakh",
            "Gross District\nValue Added": "Total_GDVA_RsLakh",
            "Gross District\nDomestic Product": "Total_GDDP_RsLakh",
        },
        inplace=True
    )

    numeric_columns = [
        "Primary_GDVA_RsLakh",
        "Secondary_GDVA_RsLakh",
        "Services_GDVA_RsLakh",
        "Total_GDVA_RsLakh",
        "Total_GDDP_RsLakh",
    ]

    for col in numeric_columns:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce"
        )

    denominator = result["Total_GDVA_RsLakh"].replace(0, pd.NA)

    result["Primary_Share_Percent"] = (
        result["Primary_GDVA_RsLakh"] / denominator
    ) * 100

    result["Secondary_Share_Percent"] = (
        result["Secondary_GDVA_RsLakh"] / denominator
    ) * 100

    result["Services_Share_Percent"] = (
        result["Services_GDVA_RsLakh"] / denominator
    ) * 100

    result["Sector_Share_Total_Percent"] = (
        result["Primary_Share_Percent"]
        + result["Secondary_Share_Percent"]
        + result["Services_Share_Percent"]
    )

    return result



# ============================================================
# CREATE CHARTS
# ============================================================

def create_charts(rankings, constant_growth):

    print("\nCreating charts...")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Chart 1: Top 10 districts by current-price GDDP
    # --------------------------------------------------------

    top_10 = (
        rankings
        .sort_values(
            "Current_Price_GDDP_2023-24_RsLakh",
            ascending=False
        )
        .head(10)
    )

    fig1 = px.bar(
        top_10.sort_values(
            "Current_Price_GDDP_2023-24_RsLakh",
            ascending=True
        ),
        x="Current_Price_GDDP_2023-24_RsLakh",
        y="District",
        orientation="h",
        title="Top 10 Tamil Nadu Districts by GDDP (2023-24)",
        labels={
            "Current_Price_GDDP_2023-24_RsLakh":
                "GDDP (Rs. lakh)",
            "District": "District"
        },
        text_auto=".2s"
    )

    fig1.update_layout(
        template="plotly_white",
        height=600
    )

    fig1.write_html(
        OUTPUT_DIR / "top_10_gddp.html"
    )

    # --------------------------------------------------------
    # Chart 2: Constant-price CAGR
    # --------------------------------------------------------

    cagr = constant_growth.sort_values(
        "CAGR_2020-21_to_2023-24_Percent",
        ascending=False
    )

    fig2 = px.bar(
        cagr,
        x="District",
        y="CAGR_2020-21_to_2023-24_Percent",
        title="District-wise Constant-Price GDDP CAGR (2020-21 to 2023-24)",
        labels={
            "CAGR_2020-21_to_2023-24_Percent":
                "CAGR (%)",
            "District": "District"
        }
    )

    fig2.update_layout(
        template="plotly_white",
        height=600,
        xaxis_tickangle=-45
    )

    fig2.write_html(
        OUTPUT_DIR / "constant_price_cagr.html"
    )

    print("Charts saved successfully.")


# ============================================================
# EXPORT RESULTS
# ============================================================

def export_results(
    current_growth,
    constant_growth,
    rankings,
    sector_contribution
):

    print("\nExporting analysis results...")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        OUTPUT_DIR
        / "TN_District_GDDP_Analysis.xlsx"
    )

    with pd.ExcelWriter(
        output_file,
        engine="openpyxl"
    ) as writer:

        current_growth.to_excel(
            writer,
            sheet_name="Current_Price_Growth",
            index=False
        )

        constant_growth.to_excel(
            writer,
            sheet_name="Constant_Price_Growth",
            index=False
        )

        rankings.to_excel(
            writer,
            sheet_name="District_Rankings",
            index=False
        )

        sector_contribution.to_excel(
            writer,
            sheet_name="Sector_Contribution",
            index=False
        )

    print(f"Excel workbook saved: {output_file}")


# ============================================================
# MAIN FUNCTION
# ============================================================

def main():

    print("=" * 60)
    print("TAMIL NADU DISTRICT GDDP ANALYSIS")
    print("=" * 60)

    # Step 1: Load datasets
    gddp, sector = load_data()

    # Step 2: Validate records
    validate_district_data(
        gddp,
        sector
    )

    # Step 3: Calculate current-price growth
    print("\nCalculating current-price GDDP growth...")

    current_growth = calculate_growth(
        gddp,
        "current"
    )

    # Step 4: Calculate constant-price growth
    print("\nCalculating constant-price GDDP growth...")

    constant_growth = calculate_growth(
        gddp,
        "constant"
    )

    # Step 5: Calculate district rankings
    rankings = calculate_rankings(
        gddp
    )

    # Step 6: Calculate sector contribution
    sector_contribution = calculate_sector_contribution(
        sector
    )

    # Step 7: Create charts
    create_charts(
        rankings,
        constant_growth
    )

    # Step 8: Export Excel workbook
    export_results(
        current_growth,
        constant_growth,
        rankings,
        sector_contribution
    )

    # Step 9: Display top 10 districts
    print("\n" + "=" * 60)
    print("TOP 10 DISTRICTS BY CURRENT-PRICE GDDP")
    print("=" * 60)

    print(
        rankings[
            [
                "Current_Price_Rank",
                "District",
                "Current_Price_GDDP_2023-24_RsLakh"
            ]
        ].head(10).to_string(index=False)
    )

    print("\n" + "=" * 60)
    print("ANALYSIS COMPLETED SUCCESSFULLY")
    print("=" * 60)

    print(f"\nOutput folder: {OUTPUT_DIR}")


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":
    main()
