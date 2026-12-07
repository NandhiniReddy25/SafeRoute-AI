import pdfplumber
import pandas as pd
import re
import os

# ============================================================
# FILE PATHS
# ============================================================

PDF_PATH = "data/raw/hyderabad_black_spots_2025.pdf"

CSV_PATH = "data/processed/hyderabad_black_spots.csv"
EXCEL_PATH = "data/processed/hyderabad_black_spots.xlsx"


# ============================================================
# CREATE OUTPUT DIRECTORY
# ============================================================

os.makedirs("data/processed", exist_ok=True)


# ============================================================
# CLEAN CELL TEXT
# ============================================================

def clean_cell(value):
    """
    Clean text extracted from PDF cells.
    """
    if value is None:
        return ""

    value = str(value)

    # Replace line breaks with spaces
    value = value.replace("\n", " ")

    # Remove multiple spaces
    value = re.sub(r"\s+", " ", value)

    return value.strip()


# ============================================================
# CONVERT NUMBER
# ============================================================

def convert_number(value):
    """
    Convert numeric strings into int/float.
    Keep blank cells as None.
    """

    if value is None or str(value).strip() == "":
        return None

    value = str(value).strip()

    try:
        number = float(value)

        # Convert 5.0 -> 5
        if number.is_integer():
            return int(number)

        return number

    except ValueError:
        return value


# ============================================================
# EXTRACT DATA FROM PDF
# ============================================================

all_rows = []

print("=" * 70)
print("STARTING PDF EXTRACTION")
print("=" * 70)

with pdfplumber.open(PDF_PATH) as pdf:

    print(f"\nTotal pages found: {len(pdf.pages)}")

    for page_number, page in enumerate(pdf.pages, start=1):

        print(f"\nProcessing page {page_number}...")

        tables = page.extract_tables()

        print(f"Tables found: {len(tables)}")

        for table_number, table in enumerate(tables, start=1):

            for row in table:

                if not row:
                    continue

                # Clean every cell
                cleaned_row = [clean_cell(cell) for cell in row]

                # We only want rows whose first column is
                # a black-spot number from 1 to 49.
                first_cell = cleaned_row[0]

                if not first_cell.isdigit():
                    continue

                sl_no = int(first_cell)

                if sl_no < 1 or sl_no > 49:
                    continue

                # Make sure we always have 15 columns.
                while len(cleaned_row) < 15:
                    cleaned_row.append("")

                # Keep only first 15 columns
                cleaned_row = cleaned_row[:15]

                all_rows.append(cleaned_row)

                print(f"  Extracted black spot: {sl_no}")


# ============================================================
# CHECK NUMBER OF ROWS
# ============================================================

print("\n" + "=" * 70)
print("EXTRACTION COMPLETED")
print("=" * 70)

print(f"Rows extracted: {len(all_rows)}")


# ============================================================
# REMOVE DUPLICATE ROWS
# ============================================================

unique_rows = {}

for row in all_rows:

    sl_no = row[0]

    if sl_no not in unique_rows:
        unique_rows[sl_no] = row


all_rows = list(unique_rows.values())

# Sort by serial number
all_rows.sort(key=lambda x: int(x[0]))


print(f"Unique black spots: {len(all_rows)}")


# ============================================================
# COLUMN NAMES
# ============================================================

columns = [
    "sl_no",
    "zone",
    "police_station",
    "road_no",
    "location_name",
    "start_km",
    "end_km",
    "accidents_2023",
    "accidents_2024",
    "accidents_2025",
    "total_accidents",
    "fatalities_2023",
    "fatalities_2024",
    "fatalities_2025",
    "total_fatalities"
]


# ============================================================
# CREATE DATAFRAME
# ============================================================

df = pd.DataFrame(all_rows, columns=columns)


# ============================================================
# CONVERT NUMERIC COLUMNS
# ============================================================

numeric_columns = [
    "sl_no",
    "start_km",
    "end_km",
    "accidents_2023",
    "accidents_2024",
    "accidents_2025",
    "total_accidents",
    "fatalities_2023",
    "fatalities_2024",
    "fatalities_2025",
    "total_fatalities"
]

for column in numeric_columns:
    df[column] = df[column].apply(convert_number)


# ============================================================
# SORT DATA
# ============================================================

df = df.sort_values("sl_no").reset_index(drop=True)


# ============================================================
# SAVE CSV
# ============================================================

df.to_csv(
    CSV_PATH,
    index=False,
    encoding="utf-8-sig"
)


# ============================================================
# SAVE EXCEL
# ============================================================

df.to_excel(
    EXCEL_PATH,
    index=False,
    engine="openpyxl"
)


# ============================================================
# DISPLAY DATA
# ============================================================

print("\n" + "=" * 70)
print("FINAL DATASET")
print("=" * 70)

print(df.to_string(index=False))


# ============================================================
# VALIDATION
# ============================================================

print("\n" + "=" * 70)
print("VALIDATION")
print("=" * 70)

print(f"Number of black spots: {len(df)}")

print("\nAccident totals:")
print("2023:", df["accidents_2023"].sum())
print("2024:", df["accidents_2024"].sum())
print("2025:", df["accidents_2025"].sum())
print("Total:", df["total_accidents"].sum())

print("\nFatality totals:")
print("2023:", df["fatalities_2023"].sum())
print("2024:", df["fatalities_2024"].sum())
print("2025:", df["fatalities_2025"].sum())
print("Total:", df["total_fatalities"].sum())


# ============================================================
# CHECK MISSING VALUES
# ============================================================

print("\n" + "=" * 70)
print("MISSING VALUES")
print("=" * 70)

missing_values = df.isnull().sum()

print(missing_values)


# ============================================================
# OUTPUT FILE LOCATIONS
# ============================================================

print("\n" + "=" * 70)
print("FILES CREATED")
print("=" * 70)

print(f"CSV   : {CSV_PATH}")
print(f"Excel : {EXCEL_PATH}")

print("\nExtraction finished successfully!")