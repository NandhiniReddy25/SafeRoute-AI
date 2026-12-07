import pandas as pd
import time
import re
from geopy.geocoders import Nominatim

# ============================================================
# FILE PATHS
# ============================================================

INPUT_FILE = "data/processed/hyderabad_black_spots.csv"
OUTPUT_FILE = "data/processed/hyderabad_black_spots_geocoded.csv"
REVIEW_FILE = "data/processed/blackspots_needing_review.csv"


# ============================================================
# LOAD DATA
# ============================================================

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("IMPROVED BLACK-SPOT GEOCODING")
print("=" * 70)

print("Total locations:", len(df))


# ============================================================
# GEOCODER
# ============================================================

geolocator = Nominatim(
    user_agent="hyderabad-road-accident-risk-project"
)


# ============================================================
# CREATE NEW COLUMNS
# ============================================================

df["latitude"] = None
df["longitude"] = None
df["geocoded_address"] = None
df["geocoding_status"] = "Not Found"
df["search_query_used"] = None


# ============================================================
# CLEAN TEXT
# ============================================================

def clean_text(text):

    if pd.isna(text):
        return ""

    text = str(text)

    # Remove unnecessary brackets
    text = text.replace("(", "")
    text = text.replace(")", "")

    # Remove repeated spaces
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# ============================================================
# CREATE SEARCH QUERIES
# ============================================================

def create_queries(row):

    location = clean_text(row["location_name"])
    police_station = clean_text(row["police_station"])
    zone = clean_text(row["zone"])

    queries = []

    # --------------------------------------------------------
    # Query 1: location + police station + Hyderabad
    # --------------------------------------------------------

    queries.append(
        f"{location}, {police_station}, Hyderabad, Telangana, India"
    )

    # --------------------------------------------------------
    # Query 2: location + Hyderabad
    # --------------------------------------------------------

    queries.append(
        f"{location}, Hyderabad, Telangana, India"
    )

    # --------------------------------------------------------
    # Extract first important landmark
    # --------------------------------------------------------

    # Remove everything after " to "
    first_part = re.split(
        r"\s+to\s+",
        location,
        flags=re.IGNORECASE
    )[0]

    first_part = first_part.strip()

    if first_part and first_part.lower() != location.lower():

        queries.append(
            f"{first_part}, Hyderabad, Telangana, India"
        )

    # --------------------------------------------------------
    # Query 4: first part + police station
    # --------------------------------------------------------

    if first_part:

        queries.append(
            f"{first_part}, {police_station}, Hyderabad, Telangana, India"
        )

    # --------------------------------------------------------
    # Query 5: remove slash-separated descriptions
    # --------------------------------------------------------

    simplified = location.split("/")[0].strip()

    if simplified and simplified.lower() != location.lower():

        queries.append(
            f"{simplified}, Hyderabad, Telangana, India"
        )

    # --------------------------------------------------------
    # Query 6: road/area name only
    # --------------------------------------------------------

    if simplified:

        queries.append(
            f"{simplified}, Telangana, India"
        )

    # --------------------------------------------------------
    # Remove duplicate queries
    # --------------------------------------------------------

    final_queries = []

    for query in queries:

        if query not in final_queries:
            final_queries.append(query)

    return final_queries


# ============================================================
# GEOCODING
# ============================================================

for index, row in df.iterrows():

    sl_no = row["sl_no"]
    location_name = row["location_name"]

    print("\n" + "-" * 70)
    print(f"Processing {index + 1}/{len(df)}")
    print(f"Black Spot: {sl_no}")
    print(f"Location: {location_name}")

    queries = create_queries(row)

    found = False

    for query_number, query in enumerate(queries, start=1):

        print(f"\nTrying query {query_number}:")
        print(query)

        try:

            location = geolocator.geocode(
                query,
                timeout=15
            )

            if location:

                df.at[index, "latitude"] = location.latitude
                df.at[index, "longitude"] = location.longitude
                df.at[index, "geocoded_address"] = location.address
                df.at[index, "geocoding_status"] = "Found"
                df.at[index, "search_query_used"] = query

                print("\nFOUND!")
                print("Latitude :", location.latitude)
                print("Longitude:", location.longitude)
                print("Address  :", location.address)

                found = True

                break

            else:

                print("Not found.")

        except Exception as e:

            print("Error:", e)

        # Wait between requests
        time.sleep(1)

    # --------------------------------------------------------
    # If not found
    # --------------------------------------------------------

    if not found:

        df.at[index, "geocoding_status"] = "Needs Manual Review"

        print("\nNOT FOUND AFTER ALL QUERIES")

    # Small delay before next location
    time.sleep(1)


# ============================================================
# SAVE COMPLETE FILE
# ============================================================

df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8-sig"
)


# ============================================================
# SAVE LOCATIONS NEEDING REVIEW
# ============================================================

review_df = df[
    df["geocoding_status"] == "Needs Manual Review"
].copy()

review_df.to_csv(
    REVIEW_FILE,
    index=False,
    encoding="utf-8-sig"
)


# ============================================================
# SUMMARY
# ============================================================

found_count = (
    df["geocoding_status"] == "Found"
).sum()

review_count = (
    df["geocoding_status"] == "Needs Manual Review"
).sum()


print("\n")
print("=" * 70)
print("GEOCODING COMPLETED")
print("=" * 70)

print("Total locations :", len(df))
print("Successfully found:", found_count)
print("Needs manual review:", review_count)

print("\nOutput files:")
print(OUTPUT_FILE)
print(REVIEW_FILE)


# ============================================================
# SHOW RESULTS
# ============================================================

print("\n" + "=" * 70)
print("GEOCODING RESULTS")
print("=" * 70)

print(
    df[
        [
            "sl_no",
            "location_name",
            "latitude",
            "longitude",
            "geocoding_status"
        ]
    ].to_string(index=False)
)