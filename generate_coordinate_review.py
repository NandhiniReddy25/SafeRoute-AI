import pandas as pd
import os

INPUT_FILE = "data/processed/hyderabad_black_spots_geocoded.csv"
OUTPUT_FILE = "data/processed/manual_coordinate_review.csv"

print("=" * 70)
print("GENERATING MANUAL COORDINATE REVIEW FILE")
print("=" * 70)

df = pd.read_csv(INPUT_FILE)

# Select locations that don't have coordinates
missing = df[
    df["latitude"].isna() |
    df["longitude"].isna()
].copy()

review = missing[
    [
        "sl_no",
        "zone",
        "police_station",
        "road_no",
        "location_name",
        "total_accidents",
        "total_fatalities"
    ]
].copy()

# Add empty columns for manual coordinate entry
review["latitude"] = ""
review["longitude"] = ""
review["coordinate_source"] = ""
review["verified"] = ""

review.to_csv(
    OUTPUT_FILE,
    index=False
)

print("\nMissing coordinate locations:", len(review))

print("\nFile created:")
print(OUTPUT_FILE)

print("\nColumns:")
print(review.columns.tolist())

print("\nFirst 10 locations:")
print(
    review[
        [
            "sl_no",
            "location_name",
            "latitude",
            "longitude"
        ]
    ].head(10).to_string(index=False)
)

print("\n" + "=" * 70)
print("COMPLETED")
print("=" * 70)