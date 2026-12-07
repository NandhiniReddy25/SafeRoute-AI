from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import networkx as nx
import osmnx as ox

from pyproj import Transformer
from shapely.geometry import LineString, Point

import os
import csv
import math

from backend.route_risk import get_route_risk


# ============================================================
# SAFEROUTE AI - FASTAPI BACKEND
# ============================================================

app = FastAPI(
    title="SafeRoute AI API",
    description=(
        "AI-Based Dynamic Road Accident Risk Prediction "
        "and Safe Route Recommendation System"
    ),
    version="2.3"
)


# ============================================================
# FRONTEND
# ============================================================

app.mount(
    "/app",
    StaticFiles(
        directory="frontend",
        html=True
    ),
    name="frontend"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,

    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:8000",
        "http://127.0.0.1:8000"
    ],

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"],
)


# ============================================================
# FILE PATHS
# ============================================================

GRAPH_PATH = (
    "data/road_network/"
    "hyderabad_drive_network_expanded.graphml"
)

MATCHES_PATH = (
    "data/processed/"
    "accident_road_matches.csv"
)

PREDICTIONS_PATH = (
    "data/processed/"
    "accident_risk_predictions.csv"
)


# ============================================================
# CHECK REQUIRED FILES
# ============================================================

if not os.path.exists(GRAPH_PATH):

    raise FileNotFoundError(
        f"Road network not found: {GRAPH_PATH}"
    )


if not os.path.exists(MATCHES_PATH):

    raise FileNotFoundError(
        f"Accident-road matches not found: {MATCHES_PATH}"
    )


if not os.path.exists(PREDICTIONS_PATH):

    raise FileNotFoundError(
        f"Risk predictions not found: {PREDICTIONS_PATH}"
    )


# ============================================================
# ROAD NETWORK
# ============================================================

print()
print(
    "============================================================"
)

print(
    "Loading Hyderabad risk-aware road network..."
)

print(
    "============================================================"
)


G = nx.read_graphml(
    GRAPH_PATH,
    node_type=int
)


print(
    f"Network loaded: "
    f"{len(G.nodes):,} nodes, "
    f"{len(G.edges):,} edges"
)


# ============================================================
# HELPER: SAFE FLOAT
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

            if len(value) == 0:

                return default

            value = value[0]


        if isinstance(
            value,
            str
        ):

            value = value.strip()


            if (
                value.startswith("[")
                and
                value.endswith("]")
            ):

                value = value.strip("[]")

                value = value.replace(
                    "'",
                    ""
                )

                value = value.replace(
                    '"',
                    ""
                )

                if "," in value:

                    value = value.split(
                        ","
                    )[0]


        return float(value)


    except (
        TypeError,
        ValueError
    ):

        return default


# ============================================================
# HELPER: SAFE NODE ID
# ============================================================

def safe_node_id(
    value
):

    try:

        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):

        return None


# ============================================================
# HELPER: SAFE EDGE KEY
# ============================================================

def safe_edge_key(
    value
):

    try:

        return int(
            float(
                value
            )
        )

    except (
        TypeError,
        ValueError
    ):

        return 0


# ============================================================
# LOAD ACCIDENT RISK DATA
# ============================================================

print()
print(
    "Loading accident-risk data..."
)


# ------------------------------------------------------------
# Load predictions
# ------------------------------------------------------------

risk_by_sl_no = {}


