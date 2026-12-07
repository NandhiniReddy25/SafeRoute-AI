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

print("Building simplified routing graph...")

# The original network is a MultiDiGraph. For alternative-route
# generation we keep the shortest parallel edge for each (u, v) pair.
ROUTING_GRAPH = nx.DiGraph()

for u, v, key, data in G.edges(keys=True, data=True):
    length = safe_float(data.get("length", 1), 1)
    if length <= 0:
        length = 1.0

    if (
        not ROUTING_GRAPH.has_edge(u, v)
        or length < ROUTING_GRAPH[u][v]["length"]
    ):
        ROUTING_GRAPH.add_edge(
            u, v,
            length=length,
            risk=safe_float(data.get("accident_risk_score", 0), 0),
            original_key=key
        )

print(
    f"Routing graph ready: {len(ROUTING_GRAPH.nodes):,} nodes, "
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
# ROUTE ALTERNATIVE HELPERS
# ============================================================

def route_edge_set(path):
    return set((u, v) for u, v in zip(path[:-1], path[1:]))

def route_overlap(path_a, path_b):
    edges_a=route_edge_set(path_a)
    edges_b=route_edge_set(path_b)
    if not edges_a:
        return 1.0
    return len(edges_a.intersection(edges_b))/len(edges_a)

def generate_alternative_routes(source_node, destination_node, max_candidates=10, max_routes=3, max_overlap=0.85):
    if source_node not in ROUTING_GRAPH:
        raise nx.NodeNotFound(f"Source node {source_node} not found.")
    if destination_node not in ROUTING_GRAPH:
        raise nx.NodeNotFound(f"Destination node {destination_node} not found.")

    generator=nx.shortest_simple_paths(
        ROUTING_GRAPH, source_node, destination_node, weight="length"
    )

    candidates=[]
    for path in generator:
        candidates.append(path)
        if len(candidates)>=max_candidates:
            break

    if not candidates:
        raise nx.NetworkXNoPath("No route could be generated.")

    distinct=[]
    for path in candidates:
        if not distinct:
            distinct.append(path)
            continue
        overlaps=[route_overlap(path, old) for old in distinct]
        if max(overlaps)<max_overlap:
            distinct.append(path)
        if len(distinct)>=max_routes:
            break

    # If fewer than three meaningfully different routes exist, use the
    # remaining shortest candidates so the API still returns alternatives.
    if len(distinct)<max_routes:
        for path in candidates:
            if path not in distinct:
                distinct.append(path)
            if len(distinct)>=max_routes:
                break

    return distinct[:max_routes]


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

        # Project scoring metric, not an accident probability.
        "risk_score":
            round(
                max(0.0, min(100.0, (average_risk * 0.7) + (maximum_risk * 0.3))),
                2
            ),

        "risk_level":
            (
                "HIGH" if ((average_risk * 0.7) + (maximum_risk * 0.3)) >= 60
                else "MEDIUM" if ((average_risk * 0.7) + (maximum_risk * 0.3)) >= 30
                else "LOW"
            ),

        # Approximate ETA using 35 km/h until speed/traffic data is integrated.
        "eta_minutes":
            round((total_distance / 1000) / 35 * 60, 1),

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
def calculate_route(request: RouteRequest):
    try:
        print()
        print("Route request received:")
        print("Source:", request.source_lat, request.source_lon)
        print("Destination:", request.destination_lat, request.destination_lon)

        source_node, source_distance = find_nearest_node(
            request.source_lat, request.source_lon
        )
        destination_node, destination_distance = find_nearest_node(
            request.destination_lat, request.destination_lon
        )

        print("Source node:", source_node)
        print("Destination node:", destination_node)

        # Generate several normal shortest-path candidates first.
        # Risk is evaluated after the routes are generated.
        paths = generate_alternative_routes(
            source_node,
            destination_node,
            max_candidates=10,
            max_routes=3,
            max_overlap=0.85
        )

        print(f"Alternative routes generated: {len(paths)}")

        analyzed_routes=[]
        for index, path in enumerate(paths):
            route=analyze_path(path)
            route["route_number"]=index+1
            analyzed_routes.append(route)
            print(
                f"Route {index+1}: {route['distance_km']} km | "
                f"Risk {route['risk_score']} | {route['risk_level']}"
            )

        if not analyzed_routes:
            raise nx.NetworkXNoPath("No route could be generated.")

        fastest_index=min(
            range(len(analyzed_routes)),
            key=lambda i: analyzed_routes[i]["distance_m"]
        )
        safest_index=min(
            range(len(analyzed_routes)),
            key=lambda i: analyzed_routes[i]["risk_score"]
        )

        for index, route in enumerate(analyzed_routes):
            if index==fastest_index:
                route["route_type"]="fastest"
            elif index==safest_index:
                route["route_type"]="safer"
            else:
                route["route_type"]="alternative"

        shortest=analyzed_routes[fastest_index]
        safest=analyzed_routes[safest_index]
        risk_reduction=shortest["risk_score"]-safest["risk_score"]
        distance_difference=safest["distance_km"]-shortest["distance_km"]

        if fastest_index==safest_index:
            recommendation=(
                "THE SHORTEST ROUTE ALSO HAS THE LOWEST PROJECT RISK SCORE"
            )
        else:
            recommendation=(
                "A DIFFERENT ROUTE HAS A LOWER PROJECT RISK SCORE"
            )

        print("Route calculation completed.")

        return {
            "recommendation": recommendation,
            "risk_reduction": round(risk_reduction, 2),
            "distance_difference": round(distance_difference, 3),
            "source_node": source_node,
            "destination_node": destination_node,
            "source_snap_distance_m": round(source_distance, 2),
            "destination_snap_distance_m": round(destination_distance, 2),
            "routes": analyzed_routes,
            # Keep these fields so the current frontend does not immediately break.
            "shortest_route": shortest,
            "safest_route": safest
        }

    except nx.NetworkXNoPath:
        raise HTTPException(
            status_code=404,
            detail="No route could be found between these locations."
        )
    except nx.NodeNotFound:
        raise HTTPException(
            status_code=404,
            detail=(
                "One of the selected locations could not be connected "
                "to the road network."
            )
        )
    except Exception as e:
        print("Route calculation error:", repr(e))
        raise HTTPException(status_code=500, detail=str(e))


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