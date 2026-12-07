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

print("=" * 70)
print("RISK EDGE CONNECTION CHECK")
print("=" * 70)

# Load graph
print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

print("Graph type:", type(G).__name__)
print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# Load matches
df = pd.read_csv(MATCHES_FILE)

# Pick the first black spot
row = df.iloc[0]

u = str(row["road_node_u"])
v = str(row["road_node_v"])
key_value = row["road_edge_key"]

print("\n" + "-" * 70)
print("CSV EDGE")
print("-" * 70)

print("SL number:", row["sl_no"])
print("Road name:", row["road_name"])
print("Highway:", row["highway_type"])

print("u:", u, "type:", type(u))
print("v:", v, "type:", type(v))
print(
    "key from CSV:",
    key_value,
    "type:",
    type(key_value)
)

print("\n" + "-" * 70)
print("NODE CHECK")
print("-" * 70)

print(
    "u exists:",
    G.has_node(u)
)

print(
    "v exists:",
    G.has_node(v)
)

# If nodes don't exist, show possible matching IDs
if not G.has_node(u):

    print("\nFirst 10 graph node IDs:")

    for node in list(G.nodes)[:10]:
        print(
            repr(node),
            type(node)
        )

# Check edge without key
print("\n" + "-" * 70)
print("EDGE CHECK WITHOUT KEY")
print("-" * 70)

print(
    "G.has_edge(u, v):",
    G.has_edge(u, v)
)

print(
    "G.has_edge(v, u):",
    G.has_edge(v, u)
)

# Show all edges between these nodes
if G.has_edge(u, v):

    print("\nEdges from u -> v:")

    for k, data in G[u][v].items():

        print(
            "key:",
            repr(k),
            "type:",
            type(k)
        )

        print(
            "data:",
            data
        )

if G.has_edge(v, u):

    print("\nEdges from v -> u:")

    for k, data in G[v][u].items():

        print(
            "key:",
            repr(k),
            "type:",
            type(k)
        )

        print(
            "data:",
            data
        )

# Check using the CSV key as string
csv_key_string = str(key_value)

print("\n" + "-" * 70)
print("KEY CHECK")
print("-" * 70)

print(
    "CSV key as string:",
    repr(csv_key_string)
)

try:

    print(
        "G.has_edge(u, v, string key):",
        G.has_edge(
            u,
            v,
            csv_key_string
        )
    )

except Exception as e:

    print(
        "String key check error:",
        e
    )

# Check using integer key
try:

    csv_key_int = int(float(key_value))

    print(
        "CSV key as integer:",
        repr(csv_key_int)
    )

    print(
        "G.has_edge(u, v, integer key):",
        G.has_edge(
            u,
            v,
            csv_key_int
        )
    )

except Exception as e:

    print(
        "Integer key check error:",
        e
    )

print("\n" + "=" * 70)
print("CHECK COMPLETE")
print("=" * 70)