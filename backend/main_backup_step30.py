from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import networkx as nx
import osmnx as ox
from pyproj import Transformer
import os
import math


# ============================================================
# SAFE ROUTE WEB BACKEND
# ============================================================

app = FastAPI(
    title="SafeRoute AI Web API",
    description="AI-based safe route recommendation system",
    version="1.0.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# FILE PATH
# ============================================================

GRAPH_PATH = (
    "data/road_network/"
    "hyderabad_risk_network_fixed.graphml"
)


# ============================================================
# LOAD ROAD NETWORK
# ============================================================

print("\nLoading Hyderabad risk-aware road network...")

if not os.path.exists(GRAPH_PATH):
    raise FileNotFoundError(
        f"Risk network not found: {GRAPH_PATH}"
    )


G = ox.load_graphml(GRAPH_PATH)

print(
    f"Network loaded: "
    f"{len(G.nodes):,} nodes, "
    f"{len(G.edges):,} edges"
)


# ============================================================
# CLEAN NUMERIC VALUES
# ============================================================

def safe_float(value, default=0.0):

    try:

        if value is None:
            return default

        if isinstance(value, str):

            value = value.strip()

            if value == "":
                return default

        number = float(value)

        if math.isnan(number):
            return default

        if math.isinf(number):
            return default

        return number

    except (ValueError, TypeError):

        return default


# ============================================================
# PREPARE EDGE WEIGHTS
# ============================================================

print("\nPreparing route weights...")


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    length = safe_float(
        data.get("length"),
        1.0
    )

    if length <= 0:
        length = 1.0


    risk_score = safe_float(
        data.get("accident_risk_score"),
        0.0
    )

    risk_score = max(
        0.0,
        min(100.0, risk_score)
    )


    data["length"] = length

    data["distance_weight"] = length

    data["risk_weight"] = (
        length *
        (
            1.0 +
            risk_score / 100.0
        )
    )

    data["accident_risk_score"] = risk_score


print("Route weights prepared successfully.")


# ============================================================
# REQUEST FORMAT
# ============================================================

class RouteRequest(BaseModel):

    source_lat: float
    source_lon: float

    destination_lat: float
    destination_lon: float


# ============================================================
# GET BEST EDGE
# ============================================================

def get_best_edge(graph, u, v):

    edge_data = graph.get_edge_data(u, v)

    if edge_data is None:
        return None


    if graph.is_multigraph():

        best_data = None
        best_weight = float("inf")


        for key, data in edge_data.items():

            weight = safe_float(
                data.get(
                    "risk_weight",
                    data.get("length", 1.0)
                ),
                1.0
            )


            if weight < best_weight:

                best_weight = weight
                best_data = data


        return best_data


    return edge_data


# ============================================================
# ANALYZE ROUTE
# ============================================================

def analyze_route(graph, route):

    total_distance = 0.0

    risk_exposure = 0.0

    maximum_risk = 0.0

    risky_edges = 0

    edge_count = 0


    for i in range(len(route) - 1):

        u = route[i]
        v = route[i + 1]


        data = get_best_edge(
            graph,
            u,
            v
        )


        if data is None:
            continue


        length = safe_float(
            data.get("length"),
            0.0
        )


        risk_score = safe_float(
            data.get(
                "accident_risk_score"
            ),
            0.0
        )


        risk_score = max(
            0.0,
            min(100.0, risk_score)
        )


        total_distance += length


        risk_exposure += (
            length *
            risk_score
        )


        maximum_risk = max(
            maximum_risk,
            risk_score
        )


        if risk_score >= 40:
            risky_edges += 1


        edge_count += 1


    if total_distance > 0:

        average_risk = (
            risk_exposure /
            total_distance
        )

    else:

        average_risk = 0.0


    return {

        "distance_m": total_distance,

        "distance_km":
            total_distance / 1000.0,

        "average_risk":
            average_risk,

        "maximum_risk":
            maximum_risk,

        "risky_edges":
            risky_edges,

        "edge_count":
            edge_count
    }


# ============================================================
# ROUTE COORDINATES
# ============================================================

def get_route_coordinates(
    graph,
    route
):

    coordinates = []


    transformer = Transformer.from_crs(
        graph.graph["crs"],
        "EPSG:4326",
        always_xy=True
    )


    for node in route:

        node_data = graph.nodes[node]


        x = node_data.get("x")
        y = node_data.get("y")


        if x is None or y is None:
            continue


        try:

            x = float(x)
            y = float(y)


            lon, lat = transformer.transform(
                x,
                y
            )


            coordinates.append(
                [lat, lon]
            )


        except (
            ValueError,
            TypeError
        ):

            continue


    return coordinates


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def home():

    return {

        "message":
            "SafeRoute AI Web Backend",

        "status":
            "running"

    }


# ============================================================
# HEALTH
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

        print("\n" + "=" * 60)

        print("NEW ROUTE REQUEST")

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


        # ----------------------------------------------------
        # COORDINATE TRANSFORMATION
        # ----------------------------------------------------

        transformer = Transformer.from_crs(
            "EPSG:4326",
            G.graph["crs"],
            always_xy=True
        )


        source_x, source_y = transformer.transform(
            request.source_lon,
            request.source_lat
        )


        destination_x, destination_y = transformer.transform(
            request.destination_lon,
            request.destination_lat
        )


        # ----------------------------------------------------
        # FIND NEAREST NODES
        # ----------------------------------------------------

        source_node = ox.distance.nearest_nodes(
            G,
            X=source_x,
            Y=source_y
        )


        destination_node = ox.distance.nearest_nodes(
            G,
            X=destination_x,
            Y=destination_y
        )


        print(
            "Source node:",
            source_node
        )


        print(
            "Destination node:",
            destination_node
        )


        if source_node == destination_node:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Source and destination "
                    "mapped to the same road node."
                )
            )


        # ----------------------------------------------------
        # SHORTEST ROUTE
        # ----------------------------------------------------

        shortest_route = nx.shortest_path(
            G,
            source=source_node,
            target=destination_node,
            weight="distance_weight"
        )


        # ----------------------------------------------------
        # SAFEST ROUTE
        # ----------------------------------------------------

        safest_route = nx.shortest_path(
            G,
            source=source_node,
            target=destination_node,
            weight="risk_weight"
        )


        print(
            "Shortest route nodes:",
            len(shortest_route)
        )


        print(
            "Safest route nodes:",
            len(safest_route)
        )


        # ----------------------------------------------------
        # ANALYZE
        # ----------------------------------------------------

        shortest_stats = analyze_route(
            G,
            shortest_route
        )


        safest_stats = analyze_route(
            G,
            safest_route
        )


        # ----------------------------------------------------
        # COORDINATES
        # ----------------------------------------------------

        shortest_coordinates = (
            get_route_coordinates(
                G,
                shortest_route
            )
        )


        safest_coordinates = (
            get_route_coordinates(
                G,
                safest_route
            )
        )


        # ----------------------------------------------------
        # RISK REDUCTION
        # ----------------------------------------------------

        if shortest_stats["average_risk"] > 0:

            risk_reduction = (

                (
                    shortest_stats["average_risk"]
                    -
                    safest_stats["average_risk"]
                )
                /
                shortest_stats["average_risk"]

            ) * 100.0

        else:

            risk_reduction = 0.0


        # ----------------------------------------------------
        # RECOMMENDATION
        # ----------------------------------------------------

        if (
            safest_stats["average_risk"]
            <
            shortest_stats["average_risk"]
        ):

            recommendation = (
                "SAFEST ROUTE RECOMMENDED"
            )

        else:

            recommendation = (
                "SHORTEST ROUTE IS ALSO "
                "THE SAFER ROUTE"
            )


        # ----------------------------------------------------
        # RESULT
        # ----------------------------------------------------

        result = {

            "success": True,

            "source": {

                "latitude":
                    request.source_lat,

                "longitude":
                    request.source_lon

            },

            "destination": {

                "latitude":
                    request.destination_lat,

                "longitude":
                    request.destination_lon

            },

            "shortest_route": {

                "coordinates":
                    shortest_coordinates,

                **shortest_stats

            },

            "safest_route": {

                "coordinates":
                    safest_coordinates,

                **safest_stats

            },

            "risk_reduction":
                risk_reduction,

            "recommendation":
                recommendation

        }


        print(
            "\nRoute calculation successful."
        )


        return result


    except nx.NetworkXNoPath:

        raise HTTPException(
            status_code=404,
            detail=(
                "No route found between "
                "the selected locations."
            )
        )


    except HTTPException:

        raise


    except Exception as e:

        print(
            "\nRoute calculation error:",
            str(e)
        )


        raise HTTPException(
            status_code=500,
            detail=str(e)
        )