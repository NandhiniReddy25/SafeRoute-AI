import networkx as nx
import ast
import re

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

print("=" * 70)
print("TRAVEL TIME CALCULATION TEST")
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
    """
    Convert maxspeed values into a usable numeric speed.
    Returns None if no valid speed is available.
    """

    if value is None:
        return None

    # Already numeric
    if isinstance(value, (int, float)):
        return float(value)

    value = str(value).strip()

    if not value:
        return None

    # Handle list-like values:
    # "['120', '80']"
    if value.startswith("[") and value.endswith("]"):
        try:
            values = ast.literal_eval(value)

            numeric_values = []

            for item in values:
                match = re.search(
                    r"\d+(?:\.\d+)?",
                    str(item)
                )

                if match:
                    numeric_values.append(
                        float(match.group())
                    )

            if numeric_values:
                # Use the lowest value as conservative estimate
                return min(numeric_values)

        except Exception:
            pass

    # Handle normal values such as:
    # "60"
    # "60 km/h"
    # "50 mph"
    match = re.search(
        r"\d+(?:\.\d+)?",
        value
    )

    if match:
        speed = float(match.group())

        # Convert mph to km/h if explicitly mentioned
        if "mph" in value.lower():
            speed = speed * 1.60934

        return speed

    return None


def get_speed(data):
    """
    Get speed for an edge.

    Priority:
    1. maxspeed from OSM
    2. fallback based on highway type
    """

    maxspeed = parse_speed(
        data.get("maxspeed")
    )

    if maxspeed is not None:
        return maxspeed, "maxspeed"

    highway = data.get(
        "highway",
        "unclassified"
    )

    # Highway can occasionally be a list-like string
    highway = str(highway)

    if highway.startswith("["):
        try:
            highway_values = ast.literal_eval(
                highway
            )

            if highway_values:
                highway = str(
                    highway_values[0]
                )

        except Exception:
            pass

    speed = DEFAULT_SPEEDS.get(
        highway,
        25
    )

    return speed, "fallback"


def calculate_travel_time(length_m, speed_kmh):
    """
    Calculate travel time in seconds.
    """

    if speed_kmh <= 0:
        return float("inf")

    speed_mps = speed_kmh / 3.6

    return length_m / speed_mps


# ----------------------------------------------------------
# PROCESS EDGES
# ----------------------------------------------------------

maxspeed_count = 0
fallback_count = 0

total_distance = 0
total_time = 0

samples = []

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    # Length
    try:
        length = float(
            data.get("length", 0)
        )
    except (TypeError, ValueError):
        length = 0

    # Speed
    speed, source = get_speed(data)

    # Travel time
    travel_time = calculate_travel_time(
        length,
        speed
    )

    # Store calculated values
    data["speed_kmh"] = speed
    data["speed_source"] = source
    data["travel_time"] = travel_time

    total_distance += length
    total_time += travel_time

    if source == "maxspeed":
        maxspeed_count += 1
    else:
        fallback_count += 1

    if len(samples) < 20:
        samples.append(
            (
                u,
                v,
                data.get("highway", "Unknown"),
                data.get("maxspeed", "None"),
                speed,
                source,
                length,
                travel_time
            )
        )


# ----------------------------------------------------------
# RESULTS
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("SPEED ASSIGNMENT")
print("-" * 70)

print(
    f"Using OSM maxspeed : {maxspeed_count}"
)

print(
    f"Using fallback     : {fallback_count}"
)

print(
    f"Total processed    : "
    f"{maxspeed_count + fallback_count}"
)


print("\n" + "-" * 70)
print("SAMPLE CALCULATIONS")
print("-" * 70)

for sample in samples:

    (
        u,
        v,
        highway,
        maxspeed,
        speed,
        source,
        length,
        travel_time
    ) = sample

    print(
        f"\n{u} -> {v}"
    )

    print(
        f"  Road type     : {highway}"
    )

    print(
        f"  OSM maxspeed  : {maxspeed}"
    )

    print(
        f"  Used speed    : "
        f"{speed:.1f} km/h"
    )

    print(
        f"  Speed source  : {source}"
    )

    print(
        f"  Length        : "
        f"{length:.2f} m"
    )

    print(
        f"  Travel time   : "
        f"{travel_time:.2f} sec"
    )


print("\n" + "-" * 70)
print("NETWORK TOTALS")
print("-" * 70)

print(
    f"Total edge distance: "
    f"{total_distance / 1000:.2f} km"
)

print(
    f"Sum of edge travel times: "
    f"{total_time / 3600:.2f} hours"
)


print("\n" + "=" * 70)
print("TRAVEL TIME TEST COMPLETE")
print("=" * 70)