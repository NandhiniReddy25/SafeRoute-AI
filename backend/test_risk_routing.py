import networkx as nx
import pandas as pd
import math

# ============================================================
# FILES
# ============================================================

GRAPH_FILE = (
    "data/road_network/"
    "hyderabad_drive_network_expanded.graphml"
)

MATCHES_FILE = (
    "data/processed/"
    "accident_road_matches.csv"
)

PREDICTIONS_FILE = (
    "data/processed/"
    "accident_risk_predictions.csv"
)


# ============================================================
# TEST LOCATIONS
# ============================================================

START_LON = 78.4556646
START_LAT = 17.5454557

DEST_LON = 78.5000
DEST_LAT = 17.5700


# ============================================================
# DEFAULT SPEEDS (KM/H)
# ============================================================

DEFAULT_SPEEDS = {
    "motorway": 80,
    "motorway_link": 60,
    "trunk": 60,
    "trunk_link": 50,
    "primary": 50,
    "primary_link": 40,
    "secondary": 40,
    "secondary_link": 35,
    "tertiary": 35,
    "tertiary_link": 30,
    "residential": 25,
    "living_street": 15,
    "unclassified": 25
}


# ============================================================
# LOAD NETWORK
# ============================================================

print("=" * 70)
print("RISK-AWARE ROUTING TEST")
print("=" * 70)

print("\nLoading road network...")

G = nx.read_graphml(GRAPH_FILE)

print("Graph type:", type(G).__name__)
print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))


# ============================================================
# CONVERT EDGE ATTRIBUTES
# ============================================================

print("\nPreparing edge data...")

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    # Length
    if "length" in data:

        try:
            data["length"] = float(
                data["length"]
            )

        except (TypeError, ValueError):

            data["length"] = 1.0

    else:
        data["length"] = 1.0

    # Highway type
    highway = data.get(
        "highway",
        "unclassified"
    )

    # Handle list-like values
    if isinstance(highway, str):

        highway_clean = (
            highway
            .replace("[", "")
            .replace("]", "")
            .replace("'", "")
            .replace('"', "")
        )

        highway = highway_clean.split(",")[0].strip()

    else:
        highway = "unclassified"

    data["highway_clean"] = highway

    # Maxspeed
    speed = None

    if "maxspeed" in data:

        raw_speed = str(
            data["maxspeed"]
        )

        # Extract first numeric speed
        number = ""

        for char in raw_speed:

            if char.isdigit() or char == ".":

                number += char

            elif number:

                break

        if number:

            try:
                speed = float(number)

            except ValueError:
                speed = None

    if speed is None:

        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )

    data["speed_kmh"] = speed

    # Travel time in hours
    data["travel_time"] = (
        data["length"]
        / 1000
        / speed
    )


# ============================================================
# LOAD ACCIDENT MATCHES
# ============================================================

print("\nLoading accident-road matches...")

matches = pd.read_csv(
    MATCHES_FILE
)

predictions = pd.read_csv(
    PREDICTIONS_FILE
)

print("Black spots:", len(matches))
print("Predictions:", len(predictions))


# ============================================================
# MERGE RISK SCORES
# ============================================================

risk_data = predictions[
    [
        "sl_no",
        "predicted_risk_score",
        "predicted_risk_level"
    ]
]

df = matches.merge(
    risk_data,
    on="sl_no",
    how="left"
)


# ============================================================
# CREATE EDGE ID
# ============================================================

df["edge_id"] = (
    df["road_node_u"].astype(str)
    + "_"
    + df["road_node_v"].astype(str)
    + "_"
    + df["road_edge_key"].astype(str)
)


# ============================================================
# AGGREGATE DUPLICATE EDGES
# ============================================================

edge_risk = (
    df.groupby(
        [
            "road_node_u",
            "road_node_v",
            "road_edge_key"
        ]
    )
    .agg(
        risk_score=(
            "predicted_risk_score",
            "max"
        ),
        black_spots=(
            "sl_no",
            "count"
        )
    )
    .reset_index()
)


print("\nUnique accident-risk edges:",
      len(edge_risk))

