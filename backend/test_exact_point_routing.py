import math
import networkx as nx
import pandas as pd

from pyproj import Transformer
from shapely.geometry import LineString, Point


# ============================================================
# CONFIGURATION
# ============================================================

GRAPH_FILE = (
    "data/road_network/"
    "hyderabad_drive_network_expanded.graphml"
)

MATCHES_FILE = (
    "data/processed/"
    "accident_road_matches.csv"
)

PREDICTIONS_FILE = (
    "data/processed/"
    "accident_risk_predictions.csv"
)

RISK_FACTOR = 3.0

START_LAT = 17.5454557
START_LON = 78.4556646

DEST_LAT = 17.5682210
DEST_LON = 78.4998815


# ============================================================
# LOAD GRAPH
# ============================================================

print("=" * 70)
print("EXACT POINT-TO-POINT ROUTING TEST")
print("=" * 70)

print()
print("Loading road network...")

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

ROUTING_GRAPH = G

# Convert GraphML edge attributes to numeric values
for u, v, k, data in ROUTING_GRAPH.edges(
    keys=True,
    data=True
):

    if "length" in data:

        data["length"] = float(
            data["length"]
        )

print(
    f"Nodes: {len(G.nodes):,}"
)

print(
    f"Edges: {len(G.edges):,}"
)

GRAPH_CRS = G.graph.get(
    "crs",
    "EPSG:32644"
)

print(
    f"CRS: {GRAPH_CRS}"
)


# ============================================================
# COORDINATE TRANSFORMERS
# ============================================================

WGS84_TO_GRAPH = Transformer.from_crs(
    "EPSG:4326",
    GRAPH_CRS,
    always_xy=True
)

GRAPH_TO_WGS84 = Transformer.from_crs(
    GRAPH_CRS,
    "EPSG:4326",
    always_xy=True
)


# ============================================================
# HELPERS
# ============================================================

def safe_float(
    value,
    default=0.0
):

    try:

        if isinstance(
            value,
            list
        ):

            if not value:

                return default

            value = value[0]

        return float(value)

    except (
        TypeError,
        ValueError
    ):

        return default


def haversine_m(
    lat1,
    lon1,
    lat2,
    lon2
):

    R = 6371000.0

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)

    dlat = math.radians(
        lat2 - lat1
    )

    dlon = math.radians(
        lon2 - lon1
    )

    a = (
        math.sin(dlat / 2) ** 2
        +
        math.cos(p1)
        *
        math.cos(p2)
        *
        math.sin(dlon / 2) ** 2
    )

    return (
        2
        *
        R
        *
        math.atan2(
            math.sqrt(a),
            math.sqrt(1 - a)
        )
    )


# ============================================================
# TRAVEL SPEED / TIME CONFIGURATION
# ============================================================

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

    "unclassified": 25
}


def parse_speed(value):

    if value is None:

        return None

    if isinstance(
        value,
        list
    ):

        if not value:

            return None

        value = value[0]

    text = str(
        value
    ).strip().lower()

    if not text:

        return None

    # --------------------------------------------------------
    # Simple numeric value
    # --------------------------------------------------------

    try:

        return float(text)

    except ValueError:

        pass

    # --------------------------------------------------------
    # Values such as:
    # 60 km/h
    # 60 kph
    # --------------------------------------------------------

    cleaned = (
        text
        .replace(
            "km/h",
            ""
        )
        .replace(
            "kph",
            ""
        )
        .strip()
    )

    try:

        return float(cleaned)

    except ValueError:

        pass

    # --------------------------------------------------------
    # Values such as:
    # 40 mph
    # --------------------------------------------------------

    if "mph" in text:

        try:

            mph = float(
                text
                .replace(
                    "mph",
                    ""
                )
                .strip()
            )

            return mph * 1.60934

        except ValueError:

            return None

    return None


# ============================================================
# PREPARE TRAVEL TIME AND RISK WEIGHTS
# ============================================================

print()
print("=" * 70)
print("PREPARING TRAVEL TIME AND RISK DATA")
print("=" * 70)


# ------------------------------------------------------------
# Prepare every graph edge
# ------------------------------------------------------------