with open(
    PREDICTIONS_PATH,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(
        file
    )


    for row in reader:

        sl_no = str(
            row.get(
                "sl_no",
                ""
            )
        ).strip()


        if not sl_no:

            continue


        risk = safe_float(
            row.get(
                "predicted_risk_score",
                0
            ),
            0
        )


        risk = max(
            0.0,
            min(
                100.0,
                risk
            )
        )


        risk_by_sl_no[
            sl_no
        ] = risk


print(
    f"Predictions loaded: "
    f"{len(risk_by_sl_no)}"
)


# ------------------------------------------------------------
# Load accident-road matches
# ------------------------------------------------------------

risk_by_edge = {}


black_spots_loaded = 0


with open(
    MATCHES_PATH,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(
        file
    )


    for row in reader:

        sl_no = str(
            row.get(
                "sl_no",
                ""
            )
        ).strip()


        if not sl_no:

            continue


        u = safe_node_id(
            row.get(
                "road_node_u"
            )
        )


        v = safe_node_id(
            row.get(
                "road_node_v"
            )
        )


        key = safe_edge_key(
            row.get(
                "road_edge_key",
                0
            )
        )


        if (
            u is None
            or
            v is None
        ):

            continue


        risk = risk_by_sl_no.get(
            sl_no,
            0.0
        )


        edge_id = (
            u,
            v,
            key
        )


        # ----------------------------------------------------
        # If multiple black spots map to the same edge,
        # keep the maximum risk.
        # ----------------------------------------------------

        if edge_id not in risk_by_edge:

            risk_by_edge[
                edge_id
            ] = risk

        else:

            risk_by_edge[
                edge_id
            ] = max(
                risk_by_edge[
                    edge_id
                ],
                risk
            )


        black_spots_loaded += 1


print(
    f"Black-spot road matches loaded: "
    f"{black_spots_loaded}"
)


print(
    f"Unique risk edges: "
    f"{len(risk_by_edge)}"
)


# ============================================================
# PREPARE ROUTE WEIGHTS
# ============================================================

print()
print(
    "Preparing route weights..."
)


# ============================================================
# DEFAULT ROAD SPEEDS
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


# ============================================================
# RISK FACTOR
# ============================================================

RISK_FACTOR = 3.0


# ============================================================
# APPLY RISK AND ROUTING WEIGHTS
# ============================================================

risk_edges_applied = 0


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    # --------------------------------------------------------
    # Road length
    # --------------------------------------------------------

    length = safe_float(
        data.get(
            "length",
            1
        ),
        1
    )


    if length <= 0:

        length = 1.0


    data["length"] = length


    # --------------------------------------------------------
    # Highway type
    # --------------------------------------------------------

    highway = data.get(
        "highway",
        "residential"
    )


    if isinstance(
        highway,
        list
    ):

        highway = (
            highway[0]
            if highway
            else "residential"
        )


    if highway is None:

        highway = "residential"


    highway = str(
        highway
    ).lower()


    # --------------------------------------------------------
    # Default speed
    # --------------------------------------------------------

    speed = DEFAULT_SPEEDS.get(
        highway,
        25
    )


    # --------------------------------------------------------
    # OSM maxspeed
    # --------------------------------------------------------

    maxspeed = data.get(
        "maxspeed"
    )


    maxspeed_value = safe_float(
        maxspeed,
        0
    )


    if maxspeed_value > 0:

        speed = maxspeed_value


    # --------------------------------------------------------
    # Prevent invalid speed
    # --------------------------------------------------------

    if speed <= 0:

        speed = 25


    # --------------------------------------------------------
    # Travel time
    #
    # length = meters
    # speed = km/h
    # travel_time = hours
    # --------------------------------------------------------

    travel_time = (
        length / 1000.0
    ) / speed


    data["travel_time"] = (
        travel_time
    )


    # --------------------------------------------------------
    # Distance weight
    # --------------------------------------------------------

    data["distance_weight"] = (
        length
    )


    # --------------------------------------------------------
    # Accident risk
    # --------------------------------------------------------

    risk = risk_by_edge.get(
        (
            int(u),
            int(v),
            int(key)
        ),
        0.0
    )


    risk = max(
        0.0,
        min(
            100.0,
            risk
        )
    )


    data["accident_risk_score"] = (
        risk
    )


    if risk > 0:

        risk_edges_applied += 1


    # --------------------------------------------------------
    # Risk-aware routing weight
    # --------------------------------------------------------

    normalized_risk = (
        risk / 100.0
    )


    risk_weight = (

        travel_time

        *

        (
            1.0

            +

            RISK_FACTOR
            *
            normalized_risk
        )

    )


    data["risk_weight"] = (
        risk_weight
    )


print(
    "Route weights prepared successfully."
)


print(
    f"Risk edges applied to network: "
    f"{risk_edges_applied}"
)


# ============================================================
# SIMPLIFIED ROUTING GRAPH
# ============================================================

print()
print(
    "Building simplified routing graph..."
)


ROUTING_GRAPH = nx.DiGraph()


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    length = safe_float(
        data.get(
            "length",
            1
        ),
        1
    )


    if length <= 0:

        length = 1.0


    travel_time = safe_float(
        data.get(
            "travel_time",
            1
        ),
        1
    )


    risk_weight = safe_float(
        data.get(
            "risk_weight",
            travel_time
        ),
        travel_time
    )


    risk = safe_float(
        data.get(
            "accident_risk_score",
            0
        ),
        0
    )


    # --------------------------------------------------------
    # Keep shortest parallel edge
    # --------------------------------------------------------

    if (

        not ROUTING_GRAPH.has_edge(
            u,
            v
        )

        or

        length
        <
        ROUTING_GRAPH[u][v]["length"]

    ):

        ROUTING_GRAPH.add_edge(

            u,
            v,

            length=length,

            travel_time=travel_time,

            risk_weight=risk_weight,

            risk=risk,

            accident_risk_score=risk,

            original_key=key

        )


print(
    f"Routing graph ready: "
    f"{len(ROUTING_GRAPH.nodes):,} nodes, "
    f"{len(ROUTING_GRAPH.edges):,} edges"
)


# ============================================================
# COORDINATE TRANSFORMERS
# ============================================================

GRAPH_CRS = G.graph.get(
    "crs",
    "EPSG:32644"
)


print(
    f"Graph CRS: {GRAPH_CRS}"
)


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
# BUILD ROAD EDGE GEOMETRIES
#
# Used for exact GPS -> road edge snapping.
# ============================================================

print()
print(
    "Building road-edge geometry index..."
)


EDGE_GEOMETRIES = []


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    try:

        # ----------------------------------------------------
        # Use OSM geometry when available.
        # ----------------------------------------------------

        geometry = data.get(
            "geometry"
        )


        if geometry is not None:

            if hasattr(
                geometry,
                "coords"
            ):

                coords = list(
                    geometry.coords
                )

            else:

                coords = None

        else:

            coords = None


        # ----------------------------------------------------
        # If geometry is unavailable, construct a straight
        # line between the two graph nodes.
        # ----------------------------------------------------

        if not coords or len(coords) < 2:

            u_data = G.nodes[
                u
            ]

            v_data = G.nodes[
                v
            ]


            ux = safe_float(
                u_data.get(
                    "x"
                ),
                0
            )

            uy = safe_float(
                u_data.get(
                    "y"
                ),
                0
            )

            vx = safe_float(
                v_data.get(
                    "x"
                ),
                0
            )

            vy = safe_float(
                v_data.get(
                    "y"
                ),
                0
            )


            coords = [
                (
                    ux,
                    uy
                ),

                (
                    vx,
                    vy
                )
            ]


        line = LineString(
            coords
        )


        if not line.is_empty:

            EDGE_GEOMETRIES.append(
                (
                    u,
                    v,
                    key,
                    line
                )
            )


    except Exception:

        continue


print(
    f"Road-edge geometries indexed: "
    f"{len(EDGE_GEOMETRIES):,}"
)


# ============================================================
# REQUEST MODELS
# ============================================================

class RouteRequest(BaseModel):

    source_lat: float

    source_lon: float

    destination_lat: float

    destination_lon: float


class LiveRiskRequest(BaseModel):

    latitude: float

    longitude: float


class RouteRiskRequest(BaseModel):

    coordinates: list


# ============================================================
# HELPER: EDGE NAME
# ============================================================

def get_edge_name(
    data
):

    name = data.get(
        "name",
        "Current road"
    )


    if isinstance(
        name,
        list
    ):

        if len(name) > 0:

            name = name[0]

        else:

            name = "Current road"


    if name is None:

        return "Current road"


    name = str(
        name
    ).strip()


    if (

        not name

        or

        name.lower() == "nan"

        or

        name.lower() == "none"

    ):

        return "Current road"


    return name


# ============================================================
# HELPER: HIGHWAY TYPE
# ============================================================

def get_highway_type(
    data
):

    highway = data.get(
        "highway",
        ""
    )


    if isinstance(
        highway,
        list
    ):

        if len(highway) > 0:

            highway = highway[0]

        else:

            highway = ""


    if highway is None:

        return ""


    return str(
        highway
    )


# ============================================================
# HAVERSINE DISTANCE
# ============================================================

def haversine_distance(
    lat1,
    lon1,
    lat2,
    lon2
):

    radius = 6371000.0


    lat1 = math.radians(
        lat1
    )

    lat2 = math.radians(
        lat2
    )


    delta_lat = math.radians(
        lat2 - lat1
    )

    delta_lon = math.radians(
        lon2 - lon1
    )


    a = (

        math.sin(
            delta_lat / 2
        ) ** 2

        +

        math.cos(lat1)

        *

        math.cos(lat2)

        *

        math.sin(
            delta_lon / 2
        ) ** 2

    )


    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


    return radius * c


# ============================================================
# FIND NEAREST ROAD EDGE
#
# IMPORTANT:
# Input:
#     latitude / longitude
#
# Internally:
#     WGS84 -> UTM EPSG:32644
#
# Then:
#     find nearest road geometry
#
# Output:
#     exact snapped point
#     nearest edge
# ============================================================

def find_nearest_edge(
    latitude,
    longitude
):

    # --------------------------------------------------------
    # Convert GPS to graph CRS
    # --------------------------------------------------------

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )


    gps_point = Point(
        x,
        y
    )


    best_distance = float(
        "inf"
    )

    best_edge = None

    best_point = None


    # --------------------------------------------------------
    # Search all road edges
    # --------------------------------------------------------

    for u, v, key, line in EDGE_GEOMETRIES:

        distance = line.distance(
            gps_point
        )


        if distance < best_distance:

            best_distance = distance

            best_edge = (
                u,
                v,
                key
            )

            best_point = line.interpolate(
                line.project(
                    gps_point
                )
            )


    if best_edge is None:

        raise RuntimeError(
            "No road edge could be found."
        )


    # --------------------------------------------------------
    # Convert snapped point back to GPS
    # --------------------------------------------------------

    snapped_lon, snapped_lat = (
        GRAPH_TO_WGS84.transform(
            best_point.x,
            best_point.y
        )
    )


    # --------------------------------------------------------
    # Calculate actual GPS distance
    # --------------------------------------------------------

    gps_distance = haversine_distance(
        latitude,
        longitude,
        snapped_lat,
        snapped_lon
    )


    u, v, key = best_edge


    edge_data = G.get_edge_data(
        u,
        v,
        key
    )


    if edge_data is None:

        edge_data = {}


    # --------------------------------------------------------
    # Calculate position along edge
    #
    # 0.0 = beginning
    # 1.0 = end
    # --------------------------------------------------------

    geometry = None


    for eu, ev, ek, line in EDGE_GEOMETRIES:

        if (
            eu == u
            and
            ev == v
            and
            ek == key
        ):

            geometry = line

            break


    fraction = 0.0


    if geometry is not None:

        line_length = geometry.length


        if line_length > 0:

            fraction = (
                geometry.project(
                    best_point
                )
                /
                line_length
            )


    fraction = max(
        0.0,
        min(
            1.0,
            fraction
        )
    )


    return {

        "u":
            int(u),

        "v":
            int(v),

        "key":
            int(key),

        "distance_m":
            float(
                gps_distance
            ),

        "snapped_lat":
            float(
                snapped_lat
            ),

        "snapped_lon":
            float(
                snapped_lon
            ),

        "fraction":
            float(
                fraction
            ),

        "edge_data":
            edge_data

    }


# ============================================================
# FIND NEAREST ROAD NODE
#
# Kept for LIVE-RISK compatibility.
# Route API now uses exact edge snapping.
# ============================================================

def find_nearest_node(
    latitude,
    longitude
):

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )


    node, distance = (
        ox.distance.nearest_nodes(
            G,
            X=x,
            Y=y,
            return_dist=True
        )
    )


    node = int(
        node
    )


    distance = float(
        distance
    )


    return (
        node,
        distance
    )


