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
print("DEBUG RISK EDGE MATCHING")
print("=" * 70)

# ------------------------------------------------------------
# LOAD GRAPH
# ------------------------------------------------------------

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

print("Graph type:", type(G).__name__)
print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# ------------------------------------------------------------
# LOAD DATA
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
# FIRST BLACK SPOT
# ------------------------------------------------------------

row = df.iloc[0]

print("\n" + "-" * 70)
print("FIRST BLACK SPOT")
print("-" * 70)

print("SL number:", row["sl_no"])

print(
    "CSV road_node_u:",
    repr(row["road_node_u"]),
    "type:",
    type(row["road_node_u"])
)

print(
    "CSV road_node_v:",
    repr(row["road_node_v"]),
    "type:",
    type(row["road_node_v"])
)

print(
    "CSV road_edge_key:",
    repr(row["road_edge_key"]),
    "type:",
    type(row["road_edge_key"])
)

u = str(row["road_node_u"])
v = str(row["road_node_v"])
key = int(row["road_edge_key"])

print("\nConverted values:")

print(
    "u:",
    repr(u),
    "type:",
    type(u)
)

print(
    "v:",
    repr(v),
    "type:",
    type(v)
)

print(
    "key:",
    repr(key),
    "type:",
    type(key)
)

# ------------------------------------------------------------
# NODE CHECK
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("NODE CHECK")
print("-" * 70)

print("u exists:", u in G.nodes)
print("v exists:", v in G.nodes)

# ------------------------------------------------------------
# EDGE CHECK
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("EDGE CHECK")
print("-" * 70)

print(
    "G.has_edge(u, v):",
    G.has_edge(u, v)
)

print(
    "G.has_edge(u, v, key):",
    G.has_edge(u, v, key=key)
)

print(
    "G.has_edge(v, u):",
    G.has_edge(v, u)
)

# ------------------------------------------------------------
# SHOW ACTUAL EDGES
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("ACTUAL GRAPH EDGES")
print("-" * 70)

if G.has_edge(u, v):

    for actual_key, data in G[u][v].items():

        print(
            "u -> v key:",
            repr(actual_key),
            "type:",
            type(actual_key)
        )

        print("Data:", data)

else:

    print("No u -> v edge found.")

if G.has_edge(v, u):

    for actual_key, data in G[v][u].items():

        print(
            "v -> u key:",
            repr(actual_key),
            "type:",
            type(actual_key)
        )

        print("Data:", data)

else:

    print("No v -> u edge found.")

# ------------------------------------------------------------
# SEARCH GRAPH FOR NODE-ID MATCH
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("NODE ID SEARCH")
print("-" * 70)

matching_u = [
    node
    for node in G.nodes
    if str(node) == u
]

matching_v = [
    node
    for node in G.nodes
    if str(node) == v
]

print("Nodes matching u:", matching_u)
print("Nodes matching v:", matching_v)

# ------------------------------------------------------------
# CHECK DATA TYPES OF GRAPH NODES
# ------------------------------------------------------------

print("\n" + "-" * 70)
print("GRAPH NODE SAMPLE")
print("-" * 70)

for i, node in enumerate(G.nodes):

    print(
        repr(node),
        "type:",
        type(node)
    )

    if i >= 4:
        break

print("\n" + "=" * 70)
print("DEBUG COMPLETE")
print("=" * 70)