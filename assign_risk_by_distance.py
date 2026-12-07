import os
import math
import warnings

import networkx as nx
import pandas as pd
from shapely.geometry import Point

warnings.filterwarnings("ignore")

# ============================================================
# CONFIGURATION
# ============================================================

NETWORK_FILE = "data/road_network/hyderabad_drive_network.graphml"
MATCH_FILE = "data/processed/accident_road_matches.csv"
RISK_FILE = "data/processed/road_risk_dataset.csv"

OUTPUT_FILE = "data/road_network/hyderabad_risk_network.graphml"

# Risk propagation radius
RISK_RADIUS_KM = 1.0

# Risk decay factor
# Risk becomes smaller as distance from accident hotspot increases.
DECAY_FACTOR = 0.75


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def classify_risk(score):
    """
    Convert a 0-100 risk score into a risk level.
    """

    score = float(score)

    if score >= 60:
        return "HIGH"

    elif score >= 35:
        return "MEDIUM"

    else:
        return "LOW"


def safe_float(value, default=0.0):
    """
    Safely convert values to float.
    """

    try:
        value = float(value)

        if math.isnan(value):
            return default

        return value

    except (ValueError, TypeError):
        return default


def calculate_distance_km(lat1, lon1, lat2, lon2):
    """
    Calculate approximate geographic distance using the Haversine formula.
    """

    R = 6371.0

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

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


# ============================================================
# HEADER
# ============================================================

print("=" * 70)
print("GEOGRAPHIC ACCIDENT RISK PROPAGATION")
print("=" * 70)


# ============================================================
# CHECK INPUT FILES
# ============================================================

print("\nChecking input files...")

for file_path in [NETWORK_FILE, MATCH_FILE, RISK_FILE]:

    if not os.path.exists(file_path):

        print(f"ERROR: File not found:")
        print(file_path)
        raise SystemExit(1)

    print(f"Found: {file_path}")


# ============================================================
# LOAD ROAD NETWORK
# ============================================================

print("\nLoading Hyderabad road network...")

G = nx.read_graphml(NETWORK_FILE)

print("Road network loaded successfully!")
print(f"Nodes: {len(G.nodes):,}")
print(f"Edges: {len(G.edges):,}")


# ============================================================
# LOAD ACCIDENT-ROAD MATCHES
# ============================================================

print("\nLoading accident-road matches...")

matches = pd.read_csv(MATCH_FILE)

print(f"Total matched accident locations: {len(matches)}")


# ============================================================
# LOAD RISK DATASET
# ============================================================

print("\nLoading accident risk dataset...")

risk_df = pd.read_csv(RISK_FILE)

risk_df = risk_df.merge(
    matches[["sl_no", "total_accidents", "total_fatalities"]],
    on="sl_no",
    how="left"
)

print(f"Risk dataset rows: {len(risk_df)}")


# ============================================================
# CREATE CLEAN RISK LOOKUP
# ============================================================

print("\nCreating clean accident risk lookup...")

risk_lookup = {}

for _, row in risk_df.iterrows():

    sl_no = int(row["sl_no"])

    risk_score = safe_float(row.get("combined_risk_score", 0))

    total_accidents = safe_float(
        row.get("total_accidents", 0)
    )

    total_fatalities = safe_float(
        row.get("total_fatalities", 0)
    )

    risk_level = classify_risk(risk_score)

    risk_lookup[sl_no] = {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "total_accidents": total_accidents,
        "total_fatalities": total_fatalities,
    }


print(f"Risk records created: {len(risk_lookup)}")


# ============================================================
# MERGE RISK INFORMATION WITH MATCHES
# ============================================================

print("\nAdding accident risk information...")

accident_points = []

