import os
import pandas as pd


# ============================================================
# BUILD ROAD RISK DATASET
# ============================================================

print("=" * 70)
print("BUILDING ROAD RISK DATASET")
print("=" * 70)


# ------------------------------------------------------------
# FILE PATHS
# ------------------------------------------------------------

ACCIDENT_FILE = "data/processed/accident_risk_predictions.csv"
MATCH_FILE = "data/processed/accident_road_matches.csv"

OUTPUT_DIR = "data/processed"
OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "road_risk_dataset.csv"
)


# ------------------------------------------------------------
# CHECK FILES
# ------------------------------------------------------------

if not os.path.exists(ACCIDENT_FILE):
    raise FileNotFoundError(
        f"Accident prediction file not found:\n{ACCIDENT_FILE}"
    )

if not os.path.exists(MATCH_FILE):
    raise FileNotFoundError(
        f"Road matching file not found:\n{MATCH_FILE}"
    )


# ------------------------------------------------------------
# LOAD DATA
# ------------------------------------------------------------

print("\nLoading accident prediction dataset...")

accident_df = pd.read_csv(ACCIDENT_FILE)

print(f"Rows: {len(accident_df)}")
print(f"Columns: {len(accident_df.columns)}")


print("\nLoading road matching dataset...")

match_df = pd.read_csv(MATCH_FILE)

print(f"Rows: {len(match_df)}")
print(f"Columns: {len(match_df.columns)}")


# ------------------------------------------------------------
# DISPLAY AVAILABLE COLUMNS
# ------------------------------------------------------------

print("\nAccident prediction columns:")
print(accident_df.columns.tolist())

print("\nRoad matching columns:")
print(match_df.columns.tolist())


# ------------------------------------------------------------
# SELECT ACCIDENT FEATURES
# ------------------------------------------------------------

# Columns that should come from the accident prediction dataset.

accident_columns = [
    "sl_no",
    "location_name",
    "total_accidents",
    "total_fatalities",
    "predicted_accidents_2025",
    "predicted_risk_score",
    "predicted_risk_level"
]


# Keep only columns that actually exist.
available_accident_columns = [
    col for col in accident_columns
    if col in accident_df.columns
]

accident_data = accident_df[available_accident_columns].copy()


# ------------------------------------------------------------
# SELECT ROAD FEATURES
# ------------------------------------------------------------

road_columns = [
    "sl_no",
    "road_name",
    "highway_type",
    "road_length_m",
    "nearest_node"
]


available_road_columns = [
    col for col in road_columns
    if col in match_df.columns
]

road_data = match_df[available_road_columns].copy()


# ------------------------------------------------------------
# REMOVE DUPLICATE COLUMNS BEFORE MERGE
# ------------------------------------------------------------

road_data = road_data.drop_duplicates(
    subset=["sl_no"]
)


# ------------------------------------------------------------
# MERGE ACCIDENT + ROAD DATA
# ------------------------------------------------------------

print("\nMatching accident risk information with road information...")

road_risk_df = pd.merge(
    accident_data,
    road_data,
    on="sl_no",
    how="inner"
)


# ------------------------------------------------------------
# CREATE ROAD RISK SCORE
# ------------------------------------------------------------

if "predicted_risk_score" in road_risk_df.columns:

    road_risk_df["road_risk_score"] = (
        road_risk_df["predicted_risk_score"]
    )

elif "total_accidents" in road_risk_df.columns:

    # Fallback if prediction score is unavailable.
    max_accidents = road_risk_df["total_accidents"].max()

    if max_accidents > 0:
        road_risk_df["road_risk_score"] = (
            road_risk_df["total_accidents"]
            / max_accidents
            * 100
        )
    else:
        road_risk_df["road_risk_score"] = 0


# ------------------------------------------------------------
# CREATE ROAD RISK LEVEL
# ------------------------------------------------------------

def classify_risk(score):

    if score >= 70:
        return "HIGH"

    elif score >= 40:
        return "MEDIUM"

    else:
        return "LOW"


road_risk_df["road_risk_level"] = (
    road_risk_df["road_risk_score"]
    .apply(classify_risk)
)


# ------------------------------------------------------------
# ROAD TYPE RISK FACTOR
# ------------------------------------------------------------

highway_risk_factor = {

    "motorway": 1.00,
    "trunk": 0.95,
    "primary": 0.85,
    "secondary": 0.75,
    "tertiary": 0.65,
    "residential": 0.50,
    "service": 0.40,
    "unclassified": 0.45,
    "living_street": 0.35
}


if "highway_type" in road_risk_df.columns:

    road_risk_df["road_type_risk_factor"] = (
        road_risk_df["highway_type"]
        .map(highway_risk_factor)
        .fillna(0.50)
    )

else:

    road_risk_df["road_type_risk_factor"] = 0.50


# ------------------------------------------------------------
# FINAL COMBINED RISK
# ------------------------------------------------------------

road_risk_df["combined_risk_score"] = (
    road_risk_df["road_risk_score"] * 0.80
    +
    road_risk_df["road_type_risk_factor"] * 20
)


# Keep score between 0 and 100.

road_risk_df["combined_risk_score"] = (
    road_risk_df["combined_risk_score"]
    .clip(0, 100)
    .round(2)
)


# ------------------------------------------------------------
# FINAL RISK LEVEL
# ------------------------------------------------------------

road_risk_df["combined_risk_level"] = (
    road_risk_df["combined_risk_score"]
    .apply(classify_risk)
)


# ------------------------------------------------------------
# SORT BY RISK
# ------------------------------------------------------------

road_risk_df = road_risk_df.sort_values(
    by="combined_risk_score",
    ascending=False
)


# ------------------------------------------------------------
# SAVE DATASET
# ------------------------------------------------------------

os.makedirs(OUTPUT_DIR, exist_ok=True)

road_risk_df.to_csv(
    OUTPUT_FILE,
    index=False
)


# ------------------------------------------------------------
# RESULTS
# ------------------------------------------------------------

print("\n" + "=" * 70)
print("ROAD RISK DATASET CREATED")
print("=" * 70)

print(f"\nRoad segments with accident information: {len(road_risk_df)}")

print("\nRisk distribution:")

if "combined_risk_level" in road_risk_df.columns:
    print(
        road_risk_df["combined_risk_level"]
        .value_counts()
    )


print("\nTop risky road segments:")

display_columns = [
    "sl_no",
    "location_name",
    "road_name",
    "highway_type",
    "total_accidents",
    "total_fatalities",
    "predicted_risk_score",
    "combined_risk_score",
    "combined_risk_level"
]

available_display_columns = [
    col for col in display_columns
    if col in road_risk_df.columns
]

print(
    road_risk_df[
        available_display_columns
    ]
    .head(10)
    .to_string(index=False)
)


print("\n" + "=" * 70)
print("FILE CREATED")
print("=" * 70)

print(f"\n{OUTPUT_FILE}")

print("\nNext step:")
print("Assign accident risk to the Hyderabad road network.")

print("=" * 70)