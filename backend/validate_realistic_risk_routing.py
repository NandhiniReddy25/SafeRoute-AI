import networkx as nx
import pandas as pd
import math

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

SEARCH_RADIUS = 1500
MAX_STARTS = 30
MAX_DESTINATIONS = 30
MAX_EXTRA_DISTANCE = 2000


print("=" * 75)
print("REALISTIC MULTI-SCENARIO RISK ROUTING VALIDATION")
print("=" * 75)


# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))


# ============================================================
# CONVERT EDGE DATA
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
    "unclassified": 25,
}


def parse_speed(value):

    if value is None:
        return None

    text = str(value).strip().lower()

    if not text or text == "nan":
        return None

    text = (
        text
        .replace("[", "")
        .replace("]", "")
        .replace("'", "")
        .replace('"', "")
    )

    speeds = []

    for part in text.split(","):

        part = part.strip()

        if "mph" in part:

            try:
                number = float(
                    part.replace(
                        "mph",
                        ""
                    ).strip()
                )

                speeds.append(
                    number * 1.60934
                )

            except ValueError:
                pass

        else:

            try:
                speeds.append(
                    float(part)
                )

            except ValueError:
                pass

    if not speeds:
        return None

    return min(speeds)


for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    try:

        length = float(
            data.get(
                "length",
                1.0
            )
        )

    except (
        TypeError,
        ValueError
    ):

        length = 1.0

    data["length"] = length

    highway = str(
        data.get(
            "highway",
            "unclassified"
        )
    )

    highway = (
        highway
        .replace("[", "")
        .replace("]", "")
        .replace("'", "")
        .replace('"', "")
    )

    highway = highway.split(",")[0].strip()

    speed = parse_speed(
        data.get("maxspeed")
    )

    if speed is None:

        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )

    speed = max(
        5,
        min(speed, 130)
    )

    data["travel_time"] = (
        length
        / 1000
        / speed
        * 60
    )


# ============================================================
# LOAD RISK DATA
# ============================================================

print("\nLoading risk data...")

matches = pd.read_csv(
    MATCHES_FILE
)

predictions = pd.read_csv(
    PREDICTIONS_FILE
)

