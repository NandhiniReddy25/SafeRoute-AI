import networkx as nx
from pyproj import Transformer

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print("=" * 70)
print("NODE COORDINATE CHECK")
print("=" * 70)

print("CRS:", G.graph.get("crs"))

# Node found previously
node_id = 3618938887

data = G.nodes[node_id]

x = float(data["x"])
y = float(data["y"])

print("\nNode:")
print(node_id)

print("\nStored UTM coordinates:")
print("X:", x)
print("Y:", y)

# Convert UTM -> GPS
transformer = Transformer.from_crs(
    G.graph["crs"],
    "EPSG:4326",
    always_xy=True
)

longitude, latitude = transformer.transform(x, y)

print("\nConverted GPS coordinates:")
print("Longitude:", longitude)
print("Latitude :", latitude)

# Original test location
test_longitude = 78.4563
test_latitude = 17.5449

print("\nOriginal test GPS:")
print("Longitude:", test_longitude)
print("Latitude :", test_latitude)

# Difference
print("\nDifference:")

print(
    "Longitude difference:",
    longitude - test_longitude
)

print(
    "Latitude difference:",
    latitude - test_latitude
)

print("=" * 70)