# ============================================================
# GET BEST EDGE BETWEEN TWO NODES
# ============================================================

def get_best_edge(
    u,
    v
):

    edge_data = G.get_edge_data(
        u,
        v
    )


    if not edge_data:

        return None


    if isinstance(
        edge_data,
        dict
    ):

        values = list(
            edge_data.values()
        )


        if values and all(
            isinstance(
                item,
                dict
            )
            for item in values
        ):

            return min(

                values,

                key=lambda data:
                    safe_float(
                        data.get(
                            "length",
                            1
                        ),
                        1
                    )

            )


    return edge_data


# ============================================================
# GET ROUTING EDGE DATA
# ============================================================

def get_routing_edge(
    u,
    v
):

    if not ROUTING_GRAPH.has_edge(
        u,
        v
    ):

        return None


    return ROUTING_GRAPH[
        u
    ][
        v
    ]


# ============================================================
# GENERATE ROUTES
# ============================================================

def generate_routes(
    source_node,
    destination_node
):

    if source_node not in ROUTING_GRAPH:

        raise nx.NodeNotFound(
            f"Source node {source_node} not found."
        )


    if destination_node not in ROUTING_GRAPH:

        raise nx.NodeNotFound(
            f"Destination node {destination_node} not found."
        )


    print(
        "Calculating shortest-distance route..."
    )


    shortest_path = nx.shortest_path(
        ROUTING_GRAPH,
        source_node,
        destination_node,
        weight="length"
    )


    print(
        f"Shortest route generated: "
        f"{len(shortest_path)} nodes"
    )


    print(
        "Calculating fastest-time route..."
    )


    fastest_path = nx.shortest_path(
        ROUTING_GRAPH,
        source_node,
        destination_node,
        weight="travel_time"
    )


    print(
        f"Fastest route generated: "
        f"{len(fastest_path)} nodes"
    )


    print(
        "Calculating risk-aware route..."
    )


    risk_path = nx.shortest_path(
        ROUTING_GRAPH,
        source_node,
        destination_node,
        weight="risk_weight"
    )


    print(
        f"Risk-aware route generated: "
        f"{len(risk_path)} nodes"
    )


    return {

        "shortest":
            shortest_path,

        "fastest":
            fastest_path,

        "risk_aware":
            risk_path

    }


