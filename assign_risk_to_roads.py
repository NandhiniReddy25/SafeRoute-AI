import os
import math
import pandas as pd
import networkx as nx


# ============================================================
# STEP 6
# ASSIGN ACCIDENT RISK TO ROAD NETWORK
# ============================================================

print("=" * 70)
print("ASSIGNING ACCIDENT RISK TO ROAD NETWORK")
print("=" * 70)


# ============================================================
# FILE PATHS
# ============================================================

NETWORK_FILE = "data/road_network/hyderabad_drive_network.graphml"
ACCIDENT_FILE = "data/processed/accident_road_matches.csv"
RISK_FILE = "data/processed/accident_risk_dataset.csv"

OUTPUT_NETWORK = "data/road_network/hyderabad_risk_network.graphml"


# ============================================================
# CHECK FILES
# ============================================================

for file_path in [
    NETWORK_FILE,
    ACCIDENT_FILE,
    RISK_FILE
]:

    if not os.path.exists(file_path):

        print("\nERROR: File not found:")
        print(file_path)

        raise FileNotFoundError(file_path)


# ============================================================
# LOAD ROAD NETWORK
# ============================================================

print("\nLoading road network...")

G = nx.read_graphml(
    NETWORK_FILE
)

print("Road network loaded successfully!")

print(
    f"Nodes: {len(G.nodes):,}"
)

print(
    f"Edges: {len(G.edges):,}"
)


# ============================================================
# LOAD ACCIDENT-ROAD MATCHES
# ============================================================

print("\nLoading accident-road matches...")

matches = pd.read_csv(
    ACCIDENT_FILE
)

print(
    f"Accident-road matches: {len(matches)}"
)


# ============================================================
# LOAD RISK DATA
# ============================================================

print("\nLoading accident risk dataset...")

risk_df = pd.read_csv(
    RISK_FILE
)

print(
    f"Risk dataset rows: {len(risk_df)}"
)


# ============================================================
# CHECK REQUIRED COLUMNS
# ============================================================

required_risk_columns = [
    "sl_no",
    "total_accidents",
    "total_fatalities",
    "risk_score",
    "risk_level"
]

missing_columns = [
    column
    for column in required_risk_columns
    if column not in risk_df.columns
]

if missing_columns:

    print(
        "\nERROR: Missing columns in risk dataset:"
    )

    print(missing_columns)

    raise ValueError(
        f"Missing columns: {missing_columns}"
    )


# ============================================================
# CREATE RISK LOOKUP USING sl_no
# ============================================================

print("\nCreating accident risk lookup...")

risk_lookup = {}

for _, row in risk_df.iterrows():

    sl_no = int(row["sl_no"])

    risk_lookup[sl_no] = {

        "total_accidents": float(
            row["total_accidents"]
        ),

        "total_fatalities": float(
            row["total_fatalities"]
        ),

        "risk_score": float(
            row["risk_score"]
        ),

        "risk_level": str(
            row["risk_level"]
        ).upper()
    }


print(
    f"Risk records created: {len(risk_lookup)}"
)


# ============================================================
# CREATE ROAD RISK LOOKUP
# ============================================================

print("\nCreating road risk lookup...")

road_risk_lookup = {}


for _, row in matches.iterrows():

    sl_no = int(row["sl_no"])

    if sl_no not in risk_lookup:
        continue

    road_name = str(
        row.get("road_name", "")
    ).strip()

    highway_type = str(
        row.get("highway_type", "")
    ).strip()

    # Handle NaN
    if road_name.lower() == "nan":
        road_name = ""

    if highway_type.lower() == "nan":
        highway_type = ""

    risk_info = risk_lookup[sl_no]

    road_risk_lookup[sl_no] = {

        "road_name": road_name,

        "highway_type": highway_type,

        "total_accidents":
            risk_info["total_accidents"],

        "total_fatalities":
            risk_info["total_fatalities"],

        "risk_score":
            risk_info["risk_score"],

        "risk_level":
            risk_info["risk_level"]
    }


print(
    f"Road risk records created: "
    f"{len(road_risk_lookup)}"
)


# ============================================================
# DISPLAY MATCHED RISK LOCATIONS
# ============================================================

print("\nMatched accident locations:")

for sl_no, info in road_risk_lookup.items():

    print(
        f"{sl_no}: "
        f"{info['road_name']} | "
        f"Risk: {info['risk_score']:.2f} | "
        f"Level: {info['risk_level']}"
    )


