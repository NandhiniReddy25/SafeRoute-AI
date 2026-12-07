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

# ------------------------------------------------------------
# TEST NODES
# ------------------------------------------------------------

START_NODE = "3618938887"

RISK_U = "7655530928"
RISK_V = "3598272941"

DEST_NODE = "3618949589"

RISK_FACTOR = 3.0

print("=" * 70)
print("CONTROLLED RISK-EDGE ROUTING TEST")
print("=" * 70)

# ------------------------------------------------------------
# LOAD GRAPH
# ------------------------------------------------------------

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

# Convert lengths to floats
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
        risk_score=("predicted_risk_score", "max"),
        black_spots=("sl_no", "count")
    )
    .reset_index()
)

# ------------------------------------------------------------
# APPLY RISK WEIGHTS
# ------------------------------------------------------------

risk_edges = {}

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))
    key = int(row["road_edge_key"])

    risk = float(row["risk_score"])

    risk_edges[(u, v, key)] = risk

for u, v, key, data in G.edges(keys=True, data=True):

    risk = risk_edges.get((u, v, key), 0.0)

    data["risk_score"] = risk

    normalized_risk = risk / 100.0

    data["risk_weight"] = (
        data["length"]
        * (1 + RISK_FACTOR * normalized_risk)
    )

# ------------------------------------------------------------
# VERIFY TARGET RISK EDGE
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("TARGET RISK EDGE")
print("-" * 70)

print("Edge:", RISK_U, "->", RISK_V)

if G.has_edge(RISK_U, RISK_V):

    for key, data in G[RISK_U][RISK_V].items():

        print("Key:", key)
        print("Length:", data["length"], "m")
        print("Risk score:", data["risk_score"])
        print("Risk weight:", data["risk_weight"])

else:
    print("ERROR: Target risk edge not found.")
    raise SystemExit

# ------------------------------------------------------------
# ROUTE THROUGH RISK EDGE
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("FORCED ROUTE THROUGH RISK EDGE")
print("-" * 70)

path_to_risk = nx.shortest_path(
    G,
    START_NODE,
    RISK_U,
    weight="length"
)

path_from_risk = nx.shortest_path(
    G,
    RISK_V,
    DEST_NODE,
    weight="length"
)

forced_path = (
    path_to_risk
    + path_from_risk
)

# Remove duplicate node if necessary
clean_path = []

for node in forced_path:
    if not clean_path or node != clean_path[-1]:
        clean_path.append(node)

# ------------------------------------------------------------
# ROUTE STATISTICS
# ------------------------------------------------------------

total_distance = 0.0
risk_exposure = 0.0
risk_edge_count = 0

for u, v in zip(clean_path[:-1], clean_path[1:]):

    if not G.has_edge(u, v):
        continue

    # Select minimum-length parallel edge
    best_key = min(
        G[u][v],
        key=lambda k: G[u][v][k]["length"]
    )

    data = G[u][v][best_key]

    total_distance += data["length"]

    if data.get("risk_score", 0) > 0:

        risk_edge_count += 1

        risk_exposure += data["risk_score"]

print("Route nodes:", len(clean_path))
print("Distance:", round(total_distance / 1000, 2), "km")
print("Risk edges:", risk_edge_count)
print("Risk exposure:", round(risk_exposure, 2))

print("\nFirst 5 nodes:")

for node in clean_path[:5]:
    print(" ", node)

print("\nLast 5 nodes:")

for node in clean_path[-5:]:
    print(" ", node)

print("\n" + "=" * 70)
print("CONTROLLED TEST COMPLETE")
print("=" * 70)