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

print("=" * 75)
print("FINDING CONTROLLED RISK ROUTING TEST CASES")
print("=" * 75)

# ============================================================
# LOAD GRAPH
# ============================================================

print("\nLoading graph...")

G = nx.read_graphml(GRAPH_FILE)

for u, v, key, data in G.edges(keys=True, data=True):

    try:
        data["length"] = float(data.get("length", 1.0))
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
        risk_score=("predicted_risk_score", "max"),
        black_spots=("sl_no", "count")
    )
    .reset_index()
)

# ============================================================
# BUILD RISK EDGE SET
# ============================================================

risk_edge_set = set()

for _, row in edge_risk.iterrows():

    u = str(int(row["road_node_u"]))
    v = str(int(row["road_node_v"]))
    key = int(row["road_edge_key"])

    risk_edge_set.add((u, v, key))

print("\nUnique risk edges:", len(risk_edge_set))

# ============================================================
# HELPER: EDGE LENGTH
# ============================================================

def edge_length(u, v):

    if not G.has_edge(u, v):
        return None

    key = min(
        G[u][v],
        key=lambda k:
        G[u][v][k]["length"]
    )

    return G[u][v][key]["length"]


# ============================================================
# HELPER: CHECK WHETHER PATH CONTAINS RISK
# ============================================================

def path_risk_info(path):

    risk_count = 0
    risk_score_total = 0.0

    for u, v in zip(path[:-1], path[1:]):

        if not G.has_edge(u, v):
            continue

        key = min(
            G[u][v],
            key=lambda k:
            G[u][v][k]["length"]
        )

        if (u, v, key) in risk_edge_set:

            risk_count += 1

            row = edge_risk[
                (edge_risk["road_node_u"].astype(int) == int(u))
                &
                (edge_risk["road_node_v"].astype(int) == int(v))
                &
                (edge_risk["road_edge_key"].astype(int) == int(key))
            ]

            if not row.empty:
                risk_score_total += float(
                    row.iloc[0]["risk_score"]
                )

    return risk_count, risk_score_total


# ============================================================
# FIND CANDIDATES
# ============================================================

candidates = []

print("\nSearching for suitable test cases...")

for index, row in edge_risk.iterrows():

    risk_u = str(int(row["road_node_u"]))
    risk_v = str(int(row["road_node_v"]))
    risk_key = int(row["road_edge_key"])

    risk_score = float(row["risk_score"])

    if not G.has_edge(risk_u, risk_v):
        continue

    if risk_key not in G[risk_u][risk_v]:
        continue

    direct_length = G[risk_u][risk_v][risk_key]["length"]

    # --------------------------------------------------------
    # Find alternative paths from U to V
    # --------------------------------------------------------

    try:

        simple_paths = nx.shortest_simple_paths(
            nx.DiGraph(G),
            risk_u,
            risk_v,
            weight="length"
        )

    except nx.NetworkXNoPath:
        continue

    alternative_found = False

    for path_number, path in enumerate(simple_paths):

        # Only inspect first several alternatives
        if path_number >= 15:
            break

        # Direct edge itself
        if len(path) == 2:
            continue

        alternative_distance = 0.0
        valid = True

        for a, b in zip(path[:-1], path[1:]):

            length = edge_length(a, b)

            if length is None:
                valid = False
                break

            alternative_distance += length

        if not valid:
            continue

        # Alternative must actually be longer
        extra_distance = (
            alternative_distance
            - direct_length
        )

        if extra_distance <= 20:
            continue

        # Don't choose absurdly long detours
        if alternative_distance > direct_length * 2.0:
            continue

        # Alternative must not contain another risk edge
        alt_risk_count, alt_risk_score = path_risk_info(path)

        if alt_risk_count > 0:
            continue

        candidates.append(
            {
                "risk_u": risk_u,
                "risk_v": risk_v,
                "risk_key": risk_key,
                "risk_score": risk_score,
                "black_spots": int(row["black_spots"]),
                "direct_m": direct_length,
                "alternative_m": alternative_distance,
                "extra_m": extra_distance,
                "alternative_nodes": len(path),
                "alternative_path": path
            }
        )

        alternative_found = True
        break

# ============================================================
# SORT CANDIDATES
# ============================================================

candidates.sort(
    key=lambda x: (
        -x["risk_score"],
        x["extra_m"]
    )
)

# ============================================================
# DISPLAY
# ============================================================

print("\n" + "=" * 75)
print("SUITABLE TEST CASES")
print("=" * 75)

if not candidates:

    print("\nNo suitable candidates found.")
    print("We may need to use a larger local network search.")

else:

    print(
        f"\nFound {len(candidates)} candidate(s).\n"
    )

    for i, item in enumerate(candidates[:10]):

        print("-" * 75)

        print(f"Candidate {i + 1}")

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
            round(item["risk_score"], 2)
        )

        print(
            "Black spots:",
            item["black_spots"]
        )

        print(
            "Risk edge distance:",
            round(item["direct_m"], 2),
            "m"
        )

        print(
            "Alternative distance:",
            round(item["alternative_m"], 2),
            "m"
        )

        print(
            "Extra distance:",
            round(item["extra_m"], 2),
            "m"
        )

        print(
            "Alternative nodes:",
            item["alternative_nodes"]
        )

        print(
            "Alternative path:",
            " -> ".join(item["alternative_path"])
        )

print("\n" + "=" * 75)
print("SEARCH COMPLETE")
print("=" * 75)