for _, row in matches.iterrows():

    sl_no = int(row["sl_no"])

    if sl_no not in risk_lookup:
        continue

    latitude = safe_float(row["latitude"], None)
    longitude = safe_float(row["longitude"], None)

    if latitude is None or longitude is None:
        continue

    risk = risk_lookup[sl_no]

    accident_points.append(
        {
            "sl_no": sl_no,
            "latitude": latitude,
            "longitude": longitude,
            "risk_score": risk["risk_score"],
            "risk_level": risk["risk_level"],
            "total_accidents": risk["total_accidents"],
            "total_fatalities": risk["total_fatalities"],
        }
    )


print(
    f"Risk information merged for "
    f"{len(accident_points)} locations"
)

if len(accident_points) == 0:

    print("\nERROR: No accident points available.")

    raise SystemExit(1)


print("All matched locations have risk information.")


# ============================================================
# SHOW ACCIDENT POINTS
# ============================================================

print("\nMatched accident locations:")

for point in accident_points:

    print(
        f"{point['sl_no']}: "
        f"Risk = {point['risk_score']:.2f} | "
        f"Level = {point['risk_level']} | "
        f"Accidents = {point['total_accidents']:.0f} | "
        f"Fatalities = {point['total_fatalities']:.0f}"
    )


# ============================================================
# PREPARE ROAD GEOMETRY
# ============================================================

print("\nPreparing road network geometry...")

edge_records = []

for u, v, key, data in G.edges(keys=True, data=True):

    try:

        u_data = G.nodes[u]
        v_data = G.nodes[v]

        u_x = safe_float(u_data.get("x"))
        u_y = safe_float(u_data.get("y"))

        v_x = safe_float(v_data.get("x"))
        v_y = safe_float(v_data.get("y"))

        # Graph is projected EPSG:32644.
        # Convert projected coordinates to approximate
        # latitude/longitude using GeoPandas / PyProj later.
        edge_records.append(
            {
                "u": u,
                "v": v,
                "key": key,
                "x1": u_x,
                "y1": u_y,
                "x2": v_x,
                "y2": v_y,
                "length": safe_float(data.get("length"), 1.0),
            }
        )

    except Exception:
        continue


print(
    f"Road edges prepared: {len(edge_records):,}"
)


# ============================================================
# CONVERT NETWORK NODES TO LAT/LON
# ============================================================

print("\nConverting road network coordinates...")

from pyproj import Transformer

transformer = Transformer.from_crs(
    "EPSG:32644",
    "EPSG:4326",
    always_xy=True
)


# ============================================================
# BUILD EDGE MIDPOINTS
# ============================================================

print("\nCreating road edge midpoints...")

edge_points = []

for edge in edge_records:

    lon1, lat1 = transformer.transform(
        edge["x1"],
        edge["y1"]
    )

    lon2, lat2 = transformer.transform(
        edge["x2"],
        edge["y2"]
    )

    midpoint_lat = (lat1 + lat2) / 2
    midpoint_lon = (lon1 + lon2) / 2

    edge_points.append(
        {
            "u": edge["u"],
            "v": edge["v"],
            "key": edge["key"],
            "lat": midpoint_lat,
            "lon": midpoint_lon,
            "length": edge["length"],
        }
    )


print(
    f"Edge midpoints created: {len(edge_points):,}"
)


# ============================================================
# PROPAGATE RISK
# ============================================================

print("\nPropagating accident risk geographically...")

print(
    f"Risk propagation radius: "
    f"{RISK_RADIUS_KM} km"
)

# Store maximum propagated risk for every edge.
edge_risk = {}