for u, v, key, data in ROUTING_GRAPH.edges(
    keys=True,
    data=True
):

    length = safe_float(
        data.get(
            "length",
            1.0
        ),
        1.0
    )

    data["length"] = length

    highway = str(
        data.get(
            "highway",
            "unclassified"
        )
    )

    # --------------------------------------------------------
    # Normalize highway type if stored like:
    # ['primary', 'secondary']
    # --------------------------------------------------------

    if highway.startswith("["):

        highway = (
            highway
            .strip("[]")
            .replace(
                "'",
                ""
            )
            .replace(
                '"',
                ""
            )
            .split(",")[0]
            .strip()
        )

    # --------------------------------------------------------
    # Determine speed
    # --------------------------------------------------------

    speed = parse_speed(
        data.get(
            "maxspeed"
        )
    )

    if speed is None:

        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )

    speed = max(
        5,
        min(
            speed,
            130
        )
    )

    # --------------------------------------------------------
    # Travel time in minutes
    # --------------------------------------------------------

    data["travel_time"] = (
        length
        / 1000
        / speed
        * 60
    )

    # --------------------------------------------------------
    # Initially every road has zero risk
    # --------------------------------------------------------

    data["risk_score"] = 0.0

    # --------------------------------------------------------
    # Initially risk-aware cost equals travel time
    # --------------------------------------------------------

    data["risk_weight"] = (
        data["travel_time"]
    )


# ============================================================
# LOAD EXISTING ACCIDENT-RISK DATA
# ============================================================

print()
print(
    "Loading accident-risk data..."
)

matches = pd.read_csv(
    MATCHES_FILE
)

predictions = pd.read_csv(
    PREDICTIONS_FILE
)

print(
    f"Accident-road matches: "
    f"{len(matches)}"
)

print(
    f"Risk predictions: "
    f"{len(predictions)}"
)


# ============================================================
# COMBINE EXISTING RISK INFORMATION
# ============================================================

risk_data = matches.merge(
    predictions[
        [
            "sl_no",
            "predicted_risk_score",
            "predicted_risk_level"
        ]
    ],
    on="sl_no",
    how="left"
)


# ============================================================
# AGGREGATE RISK BY EXACT ROAD EDGE
# ============================================================

edge_risk = (
    risk_data
    .groupby(
        [
            "road_node_u",
            "road_node_v",
            "road_edge_key"
        ]
    )
    .agg(
        risk_score=(
            "predicted_risk_score",
            "max"
        ),
        black_spots=(
            "sl_no",
            "count"
        )
    )
    .reset_index()
)


# ============================================================
# APPLY RISK TO MATCHING GRAPH EDGES
# ============================================================

risk_edges = {}

for _, row in edge_risk.iterrows():

    try:

        u = int(
            row["road_node_u"]
        )

        v = int(
            row["road_node_v"]
        )

        key = int(
            row["road_edge_key"]
        )

    except (
        ValueError,
        TypeError
    ):

        continue

    # --------------------------------------------------------
    # Check whether the exact edge exists
    # --------------------------------------------------------

    if not ROUTING_GRAPH.has_edge(
        u,
        v
    ):

        continue

    if key not in ROUTING_GRAPH[u][v]:

        continue

    risk = safe_float(
        row["risk_score"],
        0.0
    )

    risk_edges[
        (
            u,
            v,
            key
        )
    ] = {

        "risk": risk,

        "black_spots": int(
            row["black_spots"]
        )

    }


# ============================================================
# APPLY VALIDATED RISK-WEIGHT FORMULA
# ============================================================

for (
    u,
    v,
    key
), info in risk_edges.items():

    data = ROUTING_GRAPH[u][v][key]

    risk = info["risk"]

    normalized_risk = (
        risk / 100.0
    )

    data["risk_score"] = risk

    data["risk_weight"] = (
        data["travel_time"]
        *
        (
            1
            +
            RISK_FACTOR
            *
            normalized_risk
        )
    )


print()
print(
    f"Risk edges applied: "
    f"{len(risk_edges)}"
)

print(
    f"Total graph edges prepared: "
    f"{len(ROUTING_GRAPH.edges):,}"
)


# ============================================================
# EDGE GEOMETRY
# ============================================================

def get_edge_geometry(
    u,
    v,
    data
):

    geometry = data.get(
        "geometry"
    )

    # --------------------------------------------------------
    # Geometry may already be a Shapely object
    # --------------------------------------------------------

    if isinstance(
        geometry,
        LineString
    ):

        return geometry

    # --------------------------------------------------------
    # Geometry may be stored as WKT
    # --------------------------------------------------------

    if isinstance(
        geometry,
        str
    ):

        try:

            from shapely import wkt

            parsed = wkt.loads(
                geometry
            )

            if isinstance(
                parsed,
                LineString
            ):

                return parsed

        except Exception:

            pass

    # --------------------------------------------------------
    # Fallback: create line from graph nodes
    # --------------------------------------------------------

    try:

        u_data = G.nodes[u]
        v_data = G.nodes[v]

        ux = safe_float(
            u_data.get(
                "x"
            )
        )

        uy = safe_float(
            u_data.get(
                "y"
            )
        )

        vx = safe_float(
            v_data.get(
                "x"
            )
        )

        vy = safe_float(
            v_data.get(
                "y"
            )
        )

        return LineString(
            [
                (ux, uy),
                (vx, vy)
            ]
        )

    except Exception:

        return None


