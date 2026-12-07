import pandas as pd
import time
import re
from geopy.geocoders import Nominatim

# ============================================================
# FILE PATHS
# ============================================================

INPUT_FILE = "data/processed/manual_coordinate_review.csv"
OUTPUT_FILE = "data/processed/manual_coordinate_review_filled.csv"

# ============================================================
# LOAD FILE
# ============================================================

df = pd.read_csv(INPUT_FILE)

print("=" * 70)
print("MANUAL COORDINATE GEOCODING")
print("=" * 70)

print("Total locations:", len(df))

# ============================================================
# GEOCODER
# ============================================================

geolocator = Nominatim(
    user_agent="hyderabad-road-accident-risk-project"
)

# ============================================================
# FUNCTION TO CLEAN TEXT
# ============================================================

def clean_text(text):

    if pd.isna(text):
        return ""

    text = str(text)

    # Remove brackets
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
    # Query 1
    # Location + Police Station + Hyderabad
    # --------------------------------------------------------

    queries.append(
        f"{location}, {police_station}, Hyderabad, Telangana, India"
    )

    # --------------------------------------------------------
    # Query 2
    # Location + Hyderabad
    # --------------------------------------------------------

    queries.append(
        f"{location}, Hyderabad, Telangana, India"
    )

    # --------------------------------------------------------
    # Get first part before "to"
    # --------------------------------------------------------

    first_part = re.split(
        r"\s+to\s+",
        location,
        flags=re.IGNORECASE
    )[0].strip()

    if first_part:

        queries.append(
            f"{first_part}, Hyderabad, Telangana, India"
        )

        queries.append(
            f"{first_part}, {police_station}, Hyderabad, Telangana, India"
        )

    # --------------------------------------------------------
    # Simplified location
    # --------------------------------------------------------

    simplified = location.split("/")[0].strip()

    if simplified:

        queries.append(
            f"{simplified}, Hyderabad, Telangana, India"
        )

        queries.append(
            f"{simplified}, {zone}, Hyderabad, Telangana, India"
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
# PROCESS EACH LOCATION
# ============================================================

for index, row in df.iterrows():

    # Skip if coordinates already exist
    if (
        pd.notna(row["latitude"])
        and pd.notna(row["longitude"])
        and str(row["latitude"]).strip() != ""
        and str(row["longitude"]).strip() != ""
    ):
        continue

    sl_no = row["sl_no"]
    location_name = row["location_name"]

    print("\n" + "-" * 70)

    print(
        f"Processing {index + 1}/{len(df)}"
    )

    print(
        f"Black Spot: {sl_no}"
    )

    print(
        f"Location: {location_name}"
    )

    # Create queries
    queries = create_queries(row)

    found = False

    # ========================================================
    # TRY AUTOMATIC GEOCODING
    # ========================================================

    for query_number, query in enumerate(
        queries,
        start=1
    ):

        print(
            f"\nTrying query {query_number}:"
        )

        print(query)

        try:

            location = geolocator.geocode(
                query,
                timeout=15
            )

            if location:

                print("\nFOUND!")

                print(
                    "Latitude :",
                    location.latitude
                )

                print(
                    "Longitude:",
                    location.longitude
                )

                print(
                    "Address  :",
                    location.address
                )

                # ------------------------------------------------
                # ASK USER TO CONFIRM
                # ------------------------------------------------

                print("\nIs this location correct?")

                choice = input(
                    "Enter Y to accept, N to try next query: "
                ).strip().lower()

                if choice == "y":

                    df.at[index, "latitude"] = location.latitude
                    df.at[index, "longitude"] = location.longitude
                    df.at[index, "coordinate_source"] = (
                        "Nominatim - " + query
                    )
                    df.at[index, "verified"] = "Yes"

                    found = True

                    print(
                        "\nCoordinate accepted."
                    )

                    break

                else:

                    print(
                        "Rejected. Trying next query..."
                    )

            else:

                print(
                    "Not found."
                )

        except Exception as e:

            print(
                "Error:",
                e
            )

        # Respect Nominatim rate limit
        time.sleep(1)

    # ========================================================
    # MANUAL ENTRY IF NOT FOUND
    # ========================================================

    if not found:

        print("\n" + "=" * 70)

        print(
            "AUTOMATIC GEOCODING FAILED"
        )

        print(
            "Manual coordinate entry required."
        )

        print(
            "Location:",
            location_name
        )

        print("=" * 70)

        latitude = input(
            "Enter Latitude (or press Enter to skip): "
        ).strip()

        longitude = input(
            "Enter Longitude (or press Enter to skip): "
        ).strip()

        # ----------------------------------------------------
        # If user entered coordinates
        # ----------------------------------------------------

        if latitude and longitude:

            try:

                latitude = float(latitude)
                longitude = float(longitude)

                df.at[index, "latitude"] = latitude
                df.at[index, "longitude"] = longitude

                df.at[index, "coordinate_source"] = (
                    "Manual"
                )

                verified = input(
                    "Have you verified these coordinates? (Yes/No): "
                ).strip()

                df.at[index, "verified"] = verified

                print(
                    "\nManual coordinates saved."
                )

            except ValueError:

                print(
                    "\nInvalid coordinates."
                )

                print(
                    "This location will remain for later review."
                )

        else:

            print(
                "\nSkipped."
            )

    # ========================================================
    # SAVE AFTER EVERY LOCATION
    # ========================================================

    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print(
        "\nProgress saved to:"
    )

    print(
        OUTPUT_FILE
    )

    # Delay before next location
    time.sleep(1)


# ============================================================
# FINAL SAVE
# ============================================================

df.to_csv(
    OUTPUT_FILE,
    index=False,
    encoding="utf-8-sig"
)


# ============================================================
# SUMMARY
# ============================================================

found_count = (
    df["latitude"].notna()
    & df["longitude"].notna()
).sum()

missing_count = (
    df["latitude"].isna()
    | df["longitude"].isna()
).sum()

print("\n")
print("=" * 70)
print("COORDINATE GEOCODING COMPLETED")
print("=" * 70)

print(
    "Total locations      :",
    len(df)
)

print(
    "Coordinates available:",
    found_count
)

print(
    "Still missing        :",
    missing_count
)

print("\nOutput file:")
print(OUTPUT_FILE)

print("\n" + "=" * 70)
print("IMPORTANT")
print("=" * 70)

print(
    "Use the output file as the final coordinate dataset."
)

print(
    "Do NOT modify the original manual_coordinate_review.csv."
)

print("=" * 70)