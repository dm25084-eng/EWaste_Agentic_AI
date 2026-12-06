
from pathlib import Path
import math
import pandas as pd


# --------------------------------------------------
# 1. PROJECT PATHS AND SETTINGS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

COORD_FILE = (
    ROOT / "data/processed/tamil_nadu/district_coordinates.csv"
)

CENTRE_FILE = (
    ROOT / "data/processed/simulated/simulated_centres.csv"
)

RECYCLER_FILE = (
    ROOT / "data/processed/simulated/simulated_recycler_capacity.csv"
)

OUTPUT_DIR = ROOT / "data/model_outputs/reverse_logistics"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Assumed intra-district distance in kilometres
INTRA_DISTRICT_DISTANCE_KM = 15.0


# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

coordinates = pd.read_csv(COORD_FILE)
centres = pd.read_csv(CENTRE_FILE)
recyclers = pd.read_csv(RECYCLER_FILE)

print("Collection centre records:", len(centres))
print("Simulated recycler records:", len(recyclers))


# --------------------------------------------------
# 3. CHECK REQUIRED COLUMNS
# --------------------------------------------------

required_coordinate_columns = {
    "District", "Latitude", "Longitude"
}

required_centre_columns = {
    "Centre_ID", "District"
}

required_recycler_columns = {
    "Simulated_Recycler_ID", "District"
}

if not required_coordinate_columns.issubset(coordinates.columns):
    raise ValueError("Required coordinate columns are missing.")

if not required_centre_columns.issubset(centres.columns):
    raise ValueError("Required collection centre columns are missing.")

if not required_recycler_columns.issubset(recyclers.columns):
    raise ValueError("Required recycler columns are missing.")


# --------------------------------------------------
# 4. STANDARDISE DISTRICT NAMES
# --------------------------------------------------

def standardise_district(value):
    return str(value).strip().lower()


coordinates["District_Key"] = (
    coordinates["District"].apply(standardise_district)
)

centres["District_Key"] = (
    centres["District"].apply(standardise_district)
)

recyclers["District_Key"] = (
    recyclers["District"].apply(standardise_district)
)


# --------------------------------------------------
# 5. VALIDATE COORDINATES
# --------------------------------------------------

coordinates["Latitude"] = pd.to_numeric(
    coordinates["Latitude"],
    errors="coerce"
)

coordinates["Longitude"] = pd.to_numeric(
    coordinates["Longitude"],
    errors="coerce"
)

if coordinates[["Latitude", "Longitude"]].isna().any().any():
    raise ValueError("Missing or invalid latitude/longitude values.")

if coordinates["District_Key"].duplicated().any():
    raise ValueError("Duplicate districts found in coordinate file.")

if not coordinates["Latitude"].between(-90, 90).all():
    raise ValueError("Invalid latitude values found.")

if not coordinates["Longitude"].between(-180, 180).all():
    raise ValueError("Invalid longitude values found.")

coordinate_lookup = coordinates.set_index("District_Key")


# Check all required districts have coordinates
required_districts = (
    set(centres["District_Key"])
    | set(recyclers["District_Key"])
)

missing_districts = required_districts - set(
    coordinate_lookup.index
)

if missing_districts:
    raise ValueError(
        "Coordinates missing for: "
        + ", ".join(sorted(missing_districts))
    )


# --------------------------------------------------
# 6. HAVERSINE DISTANCE FUNCTION
# --------------------------------------------------

def haversine(lat1, lon1, lat2, lon2):

    earth_radius_km = 6371.0

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)

    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius_km * c


# --------------------------------------------------
# 7. BUILD CENTRE-RECYCLER DISTANCE MATRIX
# --------------------------------------------------

distance_records = []

for _, centre in centres.iterrows():

    centre_id = centre["Centre_ID"]
    centre_district = centre["District"]
    centre_key = centre["District_Key"]

    centre_coord = coordinate_lookup.loc[centre_key]

    for _, recycler in recyclers.iterrows():

        recycler_id = recycler["Simulated_Recycler_ID"]
        recycler_district = recycler["District"]
        recycler_key = recycler["District_Key"]

        recycler_coord = coordinate_lookup.loc[recycler_key]

        # Same-district movement
        if centre_key == recycler_key:

            distance = INTRA_DISTRICT_DISTANCE_KM

            distance_status = (
                "ASSUMED_INTRA_DISTRICT_15_KM"
            )

        # Different-district movement
        else:

            distance = haversine(
                centre_coord["Latitude"],
                centre_coord["Longitude"],
                recycler_coord["Latitude"],
                recycler_coord["Longitude"]
            )

            distance_status = (
                "APPROXIMATE_HEADQUARTERS_REFERENCE"
            )

        distance_records.append({

            "Centre_ID": centre_id,
            "Centre_District": centre_district,

            "Recycler_ID": recycler_id,
            "Recycler_District": recycler_district,

            "Straight_Line_Distance_KM": round(
                distance, 2
            ),

            "Distance_Status": distance_status

        })


# --------------------------------------------------
# 8. CREATE DISTANCE DATAFRAME
# --------------------------------------------------

distance_df = pd.DataFrame(distance_records)

expected_records = len(centres) * len(recyclers)

if len(distance_df) != expected_records:
    raise ValueError(
        "Distance matrix record count is incorrect."
    )

if distance_df.duplicated(
    subset=["Centre_ID", "Recycler_ID"]
).any():
    raise ValueError(
        "Duplicate centre-recycler combinations found."
    )

if distance_df["Straight_Line_Distance_KM"].isna().any():
    raise ValueError("Missing distance values found.")

if (distance_df["Straight_Line_Distance_KM"] <= 0).any():
    raise ValueError(
        "Zero or negative distances found."
    )


# --------------------------------------------------
# 9. CREATE PIVOT DISTANCE MATRIX
# --------------------------------------------------

matrix = distance_df.pivot(
    index="Centre_ID",
    columns="Recycler_ID",
    values="Straight_Line_Distance_KM"
)


# --------------------------------------------------
# 10. EXPORT DISTANCE WORKBOOK
# --------------------------------------------------

distance_file = (
    OUTPUT_DIR / "Centre_Recycler_Distance_Matrix.xlsx"
)

with pd.ExcelWriter(
    distance_file,
    engine="openpyxl"
) as writer:

    distance_df.to_excel(
        writer,
        sheet_name="Distance_Detail",
        index=False
    )

    matrix.to_excel(
        writer,
        sheet_name="Distance_Matrix_KM"
    )


# --------------------------------------------------
# 11. DISPLAY RESULTS
# --------------------------------------------------

print("\nDISTANCE MATRIX UPDATED")
print("--------------------------------------")

print("Collection centres:", len(centres))
print("Simulated recyclers:", len(recyclers))

print("Total combinations:", len(distance_df))

print(
    "Same-district assumed distances:",
    (
        distance_df["Distance_Status"]
        == "ASSUMED_INTRA_DISTRICT_15_KM"
    ).sum()
)

print(
    "Different-district distances:",
    (
        distance_df["Distance_Status"]
        == "APPROXIMATE_HEADQUARTERS_REFERENCE"
    ).sum()
)

print("\nDISTANCE MATRIX (KM)")
print(matrix.to_string())

print("\nOUTPUT FILE")
print(distance_file)

print("\nVALIDATION")
print("Missing distances: 0")
print("Duplicate combinations: 0")
print("Zero-distance records: 0")

print("\nNOTE:")
print("Same-district distance: assumed 15 km.")
print("Other distances: approximate headquarters references.")
print("These are not verified road distances.")