# ============================================================
# FIND NEAREST EDGE
# ============================================================

def find_nearest_edge(
    latitude,
    longitude
):

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )

    gps_point = Point(
        x,
        y
    )

    best = None

    checked = 0

    print()
    print(
        "Searching nearest road edge..."
    )

    for u, v, key, data in G.edges(
        keys=True,
        data=True
    ):

        geometry = get_edge_geometry(
            u,
            v,
            data
        )

        if geometry is None:

            continue

        checked += 1

        distance = geometry.distance(
            gps_point
        )

        if (
            best is None
            or
            distance < best["distance"]
        ):

            projected = geometry.project(
                gps_point
            )

            fraction = (
                projected
                /
                geometry.length
                if geometry.length > 0
                else 0.0
            )

            snapped_point = (
                geometry.interpolate(
                    projected
                )
            )

            snapped_lon, snapped_lat = (
                GRAPH_TO_WGS84.transform(
                    snapped_point.x,
                    snapped_point.y
                )
            )

            best = {

                "u": u,

                "v": v,

                "key": key,

                "data": data,

                "geometry": geometry,

                "distance": float(
                    distance
                ),

                "fraction": max(
                    0.0,
                    min(
                        1.0,
                        float(fraction)
                    )
                ),

                "snapped_lat": float(
                    snapped_lat
                ),

                "snapped_lon": float(
                    snapped_lon
                )
            }

    print(
        f"Edges checked: "
        f"{checked:,}"
    )

    if best is None:

        raise RuntimeError(
            "No road edge found."
        )

    return best


# ============================================================
# EDGE INFORMATION
# ============================================================

def print_edge_info(
    name,
    edge
):

    data = edge["data"]

    length = safe_float(
        data.get(
            "length",
            edge["geometry"].length
        ),
        edge["geometry"].length
    )

    risk = safe_float(
        data.get(
            "risk_score",
            0
        ),
        0
    )

    travel_time = safe_float(
        data.get(
            "travel_time",
            0
        ),
        0
    )

    risk_weight = safe_float(
        data.get(
            "risk_weight",
            0
        ),
        0
    )

    print()
    print(
        f"{name} SNAP"
    )

    print(
        f"Edge: "
        f"{edge['u']} -> {edge['v']}"
    )

    print(
        f"Key: {edge['key']}"
    )

    print(
        f"Original edge length: "
        f"{length:.2f} m"
    )

    print(
        f"Risk: "
        f"{risk:.2f}"
    )

    print(
        f"Travel time: "
        f"{travel_time:.4f} min"
    )

    print(
        f"Risk weight: "
        f"{risk_weight:.4f}"
    )

    print(
        f"Snap distance: "
        f"{edge['distance']:.2f} m"
    )

    print(
        f"Edge fraction: "
        f"{edge['fraction']:.6f}"
    )

    print(
        f"Snapped GPS: "
        f"{edge['snapped_lat']:.7f}, "
        f"{edge['snapped_lon']:.7f}"
    )


# ============================================================
# SELECT BEST PARALLEL EDGE
# ============================================================
def get_best_parallel_edge(u, v, weight="length"):

    edge_bundle = ROUTING_GRAPH.get_edge_data(
        u,
        v
    )

    if not edge_bundle:
        return None

    return min(
        edge_bundle.values(),
        key=lambda d: safe_float(
            d.get(
                weight,
                d.get(
                    "length",
                    0
                )
            ),
            0
        )
    )
# ============================================================
# PARTIAL EDGE OPTIONS
# ============================================================