print(
    "Black spots:",
    len(df)
)

print(
    "Duplicate-risk edges:",
    len(df) - len(edge_risk)
)


# ============================================================
# APPLY RISK TO ROAD NETWORK
# ============================================================

print("\nApplying risk scores to road network...")

risk_edges_found = 0
risk_edges_missing = 0

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))
    key = int(row["road_edge_key"])
    
    risk = float(
        row["risk_score"]
    )

    # GraphML node IDs are stored as strings.
    # Check the exact directed edge and integer key.
    if G.has_edge(u, v, key=key):

        G[u][v][key]["risk_score"] = risk

        G[u][v][key]["black_spots"] = int(
            row["black_spots"]
        )

        risk_edges_found += 1

    else:

        risk_edges_missing += 1

print(
    "Risk edges matched:",
    risk_edges_found
)

print(
    "Risk edges missing:",
    risk_edges_missing
)


# ============================================================
# APPLY RISK TO REVERSE DIRECTION
# ============================================================

print("\nChecking reverse directions...")

reverse_edges_updated = 0

for _, row in edge_risk.iterrows():

    u = str(row["road_node_u"])
    v = str(row["road_node_v"])

    risk = float(
        row["risk_score"]
    )

    if G.has_edge(v, u):

        for reverse_key in G[v][u]:

            # Only update if the reverse edge
            # does not already have a higher risk.
            existing = G[v][u][reverse_key].get(
                "risk_score",
                0
            )

            if risk > existing:

                G[v][u][reverse_key][
                    "risk_score"
                ] = risk

                G[v][u][reverse_key][
                    "black_spots"
                ] = int(row["black_spots"])

                reverse_edges_updated += 1


print(
    "Reverse edges updated:",
    reverse_edges_updated
)


# ============================================================
# DEFAULT RISK FOR NORMAL ROADS
# ============================================================

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    if "risk_score" not in data:

        data["risk_score"] = 0.0

        data["black_spots"] = 0


# ============================================================
# RISK STATISTICS
# ============================================================

risk_values = [
    float(data["risk_score"])
    for _, _, _, data
    in G.edges(
        keys=True,
        data=True
    )
    if float(data["risk_score"]) > 0
]

print("\n" + "-" * 70)
print("RISK NETWORK STATISTICS")
print("-" * 70)

print(
    "Road edges with risk:",
    len(risk_values)
)

if risk_values:

    print(
        "Minimum risk:",
        round(min(risk_values), 2)
    )

    print(
        "Maximum risk:",
        round(max(risk_values), 2)
    )

    print(
        "Average risk:",
        round(
            sum(risk_values)
            / len(risk_values),
            2
        )
    )


# ============================================================
# FIND NEAREST NODES
# ============================================================

def nearest_node(
    graph,
    lon,
    lat
):

    best_node = None
    best_distance = float("inf")

    for node, data in graph.nodes(
        data=True
    ):

        if "x" not in data or "y" not in data:
            continue

        x = float(data["x"])
        y = float(data["y"])

        # Convert approximate GPS differences
        # to meters for this test.
        dx = (
            x - lon
        )

        dy = (
            y - lat
        )

        # This function is not used for final
        # production GPS matching.
        # We use the known test nodes below.

    return best_node


# ============================================================
# USE KNOWN TEST NODES
# ============================================================

START_NODE = "3618938887"
DEST_NODE = "3618949589"


# ============================================================
# ROUTE STATISTICS
# ============================================================

