import pandas as pd

PREDICTIONS_FILE = "data/processed/accident_risk_predictions.csv"
MATCHES_FILE = "data/processed/accident_road_matches.csv"

print("=" * 70)
print("DUPLICATE EDGE RISK SCORE CHECK")
print("=" * 70)

pred = pd.read_csv(PREDICTIONS_FILE)
matches = pd.read_csv(MATCHES_FILE)

# Keep only the columns needed from predictions
risk = pred[
    [
        "sl_no",
        "predicted_accidents_2025",
        "predicted_risk_score",
        "predicted_risk_level"
    ]
]

# Merge risk predictions with matched road edges
df = matches.merge(
    risk,
    on="sl_no",
    how="left"
)

# Create unique edge ID
df["edge_id"] = (
    df["road_node_u"].astype(str)
    + "_"
    + df["road_node_v"].astype(str)
    + "_"
    + df["road_edge_key"].astype(str)
)

# Find edges containing multiple black spots
edge_counts = df.groupby("edge_id").size()

duplicate_edges = edge_counts[edge_counts > 1].index

print("\nDuplicate road edges found:", len(duplicate_edges))

for edge_id in duplicate_edges:

    print("\n" + "-" * 70)
    print("EDGE:", edge_id)
    print("-" * 70)

    matching = df[df["edge_id"] == edge_id]

    print(
        matching[
            [
                "sl_no",
                "location_name",
                "predicted_accidents_2025",
                "predicted_risk_score",
                "predicted_risk_level",
                "total_accidents",
                "total_fatalities"
            ]
        ].to_string(index=False)
    )

    # Simple aggregation checks
    print("\nRisk score values:",
          matching["predicted_risk_score"].tolist())

    print(
        "Maximum risk score:",
        matching["predicted_risk_score"].max()
    )

    print(
        "Average risk score:",
        round(matching["predicted_risk_score"].mean(), 2)
    )

    print(
        "Total predicted accidents:",
        round(matching["predicted_accidents_2025"].sum(), 2)
    )

print("\n" + "=" * 70)
print("CHECK COMPLETE")
print("=" * 70)