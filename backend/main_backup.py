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
from backend.exact_router import exact_route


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
print("=" * 60)
print("Loading Hyderabad risk-aware road network...")
print("=" * 60)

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

def safe_float(value, default=0.0):

    try:

        if isinstance(value, list):

            if len(value) == 0:
                return default

            value = value[0]

        if isinstance(value, str):

            value = value.strip()

            if (
                value.startswith("[")
                and value.endswith("]")
            ):

                value = value.strip("[]")
                value = value.replace("'", "")
                value = value.replace('"', "")

                if "," in value:
                    value = value.split(",")[0]

        return float(value)

    except (
        TypeError,
        ValueError
    ):

        return default


# ============================================================
# HELPER: SAFE NODE ID
# ============================================================

def safe_node_id(value):

    try:

        return int(
            float(value)
        )

    except (
        TypeError,
        ValueError
    ):

        return None


# ============================================================
# HELPER: SAFE EDGE KEY
# ============================================================

def safe_edge_key(value):

    try:

        return int(
            float(value)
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
print("Loading accident-risk data...")


# ============================================================
# LOAD PREDICTIONS
# ============================================================

risk_by_sl_no = {}

with open(
    PREDICTIONS_PATH,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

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

        risk_by_sl_no[sl_no] = risk


print(
    f"Predictions loaded: "
    f"{len(risk_by_sl_no)}"
)


# ============================================================
# LOAD ACCIDENT-ROAD MATCHES
# ============================================================

risk_by_edge = {}

black_spots_loaded = 0

with open(
    MATCHES_PATH,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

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

        if edge_id not in risk_by_edge:

            risk_by_edge[edge_id] = risk

        else:

            risk_by_edge[edge_id] = max(
                risk_by_edge[edge_id],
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
print("Preparing route weights...")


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
    # ROAD LENGTH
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
    # HIGHWAY TYPE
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
    # DEFAULT SPEED
    # --------------------------------------------------------

    speed = DEFAULT_SPEEDS.get(
        highway,
        25
    )


    # --------------------------------------------------------
    # OSM MAXSPEED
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
    # PREVENT INVALID SPEED
    # --------------------------------------------------------

    if speed <= 0:
        speed = 25


    # --------------------------------------------------------
    # TRAVEL TIME
    #
    # length = meters
    # speed = km/h
    # travel_time = hours
    # --------------------------------------------------------

    travel_time = (
        length / 1000.0
    ) / speed

    data["travel_time"] = travel_time


    # --------------------------------------------------------
    # DISTANCE WEIGHT
    # --------------------------------------------------------

    data["distance_weight"] = length


    # --------------------------------------------------------
    # ACCIDENT RISK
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

    data["accident_risk_score"] = risk

    if risk > 0:
        risk_edges_applied += 1


    # --------------------------------------------------------
    # RISK-AWARE ROUTING WEIGHT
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

    data["risk_weight"] = risk_weight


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
print("Building simplified routing graph...")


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
    # KEEP SHORTEST PARALLEL EDGE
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
# ============================================================

print()
print("Building road-edge geometry index...")


EDGE_GEOMETRIES = []


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    try:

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
        # CREATE STRAIGHT LINE IF NO GEOMETRY
        # ----------------------------------------------------

        if not coords or len(coords) < 2:

            u_data = G.nodes[u]
            v_data = G.nodes[v]

            ux = safe_float(
                u_data.get("x"),
                0
            )

            uy = safe_float(
                u_data.get("y"),
                0
            )

            vx = safe_float(
                v_data.get("x"),
                0
            )

            vy = safe_float(
                v_data.get("y"),
                0
            )

            coords = [
                (ux, uy),
                (vx, vy)
            ]


        line = LineString(coords)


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

def get_edge_name(data):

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
        or name.lower() == "nan"
        or name.lower() == "none"
    ):

        return "Current road"

    return name


# ============================================================
# HELPER: HIGHWAY TYPE
# ============================================================

def get_highway_type(data):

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
# ============================================================

def find_nearest_edge(
    latitude,
    longitude
):

    # --------------------------------------------------------
    # WGS84 -> GRAPH CRS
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
    # SEARCH ALL ROAD EDGES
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
    # GRAPH CRS -> WGS84
    # --------------------------------------------------------

    snapped_lon, snapped_lat = (
        GRAPH_TO_WGS84.transform(
            best_point.x,
            best_point.y
        )
    )


    # --------------------------------------------------------
    # GPS SNAP DISTANCE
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
    # FIND GEOMETRY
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


    # --------------------------------------------------------
    # POSITION ALONG EDGE
    # --------------------------------------------------------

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
            edge_data,

        "geometry":
            geometry
    }


# ============================================================
# FIND NEAREST ROAD NODE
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

    node = int(node)

    distance = float(
        distance
    )

    return (
        node,
        distance
    )


# ============================================================
# GET BEST EDGE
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

    return ROUTING_GRAPH[u][v]


# ============================================================
# GENERATE EXACT ROUTES
# ============================================================

def generate_exact_routes(
    source_snap,
    destination_snap
):

    print()
    print("=" * 60)
    print("GENERATING EXACT GPS-TO-GPS ROUTES")
    print("=" * 60)


    routes = {}


    for route_name, weight in [
        ("shortest", "length"),
        ("fastest", "travel_time"),
        ("risk_aware", "risk_weight")
    ]:

        print()

        print(
            f"Calculating "
            f"{route_name.replace('_', ' ')} route..."
        )


        result = exact_route(
            G,
            source_snap,
            destination_snap,
            weight
        )


        routes[route_name] = result


        print(
            f"{route_name.replace('_', ' ').title()} "
            f"route generated: "
            f"{len(result['path'])} nodes"
        )


        # ----------------------------------------------------
        # IMPORTANT:
        # New exact_router.py uses:
        # partial_source
        # graph_distance_m
        # partial_destination
        # ----------------------------------------------------

        distance_for_print = (
            result["partial_source"]
            +
            result["graph_distance_m"]
            +
            result["partial_destination"]
        )


        print(
            f"Distance: "
            f"{distance_for_print:.2f} m"
        )


        print(
            f"Routing weight: "
            f"{result['total_weight']:.4f}"
        )


    print()
    print("=" * 60)
    print("EXACT ROUTES GENERATED SUCCESSFULLY")
    print("=" * 60)


    return routes


# ============================================================
# ANALYZE PATH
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


        total_distance += length


        # travel_time is stored in HOURS
        total_travel_time += (
            travel_time * 60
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

        maximum_risk = max(
            risks
        )

    else:

        average_risk = 0.0
        maximum_risk = 0.0


    risk_score = (
        average_risk * 0.7
        +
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

        node_data = G.nodes[node]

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
                total_travel_time,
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
# ANALYZE EXACT GPS-TO-GPS ROUTE
# ============================================================

def analyze_exact_route(
    result,
    source_snap,
    destination_snap,
    route_type
):

    path = result["path"]


    # --------------------------------------------------------
    # IMPORTANT:
    # exact_router.py returns:
    #
    # partial_source
    # graph_distance_m
    # partial_destination
    #
    # It does NOT return result["distance"].
    # --------------------------------------------------------

    total_distance = (
        result["partial_source"]
        +
        result["graph_distance_m"]
        +
        result["partial_destination"]
    )


    total_travel_time = 0.0

    risk_values = []

    risky_edges = []

    edge_count = 0

    coordinates = []


    # ========================================================
    # ROUTE WEIGHT
    # ========================================================

    if route_type == "shortest":

        route_weight = "length"

    elif route_type == "fastest":

        route_weight = "travel_time"

    else:

        route_weight = "risk_weight"


    # ========================================================
    # EXACT SOURCE GPS
    # ========================================================

    coordinates.append(
        [
            source_snap["snapped_lat"],
            source_snap["snapped_lon"]
        ]
    )


    # ========================================================
    # INTERNAL GRAPH ROUTE COORDINATES
    # ========================================================

    for node in path:

        node_data = G.nodes[node]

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


        lon, lat = GRAPH_TO_WGS84.transform(
            x,
            y
        )


        coordinates.append(
            [
                float(lat),
                float(lon)
            ]
        )


    # ========================================================
    # EXACT DESTINATION GPS
    # ========================================================

    coordinates.append(
        [
            destination_snap["snapped_lat"],
            destination_snap["snapped_lon"]
        ]
    )


    # ========================================================
    # INTERNAL GRAPH EDGE STATISTICS
    # ========================================================

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        edge_bundle = G.get_edge_data(
            u,
            v
        )

        if not edge_bundle:
            continue


        # ----------------------------------------------------
        # SELECT BEST PARALLEL EDGE
        # ----------------------------------------------------

        best_edge = min(
            edge_bundle.values(),
            key=lambda data:
                safe_float(
                    data.get(
                        route_weight,
                        data.get(
                            "length",
                            0
                        )
                    ),
                    0
                )
        )


        # ----------------------------------------------------
        # EDGE LENGTH
        # ----------------------------------------------------

        length = safe_float(
            best_edge.get(
                "length",
                0
            ),
            0
        )


        # ----------------------------------------------------
        # TRAVEL TIME
        #
        # Stored as HOURS.
        # Convert to MINUTES.
        # ----------------------------------------------------

        travel_time = safe_float(
            best_edge.get(
                "travel_time",
                0
            ),
            0
        )


        # ----------------------------------------------------
        # ACCIDENT RISK
        # ----------------------------------------------------

        risk = safe_float(
            best_edge.get(
                "accident_risk_score",
                best_edge.get(
                    "risk_score",
                    0
                )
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


        # ----------------------------------------------------
        # ADD TRAVEL TIME
        # ----------------------------------------------------

        total_travel_time += (
            travel_time * 60
        )


        # ----------------------------------------------------
        # ADD RISK
        # ----------------------------------------------------

        risk_values.append(
            risk
        )


        # ----------------------------------------------------
        # RISKY EDGE
        # ----------------------------------------------------

        if risk > 0:

            risky_edges.append(
                {
                    "u": int(u),

                    "v": int(v),

                    "risk": round(
                        risk,
                        2
                    ),

                    "length_m": round(
                        length,
                        2
                    )
                }
            )


        edge_count += 1


    # ========================================================
    # PARTIAL SOURCE EDGE
    # ========================================================

    source_edge_data = source_snap[
        "edge_data"
    ]


    if result["partial_source"] > 0:

        source_length = safe_float(
            source_edge_data.get(
                "length",
                1
            ),
            1
        )


        if source_length <= 0:
            source_length = 1.0


        source_travel_time = safe_float(
            source_edge_data.get(
                "travel_time",
                0
            ),
            0
        )


        source_partial_time = (
            source_travel_time
            *
            (
                result["partial_source"]
                /
                source_length
            )
        )


        total_travel_time += (
            source_partial_time * 60
        )


        source_partial_risk = safe_float(
            source_edge_data.get(
                "accident_risk_score",
                source_edge_data.get(
                    "risk_score",
                    0
                )
            ),
            0
        )


        source_partial_risk = max(
            0.0,
            min(
                100.0,
                source_partial_risk
            )
        )


        if source_partial_risk > 0:

            risk_values.append(
                source_partial_risk
            )


            risky_edges.append(
                {
                    "u": int(
                        source_snap["u"]
                    ),

                    "v": int(
                        source_snap["v"]
                    ),

                    "risk": round(
                        source_partial_risk,
                        2
                    ),

                    "length_m": round(
                        result["partial_source"],
                        2
                    )
                }
            )


            edge_count += 1


    # ========================================================
    # PARTIAL DESTINATION EDGE
    # ========================================================

    destination_edge_data = destination_snap[
        "edge_data"
    ]


    if result["partial_destination"] > 0:

        destination_length = safe_float(
            destination_edge_data.get(
                "length",
                1
            ),
            1
        )


        if destination_length <= 0:
            destination_length = 1.0


        destination_travel_time = safe_float(
            destination_edge_data.get(
                "travel_time",
                0
            ),
            0
        )


        destination_partial_time = (
            destination_travel_time
            *
            (
                result["partial_destination"]
                /
                destination_length
            )
        )


        total_travel_time += (
            destination_partial_time * 60
        )


        destination_partial_risk = safe_float(
            destination_edge_data.get(
                "accident_risk_score",
                destination_edge_data.get(
                    "risk_score",
                    0
                )
            ),
            0
        )


        destination_partial_risk = max(
            0.0,
            min(
                100.0,
                destination_partial_risk
            )
        )


        if destination_partial_risk > 0:

            risk_values.append(
                destination_partial_risk
            )


            risky_edges.append(
                {
                    "u": int(
                        destination_snap["u"]
                    ),

                    "v": int(
                        destination_snap["v"]
                    ),

                    "risk": round(
                        destination_partial_risk,
                        2
                    ),

                    "length_m": round(
                        result["partial_destination"],
                        2
                    )
                }
            )


            edge_count += 1


    # ========================================================
    # RISK STATISTICS
    # ========================================================

    if risk_values:

        average_risk = (
            sum(risk_values)
            /
            len(risk_values)
        )

        maximum_risk = max(
            risk_values
        )

    else:

        average_risk = 0.0
        maximum_risk = 0.0


    # ========================================================
    # COMBINED RISK SCORE
    # ========================================================

    risk_score = (
        average_risk * 0.7
        +
        maximum_risk * 0.3
    )


    risk_score = max(
        0.0,
        min(
            100.0,
            risk_score
        )
    )


    # ========================================================
    # RISK LEVEL
    # ========================================================

    if risk_score >= 60:

        risk_level = "HIGH"

    elif risk_score >= 30:

        risk_level = "MEDIUM"

    else:

        risk_level = "LOW"


    # ========================================================
    # RETURN ROUTE ANALYSIS
    # ========================================================

    return {

        "route_type":
            route_type,

        "distance_km":
            round(
                total_distance / 1000.0,
                3
            ),

        "distance_m":
            round(
                total_distance,
                2
            ),

        "eta_minutes":
            round(
                total_travel_time,
                2
            ),

        "risk_score":
            round(
                risk_score,
                2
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

        "risk_level":
            risk_level,

        "risky_edges":
            risky_edges,

        "edge_count":
            edge_count,

        "coordinates":
            coordinates,

        "source_partial_distance_m":
            round(
                result["partial_source"],
                2
            ),

        "destination_partial_distance_m":
            round(
                result["partial_destination"],
                2
            ),

        "graph_distance_m":
            round(
                result["graph_distance_m"],
                2
            ),

        "routing_weight":
            round(
                result["total_weight"],
                4
            )
    }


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
        print("=" * 60)
        print("EXACT GPS ROUTE REQUEST RECEIVED")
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


        # ====================================================
        # SOURCE SNAP
        # ====================================================

        source_snap = find_nearest_edge(
            request.source_lat,
            request.source_lon
        )


        # ====================================================
        # DESTINATION SNAP
        # ====================================================

        destination_snap = find_nearest_edge(
            request.destination_lat,
            request.destination_lon
        )


        # ====================================================
        # SOURCE SNAP INFORMATION
        # ====================================================

        print()
        print("SOURCE EDGE SNAP")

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
                6
            )
        )

        print(
            "Snapped GPS:",
            source_snap["snapped_lat"],
            source_snap["snapped_lon"]
        )


        # ====================================================
        # DESTINATION SNAP INFORMATION
        # ====================================================

        print()
        print("DESTINATION EDGE SNAP")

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
                6
            )
        )

        print(
            "Snapped GPS:",
            destination_snap["snapped_lat"],
            destination_snap["snapped_lon"]
        )


        # ====================================================
        # GENERATE EXACT ROUTES
        # ====================================================

        routes = generate_exact_routes(
            source_snap,
            destination_snap
        )


        # ====================================================
        # ANALYZE SHORTEST
        # ====================================================

        shortest = analyze_exact_route(
            routes["shortest"],
            source_snap,
            destination_snap,
            "shortest"
        )


        # ====================================================
        # ANALYZE FASTEST
        # ====================================================

        fastest = analyze_exact_route(
            routes["fastest"],
            source_snap,
            destination_snap,
            "fastest"
        )


        # ====================================================
        # ANALYZE RISK-AWARE
        # ====================================================

        safer = analyze_exact_route(
            routes["risk_aware"],
            source_snap,
            destination_snap,
            "safer"
        )


        # ====================================================
        # RISK REDUCTION
        # ====================================================

        risk_reduction = (
            fastest["risk_score"]
            -
            safer["risk_score"]
        )


        # ====================================================
        # DISTANCE DIFFERENCE
        # ====================================================

        distance_difference = (
            safer["distance_km"]
            -
            fastest["distance_km"]
        )


        # ====================================================
        # TIME DIFFERENCE
        # ====================================================

        time_difference = (
            safer["eta_minutes"]
            -
            fastest["eta_minutes"]
        )


        # ====================================================
        # RECOMMENDATION
        # ====================================================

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


        # ====================================================
        # PRINT ROUTE COMPARISON
        # ====================================================

        print()
        print("ROUTE COMPARISON")
        print("-" * 60)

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

        print("=" * 60)


        # ====================================================
        # API RESPONSE
        # ====================================================

        return {

            "status":
                "success",

            "recommendation":
                recommendation,

            "source_node":
                source_snap["u"],

            "destination_node":
                destination_snap["u"],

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

            "routes":
                [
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
        print("Route risk calculated:")

        print(
            "Average risk:",
            result["average_risk"]
        )

        print(
            "Maximum risk:",
            result["maximum_risk"]
        )

        print(
            "Risk level:",
            result["risk_level"]
        )

        print(
            "Nearby accident locations:",
            len(
                result["nearby_locations"]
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


        # ====================================================
        # FIND CLOSEST ROAD NODE
        # ====================================================

        node, distance = find_nearest_node(
            request.latitude,
            request.longitude
        )


        risk_values = []

        road_names = []

        highway_types = []


        # ====================================================
        # INCOMING ROADS
        # ====================================================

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


        # ====================================================
        # OUTGOING ROADS
        # ====================================================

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


        # ====================================================
        # CALCULATE NEARBY RISK
        # ====================================================

        if risk_values:

            risk_score = (
                sum(risk_values)
                /
                len(risk_values)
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


        # ====================================================
        # RISK LEVEL
        # ====================================================

        if risk_score >= 60:

            risk_level = "HIGH"

        elif risk_score >= 30:

            risk_level = "MEDIUM"

        else:

            risk_level = "LOW"


        # ====================================================
        # ROAD NAME
        # ====================================================

        road_name = "Current road"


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


        # ====================================================
        # HIGHWAY TYPE
        # ====================================================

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