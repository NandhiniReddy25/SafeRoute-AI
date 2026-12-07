import networkx as nx
from collections import Counter

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

print("=" * 70)
print("ROAD SPEED DATA INSPECTION")
print("=" * 70)

print("\nLoading road network...")

G = nx.read_graphml(
    GRAPH_FILE,
    node_type=int
)

print(f"Nodes: {G.number_of_nodes()}")
print(f"Edges: {G.number_of_edges()}")

# ----------------------------------------------------------
# MAXSPEED INFORMATION
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("MAXSPEED DATA")
print("-" * 70)

speed_count = 0
no_speed_count = 0

speed_examples = []

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    maxspeed = data.get("maxspeed")

    if maxspeed:
        speed_count += 1

        if len(speed_examples) < 20:
            speed_examples.append(
                (
                    u,
                    v,
                    data.get("highway", "Unknown"),
                    data.get("name", "Unknown"),
                    maxspeed
                )
            )
    else:
        no_speed_count += 1


print(f"Edges with maxspeed    : {speed_count}")
print(f"Edges without maxspeed : {no_speed_count}")

print("\nSample maxspeed values:")

for example in speed_examples:

    u, v, highway, name, speed = example

    print(
        f"  {u} -> {v} | "
        f"type={highway} | "
        f"name={name} | "
        f"maxspeed={speed}"
    )


# ----------------------------------------------------------
# ROAD TYPES
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("ROAD TYPE DISTRIBUTION")
print("-" * 70)

highway_types = Counter()

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    highway = data.get(
        "highway",
        "Unknown"
    )

    highway_types[str(highway)] += 1


for highway, count in highway_types.most_common():

    print(
        f"{highway:<25} : {count}"
    )


# ----------------------------------------------------------
# SPEED VALUE DISTRIBUTION
# ----------------------------------------------------------

print("\n" + "-" * 70)
print("UNIQUE MAXSPEED VALUES")
print("-" * 70)

speed_values = Counter()

for u, v, key, data in G.edges(
    keys=True,
    data=True
):

    maxspeed = data.get("maxspeed")

    if maxspeed:
        speed_values[str(maxspeed)] += 1


for speed, count in speed_values.most_common():

    print(
        f"{speed:<20} : {count}"
    )


print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)