import networkx as nx
from pyproj import Transformer

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"


def load_graph():
    print("Loading road network...")

    G = nx.read_graphml(
        GRAPH_FILE,
        node_type=int
    )

    # Convert all edge lengths from strings to floats
    converted = 0
    missing = 0

    for u, v, key, data in G.edges(keys=True, data=True):

        if "length" in data:
            try:
                data["length"] = float(data["length"])
                converted += 1
            except (TypeError, ValueError):
                data["length"] = 1.0
                missing += 1
        else:
            data["length"] = 1.0
            missing += 1

    print(f"Nodes: {len(G.nodes)}")
    print(f"Edges: {len(G.edges)}")
    print(f"CRS: {G.graph.get('crs')}")
    print(f"Converted edge lengths: {converted}")
    print(f"Missing/invalid lengths: {missing}")

    return G


def get_transformer(G):
    return Transformer.from_crs(
        "EPSG:4326",
        G.graph["crs"],
        always_xy=True
    )


def find_nearest_node(G, longitude, latitude):

    transformer = get_transformer(G)

    x, y = transformer.transform(
        longitude,
        latitude
    )

    best_node = None
    best_distance = float("inf")

    for node, data in G.nodes(data=True):

        if "x" not in data or "y" not in data:
            continue

        node_x = float(data["x"])
        node_y = float(data["y"])

        distance = (
            (node_x - x) ** 2 +
            (node_y - y) ** 2
        ) ** 0.5

        if distance < best_distance:
            best_distance = distance
            best_node = node

    return best_node, best_distance


def find_shortest_route(
    G,
    start_longitude,
    start_latitude,
    destination_longitude,
    destination_latitude
):

    print("\nFinding start node...")

    start_node, start_distance = find_nearest_node(
        G,
        start_longitude,
        start_latitude
    )

    print(f"Start node: {start_node}")
    print(f"Start distance: {start_distance:.2f} m")

    print("\nFinding destination node...")

    destination_node, destination_distance = find_nearest_node(
        G,
        destination_longitude,
        destination_latitude
    )

    print(f"Destination node: {destination_node}")
    print(f"Destination distance: {destination_distance:.2f} m")

    

    print("\nCalculating shortest route...")

    route = nx.shortest_path(
        G,
        source=start_node,
        target=destination_node,
        weight="length"
    )

    distance = nx.shortest_path_length(
        G,
        source=start_node,
        target=destination_node,
        weight="length"
    )

    return {
        "start_node": start_node,
        "destination_node": destination_node,
        "start_distance_m": start_distance,
        "destination_distance_m": destination_distance,
        "route": route,
        "distance_m": distance
    }


if __name__ == "__main__":

    G = load_graph()

    # Starting GPS location
    start_longitude = 78.4556646
    start_latitude = 17.5454557

    # Test destination
    destination_longitude = 78.5000
    destination_latitude = 17.5700

    result = find_shortest_route(
        G,
        start_longitude,
        start_latitude,
        destination_longitude,
        destination_latitude
    )

    print("\n" + "=" * 70)
    print("SHORTEST ROUTE RESULT")
    print("=" * 70)

    print("Start node:", result["start_node"])
    print("Destination node:", result["destination_node"])

    print(
        "Start snapping distance:",
        f"{result['start_distance_m']:.2f} m"
    )

    print(
        "Destination snapping distance:",
        f"{result['destination_distance_m']:.2f} m"
    )

    print(
        "Route nodes:",
        len(result["route"])
    )

    print(
        "Route distance:",
        f"{result['distance_m']:.2f} m"
    )

    print(
        "Route distance:",
        f"{result['distance_m'] / 1000:.2f} km"
    )

    print("\nFirst 10 route nodes:")

    for node in result["route"][:10]:
        print(node)

    print("\nLast 10 route nodes:")

    for node in result["route"][-10:]:
        print(node)

    print("=" * 70)