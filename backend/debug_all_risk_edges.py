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

print("=" * 70)
print("DEBUG ALL RISK EDGES")
print("=" * 70)

G = nx.read_graphml(GRAPH_FILE)

matches = pd.read_csv(MATCHES_FILE)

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

print("\nUnique risk edges:", len(edge_risk))

print("\n" + "-" * 70)
print("EDGE MATCH RESULTS")
print("-" * 70)

matched = 0
missing = 0

for i, row in edge_risk.iterrows():

    u = str(row["road_node_u"])
    v = str(row["road_node_v"])
    key = int(row["road_edge_key"])

    exists = G.has_edge(
        u,
        v,
        key=key
    )

    print(
        f"{i + 1:02d}. "
        f"SL edge: {u} -> {v} "
        f"key={key} "
        f"| exists={exists} "
        f"| risk={row['risk_score']:.2f} "
        f"| spots={int(row['black_spots'])}"
    )

    if exists:
        matched += 1
    else:
        missing += 1

print("\n" + "-" * 70)
print("SUMMARY")
print("-" * 70)

print("Matched:", matched)
print("Missing:", missing)

print("\n" + "=" * 70)
print("DEBUG COMPLETE")
print("=" * 70)