# ============================================================
# PREPARE NETWORK EDGES
# ============================================================

print("\nPreparing road network edges...")


total_edges = len(G.edges)

risk_assigned_edges = 0

high_edges = 0
medium_edges = 0
low_edges = 0


# ============================================================
# HELPER FUNCTION
# ============================================================

def clean_value(value):

    if isinstance(value, list):

        if len(value) > 0:
            return str(value[0]).strip()

        return ""

    value = str(value)

    if value.lower() == "nan":
        return ""

    return value.strip()


# ============================================================
# ASSIGN RISK TO EDGES
# ============================================================

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    road_name = clean_value(
        data.get("name", "")
    )

    highway_type = clean_value(
        data.get("highway", "")
    )


    # ========================================================
    # DEFAULT VALUES
    # ========================================================

    risk_score = 0.0

    risk_level = "LOW"

    accident_count = 0.0

    fatality_count = 0.0


    # ========================================================
    # FIND MATCHING ROAD
    # ========================================================

    best_match = None

    best_score = 0


    for sl_no, info in road_risk_lookup.items():

        accident_road = (
            info["road_name"]
            .lower()
        )

        current_road = (
            road_name
            .lower()
        )


        if not accident_road:
            continue

        # ----------------------------------------------------
        # Exact road-name match
        # ----------------------------------------------------

        if current_road == accident_road:

            best_match = info
            best_score = 100

            break


        # ----------------------------------------------------
        # Partial road-name match
        # ----------------------------------------------------

        if (
            accident_road in current_road
            or
            current_road in accident_road
        ):

            if best_score < 50:

                best_match = info
                best_score = 50


    # ========================================================
    # APPLY RISK
    # ========================================================

    if best_match is not None:

        risk_score = float(
            best_match["risk_score"]
        )

        risk_level = str(
            best_match["risk_level"]
        )

        accident_count = float(
            best_match["total_accidents"]
        )

        fatality_count = float(
            best_match["total_fatalities"]
        )

        risk_assigned_edges += 1


    # ========================================================
    # NORMALIZED RISK
    # ========================================================

    risk_numeric = (
        risk_score / 100.0
    )


    # ========================================================
    # ROAD LENGTH
    # ========================================================

    try:

        length = float(
            data.get("length", 1)
        )

    except:

        length = 1.0


    if not math.isfinite(length):

        length = 1.0


    if length <= 0:

        length = 1.0


    # ========================================================
    # RISK-AWARE ROUTING WEIGHT
    # ========================================================

    risk_multiplier = (
        1.0 +
        (risk_numeric * 10.0)
    )


    risk_weight = (
        length *
        risk_multiplier
    )


    # ========================================================
    # STORE ATTRIBUTES
    # ========================================================

    data["accident_risk_score"] = float(
        risk_score
    )

    data["accident_risk_level"] = str(
        risk_level
    )

    data["accident_count"] = float(
        accident_count
    )

    data["fatality_count"] = float(
        fatality_count
    )

    data["risk_numeric"] = float(
        risk_numeric
    )

    data["distance_weight"] = float(
        length
    )

    data["risk_weight"] = float(
        risk_weight
    )


    # ========================================================
    # STATISTICS
    # ========================================================

    if risk_level == "HIGH":

        high_edges += 1

    elif risk_level == "MEDIUM":

        medium_edges += 1

    else:

        low_edges += 1


# ============================================================
# SAVE NETWORK
# ============================================================

print("\nSaving risk-aware road network...")

os.makedirs(
    os.path.dirname(OUTPUT_NETWORK),
    exist_ok=True
)

nx.write_graphml(
    G,
    OUTPUT_NETWORK
)


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("STEP 6 COMPLETED")
print("=" * 70)

print("\nRoad network statistics:")

print(
    f"Total edges       : {total_edges:,}"
)

print(
    f"Risk-assigned edges: {risk_assigned_edges:,}"
)

print(
    f"High-risk edges   : {high_edges:,}"
)

print(
    f"Medium-risk edges : {medium_edges:,}"
)

print(
    f"Low-risk edges    : {low_edges:,}"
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

print(
    OUTPUT_NETWORK
)

print("\nNext step:")

print(
    "Update route_engine.py to use risk_weight."
)

print("=" * 70)