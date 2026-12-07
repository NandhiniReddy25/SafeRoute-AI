import os
import osmnx as ox
import matplotlib.pyplot as plt


# ============================================================
# CONFIGURATION
# ============================================================

GRAPH_FILE = "data/road_network/hyderabad_drive_network.graphml"

OUTPUT_DIR = "data/road_network"
IMAGE_FILE = os.path.join(
    OUTPUT_DIR,
    "hyderabad_road_network.png"
)


# ============================================================
# LOAD ROAD NETWORK
# ============================================================

print("=" * 70)
print("HYDERABAD ROAD NETWORK CHECK")
print("=" * 70)

print("\nLoading road network...")

graph = ox.io.load_graphml(GRAPH_FILE)

print("Road network loaded successfully!")

print("\nNodes:", len(graph.nodes))
print("Edges:", len(graph.edges))


# ============================================================
# PLOT NETWORK
# ============================================================

print("\nGenerating road network visualization...")

fig, ax = ox.plot_graph(
    graph,
    node_size=0,
    edge_color="black",
    edge_linewidth=0.3,
    bgcolor="white",
    show=False,
    close=False
)

plt.savefig(
    IMAGE_FILE,
    dpi=200,
    bbox_inches="tight"
)

plt.close()


# ============================================================
# COMPLETED
# ============================================================

print("\n" + "=" * 70)
print("ROAD NETWORK VISUALIZATION COMPLETED")
print("=" * 70)

print("\nImage saved:")
print(IMAGE_FILE)

print("\nSTEP 2 COMPLETED")
print("=" * 70)