for index, edge in enumerate(edge_points):

    max_risk = 0.0
    max_accidents = 0.0
    max_fatalities = 0.0

    nearest_distance = None

    for accident in accident_points:

        distance_km = calculate_distance_km(
            edge["lat"],
            edge["lon"],
            accident["latitude"],
            accident["longitude"]
        )

        if distance_km <= RISK_RADIUS_KM:

            # Linear decay.
            decay = max(
                0.0,
                1.0 - (
                    distance_km /
                    RISK_RADIUS_KM
                )
            )

            propagated_risk = (
                accident["risk_score"]
                * decay
                * DECAY_FACTOR
            )

            # Keep strongest nearby risk.
            if propagated_risk > max_risk:

                max_risk = propagated_risk

                max_accidents = (
                    accident["total_accidents"]
                )

                max_fatalities = (
                    accident["total_fatalities"]
                )

                nearest_distance = distance_km

    edge_risk[
        (
            edge["u"],
            edge["v"],
            edge["key"]
        )
    ] = {
        "risk_score": max_risk,
        "accident_count": max_accidents,
        "fatality_count": max_fatalities,
        "distance": (
            nearest_distance
            if nearest_distance is not None
            else RISK_RADIUS_KM
        ),
    }

    if (index + 1) % 50000 == 0:

        print(
            f"Processed "
            f"{index + 1:,} / "
            f"{len(edge_points):,} edges"
        )


# ============================================================
# APPLY RISK TO NETWORK
# ============================================================

print("\nApplying risk values to road network...")


high_count = 0
medium_count = 0
low_count = 0
risk_assigned = 0


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    risk_data = edge_risk.get(
        (u, v, key),
        {
            "risk_score": 0.0,
            "accident_count": 0.0,
            "fatality_count": 0.0,
            "distance": RISK_RADIUS_KM,
        }
    )

    risk_score = float(
        risk_data["risk_score"]
    )

    risk_level = classify_risk(
        risk_score
    )

    accident_count = float(
        risk_data["accident_count"]
    )

    fatality_count = float(
        risk_data["fatality_count"]
    )

    # --------------------------------------------------------
    # Routing risk value
    # --------------------------------------------------------

    risk_numeric = {
        "LOW": 1.0,
        "MEDIUM": 5.0,
        "HIGH": 15.0
    }[risk_level]

    distance = safe_float(
        data.get("length"),
        1.0
    )

    # --------------------------------------------------------
    # Risk-aware routing weight
    # --------------------------------------------------------

    distance_weight = distance

    risk_weight = (
        distance
        * (
            1.0
            + risk_numeric
        )
    )

    # --------------------------------------------------------
    # Store attributes
    # --------------------------------------------------------

    data["accident_risk_score"] = risk_score

    data["accident_risk_level"] = (
        risk_level
    )

    data["accident_count"] = (
        accident_count
    )

    data["fatality_count"] = (
        fatality_count
    )

    data["risk_numeric"] = (
        risk_numeric
    )

    data["distance_weight"] = (
        distance_weight
    )

    data["risk_weight"] = (
        risk_weight
    )

    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    if risk_score > 0:

        risk_assigned += 1

    if risk_level == "HIGH":

        high_count += 1

    elif risk_level == "MEDIUM":

        medium_count += 1

    else:

        low_count += 1


# ============================================================
# SAVE NETWORK
# ============================================================

print("\nSaving risk-aware road network...")

nx.write_graphml(
    G,
    OUTPUT_FILE
)


# ============================================================
# FINAL STATISTICS
# ============================================================

print("\n" + "=" * 70)
print("RISK-AWARE NETWORK CREATED")
print("=" * 70)

print(
    f"\nTotal edges       : "
    f"{len(G.edges):,}"
)

print(
    f"Risk-assigned edges: "
    f"{risk_assigned:,}"
)

print(
    f"High-risk edges   : "
    f"{high_count:,}"
)

print(
    f"Medium-risk edges : "
    f"{medium_count:,}"
)

print(
    f"Low-risk edges    : "
    f"{low_count:,}"
)

print("\nRisk attributes added:")

print("- accident_risk_score")
print("- accident_risk_level")
print("- accident_count")
print("- fatality_count")
print("- risk_numeric")
print("- distance_weight")
print("- risk_weight")

print("\nOutput network:")
print(OUTPUT_FILE)

print("\n" + "=" * 70)
print("STEP 7 COMPLETED")
print("=" * 70)

