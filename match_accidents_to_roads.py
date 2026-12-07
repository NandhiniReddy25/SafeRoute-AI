import os
import pandas as pd
import osmnx as ox


# ============================================================
# CONFIGURATION
# ============================================================

ACCIDENT_FILE = (
    "data/processed/manual_coordinate_review.csv"
)

GRAPH_FILE = (
    "data/road_network/hyderabad_drive_network_expanded.graphml"
)

OUTPUT_DIR = "data/processed"

OUTPUT_FILE = os.path.join(
    OUTPUT_DIR,
    "accident_road_matches.csv"
)


# ============================================================
# LOAD ACCIDENT DATA
# ============================================================

print("=" * 70)
print("MATCHING ACCIDENT HOTSPOTS TO ROAD NETWORK")
print("=" * 70)

print("\nLoading accident dataset...")

df = pd.read_csv(ACCIDENT_FILE)

print("Total accident locations:", len(df))


# ============================================================
# SELECT LOCATIONS WITH COORDINATES
# ============================================================

valid_coordinates = (
    df["latitude"].notna()
    & df["longitude"].notna()
)

df_with_coordinates = df[
    valid_coordinates
].copy()

df_without_coordinates = df[
    ~valid_coordinates
].copy()

print("\nChecking coordinate availability...")

print(
    "Locations with coordinates:",
    len(df_with_coordinates)
)

print(
    "Locations without coordinates:",
    len(df_without_coordinates)
)


# ============================================================
# LOAD ROAD NETWORK
# ============================================================

print("\nLoading road network...")

graph = ox.io.load_graphml(
    GRAPH_FILE
)

print("Road network loaded successfully!")

print("Nodes:", len(graph.nodes))
print("Edges:", len(graph.edges))


# ============================================================
# CHECK GRAPH CRS
# ============================================================

print("\nRoad network CRS:")

print(
    graph.graph.get(
        "crs",
        "Unknown"
    )
)


# ============================================================
# CONVERT GRAPH TO LAT/LON
# ============================================================

print("\nConverting road network to latitude/longitude...")

graph_wgs84 = ox.projection.project_graph(
    graph,
    to_crs="EPSG:4326"
)

print("Coordinate conversion completed.")


# ============================================================
# MATCH ACCIDENT LOCATIONS
# ============================================================

print("\nMatching accident locations to nearest road segments...")

results = []


for _, row in df_with_coordinates.iterrows():

    latitude = float(
        row["latitude"]
    )

    longitude = float(
        row["longitude"]
    )

    try:

        # ----------------------------------------------------
        # Find nearest road edge
        # ----------------------------------------------------

        nearest_edge = ox.distance.nearest_edges(
            graph_wgs84,
            X=longitude,
            Y=latitude
        )

        u, v, key = nearest_edge

        # ----------------------------------------------------
        # Get edge attributes
        # ----------------------------------------------------

        edge_data = graph_wgs84.get_edge_data(
            u,
            v,
            key
        )

        if edge_data is None:
            edge_data = {}

        # ----------------------------------------------------
        # Extract road name
        # ----------------------------------------------------

        road_name = edge_data.get(
            "name",
            "Unknown"
        )

        # OSM sometimes stores multiple names
        if isinstance(
            road_name,
            list
        ):
            road_name = ", ".join(
                str(x)
                for x in road_name
            )

        # ----------------------------------------------------
        # Extract highway type
        # ----------------------------------------------------

        highway_type = edge_data.get(
            "highway",
            "Unknown"
        )

        if isinstance(
            highway_type,
            list
        ):
            highway_type = ", ".join(
                str(x)
                for x in highway_type
            )

        # ----------------------------------------------------
        # Extract max speed
        # ----------------------------------------------------

        maxspeed = edge_data.get(
            "maxspeed",
            "Unknown"
        )

        if isinstance(
            maxspeed,
            list
        ):
            maxspeed = ", ".join(
                str(x)
                for x in maxspeed
            )

        # ----------------------------------------------------
        # Extract road length
        # ----------------------------------------------------

        road_length = edge_data.get(
            "length",
            None
        )

        # ----------------------------------------------------
        # Save result
        # ----------------------------------------------------

        results.append({

            "sl_no":
                row["sl_no"],

            "zone":
                row["zone"],

            "police_station":
                row["police_station"],

            "location_name":
                row["location_name"],

            "latitude":
                latitude,

            "longitude":
                longitude,

            "total_accidents":
                row["total_accidents"],

            "total_fatalities":
                row["total_fatalities"],

            "road_node_u":
                u,

            "road_node_v":
                v,

            "road_edge_key":
                key,

            "road_name":
                road_name,

            "highway_type":
                highway_type,

            "maxspeed":
                maxspeed,

            "road_length_m":
                road_length
        })

        print(
            f"\nMatched black spot {int(row['sl_no'])}"
        )

        print(
            "Location:",
            row["location_name"]
        )

        print(
            "Road:",
            road_name
        )

        print(
            "Highway:",
            highway_type
        )

        print(
            "Length:",
            road_length
        )

    except Exception as e:

        print(
            f"\nCould not match black spot "
            f"{int(row['sl_no'])}"
        )

        print(
            "Error:",
            e
        )


# ============================================================
# CREATE DATAFRAME
# ============================================================

result_df = pd.DataFrame(
    results
)


# ============================================================
# SAVE RESULTS
# ============================================================

result_df.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# SUMMARY
# ============================================================

print("\n" + "=" * 70)
print("ROAD MATCHING COMPLETED")
print("=" * 70)

print(
    "\nMatched locations:",
    len(result_df)
)

print(
    "Locations without coordinates:",
    len(df_without_coordinates)
)

print(
    "\nOutput file:"
)

print(
    OUTPUT_FILE
)

print("\n" + "=" * 70)
print("STEP 3B COMPLETED")
print("=" * 70)