def calculate_route_stats(
    graph,
    route
):

    distance = 0.0
    time_hours = 0.0
    risk_exposure = 0.0
    risk_edges = 0

    for u, v in zip(
        route[:-1],
        route[1:]
    ):

        edge_data = graph.get_edge_data(
            u,
            v
        )

        if not edge_data:
            continue

        # Select the minimum-time edge
        # between the two nodes.
        best_key = min(
            edge_data,
            key=lambda k:
                edge_data[k].get(
                    "travel_time",
                    1.0
                )
        )

        data = edge_data[
            best_key
        ]

        length = float(
            data.get(
                "length",
                0
            )
        )

        travel_time = float(
            data.get(
                "travel_time",
                0
            )
        )

        risk = float(
            data.get(
                "risk_score",
                0
            )
        )

        distance += length

        time_hours += travel_time

        # Risk exposure combines
        # risk level with time spent
        # on that road.
        risk_exposure += (
            risk
            * travel_time
        )

        if risk > 0:
            risk_edges += 1

    return {
        "distance_km":
            distance / 1000,

        "time_min":
            time_hours * 60,

        "risk_exposure":
            risk_exposure,

        "risk_edges":
            risk_edges
    }


# ============================================================
# SHORTEST ROUTE
# ============================================================

print("\n" + "-" * 70)
print("CALCULATING ROUTES")
print("-" * 70)

shortest_route = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="length"
)

shortest_stats = calculate_route_stats(
    G,
    shortest_route
)


# ============================================================
# FASTEST ROUTE
# ============================================================

fastest_route = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="travel_time"
)

fastest_stats = calculate_route_stats(
    G,
    fastest_route
)


# ============================================================
# RISK-AWARE WEIGHT
# ============================================================

RISK_FACTOR = 3.0

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    travel_time = float(
        data["travel_time"]
    )

    risk = float(
        data.get(
            "risk_score",
            0
        )
    )

    normalized_risk = risk / 100.0

    data["risk_weight"] = (
        travel_time
        * (
            1
            + RISK_FACTOR
            * normalized_risk
        )
    )


# ============================================================
# RISK-AWARE ROUTE
# ============================================================

risk_route = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="risk_weight"
)

risk_stats = calculate_route_stats(
    G,
    risk_route
)


# ============================================================
# RESULTS
# ============================================================

print("\nSHORTEST DISTANCE ROUTE")

print(
    "Route nodes:",
    len(shortest_route)
)

print(
    "Distance:",
    round(
        shortest_stats["distance_km"],
        2
    ),
    "km"
)

print(
    "Estimated time:",
    round(
        shortest_stats["time_min"],
        2
    ),
    "minutes"
)

print(
    "Risk edges:",
    shortest_stats["risk_edges"]
)

print(
    "Risk exposure:",
    round(
        shortest_stats["risk_exposure"],
        2
    )
)


print("\nFASTEST TIME ROUTE")

print(
    "Route nodes:",
    len(fastest_route)
)

print(
    "Distance:",
    round(
        fastest_stats["distance_km"],
        2
    ),
    "km"
)

print(
    "Estimated time:",
    round(
        fastest_stats["time_min"],
        2
    ),
    "minutes"
)

print(
    "Risk edges:",
    fastest_stats["risk_edges"]
)

print(
    "Risk exposure:",
    round(
        fastest_stats["risk_exposure"],
        2
    )
)


print("\nRISK-AWARE ROUTE")

print(
    "Route nodes:",
    len(risk_route)
)

print(
    "Distance:",
    round(
        risk_stats["distance_km"],
        2
    ),
    "km"
)

print(
    "Estimated time:",
    round(
        risk_stats["time_min"],
        2
    ),
    "minutes"
)

print(
    "Risk edges:",
    risk_stats["risk_edges"]
)

print(
    "Risk exposure:",
    round(
        risk_stats["risk_exposure"],
        2
    )
)


# ============================================================
# COMPARISON
# ============================================================

print("\n" + "-" * 70)
print("ROUTE COMPARISON")
print("-" * 70)

print(
    "Fastest vs shortest distance:",
    round(
        fastest_stats["distance_km"]
        - shortest_stats["distance_km"],
        2
    ),
    "km"
)

print(
    "Risk-aware vs fastest time:",
    round(
        risk_stats["time_min"]
        - fastest_stats["time_min"],
        2
    ),
    "minutes"
)

print(
    "Risk reduction vs fastest:",
    round(
        fastest_stats["risk_exposure"]
        - risk_stats["risk_exposure"],
        2
    )
)

print("\n" + "=" * 70)
print("RISK ROUTING TEST COMPLETE")
print("=" * 70)