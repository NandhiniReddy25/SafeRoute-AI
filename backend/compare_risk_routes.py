import networkx as nx
import pandas as pd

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

START_NODE = "3618938887"
DEST_NODE = "3618949589"

# Risk edge we already verified
RISK_U = "7655530928"
RISK_V = "3598272941"

RISK_FACTOR = 3.0

print("=" * 70)
print("SHORTEST vs FASTEST vs RISK-AWARE ROUTING")
print("=" * 70)

# ------------------------------------------------------------
# LOAD GRAPH
# ------------------------------------------------------------

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

for u, v, key, data in G.edges(keys=True, data=True):

    if "length" in data:
        try:
            data["length"] = float(data["length"])
        except (TypeError, ValueError):
            data["length"] = 1.0
    else:
        data["length"] = 1.0

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# ------------------------------------------------------------
# SPEED SETTINGS
# ------------------------------------------------------------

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
    "unclassified": 25,
}

def parse_speed(value):

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    # Handle list-like values such as ['120', '80']
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
        text = text.split(",")[0]

    text = (
        text.replace("'", "")
        .replace('"', "")
        .strip()
    )

    # Handle mph
    if "mph" in text.lower():

        number = text.lower().replace("mph", "").strip()

        try:
            return float(number) * 1.60934
        except ValueError:
            return None

    # Extract first numeric value
    number = ""

    for char in text:

        if char.isdigit() or char == ".":
            number += char

        elif number:
            break

    if not number:
        return None

    try:
        return float(number)
    except ValueError:
        return None


# ------------------------------------------------------------
# CREATE TRAVEL TIME + RISK WEIGHTS
# ------------------------------------------------------------

for u, v, key, data in G.edges(keys=True, data=True):

    highway = str(data.get("highway", "unclassified"))

    if highway.startswith("["):
        highway = highway.replace("[", "").replace("]", "")
        highway = highway.replace("'", "").replace('"', "")
        highway = highway.split(",")[0].strip()

    speed = parse_speed(data.get("maxspeed"))

    if speed is None:
        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )

    # km/h -> hours
    travel_time = (
        data["length"] / 1000
    ) / speed

    data["travel_time"] = travel_time

    # Default: no accident risk
    data["risk_score"] = 0.0

    data["risk_weight"] = travel_time


# ------------------------------------------------------------
# LOAD RISK DATA
# ------------------------------------------------------------

matches = pd.read_csv(MATCHES_FILE)
predictions = pd.read_csv(PREDICTIONS_FILE)

df = matches.merge(
    predictions[
        [
            "sl_no",
            "predicted_risk_score",
            "predicted_risk_level"
        ]
    ],
    on="sl_no",
    how="left"
)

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

# ------------------------------------------------------------
# APPLY RISK TO GRAPH
# ------------------------------------------------------------

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))
    key = int(row["road_edge_key"])

    risk = float(row["risk_score"])

    if not G.has_edge(u, v):
        continue

    if key not in G[u][v]:
        continue

    data = G[u][v][key]

    data["risk_score"] = risk

    normalized_risk = risk / 100.0

    data["risk_weight"] = (
        data["travel_time"]
        * (
            1
            + RISK_FACTOR
            * normalized_risk
        )
    )

# ------------------------------------------------------------
# ROUTE STATISTICS
# ------------------------------------------------------------

def route_stats(path):

    distance = 0.0
    time = 0.0
    risk_edges = 0
    risk_exposure = 0.0

    for u, v in zip(path[:-1], path[1:]):

        if not G.has_edge(u, v):
            continue

        # Choose fastest parallel edge
        key = min(
            G[u][v],
            key=lambda k:
                G[u][v][k]["travel_time"]
        )

        data = G[u][v][key]

        distance += data["length"]
        time += data["travel_time"]

        risk = data.get("risk_score", 0.0)

        if risk > 0:

            risk_edges += 1
            risk_exposure += risk

    return {
        "nodes": len(path),
        "distance_km": distance / 1000,
        "time_min": time * 60,
        "risk_edges": risk_edges,
        "risk_exposure": risk_exposure
    }


# ------------------------------------------------------------
# NORMAL ROUTES
# ------------------------------------------------------------

print("\nCalculating routes...")

shortest_path = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="length"
)

fastest_path = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="travel_time"
)

risk_path = nx.shortest_path(
    G,
    START_NODE,
    DEST_NODE,
    weight="risk_weight"
)

shortest = route_stats(shortest_path)
fastest = route_stats(fastest_path)
risk_route = route_stats(risk_path)


# ------------------------------------------------------------
# CHECK WHETHER TARGET RISK EDGE IS USED
# ------------------------------------------------------------

def contains_risk_edge(path):

    for u, v in zip(path[:-1], path[1:]):

        if u == RISK_U and v == RISK_V:
            return True

    return False


# ------------------------------------------------------------
# DISPLAY RESULTS
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("SHORTEST DISTANCE ROUTE")
print("-" * 70)

print(
    f"Distance: {shortest['distance_km']:.2f} km"
)

print(
    f"Time: {shortest['time_min']:.2f} minutes"
)

print(
    f"Risk edges: {shortest['risk_edges']}"
)

print(
    f"Risk exposure: {shortest['risk_exposure']:.2f}"
)

print(
    "Uses target risk edge:",
    contains_risk_edge(shortest_path)
)


print("\n" + "-" * 70)
print("FASTEST TIME ROUTE")
print("-" * 70)

print(
    f"Distance: {fastest['distance_km']:.2f} km"
)

print(
    f"Time: {fastest['time_min']:.2f} minutes"
)

print(
    f"Risk edges: {fastest['risk_edges']}"
)

print(
    f"Risk exposure: {fastest['risk_exposure']:.2f}"
)

print(
    "Uses target risk edge:",
    contains_risk_edge(fastest_path)
)


print("\n" + "-" * 70)
print("RISK-AWARE ROUTE")
print("-" * 70)

print(
    f"Distance: {risk_route['distance_km']:.2f} km"
)

print(
    f"Time: {risk_route['time_min']:.2f} minutes"
)

print(
    f"Risk edges: {risk_route['risk_edges']}"
)

print(
    f"Risk exposure: {risk_route['risk_exposure']:.2f}"
)

print(
    "Uses target risk edge:",
    contains_risk_edge(risk_path)
)


# ------------------------------------------------------------
# COMPARISON
# ------------------------------------------------------------

print("\n" + "=" * 70)
print("COMPARISON")
print("=" * 70)

print(
    f"Risk-aware vs fastest distance: "
    f"{risk_route['distance_km'] - fastest['distance_km']:+.2f} km"
)

print(
    f"Risk-aware vs fastest time: "
    f"{risk_route['time_min'] - fastest['time_min']:+.2f} minutes"
)

print(
    f"Risk-aware risk exposure: "
    f"{risk_route['risk_exposure']:.2f}"
)

print(
    f"Fastest risk exposure: "
    f"{fastest['risk_exposure']:.2f}"
)

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)