import networkx as nx
from pyproj import Transformer
from shapely.geometry import Point, LineString


GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print("=" * 70)
print("ROAD NETWORK CHECK")
print("=" * 70)

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))
print("CRS:", G.graph.get("crs"))

# Test GPS location
longitude = 78.4563
latitude = 17.5449

transformer = Transformer.from_crs(
    "EPSG:4326",
    G.graph["crs"],
    always_xy=True
)

target_x, target_y = transformer.transform(
    longitude,
    latitude
)

target = Point(target_x, target_y)

print("\nGPS:")
print("Latitude :", latitude)
print("Longitude:", longitude)

print("\nUTM:")
print("X:", target_x)
print("Y:", target_y)

# Find nearest edges
results = []

for u, v, key, data in G.edges(keys=True, data=True):

    if "x" not in G.nodes[u] or "y" not in G.nodes[u]:
        continue

    if "x" not in G.nodes[v] or "y" not in G.nodes[v]:
        continue

    x1 = float(G.nodes[u]["x"])
    y1 = float(G.nodes[u]["y"])

    x2 = float(G.nodes[v]["x"])
    y2 = float(G.nodes[v]["y"])

    line = LineString([
        (x1, y1),
        (x2, y2)
    ])

    distance = target.distance(line)

    results.append(
        (
            distance,
            u,
            v,
            key,
            data.get("name", "Unknown"),
            data.get("highway", "Unknown"),
            data.get("length", "Unknown")
        )
    )

results.sort(key=lambda x: x[0])

print("\n" + "=" * 70)
print("10 NEAREST ROAD EDGES")
print("=" * 70)

for i, result in enumerate(results[:10], 1):

    distance, u, v, key, name, highway, length = result

    print(f"\n{i}. Distance: {distance:.2f} m")
    print(f"   Edge: {u} -> {v}")
    print(f"   Name: {name}")
    print(f"   Type: {highway}")
    print(f"   Length: {length}")

print("\n" + "=" * 70)