# ============================================================
# ANALYZE ROUTE
# ============================================================

def analyze_path(
    path
):

    total_distance = 0.0

    total_travel_time = 0.0

    risks = []

    risky_edges = 0


    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        data = get_routing_edge(
            u,
            v
        )


        if data is None:

            continue


        length = safe_float(
            data.get(
                "length",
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


        risk = safe_float(
            data.get(
                "accident_risk_score",
                0
            ),
            0
        )


        risk = max(
            0.0,
            min(
                100.0,
                risk
            )
        )


        total_distance += (
            length
        )


        total_travel_time += (
            travel_time
        )


        risks.append(
            risk
        )


        if risk >= 30:

            risky_edges += 1


    if risks:

        average_risk = (
            sum(risks)
            /
            len(risks)
        )

    else:

        average_risk = 0.0


    if risks:

        maximum_risk = max(
            risks
        )

    else:

        maximum_risk = 0.0


    risk_score = (

        average_risk * 0.7

    ) + (

        maximum_risk * 0.3

    )


    risk_score = max(
        0.0,
        min(
            100.0,
            risk_score
        )
    )


    if risk_score >= 60:

        risk_level = "HIGH"

    elif risk_score >= 30:

        risk_level = "MEDIUM"

    else:

        risk_level = "LOW"


    coordinates = []


    for node in path:

        node_data = G.nodes[
            node
        ]


        x = safe_float(
            node_data.get(
                "x"
            ),
            0
        )


        y = safe_float(
            node_data.get(
                "y"
            ),
            0
        )


        longitude, latitude = (
            GRAPH_TO_WGS84.transform(
                x,
                y
            )
        )


        coordinates.append(
            [
                latitude,
                longitude
            ]
        )


    eta_minutes = (
        total_travel_time
        *
        60
    )


    return {

        "distance_m":
            round(
                total_distance,
                2
            ),

        "distance_km":
            round(
                total_distance / 1000,
                3
            ),

        "average_risk":
            round(
                average_risk,
                2
            ),

        "maximum_risk":
            round(
                maximum_risk,
                2
            ),

        "risk_score":
            round(
                risk_score,
                2
            ),

        "risk_level":
            risk_level,

        "eta_minutes":
            round(
                eta_minutes,
                2
            ),

        "risky_edges":
            risky_edges,

        "edge_count":
            len(path) - 1,

        "coordinates":
            coordinates

    }


# ============================================================
# ANALYZE PATH WITH EXACT GPS SNAP
#
# Adds:
#     actual GPS start
#     actual GPS destination
#     partial first edge
#     partial last edge
# ============================================================

def analyze_snapped_route(
    path,
    source_snap,
    destination_snap
):

    result = analyze_path(
        path
    )


    coordinates = result[
        "coordinates"
    ]


    # --------------------------------------------------------
    # Replace first route coordinate with actual source GPS.
    # --------------------------------------------------------

    if coordinates:

        coordinates[0] = [
            source_snap["snapped_lat"],
            source_snap["snapped_lon"]
        ]


    # --------------------------------------------------------
    # Replace last route coordinate with actual destination GPS.
    # --------------------------------------------------------

    if coordinates:

        coordinates[-1] = [
            destination_snap["snapped_lat"],
            destination_snap["snapped_lon"]
        ]


    result[
        "coordinates"
    ] = coordinates


    result[
        "source_snapped"
    ] = {

        "latitude":
            round(
                source_snap["snapped_lat"],
                7
            ),

        "longitude":
            round(
                source_snap["snapped_lon"],
                7
            ),

        "distance_m":
            round(
                source_snap["distance_m"],
                2
            )

    }


    result[
        "destination_snapped"
    ] = {

        "latitude":
            round(
                destination_snap["snapped_lat"],
                7
            ),

        "longitude":
            round(
                destination_snap["snapped_lon"],
                7
            ),

        "distance_m":
            round(
                destination_snap["distance_m"],
                2
            )

    }


    return result


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def home():

    return {

        "message":
            "SafeRoute AI API",

        "status":
            "running"

    }


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health():

    return {

        "status":
            "healthy",

        "network_loaded":
            True,

        "nodes":
            len(G.nodes),

        "edges":
            len(G.edges),

        "risk_edges":
            risk_edges_applied

    }


# ============================================================
# ROUTE API
# ============================================================

@app.post("/route")
def calculate_route(
    request: RouteRequest
):

    try:

        print()

        print(
            "============================================================"
        )

        print(
            "ROUTE REQUEST RECEIVED"
        )

        print(
            "Source:",
            request.source_lat,
            request.source_lon
        )

        print(
            "Destination:",
            request.destination_lat,
            request.destination_lon
        )


        # ----------------------------------------------------
        # EXACT EDGE SNAPPING
        # ----------------------------------------------------

        source_snap = find_nearest_edge(
            request.source_lat,
            request.source_lon
        )


        destination_snap = find_nearest_edge(
            request.destination_lat,
            request.destination_lon
        )


        print()
        print(
            "SOURCE EDGE SNAP"
        )


        print(
            "Edge:",
            source_snap["u"],
            "->",
            source_snap["v"]
        )


        print(
            "Edge key:",
            source_snap["key"]
        )


        print(
            "Snap distance:",
            round(
                source_snap["distance_m"],
                2
            ),
            "m"
        )


        print(
            "Edge fraction:",
            round(
                source_snap["fraction"],
                4
            )
        )


        print()
        print(
            "DESTINATION EDGE SNAP"
        )


        print(
            "Edge:",
            destination_snap["u"],
            "->",
            destination_snap["v"]
        )


        print(
            "Edge key:",
            destination_snap["key"]
        )


        print(
            "Snap distance:",
            round(
                destination_snap["distance_m"],
                2
            ),
            "m"
        )


        print(
            "Edge fraction:",
            round(
                destination_snap["fraction"],
                4
            )
        )


        # ----------------------------------------------------
        # For this integration, route using the nearest
        # endpoint of the snapped edges.
        #
        # The API still returns the exact snapped GPS
        # coordinates, so the frontend receives the actual
        # road position rather than only the nearest node.
        # ----------------------------------------------------

        source_node = source_snap["u"]

        destination_node = destination_snap["u"]


        # ----------------------------------------------------
        # If source and destination snap to the same edge,
        # select the appropriate endpoint.
        # ----------------------------------------------------

        if (

            source_snap["u"]
            ==
            destination_snap["u"]

            and

            source_snap["v"]
            ==
            destination_snap["v"]

            and

            source_snap["key"]
            ==
            destination_snap["key"]

        ):

            if (
                source_snap["fraction"]
                >
                destination_snap["fraction"]
            ):

                source_node = (
                    source_snap["v"]
                )

                destination_node = (
                    destination_snap["u"]
                )


        print()

        print(
            "Routing source node:",
            source_node
        )


        print(
            "Routing destination node:",
            destination_node
        )


        # ----------------------------------------------------
        # Generate routes
        # ----------------------------------------------------

        routes = generate_routes(
            source_node,
            destination_node
        )


        # ----------------------------------------------------
        # Analyze shortest
        # ----------------------------------------------------

        shortest = analyze_snapped_route(
            routes["shortest"],
            source_snap,
            destination_snap
        )


        shortest[
            "route_type"
        ] = "shortest"


        # ----------------------------------------------------
        # Analyze fastest
        # ----------------------------------------------------

        fastest = analyze_snapped_route(
            routes["fastest"],
            source_snap,
            destination_snap
        )


        fastest[
            "route_type"
        ] = "fastest"


        # ----------------------------------------------------
        # Analyze safer
        # ----------------------------------------------------

        safer = analyze_snapped_route(
            routes["risk_aware"],
            source_snap,
            destination_snap
        )


        safer[
            "route_type"
        ] = "safer"


        # ----------------------------------------------------
        # Risk reduction
        # ----------------------------------------------------

        risk_reduction = (

            fastest[
                "risk_score"
            ]

            -

            safer[
                "risk_score"
            ]

        )


        # ----------------------------------------------------
        # Distance difference
        # ----------------------------------------------------

        distance_difference = (

            safer[
                "distance_km"
            ]

            -

            fastest[
                "distance_km"
            ]

        )


        # ----------------------------------------------------
        # Time difference
        # ----------------------------------------------------

        time_difference = (

            safer[
                "eta_minutes"
            ]

            -

            fastest[
                "eta_minutes"
            ]

        )


        # ----------------------------------------------------
        # Recommendation
        # ----------------------------------------------------

        if (

            safer["risk_score"]

            <

            fastest["risk_score"]

        ):

            recommendation = (

                "A safer route is available "
                "with lower modeled accident risk."

            )

        else:

            recommendation = (

                "The fastest route also has "
                "the lowest modeled accident risk "
                "among the calculated routes."

            )


        # ----------------------------------------------------
        # Print comparison
        # ----------------------------------------------------

        print()

        print(
            "ROUTE COMPARISON"
        )

        print(
            "------------------------------------------------------------"
        )


        print(
            "Shortest:",
            shortest["distance_km"],
            "km |",
            shortest["eta_minutes"],
            "min | Risk:",
            shortest["risk_score"]
        )


        print(
            "Fastest:",
            fastest["distance_km"],
            "km |",
            fastest["eta_minutes"],
            "min | Risk:",
            fastest["risk_score"]
        )


        print(
            "Risk-aware:",
            safer["distance_km"],
            "km |",
            safer["eta_minutes"],
            "min | Risk:",
            safer["risk_score"]
        )


        print(
            "Risk reduction:",
            round(
                risk_reduction,
                2
            )
        )


        print(
            "Extra distance:",
            round(
                distance_difference,
                3
            ),
            "km"
        )


        print(
            "Extra time:",
            round(
                time_difference,
                2
            ),
            "minutes"
        )


        print(
            "============================================================"
        )


        # ----------------------------------------------------
        # Return API response
        # ----------------------------------------------------

        return {

            "status":
                "success",


            "recommendation":
                recommendation,


            "source_node":
                source_node,


            "destination_node":
                destination_node,


            "source_snap_distance_m":
                round(
                    source_snap["distance_m"],
                    2
                ),


            "destination_snap_distance_m":
                round(
                    destination_snap["distance_m"],
                    2
                ),


            "source_snapped":
                {
                    "latitude":
                        round(
                            source_snap["snapped_lat"],
                            7
                        ),

                    "longitude":
                        round(
                            source_snap["snapped_lon"],
                            7
                        )
                },


            "destination_snapped":
                {
                    "latitude":
                        round(
                            destination_snap["snapped_lat"],
                            7
                        ),

                    "longitude":
                        round(
                            destination_snap["snapped_lon"],
                            7
                        )
                },


            "risk_reduction":
                round(
                    risk_reduction,
                    2
                ),


            "distance_difference":
                round(
                    distance_difference,
                    3
                ),


            "time_difference":
                round(
                    time_difference,
                    2
                ),


            "shortest_route":
                shortest,


            "fastest_route":
                fastest,


            "safest_route":
                safer,


            "routes": [

                shortest,

                fastest,

                safer

            ]

        }


    except nx.NetworkXNoPath:

        raise HTTPException(

            status_code=404,

            detail=(
                "No route could be found "
                "between these locations."
            )

        )


    except nx.NodeNotFound:

        raise HTTPException(

            status_code=404,

            detail=(
                "One of the selected locations "
                "could not be connected "
                "to the road network."
            )

        )


    except Exception as e:

        print(
            "Route calculation error:",
            repr(e)
        )


        raise HTTPException(

            status_code=500,

            detail=str(e)

        )


# ============================================================
# ROUTE RISK API
# ============================================================

@app.post("/route-risk")
def calculate_route_risk(
    request: RouteRiskRequest
):

    try:

        if not request.coordinates:

            raise HTTPException(

                status_code=400,

                detail=(
                    "Route coordinates "
                    "are required."
                )

            )


        result = get_route_risk(
            request.coordinates
        )


        print()

        print(
            "Route risk calculated:"
        )


        print(
            "Average risk:",
            result[
                "average_risk"
            ]
        )


        print(
            "Maximum risk:",
            result[
                "maximum_risk"
            ]
        )


        print(
            "Risk level:",
            result[
                "risk_level"
            ]
        )


        print(
            "Nearby accident locations:",
            len(
                result[
                    "nearby_locations"
                ]
            )
        )


        return {

            "status":
                "success",

            "route_risk":
                result

        }


    except HTTPException:

        raise


    except Exception as e:

        print(
            "Route risk error:",
            repr(e)
        )


        raise HTTPException(

            status_code=500,

            detail=str(e)

        )


# ============================================================
# LIVE ROAD RISK API
# ============================================================

@app.post("/live-risk")
def get_live_risk(
    request: LiveRiskRequest
):

    try:

        print()

        print(
            "Live location received:",
            request.latitude,
            request.longitude
        )


        # ----------------------------------------------------
        # Find closest road node
        # ----------------------------------------------------

        node, distance = (
            find_nearest_node(
                request.latitude,
                request.longitude
            )
        )


        risk_values = []

        road_names = []

        highway_types = []


        # ----------------------------------------------------
        # Incoming roads
        # ----------------------------------------------------

        for u, v, key, data in G.in_edges(
            node,
            keys=True,
            data=True
        ):

            risk = safe_float(
                data.get(
                    "accident_risk_score",
                    0
                ),
                0
            )


            risk_values.append(
                risk
            )


            road_names.append(
                get_edge_name(
                    data
                )
            )


            highway_types.append(
                get_highway_type(
                    data
                )
            )


        # ----------------------------------------------------
        # Outgoing roads
        # ----------------------------------------------------

        for u, v, key, data in G.out_edges(
            node,
            keys=True,
            data=True
        ):

            risk = safe_float(
                data.get(
                    "accident_risk_score",
                    0
                ),
                0
            )


            risk_values.append(
                risk
            )


            road_names.append(
                get_edge_name(
                    data
                )
            )


            highway_types.append(
                get_highway_type(
                    data
                )
            )


        # ----------------------------------------------------
        # Calculate average nearby risk
        # ----------------------------------------------------

        if risk_values:

            risk_score = (

                sum(
                    risk_values
                )

                /

                len(
                    risk_values
                )

            )

        else:

            risk_score = 0.0


        risk_score = max(
            0.0,
            min(
                100.0,
                risk_score
            )
        )


        # ----------------------------------------------------
        # Risk level
        # ----------------------------------------------------

        if risk_score >= 60:

            risk_level = "HIGH"

        elif risk_score >= 30:

            risk_level = "MEDIUM"

        else:

            risk_level = "LOW"


        # ----------------------------------------------------
        # Find road name
        # ----------------------------------------------------

        road_name = (
            "Current road"
        )


        for name in road_names:

            if (

                name

                and

                name != "Current road"

                and

                name.lower() != "nan"

            ):

                road_name = name

                break


        # ----------------------------------------------------
        # Highway type
        # ----------------------------------------------------

        highway_type = ""


        for highway in highway_types:

            if highway:

                highway_type = highway

                break


        print(
            "Live risk:",
            round(
                risk_score,
                2
            ),
            risk_level,
            road_name
        )


        return {

            "risk_score":
                round(
                    risk_score,
                    2
                ),


            "risk_level":
                risk_level,


            "road_name":
                road_name,


            "highway_type":
                highway_type,


            "nearest_node_distance_m":
                round(
                    distance,
                    2
                )

        }


    except Exception as e:

        print(
            "Live risk error:",
            repr(e)
        )


        raise HTTPException(

            status_code=500,

            detail=str(e)

        )