import pandas as pd
import math


RISK_DATA_FILE = (
    "data/processed/road_risk_dataset.csv"
)

COORDINATE_FILE = (
    "manual_coordinate_review.csv"
)


def load_risk_data():

    # Load risk information
    risk_df = pd.read_csv(
        RISK_DATA_FILE
    )

    # Load verified coordinates
    coordinate_df = pd.read_csv(
        COORDINATE_FILE
    )

    # Keep only required coordinate columns
    coordinate_df = coordinate_df[
        [
            "sl_no",
            "latitude",
            "longitude"
        ]
    ]

    # Merge risk data with coordinates
    df = risk_df.merge(
        coordinate_df,
        on="sl_no",
        how="inner"
    )

    return df


def calculate_distance(
    lat1,
    lon1,
    lat2,
    lon2
):

    earth_radius = 6371.0

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    delta_lat = math.radians(
        lat2 - lat1
    )

    delta_lon = math.radians(
        lon2 - lon1
    )

    a = (
        math.sin(delta_lat / 2) ** 2
        +
        math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


def get_route_risk(
    route_coordinates,
    radius_km=1.0
):

    df = load_risk_data()

    risk_values = []

    nearby_locations = []

    # Prevent duplicate accident locations
    seen_locations = set()

    for coordinate in route_coordinates:

        # GeoJSON format:
        # [longitude, latitude]

        route_lon = float(
            coordinate[0]
        )

        route_lat = float(
            coordinate[1]
        )

        for _, row in df.iterrows():

            distance = calculate_distance(
                route_lat,
                route_lon,
                float(row["latitude"]),
                float(row["longitude"])
            )

            if distance <= radius_km:

                sl_no = int(
                    row["sl_no"]
                )

                # Do not count the same accident
                # location multiple times
                if sl_no in seen_locations:
                    continue

                seen_locations.add(
                    sl_no
                )

                risk = float(
                    row["combined_risk_score"]
                )

                risk_values.append(
                    risk
                )

                nearby_locations.append({

                    "sl_no": sl_no,

                    "location":
                        str(
                            row["location_name"]
                        ),

                    "distance_km":
                        round(
                            distance,
                            3
                        ),

                    "risk_score":
                        round(
                            risk,
                            2
                        ),

                    "risk_level":
                        str(
                            row[
                                "combined_risk_level"
                            ]
                        )

                })

    # No accident-risk locations
    # found near the route
    if not risk_values:

        return {

            "average_risk": 0,

            "maximum_risk": 0,

            "risk_level": "LOW",

            "nearby_locations": []

        }

    average_risk = (
        sum(risk_values)
        /
        len(risk_values)
    )

    maximum_risk = max(
        risk_values
    )

    # Determine route risk level
    if maximum_risk >= 70:

        risk_level = "HIGH"

    elif maximum_risk >= 40:

        risk_level = "MEDIUM"

    else:

        risk_level = "LOW"

    return {

        "average_risk":
            round(
                average_risk,
                2
            ),

        "maximum_risk":
            round(
                maximum_risk,
                2
            ),

        "risk_level":
            risk_level,

        "nearby_locations":
            nearby_locations

    }