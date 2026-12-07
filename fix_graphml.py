import networkx as nx
import os

INPUT_FILE = "data/road_network/hyderabad_risk_network.graphml"
OUTPUT_FILE = "data/road_network/hyderabad_risk_network_fixed.graphml"

print("=" * 70)
print("FIXING RISK-AWARE GRAPHML")
print("=" * 70)

print("\nLoading GraphML with NetworkX...")

G = nx.read_graphml(INPUT_FILE)

print("Graph loaded successfully!")
print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# ---------------------------------------------------------
# Fix problematic edge attributes
# ---------------------------------------------------------

print("\nChecking edge attributes...")

numeric_attributes = [
    "accident_risk_score",
    "accident_count",
    "fatality_count",
    "risk_numeric",
    "distance_weight",
    "risk_weight"
]

for u, v, k, data in G.edges(keys=True, data=True):

    for attr in numeric_attributes:

        if attr in data:

            try:
                data[attr] = float(data[attr])
            except (ValueError, TypeError):
                data[attr] = 0.0

    # Ensure categorical attributes are strings
    if "accident_risk_level" in data:
        data["accident_risk_level"] = str(
            data["accident_risk_level"]
        )

    if "name" in data and data["name"] is not None:
        data["name"] = str(data["name"])

    if "highway" in data and data["highway"] is not None:
        data["highway"] = str(data["highway"])

# ---------------------------------------------------------
# Save fixed GraphML
# ---------------------------------------------------------

print("\nSaving fixed GraphML...")

nx.write_graphml(
    G,
    OUTPUT_FILE,
    encoding="utf-8"
)

print("\nSUCCESS!")
print("Fixed network saved to:")
print(OUTPUT_FILE)

print("\nNodes:", len(G.nodes))
print("Edges:", len(G.edges))

print("\n" + "=" * 70)
print("GRAPHML FIX COMPLETED")
print("=" * 70)