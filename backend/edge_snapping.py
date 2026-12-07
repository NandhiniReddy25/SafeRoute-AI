import math
import networkx as nx
import osmnx as ox

from shapely.geometry import LineString, Point
from pyproj import Transformer


GRAPH_FILE = (
    "data/road_network/"
    "hyderabad_drive_network_expanded.graphml"
)


print("=" * 60)
print("LOADING ROAD NETWORK FOR EDGE SNAPPING")
print("=" * 60)

G = ox.load_graphml(GRAPH_FILE)

print(f"Nodes: {len(G.nodes):,}")
print(f"Edges: {len(G.edges):,}")
print(f"CRS: {G.graph.get('crs')}")


# ------------------------------------------------------------
# COORDINATE TRANSFORMERS
# ------------------------------------------------------------

GRAPH_CRS = G.graph.get("crs")

if GRAPH_CRS is None:
    raise ValueError("Graph CRS is missing.")

GPS_TO_GRAPH = Transformer.from_crs(
    "EPSG:4326",
    GRAPH_CRS,
    always_xy=True
)

GRAPH_TO_GPS = Transformer.from_crs(
    GRAPH_CRS,
    "EPSG:4326",
    always_xy=True
)


# ------------------------------------------------------------
# DISTANCE
# ------------------------------------------------------------

def haversine_distance(
    lat1,
    lon1,
    lat2,
    lon2
):
    """
    Calculate distance between two GPS points in meters.
    """

    R = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * R * math.asin(
        math.sqrt(a)
    )


# ------------------------------------------------------------
# EDGE GEOMETRY
# ------------------------------------------------------------

def get_edge_geometry(
    u,
    v,
    key,
    data
):
    """
    Return edge geometry in the graph CRS.
    """

    geometry = data.get("geometry")

    if geometry is not None:
        return geometry

    u_data = G.nodes[u]
    v_data = G.nodes[v]

    return LineString(
        [
            (
                float(u_data["x"]),
                float(u_data["y"])
            ),
            (
                float(v_data["x"]),
                float(v_data["y"])
            )
        ]
    )


# ------------------------------------------------------------
# NEAREST ROAD EDGE
# ------------------------------------------------------------

def nearest_road_edge(
    latitude,
    longitude
):
    """
    Find the nearest road edge to a GPS coordinate.

    Input:
        latitude, longitude in WGS84

    Output:
        nearest edge + exact snapped GPS coordinate
    """

    # --------------------------------------------------------
    # Convert GPS -> graph CRS
    # --------------------------------------------------------

    gps_x, gps_y = GPS_TO_GRAPH.transform(
        longitude,
        latitude
    )

    gps_point = Point(
        gps_x,
        gps_y
    )

    nearest_edge = None
    minimum_distance = float("inf")

    # --------------------------------------------------------
    # Search all edges
    # --------------------------------------------------------

    for u, v, key, data in G.edges(
        keys=True,
        data=True
    ):

        geometry = get_edge_geometry(
            u,
            v,
            key,
            data
        )

        distance = gps_point.distance(
            geometry
        )

        if distance < minimum_distance:

            minimum_distance = distance

            nearest_edge = (
                u,
                v,
                key,
                data,
                geometry
            )

    if nearest_edge is None:
        return None

    u, v, key, data, geometry = nearest_edge

    # --------------------------------------------------------
    # Find exact closest point on edge
    # --------------------------------------------------------

    snapped_point = geometry.interpolate(
        geometry.project(gps_point)
    )

    snapped_x = snapped_point.x
    snapped_y = snapped_point.y

    # --------------------------------------------------------
    # Convert graph CRS -> GPS
    # --------------------------------------------------------

    snapped_lon, snapped_lat = GRAPH_TO_GPS.transform(
        snapped_x,
        snapped_y
    )

    # --------------------------------------------------------
    # Calculate GPS distance
    # --------------------------------------------------------

    distance_m = haversine_distance(
        latitude,
        longitude,
        snapped_lat,
        snapped_lon
    )

    return {
        "source_latitude": latitude,
        "source_longitude": longitude,

        "snapped_latitude": snapped_lat,
        "snapped_longitude": snapped_lon,

        "distance_to_road_m": distance_m,

        "u": u,
        "v": v,
        "key": key,

        "road_name": data.get(
            "name",
            "Unknown"
        ),

        "highway": data.get(
            "highway",
            "Unknown"
        ),

        "road_length_m": float(
            data.get(
                "length",
                0
            )
        )
    }


# ------------------------------------------------------------
# TEST
# ------------------------------------------------------------

if __name__ == "__main__":

    test_latitude = 17.5454557
    test_longitude = 78.4556646

    print()
    print("=" * 60)
    print("EDGE SNAPPING TEST")
    print("=" * 60)

    print()
    print(
        f"Input GPS        : "
        f"{test_latitude}, "
        f"{test_longitude}"
    )

    graph_x, graph_y = GPS_TO_GRAPH.transform(
        test_longitude,
        test_latitude
    )

    print(
        f"Graph coordinate : "
        f"{graph_x:.2f}, "
        f"{graph_y:.2f}"
    )

    result = nearest_road_edge(
        test_latitude,
        test_longitude
    )

    if result is None:

        print()
        print("No road edge found.")

    else:

        print()
        print(
            f"Snapped GPS      : "
            f"{result['snapped_latitude']:.7f}, "
            f"{result['snapped_longitude']:.7f}"
        )

        print(
            f"Distance to road : "
            f"{result['distance_to_road_m']:.2f} m"
        )

        print(
            f"Road edge        : "
            f"{result['u']} -> "
            f"{result['v']}"
        )

        print(
            f"Edge key         : "
            f"{result['key']}"
        )

        print(
            f"Road name        : "
            f"{result['road_name']}"
        )

        print(
            f"Highway type     : "
            f"{result['highway']}"
        )

        print(
            f"Road length      : "
            f"{result['road_length_m']:.2f} m"
        )

        print()
        print(
            "EDGE SNAPPING TEST COMPLETE"
        )