import networkx as nx
import ast
import re

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

START_NODE = 3618938887
DESTINATION_NODE = 3618949589


print("=" * 70)
print("SHORTEST VS FASTEST ROUTE TEST")
print("=" * 70)

print("\nLoading road network...")

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print(f"Nodes: {G.number_of_nodes()}")
print(f"Edges: {G.number_of_edges()}")


# ----------------------------------------------------------
# FALLBACK SPEEDS
# ----------------------------------------------------------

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

    if isinstance(value, (int, float)):
        return float(value)

    value = str(value).strip()

    if not value:
        return None

    # Handle values such as:
    # ['120', '80']
    if value.startswith("[") and value.endswith("]"):

        try:

            values = ast.literal_eval(value)

            speeds = []

            for item in values:

                match = re.search(
                    r"\d+(?:\.\d+)?",
                    str(item)
                )

                if match:
                    speeds.append(
                        float(match.group())
                    )

            if speeds:
                return min(speeds)

        except Exception:
            pass

    match = re.search(
        r"\d+(?:\.\d+)?",
        value
    )

    if match:

        speed = float(match.group())

        if "mph" in value.lower():
            speed *= 1.60934

        return speed

    return None


def get_speed(data):

    speed = parse_speed(
        data.get("maxspeed")
    )

    if speed is not None:
        return speed

    highway = str(
        data.get(
            "highway",
            "unclassified"
        )
    )

    # Handle list-like highway values
    if highway.startswith("["):

        try:

            values = ast.literal_eval(
                highway
            )

            if values:
                highway = str(
                    values[0]
                )

        except Exception:
            pass

    return DEFAULT_SPEEDS.get(
        highway,
        25
    )


# ----------------------------------------------------------
# ADD TRAVEL TIME
# ----------------------------------------------------------

print("\nCalculating edge travel times...")

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    try:
        length = float(
            data.get("length", 1.0)
        )
    except (TypeError, ValueError):
        length = 1.0

    speed = get_speed(data)

    speed_mps = speed / 3.6

    travel_time = (
        length / speed_mps
    )

    data["length"] = length
    data["speed_kmh"] = speed
    data["travel_time"] = travel_time


# ----------------------------------------------------------
# SHORTEST ROUTE
# ----------------------------------------------------------

print("\nCalculating shortest-distance route...")

shortest_route = nx.shortest_path(
    G,
    source=START_NODE,
    target=DESTINATION_NODE,
    weight="length"
)

shortest_distance = nx.path_weight(
    G,
    shortest_route,
    weight="length"
)

shortest_time = nx.path_weight(
    G,
    shortest_route,
    weight="travel_time"
)


# ----------------------------------------------------------
# FASTEST ROUTE
# ----------------------------------------------------------

print("Calculating fastest-time route...")

fastest_route = nx.shortest_path(
    G,
    source=START_NODE,
    target=DESTINATION_NODE,
    weight="travel_time"
)

fastest_distance = nx.path_weight(
    G,
    fastest_route,
    weight="length"
)

fastest_time = nx.path_weight(
    G,
    fastest_route,
    weight="travel_time"
)


# ----------------------------------------------------------
# RESULTS
# ----------------------------------------------------------

print("\n" + "=" * 70)
print("ROUTE COMPARISON")
print("=" * 70)

print("\nSHORTEST DISTANCE ROUTE")
print("-" * 70)

print(
    f"Route nodes     : "
    f"{len(shortest_route)}"
)

print(
    f"Distance        : "
    f"{shortest_distance / 1000:.2f} km"
)

print(
    f"Estimated time  : "
    f"{shortest_time / 60:.2f} minutes"
)


print("\nFASTEST TIME ROUTE")
print("-" * 70)

print(
    f"Route nodes     : "
    f"{len(fastest_route)}"
)

print(
    f"Distance        : "
    f"{fastest_distance / 1000:.2f} km"
)

print(
    f"Estimated time  : "
    f"{fastest_time / 60:.2f} minutes"
)


print("\nDIFFERENCE")
print("-" * 70)

distance_difference = (
    fastest_distance -
    shortest_distance
)

time_difference = (
    shortest_time -
    fastest_time
)

print(
    f"Distance difference: "
    f"{distance_difference:.2f} m"
)

print(
    f"Time saved by fastest route: "
    f"{time_difference / 60:.2f} minutes"
)


print("\nFirst 5 nodes of fastest route:")

for node in fastest_route[:5]:
    print(f"  {node}")

print("\nLast 5 nodes of fastest route:")

for node in fastest_route[-5:]:
    print(f"  {node}")


print("\n" + "=" * 70)
print("FASTEST ROUTE TEST COMPLETE")
print("=" * 70)