def get_departure_options(edge_info, weight):

    """
    From the snapped source point there are up to two
    possible travel directions:

    1. Snapped point -> v
    2. Snapped point -> u through a reverse edge
    """

    u = edge_info["u"]
    v = edge_info["v"]

    fraction = edge_info["fraction"]

    data = edge_info["data"]

    length = safe_float(
    data.get(
        "length",
        edge_info["geometry"].length
    ),
    edge_info["geometry"].length
)

    options = []

    # --------------------------------------------------------
    # Source -> v
    # --------------------------------------------------------

    remaining = (
        1.0 - fraction
    )

    options.append({

        "node": v,

        "partial_distance": (
            length * remaining
        ),

        "fraction": remaining,

        "direction": "toward_v",

        "edge_data": data
    })

    # --------------------------------------------------------
    # Source -> u
    # --------------------------------------------------------

    reverse_data_bundle = (
        G.get_edge_data(
            v,
            u
        )
    )

    if reverse_data_bundle:

        reverse = get_best_parallel_edge(
    v,
    u,
    weight
)

        if reverse is not None:

            options.append({

                "node": u,

                "partial_distance": (
                    length * fraction
                ),

                "fraction": fraction,

                "direction": "toward_u",

                "edge_data": reverse
            })

    return options

def get_arrival_options(edge, weight):

    """
    To reach the snapped destination point there are up to
    two possible approaches:

    1. u -> snapped destination
    2. v -> snapped destination through reverse travel
    """

    u = edge["u"]
    v = edge["v"]

    fraction = edge["fraction"]

    data = edge["data"]

    length = safe_float(
        data.get(
            "length",
            edge["geometry"].length
        ),
        edge["geometry"].length
    )

    options = []

    # --------------------------------------------------------
    # u -> destination
    # --------------------------------------------------------

    options.append({

        "node": u,

        "partial_distance": (
            length * fraction
        ),

        "fraction": fraction,

        "direction": "from_u",

        "edge_data": data
    })

    # --------------------------------------------------------
    # v -> destination
    # --------------------------------------------------------

    reverse_data_bundle = (
        G.get_edge_data(
            v,
            u
        )
    )

    if reverse_data_bundle:

        reverse = get_best_parallel_edge(v, u, weight)

        if reverse is not None:

            options.append({

                "node": v,

                "partial_distance": (
                    length * (1.0 - fraction)
                ),

                "fraction": (
                    1.0 - fraction
                ),

                "direction": "from_v",

                "edge_data": reverse
            })

    return options


# ============================================================
# PARTIAL EDGE WEIGHT
# ============================================================

def calculate_partial_weight(
    edge_data,
    fraction,
    weight
):

    value = safe_float(
        edge_data.get(
            weight,
            edge_data.get(
                "length",
                0
            )
        ),
        0
    )

    return (
        value
        *
        fraction
    )


# ============================================================
# EXACT ROUTE SEARCH
# ============================================================

