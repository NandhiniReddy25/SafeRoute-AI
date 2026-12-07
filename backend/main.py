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
    version="2.4"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

GRAPH_PATH = "data/road_network/hyderabad_drive_network_expanded.graphml"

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

for required_file in [
    GRAPH_PATH,
    MATCHES_PATH,
    PREDICTIONS_PATH
]:

    if not os.path.exists(required_file):

        raise FileNotFoundError(
            f"Required file not found: {required_file}"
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

def safe_float(
    value,
    default=0.0
):

    try:

        if isinstance(value, list):

            if not value:
                return default

            value = value[0]

        if isinstance(value, str):

            value = value.strip()

            if (
                value.startswith("[")
                and value.endswith("]")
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
# LOAD PREDICTION LOCATIONS
# ============================================================

prediction_locations = []

with open(
    PREDICTIONS_PATH,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:

        sl_no = str(
            row.get("sl_no", "")
        ).strip()

        if not sl_no:
            continue

        latitude = safe_float(
            row.get("latitude"),
            None
        )

        longitude = safe_float(
            row.get("longitude"),
            None
        )

        risk = safe_float(
            row.get(
                "predicted_risk_score",
                0
            ),
            0
        )

        if (
            latitude is None
            or
            longitude is None
        ):
            continue

        risk = max(
            0.0,
            min(
                100.0,
                risk
            )
        )

        prediction_locations.append(
    {
        "sl_no": sl_no,

        "latitude": latitude,
        "longitude": longitude,

        "risk": risk,

        "risk_level": row.get(
            "predicted_risk_level",
            "LOW"
        ),

        "location_name": row.get(
            "location_name",
            ""
        ),

        "road_name": row.get(
            "road_name",
            ""
        ),

        # ----------------------------------------------------
        # HISTORICAL ACCIDENT DATA
        # ----------------------------------------------------

        "accidents_2023": safe_float(
            row.get(
                "accidents_2023"
            ),
            0
        ),

        "accidents_2024": safe_float(
            row.get(
                "accidents_2024"
            ),
            0
        ),

        "accidents_2025": safe_float(
            row.get(
                "accidents_2025"
            ),
            0
        ),

        # ----------------------------------------------------
        # HISTORICAL FATALITIES
        # ----------------------------------------------------

        "fatalities_2023": safe_float(
            row.get(
                "fatalities_2023"
            ),
            0
        ),

        "fatalities_2024": safe_float(
            row.get(
                "fatalities_2024"
            ),
            0
        ),

        "fatalities_2025": safe_float(
            row.get(
                "fatalities_2025"
            ),
            0
        ),

        # ----------------------------------------------------
        # AI PREDICTION
        # ----------------------------------------------------

        "predicted_accidents_2025": safe_float(
            row.get(
                "predicted_accidents_2025"
            ),
            0
        )
    }
)

print(
    f"Prediction locations loaded: "
    f"{len(prediction_locations)}"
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
# PREPARE ROUTE WEIGHTS
# ============================================================

print()
print("Preparing route weights...")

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
    #
    # PRIMARY:
    #     risk already stored in GraphML
    #
    # SECONDARY:
    #     verified accident-road matches
    # --------------------------------------------------------

    graph_risk = safe_float(
        data.get(
            "accident_risk",
            0
        ),
        0
    )

    matched_risk = risk_by_edge.get(
        (
            int(u),
            int(v),
            int(key)
        ),
        0.0
    )

    # Keep the strongest available risk value.
    risk = max(
        graph_risk,
        matched_risk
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
    f"{risk_edges_applied:,}"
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


print()
print("Building road-edge geometry index...")

EDGE_GEOMETRIES = []


def normalize_edge_coordinates(coords):
    """
    Ensure road geometry coordinates use the same CRS as the graph.

    Graph CRS: EPSG:32644
    Some GraphML geometries may be stored as WGS84
    longitude/latitude instead of projected coordinates.
    """

    if not coords or len(coords) < 2:
        return None

    try:
        first_x = float(coords[0][0])
        first_y = float(coords[0][1])

        # Detect longitude/latitude coordinates.
        looks_like_wgs84 = (
            abs(first_x) <= 180
            and abs(first_y) <= 90
        )

        # Already projected coordinates.
        if not looks_like_wgs84:
            return [
                (float(x), float(y))
                for x, y in coords
            ]

        # Convert WGS84 -> graph CRS.
        converted = []

        for lon, lat in coords:
            graph_x, graph_y = WGS84_TO_GRAPH.transform(
                float(lon),
                float(lat)
            )

            converted.append(
                (graph_x, graph_y)
            )

        return converted

    except Exception as e:
        print(
            "Geometry normalization error:",
            repr(e)
        )
        return None


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    try:
        geometry = data.get("geometry")
        coords = None

        # Use existing geometry when available.
        if geometry is not None:
            if hasattr(geometry, "coords"):
                coords = list(geometry.coords)

        # If geometry is missing, create a straight
        # line between the two graph nodes.
        if not coords or len(coords) < 2:

            u_data = G.nodes[u]
            v_data = G.nodes[v]

            ux = safe_float(
                u_data.get("x"),
                None
            )

            uy = safe_float(
                u_data.get("y"),
                None
            )

            vx = safe_float(
                v_data.get("x"),
                None
            )

            vy = safe_float(
                v_data.get("y"),
                None
            )

            if (
                ux is None
                or uy is None
                or vx is None
                or vy is None
            ):
                continue

            coords = [
                (ux, uy),
                (vx, vy)
            ]

        normalized_coords = normalize_edge_coordinates(
            coords
        )

        if (
            not normalized_coords
            or len(normalized_coords) < 2
        ):
            continue

        line = LineString(
            normalized_coords
        )

        if line.is_empty:
            continue

        EDGE_GEOMETRIES.append(
            (u, v, key, line)
        )

    except Exception as e:
        print(
            "Edge geometry error:",
            repr(e)
        )
        continue


print(
    f"Road-edge geometries indexed: "
    f"{len(EDGE_GEOMETRIES):,}"
)
# ============================================================
# GRAPH DIAGNOSTICS
# ============================================================

print()
print("================ GRAPH DIAGNOSTICS ================")


# ------------------------------------------------------------
# GRAPH CRS
# ------------------------------------------------------------

print(
    "Graph CRS:",
    G.graph.get("crs")
)


# ------------------------------------------------------------
# SAMPLE NODE
# ------------------------------------------------------------

sample_node = next(
    iter(G.nodes)
)

sample_node_data = G.nodes[
    sample_node
]


print(
    "Sample node:",
    sample_node
)

print(
    "Sample node x:",
    sample_node_data.get("x")
)

print(
    "Sample node y:",
    sample_node_data.get("y")
)


# ------------------------------------------------------------
# SAMPLE EDGE
# ------------------------------------------------------------

if EDGE_GEOMETRIES:

    sample_u, sample_v, sample_key, sample_line = (
        EDGE_GEOMETRIES[0]
    )


    print(
        "Sample edge:",
        sample_u,
        sample_v,
        sample_key
    )


    print(
        "Sample edge coordinates:",
        list(
            sample_line.coords
        )[:3]
    )


# ------------------------------------------------------------
# GRAPH NODE BOUNDS
# ------------------------------------------------------------

x_values = []
y_values = []


for node_id, data in G.nodes(
    data=True
):

    x = safe_float(
        data.get("x"),
        None
    )

    y = safe_float(
        data.get("y"),
        None
    )


    if (
        x is not None
        and
        y is not None
    ):

        x_values.append(x)
        y_values.append(y)


if x_values and y_values:

    print(
        "Graph X range:",
        min(x_values),
        "to",
        max(x_values)
    )


    print(
        "Graph Y range:",
        min(y_values),
        "to",
        max(y_values)
    )


    # --------------------------------------------------------
    # CONVERT BOUNDS TO LAT/LON
    # --------------------------------------------------------

    try:

        min_lon, min_lat = (
            GRAPH_TO_WGS84.transform(
                min(x_values),
                min(y_values)
            )
        )


        max_lon, max_lat = (
            GRAPH_TO_WGS84.transform(
                max(x_values),
                max(y_values)
            )
        )


        print(
            "Approx graph longitude range:",
            min_lon,
            "to",
            max_lon
        )


        print(
            "Approx graph latitude range:",
            min_lat,
            "to",
            max_lat
        )


    except Exception as e:

        print(
            "Could not convert graph bounds:",
            repr(e)
        )


print(
    "Number of edge geometries:",
    len(EDGE_GEOMETRIES)
)


print(
    "===================================================="
)

print()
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

        if name:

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

def get_highway_type(data):

    highway = data.get(
        "highway",
        ""
    )

    if isinstance(
        highway,
        list
    ):

        if highway:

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
# FIND NEARBY ACCIDENT-RISK LOCATIONS
# ============================================================

def find_nearby_prediction_risks(
    latitude,
    longitude,
    radius_m=1000
):

    nearby = []

    for location in prediction_locations:

        distance = haversine_distance(
            latitude,
            longitude,
            location["latitude"],
            location["longitude"]
        )

        if distance <= radius_m:

            item = dict(location)

            item["distance_m"] = distance

            nearby.append(item)

    nearby.sort(
        key=lambda item:
            item["distance_m"]
    )

    return nearby

# ============================================================
# FIND NEAREST ROAD NODE
# ============================================================

def find_nearest_node(
    latitude,
    longitude
):

    # --------------------------------------------------------
    # VALIDATE COORDINATES
    # --------------------------------------------------------

    if not (
        -90 <= latitude <= 90
        and
        -180 <= longitude <= 180
    ):

        raise ValueError(
            f"Invalid GPS coordinates: "
            f"{latitude}, {longitude}"
        )


    # --------------------------------------------------------
    # WGS84 -> GRAPH CRS
    # --------------------------------------------------------

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )


    # --------------------------------------------------------
    # FIND NEAREST GRAPH NODE
    # --------------------------------------------------------

    node, distance = ox.distance.nearest_nodes(
        G,
        X=x,
        Y=y,
        return_dist=True
    )


    node = int(node)

    distance = float(
        distance
    )


    print()
    print("===== NEAREST NODE DEBUG =====")

    print(
        "GPS:",
        latitude,
        longitude
    )

    print(
        "Graph point:",
        x,
        y
    )

    print(
        "Nearest node:",
        node
    )

    print(
        "Nearest node distance:",
        round(
            distance,
            2
        ),
        "graph units"
    )

    print(
        "=============================="
    )


    return node, distance
# ============================================================
# FIND NEAREST ROAD EDGE
# ============================================================

def find_nearest_edge(
    latitude,
    longitude
):

    # --------------------------------------------------------
    # VALIDATE GPS COORDINATES
    # --------------------------------------------------------

    if not (
        -90 <= latitude <= 90
        and
        -180 <= longitude <= 180
    ):

        raise ValueError(
            f"Invalid GPS coordinates: "
            f"{latitude}, {longitude}"
        )


    # --------------------------------------------------------
    # WGS84 GPS -> GRAPH CRS
    # --------------------------------------------------------

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )

    gps_point = Point(
        x,
        y
    )


    # --------------------------------------------------------
    # FIND NEAREST EDGE
    # --------------------------------------------------------

    best_distance_graph = float(
        "inf"
    )

    best_edge = None

    best_point = None

    best_geometry = None


    for u, v, key, line in EDGE_GEOMETRIES:

        if line is None or line.is_empty:

            continue


        distance = line.distance(
            gps_point
        )


        if distance < best_distance_graph:

            best_distance_graph = distance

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

            best_geometry = line


    # --------------------------------------------------------
    # NO EDGE FOUND
    # --------------------------------------------------------

    if (
        best_edge is None
        or
        best_point is None
    ):

        raise RuntimeError(
            "No road edge could be found "
            "near the supplied GPS location."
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
    # REAL GPS SNAP DISTANCE
    # --------------------------------------------------------

    gps_distance = haversine_distance(
        latitude,
        longitude,
        snapped_lat,
        snapped_lon
    )


    # --------------------------------------------------------
    # DEBUG INFORMATION
    # --------------------------------------------------------

    print()
    print("===== NEAREST EDGE DEBUG =====")

    print(
        "GPS:",
        latitude,
        longitude
    )

    print(
        "Snapped:",
        snapped_lat,
        snapped_lon
    )

    print(
        "Snap distance:",
        round(
            gps_distance,
            2
        ),
        "m"
    )

    print(
        "Graph point:",
        x,
        y
    )

    print(
        "Best edge:",
        best_edge
    )

    print(
        "Graph CRS distance:",
        round(
            best_distance_graph,
            2
        )
    )

    print(
        "=============================="
    )


    # --------------------------------------------------------
    # REJECT OBVIOUSLY WRONG SNAP
    # --------------------------------------------------------

    MAX_SNAP_DISTANCE_M = 1000.0


    if gps_distance > MAX_SNAP_DISTANCE_M:

        raise HTTPException(
            status_code=400,
            detail=(
                "The selected location is too far "
                "from the loaded road network. "
                f"GPS-to-road distance is "
                f"{gps_distance:.0f} meters."
            )
        )


    # --------------------------------------------------------
    # EDGE INFORMATION
    # --------------------------------------------------------

    u, v, key = best_edge


    edge_data = G.get_edge_data(
        u,
        v,
        key
    )


    if edge_data is None:

        edge_data = {}


    # --------------------------------------------------------
    # POSITION ALONG EDGE
    # --------------------------------------------------------

    fraction = 0.0


    if best_geometry is not None:

        line_length = (
            best_geometry.length
        )


        if line_length > 0:

            fraction = (
                best_geometry.project(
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


    # --------------------------------------------------------
    # RETURN SNAP INFORMATION
    # --------------------------------------------------------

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
            best_geometry
    }

def find_nearby_edges(latitude, longitude, max_distance_m=500, max_candidates=12):
    """
    Find several nearby road edges instead of only the single closest edge.

    This is important for routing because the geographically closest edge
    may be unreachable in the required direction due to one-way restrictions.
    """

    if EDGE_GEOMETRIES is None:
        return []

    graph_x, graph_y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )

    candidates = []

    point = Point(graph_x, graph_y)

    for edge in EDGE_GEOMETRIES:
        try:
            u, v, key, geometry = edge

            if geometry is None:
                continue

            distance = geometry.distance(point)

            if distance > max_distance_m:
                continue

            snapped_point = geometry.interpolate(
                geometry.project(point)
            )

            candidates.append({
                "u": int(u),
                "v": int(v),
                "key": int(key),
                "geometry": geometry,
                "distance_m": float(distance),
                "snapped_x": float(snapped_point.x),
                "snapped_y": float(snapped_point.y)
            })

        except Exception:
            continue

    candidates.sort(key=lambda item: item["distance_m"])

    return candidates[:max_candidates]

# ============================================================
# GET ROUTING EDGE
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

    # ========================================================
    # HELPER: CALCULATE ONE ROUTE
    # ========================================================

    def calculate_one_route(
        graph,
        route_name,
        weight
    ):

        print()

        print(
            f"Calculating "
            f"{route_name.replace('_', ' ')} route..."
        )

        result = exact_route(
            graph,
            source_snap,
            destination_snap,
            weight
        )

        print(
            f"{route_name.replace('_', ' ').title()} "
            f"route generated: "
            f"{len(result['path'])} nodes"
        )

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

        return result

    # ========================================================
    # 1. SHORTEST ROUTE
    # ========================================================

    shortest = calculate_one_route(
        G,
        "shortest",
        "length"
    )

    routes["shortest"] = shortest

    # ========================================================
    # 2. FASTEST ROUTE
    # ========================================================

    fastest = calculate_one_route(
        G,
        "fastest",
        "travel_time"
    )

    routes["fastest"] = fastest

    # ========================================================
    # CHECK WHETHER TWO ROUTES ARE THE SAME
    # ========================================================

    def same_route(
        route_a,
        route_b
    ):

        path_a = route_a.get(
            "path",
            []
        )

        path_b = route_b.get(
            "path",
            []
        )

        return path_a == path_b

    # ========================================================
    # 3. SAFEST ROUTE
    # ========================================================

    safer = calculate_one_route(
        G,
        "risk_aware",
        "risk_weight"
    )

    # ========================================================
    # IF SAFEST == FASTEST
    #
    # Force the safer route to explore a different road path.
    # ========================================================

    if same_route(
        safer,
        fastest
    ):

        print()
        print(
            "Safest route is identical to fastest route."
        )

        print(
            "Searching for a different lower-risk "
            "alternative..."
        )

        alternative_graph = G.copy()

        # ----------------------------------------------------
        # Penalize edges belonging to FASTEST route
        # ----------------------------------------------------

        fastest_path = fastest.get(
            "path",
            []
        )

        for u, v in zip(
            fastest_path[:-1],
            fastest_path[1:]
        ):

            edge_bundle = (
                alternative_graph.get_edge_data(
                    u,
                    v
                )
            )

            if not edge_bundle:
                continue

            for key, data in edge_bundle.items():

                current_risk_weight = safe_float(
                    data.get(
                        "risk_weight",
                        data.get(
                            "travel_time",
                            1
                        )
                    ),
                    1
                )

                data["risk_weight"] = (
                    current_risk_weight * 100.0
                )

        try:

            alternative_safer = exact_route(
                alternative_graph,
                source_snap,
                destination_snap,
                "risk_weight"
            )

            if not same_route(
                alternative_safer,
                fastest
            ):

                safer = alternative_safer

                print(
                    "Different safer route found."
                )

            else:

                print(
                    "Alternative safer route "
                    "was still identical."
                )

        except Exception as error:

            print(
                "Alternative safer route failed:",
                repr(error)
            )

    # ========================================================
    # IF SAFEST == SHORTEST TOO
    #
    # Try another alternative by avoiding both paths.
    # ========================================================

    if (
        same_route(
            safer,
            shortest
        )
        or
        same_route(
            safer,
            fastest
        )
    ):

        print()
        print(
            "Safest route still overlaps "
            "with another route."
        )

        print(
            "Searching for another alternative..."
        )

        alternative_graph = G.copy()

        # ----------------------------------------------------
        # Avoid SHORTEST route
        # ----------------------------------------------------

        shortest_path = shortest.get(
            "path",
            []
        )

        for u, v in zip(
            shortest_path[:-1],
            shortest_path[1:]
        ):

            edge_bundle = (
                alternative_graph.get_edge_data(
                    u,
                    v
                )
            )

            if not edge_bundle:
                continue

            for key, data in edge_bundle.items():

                current_risk_weight = safe_float(
                    data.get(
                        "risk_weight",
                        data.get(
                            "travel_time",
                            1
                        )
                    ),
                    1
                )

                data["risk_weight"] = (
                    current_risk_weight * 100.0
                )

        # ----------------------------------------------------
        # Avoid FASTEST route
        # ----------------------------------------------------

        fastest_path = fastest.get(
            "path",
            []
        )

        for u, v in zip(
            fastest_path[:-1],
            fastest_path[1:]
        ):

            edge_bundle = (
                alternative_graph.get_edge_data(
                    u,
                    v
                )
            )

            if not edge_bundle:
                continue

            for key, data in edge_bundle.items():

                current_risk_weight = safe_float(
                    data.get(
                        "risk_weight",
                        data.get(
                            "travel_time",
                            1
                        )
                    ),
                    1
                )

                data["risk_weight"] = (
                    current_risk_weight * 100.0
                )

        try:

            alternative_safer = exact_route(
                alternative_graph,
                source_snap,
                destination_snap,
                "risk_weight"
            )

            if (
                not same_route(
                    alternative_safer,
                    shortest
                )
                and
                not same_route(
                    alternative_safer,
                    fastest
                )
            ):

                safer = alternative_safer

                print(
                    "Unique safer route found."
                )

            else:

                print(
                    "No completely unique safer "
                    "route was available."
                )

        except Exception as error:

            print(
                "Second safer route search failed:",
                repr(error)
            )

    routes["risk_aware"] = safer

    # ========================================================
    # FINAL ROUTE COMPARISON
    # ========================================================

    print()
    print("=" * 60)
    print("ROUTE UNIQUENESS CHECK")
    print("=" * 60)

    print(
        "Shortest == Fastest:",
        same_route(
            shortest,
            fastest
        )
    )

    print(
        "Shortest == Safest:",
        same_route(
            shortest,
            safer
        )
    )

    print(
        "Fastest == Safest:",
        same_route(
            fastest,
            safer
        )
    )

    print()
    print("=" * 60)
    print("EXACT ROUTES GENERATED SUCCESSFULLY")
    print("=" * 60)

    return routes

# ============================================================
# ANALYZE EXACT GPS ROUTE
# ============================================================

def analyze_exact_route(
    result,
    source_snap,
    destination_snap,
    route_type
):

    path = result["path"]

    # --------------------------------------------------------
    # ROUTE WEIGHT
    # --------------------------------------------------------

    if route_type == "shortest":

        route_weight = "length"

    elif route_type == "fastest":

        route_weight = "travel_time"

    else:

        route_weight = "risk_weight"

    # --------------------------------------------------------
    # DISTANCE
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

    # --------------------------------------------------------
    # EXACT SOURCE
    # --------------------------------------------------------

    coordinates.append(
        [
            float(
                source_snap["snapped_lat"]
            ),
            float(
                source_snap["snapped_lon"]
            )
        ]
    )

    # --------------------------------------------------------
    # GRAPH ROUTE COORDINATES
    # --------------------------------------------------------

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

        lon, lat = (
            GRAPH_TO_WGS84.transform(
                x,
                y
            )
        )

        coordinates.append(
            [
                float(lat),
                float(lon)
            ]
        )

    # --------------------------------------------------------
    # EXACT DESTINATION
    # --------------------------------------------------------

    coordinates.append(
        [
            float(
                destination_snap["snapped_lat"]
            ),
            float(
                destination_snap["snapped_lon"]
            )
        ]
    )

    # --------------------------------------------------------
    # INTERNAL GRAPH EDGES
    # --------------------------------------------------------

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
        # SELECT EDGE USED BY ROUTING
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
        # LENGTH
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
                    "accident_risk",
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
        # ADD STATISTICS
        # ----------------------------------------------------

        risk_values.append(
            risk
        )

        total_travel_time += (
            travel_time * 60
        )

        edge_count += 1

        # ----------------------------------------------------
        # RISKY EDGE
        # ----------------------------------------------------

        if risk >= 30:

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

    # --------------------------------------------------------
    # PARTIAL SOURCE EDGE
    # --------------------------------------------------------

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
                    "accident_risk",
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

        risk_values.append(
            source_partial_risk
        )

        if source_partial_risk >= 30:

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

    # --------------------------------------------------------
    # PARTIAL DESTINATION EDGE
    # --------------------------------------------------------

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
                    "accident_risk",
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

        risk_values.append(
            destination_partial_risk
        )

        if destination_partial_risk >= 30:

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

    # --------------------------------------------------------
    # ROUTE PROXIMITY TO PREDICTED RISK LOCATIONS
    # --------------------------------------------------------

    route_prediction_risks = []

    ROUTE_RISK_RADIUS_M = 150.0

    for prediction in prediction_locations:

        prediction_lat = safe_float(
            prediction.get(
                "latitude"
            ),
            None
        )

        prediction_lon = safe_float(
            prediction.get(
                "longitude"
            ),
            None
        )

        prediction_risk = safe_float(
            prediction.get(
                "risk"
            ),
            0
        )

        if (
            prediction_lat is None
            or
            prediction_lon is None
            or
            prediction_risk <= 0
        ):
            continue

        nearest_distance = float(
            "inf"
        )

        for coordinate in coordinates:

            if (
                not coordinate
                or
                len(coordinate) < 2
            ):
                continue

            route_lat = float(
                coordinate[0]
            )

            route_lon = float(
                coordinate[1]
            )

            distance = haversine_distance(
                route_lat,
                route_lon,
                prediction_lat,
                prediction_lon
            )

            if distance < nearest_distance:

                nearest_distance = distance

        if nearest_distance <= ROUTE_RISK_RADIUS_M:

            route_prediction_risks.append(
                {
                    "sl_no":
                        prediction.get(
                            "sl_no"
                        ),

                    "location_name":
                        prediction.get(
                            "location_name",
                            ""
                        ),

                    "road_name":
                        prediction.get(
                            "road_name",
                            ""
                        ),

                    "risk":
                        round(
                            prediction_risk,
                            2
                        ),

                    "distance_m":
                        round(
                            nearest_distance,
                            2
                        )
                }
            )

    # --------------------------------------------------------
    # SORT PREDICTION RISKS
    # --------------------------------------------------------

    route_prediction_risks.sort(
        key=lambda item:
            item["distance_m"]
    )

    # --------------------------------------------------------
    # RISK STATISTICS
    # --------------------------------------------------------

    if risk_values:

        graph_average_risk = (
            sum(risk_values)
            /
            len(risk_values)
        )

        graph_maximum_risk = max(
            risk_values
        )

    else:

        graph_average_risk = 0.0

        graph_maximum_risk = 0.0

    # --------------------------------------------------------
    # PREDICTION HOTSPOT RISK
    # --------------------------------------------------------

    if route_prediction_risks:

        prediction_risks = [
            float(
                item["risk"]
            )
            for item in route_prediction_risks
        ]

        prediction_maximum_risk = max(
            prediction_risks
        )

    else:

        prediction_maximum_risk = 0.0

    # --------------------------------------------------------
    # BASE ROAD RISK SCORE
    # --------------------------------------------------------

    graph_risk_score = (
        graph_average_risk * 0.7
        +
        graph_maximum_risk * 0.3
    )

    # --------------------------------------------------------
    # COMBINED ROUTE SAFETY SCORE
    # --------------------------------------------------------

    if prediction_maximum_risk > 0:

        hotspot_risk_score = (
            prediction_maximum_risk * 0.6
            +
            graph_risk_score * 0.4
        )

        risk_score = max(
            graph_risk_score,
            hotspot_risk_score
        )

    else:

        risk_score = graph_risk_score

    # --------------------------------------------------------
    # CLAMP FINAL RISK SCORE
    # --------------------------------------------------------

    risk_score = max(
        0.0,
        min(
            100.0,
            risk_score
        )
    )

    # --------------------------------------------------------
    # FINAL RISK STATISTICS
    # --------------------------------------------------------

    all_route_risks = list(
        risk_values
    )

    for item in route_prediction_risks:

        all_route_risks.append(
            float(
                item["risk"]
            )
        )

    if all_route_risks:

        average_risk = (
            sum(all_route_risks)
            /
            len(all_route_risks)
        )

        maximum_risk = max(
            all_route_risks
        )

    else:

        average_risk = 0.0

        maximum_risk = 0.0

    # --------------------------------------------------------
    # RISK LEVEL
    # --------------------------------------------------------

    if risk_score >= 60:

        risk_level = "HIGH"

    elif risk_score >= 30:

        risk_level = "MEDIUM"

    else:

        risk_level = "LOW"

    # --------------------------------------------------------
    # RETURN
    # --------------------------------------------------------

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

        "risk_locations":
            route_prediction_risks,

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
        print("=" * 60)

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
        # SNAP INFORMATION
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
            "Snap distance:",
            round(
                source_snap["distance_m"],
                2
            ),
            "m"
        )

        print(
            "Snapped GPS:",
            source_snap["snapped_lat"],
            source_snap["snapped_lon"]
        )


        print()
        print("DESTINATION EDGE SNAP")

        print(
            "Edge:",
            destination_snap["u"],
            "->",
            destination_snap["v"]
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
            "Snapped GPS:",
            destination_snap["snapped_lat"],
            destination_snap["snapped_lon"]
        )


        # ====================================================
        # GENERATE ROUTES
        # ====================================================

        routes = generate_exact_routes(
            source_snap,
            destination_snap
        )


        # ====================================================
        # ANALYZE ROUTES
        # ====================================================

        shortest = analyze_exact_route(
            routes["shortest"],
            source_snap,
            destination_snap,
            "shortest"
        )


        fastest = analyze_exact_route(
            routes["fastest"],
            source_snap,
            destination_snap,
            "fastest"
        )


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
        # ROUTE COMPARISON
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

        print("=" * 60)


        # ====================================================
        # RESPONSE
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


    except HTTPException:
        raise

    except Exception as e:
        print("Route calculation error:", repr(e))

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
# ACCIDENT RISK HOTSPOTS API
# ============================================================

@app.get("/risk-hotspots")
def get_risk_hotspots():

    hotspots = []

    for location in prediction_locations:

        hotspots.append({
    "sl_no": location["sl_no"],

    "latitude": location["latitude"],
    "longitude": location["longitude"],

    "risk": round(
        location["risk"],
        2
    ),

    "risk_level": location["risk_level"],

    "location_name": location["location_name"],

    "road_name": location.get(
        "road_name",
        ""
    ),

    # --------------------------------------------------------
    # HISTORICAL ACCIDENTS
    # --------------------------------------------------------

    "accidents_2023": location.get(
        "accidents_2023",
        0
    ),

    "accidents_2024": location.get(
        "accidents_2024",
        0
    ),

    "accidents_2025": location.get(
        "accidents_2025",
        0
    ),

    # --------------------------------------------------------
    # HISTORICAL FATALITIES
    # --------------------------------------------------------

    "fatalities_2023": location.get(
        "fatalities_2023",
        0
    ),

    "fatalities_2024": location.get(
        "fatalities_2024",
        0
    ),

    "fatalities_2025": location.get(
        "fatalities_2025",
        0
    ),

    # --------------------------------------------------------
    # AI PREDICTION
    # --------------------------------------------------------

    "predicted_accidents_2025": location.get(
        "predicted_accidents_2025",
        0
    )
})

    return {
        "status": "success",
        "count": len(hotspots),
        "hotspots": hotspots
    }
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
        # 1. FIND CURRENT ROAD
        # ----------------------------------------------------

        node, node_distance = find_nearest_node(
            request.latitude,
            request.longitude
        )

        # ----------------------------------------------------
        # 2. FIND RISK LOCATIONS NEAR CURRENT GPS
        # ----------------------------------------------------

        nearby_predictions = find_nearby_prediction_risks(
            request.latitude,
            request.longitude,
            radius_m=3000
        )

        # ----------------------------------------------------
        # 3. GET CURRENT ROAD RISK
        # ----------------------------------------------------

        road_risk_values = []
        road_names = []
        highway_types = []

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

            road_risk_values.append(risk)

            road_names.append(
                get_edge_name(data)
            )

            highway_types.append(
                get_highway_type(data)
            )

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

            road_risk_values.append(risk)

            road_names.append(
                get_edge_name(data)
            )

            highway_types.append(
                get_highway_type(data)
            )

        if road_risk_values:

            road_risk = (
                sum(road_risk_values)
                /
                len(road_risk_values)
            )

        else:

            road_risk = 0.0

        road_risk = max(
            0.0,
            min(
                100.0,
                road_risk
            )
        )

        # ----------------------------------------------------
        # 4. GET NEAREST PREDICTION RISK
        # ----------------------------------------------------

        nearest_prediction = None

        if nearby_predictions:

            nearest_prediction = (
                nearby_predictions[0]
            )

        prediction_risk = 0.0
        distance_to_risk_location = None

        if nearest_prediction:

            prediction_risk = safe_float(
                nearest_prediction.get(
                    "risk",
                    0
                ),
                0
            )

            distance_to_risk_location = (
                nearest_prediction.get(
                    "distance_m"
                )
            )

        # ----------------------------------------------------
        # 5. CALCULATE LIVE RISK
        # ----------------------------------------------------

        # Only treat a prediction location as the current risk
        # when the user is actually close to that location.

        if (
            distance_to_risk_location is not None
            and distance_to_risk_location <= 100
        ):
            risk_score = max(
                road_risk,
                prediction_risk
            )
        else:
            risk_score = road_risk

        risk_score = max(
            0.0,
            min(
                100.0,
                risk_score
            )
        )

        # ----------------------------------------------------
        # 6. RISK LEVEL
        # ----------------------------------------------------

        if risk_score >= 60:
            risk_level = "HIGH"

        elif risk_score >= 30:
            risk_level = "MEDIUM"

        else:
            risk_level = "LOW"

        # ----------------------------------------------------
        # 7. CURRENT ROAD NAME
        # ----------------------------------------------------

        road_name = "Current road"

        for name in road_names:

            if (
                name
                and name != "Current road"
                and name.lower() != "nan"
            ):
                road_name = name
                break

        # ----------------------------------------------------
        # 8. HIGHWAY TYPE
        # ----------------------------------------------------

        highway_type = ""

        for highway in highway_types:

            if highway:
                highway_type = highway
                break

        # ----------------------------------------------------
        # 9. DEBUG INFORMATION
        # ----------------------------------------------------

        print(
            "Current road risk:",
            round(
                road_risk,
                2
            )
        )

        print(
            "Nearest prediction risk:",
            round(
                prediction_risk,
                2
            )
        )

        print(
            "Distance to prediction:",
            (
                round(
                    distance_to_risk_location,
                    1
                )
                if distance_to_risk_location is not None
                else "None"
            ),
            "m"
        )

        print(
            "Nearby prediction locations:",
            len(
                nearby_predictions
            )
        )

        if nearest_prediction:

            print(
                "Nearest risk location:",
                nearest_prediction.get(
                    "location_name",
                    "Unknown"
                )
            )

        print(
            "LIVE RISK:",
            round(
                risk_score,
                2
            ),
            risk_level
        )

        # ----------------------------------------------------
        # 10. RETURN LIVE RISK
        # ----------------------------------------------------

        response = {

            "status":
                "success",

            "risk_score":
                round(
                    risk_score,
                    2
                ),

            "risk_level":
                risk_level,

            "road_risk_score":
                round(
                    road_risk,
                    2
                ),

            "prediction_risk_score":
                round(
                    prediction_risk,
                    2
                ),

            "road_name":
                road_name,

            "highway_type":
                highway_type,

            "nearest_node_distance_m":
                round(
                    node_distance,
                    2
                ),

            "distance_to_risk_location_m":
                (
                    round(
                        distance_to_risk_location,
                        1
                    )
                    if distance_to_risk_location is not None
                    else None
                ),

            "risk_location":
                (
                    {
                        "sl_no":
                            nearest_prediction[
                                "sl_no"
                            ],

                        "latitude":
                            nearest_prediction[
                                "latitude"
                            ],

                        "longitude":
                            nearest_prediction[
                                "longitude"
                            ],

                        "risk":
                            round(
                                nearest_prediction[
                                    "risk"
                                ],
                                2
                            ),

                        "risk_level":
                            nearest_prediction[
                                "risk_level"
                            ],

                        "location_name":
                            nearest_prediction[
                                "location_name"
                            ]
                    }
                    if nearest_prediction
                    else None
                ),

            "nearby_risk_locations":
                [
                    {
                        "sl_no":
                            item["sl_no"],

                        "distance_m":
                            round(
                                item["distance_m"],
                                1
                            ),

                        "risk":
                            round(
                                item["risk"],
                                2
                            ),

                        "risk_level":
                            item["risk_level"],

                        "location_name":
                            item["location_name"],

                        "latitude":
                            item["latitude"],

                        "longitude":
                            item["longitude"]
                    }

                    for item
                    in nearby_predictions[:5]
                ]
        }

        return response

    except HTTPException:

        raise

    except Exception as e:

        print(
            "Live risk error:",
            repr(e)
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )