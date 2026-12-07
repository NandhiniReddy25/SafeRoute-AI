import networkx as nx
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import Point, LineString

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

START_LAT = 17.5454557
START_LON = 78.4556646

DEST_LAT = 17.5700
DEST_LON = 78.5000


print("=" * 70)
print("EDGE-BASED ROUTING TEST")
print("=" * 70)

print("\nLoading road network...")

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print(f"Nodes: {G.number_of_nodes()}")
print(f"Edges: {G.number_of_edges()}")

# Convert edge lengths to numbers
for u, v, key, data in G.edges(keys=True, data=True):
    try:
        data["length"] = float(data.get("length", 1.0))
    except (TypeError, ValueError):
        data["length"] = 1.0


transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32644",
    always_xy=True
)


def node_point(node):
    data = G.nodes[node]

    return Point(
        float(data["x"]),
        float(data["y"])
    )


def edge_geometry(u, v, key, data):

    geometry = data.get("geometry")

    if geometry:
        try:
            return wkt.loads(geometry)
        except Exception:
            pass

    return LineString([
        (node_point(u).x, node_point(u).y),
        (node_point(v).x, node_point(v).y)
    ])


def nearest_edge(latitude, longitude):

    x, y = transformer.transform(
        longitude,
        latitude
    )

    gps_point = Point(x, y)

    best_edge = None
    best_distance = float("inf")
    best_point = None

    for u, v, key, data in G.edges(
        keys=True,
        data=True
    ):

        geometry = edge_geometry(
            u,
            v,
            key,
            data
        )

        distance = gps_point.distance(
            geometry
        )

        if distance < best_distance:

            best_distance = distance
            best_edge = (u, v, key)
            best_point = geometry.interpolate(
                geometry.project(gps_point)
            )

    return {
        "edge": best_edge,
        "distance": best_distance,
        "point": best_point
    }


# ----------------------------------------------------------
# FIND START EDGE
# ----------------------------------------------------------

print("\nFinding start road...")

start = nearest_edge(
    START_LAT,
    START_LON
)

start_u, start_v, start_key = start["edge"]

print(f"Start edge:")
print(f"  {start_u} -> {start_v}")
print(f"Distance to road: {start['distance']:.2f} m")


# ----------------------------------------------------------
# FIND DESTINATION EDGE
# ----------------------------------------------------------

print("\nFinding destination road...")

destination = nearest_edge(
    DEST_LAT,
    DEST_LON
)

dest_u, dest_v, dest_key = destination["edge"]

print(f"Destination edge:")
print(f"  {dest_u} -> {dest_v}")
print(f"Distance to road: {destination['distance']:.2f} m")


# ----------------------------------------------------------
# ROUTING
# ----------------------------------------------------------

print("\nCalculating route...")

# We test both possible endpoints of the destination edge.
# This helps determine which endpoint produces the shorter route.

candidates = []

for destination_node in [dest_u, dest_v]:

    try:

        route = nx.shortest_path(
            G,
            source=start_u,
            target=destination_node,
            weight="length"
        )

        distance = nx.path_weight(
            G,
            route,
            weight="length"
        )

        candidates.append(
            (
                distance,
                destination_node,
                route
            )
        )

    except nx.NetworkXNoPath:

        print(
            f"No route to destination node "
            f"{destination_node}"
        )


if not candidates:

    print("\nERROR: No route found.")
    raise SystemExit


# Select shortest candidate

candidates.sort(
    key=lambda x: x[0]
)

distance, destination_node, route = candidates[0]


# ----------------------------------------------------------
# RESULT
# ----------------------------------------------------------

print("\n" + "=" * 70)
print("EDGE-BASED ROUTE RESULT")
print("=" * 70)

print(f"Start edge:")
print(f"  {start_u} -> {start_v}")

print(f"\nDestination edge:")
print(f"  {dest_u} -> {dest_v}")

print(f"\nSelected destination endpoint:")
print(f"  {destination_node}")

print(f"\nRoute nodes: {len(route)}")

print(f"Route distance: {distance:.2f} m")

print(f"Route distance: {distance / 1000:.2f} km")

print("\nFirst 5 route nodes:")

for node in route[:5]:
    print(f"  {node}")

print("\nLast 5 route nodes:")

for node in route[-5:]:
    print(f"  {node}")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)