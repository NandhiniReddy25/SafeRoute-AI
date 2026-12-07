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


# ============================================================
# TEST SCENARIOS
# ============================================================

SCENARIOS = [
    {
        "name": "Scenario 1 - Medium/High Risk",
        "start": "3598272870",
        "destination": "3598272873",
        "target": (
            "3598272870",
            "3598272873",
            0
        )
    },
    {
        "name": "Scenario 2 - Medium Risk",
        "start": "2790062476",
        "destination": "13316045127",
        "target": (
            "2790062476",
            "13316045127",
            0
        )
    }
]


print("=" * 75)
print("FINAL RISK-AWARE ROUTING VALIDATION")
print("=" * 75)


# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(
    GRAPH_FILE
)

print(
    "Nodes:",
    len(G.nodes)
)

print(
    "Edges:",
    len(G.edges)
)


# ============================================================
# DEFAULT SPEEDS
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
# SPEED PARSER
# ============================================================

def parse_speed(value):

    if value is None:
        return None

    text = str(value).strip().lower()

    if (
        not text
        or text == "nan"
    ):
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


# ============================================================
# PREPARE GRAPH
# ============================================================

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

    highway = (
        highway
        .split(",")[0]
        .strip()
    )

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

    data["risk_score"] = 0.0

    data["risk_weight"] = (
        data["travel_time"]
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


risk_data = matches.merge(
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
# AGGREGATE RISK BY ROAD EDGE
# ============================================================

edge_risk = (
    risk_data
    .groupby(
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

        risk = float(
            row["risk_score"]
        )

        risk_edges[
            (u, v, key)
        ] = {
            "risk": risk,
            "black_spots": int(
                row["black_spots"]
            )
        }


print(
    "Risk edges:",
    len(risk_edges)
)


# ============================================================
# APPLY RISK WEIGHTS
# ============================================================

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
# ROUTE HELPERS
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
    risk_edges_used = 0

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

        edge_risk = data.get(
            "risk_score",
            0.0
        )

        if edge_risk > 0:

            risk += edge_risk

            risk_edges_used += 1

    return {
        "distance": distance,
        "time": time,
        "risk": risk,
        "risk_edges": risk_edges_used
    }


def uses_target(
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
# VALIDATE EACH SCENARIO
# ============================================================

results = []


for scenario in SCENARIOS:

    print("\n" + "=" * 75)

    print(
        scenario["name"]
    )

    print("=" * 75)

    start = scenario[
        "start"
    ]

    destination = scenario[
        "destination"
    ]

    target = scenario[
        "target"
    ]


    print(
        "\nStart:",
        start
    )

    print(
        "Destination:",
        destination
    )

    print(
        "Target risk edge:",
        target[0],
        "->",
        target[1]
    )


    # --------------------------------------------------------
    # SHORTEST
    # --------------------------------------------------------

    shortest_path = nx.shortest_path(
        G,
        start,
        destination,
        weight="length"
    )

    shortest = route_stats(
        shortest_path
    )


    # --------------------------------------------------------
    # FASTEST
    # --------------------------------------------------------

    fastest_path = nx.shortest_path(
        G,
        start,
        destination,
        weight="travel_time"
    )

    fastest = route_stats(
        fastest_path
    )


    # --------------------------------------------------------
    # RISK-AWARE
    # --------------------------------------------------------

    risk_path = nx.shortest_path(
        G,
        start,
        destination,
        weight="risk_weight"
    )

    risk_route = route_stats(
        risk_path
    )


    # --------------------------------------------------------
    # OUTPUT
    # --------------------------------------------------------

    print(
        "\nSHORTEST ROUTE"
    )

    print(
        "Distance:",
        round(
            shortest["distance"],
            2
        ),
        "m"
    )

    print(
        "Time:",
        round(
            shortest["time"],
            3
        ),
        "min"
    )

    print(
        "Risk exposure:",
        round(
            shortest["risk"],
            2
        )
    )

    print(
        "Uses target risk edge:",
        uses_target(
            shortest_path,
            target
        )
    )


    print(
        "\nFASTEST ROUTE"
    )

    print(
        "Distance:",
        round(
            fastest["distance"],
            2
        ),
        "m"
    )

    print(
        "Time:",
        round(
            fastest["time"],
            3
        ),
        "min"
    )

    print(
        "Risk exposure:",
        round(
            fastest["risk"],
            2
        )
    )

    print(
        "Uses target risk edge:",
        uses_target(
            fastest_path,
            target
        )
    )


    print(
        "\nRISK-AWARE ROUTE"
    )

    print(
        "Distance:",
        round(
            risk_route["distance"],
            2
        ),
        "m"
    )

    print(
        "Time:",
        round(
            risk_route["time"],
            3
        ),
        "min"
    )

    print(
        "Risk exposure:",
        round(
            risk_route["risk"],
            2
        )
    )

    print(
        "Uses target risk edge:",
        uses_target(
            risk_path,
            target
        )
    )


    # --------------------------------------------------------
    # DIFFERENCE
    # --------------------------------------------------------

    distance_difference = (
        risk_route["distance"]
        -
        shortest["distance"]
    )

    time_difference = (
        risk_route["time"]
        -
        shortest["time"]
    )

    risk_reduction = (
        shortest["risk"]
        -
        risk_route["risk"]
    )


    print(
        "\nROUTE DIFFERENCE"
    )

    print(
        "Extra distance:",
        f"+{distance_difference:.2f}",
        "m"
    )

    print(
        "Extra time:",
        f"+{time_difference:.3f}",
        "min"
    )

    print(
        "Risk exposure reduction:",
        f"{risk_reduction:.2f}"
    )


    success = (
        shortest["risk"] > 0
        and
        risk_route["risk"]
        <
        shortest["risk"]
        and
        not uses_target(
            risk_path,
            target
        )
    )


    print(
        "\nVALIDATION RESULT:",
        "PASS" if success else "CHECK"
    )


    results.append(
        success
    )


# ============================================================
# FINAL RESULT
# ============================================================

print("\n" + "=" * 75)
print("FINAL VALIDATION RESULT")
print("=" * 75)

passed = sum(
    results
)

total = len(
    results
)

print(
    f"\nPassed scenarios: "
    f"{passed}/{total}"
)

if passed == total:

    print(
        "\nRISK-AWARE ROUTING VALIDATION: PASS"
    )

    print(
        "The risk-aware algorithm successfully "
        "avoided the modeled risky road in "
        "all tested scenarios where a safer "
        "alternative existed."
    )

else:

    print(
        "\nSome scenarios require further inspection."
    )

print("\n" + "=" * 75)