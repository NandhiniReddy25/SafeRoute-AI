"""
SafeRoute AI
Exact Point-to-Point Router

Uses the actual road edge on which the user selected
the start/destination and respects one-way directions.
"""

import math
import networkx as nx
from shapely.geometry import LineString


# ============================================================
# CONSTANTS
# ============================================================

RISK_FACTOR = 3.0

DEFAULT_SPEEDS = {
    "motorway": 80,
    "motorway_link": 60,
    "trunk": 60,
    "trunk_link": 50,
    "primary": 50,
    "primary_link": 40,
    "secondary": 40,
    "secondary_link": 35,
    "tertiary": 35,
    "tertiary_link": 30,
    "residential": 25,
    "living_street": 15,
    "unclassified": 25,
    "service": 15,
    "road": 25
}


# ============================================================
# HELPERS
# ============================================================

def safe_float(value, default=0.0):

    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_speed(value, default=25.0):

    if value is None:
        return default

    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).lower().strip()

    for token in ["km/h", "kph", "mph"]:
        text = text.replace(token, "")

    try:
        return float(text.strip())
    except ValueError:
        return default


def haversine_m(lat1, lon1, lat2, lon2):

    R = 6371000.0

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)

    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1)
        * math.cos(p2)
        * math.sin(dl / 2) ** 2
    )

    return (
        2
        * R
        * math.atan2(
            math.sqrt(a),
            math.sqrt(1 - a)
        )
    )


# ============================================================
# EDGE GEOMETRY
# ============================================================

def get_edge_geometry(
    graph,
    u,
    v,
    data
):

    geometry = data.get("geometry")

    if geometry is not None:
        return geometry

    ux = safe_float(
        graph.nodes[u].get("x")
    )

    uy = safe_float(
        graph.nodes[u].get("y")
    )

    vx = safe_float(
        graph.nodes[v].get("x")
    )

    vy = safe_float(
        graph.nodes[v].get("y")
    )

    return LineString([
        (ux, uy),
        (vx, vy)
    ])


# ============================================================
# BEST PARALLEL EDGE
# ============================================================

def get_best_parallel_edge(
    graph,
    u,
    v,
    weight="length"
):

    if not graph.has_edge(u, v):
        return None

    edges = graph.get_edge_data(u, v)

    if not edges:
        return None

    # MultiDiGraph
    if graph.is_multigraph():

        best_key = None
        best_data = None
        best_value = float("inf")

        for key, data in edges.items():

            value = safe_float(
                data.get(weight),
                float("inf")
            )

            if value < best_value:

                best_value = value
                best_key = key
                best_data = data

        if best_data is None:
            return None

        return best_key, best_data

    # DiGraph
    return 0, edges


# ============================================================
# GET EDGE WEIGHT SAFELY
# ============================================================

def get_edge_weight(
    data,
    weight
):

    # Normal routing fields
    if weight in data:

        return safe_float(
            data[weight],
            0.0
        )

    # Some graph versions may use distance_weight
    if weight == "length":

        return safe_float(
            data.get("length"),
            0.0
        )

    if weight == "travel_time":

        return safe_float(
            data.get("travel_time"),
            0.0
        )

    if weight == "risk_weight":

        return safe_float(
            data.get("risk_weight"),
            0.0
        )

    if weight == "distance_weight":

        return safe_float(
            data.get("distance_weight"),
            data.get("length", 0.0)
        )

    return 0.0


# ============================================================
# CREATE PARTIAL EDGE
# ============================================================

def create_partial_edge_data(
    original_data,
    fraction,
    weight
):

    data = dict(original_data)

    fraction = max(
        0.0,
        min(
            1.0,
            float(fraction)
        )
    )

    original_length = safe_float(
        original_data.get("length"),
        0.0
    )

    # ----------------------------------------
    # Physical distance
    # ----------------------------------------

    data["length"] = (
        original_length * fraction
    )

    # ----------------------------------------
    # Travel time
    # ----------------------------------------

    original_time = safe_float(
        original_data.get("travel_time"),
        0.0
    )

    data["travel_time"] = (
        original_time * fraction
    )

    # ----------------------------------------
    # Risk
    # ----------------------------------------

    original_risk = safe_float(
        original_data.get(
            "accident_risk_score",
            original_data.get(
                "risk_score",
                0.0
            )
        ),
        0.0
    )

    data["accident_risk_score"] = (
        original_risk * fraction
    )

    # ----------------------------------------
    # Distance weight
    # ----------------------------------------

    data["distance_weight"] = (
        original_length * fraction
    )

    # ----------------------------------------
    # Risk weight
    # ----------------------------------------

    original_risk_weight = safe_float(
        original_data.get(
            "risk_weight",
            0.0
        ),
        0.0
    )

    data["risk_weight"] = (
        original_risk_weight * fraction
    )

    return data


# ============================================================
# EXACT ROUTE
# ============================================================

