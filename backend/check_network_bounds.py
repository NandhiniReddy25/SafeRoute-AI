import networkx as nx
from pyproj import Transformer


GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print("=" * 70)
print("ROAD NETWORK GEOGRAPHIC BOUNDS")
print("=" * 70)

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))
print("CRS:", G.graph.get("crs"))

xs = []
ys = []

for node, data in G.nodes(data=True):

    if "x" in data and "y" in data:

        xs.append(float(data["x"]))
        ys.append(float(data["y"]))

print("\nUTM bounds:")

print("Minimum X:", min(xs))
print("Maximum X:", max(xs))
print("Minimum Y:", min(ys))
print("Maximum Y:", max(ys))

# Convert bounds back to latitude/longitude
transformer = Transformer.from_crs(
    G.graph["crs"],
    "EPSG:4326",
    always_xy=True
)

min_lon, min_lat = transformer.transform(
    min(xs),
    min(ys)
)

max_lon, max_lat = transformer.transform(
    max(xs),
    max(ys)
)

print("\nApproximate latitude/longitude bounds:")

print("Minimum longitude:", min_lon)
print("Maximum longitude:", max_lon)
print("Minimum latitude :", min_lat)
print("Maximum latitude :", max_lat)

# Test location
test_lon = 78.4563
test_lat = 17.5449

test_transformer = Transformer.from_crs(
    "EPSG:4326",
    G.graph["crs"],
    always_xy=True
)

test_x, test_y = test_transformer.transform(
    test_lon,
    test_lat
)

print("\nTest GPS location:")

print("Longitude:", test_lon)
print("Latitude :", test_lat)

print("\nTest UTM:")

print("X:", test_x)
print("Y:", test_y)

# Check whether test point is inside network bounding box
inside = (
    min(xs) <= test_x <= max(xs)
    and
    min(ys) <= test_y <= max(ys)
)

print("\nIs test location inside network bounds?:", inside)

print("=" * 70)