df = matches.merge(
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
# CREATE UNIQUE RISK EDGES
# ============================================================

edge_risk = (
    df.groupby(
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


risk_edges = {}

for _, row in edge_risk.iterrows():

    u = str(
        int(row["road_node_u"])
    )

    v = str(
        int(row["road_node_v"])
    )

    key = int(
        row["road_edge_key"]
    )

    if (
        G.has_edge(u, v)
        and key in G[u][v]
    ):

        risk_edges[
            (u, v, key)
        ] = {
            "risk": float(
                row["risk_score"]
            ),
            "black_spots": int(
                row["black_spots"]
            )
        }


print(
    "Unique risk edges:",
    len(risk_edges)
)


# ============================================================
# APPLY RISK WEIGHTS
# ============================================================

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    data["risk_score"] = 0.0

    data["risk_weight"] = data[
        "travel_time"
    ]


for (
    u,
    v,
    key
), info in risk_edges.items():

    risk = info["risk"]

    normalized_risk = (
        risk / 100
    )

    data = G[u][v][key]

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


# ============================================================
# HELPERS
# ============================================================

def best_edge(u, v):

    if not G.has_edge(u, v):
        return None

    return min(
        G[u][v],
        key=lambda k:
        G[u][v][k]["travel_time"]
    )


def route_stats(path):

    distance = 0.0
    time = 0.0
    risk = 0.0
    risk_count = 0

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        key = best_edge(
            u,
            v
        )

        if key is None:
            continue

        data = G[u][v][key]

        distance += data[
            "length"
        ]

        time += data[
            "travel_time"
        ]

        edge_risk_score = data.get(
            "risk_score",
            0
        )

        if edge_risk_score > 0:

            risk += edge_risk_score
            risk_count += 1

    return {
        "distance": distance,
        "time": time,
        "risk": risk,
        "risk_count": risk_count
    }


def uses_target_edge(
    path,
    target
):

    target_u, target_v, target_key = target

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        key = best_edge(
            u,
            v
        )

        if (
            u == target_u
            and
            v == target_v
            and
            key == target_key
        ):

            return True

    return False


# ============================================================
# SEARCH REALISTIC SCENARIOS
# ============================================================

print(
    "\nSearching for realistic "
    "start/destination pairs..."
)

candidates = []


# Highest-risk edges first
sorted_edges = sorted(
    risk_edges.items(),
    key=lambda item:
    item[1]["risk"],
    reverse=True
)


for edge_number, (
    target,
    info
) in enumerate(
    sorted_edges,
    start=1
):

    target_u, target_v, target_key = target

    risk_score = info["risk"]

    print(
        f"\nChecking risk edge "
        f"{edge_number}/{len(sorted_edges)}: "
        f"{target_u} -> {target_v} "
        f"(risk {risk_score:.2f})"
    )


    # --------------------------------------------------------
    # Nearby nodes
    # --------------------------------------------------------

    try:

        near_start = nx.single_source_dijkstra_path_length(
            G,
            target_u,
            cutoff=SEARCH_RADIUS,
            weight="length"
        )

        near_destination = nx.single_source_dijkstra_path_length(
            G,
            target_v,
            cutoff=SEARCH_RADIUS,
            weight="length"
        )

    except Exception:

        continue


    # Sort by distance from risk edge
    start_nodes = sorted(
        near_start.items(),
        key=lambda x: x[1]
    )

    destination_nodes = sorted(
        near_destination.items(),
        key=lambda x: x[1]
    )


    # Remove the risk-edge endpoints themselves
    start_nodes = [
        x for x in start_nodes
        if x[0] not in (
            target_u,
            target_v
        )
    ]

    destination_nodes = [
        x for x in destination_nodes
        if x[0] not in (
            target_u,
            target_v
        )
    ]


    # Spread candidates across the search area.
    if len(start_nodes) > MAX_STARTS:
        step = max(
            1,
            len(start_nodes)
            // MAX_STARTS
        )

        start_nodes = start_nodes[
            ::step
        ][:MAX_STARTS]


    if len(destination_nodes) > MAX_DESTINATIONS:
        step = max(
            1,
            len(destination_nodes)
            // MAX_DESTINATIONS
        )

        destination_nodes = destination_nodes[
            ::step
        ][:MAX_DESTINATIONS]


    # --------------------------------------------------------
    # Test combinations
    # --------------------------------------------------------

    found = False


    for start, start_distance in start_nodes:

        for destination, destination_distance in destination_nodes:

            if start == destination:
                continue


            try:

                shortest_path = nx.shortest_path(
                    G,
                    start,
                    destination,
                    weight="length"
                )

            except nx.NetworkXNoPath:

                continue


            # The shortest route must use
            # the target risk edge.
            if not uses_target_edge(
                shortest_path,
                target
            ):

                continue


            shortest_stats = route_stats(
                shortest_path
            )


            try:

                fastest_path = nx.shortest_path(
                    G,
                    start,
                    destination,
                    weight="travel_time"
                )

            except nx.NetworkXNoPath:

                continue


            fastest_stats = route_stats(
                fastest_path
            )


            # ------------------------------------------------
            # Risk-aware route
            # ------------------------------------------------

            try:

                risk_path = nx.shortest_path(
                    G,
                    start,
                    destination,
                    weight="risk_weight"
                )

            except nx.NetworkXNoPath:

                continue


            risk_stats = route_stats(
                risk_path
            )


            # ------------------------------------------------
            # Required behavior
            # ------------------------------------------------

            if uses_target_edge(
                risk_path,
                target
            ):

                continue


            if risk_stats["risk"] >= shortest_stats["risk"]:

                continue


            extra_distance = (
                risk_stats["distance"]
                -
                shortest_stats["distance"]
            )


            if extra_distance <= 20:

                continue


            if extra_distance > MAX_EXTRA_DISTANCE:

                continue


            extra_time = (
                risk_stats["time"]
                -
                shortest_stats["time"]
            )


            candidates.append(
                {
                    "risk_edge":
                        f"{target_u}->{target_v}",
                    "risk_score":
                        risk_score,
                    "start":
                        start,
                    "destination":
                        destination,
                    "shortest_distance":
                        shortest_stats["distance"],
                    "shortest_time":
                        shortest_stats["time"],
                    "shortest_risk":
                        shortest_stats["risk"],
                    "risk_distance":
                        risk_stats["distance"],
                    "risk_time":
                        risk_stats["time"],
                    "risk_exposure":
                        risk_stats["risk"],
                    "extra_distance":
                        extra_distance,
                    "extra_time":
                        extra_time
                }
            )


            print(
                "  ✓ Scenario found"
            )

            print(
                "    Start:",
                start
            )

            print(
                "    Destination:",
                destination
            )

            print(
                "    Shortest:",
                round(
                    shortest_stats["distance"],
                    2
                ),
                "m"
            )

            print(
                "    Risk-aware:",
                round(
                    risk_stats["distance"],
                    2
                ),
                "m"
            )

            print(
                "    Risk reduction:",
                round(
                    shortest_stats["risk"]
                    -
                    risk_stats["risk"],
                    2
                )
            )

            found = True

            # Keep several scenarios
            if len(candidates) >= 10:
                break


        if len(candidates) >= 10:
            break


# ============================================================
# FINAL RESULTS
# ============================================================

print("\n" + "=" * 75)
print("REALISTIC RISK ROUTING SCENARIOS")
print("=" * 75)


if not candidates:

    print(
        "\nNo realistic scenarios found."
    )

else:

    candidates.sort(
        key=lambda x: (
            -x["risk_score"],
            x["extra_distance"]
        )
    )


    print(
        f"\nFound {len(candidates)} "
        "realistic scenario(s).\n"
    )


    for i, item in enumerate(
        candidates,
        start=1
    ):

        print("-" * 75)

        print(
            f"Scenario {i}"
        )

        print(
            "Risk edge:",
            item["risk_edge"]
        )

        print(
            "Risk score:",
            round(
                item["risk_score"],
                2
            )
        )

        print(
            "Start:",
            item["start"]
        )

        print(
            "Destination:",
            item["destination"]
        )

        print(
            "Shortest distance:",
            round(
                item["shortest_distance"],
                2
            ),
            "m"
        )

        print(
            "Shortest time:",
            round(
                item["shortest_time"],
                3
            ),
            "min"
        )

        print(
            "Shortest risk:",
            round(
                item["shortest_risk"],
                2
            )
        )

        print(
            "Risk-aware distance:",
            round(
                item["risk_distance"],
                2
            ),
            "m"
        )

        print(
            "Risk-aware time:",
            round(
                item["risk_time"],
                3
            ),
            "min"
        )

        print(
            "Risk-aware exposure:",
            round(
                item["risk_exposure"],
                2
            )
        )

        print(
            "Extra distance:",
            round(
                item["extra_distance"],
                2
            ),
            "m"
        )

        print(
            "Extra time:",
            round(
                item["extra_time"],
                3
            ),
            "min"
        )


print("\n" + "=" * 75)
print("VALIDATION SEARCH COMPLETE")
print("=" * 75)