from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel

import networkx as nx
import osmnx as ox

from pyproj import Transformer

import os


# ============================================================
# SAFEROUTE AI - FASTAPI BACKEND
# ============================================================

app = FastAPI(
    title="SafeRoute AI API",
    description=(
        "AI-Based Dynamic Road Accident Risk Prediction "
        "and Safe Route Recommendation System"
    ),
    version="2.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# ROAD NETWORK
# ============================================================

GRAPH_PATH = (
    "data/road_network/"
    "hyderabad_risk_network_fixed.graphml"
)


if not os.path.exists(GRAPH_PATH):
    raise FileNotFoundError(
        f"Road network not found: {GRAPH_PATH}"
    )


print("Loading Hyderabad risk-aware road network...")


# IMPORTANT:
# We use NetworkX directly instead of ox.load_graphml()
# because the GraphML contains numeric attributes that
# can cause OSMnx GraphML parsing problems.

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
# PREPARE ROUTE WEIGHTS
# ============================================================

print()
print("Preparing route weights...")


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    # --------------------------------------------------------
    # Road length
    # --------------------------------------------------------

    try:
        length = float(
            data.get("length", 1)
        )
    except (TypeError, ValueError):
        length = 1.0


    if length <= 0:
        length = 1.0


    # --------------------------------------------------------
    # Accident risk
    # --------------------------------------------------------

    try:
        risk = float(
            data.get(
                "accident_risk_score",
                0
            )
        )
    except (TypeError, ValueError):
        risk = 0.0


    # Keep risk within a sensible range.

    risk = max(
        0.0,
        min(100.0, risk)
    )


    # --------------------------------------------------------
    # Distance weight
    # --------------------------------------------------------
    #
    # Used for the shortest route.
    #
    # Lower weight = preferred route.
    #
    # Therefore this is simply the road length.

    data["distance_weight"] = length


    # --------------------------------------------------------
    # Risk-aware weight
    # --------------------------------------------------------
    #
    # Used for the safer route.
    #
    # A high-risk road becomes more expensive.
    #
    # Example:
    #
    # risk = 0
    # weight = length
    #
    # risk = 50
    # weight = length * 1.5
    #
    # risk = 100
    # weight = length * 2
    #

    data["risk_weight"] = (
        length * (1.0 + risk / 100.0)
    )


print("Route weights prepared successfully.")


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


# Browser GPS uses WGS84:
#
# latitude / longitude
# EPSG:4326
#
# Your road network uses:
#
# EPSG:32644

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


        return float(value)

    except (
        TypeError,
        ValueError
    ):

        return default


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


    name = str(name).strip()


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

        if len(highway) > 0:
            highway = highway[0]
        else:
            highway = ""


    if highway is None:
        return ""


    return str(highway)


# ============================================================
# FIND NEAREST ROAD NODE
# ============================================================

def find_nearest_node(
    latitude,
    longitude
):

    # Convert GPS coordinates
    # from WGS84 to graph CRS.

    x, y = WGS84_TO_GRAPH.transform(
        longitude,
        latitude
    )


    # Find closest road-network node.

    node, distance = ox.distance.nearest_nodes(
        G,
        X=x,
        Y=y,
        return_dist=True
    )


    return int(node), float(distance)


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


    # MultiDiGraph can contain
    # multiple edges between nodes.

    if isinstance(
        edge_data,
        dict
    ):

        # If this is a MultiDiGraph,
        # keys will point to individual edges.

        values = list(
            edge_data.values()
        )


        if values and all(
            isinstance(item, dict)
            for item in values
        ):

            return min(
                values,
                key=lambda data:
                    safe_float(
                        data.get(
                            "distance_weight",
                            data.get(
                                "length",
                                1
                            )
                        ),
                        1
                    )
            )


    return edge_data


# ============================================================
# ANALYZE ROUTE
# ============================================================

def analyze_path(path):

    total_distance = 0.0

    risks = []

    risky_edges = 0


    # --------------------------------------------------------
    # Analyze every road segment
    # --------------------------------------------------------

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        data = get_best_edge(
            u,
            v
        )


        if data is None:
            continue


        # Road length

        length = safe_float(
            data.get(
                "length",
                0
            ),
            0
        )


        # Accident risk

        risk = safe_float(
            data.get(
                "accident_risk_score",
                0
            ),
            0
        )


        risk = max(
            0,
            min(
                100,
                risk
            )
        )


        total_distance += length

        risks.append(
            risk
        )


        # Count risky road segments.

        if risk >= 30:

            risky_edges += 1


    # --------------------------------------------------------
    # Average risk
    # --------------------------------------------------------

    if risks:

        average_risk = (
            sum(risks)
            /
            len(risks)
        )

    else:

        average_risk = 0.0


    # --------------------------------------------------------
    # Maximum risk
    # --------------------------------------------------------

    if risks:

        maximum_risk = max(
            risks
        )

    else:

        maximum_risk = 0.0


    # --------------------------------------------------------
    # Convert graph nodes to
    # latitude / longitude
    # --------------------------------------------------------

    coordinates = []


    for node in path:

        node_data = G.nodes[node]


        x = safe_float(
            node_data.get("x"),
            0
        )


        y = safe_float(
            node_data.get("y"),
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


    # --------------------------------------------------------
    # Return route information
    # --------------------------------------------------------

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

        "risky_edges":
            risky_edges,

        "edge_count":
            len(path) - 1,

        "coordinates":
            coordinates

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
            len(G.edges)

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
            "Route request received:"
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
        # Find nearest source node
        # ----------------------------------------------------

        source_node, source_distance = (
            find_nearest_node(
                request.source_lat,
                request.source_lon
            )
        )


        # ----------------------------------------------------
        # Find nearest destination node
        # ----------------------------------------------------

        destination_node, destination_distance = (
            find_nearest_node(
                request.destination_lat,
                request.destination_lon
            )
        )


        print(
            "Source node:",
            source_node
        )

        print(
            "Destination node:",
            destination_node
        )


        # ----------------------------------------------------
        # Shortest route
        # ----------------------------------------------------

        shortest_path = nx.shortest_path(
            G,
            source=source_node,
            target=destination_node,
            weight="distance_weight"
        )


        print(
            "Shortest route calculated."
        )


        # ----------------------------------------------------
        # Safest route
        # ----------------------------------------------------

        safest_path = nx.shortest_path(
            G,
            source=source_node,
            target=destination_node,
            weight="risk_weight"
        )


        print(
            "Safer route calculated."
        )


        # ----------------------------------------------------
        # Analyze routes
        # ----------------------------------------------------

        shortest = analyze_path(
            shortest_path
        )


        safest = analyze_path(
            safest_path
        )


        # ----------------------------------------------------
        # Risk reduction
        # ----------------------------------------------------

        risk_reduction = (
            shortest["average_risk"]
            -
            safest["average_risk"]
        )


        # ----------------------------------------------------
        # Distance difference
        # ----------------------------------------------------

        distance_difference = (
            safest["distance_km"]
            -
            shortest["distance_km"]
        )


        # ----------------------------------------------------
        # Recommendation
        # ----------------------------------------------------

        if (
            abs(
                shortest["distance_km"]
                -
                safest["distance_km"]
            )
            < 0.001
        ):

            recommendation = (
                "SHORTEST ROUTE IS ALSO "
                "THE SAFER ROUTE"
            )


        elif risk_reduction > 5:

            recommendation = (
                "SAFER ROUTE HAS LOWER "
                "ACCIDENT RISK"
            )


        else:

            recommendation = (
                "ROUTES HAVE SIMILAR "
                "RISK LEVELS"
            )


        print(
            "Route calculation completed."
        )


        # ----------------------------------------------------
        # Return response
        # ----------------------------------------------------

        return {

            "recommendation":
                recommendation,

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

            "source_node":
                source_node,

            "destination_node":
                destination_node,

            "source_snap_distance_m":
                round(
                    source_distance,
                    2
                ),

            "destination_snap_distance_m":
                round(
                    destination_distance,
                    2
                ),

            "shortest_route":
                shortest,

            "safest_route":
                safest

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
                "could not be connected to "
                "the road network."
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

        node, distance = find_nearest_node(
            request.latitude,
            request.longitude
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
                get_edge_name(data)
            )


            highway_types.append(
                get_highway_type(data)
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
                get_edge_name(data)
            )


            highway_types.append(
                get_highway_type(data)
            )


        # ----------------------------------------------------
        # Calculate average nearby risk
        # ----------------------------------------------------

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