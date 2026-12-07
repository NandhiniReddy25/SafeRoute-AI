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

print("=" * 70)
print("RISK EDGE ROUTING DIAGNOSTIC")
print("=" * 70)

# ------------------------------------------------------------
# LOAD GRAPH
# ------------------------------------------------------------

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# Convert edge lengths from GraphML strings to floats
for u, v, key, data in G.edges(keys=True, data=True):
    if "length" in data:
        try:
            data["length"] = float(data["length"])
        except (TypeError, ValueError):
            data["length"] = 1.0
    else:
        data["length"] = 1.0
# ------------------------------------------------------------
# LOAD ACCIDENT DATA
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

# ------------------------------------------------------------
# CREATE UNIQUE RISK EDGES
# ------------------------------------------------------------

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

# ------------------------------------------------------------
# CURRENT TEST ROUTING AREA
# ------------------------------------------------------------

START_NODE = "3618938887"
DEST_NODE = "3618949589"

print("\n" + "-" * 70)
print("CURRENT TEST ROUTE")
print("-" * 70)

print("Start:", START_NODE)
print("Destination:", DEST_NODE)

# ------------------------------------------------------------
# FIND RISK EDGES NEAR START/DESTINATION
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("RISK EDGES AND DISTANCE FROM TEST NODES")
print("-" * 70)

results = []

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))

    if u not in G.nodes or v not in G.nodes:
        continue

    try:
        distance_from_start = nx.shortest_path_length(
            G,
            START_NODE,
            u,
            weight="length"
        )
    except nx.NetworkXNoPath:
        try:
            distance_from_start = nx.shortest_path_length(
                G,
                START_NODE,
                v,
                weight="length"
            )
        except nx.NetworkXNoPath:
            continue

    try:
        distance_to_destination = nx.shortest_path_length(
            G,
            v,
            DEST_NODE,
            weight="length"
        )
    except nx.NetworkXNoPath:
        try:
            distance_to_destination = nx.shortest_path_length(
                G,
                u,
                DEST_NODE,
                weight="length"
            )
        except nx.NetworkXNoPath:
            continue

    results.append(
        {
            "u": u,
            "v": v,
            "risk": float(row["risk_score"]),
            "black_spots": int(row["black_spots"]),
            "from_start_km": distance_from_start / 1000,
            "to_destination_km": distance_to_destination / 1000
        }
    )

results.sort(
    key=lambda x:
        x["from_start_km"]
        + x["to_destination_km"]
)

for i, item in enumerate(results[:10]):

    print(
        f"{i + 1}. "
        f"{item['u']} -> {item['v']} | "
        f"Risk: {item['risk']:.2f} | "
        f"Black spots: {item['black_spots']} | "
        f"From start: {item['from_start_km']:.2f} km | "
        f"To destination: {item['to_destination_km']:.2f} km"
    )

print("\n" + "=" * 70)
print("DIAGNOSTIC COMPLETE")
print("=" * 70)