def exact_route(
    graph,
    source_snap,
    destination_snap,
    weight="length"
):

    SOURCE = "__EXACT_SOURCE__"
    TARGET = "__EXACT_TARGET__"

    # ========================================================
    # VALIDATE
    # ========================================================

    if source_snap is None:

        raise RuntimeError(
            "Source road could not be identified."
        )

    if destination_snap is None:

        raise RuntimeError(
            "Destination road could not be identified."
        )

    su = int(source_snap["u"])
    sv = int(source_snap["v"])

    du = int(destination_snap["u"])
    dv = int(destination_snap["v"])

    sf = max(
        0.0,
        min(
            1.0,
            safe_float(
                source_snap.get(
                    "fraction",
                    0.0
                )
            )
        )
    )

    df = max(
        0.0,
        min(
            1.0,
            safe_float(
                destination_snap.get(
                    "fraction",
                    0.0
                )
            )
        )
    )

    source_data = dict(
        source_snap["edge_data"]
    )

    destination_data = dict(
        destination_snap["edge_data"]
    )

    source_length = safe_float(
        source_data.get("length"),
        source_snap.get(
            "distance_m",
            0.0
        )
    )

    destination_length = safe_float(
        destination_data.get("length"),
        destination_snap.get(
            "distance_m",
            0.0
        )
    )

    # ========================================================
    # SAME DIRECTED EDGE
    # ========================================================

    if (
        su == du
        and sv == dv
    ):

        # Direction is u -> v.
        # Therefore destination must be ahead of source.

        if df >= sf:

            fraction = df - sf

            direct_data = dict(
                source_data
            )

            direct_data["length"] = (
                source_length * fraction
            )

            direct_data["travel_time"] = (
                safe_float(
                    source_data.get(
                        "travel_time"
                    ),
                    0.0
                )
                * fraction
            )

            direct_data["risk_weight"] = (
                safe_float(
                    source_data.get(
                        "risk_weight"
                    ),
                    0.0
                )
                * fraction
            )

            direct_data[
                "accident_risk_score"
            ] = (
                safe_float(
                    source_data.get(
                        "accident_risk_score",
                        source_data.get(
                            "risk_score",
                            0.0
                        )
                    ),
                    0.0
                )
                * fraction
            )

            direct_weight = get_edge_weight(
                direct_data,
                weight
            )

            return {
                "path": [],

                "partial_source": 0.0,

                "partial_destination": 0.0,

                "graph_distance_m":
                    direct_data["length"],

                "total_weight":
                    direct_weight,

                "direct_same_edge": True,

                "direct_distance_m":
                    direct_data["length"]
            }

    # ========================================================
    # COPY GRAPH
    # ========================================================

    H = graph.copy()

    if SOURCE in H:
        H.remove_node(SOURCE)

    if TARGET in H:
        H.remove_node(TARGET)

    # ========================================================
    # SOURCE VIRTUAL EDGE
    # ========================================================

    # User is on u -> v.
    #
    # From the selected point, the only legal forward
    # direction is toward v.

    source_remaining_fraction = (
        1.0 - sf
    )

    source_remaining_distance = (
        source_length
        * source_remaining_fraction
    )

    source_partial_data = (
        create_partial_edge_data(
            source_data,
            source_remaining_fraction,
            weight
        )
    )

    H.add_edge(
        SOURCE,
        sv,
        **source_partial_data
    )

    # ========================================================
    # DESTINATION VIRTUAL EDGE
    # ========================================================

    # Destination is on u -> v.
    #
    # To reach the destination while respecting direction,
    # the route must come from u.

    destination_fraction = df

    destination_partial_distance = (
        destination_length
        * destination_fraction
    )

    destination_partial_data = (
        create_partial_edge_data(
            destination_data,
            destination_fraction,
            weight
        )
    )

    H.add_edge(
        du,
        TARGET,
        **destination_partial_data
    )

    # ========================================================
    # FIND PATH
    # ========================================================

    try:

        path = nx.shortest_path(
            H,
            SOURCE,
            TARGET,
            weight=weight
        )

    except nx.NetworkXNoPath:

        raise RuntimeError(
            "No exact point-to-point route found."
        )

    # ========================================================
    # REMOVE VIRTUAL NODES
    # ========================================================

    clean_path = [
        node
        for node in path
        if node not in (
            SOURCE,
            TARGET
        )
    ]

    # ========================================================
    # CALCULATE ACTUAL VALUES
    # ========================================================

    total_weight = 0.0
    graph_distance_m = 0.0

    for a, b in zip(
        path[:-1],
        path[1:]
    ):

        if not H.has_edge(a, b):
            continue

        edge_collection = (
            H.get_edge_data(a, b)
        )

        if not edge_collection:
            continue

        # MultiDiGraph
        if H.is_multigraph():

            best_data = None
            best_value = float("inf")

            for key, data in edge_collection.items():

                value = get_edge_weight(
                    data,
                    weight
                )

                if value < best_value:

                    best_value = value
                    best_data = data

            if best_data is None:
                continue

            data = best_data

        else:

            data = edge_collection

        graph_distance_m += safe_float(
            data.get("length"),
            0.0
        )

        total_weight += get_edge_weight(
            data,
            weight
        )

    # ========================================================
    # RETURN
    # ========================================================

    return {
        "path": clean_path,

        "partial_source":
            source_remaining_distance,

        "partial_destination":
            destination_partial_distance,

        "graph_distance_m":
            graph_distance_m,

        "total_weight":
            total_weight,

        "direct_same_edge":
            False,

        "direct_distance_m":
            0.0
    }