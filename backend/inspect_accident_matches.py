import pandas as pd

FILE = "data/processed/accident_road_matches.csv"

print("=" * 70)
print("ACCIDENT → ROAD MATCH INSPECTION")
print("=" * 70)

df = pd.read_csv(FILE)

print("\nFile:", FILE)

print("\nRows:", len(df))

print("Columns:")
for col in df.columns:
    print(f"  - {col}")


print("\n" + "-" * 70)
print("FIRST 10 MATCHES")
print("-" * 70)

print(
    df.head(10).to_string(index=False)
)


print("\n" + "-" * 70)
print("UNIQUE BLACK SPOTS")
print("-" * 70)

if "sl_no" in df.columns:
    print(
        "Unique SL numbers:",
        df["sl_no"].nunique()
    )

    print(
        "Duplicate SL numbers:",
        df["sl_no"].duplicated().sum()
    )


print("\n" + "-" * 70)
print("MATCH DISTANCE")
print("-" * 70)

distance_columns = [
    col for col in df.columns
    if "distance" in col.lower()
]

if distance_columns:

    for col in distance_columns:

        numeric = pd.to_numeric(
            df[col],
            errors="coerce"
        )

        print(f"\nColumn: {col}")

        print(
            f"  Minimum : {numeric.min():.2f}"
        )

        print(
            f"  Maximum : {numeric.max():.2f}"
        )

        print(
            f"  Average : {numeric.mean():.2f}"
        )

else:

    print(
        "No distance column found."
    )


print("\n" + "-" * 70)
print("ROAD TYPES")
print("-" * 70)

road_columns = [
    col for col in df.columns
    if "highway" in col.lower()
    or "road_type" in col.lower()
    or col.lower() == "road"
]

if road_columns:

    for col in road_columns:

        print(f"\nColumn: {col}")

        print(
            df[col]
            .value_counts(dropna=False)
            .to_string()
        )

else:

    print(
        "No obvious road-type column found."
    )


print("\n" + "-" * 70)
print("MISSING VALUES")
print("-" * 70)

missing = df.isna().sum()

print(
    missing[missing > 0].to_string()
    if missing.sum() > 0
    else "No missing values."
)


print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)