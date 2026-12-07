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

print("=" * 75)
print("SEARCHING ALL RISK EDGES FOR A ROUTING TEST SCENARIO")
print("=" * 75)

# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

for u, v, key, data in G.edges(keys=True, data=True):

    try:
        data["length"] = float(
            data.get("length", 1.0)
        )
    except (TypeError, ValueError):
        data["length"] = 1.0

print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

# ============================================================
# LOAD RISK DATA
# ============================================================

matches = pd.read_csv(MATCHES_FILE)
predictions = pd.read_csv(PREDICTIONS_FILE)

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

# ============================================================
# RISK EDGE SET
# ============================================================

risk_edges = set()

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))
    key = int(row["road_edge_key"])

    if (
        G.has_edge(u, v)
        and key in G[u][v]
    ):
        risk_edges.add(
            (u, v, key)
        )

print(
    "\nRisk edges available:",
    len(risk_edges)
)

# ============================================================
# HELPERS
# ============================================================

def edge_key(u, v):

    if not G.has_edge(u, v):
        return None

    return min(
        G[u][v],
        key=lambda k:
        G[u][v][k]["length"]
    )


def path_distance(path):

    total = 0.0

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        key = edge_key(u, v)

        if key is None:
            return None

        total += G[u][v][key]["length"]

    return total


def contains_risk(path):

    for u, v in zip(
        path[:-1],
        path[1:]
    ):

        key = edge_key(u, v)

        if key is None:
            continue

        if (
            u,
            v,
            key
        ) in risk_edges:
            return True

    return False


# ============================================================
# SEARCH SETTINGS
# ============================================================

# Search within this radius around each risk edge.
SEARCH_RADIUS = 2000

# Maximum number of nearby nodes tested on each side.
MAX_CANDIDATES = 100

# Maximum acceptable extra distance.
MAX_EXTRA_DISTANCE = 1500

# ============================================================
# SEARCH
# ============================================================

all_candidates = []

sorted_risk = edge_risk.sort_values(
    "risk_score",
    ascending=False
)

for risk_index, row in sorted_risk.iterrows():

    risk_u = str(
        int(row["road_node_u"])
    )

    risk_v = str(
        int(row["road_node_v"])
    )

    risk_key = int(
        row["road_edge_key"]
    )

    risk_score = float(
        row["risk_score"]
    )

    if (
        risk_u,
        risk_v,
        risk_key
    ) not in risk_edges:
        continue

    if not G.has_edge(
        risk_u,
        risk_v
    ):
        continue

    print(
        f"\nChecking risk edge "
        f"{risk_u} -> {risk_v} "
        f"(risk {risk_score:.2f})"
    )

    # --------------------------------------------------------
    # Find nearby nodes on each side
    # --------------------------------------------------------

    try:

        near_u = nx.single_source_dijkstra_path_length(
            G,
            risk_u,
            cutoff=SEARCH_RADIUS,
            weight="length"
        )

        near_v = nx.single_source_dijkstra_path_length(
            G,
            risk_v,
            cutoff=SEARCH_RADIUS,
            weight="length"
        )

    except Exception:
        continue

    u_nodes = list(
        near_u.keys()
    )

    v_nodes = list(
        near_v.keys()
    )

    # Keep search manageable.
    u_nodes = u_nodes[
        :MAX_CANDIDATES
    ]

    v_nodes = v_nodes[
        :MAX_CANDIDATES
    ]

    found_for_edge = False

    # --------------------------------------------------------
    # Test start/destination combinations
    # --------------------------------------------------------

    for start in u_nodes:

        for destination in v_nodes:

            if start == destination:
                continue

            try:

                normal_path = nx.shortest_path(
                    G,
                    start,
                    destination,
                    weight="length"
                )

            except nx.NetworkXNoPath:
                continue

            # Normal route must use a risk edge.
            if not contains_risk(
                normal_path
            ):
                continue

            normal_distance = path_distance(
                normal_path
            )

            if normal_distance is None:
                continue

            # ------------------------------------------------
            # Remove ONLY the selected risk edge
            # ------------------------------------------------

            saved_data = G[risk_u][risk_v][risk_key]

            G.remove_edge(
                risk_u,
                risk_v,
                risk_key
            )

            try:

                alternative_path = nx.shortest_path(
                    G,
                    start,
                    destination,
                    weight="length"
                )

            except nx.NetworkXNoPath:

                G.add_edge(
                    risk_u,
                    risk_v,
                    risk_key,
                    **saved_data
                )

                continue

            # Restore edge immediately.
            G.add_edge(
                risk_u,
                risk_v,
                risk_key,
                **saved_data
            )

            alternative_distance = path_distance(
                alternative_path
            )

            if alternative_distance is None:
                continue

            extra_distance = (
                alternative_distance
                - normal_distance
            )

            # Alternative must be longer.
            if extra_distance <= 20:
                continue

            # Avoid huge detours.
            if extra_distance > MAX_EXTRA_DISTANCE:
                continue

            # Alternative should have no accident-risk edge.
            if contains_risk(
                alternative_path
            ):
                continue

            all_candidates.append(
                {
                    "risk_u": risk_u,
                    "risk_v": risk_v,
                    "risk_key": risk_key,
                    "risk_score": risk_score,
                    "start": start,
                    "destination": destination,
                    "normal_distance": normal_distance,
                    "alternative_distance": alternative_distance,
                    "extra_distance": extra_distance,
                    "normal_nodes": len(
                        normal_path
                    ),
                    "alternative_nodes": len(
                        alternative_path
                    )
                }
            )

            found_for_edge = True

            # One good case per risk edge
            break

        if found_for_edge:
            break

# ============================================================
# SORT
# ============================================================

all_candidates.sort(
    key=lambda x: (
        -x["risk_score"],
        x["extra_distance"]
    )
)

# ============================================================
# DISPLAY
# ============================================================

print("\n" + "=" * 75)
print("RESULTS")
print("=" * 75)

if not all_candidates:

    print(
        "\nNo suitable scenario found."
    )

else:

    print(
        f"\nFound "
        f"{len(all_candidates)} "
        f"candidate(s).\n"
    )

    for i, item in enumerate(
        all_candidates[:15]
    ):

        print("-" * 75)

        print(
            f"Candidate {i + 1}"
        )

        print(
            "Risk edge:",
            item["risk_u"],
            "->",
            item["risk_v"],
            "key:",
            item["risk_key"]
        )

        print(
            "Risk score:",
            round(
                item["risk_score"],
                2
            )
        )

        print(
            "START:",
            item["start"]
        )

        print(
            "DESTINATION:",
            item["destination"]
        )

        print(
            "Normal distance:",
            round(
                item["normal_distance"],
                2
            ),
            "m"
        )

        print(
            "Alternative distance:",
            round(
                item["alternative_distance"],
                2
            ),
            "m"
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
            "Normal route nodes:",
            item["normal_nodes"]
        )

        print(
            "Alternative route nodes:",
            item["alternative_nodes"]
        )

print("\n" + "=" * 75)
print("SEARCH COMPLETE")
print("=" * 75)