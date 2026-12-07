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

# ============================================================
# CONTROLLED TEST
# ============================================================

START_NODE = "3598272870"
DEST_NODE = "3598272873"

RISK_U = "3598272870"
RISK_V = "3598272873"
RISK_KEY = 0

RISK_FACTOR = 3.0

print("=" * 75)
print("CONTROLLED RISK-AWARE ROUTING DECISION TEST")
print("=" * 75)

# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

for u, v, key, data in G.edges(keys=True, data=True):

    try:
        data["length"] = float(data.get("length", 1.0))
    except (TypeError, ValueError):
        data["length"] = 1.0

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# ============================================================
# SPEED SETTINGS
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
    "unclassified": 25,
}


def parse_speed(value):

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    if text.startswith("[") and text.endswith("]"):

        text = text[1:-1]
        text = text.split(",")[0]

    text = (
        text
        .replace("'", "")
        .replace('"', "")
        .strip()
    )

    if "mph" in text.lower():

        number = (
            text.lower()
            .replace("mph", "")
            .strip()
        )

        try:
            return float(number) * 1.60934
        except ValueError:
            return None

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


# ============================================================
# CREATE TIME WEIGHTS
# ============================================================

for u, v, key, data in G.edges(keys=True, data=True):

    highway = str(
        data.get(
            "highway",
            "unclassified"
        )
    )

    if highway.startswith("["):

        highway = (
            highway
            .replace("[", "")
            .replace("]", "")
            .replace("'", "")
            .replace('"', "")
        )

        highway = highway.split(",")[0].strip()

    speed = parse_speed(
        data.get("maxspeed")
    )

    if speed is None:

        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )

    data["speed_kmh"] = speed

    data["travel_time"] = (
        data["length"] / 1000
    ) / speed

    data["risk_score"] = 0.0

    data["risk_weight"] = data["travel_time"]


# ============================================================
# LOAD RISK DATA
# ============================================================

matches = pd.read_csv(MATCHES_FILE)

predictions = pd.read_csv(
    PREDICTIONS_FILE
)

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

print(
    "\nUnique risk edges:",
    len(edge_risk)
)

# ============================================================
# APPLY RISK WEIGHTS
# ============================================================

for _, row in edge_risk.iterrows():

    u = str(
        int(row["road_node_u"])
    )

    v = str(
        int(row["road_node_v"])
    )

    key = int(
        row["road_edge_key"]
    )

    risk = float(
        row["risk_score"]
    )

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


# ============================================================
# VERIFY RISK EDGE
# ============================================================

print("\n" + "-" * 75)
print("TARGET RISK EDGE")
print("-" * 75)

risk_data = G[RISK_U][RISK_V][RISK_KEY]

print(
    "Edge:",
    RISK_U,
    "->",
    RISK_V
)

print(
    "Length:",
    round(
        risk_data["length"],
        2
    ),
    "m"
)

print(
    "Travel time:",
    round(
        risk_data["travel_time"] * 60,
        3
    ),
    "minutes"
)

print(
    "Risk score:",
    risk_data["risk_score"]
)

print(
    "Risk factor:",
    RISK_FACTOR
)

print(
    "Risk weight:",
    round(
        risk_data["risk_weight"],
        5
    )
)


# ============================================================
# FIND THREE ROUTES
# ============================================================

print("\n" + "-" * 75)
print("CALCULATING ROUTES")
print("-" * 75)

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


# ============================================================
# ROUTE STATISTICS
# ============================================================

def get_route_stats(path):

    distance = 0.0
    time = 0.0
    risk_edges = 0
    risk_exposure = 0.0

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        if not G.has_edge(u, v):
            continue

        key = min(
            G[u][v],
            key=lambda k:
            G[u][v][k]["travel_time"]
        )

        data = G[u][v][key]

        distance += data["length"]

        time += data["travel_time"]

        risk = data.get(
            "risk_score",
            0.0
        )

        if risk > 0:

            risk_edges += 1

            risk_exposure += risk

    return {
        "nodes": len(path),
        "distance": distance,
        "time": time,
        "risk_edges": risk_edges,
        "risk_exposure": risk_exposure
    }


shortest = get_route_stats(
    shortest_path
)

fastest = get_route_stats(
    fastest_path
)

risk_route = get_route_stats(
    risk_path
)


# ============================================================
# CHECK TARGET EDGE
# ============================================================

def uses_target_edge(path):

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        if (
            u == RISK_U
            and v == RISK_V
        ):
            return True

    return False


# ============================================================
# DISPLAY ROUTES
# ============================================================

def print_route(
    title,
    stats,
    path
):

    print("\n" + "-" * 75)
    print(title)
    print("-" * 75)

    print(
        "Nodes:",
        stats["nodes"]
    )

    print(
        "Distance:",
        round(
            stats["distance"] / 1000,
            3
        ),
        "km"
    )

    print(
        "Time:",
        round(
            stats["time"] * 60,
            3
        ),
        "minutes"
    )

    print(
        "Risk edges:",
        stats["risk_edges"]
    )

    print(
        "Risk exposure:",
        round(
            stats["risk_exposure"],
            2
        )
    )

    print(
        "Uses HIGH-risk target edge:",
        uses_target_edge(path)
    )


print_route(
    "SHORTEST DISTANCE ROUTE",
    shortest,
    shortest_path
)

print_route(
    "FASTEST TIME ROUTE",
    fastest,
    fastest_path
)

print_route(
    "RISK-AWARE ROUTE",
    risk_route,
    risk_path
)


# ============================================================
# COMPARISON
# ============================================================

print("\n" + "=" * 75)
print("FINAL COMPARISON")
print("=" * 75)

distance_difference = (
    risk_route["distance"]
    - fastest["distance"]
)

time_difference = (
    risk_route["time"]
    - fastest["time"]
)

risk_difference = (
    fastest["risk_exposure"]
    - risk_route["risk_exposure"]
)

print(
    "Risk-aware distance difference:",
    f"{distance_difference / 1000:+.3f} km"
)

print(
    "Risk-aware time difference:",
    f"{time_difference * 60:+.3f} minutes"
)

print(
    "Risk exposure reduction:",
    f"{risk_difference:+.2f}"
)

print(
    "Fastest route uses target risk edge:",
    uses_target_edge(fastest_path)
)

print(
    "Risk-aware route uses target risk edge:",
    uses_target_edge(risk_path)
)

print("\n" + "=" * 75)
print("TEST COMPLETE")
print("=" * 75)