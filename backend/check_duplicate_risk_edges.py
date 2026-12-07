import pandas as pd

FILE = "data/processed/accident_road_matches.csv"

print("=" * 70)
print("DUPLICATE ACCIDENT ROAD EDGE CHECK")
print("=" * 70)

df = pd.read_csv(FILE)

# Create a unique edge identifier
df["edge_id"] = (
    df["road_node_u"].astype(str)
    + "_"
    + df["road_node_v"].astype(str)
    + "_"
    + df["road_edge_key"].astype(str)
)

# Count black spots per edge
edge_counts = (
    df.groupby("edge_id")
    .size()
    .sort_values(ascending=False)
)

print("\nTotal black spots:", len(df))

print(
    "Unique road edges:",
    edge_counts.size
)

print(
    "Edges containing multiple black spots:",
    (edge_counts > 1).sum()
)


print("\n" + "-" * 70)
print("EDGES WITH MULTIPLE BLACK SPOTS")
print("-" * 70)

duplicate_edges = edge_counts[
    edge_counts > 1
]

if duplicate_edges.empty:

    print(
        "No road edge contains multiple black spots."
    )

else:

    for edge_id, count in duplicate_edges.items():

        print(
            f"\nEdge: {edge_id}"
        )

        matching = df[
            df["edge_id"] == edge_id
        ]

        print(
            matching[
                [
                    "sl_no",
                    "location_name",
                    "total_accidents",
                    "total_fatalities",
                    "highway_type",
                    "road_length_m"
                ]
            ].to_string(index=False)
        )


print("\n" + "-" * 70)
print("EDGE ACCIDENT/FATALITY TOTALS")
print("-" * 70)

aggregated = (
    df.groupby("edge_id")
    .agg(
        black_spots=("sl_no", "count"),
        accidents=("total_accidents", "sum"),
        fatalities=("total_fatalities", "sum")
    )
    .sort_values(
        "accidents",
        ascending=False
    )
)

print(
    aggregated.head(20).to_string()
)


print("\n" + "=" * 70)
print("CHECK COMPLETE")
print("=" * 70)