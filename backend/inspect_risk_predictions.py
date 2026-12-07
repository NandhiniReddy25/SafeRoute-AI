import pandas as pd

FILE = "data/processed/accident_risk_predictions.csv"

print("=" * 70)
print("ACCIDENT RISK PREDICTIONS INSPECTION")
print("=" * 70)

df = pd.read_csv(FILE)

print("\nRows:", len(df))
print("Columns:")
print(df.columns.tolist())

print("\n" + "-" * 70)
print("FIRST 10 ROWS")
print("-" * 70)

print(df.head(10).to_string(index=False))

print("\n" + "-" * 70)
print("DATA TYPES")
print("-" * 70)

print(df.dtypes)

print("\n" + "-" * 70)
print("MISSING VALUES")
print("-" * 70)

print(df.isnull().sum())

print("\n" + "-" * 70)
print("RISK DISTRIBUTION")
print("-" * 70)

for column in df.columns:
    if "risk" in column.lower() or "prediction" in column.lower():
        print(f"\nColumn: {column}")
        print(df[column].value_counts(dropna=False))

print("\n" + "-" * 70)
print("NUMERIC SUMMARY")
print("-" * 70)

numeric_columns = df.select_dtypes(include="number").columns

if len(numeric_columns) > 0:
    print(df[numeric_columns].describe().to_string())
else:
    print("No numeric columns found.")

print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)