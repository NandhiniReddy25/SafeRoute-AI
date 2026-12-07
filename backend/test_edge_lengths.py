import networkx as nx

GRAPH_FILE = "data/road_network/hyderabad_drive_network_expanded.graphml"

print("Loading graph...")
G = nx.read_graphml(GRAPH_FILE, node_type=int)

print("Graph type:", type(G).__name__)
print("Nodes:", len(G.nodes))
print("Edges:", len(G.edges))

print("\nChecking first 5 edges BEFORE conversion:")

count = 0

for u, v, key, data in G.edges(keys=True, data=True):
    print(
        f"{u} -> {v} | "
        f"length = {data.get('length')!r} | "
        f"type = {type(data.get('length')).__name__}"
    )

    count += 1
    if count >= 5:
        break


print("\nConverting lengths to float...")

for u, v, key, data in G.edges(keys=True, data=True):
    if "length" in data:
        try:
            data["length"] = float(data["length"])
        except (TypeError, ValueError):
            data["length"] = 1.0

print("\nChecking first 5 edges AFTER conversion:")

count = 0

for u, v, key, data in G.edges(keys=True, data=True):
    print(
        f"{u} -> {v} | "
        f"length = {data.get('length')!r} | "
        f"type = {type(data.get('length')).__name__}"
    )

    count += 1
    if count >= 5:
        break


print("\nTesting one known edge...")

u = 3618938887
v = 3618939167

if G.has_edge(u, v):

    edge_data = G.get_edge_data(u, v)

    print(f"Edge {u} -> {v}:")
    print(edge_data)

    for key, data in edge_data.items():
        print(
            f"Key {key}: "
            f"length = {data.get('length')!r}, "
            f"type = {type(data.get('length')).__name__}"
        )

else:
    print("Known edge was not found.")

print("\n" + "=" * 70)
print("TEST COMPLETE")
print("=" * 70)