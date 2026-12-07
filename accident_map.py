import pandas as pd
import folium
from folium.plugins import MarkerCluster

# ============================================================
# FILE PATH
# ============================================================

INPUT_FILE = "data/processed/hyderabad_black_spots_geocoded.csv"

OUTPUT_FILE = "data/processed/hyderabad_accident_hotspot_map.html"


# ============================================================
# LOAD DATA
# ============================================================

print("=" * 70)
print("HYDERABAD ACCIDENT HOTSPOT MAP")
print("=" * 70)

df = pd.read_csv(INPUT_FILE)

print("\nTotal black spots:", len(df))


# ============================================================
# CONVERT COORDINATES TO NUMERIC
# ============================================================

df["latitude"] = pd.to_numeric(
    df["latitude"],
    errors="coerce"
)

df["longitude"] = pd.to_numeric(
    df["longitude"],
    errors="coerce"
)


# ============================================================
# REMOVE LOCATIONS WITHOUT COORDINATES
# ============================================================

map_df = df.dropna(
    subset=["latitude", "longitude"]
).copy()

print("Locations with coordinates:", len(map_df))
print(
    "Locations without coordinates:",
    len(df) - len(map_df)
)


# ============================================================
# CREATE RISK LEVEL
# ============================================================

def calculate_risk(accidents, fatalities):

    # High risk
    if accidents >= 15 or fatalities >= 10:
        return "HIGH"

    # Medium risk
    elif accidents >= 8 or fatalities >= 5:
        return "MEDIUM"

    # Low risk
    else:
        return "LOW"


map_df["risk_level"] = map_df.apply(
    lambda row: calculate_risk(
        row["total_accidents"],
        row["total_fatalities"]
    ),
    axis=1
)


# ============================================================
# RISK COLORS
# ============================================================

risk_colors = {
    "HIGH": "red",
    "MEDIUM": "orange",
    "LOW": "green"
}


# ============================================================
# CREATE MAP
# ============================================================

hyderabad_map = folium.Map(
    location=[17.3850, 78.4867],
    zoom_start=11,
    tiles="OpenStreetMap"
)


# ============================================================
# MARKER CLUSTER
# ============================================================

marker_cluster = MarkerCluster(
    name="Accident Black Spots"
)

marker_cluster.add_to(hyderabad_map)


# ============================================================
# ADD MARKERS
# ============================================================

for _, row in map_df.iterrows():

    risk = row["risk_level"]

    color = risk_colors.get(
        risk,
        "blue"
    )

    location_name = str(
        row["location_name"]
    )

    police_station = str(
        row["police_station"]
    )

    zone = str(
        row["zone"]
    )

    total_accidents = int(
        row["total_accidents"]
    )

    total_fatalities = int(
        row["total_fatalities"]
    )

    accidents_2023 = int(
        row["accidents_2023"]
    )

    accidents_2024 = int(
        row["accidents_2024"]
    )

    accidents_2025 = int(
        row["accidents_2025"]
    )


    # --------------------------------------------------------
    # POPUP INFORMATION
    # --------------------------------------------------------

    popup_html = f"""
    <div style="width:300px">

        <h3>🚨 Accident Black Spot</h3>

        <b>Location:</b><br>
        {location_name}

        <br><br>

        <b>Zone:</b>
        {zone}

        <br>

        <b>Police Station:</b>
        {police_station}

        <hr>

        <b>Risk Level:</b>
        {risk}

        <br><br>

        <b>Total Accidents:</b>
        {total_accidents}

        <br>

        <b>Total Fatalities:</b>
        {total_fatalities}

        <hr>

        <b>Accidents by Year</b>

        <br>
        2023: {accidents_2023}

        <br>
        2024: {accidents_2024}

        <br>
        2025: {accidents_2025}

    </div>
    """


    # --------------------------------------------------------
    # MARKER
    # --------------------------------------------------------

    folium.Marker(
        location=[
            row["latitude"],
            row["longitude"]
        ],

        popup=folium.Popup(
            popup_html,
            max_width=350
        ),

        tooltip=f"{risk} Risk - {location_name}",

        icon=folium.Icon(
            color=color,
            icon="warning-sign",
            prefix="glyphicon"
        )

    ).add_to(marker_cluster)


# ============================================================
# ADD LEGEND
# ============================================================

legend_html = """

<div style="
position: fixed;
bottom: 40px;
left: 40px;
width: 180px;
height: 125px;
background-color: white;
border:2px solid grey;
z-index:9999;
font-size:14px;
padding:10px;
">

<b>Accident Risk Level</b>

<br><br>

<span style="
background:red;
color:white;
padding:4px 8px;
">
HIGH
</span>

<br><br>

<span style="
background:orange;
color:black;
padding:4px 8px;
">
MEDIUM
</span>

<br><br>

<span style="
background:green;
color:white;
padding:4px 8px;
">
LOW
</span>

</div>

"""

hyderabad_map.get_root().html.add_child(
    folium.Element(legend_html)
)


# ============================================================
# ADD LAYER CONTROL
# ============================================================

folium.LayerControl().add_to(
    hyderabad_map
)


# ============================================================
# SAVE MAP
# ============================================================

hyderabad_map.save(
    OUTPUT_FILE
)


# ============================================================
# FINAL OUTPUT
# ============================================================

print("\n" + "=" * 70)
print("MAP CREATED SUCCESSFULLY")
print("=" * 70)

print("\nMap file:")
print(OUTPUT_FILE)

print("\nMapped locations:", len(map_df))

print("\nRisk distribution:")
print(
    map_df["risk_level"]
    .value_counts()
)

print("\nOpen this file in your browser:")
print(OUTPUT_FILE)