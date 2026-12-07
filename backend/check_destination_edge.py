import networkx as nx
from pyproj import Transformer
from shapely.geometry import Point, LineString

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"


def load_graph():
    G = nx.read_graphml(
        GRAPH_FILE,
        node_type=int
    )

    for u, v, key, data in G.edges(keys=True, data=True):
        if "length" in data:
            try:
                data["length"] = float(data["length"])
            except (TypeError, ValueError):
                data["length"] = 1.0
        else:
            data["length"] = 1.0

    return G


def find_nearest_edge(G, longitude, latitude):

    transformer = Transformer.from_crs(
        "EPSG:4326",
        G.graph["crs"],
        always_xy=True
    )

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

        geometry_text = data.get("geometry")

        if geometry_text:
            try:
                coords = []

                text = geometry_text.replace(
                    "LINESTRING (", ""
                ).replace(")", "")

                for pair in text.split(","):
                    px, py = pair.strip().split()
                    coords.append((float(px), float(py)))

                line = LineString(coords)

            except Exception:
                continue

        else:

            u_data = G.nodes[u]
            v_data = G.nodes[v]

            if (
                "x" not in u_data
                or "y" not in u_data
                or "x" not in v_data
                or "y" not in v_data
            ):
                continue

            line = LineString([
                (
                    float(u_data["x"]),
                    float(u_data["y"])
                ),
                (
                    float(v_data["x"]),
                    float(v_data["y"])
                )
            ])

        distance = gps_point.distance(line)

        if distance < best_distance:

            best_distance = distance
            best_edge = (u, v, key)
            best_point = line.interpolate(
                line.project(gps_point)
            )

    return best_edge, best_distance, best_point


if __name__ == "__main__":

    G = load_graph()

    longitude = 78.5000
    latitude = 17.5700

    print("=" * 70)
    print("DESTINATION EDGE MATCHING")
    print("=" * 70)

    print(f"GPS location: {latitude}, {longitude}")

    edge, distance, point = find_nearest_edge(
        G,
        longitude,
        latitude
    )

    print("\nNearest road edge:")
    print(edge)

    print(
        "Distance to road:",
        f"{distance:.2f} m"
    )

    if point:
        transformer = Transformer.from_crs(
            G.graph["crs"],
            "EPSG:4326",
            always_xy=True
        )

        snapped_lon, snapped_lat = transformer.transform(
            point.x,
            point.y
        )

        print("\nSnapped GPS location:")
        print(
            f"Latitude : {snapped_lat:.7f}"
        )
        print(
            f"Longitude: {snapped_lon:.7f}"
        )

    print("=" * 70)