import networkx as nx
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import Point, LineString

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

# Test locations
START_LAT = 17.5454557
START_LON = 78.4556646

DEST_LAT = 17.5700
DEST_LON = 78.5000


print("=" * 70)
print("ROAD EDGE SNAPPING TEST")
print("=" * 70)

print("\nLoading road network...")

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print(f"Nodes: {G.number_of_nodes()}")
print(f"Edges: {G.number_of_edges()}")

# Convert edge lengths from strings to floats
for u, v, key, data in G.edges(keys=True, data=True):
    if "length" in data:
        try:
            data["length"] = float(data["length"])
        except (TypeError, ValueError):
            data["length"] = 1.0
    else:
        data["length"] = 1.0


# Coordinate conversion
transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32644",
    always_xy=True
)


def get_node_point(node):
    """Return node coordinates as a Shapely Point."""
    data = G.nodes[node]

    x = float(data["x"])
    y = float(data["y"])

    return Point(x, y)


def get_edge_geometry(u, v, key, data):
    """Return the geometry of an edge."""

    geometry = data.get("geometry")

    if geometry:
        try:
            return wkt.loads(geometry)
        except Exception:
            pass

    # Fallback: create a straight line between nodes
    p1 = get_node_point(u)
    p2 = get_node_point(v)

    return LineString([
        (p1.x, p1.y),
        (p2.x, p2.y)
    ])


def find_nearest_edge(latitude, longitude):
    """Find the nearest road edge to a GPS location."""

    x, y = transformer.transform(longitude, latitude)

    gps_point = Point(x, y)

    nearest_edge = None
    nearest_distance = float("inf")
    nearest_point = None

    for u, v, key, data in G.edges(keys=True, data=True):

        geometry = get_edge_geometry(u, v, key, data)

        distance = gps_point.distance(geometry)

        if distance < nearest_distance:

            nearest_distance = distance
            nearest_edge = (u, v, key)
            nearest_point = geometry.interpolate(
                geometry.project(gps_point)
            )

    return {
        "edge": nearest_edge,
        "distance": nearest_distance,
        "snapped_point": nearest_point,
        "gps_point": gps_point
    }


# ----------------------------------------------------------
# START LOCATION
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("START LOCATION")
print("-" * 70)

start_result = find_nearest_edge(
    START_LAT,
    START_LON
)

u, v, key = start_result["edge"]
data = G.get_edge_data(u, v, key)

print(f"GPS latitude : {START_LAT}")
print(f"GPS longitude: {START_LON}")

print(f"\nNearest edge:")
print(f"  From: {u}")
print(f"  To  : {v}")
print(f"  Key : {key}")

print(f"\nRoad type: {data.get('highway', 'Unknown')}")
print(f"Road name: {data.get('name', 'Unknown')}")
print(f"Edge length: {data.get('length', 'Unknown')} m")

print(f"\nDistance from GPS to road: "
      f"{start_result['distance']:.2f} m")

print(
    f"Snapped UTM: "
    f"{start_result['snapped_point'].x:.2f}, "
    f"{start_result['snapped_point'].y:.2f}"
)


# ----------------------------------------------------------
# DESTINATION LOCATION
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("DESTINATION LOCATION")
print("-" * 70)

destination_result = find_nearest_edge(
    DEST_LAT,
    DEST_LON
)

u, v, key = destination_result["edge"]
data = G.get_edge_data(u, v, key)

print(f"GPS latitude : {DEST_LAT}")
print(f"GPS longitude: {DEST_LON}")

print(f"\nNearest edge:")
print(f"  From: {u}")
print(f"  To  : {v}")
print(f"  Key : {key}")

print(f"\nRoad type: {data.get('highway', 'Unknown')}")
print(f"Road name: {data.get('name', 'Unknown')}")
print(f"Edge length: {data.get('length', 'Unknown')} m")

print(f"\nDistance from GPS to road: "
      f"{destination_result['distance']:.2f} m")

print(
    f"Snapped UTM: "
    f"{destination_result['snapped_point'].x:.2f}, "
    f"{destination_result['snapped_point'].y:.2f}"
)


print("\n" + "=" * 70)
print("EDGE SNAPPING TEST COMPLETE")
print("=" * 70)