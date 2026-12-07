import networkx as nx
import pandas as pd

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


print("=" * 75)
print("MULTI-SCENARIO RISK ROUTING VALIDATION")
print("=" * 75)


# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))


# ============================================================
# PREPARE EDGE DATA
# ============================================================

def parse_speed(value):

    if value is None:
        return None

    text = str(value).strip().lower()

    if not text or text == "nan":
        return None

    # Handle values such as:
    # ['120', '80']
    text = text.replace("[", "")
    text = text.replace("]", "")
    text = text.replace("'", "")
    text = text.replace('"', "")

    parts = text.split(",")

    speeds = []

    for part in parts:

        part = part.strip()

        if "mph" in part:
            try:
                number = float(
                    part.replace("mph", "").strip()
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
            data.get("length", 1.0)
        )
    except (TypeError, ValueError):
        length = 1.0

    data["length"] = length

    highway = str(
        data.get("highway", "unclassified")
    )

    if highway.startswith("["):
        highway = highway.replace(
            "[", ""
        ).replace(
            "]", ""
        ).replace(
            "'", ""
        ).replace(
            '"', ""
        )

    highway = highway.split(",")[0].strip()

    maxspeed = parse_speed(
        data.get("maxspeed")
    )

    if maxspeed is None:
        speed = DEFAULT_SPEEDS.get(
            highway,
            25
        )
    else:
        speed = maxspeed

    # Avoid unrealistic values
    speed = max(
        5,
        min(speed, 130)
    )

    data["travel_time"] = (
        length / 1000 / speed * 60
    )


# ============================================================
# LOAD RISK DATA
# ============================================================

print("\nLoading accident-risk data...")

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
        risk / 100.0
    )

    risk_weight = (
        G[u][v][key]["travel_time"]
        *
        (
            1
            +
            RISK_FACTOR
            *
            normalized_risk
        )
    )

    G[u][v][key][
        "risk_score"
    ] = risk

    G[u][v][key][
        "risk_weight"
    ] = risk_weight


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def get_best_edge(u, v):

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
    risk_exposure = 0.0
    risk_count = 0
    target_risk_edges = []

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        key = get_best_edge(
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

        risk = data.get(
            "risk_score",
            0.0
        )

        if risk > 0:

            risk_count += 1

            risk_exposure += risk

            target_risk_edges.append(
                (
                    u,
                    v,
                    key,
                    risk
                )
            )

    return {
        "distance": distance,
        "time": time,
        "risk": risk_exposure,
        "risk_count": risk_count,
        "risk_edges": target_risk_edges
    }


# ============================================================
# SELECT TEST SCENARIOS
# ============================================================

# Use high and medium risk edges.
selected_edges = sorted(
    risk_edges.items(),
    key=lambda item:
    item[1]["risk"],
    reverse=True
)

selected_edges = selected_edges[:10]


print(
    "\nTesting",
    len(selected_edges),
    "risk edges..."
)


# ============================================================
# RUN SCENARIOS
# ============================================================

results = []

for index, (
    target,
    info
) in enumerate(
    selected_edges,
    start=1
):

    target_u, target_v, target_key = target

    risk_score = info[
        "risk"
    ]

    # Use the two endpoints directly.
    start = target_u
    destination = target_v

    print(
        f"\nScenario {index}:"
    )

    print(
        "Risk edge:",
        start,
        "->",
        destination
    )

    print(
        "Risk score:",
        round(
            risk_score,
            2
        )
    )

    # --------------------------------------------------------
    # SHORTEST DISTANCE
    # --------------------------------------------------------

    try:

        shortest_path = nx.shortest_path(
            G,
            start,
            destination,
            weight="length"
        )

    except nx.NetworkXNoPath:

        print(
            "No shortest path."
        )

        continue

    # --------------------------------------------------------
    # FASTEST
    # --------------------------------------------------------

    try:

        fastest_path = nx.shortest_path(
            G,
            start,
            destination,
            weight="travel_time"
        )

    except nx.NetworkXNoPath:

        continue

    # --------------------------------------------------------
    # RISK-AWARE
    # --------------------------------------------------------

    try:

        risk_path = nx.shortest_path(
            G,
            start,
            destination,
            weight="risk_weight"
        )

    except nx.NetworkXNoPath:

        continue

    shortest = route_stats(
        shortest_path
    )

    fastest = route_stats(
        fastest_path
    )

    risk_route = route_stats(
        risk_path
    )

    target_used_by_shortest = (
        target
        in [
            (
                u,
                v,
                get_best_edge(u, v)
            )
            for u, v
            in zip(
                shortest_path[:-1],
                shortest_path[1:]
            )
        ]
    )

    target_used_by_fastest = (
        target
        in [
            (
                u,
                v,
                get_best_edge(u, v)
            )
            for u, v
            in zip(
                fastest_path[:-1],
                fastest_path[1:]
            )
        ]
    )

    target_used_by_risk = (
        target
        in [
            (
                u,
                v,
                get_best_edge(u, v)
            )
            for u, v
            in zip(
                risk_path[:-1],
                risk_path[1:]
            )
        ]
    )

    print(
        "Shortest:",
        round(shortest["distance"], 2),
        "m | risk:",
        round(shortest["risk"], 2)
    )

    print(
        "Fastest:",
        round(fastest["distance"], 2),
        "m | risk:",
        round(fastest["risk"], 2)
    )

    print(
        "Risk-aware:",
        round(risk_route["distance"], 2),
        "m | risk:",
        round(risk_route["risk"], 2)
    )

    print(
        "Risk-aware uses target:",
        target_used_by_risk
    )

    results.append(
        {
            "scenario": index,
            "risk_score": risk_score,
            "shortest_distance_m":
                shortest["distance"],
            "shortest_risk":
                shortest["risk"],
            "fastest_distance_m":
                fastest["distance"],
            "fastest_risk":
                fastest["risk"],
            "risk_distance_m":
                risk_route["distance"],
            "risk_exposure":
                risk_route["risk"],
            "risk_avoids_target":
                not target_used_by_risk
        }
    )


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 75)
print("VALIDATION SUMMARY")
print("=" * 75)

if not results:

    print(
        "\nNo scenarios could be evaluated."
    )

else:

    result_df = pd.DataFrame(
        results
    )

    print(
        "\n"
    )

    print(
        result_df.to_string(
            index=False
        )
    )

    successful = result_df[
        (
            result_df[
                "shortest_risk"
            ] > 0
        )
        &
        (
            result_df[
                "risk_exposure"
            ]
            <
            result_df[
                "shortest_risk"
            ]
        )
    ]

    print(
        "\nRisk-aware routes with reduced "
        "risk exposure:",
        len(successful),
        "/",
        len(result_df)
    )

print("\n" + "=" * 75)
print("VALIDATION COMPLETE")
print("=" * 75)