def exact_route(
    source_edge,
    destination_edge,
    weight
):

    departures = get_departure_options(
        source_edge,
        weight
    )

    arrivals = get_arrival_options(
        destination_edge,
        weight
    )

    candidates = []

    # --------------------------------------------------------
    # Same-edge special case
    # --------------------------------------------------------

    if (
        source_edge["u"]
        ==
        destination_edge["u"]
        and
        source_edge["v"]
        ==
        destination_edge["v"]
        and
        source_edge["key"]
        ==
        destination_edge["key"]
    ):

        length = safe_float(
            source_edge["data"].get(
                "length",
                source_edge["geometry"].length
            ),
            source_edge["geometry"].length
        )

        direct_fraction = abs(
            destination_edge["fraction"]
            -
            source_edge["fraction"]
        )

        direct_distance = (
            direct_fraction
            *
            length
        )

        direct_weight = (
            safe_float(
                source_edge["data"].get(
                    weight,
                    length
                ),
                length
            )
            *
            direct_fraction
        )

        if weight == "length":

            direct_weight = direct_distance

        candidates.append({

            "path": [],

            "distance": direct_distance,

            "partial_source": 0.0,

            "partial_destination": 0.0,

            "graph_distance": 0.0,

            "total_weight": direct_weight

        })

    # --------------------------------------------------------
    # Try every source/destination endpoint combination
    # --------------------------------------------------------

    for departure in departures:

        for arrival in arrivals:

            try:

                path = nx.shortest_path(
                    ROUTING_GRAPH,
                    departure["node"],
                    arrival["node"],
                    weight=weight
                )

            except nx.NetworkXNoPath:

                continue

            graph_distance = 0.0
            graph_weight = 0.0

            # ------------------------------------------------
            # Calculate internal route distance and weight
            # ------------------------------------------------

            for a, b in zip(
                path[:-1],
                path[1:]
            ):

                edge_bundle = (
                    ROUTING_GRAPH.get_edge_data(
                        a,
                        b
                    )
                )

                if not edge_bundle:

                    continue

                # Select the parallel edge with the
                # lowest requested routing weight.

                best_edge = min(
                    edge_bundle.values(),
                    key=lambda d: safe_float(
                        d.get(
                            weight,
                            d.get(
                                "length",
                                0
                            )
                        ),
                        0
                    )
                )

                edge_length = safe_float(
                    best_edge.get(
                        "length",
                        0
                    ),
                    0
                )

                edge_weight = safe_float(
                    best_edge.get(
                        weight,
                        edge_length
                    ),
                    edge_length
                )

                graph_distance += edge_length

                graph_weight += edge_weight

            # ------------------------------------------------
            # Partial physical distances
            # ------------------------------------------------

            source_partial = (
                departure["partial_distance"]
            )

            destination_partial = (
                arrival["partial_distance"]
            )

            # ------------------------------------------------
            # Partial source routing weight
            # ------------------------------------------------

            source_partial_weight = (
                calculate_partial_weight(
                    departure["edge_data"],
                    departure["fraction"],
                    weight
                )
            )

            # ------------------------------------------------
            # Partial destination routing weight
            # ------------------------------------------------

            destination_partial_weight = (
                calculate_partial_weight(
                    arrival["edge_data"],
                    arrival["fraction"],
                    weight
                )
            )

            # ------------------------------------------------
            # For distance routing, weight = distance
            # ------------------------------------------------

            if weight == "length":

                source_partial_weight = (
                    source_partial
                )

                destination_partial_weight = (
                    destination_partial
                )

            # ------------------------------------------------
            # Total physical distance
            # ------------------------------------------------

            total_distance = (
                source_partial
                +
                graph_distance
                +
                destination_partial
            )

            # ------------------------------------------------
            # Total routing weight
            # ------------------------------------------------

            total_weight = (
                source_partial_weight
                +
                graph_weight
                +
                destination_partial_weight
            )

            # ------------------------------------------------
            # Diagnostic output
            # ------------------------------------------------

            print(
                f"Candidate: "
                f"source_node={departure['node']} -> "
                f"destination_node={arrival['node']} | "
                f"path_nodes={len(path)} | "
                f"graph_distance={graph_distance:.2f} m | "
                f"source_partial={source_partial:.2f} m | "
                f"destination_partial={destination_partial:.2f} m | "
                f"total={total_distance:.2f} m"
            )

            candidates.append({

                "path": path,

                "distance": total_distance,

                "partial_source": source_partial,

                "partial_destination": destination_partial,

                "graph_distance": graph_distance,

                "total_weight": total_weight

            })

    # --------------------------------------------------------
    # Check whether a route was found
    # --------------------------------------------------------

    if not candidates:

        raise RuntimeError(
            "No exact point-to-point route found."
        )

    # --------------------------------------------------------
    # Select candidate with lowest routing weight
    # --------------------------------------------------------

    return min(
        candidates,
        key=lambda item:
        item["total_weight"]
    )
# ============================================================
# MAIN TEST
# ============================================================

print()
print(
    "Finding source edge..."
)

source_edge = find_nearest_edge(
    START_LAT,
    START_LON
)

print_edge_info(
    "SOURCE",
    source_edge
)


print()
print(
    "Finding destination edge..."
)

destination_edge = find_nearest_edge(
    DEST_LAT,
    DEST_LON
)

print_edge_info(
    "DESTINATION",
    destination_edge
)


# ============================================================
# TEST THREE ROUTE TYPES
# ============================================================

print()
print(
    "=" * 70
)

print(
    "EXACT ROUTE RESULTS"
)

print(
    "=" * 70
)


for weight, name in [

    (
        "length",
        "SHORTEST DISTANCE"
    ),

    (
        "travel_time",
        "FASTEST TIME"
    ),

    (
        "risk_weight",
        "RISK-AWARE"
    )

]:

    print()
    print(
        name
    )

    result = exact_route(
        source_edge,
        destination_edge,
        weight
    )

    print()

    print(
        f"Exact route distance: "
        f"{result['distance']:.2f} m"
    )

    print(
        f"Graph portion: "
        f"{result.get('graph_distance', 0):.2f} m"
    )

    print(
        f"Source partial edge: "
        f"{result['partial_source']:.2f} m"
    )

    print(
        f"Destination partial edge: "
        f"{result['partial_destination']:.2f} m"
    )

    print(
        f"Total routing weight: "
        f"{result['total_weight']:.4f}"
    )

    print(
        f"Internal route nodes: "
        f"{len(result['path'])}"
    )


# ============================================================
# FINAL
# ============================================================

print()
print(
    "=" * 70
)

print(
    "EXACT POINT ROUTING TEST COMPLETE"
)

print(
    "=" * 70
)