import networkx as nx
from pyproj import Transformer
from shapely.geometry import Point, LineString


GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"


def load_graph():
    print("Loading road network...")

    G = nx.read_graphml(
        GRAPH_FILE,
        node_type=int
    )

    print(f"Nodes: {len(G.nodes)}")
    print(f"Edges: {len(G.edges)}")
    print(f"CRS: {G.graph.get('crs')}")

    return G


def get_transformer(G):
    return Transformer.from_crs(
        "EPSG:4326",
        G.graph["crs"],
        always_xy=True
    )


def find_nearest_edge(G, lon, lat):
    """
    Find the road edge closest to the given GPS coordinate.
    """

    transformer = get_transformer(G)

    # Convert GPS coordinates (longitude, latitude)
    # into the road network CRS.
    x, y = transformer.transform(lon, lat)

    target_point = Point(x, y)

    best_edge = None
    best_distance = float("inf")
    best_point = None

    for u, v, key, data in G.edges(
        keys=True,
        data=True
    ):

        # Get coordinates of both nodes
        if u not in G.nodes or v not in G.nodes:
            continue

        if "x" not in G.nodes[u] or "y" not in G.nodes[u]:
            continue

        if "x" not in G.nodes[v] or "y" not in G.nodes[v]:
            continue

        x1 = float(G.nodes[u]["x"])
        y1 = float(G.nodes[u]["y"])

        x2 = float(G.nodes[v]["x"])
        y2 = float(G.nodes[v]["y"])

        # Create a road line between the two nodes
        road_line = LineString([
            (x1, y1),
            (x2, y2)
        ])

        distance = target_point.distance(road_line)

        if distance < best_distance:
            best_distance = distance
            best_edge = (u, v, key, data)
            best_point = road_line.interpolate(
                road_line.project(target_point)
            )

    if best_edge is None:
        return None

    u, v, key, data = best_edge

    return {
        "input_lon": lon,
        "input_lat": lat,

        "x": x,
        "y": y,

        "edge": (u, v, key),

        "road_name": data.get("name", "Unknown"),

        "distance_to_road_m": best_distance,

        "matched_x": best_point.x,
        "matched_y": best_point.y
    }


if __name__ == "__main__":

    G = load_graph()

    # Your test location
    longitude = 78.4556646
    latitude = 17.5454557

    print("\nFinding nearest road...")
    print(f"GPS: {latitude}, {longitude}")

    result = find_nearest_edge(
        G,
        longitude,
        latitude
    )

    if result is None:

        print("\nNo road found.")

    else:

        print("\n" + "=" * 60)
        print("MAP MATCHING RESULT")
        print("=" * 60)

        print(
            f"GPS location      : "
            f"{result['input_lat']}, "
            f"{result['input_lon']}"
        )

        print(
            f"Nearest road      : "
            f"{result['road_name']}"
        )

        print(
            f"Distance to road  : "
            f"{result['distance_to_road_m']:.2f} m"
        )

        print(
            f"Matched edge      : "
            f"{result['edge']}"
        )

        print(
            f"Matched UTM       : "
            f"{result['matched_x']:.2f}, "
            f"{result['matched_y']:.2f}"
        )

        print("=" * 60)